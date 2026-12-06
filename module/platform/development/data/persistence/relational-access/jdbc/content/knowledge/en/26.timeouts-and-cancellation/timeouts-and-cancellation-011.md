# Testing timeout behavior on real drivers and environments in JDBC

In a Java application using JDBC, calling `Statement.setQueryTimeout(2)` does not mean every query is guaranteed to stop after exactly two seconds. Timeouts can be enforced at the **pool, driver, network, DBMS, lock, or request layer**; each has its own clock, time unit, impact scope, and error reporting. One driver may send an SQL cancel request on expiration, another may close the connection, while a database system may stop only the statement or place the whole transaction into an error state.

Therefore, the challenge is not merely **configuring timeouts**, but **testing actual behavior**: does the command actually stop, after how long, what exception is thrown, is the transaction still usable, is the connection safe to return to the pool, and was data committed?

This lesson belongs to the **Timeouts and Cancellation** chapter in the JDBC module and focuses on repeatable tests on your project's exact Java version, JDBC driver, `DataSource`/connection pool, and DBMS. Java/SQL examples use PostgreSQL to build controllable scenarios; the conclusions and test criteria apply to other DBMSs after adjusting syntax and settings.

## 1. Which timeout types must be distinguished?

An HTTP request calling a database typically passes through multiple stages:

```text
Client / HTTP deadline
         |
         v
Application -> wait for connection in pool
         |
         v
JDBC driver -> open/authenticate connection (if needed)
         |
         v
Send SQL -> DBMS receives SQL
         |
         +--> wait for lock
         |
         +--> execute query
         |
         +--> fetch rows / read network response
         |
         v
commit/rollback -> return connection to pool
```

Each stage can be governed by a different timeout:

| Layer | Typical API or config | Unit | Scope of effect |
|---|---|---|---|
| Waiting to borrow connection from pool | Pool *connection acquisition timeout* property | Usually ms | Only the stage waiting for an available connection |
| DB login | `DataSource.setLoginTimeout(int)`, `DriverManager.setLoginTimeout(int)` | Seconds | Connection establishment stage per driver support |
| TCP connect/socket | Driver or OS properties, e.g., *connect timeout*, *socket/read timeout* | Driver-dependent | Network connection or data transfer |
| Running a JDBC statement | `Statement.setQueryTimeout(int)` | Seconds | Time driver allows a statement to run per support contract |
| Active cancellation | `Statement.cancel()` | Not a timeout | Asks driver to cancel running statement, usually from another thread |
| Connection network activity | `Connection.setNetworkTimeout(Executor, int)` | Milliseconds | Wait time for network operations per driver, may close connection |
| DB-side SQL execution | PostgreSQL `statement_timeout` | Milliseconds when configured with `ms` | Statement execution duration policy on DBMS |
| Lock waiting | PostgreSQL `lock_timeout`, MySQL InnoDB `innodb_lock_wait_timeout` | DBMS-dependent | Lock wait time, **not** total query duration |
| Idle transaction/session | PostgreSQL `idle_in_transaction_session_timeout` | ms when configured accordingly | Controls sessions holding a transaction without executing commands |
| Business/request | HTTP/gRPC, job, or queue consumer deadline | Framework-dependent | Maximum time a request is allowed to occupy |

There is no single "total JDBC timeout" applying uniformly to every row in the table. For example, **query timeout does not bound pool connection borrow wait time**, and lock timeout does not bound a long-running compute query hitting no locks.

## 2. What to verify, instead of checking only whether the setter succeeded

A trustworthy test must answer at least six questions:

1. **Start point:** does the clock start on `getConnection()`, `executeQuery()`, `rs.next()`, or `commit()`?
2. **Origin:** did the timeout come from the client driver, DBMS, lock manager, connection pool, or request deadline?
3. **Measured duration:** did the command stop within a reasonable range, or keep running past the configured timeout?
4. **Signal:** was `SQLTimeoutException` thrown, an `SQLException` with a specific `SQLState`, a pool exception, or a network error?
5. **Post-error state:** must the transaction roll back; is `connection.isValid(...)` still true, and is reuse allowed?
6. **Data effect:** were changes canceled, left uncommitted, or possibly committed even though the client missed the reply?

A test that only writes:

```java
ps.setQueryTimeout(2);
assertEquals(2, ps.getQueryTimeout());
```

only proves the driver stores/reports back the configured value (if the API is supported). It **does not** prove the query was canceled after two seconds, the server stopped processing, locks were released, or the connection stayed clean.

## 3. Preparing a repeatable test environment

To observe timeouts without affecting real data:

- Use a **dedicated test database**, such as PostgreSQL in a container/lab, with appropriate schema and account privileges. Never deliberately stall or lock transactions in production.
- Record **Java version, JDBC driver version, DBMS version, connection-pool implementation/version**, timeout settings, and network setup. Results on H2 or a mock driver do not prove production PostgreSQL/MySQL behavior.
- Establish a **clear slowdown scenario** and a normal baseline control scenario. On PostgreSQL, `pg_sleep(...)` simulates slow server work; two connections contending on the same row simulate lock waiting.
- Measure using `System.nanoTime()` for **elapsed time** rather than wall-clock time which may jump. This clock reflects client-side Java elapsed time, not exact server execution time.
- Repeat multiple times within reasonable test bounds, accounting for warm-up, CPU load, GC, network jitter, slow CI workers, and driver/pool overhead. Never assert exact millisecond equality.
- Keep test query duration **significantly longer** than the tested timeout to distinguish canceled commands from commands completing on their own.
- Ensure an **external test deadline** prevents tests from hanging indefinitely. Test-runner timeouts do not replace cleaning up connections/DB state if the driver ignores cancellation.

Example configuration profile recorded alongside results:

```text
Java: 21
DBMS: PostgreSQL, version read from DatabaseMetaData
Driver: pgJDBC, version read from DatabaseMetaData
Pool: implementation/version read from application
autoCommit: true or false (state explicitly)
JDBC queryTimeout: 1 second
DB statement_timeout: read current_setting(...)
SQL: SELECT pg_sleep(...)
Timing source: System.nanoTime()
SQLState/vendor code: extracted from SQLException
Transaction/connection outcome: verified separately
```

Java 21 is an example only; code in this lesson works with Java versions compatible with the shown APIs. Before drawing conclusions, replace profile fields with the **actual** metadata of the system under test.

## 4. First probe: `Statement.setQueryTimeout(...)`

### 4.1. API contract meaning

`Statement.setQueryTimeout(int seconds)` requests the maximum seconds the driver allows a statement to execute. A value of `0` is defined by JDBC as **unlimited** execution time at this query-timeout layer; it does not disable server, network, or request timeouts.

`Statement.getQueryTimeout()` returns the value the driver currently reports back. `SQLTimeoutException` may be thrown when the driver detects a query timeout; however, drivers and DBMSs can also report another `SQLException` or a specific SQLSTATE. Record **exception class, SQLState, vendor code, and the entire exception chain**.

If the driver lacks the requested capability, `SQLFeatureNotSupportedException` or an equivalent error may occur. Never catch arbitrary exceptions and assume the query was canceled cleanly.

### 4.2. Java code measuring an intentionally slow query

Example using PostgreSQL's `SELECT pg_sleep(...)`. A 5-second sleep is much longer than a 1-second query timeout. The probe acquires a connection via `DataSource`, creates a `PreparedStatement`, and times `executeQuery()`:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.concurrent.TimeUnit;

public final class QueryTimeoutProbe {
    private QueryTimeoutProbe() {
    }

    public static void run(DataSource source) throws SQLException {
        String sql =
                "SELECT pg_sleep(CAST(? AS double precision))";

        try (Connection connection = source.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setDouble(1, 5.0);
            ps.setQueryTimeout(1);

            System.out.println("Requested query timeout: 1 s");
            System.out.println("Reported query timeout: "
                    + ps.getQueryTimeout() + " s");

            long started = System.nanoTime();

            try (ResultSet ignored = ps.executeQuery()) {
                long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                        System.nanoTime() - started);

                System.out.println("Query completed in "
                        + elapsedMs + " ms");
                // If the query finishes after ~5 seconds, timeout
                // did not behave as the test expected.
            } catch (SQLException error) {
                long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                        System.nanoTime() - started);

                System.out.println("Query failed after "
                        + elapsedMs + " ms");
                System.out.println("Exception type: "
                        + error.getClass().getName());
                System.out.println("SQLState: "
                        + error.getSQLState());
                System.out.println("Vendor code: "
                        + error.getErrorCode());

                // In an intentional probe, rethrow so the test runner
                // can verify the expected failure type.
                throw error;
            }
        }
    }
}
```

Invoke inside an integration test using a `DataSource` configured for PostgreSQL. When the test expects a timeout, catch the exception in the **test layer** and verify it reflects cancel/timeout rather than syntax or permission errors:

```java
// Inside @Test with a configured test dataSource:
long begin = System.nanoTime();

SQLException error = org.junit.jupiter.api.Assertions.assertThrows(
        SQLException.class,
        () -> QueryTimeoutProbe.run(dataSource));

long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
        System.nanoTime() - begin);

System.out.println("Test-level elapsed = " + elapsedMs + " ms");
System.out.println("SQLState = " + error.getSQLState());
```

Test-level measurement includes acquiring/closing the connection, so it does not match the `executeQuery()` timing inside the probe exactly. Those two measurements are intentionally distinct.

### 4.3. How to evaluate results

A satisfactory test verifies:

- The SQL command is clearly rejected or canceled due to timeout rather than running all 5 seconds normally.
- Elapsed time is near a reasonable timeout bound accounting for overhead, without demanding exactly `1000ms`.
- The exception carries a code and message matching the driver/DBMS; note any changes across driver versions.
- Connection/transaction cleanup runs per policy, and no server-side query continues holding resources unexpectedly.

**Never write rigid assertions like `elapsedMs == 1000`.** Even `elapsedMs < 1500` easily causes flaky tests on slow CI runners. Pick a tolerance window based on the gap between the 5-second baseline query and the 1-second timeout; if overloaded, report the run **inconclusive** rather than claiming JDBC is broken.

On PostgreSQL, statement cancellation commonly surfaces as SQLSTATE `57014` (*query_canceled*), though it must not be treated as the sole code for **all** JDBC timeout causes. A network timeout can carry a completely different code.

## 5. Distinguishing client query timeout from server `statement_timeout`

On PostgreSQL, `statement_timeout` limits statement execution duration per database rules. It is a **DBMS-side setting**, independent of Java's `Statement.setQueryTimeout(...)`.

Inspecting on the database side:

```sql
SHOW statement_timeout;

SELECT current_setting('statement_timeout');
```

You can use `SET LOCAL` to apply a timeout **only within one test transaction**, reducing the risk of leaving session state behind in a pooled connection:

```sql
BEGIN;
SET LOCAL statement_timeout = '800ms';
SELECT pg_sleep(5);
-- Expect statement to be canceled by PostgreSQL due to timeout.
ROLLBACK;
```

When `SELECT` is canceled inside a PostgreSQL transaction, subsequent statements normally do not run until the transaction is rolled back. In JDBC code, call `connection.rollback()` in the error branch rather than continuing to query on a failed transaction.

### 5.1. Java probing server-side timeout

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;

public final class ServerTimeoutProbe {
    private ServerTimeoutProbe() {}

    public static void run(DataSource source) throws SQLException {
        try (Connection connection = source.getConnection()) {
            connection.setAutoCommit(false);

            try {
                try (Statement st = connection.createStatement()) {
                    // PostgreSQL: applies only within current transaction.
                    st.execute("SET LOCAL statement_timeout = '800ms'");

                    // JDBC query timeout longer than server timeout
                    // to make observing server timeout easier.
                    st.setQueryTimeout(5);
                    st.executeQuery("SELECT pg_sleep(5)").close();
                }

                // If no timeout occurred (unexpected), end test
                // transaction cleanly.
                connection.rollback();

            } catch (SQLException failure) {
                System.out.println("Server probe SQLState: "
                        + failure.getSQLState());

                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }

                throw failure;
            }
        }
    }
}
```

This tests a statement canceled inside a transaction without touching business data. Another test can **reverse the ordering**: JDBC query timeout shorter than server timeout. The objective is to identify **which layer terminates first** and what error it reports, rather than guessing from setter values alone.

If a driver implements query timeout by sending a cancel request to the server, the observed exception may likewise be a server-emitted cancellation error. Relying solely on SQLSTATE or message cannot always tell **which side triggered the cancellation first**; add configuration metadata, logs, traces, and metrics.

### 5.2. Overlapping deadlines

Example:

```text
Request deadline                 3.0 s
Pool acquisition timeout         0.5 s
Statement.setQueryTimeout(...)   2.0 s
DB statement_timeout             1.5 s
Network timeout                  4.0 s
```

If a connection is available immediately and SQL runs long, the 1.5-second server timeout usually fires before the 2-second query timeout. However, if the request already spent 1.8 seconds before running SQL, the **request deadline** may expire first. Layer durations do not always add linearly, and how timeouts overlap depends on framework/driver implementation.

To diagnose failures, record **entry timestamps at each stage** rather than only total request duration.

## 6. Testing timeouts while waiting for locks

`pg_sleep` tests slow queries without data contention. It **does not represent all locking scenarios**. To test lock timeouts or deadlocks, you need at least two connections and a row of data.

Create a dedicated test table:

```sql
CREATE TABLE timeout_lab_items (
    id       BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL
);

INSERT INTO timeout_lab_items(id, quantity)
VALUES (1, 10);
```

Open two independent SQL sessions, **A** and **B**.

**Session A — holds a row lock inside a transaction:**

```sql
BEGIN;

SELECT id, quantity
FROM timeout_lab_items
WHERE id = 1
FOR UPDATE;

-- Keep transaction open while session B runs.
-- At end of test: ROLLBACK;
```

**Session B — requests UPDATE on the same row, bounding wait time:**

```sql
BEGIN;

SET LOCAL lock_timeout = '800ms';

UPDATE timeout_lab_items
SET quantity = quantity - 1
WHERE id = 1;

-- On timeout: expect lock-wait error.
ROLLBACK;
```

Then return to **Session A** and run `ROLLBACK;` to release the lock.

In PostgreSQL, lock timeout typically reports SQLSTATE `55P03` (*lock_not_available*). If a shorter `statement_timeout` is also active, statement timeout can trigger first and mask the lock-wait error. Therefore, configure **lock timeout shorter than statement timeout** and record both values.

### What to verify in lock-wait tests

1. A actually holds the lock on the target row before B runs. If A already committed or rolled back, B succeeds immediately and the test proves nothing.
2. B is blocked **by the lock**, not a slow query due to a large table or missing index.
3. B's exception matches the DBMS error type, and wait duration falls within a reasonable range.
4. B ends its failed transaction with rollback; A also rolls back in `finally`/cleanup.
5. After the test, no connection holds locks or sits idle in transaction, and the pool returns to normal.
6. Re-run a control test when A **does not hold the lock**; B's `UPDATE` must succeed normally.

With MySQL InnoDB, `innodb_lock_wait_timeout` differs from PostgreSQL: under default settings, usually **only the statement rolls back** after lock wait timeout, not the whole transaction. JDBC applications should proactively roll back **the entire business transaction** unless continuing from partial state is explicitly intended. Deadlocks also have separate abort rules.

**Do not apply SQLSTATE `55P03` as a universal rule across all DBMSs.** Use the appropriate vendor error code, SQLSTATE, configuration, and DB state.

## 7. How does testing `Statement.cancel()` differ from timeout?

`Statement.cancel()` is a command **requesting cancellation of a running statement**; it does not set a timer itself. JDBC allows calling cancel, usually from **another thread** while the SQL-executing thread is blocked.

```text
Query thread                         Coordinator thread
     |                                      |
     |  statement.executeQuery()            |
     |  (SQL runs slowly)                   |
     |                                      |  user clicks Cancel
     |<-------------- statement.cancel() ---|
     |                                      |
     |  May throw SQLException              |
     |  or finish before cancel             |
     |                                      |
     v                                      v
  Cleanup                             Record outcome
```

Notes:

- `cancel()` may fail, be unsupported, or send a cancel request that the DB still takes time to process.
- If the statement finishes just before `cancel()` is processed, canceling may **produce no exception**.
- `cancel()` does not equate to `Connection.rollback()`. If the transaction is in an error state or partially updated, the transaction owner must still decide rollback.
- The exception from cancel may be a general `SQLException` or carry a DBMS SQLSTATE; do not assume it must be `SQLTimeoutException`.
- A JDBC statement and connection are generally not objects for multiple threads to run concurrent SQL freely. Calling **`Statement.cancel()` from a coordinator thread** is the API-intended exception; do not take it as proof that all JDBC methods are thread-safe.

### 7.1. Coordinated cancel probe

In an integration test, structure it as follows:

1. Thread A borrows its own connection, creates a `Statement`, and shares **the statement reference solely for cancellation**.
2. Thread A begins `executeQuery("SELECT pg_sleep(10)")`.
3. Thread B confirms A reached the execute step (e.g., via `CountDownLatch`) and calls `statement.cancel()` after a short controlled delay.
4. Thread A collects the outcome: exception, completion duration, SQLState, and transaction state; closes statement/connection in `finally`.
5. Test verifies A does not hang forever and does not leave the statement running on the server. If cancel fails to take effect on a required driver, treat it as a **limitation to resolve**, not something to ignore.

Illustrative coordination code:

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public static void exerciseCancel(javax.sql.DataSource source)
        throws Exception {

    ExecutorService worker = Executors.newSingleThreadExecutor();
    CountDownLatch ready = new CountDownLatch(1);
    AtomicReference<Statement> active = new AtomicReference<>();

    Future<?> operation = worker.submit(() -> {
        try (Connection connection = source.getConnection();
             Statement st = connection.createStatement()) {

            active.set(st);
            ready.countDown();

            // Use PostgreSQL lab to create a sufficiently long statement.
            st.execute("SELECT pg_sleep(10)");

        } catch (SQLException error) {
            System.out.println("Worker SQLState="
                    + error.getSQLState());
        }
    });

    try {
        if (!ready.await(3, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "Worker did not create statement");
        }

        // Allow a short window for the query to begin.
        // This is not strict synchronization with server start time.
        Thread.sleep(250);

        Statement st = active.get();
        if (st != null && !st.isClosed()) {
            st.cancel();
        }

        // Future timeout only protects the test thread:
        // it DOES NOT prove server-side SQL stopped.
        operation.get(5, TimeUnit.SECONDS);

    } finally {
        operation.cancel(true);
        worker.shutdownNow();
    }
}
```

This is a **practice snippet** meant inside a test class with proper imports, not a complete cancellation library. `Future.cancel(true)` and `ExecutorService.shutdownNow()` send Java thread interrupts, yet **do not guarantee** the JDBC query is canceled, connection closed immediately, or server stopped executing. When a test exceeds its deadline, have independent resource management and DB-side inspection; never let tests run forever in an uncancelable driver thread.

Because a race exists between when the statement begins running and when cancel arrives, repeat the test several times and classify **cancel succeeded**, **query finished before cancel**, **cancel unsupported**, **timeout/hang**. Never treat every fast completion as proof cancel succeeded.

## 8. Testing `Connection.setNetworkTimeout(...)`

`Connection.setNetworkTimeout(Executor executor, int milliseconds)` configures a timeout for connection network operations per driver capability. This is **not** an alternative spelling of `Statement.setQueryTimeout(...)`.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class NetworkTimeoutProbe {
    private NetworkTimeoutProbe() {
    }

    public static void showConfiguredValue(DataSource source)
            throws SQLException {

        ExecutorService timeoutExecutor =
                Executors.newSingleThreadExecutor();

        try (Connection connection = source.getConnection()) {
            connection.setNetworkTimeout(timeoutExecutor, 2_000);

            System.out.println("Network timeout (ms) = "
                    + connection.getNetworkTimeout());

        } finally {
            timeoutExecutor.shutdownNow();
        }
    }
}
```

This method only checks **setting and reading back** the 2,000 ms value. It **does not** test a real network timeout.

To test network behavior, create a test-controlled condition: a network proxy that delays or drops responses, a test DB temporarily network-partitioned, or TCP-level fault injection. A long `pg_sleep` can sometimes exercise socket reads, yet does not rigorously prove the driver's **network timeout** type; drivers implement cancellation and streaming differently.

Record:

- Network timeout reported back by `getNetworkTimeout()`.
- Time from JDBC call to exception.
- Exception class, SQLState, vendor code, and cause chain.
- `connection.isClosed()` and `connection.isValid(...)` status, if safely inspectable.
- Whether the pool evicts the broken connection and issues a fresh healthy one.
- Whether uncommitted transactions, locks, or partial SQL remain on the DB.

Under the JDBC contract, a network timeout may cause the driver to mark the connection unusable and close it to release resources. **Never return a connection with uncertain network status to business flows as if still clean.** Let the pool evict/replace it via the implementation's API.

## 9. Connection borrow timeout and login timeout

### 9.1. Pool connection wait timeout

An HTTP request can stall right at `dataSource.getConnection()` because the pool has no free connections. At this point `Statement.setQueryTimeout(...)` **does not apply**, because no statement has even been created.

Simple test:

- Configure a **test-dedicated pool** with max 1 available connection and an acquisition timeout, e.g., around 500 ms.
- Borrow A and keep it open.
- Attempt to borrow B while A is still held.
- Measure wait duration and the implementation's exception type.
- Return A, try borrowing C, and verify the pool recovers normally.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.concurrent.TimeUnit;

public static void probePoolAcquisition(DataSource testPool)
        throws SQLException {

    // Test condition: pool has max 1 connection
    // and borrow wait timeout is configured separately.
    try (Connection held = testPool.getConnection()) {
        long started = System.nanoTime();

        try (Connection unexpected = testPool.getConnection()) {
            System.out.println(
                    "Pool granted a second connection; review test configuration");
        } catch (SQLException error) {
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started);

            System.out.println("Pool wait = " + elapsedMs + " ms");
            System.out.println("Exception = " + error);
        }
    }
}
```

Some pools throw `SQLException`, while some frameworks wrap it in custom exceptions. The example catches `SQLException` merely to illustrate JDBC; real test suites must classify per the pool in use and not treat every `SQLException` as a timeout. **Never run pool-exhaustion tests against a pool serving live users.**

### 9.2. `DataSource.setLoginTimeout(...)`

`DataSource.setLoginTimeout(int seconds)` and `DriverManager.setLoginTimeout(int seconds)` govern connection establishment, not waiting for a **pool-managed** connection to become idle.

Across drivers and pools, login timeout applies differently or requires separate properties. Do not treat `dataSource.setLoginTimeout(1)` as the standard way to set acquisition timeout on every pool. Verify setter/getter, controlled login-failure scenarios, and real results on your provider.

Auth errors caused by bad passwords or missing privileges generally **will not succeed via infinite retries**. Do not use auth errors as timeout probes unless testing explicit error classification.

## 10. Timeouts inside a transaction: what was committed?

This is the most critical check when deciding whether a test **PASSES** for data integrity.

Suppose a transaction has two steps:

```java
connection.setAutoCommit(false);

try {
    debitAccount(connection, fromId, amount);
    updateDestination(connection, toId, amount); // may time out
    connection.commit();
} catch (SQLException failure) {
    connection.rollback();
    throw failure;
}
```

The snippet above is a **condensed pattern** for explanation; production code needs `try-with-resources`, rollback-failure handling, and distinguishing uncertain commit outcomes. When the second step times out, the first step **may already have run** though not committed. With a rollbackable transaction and still-usable connection, rollback must undo the prior change as well.

However:

- On PostgreSQL, an SQL error inside a transaction normally puts the transaction in an error state until `rollback()`.
- On MySQL InnoDB, lock wait timeout may cancel only the statement under default settings. Without rolling back the whole transaction, earlier statements can survive and even get committed.
- Some driver/socket timeouts render **the connection unusable**, causing `rollback()` to throw too. Record that error and do not assume data was undone.
- If timeout or connection loss occurs during or after `commit()`, **final state may be unknown**: the DBMS may have committed while the reply was lost.

When commit is uncertain, the safe handling uses a stable business request identifier (`request_id`), idempotency design, and outcome lookup/reconciliation before retrying. Never blindly retry the whole transaction solely because `SQLTimeoutException` or `SQLTransientConnectionException` occurred.

### 10.1. Pattern for handling rollback while preserving original error

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        // Execute DML/SELECT within one transaction.
        // ...
        connection.commit();

    } catch (SQLException | RuntimeException original) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            original.addSuppressed(rollbackFailure);
        }
        throw original;
    }
}
```

**Retry only** when there is sufficient evidence the old transaction did not commit, external non-DB side effects are safe, the failure is genuinely retriable, and attempt count is capped. Timeout by itself is not a license to retry.

### 10.2. Do not blindly reset connection after timeout

After a timeout, especially a network timeout, do not call `setAutoCommit(true)` and reuse the connection as if the transaction was surely aborted. Under the JDBC contract, toggling `autoCommit` from `false` to `true` while a transaction is active can commit that transaction. If rollback or validation fails, the pool must discard or quarantine the physical connection per supported mechanisms.

## 11. Server state can differ from client state

An HTTP request timing out does not mean the database server stopped the query. Likewise, `Future.cancel(true)` does not guarantee the JDBC thread stopped waiting on the socket, and a driver reporting a timeout does not always prove the server released locks.

In a PostgreSQL test environment, you can inspect session activity with appropriate tools and permissions:

```sql
SELECT pid,
       state,
       wait_event_type,
       wait_event,
       query_start,
       xact_start
FROM pg_stat_activity
WHERE datname = current_database();
```

Filter/identify test connections via a dedicated `application_name` or controlled labeling. Do not rely on SQL text in logs to self-identify if doing so risks exposing sensitive data.

On a borrowed connection, you can query `SELECT pg_backend_pid()` to record **the backend PID at that moment**, helping correlate with server activity. PIDs can change when the pool reconnects; never use it as a business ID or permanent global ID.

Things to inspect after a timeout:

- Is the old statement still in `active` state?
- Is the connection `idle in transaction`?
- Is there still `wait_event_type='Lock'` or a waiting lock on the test row?
- Did the database receive cancel/session-close, or did only the client stop waiting?
- Did the pool return the connection to idle while the server still held a transaction?

If activity views update slowly, wait within bounded limits and controlled test conditions. Never kill production backends to "clean up a test".

## 12. Configuring and testing timeouts in pooled environments

Pools generally have at least three separate timeout groups:

1. **Acquisition/borrow timeout:** waiting for an available connection.
2. **Idle/max lifetime:** how long a connection stays idle or lives maximally before pool replacement.
3. **Validation/health-check timeout:** time allowed to test whether a connection is usable.

These timeouts do not replace `Statement.setQueryTimeout(...)` and do not eliminate long-running queries. `Connection.isValid(timeoutSeconds)` also only checks whether the connection appears alive to the driver; **it does not prove the session is clean, the transaction rolled back, or no old SQL remains on the server**.

A proper pool test should:

- Measure borrow timeout when all pool connections are occupied.
- Measure query timeout once a connection is borrowed.
- Inject controlled network errors and verify the connection is evicted or safely recovered.
- Verify that after a timeout, the next borrower gets baseline `autoCommit`, isolation, schema, and session settings.
- Never leave an open `Statement` or `ResultSet` holding a connection longer than needed.
- Ensure no dangling transactions or leaked locks remain when tests finish.

Never assume `DataSource.setLoginTimeout(...)` simultaneously configures all pool timeouts. Acquisition timeout property names and units vary across pool products.

## 13. Building a comparable test-result matrix across drivers

After each scenario, record a row showing both **expected** and **actual**:

| Field to record | Lab example | Reason |
|---|---|---|
| Driver/DBMS/pool version | Read via `DatabaseMetaData` and app config | Distinguish behavioral changes across environments |
| Scenario | `query_timeout_pg_sleep` | Avoid conflating slow query with locks or network |
| Requested timeout | 1,000 ms equal to 1 s in appropriate API | Clarify unit and intent |
| Active server-side timeout | `statement_timeout=0` or read-back setting | Avoid another layer firing earlier |
| Time measured | E.g., roughly 1.1 s | Empirical metric, not rounded into a promise |
| Exception class | `SQLException`/`SQLTimeoutException`/... | Classify per API |
| SQLState and vendor code | E.g., `57014` on PostgreSQL cancellation | Diagnose per DBMS |
| Stage | Borrow / execute / fetch / commit | Identify measured scope |
| Transaction outcome | Rollback confirmed / commit succeeded / unknown | Inform retry decision |
| Connection after error | Usable / closed / must evict | Prevent returning broken connections to pool |
| Server-side cleanup | Query/lock gone / still active | Verify timeout actually freed resources |
| Repetitions | 5 runs in lab | Detect races/flaky behavior |

**Do not artificially "normalize" SQLState.** For instance, `57014` on PostgreSQL signals a canceled query, yet can stem from `statement_timeout`, client cancel, or another cause. Only combining timing, configuration, and observed traces identifies which mechanism triggered it.

## 14. Error classification and retry decisions

After a timeout, distinguish:

| Error/event | Can retry? | Conditions |
|---|---|---|
| Cannot acquire connection because pool is temporarily busy | Can retry **borrow** | Bounded attempts, deadline; no transaction started |
| PostgreSQL `statement_timeout` before commit | May retry whole transaction in certain flows | After clear rollback/abort; transient cause; idempotent, with backoff |
| Lock timeout before commit | Depends on DBMS and business logic | Roll back whole transaction per policy; do not rerun only the failed statement |
| SQL syntax error, missing privileges | Never retry blindly | Fix SQL/configuration |
| User-requested `Statement.cancel()` | Usually **do not auto-retry** | Respect user cancel intent, clean up transaction |
| Network timeout during commit | **Never retry blindly** | Verify outcome via request ID/reconciliation |
| HTTP timeout after server already committed | Must not assume work never ran | API idempotency, read business state |
| Timeout while fetching results | Do not auto-rerun all DML | Check transaction and commit outcome; clean up resources |

Base retry conditions on **failure stage**, not exception class alone. Some transient errors allow retrying a transaction, yet only after ensuring **the entire business unit of work** can run again without duplicate side effects. For email, queues, or external payment APIs outside the DB, consider transactional outbox, idempotency keys, or compensation flows.

## 15. Common sources of skew and flaky tests

### 15.1. Timeout smaller than actual resolution

Setting a timeout of a few milliseconds on an API that accepts only **whole seconds** can round or fail. `Statement.setQueryTimeout(int)` takes **seconds**, whereas `Connection.setNetworkTimeout(..., int)` takes **milliseconds**. Never convert units by guesswork.

### 15.2. Server timeout fires earlier

If `statement_timeout='500ms'` while JDBC query timeout is 2 seconds, cancellation before 2 seconds does not prove JDBC query timeout works. Test one layer in isolation at a time, then test overlapping layers.

### 15.3. `pg_sleep` does not represent lock waits or dropped networks

A DB sleep query cancels cleanly yet does not reflect hung sockets or an unreleased row lock. Each failure mode needs its own scenario.

### 15.4. Judging pass solely on exception presence

An `SQLException` might mean a missing table, syntax error, or revoked permissions. Check `SQLState`, stage, message (without brittle exact-text coupling), elapsed time, and server/transaction state.

### 15.5. Overly tight clock assertions

CI experiences scheduler delays, VM load, GC pauses, and network jitter. If query timeout is 1 second and baseline SQL sleeps 5 seconds, pick a wide enough tolerance band to distinguish the two rather than asserting exactly 1000 ms. On excessively noisy runners, mark the test inconclusive rather than loosening thresholds until it always passes.

### 15.6. Using test-runner interrupts instead of JDBC cancel

An interrupted test thread does not mean the driver sent `Statement.cancel()`. `assertTimeoutPreemptively(...)` or `Future.cancel(true)` mainly limits/interrupts the thread in Java; the driver may keep waiting for data. Actively verify cleanup and isolate tests when drivers hang.

### 15.7. Failing to clean up locks or connections after tests

A lock-timeout test failing before `ROLLBACK` can cause subsequent tests to fail. Use `finally`/`try-with-resources`, roll back both transactions, close handles, and inspect test sessions still holding locks.

### 15.8. Accidentally mutating pooled session state long-term

Session-level `SET statement_timeout='1s'` can outlive commit and affect the next borrower. In PostgreSQL, prefer `SET LOCAL` inside the test transaction; if plain `SET` is unavoidable, reset explicitly or discard the test connection. Never assume the pool notices arbitrary `SET` commands.

## 16. Minimal integration test suite

A JDBC timeout test suite should cover **positive**, **negative**, and **recovery scenarios**:

| Test ID | Condition | What to verify |
|---|---|---|
| T01 | `SELECT 1`, no contention | Query completes, no false timeout |
| T02 | `setQueryTimeout(1)` + `pg_sleep(5)` | Query canceled before sleep finishes; record exception/elapsed |
| T03 | Long JDBC query timeout, short DB `statement_timeout` | Observe server-side timeout failure, transaction rollback |
| T04 | Two connections, A holds row lock, B has `lock_timeout` | B times out waiting for lock; both A and B clean up transactions |
| T05 | A held lock, B runs uncontended after A rolls back | B's query succeeds; establishes control scenario |
| T06 | `Statement.cancel()` on running query | Does not hang; classify success/race/unsupported |
| T07 | Pool max 1, hold connection A and borrow B | Pool borrow timeout occurs, not confused with query timeout |
| T08 | Network proxy induces delay/drop | Connection network timeout or driver error, connection state handled |
| T09 | DML before timed-out query in one transaction | Rollback undoes all uncommitted changes |
| T10 | Lost reply on `commit()` under fault injection | No blind retry; reconcile via `request_id` |
| T11 | Rollback throws due to network failure | Original error preserved, connection not reused as clean |
| T12 | Return connection after timeout and borrow again | Pool restores baseline or replaces physical connection |
| T13 | Driver or DBMS minor version upgrade | Rerun matrix, document meaningful differences |
| T14 | HTTP deadline expires before JDBC timeout | Do not claim server stopped automatically; test cleanup/cancellation |

Not every scenario must run on every CI commit if some require proxies or complex fault injection. Split into **fast tests** and **isolated nightly/chaos tests**. However, critical scenarios around uncertain commits and connection recovery must be verified before deploying high-risk business features.

## 17. Designing a practical test harness

You can organize tests into three groups:

**Group A — JDBC/API and SQL execution time:** use a test `DataSource`, `pg_sleep`, `setQueryTimeout`, `setQueryTimeout(0)` in controlled scopes, `setFetchSize` if probing fetches, and record full exceptions/elapsed times.

**Group B — Concurrency/locking/transactions:** use two separate connections, `CountDownLatch` or SQL session coordination to reproduce lock waits deterministically, then roll back both. Verify DML atomicity when one step times out.

**Group C — Network and recovery:** use a network proxy/fault injection, bound connection count and test lifetimes, inspect pool/DB activity; verify broken connections are not reused unchecked, plus reconciliation under ambiguous commits.

A shared helper for printing error traces in tests:

```java
import java.sql.SQLException;

public final class SqlErrorTrace {
    private SqlErrorTrace() {
    }

    public static void print(SQLException original) {
        for (SQLException current = original;
             current != null;
             current = current.getNextException()) {

            System.out.println(
                    current.getClass().getSimpleName()
                    + " | SQLState=" + current.getSQLState()
                    + " | vendor=" + current.getErrorCode()
                    + " | message=" + current.getMessage());
        }
    }
}
```

If an exception wraps an outer cause or has suppressed rollback exceptions, record `getCause()` and `getSuppressed()` during diagnosis. In production, never log URLs containing credentials, customer data, or SQL containing sensitive values.

### Which measurements should be compared?

- **Client elapsed:** from before `executeQuery()` until return/exception.
- **Request elapsed:** from request start until response finishes.
- **Pool acquisition time:** `getConnection()` duration alone.
- **DB execution/wait time:** from DB logs/metrics/tracing, not inferred solely from client elapsed.
- **Cleanup time:** from receiving timeout until transaction closes and pool holds safe connections.
- **Success/error rates:** completed, timed out, canceled, connection errors, unhonored timeouts.

Evaluate **data correctness**, not just latency. A fast-failing timeout test that leaves a half-open transaction is not a passing result.

## 18. Pre-production checklist for timeouts and cancellation

1. Did you distinguish **pool borrow, login, query, network, DB, lock timeouts, and business deadlines**?
2. Did you verify **units** of each setting (seconds vs milliseconds) and record actual values?
3. Was `setQueryTimeout(...)` verified on the **real driver/DBMS**, not just via `getQueryTimeout()`?
4. Did you test **slow queries, lock waits, DB timeouts, active cancel, and network errors** as separate scenarios?
5. Are exception class, SQLState, vendor code, failure stage, and elapsed recorded instead of grepping a message string?
6. After a timeout, did you verify **transaction rollback, final data, locks, and connection state**?
7. When `rollback()` or network operations fail, are untrustworthy connections prevented from reuse?
8. When commit is uncertain, do you have **idempotency keys/reconciliation** instead of blind business retries?
9. Do tests include **positive controls**, CI-safe tolerance bands, deadlines, and independent cleanup?
10. Do you track behavioral differences across Java, driver, DBMS, or pool upgrades?

## Key takeaways

- **Timeouts are behaviors to verify**, not merely setters called without error.
- `Statement.setQueryTimeout(...)` uses **seconds**, `Connection.setNetworkTimeout(...)` uses **milliseconds**; pools, DBs, and requests have separate deadlines.
- `Statement.cancel()` is a **best-effort cancel request per driver/DBMS capability**, not automatic transaction rollback.
- `SQLTimeoutException` and SQLSTATE are only **clues**; combine stage, timing, logs, and server state to pinpoint root causes.
- **Post-timeout transaction and connection states vary across DBMSs/drivers**; rollback and resource cleanup must be verified empirically.
- **Lost response at commit does not prove commit failed.** Never retry blindly when business effects risk duplication.
- A valid test must prove **bounded time, cleaned-up resources, and accurate final data**.

By testing systematically from pool to driver, network, and DBMS, a JDBC application can pick sound time limits, catch cross-environment differences before deployment, and handle query cancellation without sacrificing data consistency.
