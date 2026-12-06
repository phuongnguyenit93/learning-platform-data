# Detecting Leaks and Long-Held Connections in a JDBC Connection Pool

In the **Connection Pooling** chapter, Java applications typically obtain a `Connection` from a pooled `DataSource`, run queries via `PreparedStatement`/`ResultSet`, and then call `close()`. The pool reuses physical connections to avoid repeatedly paying the cost of opening new connections to the database. This mechanism boosts throughput, yet a connection that **is not returned** or **is held too long** can force other requests to wait, even though their SQL is completely normal.

For example, a customer-lookup API borrows a connection, runs `SELECT`, and returns a result. If an error branch forgets to close the connection, the number of borrowed connections (*active/borrowed*) can climb steadily until hitting the pool limit. In another case, code **does close** the connection, but holds it during an external HTTP API call or a very slow report export: the pool still exhausts because each request occupies the resource for too long. The two situations share similar symptoms yet require different fixes.

This lesson explains how to identify **connection leaks** and **long-held connections**, read pool metrics, measure borrow/return times, use vendor leak-detection warnings when supported, find causes in CRUD/transactions/batching, and fix them with standard JDBC lifecycles. Examples primarily use `DataSource`, `Connection`, and `try-with-resources`; HikariCP snippets are explicitly noted as **library APIs outside standard JDBC**.

## 1. Understanding the Pooled Connection Lifecycle

Typical flow:

```text
Request / Job
    |
    v
DataSource.getConnection()  -----> Pool selects usable connection
    |                                     |
    v                                     v
Connection borrowed                 active increases
    |
    +--> PreparedStatement.executeQuery/executeUpdate
    |          |
    |          +--> ResultSet / transaction / batch
    |
    v
Connection.close()  -------------> Returns logical connection to pool
                                         |
                                         v
                                 active decreases; idle increases
```

In common pool setups, the `Connection` received by code is a **logical representation** (*proxy/wrapper*) of a physical connection. Calling `connection.close()` usually means **returning usage rights to the pool**, not necessarily closing the DB socket. When the pool decides to discard a broken, expired, or shutting-down connection, it may then close the physical connection. Exact behavior depends on the pool implementation.

Distinguish carefully:

- **True leak:** the application borrows a connection and fails to return it on paths where it should; e.g., forgetting `close()` when an exception is thrown.
- **Long hold:** the connection is eventually returned, but the interval from successful `getConnection()` to `close()` is abnormally large, making other requests wait.
- **Pool exhaustion:** a shortage of available connections; may stem from leaks, slow queries, transactions/DB locks, traffic exceeding capacity, or pool configuration. **You cannot conclude a leak solely from timeout errors.**
- **Broken physical connection:** the DB closes the socket, the network drops, or the connection is marked unusable. This is not automatically a leak bug; the pool must validate and replace connections per policy.

### Why Closing `Statement`/`ResultSet` Alone Is Not Enough

`ResultSet` belongs to `Statement`, and statements belong to `Connection`. Closing child objects is necessary to free cursors and resources, but **does not replace returning `Connection` to the pool**:

```java
Connection connection = dataSource.getConnection();
PreparedStatement ps = connection.prepareStatement(
        "SELECT email FROM customer WHERE id = ?");
// If SQLException is thrown here without finally/try-with-resources,
// both ps and connection may remain unclosed.
```

The best design is for every place that borrows a connection to also have an explicit closing rule, unless the connection is managed entirely by an outer transaction manager.

## 2. Symptoms and Metrics to Monitor

Pools generally expose an equivalent set of metrics, though metric names vary by library and observability system:

| Metric/Signal | Meaning | Careful Interpretation |
| --- | --- | --- |
| **Active / in-use / borrowed** | Connections currently borrowed | Constantly high does not automatically prove a leak; could be long requests or high demand |
| **Idle / available** | Connections idle in the pool | Zero during load spikes can be normal if the pool is busy |
| **Total / pool size** | Connections managed by the pool | Usually equals active plus idle; may fluctuate with creation/eviction policies |
| **Pending / waiting threads** | Requests waiting to borrow a connection | Sustained waiting alongside active near max indicates contention |
| **Acquisition / borrow wait time** | Wait time for `getConnection()` to succeed | Rises when available connections run low or the pool hits issues |
| **Checkout / hold duration** | Time between borrowing and returning a connection | Direct signal for locating long-held connections |
| **Acquisition timeout count** | Waits exceeding pool-configured limit | Must investigate root cause rather than just growing pool size |
| **DB sessions / long-running transactions** | Connection session state on DB side | Helps distinguish slow SQL, lock waits, and idle-in-transaction connections |

Do not look at just a single metric snapshot. Watch **trends over time**, traffic rises/drops, recent deployments, concurrent request counts, and corresponding DB metrics.

A suspicious pattern:

```text
Active: 2 -> 4 -> 6 -> 8 -> 10 -> 10
Idle:   8 -> 6 -> 4 -> 2 ->  0 ->  0
Waiters:0 -> 0 -> 0 -> 1 -> 5 -> 12
```

Numbers are illustrative only. The **hypothesis** is that the pool is not getting enough connections returned; check hold times and stack traces. If active drops back to normal after a heavy processing burst, it may be a *long hold*, not a permanent leak.

### Relationship Between Load, Hold Time, and Connection Count

Under steady load, concurrent connection demand tends to grow when **DB work units per second** or **average hold time per connection** rises. You can use intuition from Little's Law:

```text
Average busy connections
    approximately
DB work units completed per second
    multiplied by
Average connection hold time (seconds)
```

This is qualitative reasoning about capacity, not a formula guaranteeing sufficient pool size for all loads. With long-tailed latency distributions, spikes, or lock-waiting transactions, measure high percentiles and waiting requests as well.

## 3. Common Leak Causes in JDBC Code

### Not Closing on All Exception Paths

```java
// WRONG: no finally or try-with-resources.
Connection connection = dataSource.getConnection();
PreparedStatement ps = connection.prepareStatement(
        "UPDATE account SET status = ? WHERE id = ?");
ps.setString(1, "ACTIVE");
ps.setLong(2, accountId);
ps.executeUpdate();
connection.close(); // Skipped if any step above throws an error.
```

Conversely, `try-with-resources` guarantees declared resources will be attempted to close even when parameter binding or SQL execution fails.

### Returning a Connection-Dependent `ResultSet`/`Stream` Outside Ownership Scope

```java
// UNSAFE DESIGN: who closes the connection, and when?
public ResultSet loadRows() throws SQLException {
    Connection c = dataSource.getConnection();
    PreparedStatement ps = c.prepareStatement("SELECT * FROM customer");
    return ps.executeQuery();
}
```

If the caller forgets to close the entire resource chain, the connection stays held. If the repository closes the connection before returning, the `ResultSet` is no longer safely usable. Instead, **read/map results inside the open-connection scope**, returning DTOs or an appropriate disconnected dataset; for streaming, design an API where the consumer explicitly manages lifecycle.

### Borrowing a Connection Before Non-DB Work

```java
// WRONG HOLD SCOPE (even though close runs at the end).
try (Connection connection = dataSource.getConnection()) {
    callExternalPaymentApi();     // May take seconds or time out.
    generateLargePdfDocument();   // May consume heavy CPU/I/O.
    persistPayment(connection);   // Only this step needs the DB.
}
```

If non-DB steps do not require the same transaction, execute them before/after the connection-borrow scope. If business logic must coordinate DB and external systems, design idempotency, outbox, saga, or appropriate consistency workflows; **never solve it by holding a connection across a slow network call**.

### Leaving a Transaction Open

`setAutoCommit(false)` does not automatically `commit` or `rollback`. An open transaction can hold locks, snapshots, and the connection; subsequent queries may wait on locks while the pool still sees the connection as borrowed. Even read-only transactions can hold DB resources if prolonged.

### Async Handling With Wrong Ownership

Passing a `Connection` to an async task and closing it in the original request, or conversely letting a callback hold the connection indefinitely, easily causes bugs. Most JDBC applications should **borrow and return connections within the same synchronous unit of work**; only pass connections across threads if the provider's contract and transaction manager allow and verify it.

## 4. Writing a Repository That Returns Connections to the Pool

Example reading one customer via `DataSource`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class CustomerRepository {
    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<String> findEmail(long id) throws SQLException {
        String sql = "SELECT email FROM customer WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                if (rs.next()) {
                    return Optional.ofNullable(rs.getString("email"));
                }
                return Optional.empty();
            }
        }
    }
}
```

Success paths, missing-row paths, and exception paths all pass through resource closing. `ResultSet` closes before `PreparedStatement`, and `Connection` closes last. With a pooled `DataSource`, logical connection `close()` returns the connection to the pool when state is valid.

**Do not treat `Connection.close()` as optional** merely because a pool is used. That is the exact signal for the pool to reclaim the connection.

If a repository receives a `Connection` from a caller (such as in a multi-step transaction), the repository **should not close the caller's connection itself**. In that case, the layer that borrowed/owns the connection must guarantee one place ends the transaction and returns the connection; this responsibility should be reflected in APIs and code review rules.

## 5. Measuring Borrow Wait Time and Connection Hold Time

A simple technique is measuring two distinct intervals:

1. **Acquisition time:** from before `dataSource.getConnection()` until receiving the connection.
2. **Hold time:** from receiving the connection until after the `try-with-resources` block has closed/returned it.

Use `System.nanoTime()` to measure **elapsed time** instead of taking differences from system clock `currentTimeMillis()`, since wall clocks can jump.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.concurrent.TimeUnit;
import javax.sql.DataSource;

public static long countCustomers(DataSource dataSource) throws SQLException {
    long acquisitionStarted = System.nanoTime();
    Connection connection = dataSource.getConnection();
    long borrowedAt = System.nanoTime();

    try (connection) { // Java 9+: connection is effectively final.
        try (PreparedStatement ps = connection.prepareStatement(
                "SELECT COUNT(*) FROM customer");
             ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                throw new SQLException("COUNT(*) returned no rows");
            }
            return rs.getLong(1);
        }
    } finally {
        long releasedAt = System.nanoTime(); // connection.close() has run.
        long acquireMs = TimeUnit.NANOSECONDS.toMillis(
                borrowedAt - acquisitionStarted);
        long holdMs = TimeUnit.NANOSECONDS.toMillis(
                releasedAt - borrowedAt);

        System.out.printf(
                "JDBC customer-count acquire=%dms hold=%dms%n",
                acquireMs, holdMs);
    }
}
```

This example measures **successful `getConnection()` calls**. If `getConnection()` throws `SQLException` due to timeout, record wait time in a separate catch block around acquisition. In production, use labeled metrics/logging such as `operation=customer-count` rather than `System.out`.

**Accuracy note:** `holdMs` includes closing/returning the connection, while `acquireMs` can include validating/creating a physical connection if the pool needed to replenish resources. A long hold duration does not prove SQL is the culprit; separately measure **SQL execution time**, lock wait time, and data processing time within the same scope.

Do not log raw SQL containing user values or connection identifiers containing credentials. Only log safe operation names, durations, success/failure states, SQLState codes if present, and non-sensitive correlation IDs.

## 6. Detecting Leaks With Pool Features: HikariCP Example

`DataSource` is the standard JDBC API, whereas pool monitoring capabilities **are not standardized in `javax.sql.DataSource`**. HikariCP is a popular pool library featuring `leakDetectionThreshold`: if a connection stays borrowed longer than the threshold, the pool can log a warning and the stack trace of the borrow site.

Illustrative configuration example (requires `com.zaxxer:HikariCP` dependency):

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

HikariConfig config = new HikariConfig();
config.setJdbcUrl(System.getenv("JDBC_URL"));
config.setUsername(System.getenv("DB_USER"));
config.setPassword(System.getenv("DB_PASSWORD"));

config.setMaximumPoolSize(10);
config.setConnectionTimeout(3_000);       // milliseconds, example.
config.setLeakDetectionThreshold(10_000); // milliseconds, example.

try (HikariDataSource pool = new HikariDataSource(config)) {
    CustomerRepository repository = new CustomerRepository(pool);
    System.out.println(repository.findEmail(42L));
}
```

**Configuration values are illustrative only**, not fixed recommendations for every system. The leak detection threshold must exceed legitimate connection hold times under normal load, and pool limits must be chosen from real measurements alongside DB capacity. Environment variables must also be checked for presence; production systems should use proper secret management and never print passwords to logs.

### A “Possible Connection Leak” Warning Is Not a Final Verdict

- The stack trace in the warning usually points to **where the connection was borrowed**, without pinpointing which statement was slow or where `close()` was omitted.
- A slow report that later calls `close()` may still trigger a *suspected leak* warning, even though it is not a permanent leak. Some pool versions also log an event when the connection is eventually returned after the warning.
- Absence of warnings **does not prove the system has no leaks**. Check threshold values, log levels, whether the feature is enabled, code paths, and metrics.
- Enabling warnings across many pools and instances can produce large log volume; enable or tune thresholds according to a diagnostic plan rather than treating it as a leak fix.

HikariCP also provides `HikariPoolMXBean`, exposing point-in-time measurements:

```java
import com.zaxxer.hikari.HikariPoolMXBean;
import com.zaxxer.hikari.HikariDataSource;

public static void printPoolState(HikariDataSource pool) {
    HikariPoolMXBean state = pool.getHikariPoolMXBean();
    if (state == null) {
        return; // Pool not active yet or MXBean unavailable.
    }

    System.out.printf(
            "active=%d idle=%d total=%d awaiting=%d%n",
            state.getActiveConnections(),
            state.getIdleConnections(),
            state.getTotalConnections(),
            state.getThreadsAwaitingConnection());
}
```

Instantaneous gauges can change right after getter calls; do not treat them as an absolutely atomic snapshot. For long-term observation, integrate JMX/metrics (such as the application's observability stack) and store time series.

**Portability:** configuration names, warning definitions, MXBean methods, and metrics support belong to **HikariCP**, and do not apply verbatim to Apache Commons DBCP, c3p0, or application-server pools. For other pools, read their respective documentation. Do not cast an arbitrary `DataSource` to `HikariDataSource`.

## 7. Distinguishing Leaks From Slow Queries Using Evidence

When active is high and waiters are rising, ask:

| Situation | Additional Observation | Appropriate Hypothesis |
| --- | --- | --- |
| Active rises steadily, never drops back after load ends | Repeated checkout stack, requests finished yet connections not returned | A code path forgot `close()` |
| Active is high during report generation, then drops | Long hold times on some operations; no leftover connections after job ends | Long-held, not necessarily a leak |
| SQL time is very high, DB has many sessions waiting on locks | Thread stacks waiting inside `executeQuery/executeUpdate` | Queries/DB locks keeping connections busy |
| Many threads wait on `getConnection()`, DB activity is low | Pool has no more connections to issue; where are borrowed connections? | Leak, long hold, or overly low pool limit |
| High acquisition time yet active is not near limit for long | Pool/DB may be creating/validating connections slowly or network failing | Do not conclude a leak |
| Log “connection leak detected” followed by connection-returned notice | Hold time exceeded threshold, yet connection was returned | Slow-return warning, insufficient to prove a true leak |

Besides pool metrics, you can use:

- **Thread dumps / stack traces** to see threads waiting on connection borrow, executing SQL, waiting on locks, or handling HTTP while holding a connection.
- **DB monitoring** to inspect running SQL, locks, and sessions in idle-in-transaction state (if provided by the DB).
- **Per-request tracing** to correlate borrow/return timestamps with HTTP endpoints, jobs, SQL durations, and non-DB calls.
- **SQLState/vendor code logs** when timeout/connection/transaction errors occur, without assuming all drivers report identical codes.

If code has long-running transactions, investigate **transaction boundaries first** before increasing pool connection counts. Increasing pool size can temporarily mask leaks while putting extra pressure on DB session limits.

## 8. Transactions: Avoiding Connections in Indeterminate State

A CRUD transaction comprising multiple operations must use **the same `Connection`** and end explicitly. A money-transfer example solely illustrating connection boundaries:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class TransferRepository {
    private final DataSource dataSource;

    public TransferRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(long from, long to, BigDecimal amount)
            throws SQLException {
        if (from == to || amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid transfer details");
        }

        try (Connection connection = dataSource.getConnection()) {
            // This self-owned transaction pattern requires the borrowed
            // connection not already be inside an outer transaction.
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                        "Example requires autoCommit=true on entry");
            }

            connection.setAutoCommit(false);
            boolean transactionEnded = false;
            try {
                String debitSql = """
                        UPDATE account
                        SET balance = balance - ?
                        WHERE id = ? AND balance >= ?
                        """;
                try (PreparedStatement ps =
                        connection.prepareStatement(debitSql)) {
                    ps.setBigDecimal(1, amount);
                    ps.setLong(2, from);
                    ps.setBigDecimal(3, amount);
                    if (ps.executeUpdate() != 1) {
                        throw new SQLException(
                                "Source not found or insufficient balance");
                    }
                }

                String creditSql =
                        "UPDATE account SET balance = balance + ? WHERE id = ?";
                try (PreparedStatement ps =
                        connection.prepareStatement(creditSql)) {
                    ps.setBigDecimal(1, amount);
                    ps.setLong(2, to);
                    if (ps.executeUpdate() != 1) {
                        throw new SQLException("Destination not found");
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
                // Do not setAutoCommit(true) when rollback failed:
                // it could cause an unintended commit.
            }
        }
    }
}
```

The example assumes an `account(id, balance)` table with an exact SQL numeric type (`DECIMAL`), `amount` normalized to business decimal precision, and a DB supporting transactions on that table. Each step's `PreparedStatement` is closed immediately, and the transaction ends before returning the connection.

Even on error paths, `try-with-resources` attempts to close `Connection`. If `rollback()` fails, the connection may be in an untrustworthy state; **the application must not assume the pool safely reset all properties**. Depending on the pool/driver, mark or evict the broken connection using vendor mechanisms and monitor cleanup errors. If `commit()` fails due to connection loss, the transaction outcome may also be indeterminate; do not automatically retry a transfer command without idempotency.

**Separating ownership:** When using Spring/JTA or another transaction manager, repositories do not toggle `autoCommit` themselves or manually `close()` connections managed by the transaction manager. Let the transaction-owning layer decide commit/rollback and return to the pool.

## 9. Workloads That Commonly Cause Long-Held Connections

### Queries Reading Many Rows or BLOBs/CLOBs

Streaming `ResultSet`s can reduce Java memory consumption while holding the connection throughout reading. If results are processed slowly, the pool sees the connection active for a long time. `ResultSet.getBinaryStream()` or `getCharacterStream()` usually requires keeping JDBC resources open until the stream is fully consumed. **Never return a stream bound to a ResultSet without an explicit closing contract.**

Solutions depend on the problem:

- Paginate or split into small read batches using parameterized SQL, returning the connection early after each batch.
- Process and write to a destination within a scope having appropriate timeouts/monitoring, if direct streaming is mandatory.
- When offline processing is needed, map to DTOs or `CachedRowSet` for **moderate** datasets and close the connection; note that offline copies consume heap.
- Do not blindly increase `fetchSize` or toggle cursor modes: how drivers implement streaming, transactions, and fetch size varies.

### Large Batches, Multi-Table Updates

A lengthy `executeBatch()` can hold a connection and transaction long due to statement count, locks, DB logging, or networking. Splitting batches into chunks can reduce per-turn connection hold time, though if each chunk commits separately the business logic must **tolerate partial completion**; design retries and idempotency accordingly.

### Network Calls, Sleeps, CPU Processing Inside Transactions

Do not perform non-DB work inside a transaction scope unless consistency design requires it and timeouts have been evaluated. Avoid holding connections while waiting for user confirmation, calling payment APIs, or awaiting background tasks. When coordinating multiple systems, consider outbox or a stateful application workflow.

### N+1 Query Loops

Dozens of sequential `SELECT` statements on the same connection can prolong checkout even when each SQL query is fast. Investigate query counts per request, consider `JOIN`s, ID-set queries, or suitable batching; ensure correctness before optimizing.

## 10. Systematic Diagnostic Procedure

When timeouts appear while borrowing connections, a helpful sequence is:

1. **Record the symptoms:** timestamp, endpoint/job, deployed version, running request count, acquisition timeout, and pool limit.
2. **Read metric series:** active, idle, total, waiting, acquisition duration, and hold duration. Compare against healthy baselines.
3. **Group operations:** which operations have long hold times? Is their SQL slow? Are there network calls or file processing inside connection scope?
4. **Enable diagnostics carefully:** use the pool's leak-detection mechanism if available, capture borrow-site stacks, avoid overly low noisy thresholds.
5. **Cross-check the DB:** inspect sessions running SQL, waiting on locks, or idle-in-transaction; check long-running transactions.
6. **Inspect code along exception paths:** do all `return`, `throw`, cancellation, timeout, and callback paths return the connection? Who owns the connection when repositories are called from a transaction manager?
7. **Reproduce in test environment:** generate controlled repeated load, record active/waiters, and verify active drops after load stops.
8. **Fix root cause:** add `try-with-resources`, narrow hold duration, finish transactions, fix SQL/locks, or size capacity per measured data.
9. **Regression test:** test success paths, exceptions, timeouts, task cancellations, failed rollbacks, and temporary DB disconnect scenarios.

Do not simply raise `maximumPoolSize` and assume the incident is over. If every request fails to return connections, a larger pool only delays exhaustion. If the cause is the DB failing to keep up, more connections can worsen resource contention.

## 11. Tests for Leaks and Long-Held Connections

Practice on a test pool with a small connection limit, e.g., max **2** connections, never connecting to production data:

1. **Happy path:** call `CustomerRepository.findEmail(...)` multiple times. Observe active rising during work and returning low on completion.
2. **Error path:** intentionally use invalid SQL or constraint-violating parameters and verify after the exception that the connection is still returned; do not infer resource cleanup simply from the request returning HTTP 500.
3. **Controlled leak:** in an isolated test, borrow a connection and intentionally skip `close()` temporarily; confirm waiter/acquisition timeouts rise when the pool runs out. Then the test must close **all borrowed connections** in `finally` to avoid leaving leaks in the test environment.
4. **Long hold:** hold a connection in a controlled scope and return it after the diagnostic threshold; compare the warning stack with hold duration metrics. After return, active must drop. This test shows that a leak warning **is insufficient** to prove a real leak.
5. **DB lock:** open transaction A updating a row without committing; have transaction B try updating the same row in the test environment. Observe B can wait on locks and hold its connection even though both pieces of code use `try-with-resources`. Always set timeouts and roll back transactions.
6. **Stream/BLOB:** read large content via `ResultSet.getBinaryStream()`, compare connection hold time against chunked reading or safe copying at another layer.
7. **Regression:** execute concurrent tests multiple times. After all requests/jobs finish, verify the pool has no inexplicably held connections and no lingering waiters.

For multithreaded tests, use synchronization tools like `CountDownLatch` to coordinate borrow/return timing instead of relying solely on `Thread.sleep(...)`. Add test timeouts so CI does not hang on deadlocks. Do not keep `Connection` across threads just to reduce borrow counts; each task should have an explicit ownership and closing scope.

### Self-Check Questions

- Why does `Connection.close()` in a pooled application usually not close the DB socket immediately?
- Is active equal to the maximum limit and idle equal to 0 sufficient to confirm a connection leak? What additional data is needed?
- Does a `leakDetectionThreshold` warning prove a connection was never returned?
- Why can a fast `SELECT` query still cause a connection to be held for a long time?
- Why does moving HTTP API calls outside `try (Connection ...)` usually reduce pool contention?
- Can `Statement.close()` replace `Connection.close()` in the responsibility of returning a connection?
- When `rollback()` fails, why shouldn't you automatically enable `autoCommit(true)` to “reset” the connection?
- In a system using a transaction manager, which layer must bear final responsibility for `commit`, `rollback`, and returning the connection?

## 12. Operational Checklist

| Item to Confirm | Objective |
| --- | --- |
| Every `getConnection()` has an owner and a closing path | No leaks from missed error branches |
| `PreparedStatement`/`ResultSet` closed within valid scope | Do not hold cursors, streams, or JDBC resources too long |
| Transactions end explicitly before returning connection | Limit prolonged locks and session state |
| No holding connections across unnecessary non-DB I/O | Shorten borrow duration |
| Metrics for active/idle/waiters/acquisition/hold exist | Distinguish leaks, high load, and slow SQL |
| Leak-detection tooling matches pool version | Locate borrow stacks rather than guessing from thresholds |
| Pool limits configured from load and DB capacity | Avoid masking leaks with unbounded pool growth |
| Error, cancellation, and timeout paths tested | Verify resources return when business operations fail |

**Key takeaway:** In pooled JDBC, `Connection.close()` usually means **returning the connection to the pool**. A **true leak** is failing to return the connection; a **long hold** is returning it too slowly. Both can push active to its limit and cause timeouts for other requests. Measure borrow/return times, watch active/idle/waiters, combine traces from code and DB, use `try-with-resources` with clear ownership, end transactions early, and only tune pool configuration after finding the root cause.
