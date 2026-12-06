# Distinguishing Borrow Wait Time and Connection Creation Time in JDBC

In a Java application using **JDBC**, calling `DataSource.getConnection()` sometimes takes hundreds of milliseconds or fails with a timeout. An easy conclusion to jump to is “the database creates connections slowly.” In reality, the application may be **waiting for an existing connection in the pool to be returned**, while creating physical connections to the database is completely normal. Conversely, when a pool starts up or needs to open additional connections, DNS, TCP, TLS, or authentication issues can make **creating a new connection** slow even when the pool still has room.

This lesson belongs to the **Connection Pooling** chapter of the **JDBC** module. The goal is to distinguish these two durations and timeouts, understand the connection lifecycle, measure them using Java/JDBC APIs, locate bottleneck causes, and configure appropriate time limits. The content ties into `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, CRUD, transactions, batching, and error handling using standard APIs.

**Core principle:** **borrow wait time** is the time it takes for a request to *receive usage rights to a connection from the pool*; **connection creation time** is the time to *establish a new physical connection to the database*. A `getConnection()` call may involve one or both depending on pool design, current state, and connection creation policy.

## 1. Borrowing a Connection Differs From Opening a Physical Connection

If an application connects directly via `DriverManager.getConnection(...)` without a pool, each call typically initializes a new physical connection, with steps such as opening a socket and authenticating.

In an application with a pool, `DataSource.getConnection()` usually returns a **logical connection** representing a physical connection managed by the pool. When closing the logical connection, the pool usually reclaims usage rights so another request can borrow it again.

```text
                     Java Application
                           │
                           ▼
                 DataSource.getConnection()
                           │
                    ┌──────┴───────┐
                    │ Pool has     │
                    │ idle conn?   │
                    └──────┬───────┘
               Yes ────────┼──────── No
                │          │          │
                ▼          │          ▼
          Take idle/       │   Allowed to create more?
          logical conn     │       /        \
                │          │     Yes         No
                │          │      │           │
                │          │      ▼           ▼
                │          │  Create new    Wait for busy
                │          │  physical conn conn return
                │          │      │           │
                └──────────┴──────┴───────────┘
                           │
                 (Validate if needed)
                           │
                           ▼
                 Return Connection to code
                           │
                   Execute SQL/transaction
                           │
                           ▼
                    Connection.close()
                           │
                   Return usage rights to pool
```

This is a **conceptual** diagram. Real pools may create connections on a background thread, validate before allocation, open connections in parallel, prioritize waiting requests, or evict expired connections. Do not assume each box in the diagram always executes sequentially inside `getConnection()`.

Concepts to distinguish:

- **Physical connection:** the actual session to the DBMS; has a socket, authentication, and server session state.
- **Logical connection:** the `Connection` object the application receives from the pool; `close()` usually returns it to the pool.
- **Active/in-use connection:** borrowed by a request or transaction, not yet returned.
- **Idle connection:** available in the pool and eligible for allocation after passing validation rules.
- **Pending/waiting request:** has called `getConnection()` but has not yet been allocated a connection.
- **Creating connection:** the pool/driver is establishing a new physical connection, not yet ready for use.

If a pool has 20 physical connections and all 20 are busy, the 21st request may **wait to borrow** without any new connection creation occurring. Conversely, when a pool has only 2 connections and policy allows growing up to 20, a request may have to wait for **connection creation** or wait for a background creator thread to finish.

## 2. Two Time Intervals Measure Two Different Problems

### 2.1. Borrow Wait Time (*Connection Acquisition/Borrow Time*)

From the Java code perspective:

```java
long begin = System.nanoTime();
Connection connection = dataSource.getConnection();
long acquireNanos = System.nanoTime() - begin;
```

`acquireNanos` measures **the time the `getConnection()` call takes to return a connection**. In a pooled `DataSource`, this value may include:

- Time waiting for an idle connection.
- Overhead of allocating a proxy/logical object.
- Checking that the connection is still valid.
- Waiting for the pool to create a new physical connection or performing creation inside the call itself.
- Synchronization, thread scheduling, and other internal pool overhead.

Therefore, **`getConnection()` latency is not a pure measurement of queue wait time**. To get separate queue wait measurements or physical initialization times, pool or driver metrics/tracing are needed if available.

### 2.2. Connection Creation Time (*Physical Connection Establishment Time*)

Creation time begins when the driver/pool actually initializes a physical connection session; it may include:

1. Resolving DNS or determining the endpoint.
2. Establishing TCP/socket and traversing proxies, firewalls, or private networks.
3. Negotiating TLS if corresponding security is configured.
4. Authenticating credentials and negotiating protocol with the server.
5. Initializing the session, default settings, and driver- or pool-specific checks/setup operations.

The stages above are common examples; protocol steps and measurement boundaries differ per driver. Connection creation time can increase due to network issues, an overloaded DB, hitting session limits, TLS, or authentication—**not necessarily because the pool lacks idle connections**.

### 2.3. Relationship Between the Two Intervals

You can picture it as:

```text
T_acquire_observed = time from calling getConnection()
                     until receiving Connection or receiving an error

T_create = time to build a new physical connection

T_queue = time waiting for the pool to find allocation capacity
```

In a simple synchronous design, `T_acquire_observed` may be close to `T_queue + T_create + T_validate + overhead`. However, this is **not a universal formula**: a pool may create connections on a background thread, overlap steps, or perform multiple retries/checks. A request may simply wait on an in-progress creation rather than creating the connection itself.

**Do not equate `T_create = T_acquire_observed` as an identity.** To identify the slow factor, also examine *active/idle/pending* counts, the number of connections being created, creation errors, and the time it takes the driver to connect to the server.

## 3. Distinguishing Timeout Types in a JDBC System

In practice, multiple “clocks” operate at different layers:

| Limit / Timeout | When Does It Start | Meaning | Where Usually Configured |
| --- | --- | --- | --- |
| **Borrow/acquisition timeout** | Application requests a `Connection` from pool | Max time allowed to wait for pool allocation, as defined by the pool | **Pool library**, e.g., properties like `connectionTimeout` or `maxWait` |
| **Connect timeout** | Driver tries to establish a new network connection | Bounds part or all of connecting to the endpoint, per driver | JDBC driver/network, possibly a `connectTimeout` property |
| **Login timeout** | Connection/login setup begins | Bounds connection/login attempt per API and driver contract | `DataSource.setLoginTimeout(seconds)` or `DriverManager.setLoginTimeout(seconds)` |
| **Validation timeout** | Pool checks whether a connection is still usable | Bounds health check, e.g., `Connection.isValid(seconds)` | Pool and/or driver |
| **Socket/read timeout** | Waiting for data over socket during a network operation | Bounds network read time, may apply during SQL execution or data receipt | Driver/socket, usually a dedicated property |
| **Query timeout** | Executing a statement per driver contract | Requests limiting SQL statement execution time | `Statement.setQueryTimeout(seconds)` |
| **Transaction timeout** | Starting a transaction or business scope | Bounds transaction lifetime per framework/server | Transaction manager/server, not a uniform standard JDBC setting |

**Do not equate borrow timeout with connect/login timeout.** A pool can still queue requests because all connections are in use, even when opening new connections is very fast. Conversely, the driver can spend a long time trying to reach the server even when the pool is not full.

Pay attention to units:

- JDBC APIs such as `DataSource.setLoginTimeout(int seconds)` and `Statement.setQueryTimeout(int seconds)` use **seconds**.
- Pool/driver configuration properties may use **milliseconds, seconds, or string values**, depending on the product; check the documentation for the deployed version.
- `Connection.isValid(int timeout)` takes **seconds**; `0` has a special meaning in JDBC. Pools may also have their own validation timeout.
- `System.nanoTime()` returns nanoseconds from a monotonic source, suitable for measuring **elapsed intervals**; it is not a wall-clock timestamp.

A classic configuration mistake is setting “`2000`” intending **2 seconds**, when the actual property expects **2000 seconds**, or vice versa. Operational docs should explicitly record **property, unit, applicable layer, and value**.

## 4. `DataSource.setLoginTimeout()` Is Not the Standard API for Configuring Pool Queues

`javax.sql.DataSource` has the methods:

```java
dataSource.setLoginTimeout(10); // seconds
int seconds = dataSource.getLoginTimeout();
```

In JDBC semantics, login timeout relates to how long a datasource waits when attempting to **establish a connection to the database**. However, `DataSource` is only an interface; each implementation, especially third-party pools, may handle/delegate this setting differently. **Do not assume `setLoginTimeout(10)` always sets the pool borrow wait limit to 10 seconds**.

`DriverManager.setLoginTimeout(...)` also applies to a different mechanism: managing connection setup via `DriverManager`; it is not a universal setting for connection pools:

```java
import java.sql.DriverManager;

DriverManager.setLoginTimeout(10); // seconds, DriverManager scope
```

In applications using a pool, allocation wait time usually has a **pool-defined property**. Libraries name it `connectionTimeout`, `maxWaitMillis`, `maxWait`, or similar. They are not standardized methods in `javax.sql.DataSource`.

**HikariCP-specific example** (a library outside JDBC, solely to make the limits concrete):

```java
// Illustrative configuration snippet when project includes HikariCP.
// Not a standard javax.sql.DataSource API.
HikariConfig config = new HikariConfig();

config.setJdbcUrl(jdbcUrl);
config.setUsername(dbUser);
config.setPassword(dbPassword);

config.setMaximumPoolSize(16);
config.setConnectionTimeout(2_000);  // ms: wait time to get connection
config.setValidationTimeout(1_000);  // ms: validation limit time

HikariDataSource dataSource = new HikariDataSource(config);
```

The example assumes `jdbcUrl`, `dbUser`, and `dbPassword` are supplied securely; `com.zaxxer.hikari.HikariConfig` and `HikariDataSource` must be imported, with dependencies and full project config added. **`setConnectionTimeout(2_000)` is HikariCP's borrow property**, not `DriverManager.setLoginTimeout(2_000)`, and it does not completely replace network/driver timeout settings. HikariCP's limits also have version-specific constraints and minimum values.

When using Tomcat JDBC Pool, Apache Commons DBCP, an application server, or another framework, determine **the exact timeout name and scope of that implementation**, instead of copying HikariCP settings.

## 5. What Exactly Should Be Measured From Application Code?

Use `System.nanoTime()` to measure how long the application waits on `getConnection()`. The repository example below separates two points: **acquiring the connection** and **executing/returning data for a query**.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import java.util.concurrent.TimeUnit;

public final class CustomerLookup {
    private final DataSource dataSource;

    public CustomerLookup(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<String> findEmail(long customerId)
            throws SQLException {

        long acquisitionStarted = System.nanoTime();
        Connection connection;

        try {
            connection = dataSource.getConnection();
        } catch (SQLException failure) {
            long elapsed = System.nanoTime() - acquisitionStarted;
            recordDuration("jdbc.acquire.failure", elapsed);
            throw failure;
        }

        long acquiredAt = System.nanoTime();
        recordDuration(
                "jdbc.acquire.success",
                acquiredAt - acquisitionStarted);

        String sql = "SELECT email FROM customers WHERE id = ?";

        try (Connection borrowed = connection) {
            long sqlStarted = System.nanoTime();

            try (PreparedStatement statement =
                         borrowed.prepareStatement(sql)) {
                statement.setLong(1, customerId);
                statement.setQueryTimeout(5); // seconds, depends on driver support

                try (ResultSet result = statement.executeQuery()) {
                    if (!result.next()) {
                        return Optional.empty();
                    }
                    // Assumes email column is NOT NULL.
                    return Optional.of(result.getString("email"));
                }
            } finally {
                recordDuration(
                        "jdbc.sql.phase",
                        System.nanoTime() - sqlStarted);
            }
        }
    }

    private static void recordDuration(
            String metricName, long elapsedNanos) {
        long millis = TimeUnit.NANOSECONDS.toMillis(elapsedNanos);
        System.out.println(metricName + "_ms=" + millis);
    }
}
```

Sample output:

```text
jdbc.acquire.success_ms=3
jdbc.sql.phase_ms=42
```

**Exact meaning of the two numbers:**

- `jdbc.acquire.success_ms` measures total time to **obtain a `Connection`** from `DataSource`. From this number alone you cannot infer “waited in queue 3 ms” or “created physical connection in 3 ms.”
- `jdbc.sql.phase_ms` measures time from preparing the statement until finishing reading results/closing the statement inside the `try` block; it includes preparing, executing, receiving, and reading `ResultSet`. It is **not solely database CPU** or server-side query runtime.
- In the example, `Connection.close()` happens outside `sql.phase` so it is not included in the SQL timer. If you need **connection hold time**, measure from receiving the connection until it is returned/closed, with a separate metric.
- `System.out.println` is for teaching purposes only. In production applications, use structured metrics/logging, percentiles, and bounded cardinality; do not log emails, SQL parameters, or passwords.

Measure successes and failures separately: if `getConnection()` throws an error after 2 seconds, that is still **a 2-second borrow attempt**, which must not be ignored merely because no connection was received. This error should be classified using `SQLException` and pool metrics.

### Limitations of Application-Layer Measurement

From `DataSource.getConnection()` alone you cannot infer:

- Whether the connection came from `idle` or was newly created.
- Whether the call underwent one or more `isValid()` checks.
- How long creating the physical connection took if the pool runs creation in the background.
- When the DB server received the request or completed TLS/auth.

To know those details, combine **pool metrics**, driver, database, network monitoring, and tracing where available.

## 6. Measuring Physical Connection Creation Differs From Measuring Checkout

To roughly observe **the time to open a new connection session**, in a test environment you can measure a direct driver call (bypassing the pool):

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.concurrent.TimeUnit;

// Use only in controlled tests; do not open a new connection
// per request in a system using a pool.
public static long measureDirectConnect(
        String jdbcUrl, String user, String password)
        throws SQLException {

    long started = System.nanoTime();

    try (Connection connection =
                 DriverManager.getConnection(jdbcUrl, user, password)) {

        long elapsed = System.nanoTime() - started;
        return TimeUnit.NANOSECONDS.toMillis(elapsed);
    }
}
```

This result is the latency of **a direct call creating a `Connection` through the driver**. It may include DNS, TCP, TLS, authentication, and session initialization; it also depends on the driver and environment. If using a JDBC URL or driver providing its own pooling/proxy mechanism, verify the call actually creates a new physical connection before calling it a `T_create` measurement.

**Do not use this test as a complete replacement for the pool's connection creation metric**: a pool may have its own initialization steps, setup SQL, validation, retries, proxy mechanisms, and different TLS handling. For production incident analysis, prioritize connection creation metrics from the pool/driver and inspect server logs.

Do not call `DriverManager.setLoginTimeout(...)` arbitrarily as “part of a benchmark” inside a multi-component process: it is a global setting on `DriverManager` and can affect other calls.

## 7. Five Scenarios Easy to Confuse

### 7.1. Pool Exhaustion: Borrow Wait Time Rises While Creation Remains Fast

Suppose a pool has a maximum of 10 connections, currently 10 `active`, `idle=0`, `pending=25`. All connections have reached the maximum limit.

```text
Max pool = 10
Active   = 10
Idle     = 0
Pending  = 25

Driver connect: fast when tested separately
Pool borrow: many requests wait until timeout
```

**Diagnosis:** the main signal is that the pool **has saturated borrow capacity**. Increasing the driver's connect timeout usually **does not help** because the pool is not allowed to create an 11th connection. You must find why connections are held long: slow queries, long-open transactions, connection leaks, threads running unrelated tasks while holding a connection, or incoming traffic exceeding serving capacity.

### 7.2. Pool Still Has Room to Grow, but Opening New Connections Is Slow

Suppose the pool's maximum is 20, currently only 3 connections exist, and it needs to scale up, but creating physical connections takes time due to DNS, TLS, or the database rejecting/limiting connections.

```text
Max pool   = 20
Existing   = 3
Creating   > 0
Connect    = slow/failing
Borrow     = slow because no new connection is ready to hand out
```

**Diagnosis:** check the pool's **connection creation** time/errors, network/driver configuration, database status, and session startup speed. Increasing `maximumPoolSize` does not make handshakes faster. Opening many new connections concurrently can even increase authentication load and server resource usage.

### 7.3. Cold Start: First Borrow Is Slow, Subsequent Ones Are Fast

When a pool has just started, there may not yet be enough `idle` connections. Some implementations pre-create connections at init; others create on demand or in background threads. Thus:

- Pool initialization time may include connection creation cost.
- The first `getConnection()` call may have to wait for connection creation/validation.
- Subsequent calls reuse connections and are typically faster if the pool has enough `idle` connections and the DB is stable.

Do not use a single slow startup to conclude the database is slow throughout runtime. Distinguish **startup readiness**, warm-up, pre-created connections, and new connection opening time when scaling the pool.

### 7.4. Idle Connection Closed by Network or Database

A pool may hold a `Connection` that the server/network severed after a period of inactivity. On borrow, the pool must validate and discard/replace the broken connection.

The result can be slow `getConnection()` even when `pending` is not high, or an initial request failing because the connection is no longer valid. Inspect **failed validation**, **connection eviction** metrics, new connection creation time, and keepalive/idle/lifetime policies.

Setting `validationTimeout` too long can prolong each check of a failed connection; setting it too short can produce false negatives during transient network slowness. Avoid running `isValid()` unnecessarily on every request if the pool already has an appropriate validation mechanism.

### 7.5. Slow SQL While Borrowing Connections Is Fast

A request might receive a connection in 1 ms, yet its `SELECT` or `UPDATE` runs for 8 seconds due to missing indexes, lock waits, large data, or network issues. This **is not a connection borrow failure for that request itself**.

However, if many similar requests hold connections for 8 seconds simultaneously, the pool gradually runs out of `idle` connections and **subsequent requests start encountering borrow timeouts**. Thus a causal chain can appear:

```text
Slow SQL / transactions holding connections long
                  ↓
Active connections increase
                  ↓
Idle drops to 0
                  ↓
Pending increases
                  ↓
Borrow timeouts appear
```

Simply raising borrow timeout will make requests wait longer without fixing the root cause. Measure SQL duration, lock wait time, connection hold time, and queues separately.

## 8. Timeout Settings Must Reflect Request Time Budgets

Suppose an API has a 3-second response budget. If you allow **borrowing a connection for up to 5 seconds**, the request can exhaust its budget before even receiving a connection to run SQL. In that case, raising timeout does not make the API “handle load better”—it can simply keep more threads waiting longer.

A time budget diagram:

```text
Total API budget: 3000 ms
  ├─ Input processing and authentication
  ├─ Waiting for Connection from pool
  ├─ Executing SQL / receiving ResultSet
  ├─ Business processing
  └─ Returning response
```

Milestones are not necessarily strictly additive in sequence: there may be parallel operations, mid-flight cancellation, retries, or different timeout rules. Even so, limits must be **compatible with the overall request deadline**, rather than configured independently without a budget.

An **illustrative example, not recommended default values**:

| Component | Test Budget | Objective |
| --- | ---: | --- |
| Borrow/acquire | 300 ms | Avoid holding requests waiting on the pool too long during congestion |
| Main query | 1,500 ms | Provide enough time for SQL under normal conditions |
| Other processing and buffer | 1,200 ms | Fit within the 3,000 ms total request |

This is a budget breakdown for discussion; in production, calibrate against p95/p99, driver timeout behavior, and retry costs. `Statement.setQueryTimeout(...)` uses **seconds**, so you cannot directly apply 1,500 ms via that method unless the driver offers finer-grained timeouts. Furthermore, a SQL statement timeout **is not an overall deadline for a transaction**.

A common design mistake is setting only a short borrow timeout while most of the time connections are held inside a long transaction or on a query missing an index. Manage **borrow time**, **usage time**, and **creation time** together.

## 9. Using Pool Metrics to Find the Right Bottleneck

Useful metrics, if provided by the pool:

| Metric | Interpretation | Signal to Watch |
| --- | --- | --- |
| `active` / `in-use` | Connections currently held by the application | Remains near `maximumPoolSize` for extended periods |
| `idle` / `available` | Connections ready for allocation | Continuously 0 under high load |
| `pending` / `waiting threads` | Requests waiting to borrow | Rises rapidly or stays elevated with load |
| Acquisition duration p50/p95/p99 | Connection acquisition latency | High p99 tail when SQL is slow or pool is full |
| Borrow timeout count | Number of waits exceeding limit | Rises during backlogs, connection creation errors, or pool exhaustion |
| Physical creation duration | Time to open physical connections | Rises when DNS/TCP/TLS/auth or server is slow |
| Creation failures | New connection creation failures | Check SQLState/vendor codes, network, and DB limits |
| Validation failures/duration | Broken connections or prolonged checks | Inspect network idle timeouts, health, and lifetime |
| Connection usage/hold duration | Time from borrow to return | Long tail points to SQL/transactions/connection leaks |
| Pool size / max/min | Connections maintained by the pool | Compare against server limits and instance count |

**Do not look only at averages.** A pool with a 5 ms average borrow time can still have p99 = 2 seconds because a batch of requests gets blocked during load peaks. Keep histograms/percentiles and mark when the pool nears max.

If pool metrics show borrow timeouts rising while physical creation duration is steady and the pool is full, the investigation path is completely different from creation failures rising while the pool still has plenty of room.

### A Rule of Thumb for Pool Sizing

In a **steady** load state, by Little's Law:

```text
Average connections in use
    ≈ rate of successful borrows (borrows/second)
      × average connection hold time (seconds)
```

For example, `200 borrows/second` with each borrow holding a connection for an average of `0.05 seconds` yields an average usage of approximately `10 connections`. This is **not a recommendation to set maximumPoolSize = 10**: load has peaks, hold-time distributions have long tails, concurrent requests can surge, and database throughput limits must also be considered.

More importantly, **increasing the pool indefinitely does not make the database faster**. With 12 application instances, each having up to 20 connections, the potential total is `12 × 20 = 240` physical connections. Other applications, jobs, and admin connections must be added and compared against `max_connections` or the server's actual session limit. Sizing each pool too large can exhaust database resources or increase lock contention.

It is usually better to identify and reduce **connection hold time** before raising limits. Ways to reduce hold time include: only borrowing connections right before SQL work, avoiding external HTTP/API waits inside transactions, using appropriate batching, adding indexes for slow queries, and closing connections in the proper scope.

## 10. `Connection.close()` and Long-Held Connections

With a pooled `DataSource`, `Connection.close()` is typically the point of returning **usage rights**. `close()` does not necessarily close the physical socket and **does not replace `commit/rollback`** of an open transaction.

Example of a properly scoped CRUD method:

```java
public int updateEmail(
        DataSource dataSource, long customerId, String email)
        throws SQLException {

    String sql = "UPDATE customers SET email = ? WHERE id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        statement.setString(1, email);
        statement.setLong(2, customerId);

        return statement.executeUpdate();
    }
}
```

`try-with-resources` guarantees closing statement and connection when leaving scope, even if `executeUpdate()` throws `SQLException`. If the service layer needs **one transaction across multiple DAOs**, the service must hold the `Connection` and manage `commit()`/`rollback()` itself; the DAO then receives the connection from the caller and does not close that connection itself.

### Connection Leaks vs. Validly Busy Connections

Not every long-`active` connection is leaked:

- **Valid hold:** a transaction running a heavy query or waiting on a lock; it is active and will return the connection upon completion.
- **Excessive hold by design:** a connection was acquired, but the thread is waiting on another API call or user action; the connection is not needed at that moment.
- **Leak:** an execution path fails to call `close()`/exit scope, preventing the connection from being returned even after work is done.

A pool may have “borrowed too long” detection, but **that is a warning signal, not self-sufficient proof of a leak**. Cross-check borrow/return timestamps in logs, thread stacks, running SQL, waiting transactions, and hold-duration metrics.

Nor should you write `finally { connection.close(); }` overlapping with `try-with-resources` or accidentally close a connection owned by another layer.

## 11. Classifying Errors: Borrow Timeout Is Not SQL Timeout

A `getConnection()` call can throw `SQLException`. A pool may wrap the cause in `SQLTransientConnectionException` or another type; a driver may report connection errors with SQLState class `08`. Do not infer from **a single exception class** that the error is definitely “pool full” or “TCP connect timeout.”

Bounded diagnostic example:

```java
import java.sql.SQLException;

public static void describeConnectionFailure(SQLException failure) {
    SQLException current = failure;
    int seen = 0;

    while (current != null && seen < 10) {
        System.err.println(
                "type=" + current.getClass().getSimpleName()
                + ", SQLState=" + current.getSQLState()
                + ", vendorCode=" + current.getErrorCode());

        current = current.getNextException();
        seen++;
    }
}
```

Combine:

- **Error type and timing:** did it occur during `getConnection()`, `executeQuery()`, `commit()`, or `close()`?
- **Message/SQLState/vendor code:** use in controlled internal logs, cross-check pool/driver documentation; do not rely solely on one error string.
- **Pool metrics:** pending, active, idle, borrow timeouts, creation failures.
- **DB/network metrics:** handshake time, refused connections, session limits, CPU/locks, DNS/TLS.
- **Request/transaction traces:** was the connection held long due to SQL or something else?

**Do not automatically retry an entire business operation just because of a getConnection timeout.** If the error happened **before receiving a connection and before running any SQL in the business flow**, request-level retry with limits and backoff can be considered. However, if the same business operation already produced side effects in other systems, or `getConnection()` occurred mid-sequence, you must still verify idempotency and transaction boundaries. A connection error after `INSERT`/`COMMIT` can leave an indeterminate result; write commands must not be blindly resent.

## 12. Test Scenarios to Separate the Two Times

Use a **test** database; never break connections or hold connections intentionally in production.

### Scenario A — Pool Exhaustion While DB Connects Well

1. Configure a pool with `maximumPoolSize = 2`, a short borrow timeout, and a small test workload.
2. Use two threads to borrow two connections and hold them via a synchronization primitive like `CountDownLatch`, **without running SQL that slows down the database**.
3. On a third thread, time `dataSource.getConnection()`.
4. Verify: active = 2, idle = 0, pending increases; the third thread waits or receives a borrow timeout error.
5. Let one thread return its connection; verify whether the third thread receives a connection.

**Expectation:** physical connection creation is not the bottleneck in this scenario; the pool simply has no idle connections. No network disruption is needed to reproduce this.

### Scenario B — Slow New Connection Creation

1. Initialize a test pool with a low minimum connection count and allow creating more.
2. Measure connection creation latency from pool metrics or a direct driver test.
3. In a permitted network simulation environment, inject DNS/TCP/TLS latency or use a test endpoint with controlled slow behavior.
4. Record `getConnection()`, creation metrics, errors, and active/idle/pending states.
5. Distinguish requests waiting for the pool to **create a connection** from requests waiting for **a borrowed connection to be returned**.

Do not run tests that disrupt databases used by others. If you lack permission to simulate network delays, simply compare cold-start and warm-pool times in a dedicated test environment without overgeneralizing.

### Scenario C — Slow SQL Indirectly Bottlenecking the Pool

1. Repeat a controlled slow SQL query or induce a lock wait in the test DB.
2. Measure `jdbc.acquire.*` and `jdbc.sql.phase` as in the section 5 example.
3. Observe connection hold duration, active, and pending increasing.
4. Fix the query or reduce connection hold time and rerun.
5. Compare against only increasing borrow timeout to see whether the root issue is truly resolved.

### Scenario D — Validation After Idle Period

1. Create connections in the pool and let them sit idle according to test policy.
2. Only in an isolated environment, configure the DB/network to close idle sessions or simulate an invalid connection.
3. Observe validation failures and connection replacement time.
4. Compare borrow latency before and after the pool replaces the connection.
5. Tune validation/keepalive/lifetime per pool and DB documentation without guessing overly tiny timeouts.

### Results Table to Record

| Scenario | Active | Idle | Pending | Creation duration | Acquire duration | Assessment |
| --- | ---: | ---: | ---: | --- | --- | --- |
| Pool full | Near max | 0 | Rising | Normal/no creation | High or timeout | Borrow-right bottleneck |
| Slow connection creation | Below max | Low | May rise | High/errors | May be high | Driver/network/DB bottleneck |
| SQL holds connection long | Rising steadily | Falling | Rises when full | May be normal | High on later requests | Usage-duration bottleneck |
| Validation failure | Fluctuates | May drop | May rise | Extra replacement creations | Fluctuates | Idle connection no longer valid |

These are **qualitative** patterns, not benchmark results. Available metrics and measurement boundaries depend on the pool; record pool name, version, configuration, SQL characteristics, load scale, and test duration.

## 13. Troubleshooting by Symptom

| Application Symptom | What to Check First | Initial Action Direction |
| --- | --- | --- |
| `getConnection()` often times out under high load | `active` near max, `idle=0`, `pending` rising | Find slow SQL/transactions, leaks, connection hold times, sizing |
| First call slow, then stable | Cold start, idle creation, TLS/auth, and pool initialization | Adjust startup/warm-up appropriately, measure connection creation |
| Many connection creation errors | DB session limit, DNS/TCP/TLS/auth, driver, firewall | Check network connectivity and DB limits, fix root cause |
| High borrow latency even when not full | Validation, connection replacement, internal pool locks, scheduling | Inspect validation failures, pool and JVM metrics |
| Timeouts rise after a burst of slow SQL | Query latency, lock waits, connection hold | Optimize SQL, indexes, transactions, check DB bottlenecks |
| DB slows down right after increasing max pool | Total connections across replicas, DB CPU/memory/locks | Check DB limits, reduce contention, throttle load |
| Only some requests slow at p99 | Queue spikes, hold tail latency, GC pauses | Compare traces/metrics at the same timestamp, not just averages |
| Errors during database failover | Old connections dropped, validation/creation failures | Eviction/reconnect policy, conditional business retries |

When the database has reached its CPU, I/O, or session limit, raising `maximumPoolSize` can **increase** contention and wait times. When SQL holds connections too long, raising borrow timeout can make requests stay in the queue longer. When the driver cannot reach the DB, raising borrow timeout also does not fix network configuration.

**Logical investigation order:** determine whether **the fault is in acquire or SQL**, check if the pool is full, check if physical creation/validation is slow or failing, and only then decide to change timeout or pool size settings.

## 14. Design Exercises and Self-Check Questions

### Exercise 1: Distinguish Measurements

Suppose a system records:

```text
getConnection latency: 1900 ms
physical creation time p95: 40 ms
pool active: 16/16
pool idle: 0
pool pending: 24
```

Explain why this data points toward **borrow waiting due to a busy pool** rather than “the driver takes 1900 ms to create a connection.” List the metrics to examine next to determine why 16 connections are held so long.

### Exercise 2: Cold Start and Connection Creation

During a startup, `getConnection()` takes 700 ms, the fresh pool has 0 idle, and creation measurements are near 600 ms. After warm-up, acquire is only 2 ms. Identify which part belongs to establishing the physical connection and why cold-start latency cannot be used as the threshold for every request.

### Exercise 3: Timeout Budget

An API has a 2-second deadline, SQL p95 is around 900 ms, plus additional business processing and another API call. Propose an initial **budgeted** borrow timeout, state assumptions about reserve margin, and how to verify via p95/p99. Explain why `setLoginTimeout(2)` does not reliably set the pool borrow wait limit to 2 seconds.

### Exercise 4: Total Connection Count

A system has 8 replicas, each with `maximumPoolSize = 25`. The database allows at most 220 concurrent sessions, which jobs and admin tools also need connections from. Calculate the application's **potential connection ceiling**: `8 × 25 = 200`, then explain why that value may not leave enough headroom for the system.

### Exercise 5: Retry Scenarios

One request receives a borrow timeout **before executing SQL**, while another request encounters a connection error **immediately after sending an INSERT command**. Compare retry safety in both cases; state idempotency and reconciliation requirements when the write statement outcome is indeterminate.

### Self-Check Questions

- A pool has reached `maximumPoolSize` and all connections are active. Does the driver's connect timeout help waiting requests get allocated faster?
- Does a slow `DataSource.getConnection()` call prove physical connection creation is slow?
- Why are `setLoginTimeout()` and a pool's borrow timeout property not the same API?
- A pool has `pending=0` yet occasionally shows high acquire latency. What causes other than queue wait need to be checked?
- When there are multiple application replicas, why must you calculate the **sum** of pool sizes before increasing individual pools?
- Why is the connection hold time metric sometimes more useful than measuring SQL execution time alone?
- Is a `SQLException` in `getConnection()` enough to conclude the pool is out of connections?

## 15. Summary of Principles

1. **Borrow/acquisition is the process of requesting connection usage rights from the pool.** Time from `DataSource.getConnection()` until receiving a connection or an error.
2. **Connection creation is building a physical connection session.** It may include DNS, TCP, TLS, authentication, and session setup; it does not necessarily occur on every borrow.
3. **The two intervals are related but not identical.** The pool may wait for a returned connection, create connections in the background, validate, or retry; `getConnection()` latency is an aggregate number.
4. **Distinguish timeouts accurately.** Borrow timeout is pool-defined; connect/login timeout, validation timeout, and query timeout have different scopes and different units.
5. **Read metrics in context.** Active/idle/pending, connection creation failures, acquisition p99, and hold duration show whether the pool is bottlenecked by load, network, or SQL.
6. **Reduce connection hold time before increasing the pool indefinitely.** Optimize queries, transactions, ensure `close()`, and sum connections across all replicas against server limits.
7. **Do not retry write operations when state is unknown.** Use transactions, idempotency, reconciliation, and appropriate retry policies.
8. **Test on the deployed pool and driver.** Do not infer from property names or a single average measurement that all cases behave identically.

**Conclusion:** a “failed to obtain connection” error in JDBC can stem from the **borrow queue** or **connection creation/validation**, or it can be an indirect consequence of SQL holding connections too long. To handle it properly, separate the timers, understand `Connection` ownership, and inspect the pool, driver, and database together before changing timeouts or pool sizes.
