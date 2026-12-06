# Managing Maximum Lifetime, Idle Time, and Keepalive Activity

## 1. Why Do Connections in a Pool Need a Lifecycle?

In a Java application using **JDBC**, opening a physical connection to a relational database takes time: network connection, authentication, session initialization, and potentially TLS setup. `Connection pooling` retains connections for reuse instead of creating a new physical connection for every `SELECT`, `INSERT`, `UPDATE`, or transaction.

However, **keeping a connection forever is not the goal of a pool**. A connection can be closed by the DBMS, proxy, firewall, load balancer, or network infrastructure after a period of time, even while the application still holds a proxy object representing it. Additionally, keeping too many idle connections occupies DBMS resources without serving requests.

A good pool policy must tune at least three factors:

1. **Maximum lifetime** (*maxLifetime*): how long after creation should a physical connection be replaced?
2. **Maximum idle time** (*idleTimeout*): how long should a connection returned to the pool sit unused before being closed to shrink the pool?
3. **Keepalive activity** (*keepalive*): while a connection is **idle in the pool**, should it be checked periodically so the DBMS/proxy does not close it due to prolonged silence?

These are three **different** questions. Together with validity checks, borrow wait timeouts, and monitoring, they determine whether a pool stays ready to serve without wasting resources unnecessarily.

```mermaid
flowchart TD
    A["Pool creates physical connection"] --> B["Idle: ready to be borrowed"]
    B --> C{"Application needs connection?"}
    C -- Yes --> D["Borrowed / Active"]
    D --> E["Application runs JDBC"]
    E --> F["Connection.close(): return to pool"]
    F --> B
    C -- No --> G{"Time for keepalive?"}
    G -- Yes --> H["Check if connection is still active"]
    H -- Valid --> B
    H -- Broken --> I["Close and replace if needed"]
    G -- No --> J{"Exceeded idle timeout or max lifetime?"}
    J -- Yes --> I
    J -- No --> B
```

The diagram is a **conceptual model**: exact check ordering, cleanup schedules, and replacement policies depend on the pool library. Some pools defer closing expired connections until the application is no longer borrowing them.

## 2. Distinguishing Logical Connections and Physical Connections

In JDBC, applications commonly obtain a `Connection` from a `DataSource`:

```java
try (Connection connection = dataSource.getConnection()) {
    // Use PreparedStatement, ResultSet, transaction...
}
```

With a pooled `DataSource`, the returned value is usually a **logical proxy/handle** wrapping a physical connection managed by the pool.

| Operation | At the Application Code Layer | At the Pool/DBMS |
| --- | --- | --- |
| `dataSource.getConnection()` | Receives a handle to use JDBC | Pool issues an available connection, validates, or creates a new one |
| `connection.close()` | Closes the borrowed handle | Usually returns the physical connection to the pool without closing the socket each time |
| `idleTimeout` expires | Application no longer owns a handle | Pool may close an excess idle physical connection |
| `maxLifetime` expires | No change needed to `try-with-resources` code | Pool safely retires the physical connection at the right moment |
| Pool's `dataSource.close()` (if present) | Terminates the pool when application stops | Closes the physical connections managed by the pool |

**First rule:** always close the **borrowed handle** with `try-with-resources`. A request that forgets `Connection.close()` keeps the connection in the *active* state, exhausting the pool. `idleTimeout` and keepalive generally **cannot reclaim** a connection that is still borrowed simply because the request has become inactive.

Conversely, **do not close the entire `DataSource`/pool at the end of each request**. A pool is a long-lived application resource; a `Connection` handle is short-lived per business operation.

## 3. Three Completely Different Clocks

Suppose a pool creates a physical connection at `t = 0`. It is borrowed, returned, and then sits idle in the pool:

```text
Time:             0m       3m          7m         11m       16m
                 |--------|-----------|----------|----------|
Physical life:    +------------------------------------------> connection age
State:            [  active ] [    idle    ] [ active ] [ idle ]
                                   ^                       ^
                             can perform               can evict
                              keepalive                  idle

maxLifetime: measured from physical connection creation, not reset on return to pool.
idleTimeout: measured by how long the connection stays idle in the pool.
keepalive: check activity while the connection is eligible in idle state.
```

### 3.1. Maximum Lifetime — `maxLifetime`

`maxLifetime` is typically measured from when the **physical connection was created**, not from the last SQL statement. A connection that is continuously used and returned still ages.

The goal is to proactively replace connections before hitting session age limits enforced by the DBMS/proxy/infrastructure, or before overly old connections accumulate resource issues.

Example: if an infrastructure component closes physical connections **30 minutes after creation**, the pool might set lifetime to **25 minutes** to leave a safety margin. These numbers are **illustrative assumptions**, not universal defaults or recommendations for all systems.

With **HikariCP**, `maxLifetime` is the maximum lifetime of a connection in the pool; a connection **currently in use by the application is not forcibly closed by HikariCP right at that mark**. Retirement happens when the connection can be safely reclaimed, usually after being returned to the pool. Thus `maxLifetime` cannot substitute for a timeout on overly long transactions.

### 3.2. Idle Time — `idleTimeout`

`idleTimeout` applies to connections **not borrowed by the application** that have been inactive in the pool for a while. It helps reduce physical connection counts when system load is low.

Example: a service has a max pool of 8 connections, though normally it only needs 2. If all 8 were created during peak hours, the pool can retire 6 excess connections after the idle period, keeping the configured minimum.

With **HikariCP**, `idleTimeout` takes effect when `minimumIdle < maximumPoolSize`; the pool does not proactively shrink below `minimumIdle` just due to idle timeout. Idle cleanup does not happen at exact millisecond precision: pools typically use a sweep schedule and allow timing variance.

**Do not confuse pool idle timeout with DBMS/proxy idle timeout.** Pool idle timeout is when **the pool wants to close** a connection; DB/proxy idle timeout is when **an external component may close** a connection without the pool knowing yet.

### 3.3. Keepalive Activity — `keepalive`

Pool keepalive is usually a lightweight operation to verify an idle connection is still usable. Some pools use `Connection.isValid(timeout)`, while others run a test query like `SELECT 1` depending on driver configuration.

With **HikariCP**, keepalive is performed on connections **sitting idle in the pool**, temporarily pulling the connection out to check and then returning it; it does not inject work into a transaction currently holding a borrowed connection.

Example: a firewall closes a connection after 4 minutes without traffic. If connections sit idle longer than 4 minutes, the pool risks handing out a socket that was already closed. A 2-minute check interval can help detect broken connections earlier or generate traffic preventing idle cutoff—**if** that network device counts the check activity as valid traffic. Measure and test on real infrastructure.

**Keepalive does not extend maximum lifetime indefinitely.** If the DBMS forcibly terminates sessions after 30 minutes total, a 2-minute keepalive will not bypass that absolute age limit. Therefore, keepalive configuration still needs to be paired with an appropriate `maxLifetime`.

## 4. Timeouts That Appear Together Without Sharing the Same Purpose

Reading pool parameters by **the event that starts the clock** is the fastest way to avoid confusion:

| Parameter (Illustrative HikariCP Names) | When Does It Start Counting? | What Happens When Reached? |
| --- | --- | --- |
| `maxLifetime` | At physical connection creation | Connection is scheduled for replacement per pool mechanism |
| `idleTimeout` | When connection enters idle state | Excess idle connections may be closed |
| `keepaliveTime` | Check schedule for eligible idle connections | Pool checks connection and replaces if found broken |
| `connectionTimeout` | When application calls `getConnection()` waiting for pool handle | Expiration throws a borrow error; not connection age |
| `validationTimeout` | When pool runs a validity check | Bounds check duration per pool mechanism |
| `Statement.setQueryTimeout(seconds)` | At statement execution | Requests driver to limit SQL runtime; compliance varies by driver |
| `Connection.setNetworkTimeout(executor, ms)` | JDBC connection network I/O | Bounds network I/O if supported by driver |
| DBMS `statement_timeout`, `idle_in_transaction_session_timeout`, etc. | Per DBMS-specific rules | DBMS may cancel statement or terminate session/transaction |

**Do not** set a huge `connectionTimeout` to fix a slow `SELECT`. `connectionTimeout` only measures time **waiting to borrow a connection**; the SQL statement running afterward has its own timeout and causes of slowness.

Similarly, `validationTimeout` is not equivalent to the `keepaliveTime` interval: one limits **the length of a single check**, while the other decides **when checks occur**.

## 5. Relationship With DBMS and Network Infrastructure Timeouts

A connection can be terminated by external causes:

- **DBMS:** idle session timeout, connection lifetime limits, administrative policies, or server restarts.
- **Proxy/pooler in front of DBMS:** backend session limits, client session limits, or socket silence timeouts.
- **Firewall/load balancer/NAT:** closes inactive TCP connections after a period of time.
- **Network:** route drops, connection resets, TLS session loss, or brief I/O errors.
- **Application:** holding connections too long, unfinished transactions, failing to close resources, or pool shutdown.

A commonly used configuration principle is:

> **Proactively replace connections before the threshold where infrastructure might close them unexpectedly; use validation/keepalive where beneficial, but never rely on them to mask application bugs.**

Example *assuming* limits have been verified:

| Component | Observed Limit | Suggested Starting Config for Testing |
| --- | --- | --- |
| Proxy absolute session age limit | 30 minutes | `maxLifetime` around 25 minutes |
| Firewall closes idle sockets | 4 minutes | `keepaliveTime` around 2 minutes, if keeping sockets open is truly needed |
| Application wants to shrink excess connections after peak | 5 minutes idle | `idleTimeout` around 5 minutes with `minimumIdle < maximumPoolSize` |
| DBMS allows max 80 sessions for app group | 80 connections | Sum pools across all instances, reserve budget for other connections |

The numbers above **are not automatically right** just by putting them in config: verify against driver features, proxies, network limits, validation latency, and actual session counts. If there is no infrastructure idle cutoff, **do not enable frequent keepalive just “to be safe.”**

### JDBC Keepalive and TCP Keepalive Are Different

TCP keepalive is an OS/socket mechanism to detect broken connections or keep traffic alive at the TCP layer. Connection pool keepalive is usually a **JDBC connection check at the application/driver layer**. How infrastructure counts traffic, activation timings, and tunability of the two mechanisms can differ.

Thus, a successful `Connection.isValid(...)` check does not mean TCP keepalive is configured, and enabling TCP keepalive options does not mean the pool will check connection health on a `keepaliveTime` schedule.

## 6. HikariCP Configuration Example Via `DataSource`

**Standard JDBC does not define `maxLifetime`, `idleTimeout`, or `keepaliveTime` on the `DataSource` interface.** These are configurations of a **connection pool library**. The example below uses **HikariCP**, a widely used pool implementation for JDBC. Exact setter names and behavioral details must be verified against the library version used in your project.

### 6.1. Initialize the Pool Once at Application Startup

The Java 17+ example below uses environment variables as configuration input. Time values are in **milliseconds** per HikariCP API. They are illustrative values matching the scenario in section 5, not defaults:

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

public final class JdbcPoolFactory {
    private JdbcPoolFactory() {}

    public static HikariDataSource create() {
        HikariConfig config = new HikariConfig();

        // Configured JDBC URL and credentials for a real DBMS.
        config.setJdbcUrl(requiredEnv("DB_JDBC_URL"));
        config.setUsername(requiredEnv("DB_USER"));
        config.setPassword(requiredEnv("DB_PASSWORD"));
        config.setPoolName("rental-db");

        // 8 is the per-instance limit, not cluster-wide.
        config.setMaximumPoolSize(8);
        config.setMinimumIdle(2);

        // Wait up to 3s to borrow; validate up to 1s.
        config.setConnectionTimeout(3_000L);
        config.setValidationTimeout(1_000L);

        // Illustrative values, in milliseconds.
        config.setIdleTimeout(5 * 60_000L);       // 5 minutes
        config.setKeepaliveTime(2 * 60_000L);      // 2 minutes
        config.setMaxLifetime(25 * 60_000L);      // 25 minutes

        // With compliant JDBC 4+ drivers, manual connectionTestQuery
        // is usually unnecessary: pool can use Connection.isValid().
        return new HikariDataSource(config);
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing configuration environment variable: " + name);
        }
        return value;
    }
}
```

In this scenario:

1. The pool has at most **8** managed physical connections for one application instance.
2. `minimumIdle=2` causes the pool to try maintaining **2** idle connections per HikariCP policy, when conditions permit.
3. When load drops, idle connections **beyond the minimum** can be retired after the duration set by `idleTimeout`.
4. Retained idle connections can be checked via `keepaliveTime`.
5. Each physical connection is replaced per `maxLifetime`, yet **never forcibly cuts a connection currently in use by the application** right at the 25-minute mark.
6. When all connections are borrowed and the pool is at capacity, a `getConnection()` call can wait up to `connectionTimeout` before throwing `SQLException` if none becomes available.

In HikariCP, `keepaliveTime` must be **less than `maxLifetime`** to be meaningful. Depending on version, the library also enforces minimum thresholds and config normalization rules; inspect startup logs to spot adjusted or rejected settings.

**Never store passwords in source code, and never log connection strings containing secrets.** In server applications, pools should be created once per lifecycle and closed on application shutdown; if a framework manages `DataSource`, let the framework own pool creation/destruction.

### 6.2. Short-Term Connection Borrowing for a JDBC Operation

Repositories only need to depend on the standard `javax.sql.DataSource` interface, without knowing HikariCP details:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class CustomerRepository {
    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public String findName(long customerId) throws SQLException {
        String sql = """
                SELECT full_name
                FROM customers
                WHERE customer_id = ?
                """;

        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, customerId);
            ps.setQueryTimeout(5); // 5 SECONDS: SQL limit, not pool.

            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? rs.getString("full_name") : null;
            }
        }
    }
}
```

The SQL assumes a `customers(customer_id, full_name)` table exists in the DBMS. You can prepare simple test data:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL
);

INSERT INTO customers (customer_id, full_name)
VALUES (1, 'Nguyễn An');
```

Using an application-owned pool:

```java
// Illustrates running in a CLI program; close pool at program exit.
try (com.zaxxer.hikari.HikariDataSource pool =
         JdbcPoolFactory.create()) {
    CustomerRepository repository = new CustomerRepository(pool);
    System.out.println(repository.findName(1L));
}
```

In a long-running HTTP service, do not wrap `DataSource` in `try-with-resources` for **every request** like the CLI snippet above. Inject the same shared pool into repositories; close the pool **once** when the application stops. Conversely, the `Connection` from `getConnection()` must still be closed after every business operation.

## 7. What Happens When the Pool Detects a Broken Connection?

A pool usually has multiple opportunities to validate:

```mermaid
flowchart TD
    A["Application calls DataSource.getConnection()"] --> B{"Idle connection available?"}
    B -- No --> C["Wait for returned connection or create new"]
    C --> D{"Granted before connectionTimeout?"}
    D -- No --> E["Throw connection borrow SQLException"]
    D -- Yes --> F["Pool selects connection"]
    B -- Yes --> F
    F --> G{"Pool/driver needs validation?"}
    G -- Yes --> H{"Connection.isValid or equivalent check"}
    H -- Broken --> I["Evict and find/create another connection"]
    I --> C
    H -- Valid --> J["Issue logical handle to application"]
    G -- No --> J
```

This is a general model; **do not assert every pool validates before every borrow**. Implementations often optimize to avoid unnecessary network calls on every request; checks may also run periodically or after a certain idle interval.

With JDBC 4 drivers that properly implement `Connection.isValid(int timeoutSeconds)`, this is usually the preferred validation method. If a driver lacks support or has special behavior, the pool may need an explicitly configured test query.

**Do not automatically add `SELECT 1` to every business request.** Overly frequent validation queries can create unnecessary load; let the pool manage validation and only configure a custom query when the driver/DBMS requires it.

If the pool detects a broken connection:

- That physical connection is evicted and should not be handed to new requests.
- The pool can create another connection, subject to connection limits, timeouts, and DBMS availability.
- Returning an error from `getConnection()` does not mean all SQL from an earlier transaction was rolled back.

An **already borrowed** connection can still lose network connectivity mid-SQL or right at `commit()`. Keepalive on **idle** connections cannot prevent all such failures. The application needs to handle `SQLException`, indeterminate rollbacks/commits, and idempotency at the business layer.

## 8. Keepalive Does Not Cure Connections Held Too Long

Distinguish two states often mistakenly called “idle”:

| State | Who Owns the Connection? | Can Pool Keepalive Handle It? |
| --- | --- | --- |
| **Idle in pool** | No request borrowing it | Can be checked/kept alive on the pool's schedule |
| **Active but not running SQL** | A request still holds the handle, possibly with an open transaction | Normally **no**; the pool does not inject operations into a borrowed connection |

Flawed design example:

```java
Connection c = dataSource.getConnection();
c.setAutoCommit(false);

// Run UPDATE...
// Then wait on HTTP for 10 minutes without commit/rollback/close.
// The pool still views the connection as ACTIVE, not idle.
```

This is a **borrowed connection with a possibly open transaction**, even though the program is not executing SQL. The DBMS may report `idle in transaction`, hold locks, or trigger an idle-in-transaction timeout. Pool `idleTimeout` and keepalive do not solve this problem.

The fix is keeping transactions short, moving HTTP/email outside transaction boundaries when feasible, closing resources in `finally` or `try-with-resources`, and monitoring unusually long-lived transactions.

### Detecting Connection Leaks

Some pools, including HikariCP, support warning when a connection is **borrowed too long** (e.g., `leakDetectionThreshold`). This is a **detection tool**, not a guarantee to automatically reclaim a validly processing transaction.

Choose a threshold higher than most normal business operations to limit false positives. When a leak warning appears, inspect the borrow-time stack trace, `Connection` closing logic, and cases where requests hang; do not blindly increase `maxLifetime` or `idleTimeout` to silence warnings.

## 9. Choose Connection Counts Before Tuning Timers

A pool with reasonable lifetimes that is still too large can overload the DBMS.

Suppose a system runs **6 instances**, each configured with `maximumPoolSize=8`:

```text
Total connections application can reach = 6 × 8 = 48.

Not yet including:
- admin and migration sessions;
- background jobs or other services;
- pools for DB replicas;
- connections managed by proxies/poolers and DBMS per deployment model.
```

Do not choose `maximumPoolSize` based on total concurrent HTTP requests. One request may not need a connection for most of its lifetime, whereas a request running a slow query holds a connection for several seconds. Measure **actual active connections, connection hold time, borrow wait time**, and DBMS capacity limits.

`minimumIdle` is a trade-off between readiness and the cost of maintaining connections:

- Too low can trigger bursts of connection creation during sudden traffic spikes.
- Too high across many instances keeps many idle sessions open, increasing DBMS overhead and keepalive traffic.
- With HikariCP, in many cases a fixed-size pool can be chosen by not setting `minimumIdle` differently from `maximumPoolSize`, though **no single option should be treated as optimal for all workloads**.

Once pool size is appropriate, consider `idleTimeout` to reclaim excess connections, `maxLifetime` to proactively rotate them, and `keepaliveTime` to maintain idle connections that must be kept.

## 10. Monitoring to Distinguish Connection Shortage From Dead Connections

Looking at a single `SQLException: connection is closed` error is insufficient to tell whether to increase lifetime, reduce keepalive, or expand the pool. Combine data across layers:

| Metric / Signal | Question It Answers | Investigation Action |
| --- | --- | --- |
| **Active connections** | How many connections are currently borrowed? | Are requests holding long, or are transactions unclosed? |
| **Idle connections** | How many connections are ready in the pool? | Are too many unnecessary sessions kept? |
| **Pending threads / acquire wait** | How many requests are waiting on `getConnection()`? | Is the pool too small or is SQL holding connections too long? |
| **Connection acquisition timeout** | Are callers failing to get connections within deadline? | Check load, pool size, DBMS, and leaks |
| **Connection creation / retirement** | Is the pool constantly creating/closing connections? | Are lifetime/idle timeouts too short? |
| **Validation failures** | Is the pool finding dead connections while idle or on checkout? | Compare against DB/proxy session-close timeouts |
| **Keepalive checks** | Are there many checks with few errors? | Assess overhead and necessity of the keepalive cadence |
| **DBMS sessions / idle transactions** | How many sessions is the DB handling; are transactions hanging? | Check SQL logs, locks, and how Connections are closed |
| **Commit/network errors** | When during the transaction did errors happen? | Distinguish retryable errors from indeterminate commit outcomes |

With HikariCP, statistics can typically be integrated via JMX or metrics systems. Exact metric names, how to enable them, and labels depend on library/framework version; inspect your active dashboards and logs rather than copying configs from unrelated examples.

### Two Failures With Similar Symptoms but Different Fixes

**Case A: pool exhaustion.** Many requests wait on `getConnection()`; active is near the limit, pending rises. Causes may be slow queries, lock contention, connection leaks, or an undersized pool. **Increasing `keepaliveTime` will not fix this**, because the connections are in the active state.

**Case B: idle sockets closed by proxy.** Active is low, yet the first request after a quiet period hits a validation error or network failure. Inspect infrastructure timeouts, validation, and keepalive cadence or shorten idle lifecycles—**do not blindly increase `maximumPoolSize`**.

## 11. Common Configuration Mistakes

| Mistake | Consequence | Replace With |
| --- | --- | --- |
| `maxLifetime` longer than proxy's absolute session age limit | DB/proxy can close connections before pool retires them | Set lifetime shorter than verified limit, with safety margin |
| `idleTimeout` too low in bursty workloads | Continuously closing/recreating physical connections | Measure connection churn and pick a reasonable idle window |
| `minimumIdle = maximumPoolSize` while expecting pool to shrink | Idle connections never drop below minimum | Lower minimumIdle when elastic pooling is actually needed |
| Keepalive too frequent across hundreds of connections | Increases network traffic and DBMS load, potentially synchronized spikes | Use only when real idle cutoffs exist; measure effectiveness |
| Keepalive longer than `maxLifetime` or violating library rules | Meaningless or config gets silently adjusted | Choose compatible time ordering, check pool startup logs |
| Very short `maxLifetime` to “refresh constantly” | Raises connection creation and authentication overhead | Rotate only per real infrastructure/load bounds |
| Using `connectionTimeout` as a SQL query timeout | Misdiagnoses slow query failures | Use `setQueryTimeout` and monitor DBMS |
| Not closing borrowed `Connection` | Pool exhausts, requests wait or time out | `try-with-resources` and clear transaction scopes |
| Expecting keepalive to rescue hanging transactions | Locks/long transactions persist | Keep transactions short, check leaks and DBMS timeouts |
| Closing the whole `HikariDataSource` on every request | Pool constantly shuts down and recreates | One pool per application lifecycle |
| Testing only under continuous load | Fails to catch socket drops after overnight idle | Test after idle periods longer than infrastructure cutoffs |

## 12. Testing Lifecycles and Keepalive in a Realistic Environment

The test environment must use **the exact JDBC driver, DBMS, pool, and network components** as close to production as possible. The values in section 6 are only meaningful when verified through observation.

A useful test plan:

1. **Warm-up:** borrow and return a few connections; confirm the pool holds at most the configured max and `try-with-resources` returns handles to idle.
2. **Scale-up under load:** run multiple concurrent queries within safe bounds; verify active, idle, pending, and borrow wait times.
3. **Shrink after load:** reduce load, wait past `idleTimeout`; check whether idle connections **above `minimumIdle`** retire. Do not demand millisecond precision.
4. **Age-based rotation:** observe physical connections being replaced around `maxLifetime`; verify active transactions are not severed mid-flight and no connection-churn spike occurs.
5. **Infrastructure idle cutoff:** leave the pool quiet longer than firewall/proxy close thresholds; test with and without appropriate keepalive to compare validation failures and the first post-idle request.
6. **DBMS restart / proxy failover:** observe the pool discarding broken connections, creating new ones, and error rates returned to the application; do not expect the pool to mask all errors.
7. **Connection leak:** intentionally hold a handle in a test with an appropriate warning threshold; verify warnings appear and, after closing the handle, the pool restores idle counts.
8. **Hung transaction:** borrow a connection, start a transaction, and stop operating; verify the pool does not run idle keepalive on an active handle and the DBMS has appropriate alerts/timeouts.
9. **Multiple instances:** calculate and measure total DBMS connections, not just one instance's metrics.
10. **Error right at commit:** verify application policy knows transaction status may be indeterminate and does not unconditionally retry data writes.

### Expected Outcomes Table

| Test | Expected Result | If Failed, What to Check? |
| --- | --- | --- |
| Handle just returned via `close()` | Active decreases, idle increases when connection is valid | Forgot to close `ResultSet`/`Statement`? Connection still borrowed? |
| Long idle, idle count exceeds `minimumIdle` | Pool can close excess on schedule | `idleTimeout`, `minimumIdle`, idle sweep schedule |
| Long idle, idle count at `minimumIdle` | Can be retained and checked by keepalive | Keepalive cadence, network timeouts, validation logs |
| Reached `maxLifetime` while connection active | Not cut off immediately by pool solely for age | Distinguish DBMS/proxy reset from pool retirement |
| All connections are borrowed | `getConnection()` waits then times out if none granted | Slow queries, locks, leaks, pool size |
| DBMS closes socket while request is using it | `SQLException` may occur | JDBC code must handle errors/transactions; pool cannot guarantee recovery |

Do not write tests relying on `Thread.sleep` and assuming exact timestamps when the pool cleans up connections. Use pool metrics, clocks with tolerances, and DBMS logs to confirm states; pools typically run background tasks asynchronously.

## 13. When Is Keepalive Not Needed?

Keepalive **is not a feature that must be turned on for every pool**. There are cases where staying quiet is a sensible choice:

- The pool is consistently busy, so connections rarely sit idle long enough to hit firewall cutoffs.
- The pool is configured to shrink quickly after peak hours; closing idle connections is desired rather than keeping every socket alive.
- The DBMS/proxy has no short idle cutoff causing errors, and validation on borrow already meets requirements.
- Keeping idle connections across many instances consumes many DBMS sessions, whereas creating new connections adds negligible latency.

If errors occur mainly **while holding an active connection too long**, idle keepalive does not fix the root cause. Investigate transactions, statement timeouts, networking, connection counts, and release logic.

Decisions should be based on **observed failures and monitoring data**, not on a rule of thumb that “more frequent keepalive is always safer.”

## 14. Deployment Checklist

Before putting connection pool timing policies into production:

1. **Verify units and scope:** does the pool library specify times in ms or seconds? `maxLifetime` counts from physical creation, `idleTimeout` counts while idle, `keepaliveTime` is a check schedule.
2. **Know infrastructure limits:** do the DBMS, proxy, firewall, or load balancer enforce idle cutoffs or absolute session ages?
3. **Set `maxLifetime` with safety margin** below verified session age limits; do not use it to cut off long-running transactions.
4. **Set `minimumIdle`/`maximumPoolSize` per real load**, summing across instances and leaving room for other components.
5. **Use `idleTimeout` when wanting to trim excess connections**; do not expect the pool to shrink below `minimumIdle`.
6. **Use keepalive only when there is a clear benefit** and an interval compatible with idle timeouts; do not confuse with TCP keepalive.
7. **Do not confuse `connectionTimeout` with `setQueryTimeout` or network timeouts**.
8. **Close borrowed handles properly** via `try-with-resources`; scope pools to the application lifecycle, never recreate per request.
9. **Monitor active/idle/pending, validation failures, churn, timeouts, and idle transactions** to distinguish root causes.
10. **Test on real drivers/DBMS/proxies**, especially after prolonged idle periods, failover, high load, and active transactions.

**Key takeaway:** In JDBC, a pooled `DataSource` helps reuse physical connections, but managing connection lifecycles is the responsibility of **the pool and infrastructure configuration**, not just a `getConnection()` call. `maxLifetime` bounds connection age, `idleTimeout` trims excess idle connections, and `keepaliveTime` checks idle connections worth keeping. Understanding active/idle states, closing handles promptly, picking evidence-based thresholds, and testing against real drivers keep pools resilient without wasting database resources.
