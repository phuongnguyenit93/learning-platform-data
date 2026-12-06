# Configuring Pools and Diagnosing Connection Exhaustion in JDBC

## 1. Lab context: API slows down despite simple SQL

A Java service handles order-lookup requests using `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`. In development, the API responds in tens of milliseconds. Once user traffic rises, errors start appearing:

```text
Unable to acquire JDBC connection within configured timeout.
Pool: active=10, idle=0, total=10, waiting=27
```

This is **connection pool exhaustion**: callers invoking `getConnection()` fail to receive an available connection before the wait deadline expires. It **does not automatically mean** the database ran out of connections, the driver broke, or the `SELECT` itself was slow; many requests may never even have obtained a `Connection` to run SQL.

Within the **Integrated Practice** chapter of the **JDBC** module, this lesson brings together drivers, `DataSource`, `PreparedStatement`, `ResultSet`, parameterized SQL, CRUD, transactions, batching, error handling, and performance. The focus is configuring a pool deliberately, safely reproducing pool exhaustion in a test environment, gathering evidence, and fixing the true root cause.

**After this lesson, you will be able to:**

1. Explain logical vs. physical connection lifecycles in a pool.
2. Configure pool settings with explicit units, bounds, and meanings.
3. Distinguish pool acquisition timeout from login/connect, query, and network timeouts.
4. Reproduce pool exhaustion deterministically with a small Java program without harming the database.
5. Read active/idle/total/pending metrics to diagnose leaks, slow SQL, long transactions, traffic bursts, or failures opening new connections.
6. Cross-reference pool state against PostgreSQL's `pg_stat_activity` within granted privileges.
7. Write repositories and transactions that never leak connections, even when `SQLException` occurs.
8. Design regression tests, monitoring, and pool tuning plans grounded in representative workloads.

> **Principle:** “Increase `maximumPoolSize`” is not the default answer to pool exhaustion. First discover why connections are held so long or why new connections cannot be created, then balance total connections against actual database capacity.

## 2. How does a connection pool work?

### 2.1. Unpooled vs. pooled

Opening a physical connection per call looks like:

```text
Request -> open TCP/TLS + DB login -> run SQL -> close physical connection
```

With a connection pool:

```mermaid
flowchart LR
    A["HTTP request / Batch job"] --> B["DataSource.getConnection()"]
    B --> C{"Valid idle connection available?"}
    C -->|Yes| D["Borrow logical connection"]
    C -->|No, room to grow| E["Open new physical connection"]
    C -->|No, pool at max| F["Wait for connection return"]
    E --> D
    F -->|Returned in time| D
    F -->|connectionTimeout expires| G["SQLException timeout"]
    D --> H["PreparedStatement / ResultSet / transaction"]
    H --> I["Connection.close()"]
    I --> J["Return logical connection to pool"]
    J --> C
```

`DataSource.getConnection()` returns a **logical** `Connection` that application code uses under the JDBC contract. On typical pools, `connection.close()` returns the handle to the pool for reuse rather than closing the underlying TCP socket. Physical connection lifecycles—health checks, max age, broken sockets, and pool shutdown—are managed by the pool.

**Consequence:** if a repository forgets `close()`, the pool considers the connection still borrowed even after SQL finishes; once all slots are held, incoming requests wait or time out.

### 2.2. Metrics to distinguish

| Metric | Practical meaning |
|---|---|
| **Active** | Connections currently borrowed/in use per the pool |
| **Idle** | Connections currently available in the pool |
| **Total** | Physical connections managed by the pool (active + idle at a steady instant) |
| **Pending / Waiting** | Threads/callers currently waiting to borrow a connection |
| **Maximum pool size** | Configured upper bound of managed connections |
| **Connection acquisition latency** | Time from before `getConnection()` until receiving a connection or error |
| **Connection usage / held time** | Duration a connection is held between borrow and `close()` |

Snapshots are **point-in-time observations** and can shift between reads; do not expect metrics polled through separate APIs at slightly different instants to sum up algebraically.

Pool exhaustion typically shows `active ≈ maximumPoolSize`, `idle = 0`, and `pending > 0`. Yet if `total` remains below maximum while callers wait, investigate **new connection creation** (DB unreachable, session limits, network, auth, validation) rather than assuming a leak.

### 2.3. “Pool exhausted” differs from “Database out of connections”

Though related, these two failures are distinct:

- **Application pool exhausted:** e.g., pool max is 10 and all 10 are borrowed, while the DB may still accept connections from other apps.
- **Database hit max sessions/connections:** the DB refuses new sessions; the pool may sit at `total < maximumPoolSize` unable to grow.
- **Pool timeout from hanging connection creation:** new connections stall during DNS/TCP/TLS/auth or DB overload.
- **Intermediate proxy pool timeout:** architectures using PgBouncer or DB proxies impose their own limits.

Always inspect **both the application/pool side and the DB side**.

## 3. Choosing practice tools and environment bounds

This lesson uses:

- Java 17+ and standard JDBC APIs (`javax.sql.DataSource`, `java.sql.Connection`, `PreparedStatement`, `ResultSet`).
- **HikariCP** to illustrate a concrete connection pool. `HikariConfig`, `HikariDataSource`, and `HikariPoolMXBean` belong to HikariCP, **not standard Java SE/JDBC**.
- **PostgreSQL** as the illustrative DB; `pg_stat_activity` in diagnostics is PostgreSQL-specific.
- JUnit 5 in the testing section when test dependencies are present; the standalone Java examples require only HikariCP and the JDBC driver.

If your project uses Oracle JDBC, MySQL Connector/J, SQL Server JDBC, or another pool, keep the JDBC principles intact while **adapting driver properties, pool metrics, and DB diagnostic SQL** to your actual stack. Never assume HikariCP properties exist on every `DataSource`.

### 3.1. Preparing an isolated environment

Practice only on a **test** database and pool. Supply a reachable JDBC URL, a suitably privileged DB user, and environment variables kept outside source code:

```text
LAB_JDBC_URL=jdbc:postgresql://localhost:5432/jdbc_lab
LAB_DB_USER=lab_user
LAB_DB_PASSWORD=<secret supplied via environment>
```

The password placeholder above is **symbolic**, not a real credential. Never commit credentials to repositories or log URLs containing secrets.

In Maven/Gradle, add **HikariCP** and **PostgreSQL JDBC driver** versions compatible with your JDK/environment. Never hardcode a version from a tutorial as a permanent security recommendation; select and pin versions vetted through your project's dependency policy.

When using JPMS, verify module/automatic-module names for external libraries; the snippets below assume proper build classpath/module-path setup.

## 4. Pool configuration: key parameters and units

### 4.1. Illustrative HikariCP factory

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

public final class LabPoolFactory {
    private LabPoolFactory() {}

    public static HikariDataSource create(
            int maxPoolSize, long borrowTimeoutMs
    ) {
        if (maxPoolSize < 1 || borrowTimeoutMs < 250) {
            throw new IllegalArgumentException(
                    "Invalid pool/timeout limits");
        }

        HikariConfig cfg = new HikariConfig();

        cfg.setPoolName("jdbc-lab-pool");
        cfg.setJdbcUrl(requiredEnv("LAB_JDBC_URL"));
        cfg.setUsername(requiredEnv("LAB_DB_USER"));
        cfg.setPassword(requiredEnv("LAB_DB_PASSWORD"));

        cfg.setMaximumPoolSize(maxPoolSize);
        cfg.setMinimumIdle(0);

        // Milliseconds: wait budget to borrow a Connection from HikariCP.
        cfg.setConnectionTimeout(borrowTimeoutMs);

        // Must be smaller than connectionTimeout in this setup.
        cfg.setValidationTimeout(500);

        cfg.setIdleTimeout(600_000);
        cfg.setMaxLifetime(1_800_000);

        // 0 = disable leak-detection warning in basic lab.
        cfg.setLeakDetectionThreshold(0);

        return new HikariDataSource(cfg);
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing environment variable: " + name);
        }
        return value;
    }
}
```

**Example precondition:** pass `borrowTimeoutMs` greater than `500` when calling `create(...)`, since validation timeout here is 500 ms and must be shorter than connection timeout; later examples use 1,200 or 2,000 ms. If configuring shorter timeouts, shrink validation timeout accordingly within HikariCP bounds.

`HikariDataSource` owns the pool and must be **closed when the app or lab shuts down**—never create and discard a new `HikariDataSource` per request.

### 4.2. Meaning of each parameter

| HikariCP property | Example | Unit and notes |
|---|---:|---|
| `maximumPoolSize` | 10 | Maximum connections; not requests per second |
| `minimumIdle` | 2 | Target idle count; `0` lets the pool shrink, not “disable” it |
| `connectionTimeout` | 2,000 | **Milliseconds** waiting to borrow; expiry may throw `SQLTransientConnectionException` |
| `validationTimeout` | 1,000 | **Milliseconds** limit for connection liveness validation; keep below connection timeout |
| `idleTimeout` | 600,000 | **Milliseconds** before excess idle connections retire; governed by `minimumIdle` |
| `maxLifetime` | 1,800,000 | **Milliseconds** target max age of a physical connection; active connections are not forcibly severed mid-use solely for reaching max age |
| `leakDetectionThreshold` | 15,000 | **Milliseconds** held before logging a suspected-leak warning when enabled; `0` disables |
| `poolName` | `orders-pool` | Stable name distinguishing pools in logs/metrics |
| `autoCommit` | `true` (configurable) | Default state on handed-out connections; must align with transaction manager |

Table values are **design examples**, not universal tuning defaults. In the lab, `minimumIdle=0` demonstrates on-demand connection creation; in production, choose `minimumIdle` based on recovery after idle periods and connection setup cost.

Two easy mistakes:

1. When `minimumIdle` equals `maximumPoolSize`, `idleTimeout` will not shrink idle connections the way people often assume. Do not tweak idle timeout and wonder why the pool stays at full size.
2. Size `maxLifetime` comfortably below DB/proxy/network idle timeouts; it is not a deadline on long-running queries holding connections, nor does it reclaim leaked connections.

### 4.3. Separating pool timeout from login, SQL, and network timeouts

| Wait phase | Mechanism | Unit |
|---|---|---|
| Borrowing a connection from **HikariCP** | `HikariConfig.setConnectionTimeout(long)` | **Milliseconds** |
| Establishing a connection via `DataSource` | `DataSource.setLoginTimeout(int)` | **Seconds** |
| Socket/connect inside JDBC driver | Driver-specific properties | Per driver docs |
| SQL execution | `Statement.setQueryTimeout(int)` | **Seconds** |
| Certain network ops on a connection | `Connection.setNetworkTimeout(Executor, int)` | **Milliseconds** |
| API / job deadline | Gateway / framework / app | Per respective API |

The phrase “connection timeout” across configs causes frequent confusion. In HikariCP, `connectionTimeout` is **how long a borrower waits for a connection from the pool**; never equate it directly with a driver TCP connect timeout. It may cover pool wait time while creating/validating a connection, yet it never replaces all driver/network timeouts.

For example: once a connection is borrowed, if `ps.executeQuery()` hangs for 30 seconds, `connectionTimeout=2_000` **will not abort the SQL**. Conversely, if a request times out inside `getConnection()`, `setQueryTimeout(5)` **cannot help** because no statement exists yet.

## 5. Sample repository: borrowing and returning connections properly

Suppose we have an orders table:

```sql
CREATE TABLE lab_orders (
    order_id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL
);

INSERT INTO lab_orders(order_id, status, total_amount)
VALUES
    (101, 'PENDING', 250000.00),
    (102, 'PAID', 120000.00);
```

This SQL suits PostgreSQL; when rerunning with the same fixture, reset data or use an isolated schema to avoid primary-key collisions.

A repository adhering to proper `DataSource` lifecycles:

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;

public final class OrderRepository {
    public record OrderRow(
            long id, String status, BigDecimal totalAmount
    ) {}

    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Optional<OrderRow> findById(long id)
            throws SQLException {
        String sql = """
                SELECT order_id, status, total_amount
                FROM lab_orders
                WHERE order_id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps =
                     connection.prepareStatement(sql)) {
            ps.setLong(1, id);
            ps.setQueryTimeout(5); // 5 SECONDS, not 5 ms.

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                long orderId = rs.getLong("order_id");
                if (rs.wasNull()) {
                    throw new SQLException(
                            "order_id must not be NULL");
                }

                String status = rs.getString("status");
                BigDecimal amount =
                        rs.getBigDecimal("total_amount");

                if (status == null || amount == null) {
                    throw new SQLException(
                            "Missing required order column");
                }

                return Optional.of(
                        new OrderRow(orderId, status, amount));
            }
        }
    }
}
```

**What this example guarantees:**

- `PreparedStatement` binds the ID with `?` and `setLong`, never string concatenation.
- `ResultSet` and `PreparedStatement` close before `Connection`.
- `try-with-resources` frees the connection even when mapping or SQL throws `SQLException`.
- The repository returns a value record, never a `ResultSet` tied to the connection.
- `setQueryTimeout(5)` caps statement execution per driver support, not pool borrow duration.
- `OrderRepository` does not manage pool lifecycle; application startup/shutdown does.

If a service needs multiple operations in the **same transaction**, do not let separate repositories each call `getConnection()` assuming they share a transaction. The service must own one `Connection`, pass it to participating DAOs, and decide commit/rollback.

## 6. Deterministically reproducing pool exhaustion

Core lab exercise: create a pool with a **maximum of two connections**, hold both intentionally, then request a third.

### 6.1. Simulation Java program

```java
import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.HikariPoolMXBean;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.SQLTransientConnectionException;
import java.util.concurrent.TimeUnit;

public final class ExhaustionLab {
    public static void main(String[] args) throws SQLException {
        try (HikariDataSource pool =
                     LabPoolFactory.create(2, 1_200)) {
            // Verify test DB is reachable before treating a
            // getConnection failure as pool exhaustion.
            try (Connection sanity = pool.getConnection()) {
                if (!sanity.isValid(1)) {
                    throw new SQLException(
                            "Test DB is not ready");
                }
            }

            try (Connection first = pool.getConnection();
                 Connection second = pool.getConnection()) {
                // Holding 2/2 connections. Zero idle connections remain
                // for a third request.
                snapshot(pool, "holding 2 connections");

                long started = System.nanoTime();

                try (Connection unexpected = pool.getConnection()) {
                    throw new AssertionError(
                            "Unexpectedly acquired a third connection");
                } catch (SQLTransientConnectionException expected) {
                    long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - started);
                    System.out.printf(
                            "getConnection timed out after ~%d ms, "
                            + "errorType=%s, sqlState=%s%n",
                            elapsedMs,
                            expected.getClass().getSimpleName(),
                            expected.getSQLState());
                }
            }

            // first/second have been returned to pool; zero leaks.
            try (Connection recovered = pool.getConnection()) {
                System.out.println(
                        "Borrowed connection again after release");
                snapshot(pool, "recovered");
            }
        } // Pool closes at lab exit.
    }

    private static void snapshot(
            HikariDataSource pool, String phase
    ) {
        HikariPoolMXBean mx = pool.getHikariPoolMXBean();

        System.out.printf(
                "%s: active=%d idle=%d total=%d waiting=%d%n",
                phase,
                mx.getActiveConnections(),
                mx.getIdleConnections(),
                mx.getTotalConnections(),
                mx.getThreadsAwaitingConnection());
    }
}
```

**Preconditions for exact reproduction:** run on a **dedicated lab pool** with no other threads borrowing from it; the test DB must be up and accept at least two connections. `LabPoolFactory.create(2, 1_200)` sets max=2 and borrow timeout to 1,200 ms.

### 6.2. Expected output

While holding two connections, the snapshot looks like:

```text
holding 2 connections: active=2 idle=0 total=2 waiting=0
getConnection timed out after ~1200 ms, errorType=SQLTransientConnectionException
Borrowed connection again after release
```

These numbers are **illustrative expectations**, not literal run logs. Timing varies slightly with scheduler/GC, and `waiting=0` makes sense in the snapshot taken **before** trying the third borrow. In a multi-threaded test where a third thread blocks concurrently, `waiting` rises during the wait window.

**Key observation:** this test does not use `Thread.sleep()` to hold connections for minutes, does not lock tables, and does not overload the DB server. Both connections remain scoped in `try-with-resources` and return automatically. The third borrow timing out is intentional and **is not evidence of a leak**.

If the lab fails borrowing the first or second connection, **do not** call it pool exhaustion: investigate URL, credentials, DB availability, DB limits, and network first.

## 7. Observing metrics under concurrent requests

Under real traffic, rare snapshots are insufficient. Combine time series, logs, and traces:

| Metric | Healthy expectation | Warning sign worth investigating |
|---|---|---|
| Active connections | Rises with load, drops afterward | Stays near max even when traffic subsides |
| Idle connections | Available per `minimumIdle` policy | Stuck at 0 while borrowers contend |
| Pending threads | Near 0 outside brief bursts | Climbing steadily, timeouts occurring |
| Acquisition latency p95/p99 | Fits request SLA | Spikes before SQL even starts |
| Connection held duration | Tracks necessary DB work | Long tail from callbacks/HTTP/long transactions |
| SQL execute/consume time | Stable for workload | Climbs alongside lock waits or full scans |
| Pool timeout count | Very low under expected traffic | Surges during bursts or concurrency spikes |
| DB active sessions | Within limits and making progress | Sessions blocked on locks or long `idle in transaction` |
| Connection creation failures | Rare | Frequent connect/auth/DB-max-session errors |

With HikariCP, `HikariPoolMXBean` exposes **instantaneous gauges** as used in `snapshot(...)`. Production typically exports histograms and p95/p99 timers via Micrometer, JMX, or an integrated observability stack.

Never use `requestId`, `connectionId`, or `transactionId` as metric labels: their cardinality explodes. Stick to bounded labels like `pool`, `operation`, `outcome`, and `db.system`, keeping detailed correlation IDs in secured logs/traces.

### 7.1. Separating acquire timing from execute timing

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.util.concurrent.TimeUnit;
import javax.sql.DataSource;

static void probeBorrow(DataSource dataSource) throws SQLException {
    long started = System.nanoTime();

    try (Connection connection = dataSource.getConnection()) {
        long borrowedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - started);
        System.out.println(
                "acquireDurationMs=" + borrowedMs);

        // Measure SQL statements in a separate phase.
    } catch (SQLException failure) {
        long failedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - started);

        System.err.printf(
                "acquireFailedMs=%d type=%s state=%s code=%d%n",
                failedMs,
                failure.getClass().getSimpleName(),
                failure.getSQLState(),
                failure.getErrorCode());
        throw failure;
    }
}
```

This illustrates a helper inside a Java class with the listed imports. Production code should emit structured logs/metrics recording `SQLException.getSQLState()` and vendor codes while excluding passwords and credential-bearing URLs. Use `System.nanoTime()` for elapsed latency—never `System.currentTimeMillis()`, which is not monotonic.

A request can stall inside `getConnection()` **before its own SQL ever starts**. Measuring only `executeQuery()` blinds operations to pool bottlenecks.

## 8. Distinguishing five root causes of pool exhaustion

### 8.1. Cause A — Connection leak from missing `close()`

Typical symptoms:

- Active connections climb with request count and fail to drop when traffic stops.
- No active DB SQL corresponds to several connections held by the app.
- Held durations grow huge, often triggering leak-detection warnings.
- Eventually the pool hits max and new borrowers time out.

Broken code:

```java
Connection connection = dataSource.getConnection();
PreparedStatement ps =
        connection.prepareStatement("SELECT status FROM lab_orders");
ResultSet rs = ps.executeQuery();

while (rs.next()) {
    consume(rs);
}

// Forgot to close ResultSet, Statement, and Connection.
// If any getter or callback throws, leaks happen even faster.
```

Fixed code:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
             "SELECT status FROM lab_orders");
     ResultSet rs = ps.executeQuery()) {
    while (rs.next()) {
        consume(rs);
    }
}
```

`consume(...)` is an application-provided handler, not a JDBC API. While closing a statement typically closes its result set, express ownership explicitly with `try-with-resources`, especially if exceptions occur mid-iteration.

**Never treat a single long-held warning as absolute proof of a leak.** A legitimate large export or lock-waiting transaction can exceed thresholds by design (even if it warrants optimization). Leak detection highlights suspects via borrow-site stack traces—**it neither auto-closes connections nor proves a bug 100%**.

### 8.2. Cause B — Slow SQL or lock contention

An unindexed query, oversized scan, or transaction blocked behind another lock keeps connections checked out far longer. Pool exhaustion is the **symptom**, not the root cause.

Example progression:

```text
Pool maximum = 10
10 requests run UPDATEs blocked on locks for 20 seconds
    -> active=10, idle=0
Request 11 calls getConnection()
    -> waits 2 seconds
    -> pool timeout
```

Raising the pool from 10 to 30 simply piles more lock-waiting transactions onto the database, worsening contention. Inspect execution plans, lock waits, indexes, update ordering, transaction scope, timeouts, and concurrency caps.

### 8.3. Cause C — Holding a connection during external non-DB work

Anti-pattern:

```java
try (Connection connection = dataSource.getConnection()) {
    String payload = slowRemoteHttpCall(); // Waiting on external service.
    validatePayload(payload);
    updateDatabase(connection, payload);
}
```

Here `slowRemoteHttpCall`, `validatePayload`, and `updateDatabase` are application helpers. Even if the DB executes `UPDATE` in 10 ms, the connection stays held for seconds over HTTP.

When external calls do not require a DB transaction, move external work **before borrowing the connection**:

```java
String payload = slowRemoteHttpCall();
validatePayload(payload);

try (Connection connection = dataSource.getConnection()) {
    updateDatabase(connection, payload);
}
```

No simple trick lets an ordinary DB transaction roll back both HTTP and JDBC together. When cross-system consistency is required, use outbox, saga, or dedicated compensation designs.

### 8.4. Cause D — Sudden concurrency bursts

When concurrent requests outnumber available connections and every request hits the DB, borrow queues grow even with zero leaks. Common triggers:

- User traffic spikes or synchronized cron jobs.
- Too many worker threads simultaneously demanding connections.
- Longer transactions caused by larger payloads or lock waits.
- A pool genuinely undersized for legitimate parallel DB work.

Remedies include concurrency caps, queueing/load shedding, shorter hold times, appropriate caching, or resizing the pool **after measuring DB headroom**.

### 8.5. Cause E — Pool cannot open new physical connections

Telltale metrics:

```text
maxPoolSize = 20
total = 4
active = 4
idle = 0
waiting = 15
```

When the pool has headroom below `maximumPoolSize` yet `total` refuses to grow, investigate:

- PostgreSQL/MySQL/SQL Server hit max sessions.
- Refused TCP sockets, DNS failures, firewall packet drops, or TLS errors.
- Bad credentials, revoked DB privileges, or un-rotated passwords.
- Proxy/DB gateway rejections or stalls.
- Failing connection validation causing continuous eviction of new connections.
- App startup or scale-out triggering a connection storm across many pools.

Raising `maximumPoolSize` will not fix this—it simply queues more threads waiting on connections that cannot open.

## 9. Diagnostic decision tree

```mermaid
flowchart TD
    A["getConnection timeout / high borrow latency"] --> B{"Pool active near maximum?"}
    B -->|Yes| C{"Slow SQL or long transactions?"}
    C -->|Yes| D["Measure queries, lock waits, tx duration, callbacks"]
    C -->|Unclear| E["Check leak detection, held times, borrow stacks"]
    B -->|No| F{"Can total grow up to maximum?"}
    F -->|No| G["Check driver connect, DB max sessions, auth, network"]
    F -->|Yes| H["Check pending queue, validation, churn, load bursts"]
    D --> I["Shorten Connection hold time / optimize DB"]
    E --> I
    G --> J["Fix DB/network/proxy or cap total pools"]
    H --> K["Bound concurrency and tune pool policy"]
```

Real incidents need not follow a single clean branch. For instance, slow queries push pool active counts high **while** DB session limits simultaneously block opening new connections. The decision tree orders **how to gather evidence**, never replacing real investigation.

### 9.1. Symptom differentiation table

| Observation | Primary hypothesis | Additional evidence needed |
|---|---|---|
| Active at max, idle=0, waiting rising | Pool out of spare handles | Held duration, query latency, concurrency |
| Active stays high after traffic stops | Leak or hung operation/transaction | Borrow stacks, thread dumps, DB sessions |
| High active, heavy DB lock waits | SQL/transactions blocked on locks | `pg_stat_activity`, DB lock metrics, tx owners |
| Total below max, high create failures | Unable to establish connections | DB logs, connect timeout, auth, max connections |
| High acquire p99, low SQL p99 | Pool contention / connection setup | Waiting count, create latency, total client count |
| Both acquire and SQL p99 high | DB saturation stretching hold times | DB CPU/I/O/locks/active queries, pool metrics |
| Failures only during scale-out | Combined pools growing too fast | Replica count × maximumPoolSize, DB/proxy capacity |
| Leak warning yet connection later returns | Long hold time, not necessarily a leak | Business operation traces and DB waits |
| App restart temporarily clears issue | Resets leaks/churn/sessions | Watch recurrence trends; restart is not a root fix |

## 10. Inspecting the PostgreSQL side

Pool metrics show a connection is **borrowed**, without explaining what the DB server is doing with it. On PostgreSQL, inspect `pg_stat_activity` in an authorized diagnostic environment.

### 10.1. Counting sessions by application and state

```sql
SELECT application_name,
       state,
       wait_event_type,
       COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY application_name, state, wait_event_type
ORDER BY sessions DESC;
```

Interpretation hints:

- PostgreSQL `active` means the backend is actively executing a statement or server work; **it is not identical** to pool `active` (borrowed in Java).
- DB `idle` can correspond either to an idle pooled connection **or** a connection borrowed by Java that hasn't sent SQL yet.
- Long-lived `idle in transaction` warrants immediate attention: an open transaction sitting idle may hold locks, snapshots, or block vacuum/MVCC cleanup.
- `wait_event_type` flags lock/I/O/client/other waits; correlate it with state and the corresponding query/transaction.

### 10.2. Finding long transactions and wait events

```sql
SELECT pid,
       application_name,
       state,
       wait_event_type,
       wait_event,
       NOW() - xact_start AS transaction_age,
       NOW() - query_start AS query_age
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY xact_start NULLS LAST;
```

`xact_start` is `NULL` when no transaction is active. `query_start` and displayed columns do not necessarily mean “still actively running” if the session is `idle`. Visibility into other users' sessions depends on PostgreSQL version and role privileges (e.g., monitoring roles).

**Never dump full raw SQL text or sensitive parameters** directly into ordinary app logs. Correlate using stable application names, timestamps, operation names, query fingerprints, and trace/correlation IDs.

### 10.3. Checking DB connection limits

```sql
SHOW max_connections;
```

Never take `max_connections` and divide it naively across app replicas without accounting for:

- Reserved superuser/admin connections.
- DB proxies, monitoring agents, migrations, and other services.
- Per-session memory/CPU cost: the DB may saturate **well before** reaching `max_connections`.
- Auto-scaling replica counts during traffic peaks.
- Batch jobs, admin tools, and failover headroom.

For other databases, substitute their equivalent monitoring views; `pg_stat_activity` and `SHOW max_connections` are not portable JDBC SQL.

## 11. Leak detection: use as a signal, not a hard usage cap

HikariCP offers `leakDetectionThreshold` to warn when a connection stays borrowed past a threshold:

```java
HikariConfig cfg = new HikariConfig();
// ... configure connection, pool size, and timeouts ...
cfg.setLeakDetectionThreshold(15_000);
```

This is a **HikariCP** setting in milliseconds. `0` disables warnings; positive values must satisfy HikariCP's minimum threshold bounds.

Understand that:

1. **A warning is not proof of a leak.** Intentionally long operations can exceed the threshold.
2. **A warning does not return the connection to the pool.** Code must still close connections and handle errors.
3. **The stack trace points to the borrow site**, guiding investigation; it does not identify slow SQL on its own without tracing/DB logs.
4. Some drivers, proxies, or pools have distinct state-reset behavior; examine both app code and DB sessions.
5. Setting the threshold too low for legitimate heavy scans floods logs with false positives, obscuring real leaks.

In Section 6's exhaustion lab, two connections were held **deliberately** and then closed cleanly—so they were not leaks. Treat leak-detection alerts as an **investigative clue**, never an infallible oracle.

## 12. Long transactions and error paths holding connections

### 12.1. Transactions hold Connections until commit/rollback

For multi-step writes, keep boundaries tight:

```text
getConnection()
    |
setAutoCommit(false)
    |
PreparedStatement.UPDATE
    |
PreparedStatement.INSERT
    |
commit() or rollback()    <-- ends transaction
    |
close()                   <-- returns connection to pool
```

If a `ResultSet` relies on a server-side cursor within a transaction, connection and transaction stay open until **consumption completes**. Exporting millions of rows can hold a connection very long; consider keyset pagination or chunked transactions when business rules allow.

### 12.2. Example updating two operations in one transaction

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class OrderPaymentService {
    private final DataSource dataSource;

    public OrderPaymentService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void markPaid(long orderId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                        "Pool configuration must yield autoCommit=true for transaction owner");
            }

            connection.setAutoCommit(false);

            try {
                int changed;

                try (PreparedStatement update =
                             connection.prepareStatement(
                                """
                                UPDATE lab_orders
                                SET status = 'PAID'
                                WHERE order_id = ?
                                  AND status = 'PENDING'
                                """)) {
                    update.setLong(1, orderId);
                    changed = update.executeUpdate();
                }

                if (changed != 1) {
                    throw new SQLException(
                            "Expected exactly one PENDING order");
                }

                // In real apps, INSERT audit, UPDATE inventory,
                // or run additional SQL on the same Connection here.

                connection.commit();
            } catch (SQLException | RuntimeException | Error failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
            // Connection closes/returns to pool.
        }
    }
}
```

This direct JDBC example assumes the pool hands out connections with `autoCommit=true` and resets state on return. Under Spring or Jakarta EE transaction managers, never open a second manual transaction or alter auto-commit behind the owner's back.

If `commit()` throws a connection-loss error, the commit outcome may be uncertain. A subsequent `rollback()` cannot prove the transaction was undone. Critical writes require idempotency/reconciliation rather than blind retries.

If `rollback()` also fails, preserve the primary exception and **never enable auto-commit while the transaction state remains unresolved** just to “reset” state. Configure pools/drivers to handle suspect connections safely.

### 12.3. ResultSet mapping errors must also release connections

Leaks don't happen only on normal paths. If `rs.getBigDecimal(...)` or Java mapping throws on row 10,000, `try-with-resources` must still close `ResultSet`, statement, and connection.

Returning a lazy `Stream` or raw `ResultSet` outside `try` leaves resources either closed prematurely or leaked indefinitely. Prefer synchronous callbacks within the open JDBC scope or detached DTOs.

## 13. Why increasing `maximumPoolSize` can worsen an incident

### 13.1. Pool sizing must fit DB capacity

Common misconceptions:

- “We have 200 HTTP threads, so we need 200 DB connections.”
- “The DB allows 500 sessions, so each replica can configure 500.”
- “Bigger connection pools are always faster.”
- “Keep bumping pool size until timeouts stop; no need to check slow SQL.”

Databases do not scale throughput infinitely with session count. Excess concurrent connections increase CPU contention, I/O thrashing, RAM usage, lock contention, and context switching. Optimal pool size depends on workload characteristics, not simply core counts or user counts.

A starting estimate uses **Little’s Law**:

\[
L = \lambda \times W
\]

Where:

- \(L\) is the average number of tasks simultaneously holding a connection at steady state.
- \(\lambda\) is the arrival rate of DB-bound tasks (operations/second).
- \(W\) is the average connection hold time (seconds).

Illustrative example: **100 borrows/second**, averaging **0.06 seconds** held each, corresponds to roughly **6 active connections** on average. That is **not** a reason to set `maximumPoolSize=6` blindly: bursts, p95/p99 tails, long transactions, batches, retries, DB headroom, and safety margins still require load testing.

The equation's real power is showing why **cutting hold time** lowers connection demand without inflating pool size.

### 13.2. Summing connections across replicas

If an app runs 4 replicas with a pool max of 20 connections each, that app group alone can demand:

```text
4 replicas × 20 connections/replica = 80 connections
```

Add pools from workers, other services, migrations, dashboards, and admin sessions, plus safety headroom per DB policy.

Doubling replica count doubles potential connections even if single-replica config never changed. **Include auto-scaling in your connection budget.**

### 13.3. Measurements to collect before resizing

Before tuning `maximumPoolSize`, gather:

1. Actual throughput and concurrency over time, including peak hours.
2. Acquisition latency p50/p95/p99 and borrower timeout counts.
3. Mean and tail connection hold times and transaction durations.
4. SQL latencies, lock waits, DB CPU/I/O, and query plans.
5. DB session counts per app/replica, DB limits, and proxy caps.
6. Batch job and web request concurrency.
7. Retry rates and DB errors when opening bursts of connections.
8. Load test results across at least two pool sizes on a representative dataset.

If enlarging the pool degrades p99 latency or increases DB timeouts, it is not an optimization—even if pool waiting drops.

## 14. Timeouts, cancellation, and recovery after pool exhaustion

### 14.1. Aligning timeouts with the request deadline

If an API has a 3-second overall deadline, allowing a 10-second pool wait means requests expire before even touching the DB.

Illustrative budget:

| Phase | Mechanism | Example budget |
|---|---|---:|
| Pool wait | HikariCP `connectionTimeout` | 500 ms |
| Primary SQL | `setQueryTimeout` + DB/driver caps | 1 second |
| Mapping & app work | Request deadline | 1 second |
| Buffer / cleanup | Request deadline | 500 ms |

Values are illustrative; phases can overlap, query timeout might not span all fetching, and deadlines must propagate cleanly through cancellable layers. **Never add timeouts mechanically assuming every layer aborts on the exact millisecond.**

### 14.2. Pool borrow timeout does not imply SQL ran

If `getConnection()` fails **before yielding a connection**, that call never sent SQL over a connection. Yet if the same request already ran DB work in an earlier step, a borrow timeout later never proves earlier steps didn't commit.

When failures happen mid-`executeUpdate()` or mid-`commit()`, execution/commit state can be ambiguous. Base retries on idempotency and transaction outcomes rather than `SQLException` subclasses alone.

### 14.3. Cancellation is not an automatic “release every connection” button

`Statement.cancel()` requests statement cancellation, though immediacy depends on driver and DB. Interrupting a Java thread, cancelling a `Future`, or dropping an HTTP request **does not guarantee** blocked JDBC I/O terminates immediately.

Applications still rely on `try-with-resources` and transaction owners for rollback/cleanup. During pool-exhaustion incidents, avoid mass-killing DB sessions without checking owners and business impact; killing active work arbitrarily can drop valid operations or create hard-to-reconcile states.

## 15. Separating pool exhaustion from SQL errors in diagnostics

A diagnostic helper categorizing failures by **phase** and exception:

```java
import java.sql.SQLException;
import java.sql.SQLTransientConnectionException;

static void reportAcquireFailure(SQLException failure) {
    String category =
            failure instanceof SQLTransientConnectionException
                    ? "transient_connection"
                    : "sql_exception";

    System.err.printf(
            "phase=connection_acquire category=%s "
            + "sqlState=%s vendorCode=%d type=%s%n",
            category,
            failure.getSQLState(),
            failure.getErrorCode(),
            failure.getClass().getName());
}
```

**Never assume** every pool or driver throws `SQLTransientConnectionException` for all borrow failures. HikariCP uses it when borrow timeouts expire, yet authentication, TCP connect, validation, or configuration errors can surface different subclasses and states.

In real logging, capture:

- Pool name and stable operation identifier (e.g., `orders.read_one`).
- Failure phase: `connection.acquire`, `statement.execute`, `result.consume`, `transaction.commit`.
- Elapsed wait time.
- `SQLException.getSQLState()`, `getErrorCode()`, `getNextException()`, causes, and suppressed exceptions.
- Pool active/idle/total/pending near the failure instant.
- Authenticated request/trace IDs (never as metric labels).
- Target DB instance/proxy identifier, if non-sensitive.

Never log credential-bearing JDBC URLs, raw SQL parameters, tokens, or customer data. A “Connection is not available” error is only the **starting clue**, never the root cause.

## 16. Hands-on diagnosis across four scenarios

### 16.1. Scenario 1 — Healthy pool fully occupied

**Setup:** `maximumPoolSize=2`, `connectionTimeout=1_200 ms`, hold two connections in a test scope.

**Expected observation:** `active=2`, `idle=0`, third borrow times out; once both close, subsequent borrows succeed.

**Conclusion:** the pool enforces its configured limit; no evidence yet of leaks or DB failure.

### 16.2. Scenario 2 — Repository intentionally leaking connections

**Setup:** in an isolated test, borrow a connection without closing it; invoke repeatedly until active reaches max, then try borrowing again.

**Observation:** active climbs and stays elevated after SQL ends. Leak detection logs warnings when enabled, yet never closes connections automatically.

**Fix:** locate the borrow site via stack trace; refactor to `try-with-resources` or clear owner cleanup; verify with integration tests. Never ship deliberate leak code to production.

### 16.3. Scenario 3 — Slow query holding connections

**Setup:** use a controlled slow query or lock test inside a **lab database**. For example, PostgreSQL's `pg_sleep`, used only where permitted with strict duration and concurrency caps—never run lock-blocking tests on shared environments.

**Observation:** active is high, DB shows running SQL or wait events, and held times track query/transaction duration.

**Fix:** tune SQL/indexes, locks, transaction scope, timeouts, and concurrency. Even a slow query returning one row holds a connection the whole time; adding connections does not make the query cheaper.

### 16.4. Scenario 4 — Database refuses new connections

**Setup:** in a dedicated test, restrict DB connection quota or simulate DB connect failures without affecting other systems.

**Observation:** pool `total` stays below max while `pending` climbs; pool/driver logs connection-creation failures; DB logs session/quota rejections.

**Fix:** inspect DB max sessions, replica budgets, credentials, network/proxy health, connect timeouts, and failover state. Never try fixing this by lowering query timeouts or raising HikariCP's max size.

## 17. Integration testing to lock in expected behavior

Reliable tests need a live DB, isolated fixtures, and a dedicated pool per test/suite as appropriate. **Pool-exhaustion** tests should pick short timeouts while leaving enough slack for OS scheduling jitter.

### 17.1. JUnit 5 example: exhaustion followed by recovery

```java
import com.zaxxer.hikari.HikariDataSource;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.SQLTransientConnectionException;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PoolExhaustionIntegrationTest {
    @Test
    void borrowTimeoutThenPoolRecovers() throws SQLException {
        try (HikariDataSource pool =
                     LabPoolFactory.create(2, 1_200)) {
            try (Connection first = pool.getConnection();
                 Connection second = pool.getConnection()) {

                assertEquals(
                        2,
                        pool.getHikariPoolMXBean()
                                .getActiveConnections());

                assertThrows(
                        SQLTransientConnectionException.class,
                        () -> {
                            // If pool unexpectedly returns a connection,
                            // still close it before failing the test.
                            try (Connection unexpected =
                                         pool.getConnection()) {
                                fail("Pool must not grant a third connection");
                            }
                        });
            }

            // Once both borrowers return connections, the pool must
            // issue fresh connections again.
            try (Connection recovered = pool.getConnection()) {
                assertNotNull(recovered);
                assertFalse(recovered.isClosed());
            }
        }
    }
}
```

This test verifies **Hikari pool's two-connection cap** under stable lab conditions. Other pools may throw different exception types, so the specific assertion reflects **HikariCP + this lab config**, not a mandate that all JDBC `DataSource`s throw the exact same subclass.

If the database itself is unreachable, classify the test as a **fixture/connectivity failure**, not a passing exhaustion test. Nor does this single-thread check replace multi-borrower load testing.

### 17.2. Additional test matrix

| Case | Action | Expected behavior |
|---|---|---|
| Healthy pool | Borrow, run `SELECT 1` or fixture query, close | Connection returns and can be re-borrowed |
| Pool at maximum | Hold N connections, request N+1 | Borrower waits and times out per pool policy |
| Pool recovery | Return one connection | Waiting/new caller gets connection |
| SQL query error | `PreparedStatement` throws `SQLException` | Resources close; active count returns to 0 |
| Getter/mapper error | Throw mid-`ResultSet.next()` | ResultSet, statement, and connection close |
| Transaction error | Write fails mid-transaction | Rollback attempted; connection cleaned per owner |
| Rollback error | Fault-injection test | Secondary error attached to primary exception |
| Unknown commit outcome | Network drop around commit | No blind write retry; business reconciliation |
| Deliberate leak | Omit close in isolated test | Active stays elevated; leak alert fires if enabled |
| Slow query | Controlled latency query | Held duration matches latency |
| Slow external HTTP | Call outside/inside `Connection` scope | Proper version never holds connection during HTTP |
| DB connect failure | Bad endpoint or restricted DB quota in lab | Classified as connect/creation failure |
| Multi-thread burst | Concurrent callers exceeding max | Observe pending, borrow p95/p99, timeouts |
| Replica scale-out | Combine multiple pools | Total connections stay within budget |
| Leak detection | Toggle threshold appropriately | Do not mistake every alert for a confirmed leak |
| Pool shutdown | Close `HikariDataSource` at lifecycle end | Closed pool refuses new borrowers |
| Metric labels | Many distinct request IDs | Series count does not grow with `requestId` |
| Sustained load | Continuous load in test env | Active connections return to baseline after load stops |

**Unit tests** with mocks can verify `close()` calls across branches and `PreparedStatement` setter order. They cannot verify real pool retention, DB lock waits, or HikariCP timeouts—those require **integration tests**.

### 17.3. Evaluating test stability

- Never assert that timeout happens at exactly 1,200 ms down to the millisecond.
- Guarantee the first and second connections **were already borrowed** before testing the third borrower.
- Never share the same lab pool and DB quota across parallel unisolated suites.
- Avoid `Thread.sleep` as primary multi-thread synchronization; prefer `CountDownLatch`/`CyclicBarrier` for deterministic contention tests.
- Always close connections, statements, result sets, and pools on both pass and fail.
- Never exhaust or block a production database during testing.

## 18. Operational incident runbook: from symptom to resolution

When paged for pool exhaustion, follow these steps:

### Step 1 — Confirm scope and blast radius

Identify which pool, service/replica, start time, timeout counts, error rate, and request deadlines are affected. If only one DB pool is exhausted, do not assume every database is down.

### Step 2 — Capture snapshots and trends

Collect active/idle/total/pending, acquisition p95/p99, held duration, creation failures, and pool logs. Compare before vs. during bursts rather than looking at one peak snapshot.

### Step 3 — Separate pool-borrow delays from SQL delays

If time is lost before `getConnection()` returns, focus on borrowers, pool, and connection setup. If connections acquire quickly yet hang on SQL, focus on queries, DB locks, and fetching. Both can trigger each other; measure each phase.

### Step 4 — Correlate with the database

Inspect session counts, lock waits, long transactions, DB CPU/I/O, max-session config, and proxies. On PostgreSQL, check `pg_stat_activity` within authorized roles. Never inspect PII or sensitive SQL literals outside your authorization.

### Step 5 — Confirm leak vs. long-held connections

Review borrow stack traces, held-duration distributions, repository code, exception paths, transaction scopes, and external I/O occurring while connections are held.

### Step 6 — Apply targeted remediation

- **Leak:** fix `close()`, ownership, and exception handling.
- **Slow SQL:** optimize indexes/queries, locks, and transactions.
- **External I/O:** move outside `Connection` scope where business rules permit.
- **Burst:** enforce concurrency limits/backpressure, queues, and sensible timeouts.
- **DB rejecting connections:** address total session limits, network/proxy/auth issues, and pooling architecture.
- **Mis-sized pool:** adjust only with measured data and connection budgets.

### Step 7 — Validate under representative load

Compare before and after using the same dataset, replica count, arrival rate, query mix, and DB conditions. Check p95/p99, throughput, error rate, pool waiting, and DB resources—not merely whether timeout alerts quieted down.

### Step 8 — Add preventive guardrails

Set up dashboards/alerts, review transaction ownership, test exception paths, throttle batch jobs, and budget pools per replica. Document a runbook distinguishing pool exhaustion, DB max sessions, and driver/network failures.

## 19. Anti-patterns to avoid

| Anti-pattern | Why dangerous | Alternative |
|---|---|---|
| Creating `new HikariDataSource` per request | Spawns many pools, connection storms, no cleanup | One pool per app/DB lifecycle |
| Missing `Connection` close on exception paths | Leaks until pool exhausts | `try-with-resources` / clear owner |
| Closing `Statement` but forgetting `Connection` | Pool still sees connection as active | Close all resources per ownership |
| Holding `Connection` during remote HTTP calls | Pool sits busy while DB does nothing | Move external I/O before/after DB scope |
| Committing/rolling back in repository when caller owns tx | Breaks transaction boundaries, may close caller's cursors | Single transaction owner |
| Keeping lazy `ResultSet` past connection scope | Leaks handles or reads closed resources | Sync callbacks, DTOs, or `AutoCloseable` owner |
| Confusing Hikari `connectionTimeout` with `setQueryTimeout` | Fails to bound the slow phase | Set timeouts per phase |
| Blindly increasing `maximumPoolSize` | Worsens DB lock/CPU/memory pressure | Measure hold times, DB capacity, and load |
| Setting `minimumIdle=maximumPoolSize` expecting `idleTimeout` to shrink pool | Pool maintains target idle count | Understand `minimumIdle`/`idleTimeout` interaction |
| Treating leak alerts as infallible proof | Can false-positive on legitimate long jobs | Correlate held times, SQL, and stack traces |
| Raising leak threshold to “fix” alerts | Only hides warnings | Fix leaks or shorten transactions |
| Logging credentials and literal SQL | Exposes secrets/data | Redact; log operation names and SQLState |
| Using `requestId` as a metric label | Metric cardinality explosion | Keep labels bounded; put IDs in logs/traces |
| Reading `pg_stat_activity` without separating DB active vs. pool active | Misdiagnosis | Compare DB state with Java borrow state |
| Retrying `getConnection` infinitely | Piles up waiting threads and DB load | Enforce deadlines, backoff, and retry caps |
| Relying on app restarts as the fix | Only resets symptoms; leaks/load return | Find root cause, fix, and test |

## 20. Integrated practice exercises

### Exercise 1 — Reproduce and measure pool timeout

1. Set up a lab PostgreSQL instance and export the three `LabPoolFactory` env vars.
2. Run `ExhaustionLab` with `maximumPoolSize=2` and `connectionTimeout=1_200`.
3. Record active/idle/total before borrowing, while holding two connections, and after releasing.
4. Capture the `SQLException` class and actual elapsed time on the third `getConnection()`.
5. Explain why `waiting=0` in the snapshot before the third borrow does not contradict the later timeout.
6. Change max to 3 and hold 3 connections; confirm the timeout unit conclusions remain unchanged.

### Exercise 2 — Catch a leak with an integration test

1. Write a flawed repository method that skips closing `Connection` on an exception path.
2. Run requests in an isolated test until pool active reaches max.
3. Enable leak detection with a fitting threshold and capture the borrow stack trace.
4. Fix the code with `try-with-resources`, rerun the workload, and prove active drops back after requests finish.
5. Note why the leak alert is only a **symptom**, not a substitute for resource-release assertions.

### Exercise 3 — Distinguish slow SQL from an undersized pool

1. Measure acquisition time and query time of `OrderRepository.findById` on a small fixture.
2. Introduce a controlled slow query or lock on the test DB.
3. Observe active/idle/pending alongside `pg_stat_activity` and transaction age.
4. Propose SQL/index/transaction improvements before touching `maximumPoolSize`.
5. Compare acquisition and SQL p95/p99 across both scenarios.

### Exercise 4 — Connection budgeting during scale-out

Suppose a system runs three workloads:

- An order-read API with many short requests.
- A payment service with strict write transactions.
- A reporting job with heavy, long-held queries.

Design separate pools/lanes or concurrency limits, calculate potential total connections across all replicas, reserve DB/proxy headroom, and model scale-out impact. Validate by measuring rather than sizing from HTTP thread counts.

### Exercise 5 — Write an incident runbook

Prepare a diagnostic table for three alerts:

```text
A. Pool active=max, idle=0, pending climbing.
B. Pool total<max, unable to open physical connections.
C. Pool active rising while DB shows many idle-in-transaction sessions.
```

For each, list likely causes, evidence to gather, actions to avoid, and verified recovery steps. Include ambiguous commit outcomes: reconcile via idempotency keys rather than assuming rollback from exceptions alone.

## 21. Deployment checklist and takeaways

Before shipping a pool in a real JDBC service:

- **Pick the right `DataSource`/driver/pool** and manage pool lifecycle at app scope, never per request.
- **Know your units:** Hikari `connectionTimeout` is in **ms**; JDBC `setLoginTimeout` and `setQueryTimeout` are in **seconds**.
- **Keep ownership clear:** `Connection` closes/returns to pool even when SQL, mappers, transactions, or callbacks throw.
- **Never use pool size to hide slow SQL or leaks.** Track active/idle/total/pending, held times, acquire p95/p99, and connect errors.
- **Distinguish pool exhaustion from DB connection caps** via two-sided metrics, DB queries, and driver/proxy logs.
- **Never hold transactions/connections longer than business needs**, especially across HTTP calls, I/O, or huge exports.
- **Give each transaction one clear owner**; commit/roll back before returning connections, and handle unknown outcomes and cleanup errors carefully.
- **Budget total connections across all replicas and services**; raise max size only after confirming DB capacity and non-degrading benchmarks.
- **Reproduce pool timeouts only in isolated labs**; never starve pools or kill sessions on production.
- **Log with context yet securely**, keeping secrets and PII out of logs and metric labels.
- **Maintain integration tests and runbooks** covering exhaustion, leaks, slow SQL/locks, connect errors, rollbacks, and post-release recovery.

**Conclusion:** configuring a pool is only the beginning of JDBC operations. A healthy service **holds connections only as long as required, measures where wait time goes, and diagnoses the exact bottleneck layer**. Pool exhaustion is a symptom whose root cause may lie in Java code, SQL transactions, drivers, networking, or database limits; resize the pool or adjust concurrency only after identifying the true cause.
