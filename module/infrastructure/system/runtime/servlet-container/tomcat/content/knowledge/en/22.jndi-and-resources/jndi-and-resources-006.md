# Pool Size, Wait Timeouts, and Connection Validation

In a Java web application running on Apache Tomcat, a `DataSource` exposed via JNDI is usually the entry point to a database **connection pool**. The pool retains and reuses open JDBC connections instead of creating a new physical connection for every HTTP request. When configured properly, it reduces connection overhead and caps the connections an application can consume from the database. When misconfigured, the pool can trigger widespread timeouts, unbounded request queuing, database overload, or application errors from handing out dead connections.

The three most critical questions when operating a JNDI `DataSource` are: **how many connections the pool allows**, **how long a request waits to borrow a connection**, and **how to tell whether a connection is still healthy before handing it to the application**. Answers depend on Tomcat, the specific pool library, the JDBC driver, the database, node count, and how long the application holds connections.

This lesson focuses on sizing, acquisition timeouts, validation, and production diagnostics. It distinguishes **Tomcat JDBC Pool** from **Tomcat DBCP 2** to avoid mixing attribute names, and explains why changing `maxTotal`/`maxActive` alone cannot fix slow SQL queries or connection leaks.

## 1. JNDI DataSource model and connection lifecycle

Suppose `orders.war` runs in Context `/orders`. Servlets/services obtain `javax.sql.DataSource` via JNDI and then call `getConnection()` to query the database:

```mermaid
flowchart TD
    R[HTTP request on Tomcat worker] --> A[Service / DAO]
    A --> J[JNDI java:comp/env/jdbc/OrdersDB]
    J --> P[DataSource / JDBC connection pool]
    P --> W{Free and valid connection?}
    W -->|Yes| B[Borrow connection]
    W -->|No, capacity remains| C[Open physical DB connection]
    W -->|No, pool at limit| Q[Wait up to acquisition timeout]
    B --> SQL[SQL / transaction]
    C --> SQL
    Q -->|Connection returned| SQL
    Q -->|Wait expired| E[Exception: failed to borrow connection]
    SQL --> RET[close() returns connection to pool]
    RET --> P
```

A pooled connection exhibits at least three observable states:

- **Active/borrowed:** currently held by the application for a transaction or JDBC operation; unavailable to other requests.
- **Idle/available:** sitting in the pool and ready to be borrowed again after any required checks.
- **Creating/validating/waiting:** the pool is opening a new connection, verifying a connection, or threads are waiting because no connection is free.

In pooled JDBC code, `connection.close()` normally **returns the logical connection to the pool** rather than immediately closing the TCP socket to the database. That is why omitting `close()` is severe: a permanently held connection still counts as active, forcing other requests to wait or time out.

A user's `HttpSession` is not a JDBC connection pool. Never store `Connection`/`Statement`/`ResultSet` in sessions, static fields, or Servlet instances for reuse across requests. Borrow close to usage, finish the transaction, and return as early as possible.

## 2. Identify the connection pool type before tuning parameters

Tomcat supports JNDI resource configuration and can use several `DataSource` implementations. Two common options are **Tomcat-repackaged Apache Commons DBCP 2** and **Tomcat JDBC Pool**. Both provide `javax.sql.DataSource` to applications, yet their configuration attribute names are not identical.

| Concept | DBCP 2 in Tomcat | Tomcat JDBC Pool |
|---|---|---|
| Common factory | `org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory` | `org.apache.tomcat.jdbc.pool.DataSourceFactory` |
| Total connection limit | `maxTotal` | `maxActive` |
| Max idle connections | `maxIdle` | `maxIdle` |
| Desired min idle connections | `minIdle` | `minIdle` |
| Borrow wait timeout | `maxWaitMillis` | `maxWait` |
| Check on borrow | `testOnBorrow` | `testOnBorrow` |
| Background check | `testWhileIdle` with eviction cycle | `testWhileIdle` with pool cleaner cycle |
| Validation rate limiting | DBCP 2 mechanisms; check exact version properties | Typically `validationInterval` |

**Never set `maxActive` on DBCP 2 expecting the pool limit to change**, nor set `maxTotal` on Tomcat JDBC Pool with the same assumption. Unsupported attribute names may be ignored, logged as warnings, or handled differently depending on factory/version. Confirm the actual `<Resource>` `factory`, pool JARs on the classpath, and Tomcat version before editing.

`javax.sql.DataSource` is a **Java SE** API; this name remains `javax.sql.DataSource` on Tomcat using Jakarta Servlet (`jakarta.servlet.*`). Never rename `type` to `jakarta.sql.DataSource`.

### 2.1. The pool may also be framework-owned

Not every app running on Tomcat uses a JNDI pool. A Spring Boot app may instantiate HikariCP in-process and only use Tomcat as its Servlet container. In that case `maximumPoolSize`/`connectionTimeout` are Hikari settings, not `maxTotal` of DBCP 2 or `maxActive` of Tomcat JDBC Pool. Before tuning, verify **who creates the DataSource** and which DataSource services actually consume.

## 3. Example configuration with Tomcat DBCP 2

Example `Context` declaring a JNDI resource for a PostgreSQL database. This configuration can live in a managed context descriptor for the app, such as a dedicated descriptor under `$CATALINA_BASE/conf/Catalina/localhost/` or an equivalent Context deployment mechanism. Exact placement depends on deployment method and instance policy.

```xml
<Context>
    <Resource name="jdbc/OrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal:5432/orders"
              username="${db.user}"
              password="${db.password}"

              initialSize="5"
              maxTotal="32"
              minIdle="5"
              maxIdle="12"
              maxWaitMillis="2500"

              testOnBorrow="true"
              validationQuery="SELECT 1"
              validationQueryTimeout="3"
              testWhileIdle="true"
              timeBetweenEvictionRunsMillis="30000"
              minEvictableIdleTimeMillis="600000" />
</Context>
```

The numbers here are **purely illustrative**, not a universal optimal configuration. `initialSize=5` requests initial connections per pool mechanics; `maxTotal=32` caps concurrent managed connections; `minIdle=5` and `maxIdle=12` regulate spare connections; `maxWaitMillis=2500` caps how long borrowers wait when no connection is ready. `testOnBorrow` and `testWhileIdle` govern connection verification.

`${db.user}` and `${db.password}` are **placeholders**: an appropriate property-replacement mechanism and secret source must be configured on your Tomcat instance. They **do not automatically** read environment variables or a secret manager merely by appearing in XML. Never commit production credentials to WARs, `server.xml`, Git, or logs. URLs, credentials, and JDBC driver properties must match the real database.

The JDBC driver `org.postgresql.Driver` must be visible to the classloader creating the pool. When Tomcat manages the resource, the common approach is placing the right JDBC driver in `$CATALINA_BASE/lib` or `$CATALINA_HOME/lib` according to the instance's Common classloader design. Never assume a JAR solely in the WAR's `WEB-INF/lib` is enough for a factory in the Common loader to locate the driver.

### 3.1. Resource reference in `web.xml`

The application can declare its JNDI dependency:

```xml
<resource-ref>
    <description>Orders database pool</description>
    <res-ref-name>jdbc/OrdersDB</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
```

The resource is looked up as `java:comp/env/jdbc/OrdersDB` within the web application's scope. That differs from a global JNDI name lacking `java:comp/env/`. If using `GlobalNamingResources` and `ResourceLink`, ensure resource link mappings and Context access are intentionally configured.

### 3.2. Using the DataSource with proper lifecycle

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository() throws NamingException {
        this.dataSource = (DataSource) new InitialContext()
                .lookup("java:comp/env/jdbc/OrdersDB");
    }

    public long countOrders() throws SQLException {
        final String sql = "SELECT COUNT(*) FROM orders";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setQueryTimeout(5); // Seconds; enforcement depends on driver.
            try (ResultSet rs = statement.executeQuery()) {
                rs.next();
                return rs.getLong(1);
            }
        }
    }
}
```

The `DataSource` is retrieved once per appropriate lifecycle and reused; **Connections are borrowed per operation**. `try-with-resources` returns the resource even if the query throws an exception. Never hold a connection open while calling a REST service or processing files if the database is not needed during those steps. `setQueryTimeout()` is a `Statement` timeout, **not a substitute for acquisition timeout** during `getConnection()`.

With manual transactions (`setAutoCommit(false)`), explicitly `commit()` or `rollback()` and ensure the connection is returned in `finally`/`try-with-resources`. Never assume the pool cleans up side effects from uncommitted SQL when developers forget to finish a transaction.

## 4. Pool size: bounding concurrency to the database

A larger pool **does not automatically raise throughput**. It allows more concurrent queries/transactions, yet the database has finite CPU, memory, I/O, and backend connection slots. When too many queries contend on locks or disk, raising pool size can make p95/p99 worse.

### 4.1. Key parameters

| Parameter | Meaning | Common misconception |
|---|---|---|
| `initialSize` | Connections attempted at pool initialization per factory mechanics | Not maximum Tomcat workers |
| `maxTotal` (DBCP 2) / `maxActive` (JDBC Pool) | Cap on connections managed/lent by the pool at once | Not requests per second, nor a cluster-wide cap |
| `minIdle` | Idle connections the pool strives to maintain per policy and cycle | Not an instantaneous guarantee that exact count is always ready |
| `maxIdle` | Threshold of idle connections retained for reuse | Does not limit active connections; active can exceed maxIdle |
| `maxWaitMillis` / `maxWait` | Time to wait when a connection is not immediately free | Not an SQL execution timeout |
| `numTestsPerEvictionRun` (DBCP 2) | Idle objects inspected per eviction/validation run | Not the number of application queries validated |

With `maxTotal=32`, 32 requests holding connections force the 33rd request to wait even if Tomcat has plenty of free worker threads. With `maxWaitMillis=2500`, that request can fail after roughly the configured wait if no connection is returned. Actual timing also depends on scheduling and library internals; never treat timeouts as millisecond-exact SLAs.

### 4.2. Using Little's Law to estimate, not to replace load testing

In a relatively steady state, a helpful approximation is:

\[
L \approx \lambda \times W
\]

Where:

- `L` is the average number of operations concurrently **holding a database connection**.
- `λ` is the rate of operations/second genuinely needing a connection.
- `W` is the average seconds a connection is held, including SQL time, transaction overhead, and app logic while still holding the connection.

For example, a system handling **240 DB operations/second** with an average hold time of **80 ms = 0.08 seconds**:

\[
L \approx 240 \times 0{,}08 = 19{,}2
\]

Roughly 20 is only **average concurrency**; it does not mean the optimal pool size is 20. Bursts, high variance, lock contention, and tail latency require headroom and load testing. A test setting like 32 might make sense in this hypothetical model, provided the database can absorb it and the cluster-wide budget permits. Conversely, if 80 ms is actually 800 ms due to long-held connections, concurrency jumps 10x; fixing SQL/lifecycle matters far more than enlarging the pool.

### 4.3. Multi-node connection budget

Pool limits typically apply **per DataSource per JVM/instance**, without coordinating across backends:

```text
4 Tomcat instances x maxTotal=32 = up to 128 pooled connections
```

If each instance has **two DataSources** targeting the same database, the total budget grows further. Databases also reserve connections for administration, batch jobs, migrations, monitoring, and other services. Conservative budgeting rule:

\[
\sum_{node, pool} maxPoolSize \; + \; connection_{otherServices}
\; \le \; DBConnectionBudget
\]

This is a **conservative capacity rule**; not every pool sits at max constantly, yet allowing combined limits to far exceed database capacity risks database rejections during bursts or reconnect storms. With multiple services or autoscaling pods, budget for the **maximum expected replica count**, not just currently running nodes.

### 4.4. Pool size and Tomcat worker threads are not the same

`maxThreads` (or a Connector's Executor) caps worker execution concurrency, while `maxTotal` caps JDBC connection usage for one pool. A request may spend most of its time outside the DB, or hit the DB multiple times. Raising worker threads while leaving the pool untouched simply queues more requests at `getConnection()`.

```mermaid
flowchart LR
    U[HTTP requests] --> T[Tomcat workers / async tasks]
    T --> Q[Queue waiting on DB pool]
    Q --> P[DB connections: maxTotal cap]
    P --> DB[(Database: CPU / locks / I/O / max_connections)]
```

If the database is already saturated, raising both the pool and workers simultaneously spreads the backlog wider. Effective remedies are optimizing queries, indexes, transaction scope, batching, caching, admission control, or limiting concurrency on expensive endpoints.

## 5. Distinguishing timeout types

In production, a request can fail against several independent clocks. Each clock operates at **one layer** and solves a distinct problem:

| Timeout | Starts when? | Config example | When triggered |
|---|---|---|---|
| **Pool acquisition timeout** | Waiting for `DataSource.getConnection()` to return a free connection | DBCP 2 `maxWaitMillis`, JDBC Pool `maxWait` | Error borrowing connection from pool |
| **Driver connect timeout** | Opening a new TCP/TLS connection to the database | JDBC driver property, e.g., PostgreSQL `connectTimeout` | Physical connection not established in time |
| **Connection validation timeout** | Testing whether a connection is still usable | `validationQueryTimeout` or equivalent driver mechanism | Connection may be marked invalid |
| **SQL statement timeout** | Executing a statement | `Statement.setQueryTimeout`, transaction/DB settings | Statement canceled or errors per driver/DB |
| **Socket read/network timeout** | Reading data from DB over network | JDBC driver property, e.g., PostgreSQL `socketTimeout` | Read times out; connection may become unusable |
| **Transaction timeout** | A transaction starts | Framework transaction manager or DB timeout | Rolls back/cancels per specific semantics |
| **HTTP/Servlet/proxy timeout** | HTTP request or connection at proxy/container | LB/proxy/read/async timeout | Client receives 5xx or drops request while DB may still run |

Units vary between **milliseconds** and **seconds** depending on the property. DBCP 2 `maxWaitMillis="2500"` is 2.5 seconds; `validationQueryTimeout="3"` is normally seconds; JDBC `Statement.setQueryTimeout(5)` is seconds. Document units explicitly in runbooks rather than converting by guesswork.

### 5.1. Three requests encountering three different failures

1. Request A waits 2.5 seconds in `getConnection()` because all 32 connections are active → pool reports inability to borrow, even though the DB server is reachable.
2. Request B borrows a connection in 2 ms, then hits a query waiting on locks for 20 seconds → SQL timeout or HTTP request timeout, not directly an undersized pool.
3. Request C needs a new physical connection while the database network is down → TCP connect times out at the driver; connection creation duration cannot be understood solely from a pool wait parameter.

When reading logs, separate pool wait messages, new connection creation failures, validation failures, and statement timeouts. Never tweak the same parameter blindly for all three.

### 5.2. Designing a request time budget

Suppose an API has a 10-second total deadline. A target budget (illustrative only) might look like:

```text
Client / LB deadline           10 s
  Pool acquisition budget      2 s
  SQL/transaction budget       5 s
  Business response / buffer  ~3 s
```

Timeouts do not always add linearly because of parallel or nested operations, yet a clear budget prevents situations where **the proxy already timed out while the backend continues holding a connection and running unnecessary SQL**. For canceled requests, the app needs proper cancellation/cleanup and connection return. Never assume an HTTP disconnect automatically cancels a database statement.

### 5.3. Avoid unbounded waits

Some pools allow waiting indefinitely when connections run out. In production, this is hard to diagnose: hundreds of workers pile up inside `getConnection()`, requests expire at the proxy, and the backlog persists. Setting a finite acquisition timeout aligned with SLA and retry policies lets the system fail fast under control instead of accumulating unbounded queues.

Do not set timeouts so low that normal traffic spikes fail. Measure **connection borrow wait times** and timeout rates under realistic traffic before choosing thresholds.

## 6. Connection validation: why idle connections die

A connection opened successfully earlier can still go bad later:

- Database restart or failover to a new primary.
- Firewall/NAT/Load Balancer in front of the DB dropping idle TCP connections.
- Network resets, socket timeouts, route changes, or invalidated TLS sessions.
- Database forcibly killing sessions due to policy, idle-in-transaction timeouts, or resource caps.
- Driver/pool retaining a handle to a connection broken during prior use.

If the pool hands a dead connection to the app without checking or handling it properly, the request can throw `SQLException` on its very first statement. **Validation** lowers the chance of handing out dead connections, though it cannot guarantee survival through the entire transaction: the network can fail **right after** validation succeeds.

### 6.1. Three validation points

| Option | Timing | Pros | Cost/limitation |
|---|---|---|---|
| `testOnCreate` (if supported) | When opening a physical connection | Catches unusable brand-new connections | Does not catch connections dying while idle |
| `testOnBorrow` | When the application borrows | Cuts risk of handing out stale connections | Adds borrow latency, may add a DB round-trip |
| `testOnReturn` | When returning a connection | Catches errors before parking idle | Adds return overhead; does not protect against dying later while idle |
| `testWhileIdle` | Background maintenance/eviction | Sweeps dead idle connections | Depends on interval; does not replace runtime error handling |

Avoid turning on every mode at high frequency assuming more validation is always better. High validation rates generate extra DB queries/round-trips and inflate request latency. Depending on network idle drops, traffic volume, and driver behavior, use `testOnBorrow` with sensible rate-limiting or combine `testWhileIdle` with appropriate timeouts.

### 6.2. `validationQuery` and JDBC `isValid()`

On supported databases, a lightweight query such as:

```sql
SELECT 1
```

can serve as `validationQuery`. The query must match the DB dialect and have zero side effects. Some drivers support `Connection.isValid(timeoutSeconds)`; whether the pool runs a validation query or `isValid()` depends on implementation and configuration. Never assume validation always executes `SELECT 1` when no query is configured, nor assume JDBC `isValid()` incurs zero network cost.

`validationQueryTimeout` or the corresponding validation timeout must be short enough to catch DB/network issues promptly, accounting for driver and environment behavior. A passing validation query does not prove business tables, data permissions, or downstream dependencies work.

### 6.3. Background eviction and idle connections

`timeBetweenEvictionRunsMillis` configures the interval for checking/evicting idle connections in supporting pools. `minEvictableIdleTimeMillis` defines how long a connection must stay idle before becoming eligible for eviction per policy. `minIdle` may prompt the pool to keep/recreate a spare baseline. These settings interact with one another and with database idle timeouts.

For example: a firewall drops idle connections after 15 minutes, yet the pool keeps idle connections for 30 minutes with no borrow validation; the first request after a quiet period fails. Fixes include enabling suitable validation, tuning idle eviction/max lifetime, or configuring keepalives per policy—**not** simply raising `maxTotal`.

### 6.4. Tomcat JDBC Pool's `validationInterval`

Tomcat JDBC Pool provides `validationInterval`, commonly used to avoid re-validating connections that were checked very recently. This is a notable difference from DBCP 2 properties; never copy this name into DBCP 2 without verifying factory support.

Throttling validation trades **recency of liveness proof** for lower check overhead. A connection can still die inside the skipped validation window, so JDBC code must still handle data-access errors and transaction rollbacks.

## 7. Equivalent example using Tomcat JDBC Pool

When selecting Tomcat JDBC Pool instead of DBCP 2, use the matching factory and property names:

```xml
<Context>
    <Resource name="jdbc/OrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal:5432/orders"
              username="${db.user}"
              password="${db.password}"

              initialSize="5"
              maxActive="32"
              minIdle="5"
              maxIdle="12"
              maxWait="2500"

              testOnBorrow="true"
              validationQuery="SELECT 1"
              validationQueryTimeout="3"
              validationInterval="30000"
              testWhileIdle="true"
              timeBetweenEvictionRunsMillis="30000" />
</Context>
```

To use this factory, the **Tomcat JDBC Pool** library must be present where the container classloader can load it and match the Tomcat branch version. Do not assume it ships with every Tomcat bundle or switch factories by changing just one line if the environment lacks the JAR.

Keeping the same illustrative dimensions across both examples highlights **`maxTotal` ↔ `maxActive`** and **`maxWaitMillis` ↔ `maxWait`**. Still, **do not** infer all other properties share identical semantics; check the actual pool docs and runtime behavior. `validationInterval="30000"` here is 30 seconds under Tomcat JDBC Pool semantics, not an SQL query timeout.

## 8. Connection leaks and overly long connection holds

The symptom "pool out of connections" has at least four distinct causes:

1. **Leak:** code fails to call `close()` across all success/error paths.
2. **Excessive hold time:** connection is borrowed before calling an external API, waiting on file upload, or running long logic; the transaction spans non-DB steps.
3. **Slow DB/locks:** queries hold connections long due to missing indexes, deadlocks, lock waits, or resource contention.
4. **Demand exceeds capacity:** pool/DB genuinely cannot keep up with current concurrency.

### 8.1. An example that easily starves the pool

```java
Connection connection = dataSource.getConnection();
// Runs brief SQL, yet keeps connection open while calling external service.
callRemotePaymentService();
connection.close();
```

Even when `close()` eventually runs, the request occupies a connection slot for the entire remote call. If the HTTP call takes 5 seconds across many concurrent requests, active connections climb out of proportion to actual SQL work. Better design separates DB work from HTTP calls and manages transactional/business consistency appropriately; avoid holding DB transactions open across network calls unless strictly required.

### 8.2. Bounded leak diagnostics

Both DBCP 2 and Tomcat JDBC Pool offer options to track or reclaim long-held connections, yet **property names and trigger conditions differ**. For instance, some versions support `logAbandoned`, `removeAbandoned`, `removeAbandonedTimeout`, or `suspect` reporting per pool.

Do not turn on abandoned connection reclamation solely because `NumActive` looks high: legitimate long-running transactions can be misclassified as abandoned and closed mid-flight. Capturing borrow stack traces adds notable CPU/memory/log overhead. When investigating, enable them temporarily in staging or controlled production, verify exact implementation behavior, and disable/tune afterward.

**Durable fixes:** code always closes JDBC resources; transactions stay bounded in time; queries have proper indexes and timeouts; connections are never held across unrelated logic; and transient errors use business-level retries/idempotency.

## 9. Why can a larger pool make the database slower?

Suppose a query takes 20 ms when the database is lightly loaded. Raising the pool from 30 to 150 can hit the database with several times more concurrent queries/transactions, inducing lock contention, cache thrashing, I/O queuing, and CPU saturation. Connection hold times can jump from 20 ms to hundreds of ms; by Little's Law, required concurrency climbs, swelling the queue further.

```mermaid
flowchart TD
    A[Increase pool max] --> B[More concurrent SQL/transactions]
    B --> C{Does DB have headroom?}
    C -->|Yes| D[May improve throughput within measured bounds]
    C -->|No| E[Lock / CPU / I-O contention rises]
    E --> F[SQL slows down, connections held longer]
    F --> G[Active rises, waiters and request latency spike]
    G --> H[Raising pool further can worsen the feedback loop]
```

Before changing settings, measure throughput, SQL latency, pool acquisition latency, active/idle/waiting connections, CPU, locks, DB max connections, and HTTP error rate together. Never look solely at `NumActive` approaching max and conclude the limit must go up.

## 10. Monitoring from Tomcat, application, and database

### 10.1. Minimum metrics

| Metric | Question | Warning sign |
|---|---|---|
| Active connections | How many connections are currently borrowed? | Sustained near max during normal hours |
| Idle connections | How many connections are free to borrow? | Continuously near 0 under high load or heavy churn |
| Threads waiting / borrow waiters | How many requests wait on the pool? | Growing steadily, especially when DB latency rises |
| Connection acquisition latency p50/p95/p99 | Is borrowing slower than usual? | p99 rises even when SQL latency does not |
| Borrow timeout/error rate | How many requests fail to borrow a connection? | Spikes by node, endpoint, or release |
| Physical connection creation/failures | Can the pool open new connections? | Network, DB outage, credentials, or max DB connections |
| Validation failure count | Are many connections stale/invalid? | After DB restarts, firewall idle timeouts, or network blips |
| SQL/transaction latency, lock waits | Why is the DB holding connections long? | Slow queries / lock contention |
| HTTP latency/5xx and busy workers | How does the pool bottleneck hit requests? | Request timeouts/5xx and blocked worker threads |

Tomcat JDBC Pool exposes API/JMX attributes such as active/idle/waiting counts depending on version and MBean registration. DBCP 2 exposes attributes such as `NumActive`, `NumIdle` depending on how `BasicDataSource` is exposed via JMX or monitoring. **MBean names and metrics are not identical across pools/versions.** Confirm the active implementation first, then enable matching metrics/exporters; application-side metrics measuring **`getConnection()` latency** are often invaluable when the pool itself lacks the desired histograms.

### 10.2. Inspecting the database simultaneously

On PostgreSQL, operators with appropriate privileges can inspect session counts and states via `pg_stat_activity`:

```sql
SELECT application_name, state, count(*) AS connections
FROM pg_stat_activity
GROUP BY application_name, state
ORDER BY connections DESC;
```

The `state` column can show `active`, `idle`, `idle in transaction`, or other states. PostgreSQL session count does not always equal active connections of **one** Tomcat pool because of multiple applications, pools, nodes, and monitoring connections. Prolonged `idle in transaction` sessions signal a transaction lifecycle issue to investigate; never solve that by enlarging the pool.

When the database hits its connection limit, logs or errors may report `too many connections`. Audit all pools cluster-wide, connections from batch/other jobs, and reserved slots before adding capacity. Never blindly increase `max_connections` on the database while ignoring CPU/memory budgets.

### 10.3. Readiness vs. liveness

- **Liveness** answers whether the process/application needs a restart. It should not depend directly on every DB borrow in environments prone to transient slowness; if a DB outage makes all nodes restart simultaneously, recovery worsens.
- **Readiness** answers whether the node is fit for new traffic; it can check DB reachability, yet must guard against stampedes and define clear failure policies. A health probe running `SELECT 1` too frequently across all nodes adds load and can compete for scarce connections during exhaustion.
- **Deep dependency diagnostics** can inspect DB/queries/credentials, yet should run at bounded frequency and privilege without exposing sensitive details on public endpoints.

Do not treat a passing `SELECT 1` as proof that business transactions succeed; schemas, grants, and primary/replica states can still fail independently.

## 11. Diagnosing pool waits and SQLExceptions

A repeatable investigation workflow:

1. **Identify the actual pool:** DBCP 2, Tomcat JDBC Pool, or framework-owned DataSource; verify factory, classloader, and JNDI resource used by the endpoint.
2. **Identify the symptom:** requests hanging in `getConnection()`, physical connection creation failing, validation failing, or slow SQL execution/locks. Read the full exception cause chain instead of lumping everything into "DB timeout".
3. **Measure pool state:** active, idle, waiters, acquisition latency, and borrow timeouts over the same window.
4. **Measure database:** total connections, active queries, lock waits, CPU, I/O, failovers, `idle in transaction` sessions, and network errors.
5. **Audit code lifecycle:** `try-with-resources`, transaction scope, network calls holding connections, async callbacks, and cleanup on exception/cancellation.
6. **Check cluster-wide budget:** node count, autoscaling max replicas, multiple DataSources, and other services sharing the DB.
7. **Check validation/idle behavior:** when DB/proxies drop idle sockets, and whether `testOnBorrow`/`testWhileIdle`, validation query, and timeouts fit.
8. **Apply minimal measured fix:** code leak, query/index, transaction scope, DB bottleneck, or pool sizing/wait policy. Test in staging/canary before rolling out.
9. **Verify after fix:** p95/p99 acquire, SQL latency, timeouts, active/idle, error rate, and DB connection count return to expected bounds.

```mermaid
flowchart TD
    S[HTTP timeout or SQLException] --> A{Where is the failure?}
    A -->|getConnection waits on pool| B[Measure active / idle / waiters]
    A -->|Creating physical connection| C[Check DB max connections, network, credentials]
    A -->|Validation fails| D[Check stale connections, query, eviction]
    A -->|Slow statement / transaction| E[SQL latency, locks, timeout, transaction scope]
    B --> F{Leak or long hold?}
    F -->|Yes| G[Fix lifecycle, timeouts, SQL, HTTP dependency]
    F -->|No| H[Assess DB capacity and cluster-wide budget]
    C --> I[Restore DB/connectivity, check driver timeouts]
    D --> J[Tune validation/idle policy and re-measure]
    E --> G
    G --> K[Staging/load test/canary]
    H --> K
    I --> K
    J --> K
    K --> L[Track acquire p99, errors, DB connections]
```

### 11.1. Typical error messages

| Symptom | Likely cause | First check |
|---|---|---|
| Pool reports no connection available after `maxWait...` | Active hit max, leak, or long hold times | Pool active/idle/waiters, stack traces waiting in `getConnection()` |
| JDBC reports unable to connect to server | DB down, DNS/network/ACL/TLS, or driver connect timeout | Database health, route, DNS, credentials, driver logs |
| PostgreSQL returns `too many connections` | Total connections exceed DB budget | `pg_stat_activity`, instance/pool counts, reserved slots |
| First request after quiet period fails, subsequent ones succeed | Idle connections closed by firewall/DB | Idle timeouts, testOnBorrow/testWhileIdle, validation |
| `NumActive` stays high, SQL CPU low | Leak or holding connection while waiting on another dependency | Trace borrow→close duration, controlled thread dump |
| SQL timeouts increase after enlarging pool | DB lock/CPU/I/O contention increased | Query plans, lock waits, database metrics |
| JNDI lookup throws `NameNotFoundException` | Resource name or Context not configured properly | `java:comp/env/jdbc/...`, `Resource`, `resource-ref`, deploy logs |
| Driver class fails to load | JDBC driver in wrong classloader or missing JAR | Common `lib`, driver version, `ClassNotFoundException` cause |
| Only one Tomcat node fails | Drift in config, driver, pool, or network to DB | Compare resource config/release revision per node |

### 11.2. Thread dumps: distinguishing pool waits from slow SQL

When many HTTP workers sit in stack frames inside pool `borrowObject`/`getConnection()`, suspect pool contention. If many workers sit in `PreparedStatement.execute...` or JDBC driver socket reads, the bottleneck likely lies in queries or the network. A single thread dump is only a point-in-time snapshot, not a substitute for time-series metrics. Never take continuous thread dumps in production without assessing access controls and data-exposure risks.

## 12. Security and safety when configuring JNDI pools

### 12.1. Database account privileges

Each application/service should use a least-privilege DB role rather than a superuser account just to serve API traffic. Schema migrations require a separate credential/role per workflow. When using multiple DataSources (read-only/read-write), ensure pools and SQL routing match business privileges.

### 12.2. Secrets and TLS between Tomcat and the DB

Never place passwords in Git, access logs, unprotected JMX, or browser-facing errors. Configure secret retrieval, file permissions, and rotation via your organization's approved mechanism. If the database requires TLS, configure JDBC driver settings to validate certificates and hostnames/trust chains properly; **never** disable certificate validation merely to get the pool started.

### 12.3. Do not expose JMX/pool management to the Internet

Pool metrics and management operations are useful, yet they can reveal configuration, connection strings, topology details, or allow runtime mutations. Permit monitoring/administration only across secured networks with authentication and RBAC. Never expose connection strings, usernames/passwords, exception stack traces, or thread dumps via public health endpoints.

### 12.4. Connection leaks after redeploy

When a WAR is redeployed, the old classloader/webapp context can be pinned by threads, timers, pools, or unclosed resources. Container-managed JNDI DataSources should be released according to Context lifecycle; applications must never spawn extra pools and forget `DataSource.close()`. If managing custom Executors/connection pools, close them promptly when the app stops. Tomcat warnings about thread/resource leaks after redeploy are operational signals, not harmless log noise.

## 13. Illustrative scenario: pool exhaustion during a promotion

An order system runs **4 Tomcat instances**, each using DBCP 2 `maxTotal=32`. Before a promotion, the system serves 240 DB operations/second with an average connection hold time of 80 ms cluster-wide. Under increased traffic, the checkout endpoint starts calling a payment API **while still holding the connection**; hold time rises to 1.2 seconds.

High-level impact:

```text
Before change: 240 ops/s x 0.08 s = ~19.2 concurrent connections (cluster-wide)
After change:  240 ops/s x 1.20 s = ~288 concurrent connections (cluster-wide)
Pool budget:   4 x 32 = 128 max connections (before other DB budgets)
```

These numbers are an illustrative model excluding bursts and traffic mix. Because required concurrency exceeds the pool budget, borrow queues grow and requests hit acquisition timeouts. Raising the pool to 80/node (320 total) could overload the database; **the root cause is connections being held too long**, not the pool size suddenly becoming "wrong".

Remediation:

1. Trace `getConnection()` to `close()` duration in checkout; confirm connections are held across the HTTP call.
2. Refactor the transaction: hold the connection only for atomic SQL work, finishing/closing before calling the external dependency if business semantics allow.
3. Add timeouts, circuit breakers, and idempotency for remote payments; avoid unbounded concurrent retries.
4. Re-load-test canary, measuring acquire p95/p99, active, waiters, SQL latency, and DB connections.
5. Tune pool size and maxWait using empirical measurements and the real DB budget, not intuition.
6. Verify error handling when DB/remote payment fails so connections are never held past request timeouts.

**The most impactful fix is shortening connection hold time**, and only then adjusting pool size if the database has headroom and load tests prove a benefit.

## 14. Pre-production configuration checklist

### Identifying pools and resources

- [ ] Confirmed whether the real DataSource is DBCP 2, Tomcat JDBC Pool, or framework-managed.
- [ ] `factory`, `javax.sql.DataSource`, `driverClassName`, JNDI name, and Context/resource-ref are right.
- [ ] JDBC driver sits in the appropriate classloader; no mixed duplicate driver/JAR versions.
- [ ] Database credentials are securely managed with least privilege and no hardcoded secrets.

### Sizing and wait timeouts

- [ ] **Cluster-wide** connection budget calculated including autoscaling, multiple pools, and other services.
- [ ] `maxTotal` or `maxActive` grounded in load tests and DB capacity, not just Tomcat thread counts.
- [ ] `minIdle`, `maxIdle`, `initialSize` justified by traffic, connection churn, and DB resource budget.
- [ ] Finite acquisition timeout using the pool's exact attribute and unit.
- [ ] Driver connect/socket, query, transaction, and HTTP timeouts distinguished and coordinated.
- [ ] Burst handling, fail-fast/backpressure, and bounded business-safe retries in place.

### Connection checks and lifecycle

- [ ] Clear validation strategy: `testOnBorrow`, `testWhileIdle`, query/`isValid()`, and timeouts.
- [ ] Idle eviction and database/firewall idle timeouts tested, especially after low-traffic periods.
- [ ] Code always closes Connection/Statement/ResultSet via `try-with-resources` or equivalent cleanup.
- [ ] Never hold connections across HTTP calls/long logic unnecessarily; transactions commit/rollback cleanly.
- [ ] Abandoned/leak detection, if enabled, is bounded and never kills legitimate transactions arbitrarily.
- [ ] Redeploy/shutdown frees application-managed pools/threads/resources.

### Observability and recovery

- [ ] Metrics cover active/idle/waiters, acquire latency, timeouts, validation failures, and DB connections.
- [ ] Dashboards correlate pool state with SQL latency, lock waits, Tomcat workers, and HTTP 5xx.
- [ ] Tested database restart/failover, idle firewall drops, credential failures, and pool exhaustion in staging.
- [ ] Readiness/liveness do not trigger restart loops or health-check stampedes when the DB slows down.
- [ ] Pool config rollback procedure exists, preventing misconfigured nodes from re-entering the LB.

## Conclusion

For a JNDI `DataSource` in Apache Tomcat, **pool size bounds maximum concurrency toward the database**, **acquisition timeout governs how long requests wait to borrow a connection**, and **validation plus idle maintenance reduce the risk of reusing broken connections**. No single `maxTotal`/`maxActive` fits every application: you must account for request rate, connection hold time, instance count, and real database capacity. Confirm DBCP 2 vs. Tomcat JDBC Pool before setting attributes, close JDBC resources on proper lifecycles, distinguish pool waits from SQL/network timeouts, and verify via end-to-end metrics. When a pool runs dry, the first question is not "how big should we raise the pool" but **"where are connections being held, for how long, and why?"**.
