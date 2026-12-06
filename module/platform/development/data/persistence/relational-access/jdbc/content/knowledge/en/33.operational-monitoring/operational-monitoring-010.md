# Verifying Recovery After a Database Restart

A Java service may run steadily for months, yet the database still needs restarts for maintenance, version upgrades, resource incidents, or infrastructure swaps. Once the database comes back up, **a JDBC application cannot automatically be considered recovered** merely because the TCP port opens or `DataSource.getConnection()` stops throwing. Physical connections opened before the restart may be broken; the connection pool must detect and replace them; in-flight requests may have failed; and a transaction that sent `COMMIT` right before losing connectivity may have an **indeterminate outcome**.

Therefore, recovery testing must answer a concrete question: **After the database restarts, does the application automatically regain the ability to serve JDBC operations accurately and safely without restarting the application itself?** You must observe **real business paths**, not merely a “database process running” signal.

This lesson belongs to the **Operational Monitoring** chapter of the **JDBC** module. It combines `DataSource`, connection pools, `Connection`, `PreparedStatement`, `ResultSet`, transactions, timeouts, SQLState, health checks, and controlled fault injection to design repeatable recovery verification tests.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe connection lifecycles before, during, and after a DB restart.
2. Distinguish a database that is **running**, **accepting connections**, and an **application that has functionally recovered**.
3. Design a database restart test in a test environment with baseline, fault window, and recovery assertions.
4. Verify the pool stops handing out broken physical connections and new connections query successfully.
5. Verify `Connection.isValid(...)`, real business queries, and commits observed from an independent connection.
6. Distinguish connection failures from ordinary SQL errors and understand the limits of `SQLException`/SQLState classification.
7. Control timeouts and retry counts so the application neither hangs nor triggers a **retry storm** while the DB is not yet ready.
8. Identify and handle transactions with an **indeterminate commit outcome** using idempotency and reconciliation.
9. Define measurable recovery criteria, metrics, alerts, and recovery durations.
10. Write an integration test script suitable for CI or authorized operational game days.

## 2. What Happens to JDBC When a Database Restarts?

Suppose a service uses a connection pool. Before the outage, the pool holds physical connections to the DBMS:

~~~mermaid
flowchart LR
    A["Java service"] --> P["Connection pool"]
    P --> C1["Connection A"]
    P --> C2["Connection B"]
    C1 --> D["Database process"]
    C2 --> D
~~~

When the database process stops and restarts, old sessions usually become invalid. Depending on network infrastructure, clients may see closed sockets, immediate I/O failures, or hang until timeouts detect lost connectivity.

~~~mermaid
flowchart TD
    S["Before restart: connections valid"] --> F["DB stops / old sessions invalidated"]
    F --> E["In-flight requests fail, time out, or hit unknown outcome"]
    F --> I["Idle connections in pool may now be broken"]
    I --> B["Pool validates on borrow / driver detects error"]
    B --> R["Discard broken connections, create new physical connections"]
    R --> H["DB ready to accept SQL"]
    H --> V["Reads/writes and commits succeed via JDBC"]
    V --> G["Stable recovery per measurable criteria"]
~~~

**Core point:** a Java `Connection` reference is not equivalent to a live database session. A connection borrowed before restart **must not be assumed reusable**. A good connection pool destroys and recreates broken physical connections automatically, though exact behavior depends on pool, driver, validation configuration, and failure timing.

### Three States Never to Equate

| State | Illustrative signal | What it does **not** prove |
| --- | --- | --- |
| Database process running | Container/process reports running | DB finished schema loading, crash recovery, and accepts queries |
| Able to connect to DB | TCP connect/login or `getConnection()` succeeds | All SQL, tables, permissions, transactions, and pools are healthy |
| Application truly recovered | Real JDBC read and write paths succeed repeatedly and stably | Unexercised complex flows also work without testing them |

A check that only runs `SELECT 1` is a **SQL-path liveness smoke check**, not proof that business tables, permissions, mappers, transactions, and commits work.

## 3. Define Recovery Criteria Before Injecting Faults

Before restarting a test database, write down **exact PASS conditions**. Waiting solely until exceptions stop can produce false positives.

Example recovery contract:

- **R1 — Pre-fault:** the exact same JDBC path reads a fixture record and commits a test write.
- **R2 — While DB is unavailable:** requests fail within bounded time; threads and the pool do not hang indefinitely.
- **R3 — DB comes back:** **without restarting the app**, the service obtains usable connections from the **same `DataSource`**.
- **R4 — Read:** queries against business tables return exact data committed **prior to restart** (on persistent storage).
- **R5 — Write:** a **new** transaction with a unique operation key commits and is observed from a separate connection.
- **R6 — Resources:** the pool gradually discards broken old connections; pending/active counts and blocked JDBC threads do not grow unbounded.
- **R7 — Stability:** consecutive queries across an observation window succeed consistently, not just once right as the DB opens.
- **R8 — Uncertainty:** writes interrupted during restart **are not blindly retried** and have state lookup via idempotency keys.

You can set a maximum recovery budget for the test environment—for example, **60 seconds**—and measure actual time rather than assuming 60 seconds guarantees pass. That number is illustrative: DBMSs with long WAL replay or migrations need tailored budgets.

### RTO and RPO Are Related Yet Distinct

- **RTO (Recovery Time Objective):** target duration for the service to regain acceptable business responsiveness.
- **RPO (Recovery Point Objective):** maximum data loss tolerated under recovery policy.

A **normal restart on durable storage** expects committed data to survive; losing committed records is unacceptable for this test. If a test wipes volumes, restores backups, or fails over to an asynchronous replica, it becomes a **disaster recovery/failover** exercise with different RPO assumptions, not a plain DB restart.

## 4. Designing a Three-Phase Test

A clear game-day or test sequence:

| Phase | Activity | Observed data |
| --- | --- | --- |
| **Baseline** | Start app and test DB, seed committed fixture, run successful read/write | Record IDs, markers, pool metrics, latency |
| **Fault window** | Controlled DB restart while issuing read probes and deliberate operations | `SQLException`, timeout durations, thread/pool state |
| **Recovery** | DB reports ready while service stays up; **bounded** read retries and new write transaction | Old marker intact, new write committed, sustained stability |
| **Cleanup/Report** | Stop fault injection, clean fixtures, collect logs/metrics, classify results | Timeline milestones, PASS/FAIL, resource leaks |

~~~mermaid
sequenceDiagram
    participant T as Test orchestrator
    participant A as Java service/JDBC
    participant DB as Test database
    T->>DB: Seed fixture, COMMIT
    T->>A: Baseline read/write
    A->>DB: SELECT / INSERT / COMMIT
    DB-->>A: Success
    T->>DB: Restart DB (test only)
    T->>A: Probe JDBC path during outage
    A--xDB: Connection error / timeout
    Note over A: Handle error, close broken connection
    T->>DB: Wait for database ready
    T->>A: Recovery probe using existing DataSource
    A->>DB: Borrow/validate/new SELECT
    DB-->>A: Previously committed marker
    A->>DB: INSERT new token + COMMIT
    DB-->>A: Success
    T->>A: Verify from independent connection
    A->>DB: SELECT by token
    DB-->>A: Committed record
~~~

**Never restart the Java service alongside the DB** if the goal is verifying a running connection pool's self-healing. Restarting both proves only *clean startup*, not recovery from stale connections in a long-lived process.

## 5. Preparing Verifiable Schemas and Fixtures

Minimal test schema largely portable across DBMSs:

~~~sql
CREATE TABLE jdbc_recovery_marker (
    marker_id BIGINT PRIMARY KEY,
    marker_text VARCHAR(100) NOT NULL
);

CREATE TABLE jdbc_recovery_operation (
    operation_key VARCHAR(64) PRIMARY KEY,
    payload VARCHAR(100) NOT NULL
);
~~~

Usage rules:

1. **Create tables via migrations or test setup beforehand**; never run `DROP TABLE`/`CREATE TABLE` mid-restart measurement.
2. Use a **dedicated, permissioned test database or schema**; never touch production tables.
3. Use unique `marker_id` and `operation_key` per run to isolate concurrent or repeated tests.
4. Seed markers with `PreparedStatement` and **commit before restart**.
5. Store data on durable volumes, not ephemeral container storage wiped on DB restart.
6. After restart, verify not only server responsiveness but also that **the pre-restart marker remains intact**.
7. Clean fixtures after the test in an explicit transaction; if writes failed mid-restart, **reconcile before cleanup**.

Parameterized seed snippet:

~~~java
String sql = "INSERT INTO jdbc_recovery_marker "
           + "(marker_id, marker_text) VALUES (?, ?)";

try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(sql)) {
    ps.setLong(1, markerId);
    ps.setString(2, "baseline-v1");
    if (ps.executeUpdate() != 1) {
        throw new SQLException("Failed to insert recovery marker");
    }
}
~~~

This snippet assumes `DataSource` provides connections with `autoCommit=true` and normal statement completion. In test setups with transaction managers or `autoCommit=false` pools, **commit explicitly** before injecting faults. Never treat “seed method returned” as proof of commit.

### Why Is a Unique Operation Key Necessary?

A write request may reach the DB right before disconnect, yet the client loses the response. Re-issuing `INSERT` under a **new key** risks duplicate effects. Using `operation_key` as an **idempotency key** and checking payload state after connectivity returns tells you whether the prior write persisted.

A unique constraint is one building block of idempotency; the application also needs rules for matching keys with differing payloads or outcomes still in flight.

## 6. Java Example: Recovery Probe Reading Through the Same DataSource

This snippet uses Java 8+ and **standard JDBC APIs**. It **does not restart the DB via JDBC**; an external test orchestrator (container, CI, or authorized tooling) performs the restart in section 13.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class JdbcRecoveryProbe {
    private final DataSource dataSource;

    public JdbcRecoveryProbe(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public String readCommittedMarker(long markerId)
            throws SQLException {
        String sql = "SELECT marker_text "
                   + "FROM jdbc_recovery_marker "
                   + "WHERE marker_id = ?";

        // Use the EXACT SAME DataSource used by the application.
        try (Connection c = dataSource.getConnection()) {
            // isValid() is an extra check, not a substitute
            // for executing a real business query.
            if (!c.isValid(2)) {
                throw new SQLException(
                        "Connection invalid after borrow");
            }

            try (PreparedStatement ps = c.prepareStatement(sql)) {
                ps.setLong(1, markerId);
                ps.setQueryTimeout(5);

                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        throw new SQLException(
                                "Missing marker committed before restart");
                    }

                    String marker = rs.getString(1);
                    if (marker == null) {
                        throw new SQLException(
                                "Marker must not be NULL");
                    }

                    if (rs.next()) {
                        throw new SQLException(
                                "Unexpected duplicate marker_id");
                    }
                    return marker;
                }
            }
        }
    }

    public String findOperation(String operationKey)
            throws SQLException {
        String sql = "SELECT payload "
                   + "FROM jdbc_recovery_operation "
                   + "WHERE operation_key = ?";

        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setString(1, operationKey);
            ps.setQueryTimeout(5);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return null; // Operation not found yet.
                }
                return rs.getString(1);
            }
        }
    }
}
~~~

Key points:

- `dataSource` is **injected from the running application**, never instantiated per probe. Creating a fresh pool would pass without verifying whether the live pool evicts stale connections.
- `Connection.isValid(2)` asks the driver to validate the connection within a timeout in **seconds**, where supported. Returning `true` still **does not prove** tables, permissions, or transactions work—hence the real `SELECT` follows.
- `ps.setQueryTimeout(5)` takes **seconds** and depends on driver support. It does not bound how long `dataSource.getConnection()` waits in the pool.
- `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection` even when `SQLException` occurs. With pools, `Connection.close()` usually returns the logical connection; the pool/driver must evict broken physical connections.
- If `marker_id` is missing, the probe **fails** instead of reporting false readiness.
- Never log raw marker values, SQL parameters, or connection strings if they could contain sensitive data.

**Latency note:** when a driver blocks in network I/O, actual failure detection time depends on driver connect/socket/network timeouts and pool behavior. `isValid(2)` and `setQueryTimeout(5)` do not guarantee every call returns within 2 or 5 seconds under all faults.

## 7. Post-Restart Write Transactions: Verifying from an Independent Connection

A successful read is necessary yet insufficient when the application **writes data**. Verify a **fresh transaction started after DB recovery**, then read committed results from a separate connection.

Add inside `JdbcRecoveryProbe` or a dedicated test helper:

~~~java
public void insertCommittedOperation(
        String operationKey, String payload) throws SQLException {

    String sql = "INSERT INTO jdbc_recovery_operation "
               + "(operation_key, payload) VALUES (?, ?)";

    try (Connection c = dataSource.getConnection()) {
        c.setAutoCommit(false);

        boolean commitAttempted = false;

        try {
            try (PreparedStatement ps = c.prepareStatement(sql)) {
                ps.setString(1, operationKey);
                ps.setString(2, payload);
                ps.setQueryTimeout(5);

                if (ps.executeUpdate() != 1) {
                    throw new SQLException(
                            "INSERT did not affect exactly one row");
                }
            }

            commitAttempted = true;
            c.commit();

        } catch (SQLException | RuntimeException failure) {
            // Best-effort rollback while connection remains open; never assume
            // rollback makes an attempted commit outcome certain.
            try {
                if (!c.isClosed()) {
                    c.rollback();
                }
            } catch (SQLException rollbackError) {
                failure.addSuppressed(rollbackError);
            }

            if (commitAttempted) {
                // Flag outcome as potentially indeterminate in test/business
                // orchestrator; DO NOT retry blindly.
            }
            throw failure;
        }
    }
}
~~~

**Usage and verification:**

~~~java
String token = "recovery-run-20261117-01"; // Unique per test run.
String payload = "post-restart-write";

probe.insertCommittedOperation(token, payload);

// findOperation opens an independent connection after commit.
String stored = probe.findOperation(token);

if (!payload.equals(stored)) {
    throw new AssertionError(
            "Post-restart write was not committed properly");
}
~~~

`insertCommittedOperation` belongs **inside `JdbcRecoveryProbe`** from section 6, before the closing brace. Replace the example token with a unique value per run. If the record already exists from an earlier run, never ignore duplicate errors and claim “new write succeeded”.

**Why use a fresh observer?** The writer session can read its own uncommitted changes. Tests must prove the database durably persisted changes upon writer commit so a separate session sees them.

### Never Equate Write Errors with Guaranteed Rollback

When `commit()` throws `SQLException` from a lost response, the database may have committed without acknowledging. Calling `rollback()` in `catch` is **best effort**, not proof of non-commit. Before retrying, look up `operation_key` over a healthy connection and apply idempotency rules. Even one `SELECT` not finding the row while a prior transaction might still be finishing is **not universally safe** across every architecture; wait for recovery/failover to settle and follow domain rules.

## 8. Bounded Polling: Wait for the Right Condition, Never Forever

After the DB restarts, the service may need time for its pool to evict stale connections and open fresh ones. Recovery tests should retry a **safe read** within a finite deadline.

~~~java
import java.sql.SQLException;
import java.util.concurrent.TimeUnit;

public final class RecoveryAwait {
    private RecoveryAwait() { }

    public static void awaitReadable(
            JdbcRecoveryProbe probe,
            long markerId,
            String expected,
            long timeoutSeconds)
            throws InterruptedException {

        if (timeoutSeconds <= 0) {
            throw new IllegalArgumentException(
                    "timeoutSeconds must be positive");
        }

        long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(timeoutSeconds);

        SQLException lastFailure = null;

        while (System.nanoTime() - deadline < 0) {
            try {
                String actual =
                        probe.readCommittedMarker(markerId);

                if (!expected.equals(actual)) {
                    throw new AssertionError(
                            "Committed marker changed after restart");
                }
                return;

            } catch (SQLException transientFailure) {
                lastFailure = transientFailure;
                // Retry ONLY pure SELECT operations.
                // Never extrapolate this rule to INSERT/UPDATE.
            }

            Thread.sleep(250L);
        }

        throw new AssertionError(
                "JDBC read did not recover within deadline",
                lastFailure);
    }
}
~~~

This example illustrates **condition-based polling**, rather than calling `Thread.sleep(30000)` and assuming the DB is ready.

**Explicit limitations:**

1. `timeoutSeconds` caps the **polling loop budget**, yet a single `getConnection()` or network read can block longer. Configure **pool acquisition timeout**, driver connect/socket/network timeouts, and query timeouts accordingly.
2. Never catch an `AssertionError` for a mutated marker and retry—that signals data corruption and must fail immediately.
3. Never catch every `RuntimeException` as “DB not ready yet”. Programming or validation bugs are not transient recovery errors.
4. One successful read proves the read path worked **at that instant**, not sustained stability. Add consecutive verification rounds while tracking error rates and pool gauges.
5. `Thread.sleep` here is solely **backoff**, not a correctness condition. Use `System.nanoTime` for monotonic deadlines rather than wall-clock time that can jump.
6. Never adapt this snippet to auto-retry payments or non-idempotent writes.

### Should You Retry Every SQLException?

No. The demo above retries a `SELECT` inside a **controlled test expecting a DB restart**. In production apps, classify failures conservatively:

- Retry **idempotent** reads on transient connection failures within remaining deadlines.
- Never auto-retry endlessly on bad schemas, missing permissions, invalid inputs, or constraint violations.
- Never treat SQLState class `08` as proof a preceding write was not applied.
- Treat `SQLTransientConnectionException`, `SQLNonTransientConnectionException`, and `SQLRecoverableException` as driver classification hints, not guarantees that replaying transactions is safe.
- `SQLTimeoutException` can reflect query or other timeouts per driver; check phase and error codes.
- Use bounded retries with exponential backoff and jitter to avoid synchronized retry bursts across instances.

## 9. Stale Connections, Connection Pools, and Validation

A central test goal is proving the pool **discards broken old sessions and restores healthy borrowing**.

### 9.1. Connections Borrowed Before Restart

A request may hold a `Connection` across a DB restart. Never design applications like:

~~~java
// Do NOT treat this connection as an immortal session.
Connection cachedConnection = dataSource.getConnection();

// ... DB restart ...

cachedConnection.prepareStatement("SELECT ...");
~~~

The physical connection may have been dropped on the server or network. After connection-loss errors, close/discard the connection cleanly and let the pool issue a **fresh, validated** handle. Never store one `Connection` as a service-wide singleton.

### 9.2. Stale Idle Connections

A pool may hold idle connections opened prior to restart. Some pools validate on borrow and discard dead sockets, while others rely on background validation or driver signals. Right after restart, the **first few borrows** may fail or stall while the pool purges stale connections.

Observe during testing:

- Do the first post-restart requests hit connection errors?
- Does the pool keep handing out the same broken physical connection?
- How long until read/write error rates return to acceptable levels?
- Do active, idle, and pending counts stabilize?
- Are connections leaking because code skips `close()` after exceptions?
- Does the pool open replacements so aggressively that it overloads the newly started DB?

### 9.3. `isClosed`, `isValid`, and Real SQL

| Tool | Useful for | Insufficient to prove |
| --- | --- | --- |
| `Connection.isClosed()` | Local close state known to the JDBC handle | Server-side session is still alive |
| `Connection.isValid(seconds)` | Driver-level validity check within timeout | Tables, permissions, business data, transaction commits |
| `SELECT 1` or validation query | Simple SQL smoke check if dialect supports it | Business tables and specific privileges |
| Marker fixture query | Real read path and pre-restart data survival | Write/commit paths and other workflows |
| `INSERT` + `COMMIT` + separate observer | Real write and commit path | All complex transactions or business paths |
| Pool/driver metrics | Connection churn, errors, backlogs | Data correctness without assertions |

**Never treat `isClosed()==false` as proof the DB session is alive.** A dropped socket often goes unnoticed until the next network I/O call.

### 9.4. Pool Settings Must Be Tested, Not Guessed

Relevant setting groups:

| Setting group | Meaning | Notes |
| --- | --- | --- |
| Acquisition timeout | Cap wait time when borrowing a connection | Property name varies across HikariCP/DBCP/other pools |
| Connection validation | Check health before or during borrow | Uses `isValid` or test query per pool |
| Max pool size | Cap concurrent DB connections | Overly large pools cause heavy reconnect storms |
| Max lifetime / idle timeout | Connection rotation schedule | Alone does not guarantee instant restart detection |
| Connect/login timeout | Cap establishing a new session | Configured on driver and `DataSource` |
| Socket/network timeout | Cap blocking network I/O | Driver-dependent; `setNetworkTimeout` operates at JDBC connection level |
| Keepalive / health checks | Detect broken idle connections proactively | Ping cost and support vary by pool/driver |

No single set of property names or defaults works for every pool. Consult **exact documentation for your deployed pool and driver versions** and verify under test rather than copying settings blindly.

## 10. Readiness, Liveness, and Behavior While the DB Is Down

Operational monitoring separates the health of the **Java process** from its ability to **serve DB-backed requests**.

| Check | Meaning | Should it depend on the DB? |
| --- | --- | --- |
| **Liveness** | Is the Java process alive and healthy enough to keep running? | Usually **no**; DB outages should not trigger app restart loops |
| **Readiness** | Can this instance currently accept assigned traffic? | May check DB if the service's APIs truly require DB |
| **Startup probe** | Has the app completed required startup steps? | Depends on startup/migration needs |
| **Synthetic business probe** | End-to-end read/write along real business path | Run bounded in suitable environments, not on every liveness check |

If liveness fails whenever the database pauses briefly, orchestrators repeatedly restart app pods while the DB recovers, triggering heavy reconnect storms and slowing recovery.

Readiness can report **not ready** during DB outages to halt incoming DB-dependent traffic. Still, continuous SQL probes add load: keep timeouts short, cadence moderate, accounts least-privileged, and fleet-wide volume bounded.

### Distinguishing “DB Started” from “App Recovered”

A container may report `running` before the DBMS has:

- Completed crash recovery or WAL replay.
- Opened SQL endpoints.
- Applied roles, schemas, or migrations.
- Become ready for concurrent connections.
- Finished HA failover or leader election.

Never watch process status alone and declare PASS. **Wait for DB readiness**, then probe **through the app's existing `DataSource`** and verify real queries and commits.

## 11. Handling In-Flight Transactions During Restart

Extra caution is warranted here. The exact same “connection lost” error yields different business outcomes depending on timing.

### 11.1. Restart Before COMMIT Is Sent

If a transaction ran DML without sending `COMMIT`, transaction-capable DBMSs normally roll back uncommitted work on session loss during crash recovery. Still, the app must discard the broken connection, and if external systems already received side effects (emails, HTTP calls, messages), JDBC rollback **does not undo** them.

### 11.2. Restart Between COMMIT and Response

~~~mermaid
sequenceDiagram
    participant A as Java service
    participant DB as Database
    A->>DB: UPDATE business record
    DB-->>A: Statement success
    A->>DB: COMMIT
    Note over DB: May have durably committed
    Note over A,DB: DB restarts / response lost
    A--xDB: SQLException or timeout
    Note over A: Outcome indeterminate
~~~

When `Connection.commit()` fails due to connection loss, **you cannot conclude the database did not commit**. The server may have finished committing right before the reply dropped. Calling `rollback()` on a dead connection likewise proves nothing.

Retrying the same action under a **new key** risks duplicate records. For payments, transfers, or order creation, the consequences can be severe.

### 11.3. Designing Retries with Idempotency Keys

A common pattern:

1. Caller provides or server generates a **stable operation key** representing one business intent.
2. Database stores the operation key in a table with a **UNIQUE/PRIMARY KEY** alongside business state/results.
3. On network error after sending writes/commit, **do not assume failure**.
4. Once DB and fresh connections recover, query the operation key and verify payload/status.
5. If found with matching payload and committed state, return the existing result or mark complete.
6. If found with a conflicting payload, raise a conflict error without overwriting.
7. If absent, decide whether to replay based on settled transaction/failover state, idempotency rules, and whether an earlier attempt might still be executing—never treat one absent read as universal proof across every architecture.

In state stores, distinguish `PENDING`, `COMMITTED`, `FAILED`, and `UNKNOWN` per domain model. Verification mechanics must match your production architecture.

### 11.4. Read Retries Differ from Write Retries

| Operation | On connection loss | Recommended handling |
| --- | --- | --- |
| Pure `SELECT`, no side effects | Safe to retry on fresh connection within deadline | Bounded retry, validate results, never infinite |
| `UPDATE` with idempotency key and guards | May need reconciliation before retry | Retry strictly per business contract |
| `INSERT` generating auto-increment IDs | Risk of duplicate rows if first committed | Use operation key / unique constraint |
| `COMMIT` network error | Outcome may be indeterminate | Query state after DB recovery |
| `rollback()` fails | Cannot be sure transaction rolled back | Discard old connection, log and reconcile |
| `SAVEPOINT` in dead transaction | Cannot resume savepoints on a new session | Start a fresh transaction per business logic |

**Never treat SQLState starting with `08` as permission to replay a write.** Class `08` signals a connection error, not proof the prior transaction failed to commit.

## 12. Timeouts and Preventing “Retry Storms” When the DB Returns

After restart, multiple Java instances may detect the DB returning at once and stampede to open connections or replay requests. Unbounded retries can overwhelm the recovering DB.

A cohesive policy aligns:

- **Pool acquisition timeout**: limits waiting on the pool during recovery.
- **Login/connect timeout**: limits opening new physical sessions.
- **Statement query timeout**: limits SQL execution per driver support.
- **Connection network/socket timeout**: prevents hung network I/O per JDBC/driver.
- **Request/job deadline**: caps end-to-end business duration, not just one SQL call.
- **Max retry attempts** and **backoff with jitter**: dampens thundering herds.
- **Circuit breaker/load shedding** where needed: fails fast cleanly instead of exhausting threads.
- **Idempotency rules**: essential for write paths.

### Illustrative Thresholds for Discussion Only

| Limit | Example value | Actual enforcement |
| --- | ---: | --- |
| Pool acquisition | 2 seconds | Pool-dependent |
| Connect/login | 5 seconds | Driver/`DataSource`-dependent |
| Statement query | 3 seconds | `Statement.setQueryTimeout(3)` |
| Network | 10 seconds | `Connection.setNetworkTimeout(executor, 10_000)` where supported |
| Total recovery polling | 60 seconds | Test harness via `System.nanoTime` |
| Initial backoff interval | 250 ms | Test/retry policy; production needs jitter |

Never sum these numbers into an exact end-to-end deadline. One request may borrow multiple times, run multiple statements, or fetch rows across multiple network round-trips. Network timeout does not cap total request duration, and `setQueryTimeout` does not bound `getConnection()`.

**Be careful shutting down network-timeout executors:** when using `setNetworkTimeout(Executor, ms)`, that executor must stay alive whenever the driver needs to abort a connection. Never spin up a fresh executor per request and shut it down while the connection remains open.

## 13. Orchestrating a DB Restart Integration Test

Keep **environment control** cleanly separated from **JDBC verification**.

### 13.1. What Does the Test Orchestrator Own?

A test harness authorized on a **permitted test database** must:

1. Start the test DB cleanly **without wiping durable storage** across restarts.
2. Start or retain the application/JVM holding the `DataSource`.
3. Seed the marker, verify baseline, and record fault start time.
4. Trigger a DB restart via test infra tooling (container/process/service).
5. Wait until the DB is visibly down long enough for outage assertions, if testing outage behavior.
6. Allow the DB to start and await DB readiness.
7. Run recovery probes **through the still-running `DataSource`/JVM**.
8. Verify old marker survival, a newly committed transaction, and independent-connection reads.
9. Run repeated reads for the stability window, collect pool metrics, clean fixtures, and report results.

**JDBC has no standard “restart database server” API.** Never put production restart privileges inside business apps. In CI, use Testcontainers or an equivalent integration harness; in operational game days, require formal approval and rollback plans.

### 13.2. JUnit 5 Pseudocode with Clear Boundaries

~~~java
// Test harness pseudocode: RestartController and TestDatabaseContext
// are project-implemented utilities, NOT part of JDBC or JUnit.

@Test
void sameApplicationRecoversAfterDatabaseRestart()
        throws Exception {

    // Context preserves one DataSource/JVM throughout the test.
    TestDatabaseContext context =
            TestDatabaseContext.startPersistentTestDatabase();

    try {
        JdbcRecoveryProbe probe =
                new JdbcRecoveryProbe(context.applicationDataSource());

        long markerId = context.uniqueMarkerId();
        context.seedAndCommitMarker(markerId, "baseline-v1");

        assertEquals("baseline-v1",
                probe.readCommittedMarker(markerId));

        // Restart test database only, NOT the Java service.
        context.restartDatabaseOnly();
        context.awaitDatabaseReady();

        RecoveryAwait.awaitReadable(
                probe, markerId, "baseline-v1", 60);

        String token = context.uniqueOperationKey();
        probe.insertCommittedOperation(token, "after-restart");
        assertEquals("after-restart",
                probe.findOperation(token));

        context.assertPoolRecovered();
        context.assertStableReads(probe, markerId);

    } finally {
        context.close();
    }
}
~~~

This illustrates **test architecture** and will not compile on plain JDK/JUnit alone because `TestDatabaseContext` is a hypothetical harness. When implementing, verify:

- `restartDatabaseOnly()` restarts the **same DB with durable storage**, not an empty fresh instance.
- `applicationDataSource()` returns the **exact same pool instance** used before restart. Creating a new pool during recovery bypasses stale-pool verification.
- `awaitDatabaseReady()` verifies more than process running status.
- `context.close()` cleans up fixtures and infra safely; on test failure, preserve original exceptions alongside cleanup errors.

### 13.3. Should You Use `Thread.sleep` as Recovery Proof?

Never use `Thread.sleep(30000)` as the **test oracle**. Bounded short delays work as **backoff between probes** as in section 8, while PASS must come from **real reads/writes succeeding** and data assertions.

### 13.4. Distinguish Hard Restarts from Graceful Restarts

High-reliability systems should test at least two fault modes:

| Scenario | Why useful |
| --- | --- |
| **Graceful DB restart** | Server may drain/close sessions orderly and let active transactions finish |
| **Abrupt process stop/crash** | Tests sudden socket drops, crash recovery, rollback of uncommitted transactions |
| **Network interruption** | Client may stall while DB stays up; tests socket/network timeouts differently from restart |
| **HA failover** | Endpoint/leader may shift; tests DNS, proxy, read/write roles, and write capability |
| **Application restart** | Tests clean startup, yet **does not replace** DB restart tests with an existing pool |

Each scenario needs its own scope and pass criteria. Never extrapolate graceful-restart results to crashes or failovers.

## 14. In-Flight Scenarios: Requests Running When the DB Vanishes

Checking reads after restart does not capture behavior during the **fault window**. Cover these variants:

### 14.1. In-Flight Read Query

1. Start a sufficiently long query or a `ResultSet` actively streaming from the test server.
2. Have the orchestrator restart the DB mid-query.
3. Verify Java does not hang forever and returns/propagates a bounded failure cleanly.
4. Confirm `ResultSet`, `PreparedStatement`, and `Connection` close via `try-with-resources`.
5. Borrow a **fresh connection** after recovery to re-read.
6. Never treat partial streamed rows as a complete report.

### 14.2. Uncommitted Write Transaction

1. Start a transaction with `setAutoCommit(false)`.
2. Execute DML **without committing**.
3. Restart the DB.
4. After recovery, open a fresh connection and verify uncommitted changes did not persist (per DBMS crash-recovery rollback guarantees).
5. Never attempt reusing the pre-restart connection or savepoints.

### 14.3. Commit Already Sent

This is the hardest timing to control. The harness needs targeted fault injection and an **operation key** for reconciliation. Valid test assertions must not assume “every failed commit rolled back”. Instead, assert the system **creates zero duplicates and classifies/reconciles the outcome** once the DB stabilizes.

### 14.4. Concurrent Requests

A pool might recover cleanly for one sequential request yet fail when dozens reconnect simultaneously:

- Verify pool bounds and pending thread counts.
- Ensure requests do not hold broken connections inside unbounded retry loops.
- Shed or bound load while the DB is not ready.
- Ensure post-recovery connection spikes stay within DBMS budgets.
- Monitor latency, errors, and recovery across the burst, not just one `SELECT`.

Use bounded thread counts and deadlines in concurrency tests. Never unleash unbounded threads to “stress” unprepared infrastructure.

## 15. Metrics to Collect as Recovery Proof

Strong operational tests record **milestones and metrics** for run-to-run comparison.

| Metric / event | Purpose |
| --- | --- |
| `db_restart_triggered_at` | Timestamp when orchestrator begins DB restart |
| `db_ready_at` | Timestamp when DB reports ready |
| `first_successful_jdbc_read_at` | First successful marker read by app |
| `first_successful_post_restart_commit_at` | First verified post-restart write and commit |
| `stable_recovery_at` | Timestamp meeting consecutive stability criteria |
| JDBC connection failures | Distinguish fault-window errors from lingering post-recovery errors |
| Pool active/idle/pending | Spot broken connections held, backlogs, and pool exhaustion |
| Connection creation/validation failures | Verify stale-connection replacement |
| Request error rate / latency | Measure impact on real endpoints |
| Query / pool / network timeouts | Separate timeout types rather than lumping together |
| Threads waiting on JDBC | Catch hung requests or leaks |
| Pending/unknown operations | Track writes requiring post-restart reconciliation |

Pools expose different metric names. Use your actual monitoring stack's names and **define measurements explicitly**. For example, “recovery duration” could mean fault-start to stability or DB-ready to app-recovered—two **different questions** that must be labeled distinctly.

### Defining Comparable Measurements

~~~text
T0 = orchestrator initiates DB restart
T1 = DB readiness succeeds
T2 = probe first reads marker successfully
T3 = probe write/commit and independent observer verify success
T4 = stability phase meets target criteria

DB downtime         = T1 - T0
App recovery lag    = T4 - T1
End-to-end recovery = T4 - T0
~~~

If T2 happens before the pool finishes clearing other stale connections, one successful read does not prove T4 is reached. You might require, for instance, **10 consecutive successful reads over 10 seconds** plus a verified new write transaction; exact thresholds are app/environment contracts, not fixed JDBC rules.

### Safe Logging

Do log:

- Fixed query IDs like `recovery.marker.read.v1`.
- Error class, timestamp, SQLState, and vendor error code when permitted by policy.
- Pool instance/role, wait duration, retry count, and evicted connection state.
- **Hashed or policy-managed** operation keys, avoiding customer IDs in metric labels.

Do not log:

- Passwords or credentialed URLs.
- SQL with interpolated sensitive parameters.
- Row data or business payloads.
- Uncontrolled full JDBC stack traces inside HTTP responses.
- Raw operation IDs/tenant/user IDs as high-cardinality metric labels.

## 16. Defining PASS/FAIL via Data State and Resources

Suggested verification rubric:

| Condition | PASS | FAIL |
| --- | --- | --- |
| Pre-restart committed marker | Reads back exact value | Missing or altered value |
| Pool recovery | New usable connections via same `DataSource` | Works only after app restart / creating a new pool |
| Requests during outage | Bounded duration and controlled errors | Hangs forever; threads/pool exhaust permanently |
| Post-restart write transaction | Commits cleanly; fresh observer reads it | Visible only to writer, or inconsistent state |
| Stale connections | Closed/evicted once detected broken | Repeatedly handed out to new operations |
| Post-recovery stability | Meets defined consecutive counts/latency/error rate | Passes once then errors return |
| Interrupted writes | Reconciled via idempotency | Retries duplicate records or lose tracking |
| Resource cleanup | Zero signs of connection/thread leaks | Pool pending/active keep climbing after recovery |
| Observability | Clear timeline and categorized errors | Only a generic “DB started” log |
| Test scope | Authorized test environment only | Unplanned impact on production data/DB |

**Never make a test pass solely on seeing one specific exception type** during the outage. Depending on timing and driver, errors may surface in `getConnection`, `isValid`, `executeQuery`, `ResultSet.next`, or `commit`. The true test oracle is **bounded failure duration, clean resource release, and accurate business functionality after recovery**.

## 17. Common Design Mistakes

### 17.1. Restarting the App Together with the Database

Restarting the Java service whenever the DB restarts creates a brand-new pool. That never proves the pool **self-heals** from stale connections. Keep the JVM and `DataSource` alive across the main scenario.

### 17.2. Checking Only `Connection.isClosed()`

~~~java
if (!connection.isClosed()) {
    // Wrong: assuming connection is definitely healthy.
}
~~~

`isClosed()==false` does not prove the server-side session is alive. Rely on driver/pool validation and real JDBC operations.

### 17.3. Creating a Separate DataSource for the Recovery Probe

If the probe creates a new pool after restart, it bypasses stale handles in the main pool and yields a **false positive**. The probe must share the exact `DataSource` the application uses before and after the fault.

### 17.4. Retrying Writes Infinitely

~~~java
while (true) {
    try {
        createPayment();
        break;
    } catch (SQLException ignored) {
        // Risk of creating multiple payments if the prior attempt committed.
    }
}
~~~

Lost responses do not prove failed writes. Use idempotency/reconciliation and bounded retries, never infinite loops.

### 17.5. Treating `SELECT 1` as Proof All Business Flows Are Healthy

A validation query can pass while business tables lack permissions, schemas drift, or write transactions fail. Verify **committed markers** and **new writes/independent reads** matching application scope.

### 17.6. Neglecting Connection Borrow Timeouts

`Statement.setQueryTimeout` does nothing while threads wait inside `DataSource.getConnection()` on an exhausted pool. Configure pool acquisition and connect timeouts explicitly.

### 17.7. Letting Failing Readiness Trigger Restart Loops

When liveness depends on the DB, orchestrators restart entire fleets during brief DB maintenance. Separate readiness from liveness per system goals.

### 17.8. Declaring Success Immediately After Restart

One passing `SELECT` can happen while stale connections remain in the pool or the DB handles a couple of requests before failing again. Require **sustained consecutive stability**, tracking errors and resources.

### 17.9. Testing Against Non-Persistent Storage

If a restart test wipes volumes or spawns a blank DB, pre-restart markers vanish due to the test harness rather than driver failure. Explicitly verify storage persistence across restarts.

### 17.10. Swallowing `SQLException` and Returning Defaults

~~~java
try {
    return repository.load();
} catch (SQLException ignored) {
    return Collections.emptyList(); // Can hide a DB outage.
}
~~~

This is a severe design flaw when “no records” has a completely different business meaning from “DB unavailable”. Services need properly categorized errors and deliberate fallback policies.

## 18. Practice Exercises

### Exercise 1 — Distinguishing Three Kinds of Readiness

A database container reports `running` and the app acquires a `Connection`, yet querying `orders` fails because migrations are still running.

**Question:** Can you declare the application functionally recovered?

**Hint:** No. A running process and open connection do not prove schemas, permissions, or business queries are ready.

### Exercise 2 — Stale Connection Pool

The service stays up while the DB restarts; the pool holds 20 idle connections from before restart. A request checks `isClosed()==false` and tries querying immediately.

**Question:** What can go wrong, and what should the test verify?

**Hint:** Server sessions may be dead even though Java handles look open. The pool must validate/evict broken connections and create fresh ones; test via the same `DataSource` and real SQL.

### Exercise 3 — Measuring Recovery Duration

`T0` is 10:00:00, DB ready at `T1` 10:00:18, first successful read at `T2` 10:00:21, verified new commit at `T3` 10:00:23, and stable criteria met at `T4` 10:00:29.

**Question:** What are the app recovery lag and end-to-end recovery duration?

**Hint:** `T4-T1 = 11 seconds`; `T4-T0 = 29 seconds`. Never declare stability at T2 alone.

### Exercise 4 — Indeterminate Commit

An app sends `COMMIT` for an order, the network drops, and JDBC throws `SQLException`. The request is re-sent.

**Question:** Should it insert a new order immediately? What design is needed?

**Hint:** Never retry blindly. Use an idempotency key/unique constraint and look up committed state once DB recovers before deciding.

### Exercise 5 — Why Query Timeout Is Not Enough

A pool has zero available connections; 100 threads wait on `getConnection()`. Every `PreparedStatement` sets `setQueryTimeout(3)`.

**Question:** Does that timeout free the pool-waiting threads?

**Hint:** No; no statement exists yet for query timeout to apply. Configure pool acquisition timeouts, thread bounds, and backpressure.

### Exercise 6 — Designing Fault Injection

Describe a two-variant test: restarting the DB while no transactions are running, and restarting right as a write transaction is about to commit.

**Hint:** The first verifies pool reconnection, pre-restart marker survival, and new writes. The second requires operation keys and reconciliation, without asserting every commit error rolled back.

### Exercise 7 — Health Checks

A system configures its liveness probe to run `SELECT 1`. During DB maintenance, every Java pod restarts repeatedly.

**Question:** What is a better separation between liveness and readiness?

**Hint:** Liveness checks Java process health; readiness reflects ability to serve DB-dependent requests. Separate synthetic business probes run with bounded frequency and timeouts.

### Exercise 8 — Analyzing Metrics

After the DB becomes ready, request error rate drops to 0, yet `pool.pendingConnections` keeps climbing and JDBC-waiting threads do not decline.

**Question:** Can you declare full recovery?

**Hint:** No. Check load, connection leaks, acquire timeouts, stuck threads, and resource stability criteria; brief zero error rates can mask growing backlogs.

## 19. Safe Recovery Drill Checklist

- [ ] Tests run strictly against an **authorized test database**, never causing unplanned production restarts.
- [ ] Persistent volumes/storage ensure committed data survives restarts.
- [ ] The Java service and **same `DataSource` instance remain running** in the primary scenario.
- [ ] Pre-restart marker is seeded/committed with a per-run unique identifier.
- [ ] DB readiness is checked without treating it as proof of app recovery.
- [ ] Parameterized `PreparedStatement`s read the marker and write the operation key.
- [ ] Pool borrow, connect/login, query, and network timeouts align with driver capabilities.
- [ ] Read probes use **bounded** retries and fail immediately on data corruption.
- [ ] Post-restart writes are **committed and verified from an independent connection**.
- [ ] Scenarios cover stale idle connections, in-flight reads, and interrupted write transactions.
- [ ] Writes with **uncertain commit outcomes** are never replayed blindly.
- [ ] Idempotency keys/unique constraints and reconciliation logic exist.
- [ ] Pool evicts broken connections with zero leaks or unbounded backlog growth.
- [ ] Liveness probes do not trigger restart loops during brief DB outages.
- [ ] Timeline T0..T4, pool metrics, SQL errors, and request latency are recorded.
- [ ] Logs and metrics omit credentials, SQL parameters, and sensitive payloads.
- [ ] Fixtures, pools, and fault-injection resources are cleaned up safely post-test.
- [ ] PASS is declared only when **read, write, and stability criteria** all succeed.

**Conclusion:** In JDBC, **verifying recovery after a database restart** goes far beyond watching the DB process or calling `Connection.isValid()`. A trustworthy test keeps the **Java service and `DataSource` running**, performs a controlled restart, confirms stale connections are not misused, measures the pool establishing healthy connections, **re-reads pre-restart committed data**, and **commits/verifies new writes from an independent connection**. Combining timeouts, bounded retries, idempotency, resource monitoring, and explicit stability criteria gives teams solid proof that recovery is both **functionally accurate and data-safe**.
