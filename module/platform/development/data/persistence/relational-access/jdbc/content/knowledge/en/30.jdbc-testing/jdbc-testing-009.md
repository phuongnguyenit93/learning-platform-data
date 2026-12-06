# Testing Timeouts, Cancellation, and Connection Drops

## 1. Why Must JDBC Be Tested When the Path Is Unfavorable?

In a Java application using **JDBC**, most CRUD tests start with fixture data, execute SQL via `DataSource`, `Connection`, and `PreparedStatement`, and verify outcomes via `ResultSet`. While necessary, these tests fall short for long-running systems under real load.

When a database slows down, the network drops, or a user cancels a request, the program faces harder scenarios:

- A `SELECT` query waits longer than permitted.
- `PreparedStatement.executeUpdate()` times out while the DB is writing.
- A user clicks "Cancel," yet the Java worker stays blocked inside `ResultSet.next()`.
- `Future.cancel(true)` reports canceled, even though the SQL query on the server keeps running.
- `Statement.cancel()` is invoked from another thread, arriving after the command already completed.
- The socket disconnects before, during, or right after `Connection.commit()`.
- A broken connection returns to the pool and causes subsequent requests to fail.
- The program retries an unsafe write operation and accidentally creates duplicate data.

**Testing timeouts, cancellation, and connection drops** asks more than "did it throw `SQLException`?". Good tests verify **business semantics, transaction boundaries, resource release, and recovery policies**.

After this lesson, you will know how to:

1. Separate timeout layers and pick matching test cases.
2. Build JDBC tests against a real database paired with unit tests for coordination logic.
3. Induce slow statements safely and verify `setQueryTimeout()` without depending on exact wall-clock timing.
4. Cancel statements via `Statement.cancel()` and distinguish it from `Thread.interrupt()`/`Future.cancel(true)`.
5. Inject network faults, detect unusable connections, and inspect the pool.
6. Verify rollbacks, unknown commit outcomes, and retry/idempotency mechanisms.
7. Maintain a repeatable test matrix when upgrading JDBC drivers, DBs, or connection pools.

## 2. Asking the Right Question for Each Timeout Layer

There is no single "JDBC timeout" covering every stage. A request can wait to borrow a connection from a pool, perform a TLS handshake, wait on a DB lock, execute SQL, fetch rows, or commit.

| Stage | Common Tool / Property | Fault to Simulate | What Must Be Verified |
|---|---|---|---|
| Borrowing from pool | Pool borrow/acquisition timeout | Pool exhausted of idle connections | Request stops waiting within bounded time; never spawns unbounded connections |
| Opening connection & login | `DataSource.setLoginTimeout()` or driver connect timeout | Unreachable endpoint / refused connection | Errors within configured limit; credentials never logged |
| SQL execution | `Statement.setQueryTimeout(seconds)` | Long query or lock wait | Command stops/errors per driver; resources cleaned up |
| Network reads | `Connection.setNetworkTimeout(executor, ms)`, driver socket timeout | Slow network or packet loss | Does not hang forever; broken connection evicted |
| Server-side lock waits | DB lock timeout or statement timeout | Another transaction holds a lock long-term | Distinguish lock waits from CPU-slow queries |
| Application-side waiting | Request deadline, `Future.get(timeout, unit)` | HTTP deadline expired or user canceled | Never equate client wait expiration with SQL termination |
| Transaction commit | Network timeout, connection loss, server crash | Lost response during `commit()` | Never assume commit or rollback when outcome is indeterminate |

For instance:

```java
statement.setQueryTimeout(3); // Seconds, Statement level.
```

differs from:

```java
connection.setNetworkTimeout(managedExecutor, 3000); // Milliseconds.
```

`setQueryTimeout(0)` normally means unlimited query timeout, **not a 0-second wait**. `Connection.setNetworkTimeout()` may be unsupported by a driver or render the connection unusable after firing. In pooled applications, configuring these belongs to the physical connection owner.

**Test contract:** never write simply "times out after three seconds." Specify **which timeout**, the stage, worker state, connection state, transaction outcome, and the upper time limit of the test itself.

## 3. Separating Unit Tests and Integration Tests

Unit tests with mocks/fakes work well for service-layer decisions:

- When a cancellation signal arrives, does coordination mark the request canceled?
- When the repository throws, does the service route the transaction into rollback?
- When commit status is unknown, does the service avoid automatic DML retries?
- When a retryable error code arrives, does the retry loop enforce a max attempt count?

However, a mocked `PreparedStatement` cannot prove:

- That the driver actually sends a `cancel()` request to the database.
- Whether `SQLTimeoutException` or a generic `SQLException` is thrown.
- Whether the driver blocks inside `ResultSet.next()` or `Connection.commit()` when the network drops.
- Whether the driver/pool closes or evicts unhealthy connections.
- Whether the DB transaction committed, rolled back, or remains active.

Therefore, you need **real-DB integration tests** using the exact driver family and deployment topology. Embedded or fake databases may not mirror target lock, socket, and cancel behavior.

### Test Environment Model

```mermaid
flowchart LR
    Test["JUnit 5 / test runner"] --> App["JDBC Repository"]
    App --> Pool["DataSource / connection pool"]
    Pool --> Proxy["Network fault proxy, if needed"]
    Proxy --> DB["Test database"]
    Test -. "Control disconnects / latency" .-> Proxy
    Test -. "Hold locks / inspect state" .-> DB
    App --> Log["Safe metrics & logs"]
```

You can run the database in a dedicated test container; PostgreSQL and pgJDBC work well for demonstrating `pg_sleep()`, `pg_stat_activity`, and cancellation SQLStates. Most principles carry over to MySQL, SQL Server, or other DBs, though **delay syntax and error reporting are DB-specific**.

Never run long `pg_sleep()` calls, lock tables, or cut networks on a production database. Never use real DBA credentials for connection-breaking tests.

## 4. Preparing Fixtures and Criteria to Prevent Flaky Tests

A test suite can fail unpredictably if worker threads have not started yet, CI timings differ from developer laptops, or connections are shared across cases.

Before writing tests, establish:

| Component | Design Rule |
|---|---|
| Database | Dedicated test instance/schema, with data created and cleaned per test |
| Connections | Each actor owns its own connection; never share one connection across unrelated probes |
| Statements | Create fresh per cancellation test; never reuse after `cancel()` |
| Thread synchronization | Use `CountDownLatch`, `Future`, and server state checks when needed; avoid guessing state with `Thread.sleep()` |
| Test deadline | Overall limit larger than expected query timeout, preventing workers from running forever |
| Assertions | Check outcome category, transaction state, resources, and server evidence—not just exception class |
| Load-inducing SQL | Controlled slow reads or locks on test rows; never scan production tables |
| Network faults | Proxy targeting only test endpoints/connections; separate immediate resets from blackholes |
| Secrets | Test credentials only; never print passwords or full JDBC URLs to logs |

### Timestamps to Collect

```text
requestStarted
connectionBorrowStarted / connectionBorrowFinished
statementExecuteStarted
cancelRequested
statementReturnedOrThrew
transactionEnded
connectionClosedOrInvalidated
workerTerminated
```

Use `System.nanoTime()` to measure **elapsed durations**, never `System.currentTimeMillis()`, which shifts under clock adjustments. Test deadlines must leave headroom beyond the query timeout: CI, JVM scheduling, DB load, and networking all add jitter.

## 5. Testing Query Timeout with PostgreSQL and JUnit 5

PostgreSQL provides `pg_sleep(seconds)` for generating controlled slow queries. This is a **PostgreSQL-specific function**, not standard SQL or JDBC.

The JUnit 5 example below assumes `org.junit.jupiter:junit-jupiter` and the PostgreSQL JDBC driver are configured. Connection details come from test environment variables:

```text
TEST_PG_JDBC_URL
TEST_PG_JDBC_USER
TEST_PG_JDBC_PASSWORD
```

Never place real credentials in source code or public CI logs.

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

import static org.junit.jupiter.api.Assertions.*;

class PgQueryTimeoutIT {
    private Connection openTestConnection() throws SQLException {
        String url = System.getenv("TEST_PG_JDBC_URL");
        String username = System.getenv("TEST_PG_JDBC_USER");
        String password = System.getenv("TEST_PG_JDBC_PASSWORD");
        Assumptions.assumeTrue(
                url != null && url.startsWith("jdbc:postgresql:")
                        && username != null && password != null,
                "Requires an isolated PostgreSQL test database");
        return DriverManager.getConnection(url, username, password);
    }

    @Test
    @Timeout(20) // Total JUnit test bound; not a JDBC timeout.
    void slowStatementIsInterruptedByQueryTimeout() throws Exception {
        try (Connection connection = openTestConnection();
             PreparedStatement ps = connection.prepareStatement(
                     "SELECT pg_sleep(?)")) {
            ps.setDouble(1, 8.0);
            ps.setQueryTimeout(1);

            // Measure execution only, excluding connection open time.
            long startedAt = System.nanoTime();
            SQLException error = assertThrows(
                    SQLException.class, ps::execute);

            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - startedAt);
            assertTrue(elapsedMs < 10_000,
                    "JDBC execution did not honor a practical upper bound");

            // pgJDBC/PostgreSQL typically reports 57014 for query canceled.
            // This is NOT a universal rule across all JDBC drivers.
            assertEquals("57014", error.getSQLState());
        }
    }
}
```

**Interpreting results properly:**

1. `setQueryTimeout(1)` asks the driver to time out the statement; the test expects it to abort well before `pg_sleep(8)`.
2. `@Timeout(20)` only bounds JUnit execution; it does not prove SQL stopped on the DB when the JUnit thread exits.
3. Drivers may throw `SQLTimeoutException` or another `SQLException` subclass. This example **intentionally asserts PostgreSQL's SQLState** in a known pgJDBC setup; when switching drivers, adjust expectations per driver contract.
4. Pick upper bounds wide enough not to flake from normal scheduling jitter. Never assert "exactly 1,000 ms."
5. `try-with-resources` closes `PreparedStatement` and `Connection` along all paths. To verify whether a post-timeout connection stays usable, write a dedicated test and let the pool/driver govern reuse.

A common mistake is writing only:

```java
assertThrows(SQLException.class, ps::execute);
```

That is too weak without classification: bad SQL, bad credentials, dropped networks, or missing permissions also throw `SQLException`. First ensure you connected to the intended DB type with valid SQL and an established connection.

## 6. Testing Lock Waits to Distinguish Query Timeout from Lock Timeout

`pg_sleep()` tests slow CPU/sleep queries, whereas in real JDBC systems an `UPDATE` often stalls simply because it is **waiting on a lock**. Include a scenario using two independent connections:

1. Connection A starts a transaction, locks a test row with `SELECT ... FOR UPDATE`, and **does not commit**.
2. Connection B runs an `UPDATE` on that same row with `setQueryTimeout()`.
3. Verify B waits or times out/cancels while A holds the lock.
4. End A via `rollback()` or `commit()`, then confirm no dangling locks remain.
5. Re-read the row to check for unintended changes.

Setup example:

```sql
CREATE TABLE jdbc_fault_test (
    id      BIGINT PRIMARY KEY,
    counter INTEGER NOT NULL
);

INSERT INTO jdbc_fault_test (id, counter)
VALUES (1, 0);
```

On connection A:

```java
connectionA.setAutoCommit(false);
try (PreparedStatement ps = connectionA.prepareStatement(
        "SELECT id FROM jdbc_fault_test WHERE id = ? FOR UPDATE")) {
    ps.setLong(1, 1L);
    try (java.sql.ResultSet rs = ps.executeQuery()) {
        if (!rs.next()) {
            throw new java.sql.SQLException("Missing fixture row");
        }
    }
}
// Keep transaction A open while B starts waiting on the lock.
```

On connection B:

```java
try (PreparedStatement ps = connectionB.prepareStatement(
        "UPDATE jdbc_fault_test SET counter = counter + 1 WHERE id = ?")) {
    ps.setLong(1, 1L);
    ps.setQueryTimeout(2);
    ps.executeUpdate(); // May time out while A holds the lock.
}
```

These illustrate **two blocks within one test fixture**, not two operations run sequentially on one thread. If B runs **after** A rolls back, no lock wait occurs. Use `CountDownLatch` or two-worker coordination to enforce ordering.

In PostgreSQL, a monitoring connection can observe `pg_stat_activity.wait_event_type = 'Lock'` for session B if the test role has permission. Observing server state gives stronger proof for "canceled while lock-waiting" than calling `Thread.sleep(200)` and hoping the worker blocked.

**Never assume B's timeout rolled back A's transaction.** A and B are separate connections with separate transactions. The fixture must always terminate transaction A in `finally`, even when assertions fail.

## 7. Testing `Statement.cancel()` from Another Thread

Per JDBC, `Statement.cancel()` can be called from one thread to request cancellation of a statement running on another thread. However, it is **best effort**: it might arrive before SQL actually starts, arrive after SQL finishes, or throw `SQLException`.

Test design should separate roles:

```mermaid
sequenceDiagram
    participant C as Test coordinator
    participant W as JDBC worker
    participant DB as Test database
    W->>DB: SELECT pg_sleep(15)
    W-->>C: Publish PreparedStatement / ready latch
    C->>W: Statement.cancel()
    W-->>C: SQLException or race outcome
    W->>W: Close Statement and Connection
    C->>C: Verify worker actually terminated
```

The diagram shows roles, not that `CountDownLatch` proves the server is executing `pg_sleep()`; if you must assert "actively running," pair it with server observation or a locked row as in Section 6.

### JUnit 5 Two-Thread Coordination Example

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class PgCancelIT {
    // Must be configured with the same TEST_PG_JDBC_* env vars as Section 5.
    private Connection open() throws SQLException {
        return DriverManager.getConnection(
                System.getenv("TEST_PG_JDBC_URL"),
                System.getenv("TEST_PG_JDBC_USER"),
                System.getenv("TEST_PG_JDBC_PASSWORD"));
    }

    @Test
    void cancelShouldNotLeaveWorkerRunningIndefinitely() throws Exception {
        String url = System.getenv("TEST_PG_JDBC_URL");
        Assumptions.assumeTrue(
                url != null && url.startsWith("jdbc:postgresql:")
                        && System.getenv("TEST_PG_JDBC_USER") != null
                        && System.getenv("TEST_PG_JDBC_PASSWORD") != null,
                "Requires an isolated PostgreSQL test database");

        ExecutorService executor = Executors.newSingleThreadExecutor();
        AtomicReference<PreparedStatement> current =
                new AtomicReference<>();
        CountDownLatch statementReady = new CountDownLatch(1);

        Future<String> worker = executor.submit(() -> {
            try (Connection connection = open();
                 PreparedStatement ps = connection.prepareStatement(
                         "SELECT pg_sleep(?)")) {
                ps.setDouble(1, 15.0);
                ps.setQueryTimeout(20); // Independent safety net.
                current.set(ps);
                statementReady.countDown();
                try {
                    ps.execute();
                    return "COMPLETED";
                } catch (SQLException canceledOrFailed) {
                    return "SQL_ERROR:" + canceledOrFailed.getSQLState();
                } finally {
                    current.compareAndSet(ps, null);
                }
            }
        });

        try {
            assertTrue(statementReady.await(5, TimeUnit.SECONDS),
                    "Worker did not prepare the statement");
            PreparedStatement active = current.get();
            assertNotNull(active);

            // Attempt cancel. This is a request, not confirmation DB stopped.
            active.cancel();

            String outcome = worker.get(12, TimeUnit.SECONDS);
            assertTrue(outcome.equals("COMPLETED")
                            || outcome.startsWith("SQL_ERROR:"),
                    "Unexpected worker outcome");

            // If you must prove the server received cancel, synchronize on
            // observing the statement truly active before calling cancel.
            // Never treat COMPLETED as a successful cancellation case.
        } finally {
            worker.cancel(true);
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(10, TimeUnit.SECONDS),
                    "JDBC worker did not terminate");
        }
    }
}
```

This example clarifies **thread and resource lifecycle structure**, not an absolute test proving "cancel always takes effect." `statementReady` fires **before** `ps.execute()`, so the test thread can call cancel too early. A `COMPLETED` result from that race does not mean the driver is broken; `SQL_ERROR:*` might also come from something other than cancel.

To write a strict test verifying **cancel actually interrupted a running query**, add server-side synchronization: identify the worker's backend PID, watch `pg_stat_activity` from a monitoring connection until that session is `active` or `wait_event_type = 'Lock'`, and only then issue `cancel()`. Only afterward assert driver-matching SQLState/termination. Without server inspection privileges, state the test limitation instead of faking certainty with a fixed `sleep()`.

Additionally, `cancel()` can race with `close()`; if the worker just closed the statement, `cancel()` may throw because the statement is closed. Real tests should distinguish **teardown race errors** from SQL timeout errors.

## 8. Testing `Thread.interrupt()` and `Future.cancel(true)` Separately

When calling:

```java
Future<?> task = executor.submit(() -> {
    // Perform JDBC work.
});
boolean accepted = task.cancel(true);
```

`accepted == true` only means `Future` accepted the cancellation per its own contract. It **does not guarantee** the database stopped SQL, the driver exited blocking I/O, or the connection returned to the pool.

Tests should separate three signals:

| Signal | How to Verify |
|---|---|
| `future.isCancelled()` | Task transitioned to canceled state on the `Future` |
| Worker actually terminated | Worker signals via `finally`/`CountDownLatch` after exiting JDBC and cleaning resources |
| SQL actually stopped on server | Observe the specific DB session/statement, or driver returns classified cancel error |

On a real DB test, run two variants:

1. Call `Future.cancel(true)` **without** calling `Statement.cancel()`; measure whether the worker and SQL stop on their own under your driver.
2. Call `Statement.cancel()` via a controlled handle, then `Future.cancel(true)` when stopping application waiting; verify worker termination **separately** from `Future` status.

Never treat `future.get()` throwing `CancellationException` as proof JDBC finished cleaning up: a canceled `Future` can complete its status transition before the background task leaves blocking driver code.

When catching `InterruptedException` in coordinating code awaiting `CountDownLatch.await()` or `Future.get()`, restore the interrupt flag via `Thread.currentThread().interrupt()` and propagate cancellation per application contract. Never swallow interrupts and keep waiting indefinitely.

## 9. Testing Connection Drops: RST, Blackhole, and DB Shutdown

One "shut down the DB" test does not cover all network failure modes. Distinguish at least three scenarios:

| Scenario | How to Simulate in Tests | Behavior to Observe |
|---|---|---|
| Connection refused / TCP reset | Proxy closes socket or DB kills session | JDBC typically throws quickly; connection must not be reused |
| Packet loss / silent link (blackhole) | Proxy drops traffic without responding | Risk of blocking until network/socket timeout expires |
| DB shutdown/restart | Stop test instance mid-query | Driver errors on session; pool creates fresh connections after recovery |
| High latency | Proxy injects controlled delay | Query/network deadlines and test bounds evaluated independently |
| Network loss right at commit | Proxy blocks or closes response path during commit | Commit outcome may be indeterminate |

To control these faults, place a test proxy such as **Toxiproxy** between the app and DB. Such tools inject latency, TCP resets, or traffic blackholes in test environments. Specific configuration depends on tool version; never alter host or production firewalls.

### Steps for a Network Fault Test Case

1. Open a connection through the proxy and confirm a baseline `SELECT 1` succeeds.
2. Start a long query or controlled transaction, capturing backend/session ID if supported by the DB.
3. Wait for the target state: query active, waiting on network, or sending commit.
4. Inject the fault **only for the test endpoint/connection**.
5. Record when the driver returns/`SQLException`, `SQLState`, worker release time, and connection state.
6. Restore proxy/network in `finally` so subsequent tests are unaffected.
7. Open a **fresh connection** to reconcile remaining data; never trust the broken connection for verification.

Never use `Thread.sleep(2000)` to assume a commit request reached the DB. Testing the exact "commit processed yet ACK lost" window requires accurate proxy or DB failpoint coordination.

### What Does `setNetworkTimeout()` Mean in Tests?

```java
import java.sql.Connection;
import java.util.concurrent.Executor;

// managedExecutor belongs to the test harness or connection config layer.
connection.setNetworkTimeout(managedExecutor, 3_000);
int configuredMs = connection.getNetworkTimeout();
```

Network timeout is in **milliseconds**, unlike `Statement.setQueryTimeout()` in seconds. Driver support and behavior vary and may throw `SQLFeatureNotSupportedException`. Once a network timeout fires, the connection may be closed or unusable. Tests should confirm **the pool never hands that connection back out as healthy**.

For pools, pool timeouts and driver timeouts must be evaluated together; never change network timeout on a connection participating in a framework-managed transaction.

## 10. Testing Write Disconnects and Indeterminate Commit Outcomes

This is the most hazardous failure: an `INSERT` or `UPDATE` was sent to the database, the app calls `commit()`, and connectivity drops before receiving the response.

```mermaid
sequenceDiagram
    participant App as JDBC client
    participant Proxy as Network proxy
    participant DB as Database
    App->>Proxy: UPDATE/INSERT in transaction
    Proxy->>DB: SQL DML
    DB-->>App: DML succeeds inside transaction
    App->>Proxy: COMMIT
    Proxy->>DB: COMMIT
    DB->>DB: May have durably committed
    Proxy--xApp: Connection dropped / ACK lost
    Note over App: SQLException, outcome = UNKNOWN
```

**An `SQLException` from `commit()` does not prove rollback happened.** The DB may have committed DML right before the response vanished. Calling `rollback()` afterward on the broken connection also does not prove the transaction never committed.

### Test Schema with Request Identifier

To verify business state properly, use a test-generated ID with a unique constraint:

```sql
CREATE TABLE test_requests (
    request_id VARCHAR(80) PRIMARY KEY,
    payload    VARCHAR(40) NOT NULL
);
```

Test logic:

```text
requestId = a unique UUID per case

1. Start transaction on Connection A.
2. INSERT INTO test_requests(request_id, payload) VALUES (?, ?).
3. Send COMMIT and inject a controlled network fault at the target phase.
4. If commit returns normally: outcome = COMMITTED.
5. If commit throws a connection error: outcome = UNKNOWN (do not assume rollback).
6. Restore DB/proxy, open a NEW Connection B.
7. SELECT by request_id to reconcile persisted state.
8. If retrying, apply idempotency rules using the same request_id;
   never generate a new request ID for the same business operation.
```

If step 7 finds the row, the transaction persisted in the DB at check time. If not found, distinguish an actual rollback from an in-flight commit or replica lag. Avoid reading stale replicas and drawing wrong conclusions; in tests, read from the primary/authoritative source per DB policy.

JDBC reconciliation query example:

```java
String sql = """
        SELECT payload
        FROM test_requests
        WHERE request_id = ?
        """;

try (Connection fresh = dataSource.getConnection();
     PreparedStatement ps = fresh.prepareStatement(sql)) {
    ps.setString(1, requestId);
    try (ResultSet rs = ps.executeQuery()) {
        boolean exists = rs.next();
        // Decide per business rules, never trusting an SQLException
        // from an earlier broken connection.
    }
}
```

`requestId` must travel through the application's **idempotent** path. A unique constraint rejects duplicate rows, yet for multi-side-effect workflows a unique column alone does not guarantee "exactly once." Combine transactional outboxes, retry contracts, and reconciliation.

## 11. Testing Rollback After Timeout/Cancellation Inside a Transaction

Suppose a service must atomically decrement stock and record an order. If the second step times out or cancels, the service must roll back per business rules.

```text
BEGIN
  UPDATE inventory ...       -- count = 1
  INSERT INTO orders ...     -- timeout / cancel
ROLLBACK
```

Tests should verify **final database state**, not just that a service method called `rollback()` on a mock.

### Explicit-Rollback Transaction Test

Framework-independent JDBC method using one `Connection` for the entire transaction:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class JdbcTransactionProbe {
    private final DataSource dataSource;

    public JdbcTransactionProbe(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void updateThenFail(long id) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new SQLException("Expected a fresh auto-commit connection");
            }
            connection.setAutoCommit(false);
            boolean ended = false;

            try {
                try (PreparedStatement ps = connection.prepareStatement(
                        "UPDATE jdbc_fault_test SET counter = counter + 1 " +
                        "WHERE id = ?")) {
                    ps.setLong(1, id);
                    if (ps.executeUpdate() != 1) {
                        throw new SQLException("Fixture row missing");
                    }
                }

                try (PreparedStatement ps = connection.prepareStatement(
                        "SELECT pg_sleep(?)")) {
                    ps.setDouble(1, 6.0);
                    ps.setQueryTimeout(1);
                    ps.execute();
                }

                connection.commit();
                ended = true;
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                    ended = true;
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            } finally {
                // Never re-enable auto-commit if rollback failed.
                if (ended) {
                    connection.setAutoCommit(true);
                }
            }
        }
    }
}
```

Afterward, the test opens another connection and runs `SELECT counter` to confirm it **did not increment** when rollback actually succeeded. On PostgreSQL, a canceled/timed-out statement normally puts the active transaction into a failed state requiring rollback; **do not generalize that identically to every RDBMS**.

This example assumes PostgreSQL (because of `pg_sleep`), the Section 6 table, and method-owned transactions. Under framework-managed transactions, never call `setAutoCommit(false)` or `commit()/rollback()` on a framework-supplied connection.

### When Rollback Also Fails

If the network dropped and `connection.rollback()` throws `SQLException`:

- Preserve both the original error and the rollback error (`Throwable.addSuppressed()` is one mechanism).
- Never re-enable auto-commit; doing so can accidentally commit an unresolved transaction.
- Flag the connection unsafe or let the pool/transaction manager evict it via supported mechanisms.
- Never claim data reverted to its initial state without reconciling from a fresh connection.

## 12. Testing Connection Pools and Resource Limits

A stalled JDBC connection affects more than one request: it occupies a pool slot, delaying unrelated requests. Therefore, tests must verify **resource lifecycles**.

### Intentional Pool Exhaustion Test

With a test pool of maximum size `2`:

1. Borrow two connections and hold them briefly without creating long unnecessary transactions.
2. From another worker, call `DataSource.getConnection()`.
3. Assert that this worker fails after the pool's configured acquisition timeout rather than waiting forever.
4. Return both connections in `finally`.
5. Confirm a new connection can be borrowed and `SELECT 1` succeeds.

**Pool timeout is not JDBC login timeout.** Pools provide dedicated settings such as `connectionTimeout` or `acquireTimeout`; names and units vary by library.

### What to Observe After a Cancel or Network Fault?

| Observation | Expectation |
|---|---|
| Active JDBC workers | Returns to baseline once the test ends |
| Pool active connections | Drops back to baseline; does not creep upward over iterations |
| Broken physical connections | Evicted/replaced per pool policy |
| DB sessions | No runaway test queries or lingering open transactions |
| `SELECT 1` on a fresh connection | Works once DB/proxy recovers |
| Error logs | Includes operation ID and `SQLState`/vendor code when helpful, never passwords or sensitive payloads |

Checking `connection.isClosed()` alone is insufficient when `connection` is a **logical pool proxy**. A closed Java handle does not prove the physical socket was evicted. Inspect pool metrics and DB sessions when verifying leak absence.

With `Statement.cancel()`, the worker may still be blocked. Never return a connection to the pool from the coordinator thread before the worker finishes or the pool finishes evicting it.

## 13. Error Classification, Retries, and Certainty Limits

In JDBC, key diagnostic fields include:

```java
String sqlState = error.getSQLState();
int vendorCode = error.getErrorCode();
String type = error.getClass().getSimpleName();
SQLException next = error.getNextException();
```

`SQLState`'s first two characters usually indicate error class, though drivers may return `null` or vendor-specific codes. Common groups:

| SQLState Class | Typical Meaning | Testing Strategy |
|---|---|---|
| `08` | Connection error | Verify connection is not reused; DML/commit outcome may be unknown |
| `40` | Transaction rollback, serialization/deadlock | Verify clean transaction abort; test whole-transaction retry when safe |
| `HYT00` / custom timeout code | Used by some drivers for timeouts | Check exact driver docs; never treat as universal SQLState |
| `57014` | PostgreSQL: query canceled | Fits `pg_sleep` and pgJDBC cancel tests |

Do not rely on **just one exception name** like `SQLTimeoutException` across all drivers. On timeout, drivers may throw another `SQLException`; on connection errors, inspect connection and transaction states too.

### When Is Retrying Appropriate?

| Situation | Is Retry Reasonable? | Reason |
|---|---|---|
| Read-only `SELECT` with no side effects | Usually yes, if deadline and consistency allow | Query can safely re-execute |
| Confirmed rollback due to deadlock/serialization | Can retry **whole transaction** with bounded count and backoff | Earlier attempt was undone per DB contract |
| Connection error before SQL was sent | Can retry on a fresh connection | Confirm DB did not receive a mutating DML command |
| Lost response during `commit()` | **Never retry blindly** | DB may already have committed; use idempotency and reconciliation |
| User explicitly canceled the request | Usually do not auto-retry | Re-running violates user intent |
| `Statement.cancel()` requested, outcome unknown | Indeterminate | Wait for completion/reconciliation |

A retry policy needs a **time budget**, max attempt limit, appropriate backoff, error classification, and business ID preventing duplicate side effects. Test cases where **retries are forbidden**; many bugs come from blindly retrying writes.

## 14. Designing Meaningful Assertions

In fault tests, solid assertions answer multiple questions:

```text
Input:
  SQL kind, transaction mode, timeout, fault injection action

Expected:
  1. Application terminates or reports failure cleanly.
  2. Does not exceed overall test time budget.
  3. Driver emits expected error/cancel signal.
  4. Final business data matches transaction outcome.
  5. Workers and JDBC resources closed/evicted.
  6. Pool and DB recover normal operation.
  7. No duplicate DML side effects from unsafe retries.
```

Track three separate states:

- `CANCEL_REQUESTED`: user/framework/coordinator requested cancellation.
- `EXECUTION_TERMINATED`: JDBC worker actually exited the statement and freed resources.
- `TRANSACTION_OUTCOME`: `COMMITTED`, `ROLLED_BACK`, `NOT_STARTED`, or `UNKNOWN` after checking evidence.

Never use `future.isCancelled()` to represent all three states. Never infer transaction rollback solely from `SQLException`; semantics depend on timing, driver, and server.

### Observing Without Leaking Secrets

A safe test/production diagnostic log might look like:

```text
jdbc.fault_test
  operation=orders.create.v2
  phase=COMMIT
  fault=NETWORK_DISCONNECT
  queryTimeoutSeconds=5
  sqlState=UNAVAILABLE
  workerTerminated=true
  transactionOutcome=UNKNOWN
```

Never write passwords, tokens, credential-bearing JDBC URLs, bind values, `ResultSet` contents, or raw `SQLException.getMessage()` to shared logs; driver messages sometimes embed SQL or infrastructure details.

## 15. Minimum Pre-Deployment Test Matrix

| Test Case | Trigger | Core Verification |
|---|---|---|
| Fast query succeeds | `SELECT 1` | No false timeout |
| Slow query exceeds timeout | `pg_sleep` + `setQueryTimeout` | Driver throws expected error; worker/resources terminate |
| Slow query under timeout | Sleep shorter than timeout | Valid statement not canceled prematurely |
| Lock wait | A holds `FOR UPDATE`, B updates same row | Times out/cancels cleanly; A is not accidentally rolled back |
| Cancel before statement runs | Send cancel before execute | Unwanted work does not run |
| Cancel while statement runs | Observe active session then call `cancel()` | Command stops and driver reports expected outcome |
| Cancel after SQL finished | Late cancel | Does not falsely report "rolled back" |
| `Future.cancel(true)` alone | Interrupt worker | Distinguishes Future state from JDBC termination |
| Network reset | Proxy closes connection | Broken connection not reused |
| Silent network (blackhole) | Proxy drops responses | Network timeout / overall bound takes effect |
| DB restart | Stop test DB | Pool recovers once DB returns |
| Mid-transaction timeout | Prior DML, failing query | Whole transaction rolled back when rollback succeeds |
| Lost response on commit | Precise fault at commit | Outcome may be UNKNOWN; reconciled via request ID |
| Pool exhausted | Borrow all connections | Bounded borrow timeout; connections returned cleanly |
| Retry deduplication | Resend same request ID | Constraints/idempotency prevent double side effects |

Adapt this matrix to your project's DB and driver. If your environment cannot inject precise faults at commit, **do not claim that scenario was tested merely by killing the DB at random**. Document coverage gaps and add suitable tooling.

## 16. Evaluation Metrics for CI Pipelines

Metrics to measure and report alongside driver/DB versions:

| Metric | Why Needed |
|---|---|
| Time from execute to timeout | Detects regressions when drivers stop honoring timeouts |
| Time from cancel request to worker exit | Separates cancel API return from real resource release |
| Active sessions left after tests | Catches abandoned queries or open transactions |
| Pool active/idle connection counts | Catches connection leaks or bad eviction |
| SQLState error counts by group | Distinguishes connection drops, deadlocks, and timeouts |
| Transactions with UNKNOWN outcome | Measures need for reconciliation and idempotency |
| Retries attempted vs. duplicates blocked | Verifies deduplication policy |
| Test failure rate from races/scheduling | Flags under-synchronized tests |

Avoid running disruptive network-fault tests in every unit test run. Split suites cleanly:

- **Unit suite:** fast, checking cancel/retry decisions and mocked resources.
- **JDBC integration suite:** real test database verifying timeouts, cancel, rollback, and SQLState.
- **Fault-injection suite:** proxy/DB restarts in isolated CI with strict deadlines and cleanup.

Every timeout/network test needs an overall case deadline, yet never confuse a test-runner timeout with cleaning up server queries or database connections.

## 17. Self-Check Practice Exercises

### Practice A — Read Timeout

1. Prepare a test PostgreSQL instance and pgJDBC using environment-variable configuration.
2. Execute `SELECT pg_sleep(5)` with `setQueryTimeout(1)`.
3. Confirm the error category, measure duration via `System.nanoTime()`, and verify the worker and connection close.
4. Re-run with `pg_sleep(0.1)` and a larger timeout to verify the success case.
5. Switch JDBC driver versions in a test setup and record differences in SQLState or connection closing.

### Practice B — Canceling During Lock Wait

1. Create `jdbc_fault_test`; connection A holds a `FOR UPDATE` lock on row `id = 1`.
2. From worker B, run `UPDATE` on the same row; confirm B is genuinely lock-waiting via session inspection when permitted.
3. Call `Statement.cancel()` from the coordinator; confirm B exits within bounds and log classified JDBC error info.
4. Confirm A was not unintentionally rolled back; end A in `finally`.
5. Test calling cancel before and after B begins waiting to observe races.

### Practice C — Network Faults and Pool

1. Place a test network proxy between JDBC and DB.
2. Trigger a TCP reset, then a response blackhole; measure JDBC exit times.
3. Verify the pool evicts broken connections and issues fresh ones after proxy recovery.
4. Compare `setQueryTimeout()`, `setNetworkTimeout()`, and pool acquisition timeout.
5. Repeat across iterations and confirm connection/worker counts do not grow unbounded.

### Practice D — Indeterminate Commit

1. Create `test_requests` with `request_id` as primary key.
2. In a test transaction, insert a row using a fresh UUID.
3. Use precise fault injection to drop the response at commit.
4. When `commit()` errors, record `UNKNOWN`; **never** re-run the insert with a new UUID.
5. Open a new connection to the primary, reconcile by UUID, and define idempotent retry rules.
6. Report "committed," "rolled back," and "insufficient evidence" separately rather than merging them.

### Self-Evaluation Questions

- Why doesn't `Future.cancel(true)` returning `true` prove the server stopped the SQL statement?
- When `Statement.cancel()` is called right before `executeQuery()`, why can the test experience a race?
- What is the difference between `setQueryTimeout()` and `setNetworkTimeout()`?
- Why is mocking `PreparedStatement` insufficient for testing driver cancellation?
- When transaction A holds a lock and B times out, what proves A's transaction was unaffected?
- What state can you infer if connectivity drops during `commit()` before reconciling?
- Why inspect the connection pool and DB sessions after errors rather than only asserting `SQLException`?
- If a test must prove all rows rolled back, why re-query the database on a different connection?

### Key Takeaways

**Testing timeouts, cancellation, and connection drops in JDBC** must evaluate **cancellation signals**, **execution termination**, and **transaction outcomes**. `Statement.setQueryTimeout()` bounds statements per driver capability; `Statement.cancel()` requests best-effort cancellation; `Thread.interrupt()` and `Future.cancel(true)` do not guarantee the DB stopped SQL. Disconnects and errors inside `commit()` can leave outcomes **UNKNOWN**, requiring idempotency and reconciliation. Pair JUnit with a real test database, evidence-backed thread coordination, network fault injection, pool/session checks, and post-rollback reads. Good fault tests do not merely provoke exceptions—they prove your app **frees resources, avoids duplicate writes, and never claims success or rollback without proof**.
