# Relationship Between Tomcat Thread Pool and Connection Pool

An HTTP request passing through Apache Tomcat typically requires **two distinct bounded resources**: a thread to execute application code and a JDBC connection to interact with the database. The Tomcat Connector or `Executor` schedules request-processing threads, while a `DataSource` declared as a JNDI resource can use a **connection pool** to reuse database connections. Increasing the thread count does not increase the connections in the pool; enlarging the connection pool will not help either if the database cannot keep up with queries.

For example, a Connector allows 200 worker threads, yet the database pool only has 30 connections. When many requests call `DataSource.getConnection()` concurrently, at most roughly 30 requests can hold connections from **that pool** at once; the remaining requests may have to **wait to borrow a connection while still holding their worker thread**. The result can be rising latency, worker threads filling up, cascading timeouts, and HTTP 5xx responses even while Tomcat CPU remains low.

This lesson explains resource flow inside Tomcat, declaring a DataSource via JNDI, sizing thread and connection pools based on load and database budgets, and procedures for observing and resolving bottlenecks in production.

## 1. Two pools manage two different resources

| Component | Resource managed | Typical scope | When exhausted |
|---|---|---|---|
| Tomcat Connector worker thread pool | Threads executing HTTP requests and related tasks | Per Connector or a shared `Executor` | Requests wait for service or hit connection/queue backpressure |
| JDBC connection pool | Logical/physical connections to a database | Per configured `DataSource` | Threads calling `getConnection()` wait or hit timeout errors |
| Database server | Connection sessions, CPU, I/O, locks, query execution | Entire database/cluster | Slow queries, rejected connections, transaction contention |
| Reverse proxy/load balancer | Client connections, upstream connections, timeouts | Per proxy node or route | Queues, 502/503/504, or connection resets |

A **thread** is a unit of execution logic. A **JDBC connection** is a database access resource. One request might not touch the database at all; another might hit the database several times, or worse, hold a connection while waiting on an external HTTP API.

Do not assume a 1:1 ratio between worker threads and JDBC connections. A single thread can:

- Serve a cache-only request without borrowing any connection.
- Borrow a connection, run a query, return it, and then do other work.
- Sequentially borrow multiple connections from different DataSources.
- Wait for a connection currently held by another request.
- Enter async processing and release the initial HTTP worker thread while using a different executor's resources.

## 2. Synchronous request flow from Connector to database

~~~mermaid
flowchart TD
    A[Browser / API client] --> B[Reverse proxy / LB]
    B --> C[Tomcat HTTP Connector]
    C --> D[Worker thread picks up request]
    D --> E[Servlet / Controller / Service]
    E --> F{Needs database access?}
    F -- No --> K[Build HTTP response]
    F -- Yes --> G[JNDI DataSource.getConnection]
    G --> H{Connection available in pool?}
    H -- Yes or can open --> I[Execute SQL / transaction]
    H -- Exhausted, wait allowed --> W[Wait for connection return]
    W --> H
    H -- Wait expired or error --> X[Handle SQLException / fallback]
    I --> J[Connection.close returns to pool]
    J --> K
    X --> K
    K --> Y[Response to client]
~~~

This is the **synchronous Servlet** request model. While a request pauses waiting to borrow a JDBC connection, the worker thread normally remains occupied by that request.

Two ripple effects to keep in mind:

1. **A connection pool bottleneck can escalate into thread pool exhaustion.** Many threads waiting on the DB prevent Tomcat from serving new requests, even on unrelated endpoints if they share the same request executor.
2. **A small thread pool can also throttle database usage.** If few requests run concurrently, a huge connection pool simply sits idle.

## 3. Tomcat NIO and the meaning of maxThreads

Example HTTP Connector:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    minSpareThreads="20"
    maxConnections="8192"
    acceptCount="100"
    connectionTimeout="20000" />
~~~

This configuration illustrates the architecture and is not an optimal baseline for every system.

| Attribute | Primary meaning | What not to infer |
|---|---|---|
| `maxThreads` | Cap on request-executing worker threads for this Connector when not using a shared Executor | Not the HTTP connection count or JDBC connection count |
| `minSpareThreads` | Target minimum spare threads per implementation | Not forced busy threads |
| `maxConnections` | Cap on concurrent Connector connections per protocol implementation | Does not mean each socket occupies a worker thread continuously |
| `acceptCount` | Socket-level accept queue size when limits are reached, influenced by the OS | Not a queue of JDBC requests |
| `connectionTimeout` | Timeout waiting for request/connection data on the HTTP Connector per version and protocol | Not the total SQL deadline or Servlet processing time |

With NIO, many idle keep-alive connections can stay open without holding a dedicated worker thread the entire time. Therefore, never compare `maxConnections=8192` directly against `maxThreads=200` or conclude 8,192 SQL transactions can run concurrently.

HTTP/2 can also multiplex multiple streams over a single TCP connection; connection count metrics alone do not reflect concurrent logical requests.

## 4. Shared Executor changes the scope of the thread pool

Tomcat can declare an `Executor` inside `Service` and assign it to one or more Connectors:

~~~xml
<Service name="Catalina">
    <Executor
        name="sharedRequestPool"
        namePrefix="http-worker-"
        maxThreads="240"
        minSpareThreads="20" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="sharedRequestPool"
        connectionTimeout="20000" />

    <Connector
        port="8081"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="sharedRequestPool"
        connectionTimeout="20000" />

    <!-- Engine configured here -->
</Service>
~~~

In this setup, Connectors referencing the same `Executor` share worker resources. Per-Connector thread pool attributes like `maxThreads` may no longer govern the effective limit because the Executor manages them.

Consequence: an endpoint backed by a congested DB connection pool can consume threads from the **shared Executor**, impacting requests arriving on other applications or Connectors.

When running multiple Connectors, never assume thread limits are independent per Connector before checking `executor` references. Confirm how many and which Executors the instance actually uses.

## 5. JDBC Connection Pool and the role of JNDI

A connection pool holds reusable JDBC connections. Applications request connections through the standard `javax.sql.DataSource` interface; the implementation handles opening, queuing, validating, reclaiming, and closing physical connections.

When using **JNDI** on Tomcat, an application typically looks up:

~~~text
java:comp/env/jdbc/OrdersDB
~~~

Components:

- `java:comp/env`: component/web application naming environment.
- `jdbc/OrdersDB`: logical resource name agreed upon by the application and Tomcat.
- `javax.sql.DataSource`: Java SE JDBC interface, **still in the javax.sql namespace** even when the app uses `jakarta.servlet`.
- Pool factory: Tomcat DBCP2, Tomcat JDBC Pool, or another properly deployed and configured implementation.

**JNDI does not equal connection pool.** JNDI is a mechanism for looking up resources by name. A DataSource Resource can use a pool, while another JNDI entry might be a mail session, an environment value, or a non-database resource.

## 6. Distinguish the pool type before tuning parameters

Tomcat can use different implementations depending on installation and configuration:

| Implementation | Config style example | Typical connection limit | Wait timeout |
|---|---|---|---|
| Tomcat DBCP2 | `org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory` | `maxTotal` | `maxWaitMillis` or version-specific equivalent |
| Tomcat JDBC Pool | `org.apache.tomcat.jdbc.pool.DataSourceFactory` | `maxActive` | `maxWait` |
| Framework-managed HikariCP | `HikariDataSource` and framework config | `maximumPoolSize` | `connectionTimeout` |
| Other pool | Per library | Per implementation | Per implementation |

Do not copy `maxActive` from Tomcat JDBC Pool into a DBCP2 Resource expecting it to work, and do not assume `maxTotal` is a universal property across all DataSources.

In the lab steps later, we use **Tomcat DBCP2** as the example. Exact settings must be verified against your actual Tomcat version, JDBC driver, and pool.

## 7. Example Context Resource creating a JDBC pool via JNDI

Suppose `orders.war` needs to access PostgreSQL. Inside the appropriate Tomcat Context descriptor:

~~~xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders"
        username="orders_app"
        password="EXAMPLE_ONLY_USE_SECRET_MANAGEMENT"
        maxTotal="30"
        maxIdle="10"
        minIdle="5"
        maxWaitMillis="3000"
        testOnBorrow="true"
        validationQuery="SELECT 1" />
</Context>
~~~

**This is a learning example, not a complete production configuration.** The `password` value is only a placeholder, not a real password, and will not connect without supplying a valid secret through a supported secret-management mechanism. Never commit database credentials into WARs, Git, or public Context descriptors.

Meaning of key parameters:

- `maxTotal=30`: up to 30 connections managed by the pool per implementation limits.
- `maxIdle=10`: maximum idle connections retained in the pool per policy.
- `minIdle=5`: minimum idle level the pool strives to maintain per implementation behavior.
- `maxWaitMillis=3000`: wait limit to borrow a connection when the pool is full; exceeding it can throw SQLException.
- `testOnBorrow=true` with `validationQuery`: validates borrowed connections before use, with validation overhead that should be measured.

**Do not set `maxTotal=200` simply because the Connector has `maxThreads=200`.** Connection counts should reflect database capacity and connection hold times, not just the worker thread ceiling.

### Context descriptor placement

Use a Context XML suited to your deployment method, such as a dedicated configuration under `conf/Catalina/localhost/`. Do not guess the Context path or add a descriptor that conflicts with an auto-deployed WAR.

If using `GlobalNamingResources` with `ResourceLink` to supply a DataSource to the application, verify whether the resource is actually shared under that setup; never assume Contexts sharing the name `jdbc/OrdersDB` automatically share one pool.

The JDBC driver must exist on a classpath accessible to the pool factory. For container-managed resources, normally ensure the driver JAR resides in the appropriate Tomcat lib location, not solely in a place invisible to the pool's classloader.

## 8. Declaring resource-ref in web.xml

The application can declare its DataSource dependency:

~~~xml
<resource-ref>
    <description>Primary orders database</description>
    <res-ref-name>jdbc/OrdersDB</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
~~~

This XML snippet sits inside `web-app` in `WEB-INF/web.xml`, matching the Servlet namespace/schema of your application version.

`res-auth=Container` indicates the container manages resource authentication under the JNDI contract; **it does not replace HTTP user authentication/authorization**. When multiple HTTP users share a single DataSource, they may hit the database using the same DB account. The application must still verify permissions per user/tenant and apply least database privileges to that account.

Never confuse the JNDI path `jdbc/OrdersDB` with the JDBC URL `jdbc:postgresql://...`. One is a logical resource name; the other is the physical database address.

## 9. Java code that borrows and returns connections properly

Minimal Servlet example using a JNDI DataSource. Note on Tomcat 10.1: the Servlet API uses `jakarta.servlet`, while standard JNDI/JDBC still uses `javax.naming` and `javax.sql`.

~~~java
package com.example.web;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;

import java.io.IOException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

@WebServlet("/internal/db-ping")
public class DbPingServlet extends HttpServlet {

    private DataSource dataSource;

    @Override
    public void init() throws ServletException {
        try {
            dataSource = (DataSource) new InitialContext()
                .lookup("java:comp/env/jdbc/OrdersDB");
        } catch (NamingException e) {
            throw new ServletException("DataSource not available", e);
        }
    }

    @Override
    protected void doGet(HttpServletRequest req,
                         HttpServletResponse resp)
            throws IOException {
        long begin = System.nanoTime();
        long borrowedAt;
        boolean healthy;

        try (Connection conn = dataSource.getConnection()) {
            borrowedAt = System.nanoTime();
            try (PreparedStatement ps =
                     conn.prepareStatement("SELECT 1");
                 ResultSet rs = ps.executeQuery()) {
                healthy = rs.next();
            }
            long finishedDb = System.nanoTime();
            getServletContext().log(
                "db_borrow_ms=" + (borrowedAt - begin) / 1_000_000
                + ", db_hold_ms="
                + (finishedDb - borrowedAt) / 1_000_000
            );
        } catch (SQLException e) {
            getServletContext().log("Database operation failed", e);
            resp.sendError(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            return;
        }

        resp.setContentType("text/plain;charset=UTF-8");
        resp.getWriter().println(healthy ? "OK" : "UNAVAILABLE");
    }
}
~~~

This is **code illustrating the DataSource-pool relationship**, not a health endpoint to expose publicly. DB-probing endpoints must be restricted to the monitoring network and not polled aggressively across hundreds of instances. This lab example also omits internal endpoint authorization.

`try-with-resources` guarantees `Connection.close()` runs even if SQL throws an exception. With pooled connections, `close()` normally **returns the logical connection to the pool** rather than always closing the physical TCP connection to the database.

Return the connection as early as possible—before rendering a large response, calling another HTTP service, or waiting for the client to read bytes.

## 10. Borrow–use–return connection lifecycle

~~~mermaid
sequenceDiagram
    participant W as Tomcat worker thread
    participant P as JDBC pool
    participant D as Database
    W->>P: getConnection()
    alt Idle connection available
        P-->>W: Lend logical Connection
    else Pool below maxTotal and can open
        P->>D: Open physical connection
        D-->>P: New connection
        P-->>W: Lend connection
    else Pool exhausted
        Note over W,P: Worker waits up to maxWaitMillis
        P-->>W: Returned connection or SQLException
    end
    W->>D: PreparedStatement / query
    D-->>W: ResultSet
    W->>P: Connection.close()
    Note over P: Return to pool if valid
    W-->>W: Continue response processing
~~~

Key rule:

**Connection hold time** is the span from a successful borrow until close/return. If an application borrows a connection at request start, waits 500 ms for an external service, and then runs 20 ms of SQL, the pool slot is occupied for ~520 ms (plus overhead) instead of only the time actually spent on the database.

This slashes pool turnover rate even when SQL queries themselves are fast.

## 11. How does pool exhaustion affect the thread pool?

Suppose:

~~~text
Tomcat maxThreads = 200
JDBC maxTotal     = 30

150 concurrent requests all need JDBC.
  30 requests hold connections.
  120 remaining requests try to borrow connections.
~~~

If the pool is at full capacity and all connections are busy, remaining requests **wait** inside `DataSource.getConnection()` until a connection returns or times out. In the synchronous Servlet model, waiting requests keep holding their worker threads.

Cascading consequences:

1. Pool saturates; connection borrow wait times rise.
2. Response latency climbs before any SQL even executes.
3. Many Tomcat worker threads transition to waiting state.
4. When new requests arrive, fewer free threads remain to serve them.
5. Proxies and clients may time out and send retries, adding load.
6. Some requests receive SQLExceptions from maxWait; the app may return 503 if handled cleanly.

**JDBC pool exhaustion does not automatically mean the database is overloaded.** It could stem from slow SQL, long-held transactions, connection leaks, or an undersized pool. Measure JDBC pool, Tomcat worker threads, and database together before raising limits.

## 12. There is no fixed maxThreads : maxTotal ratio

A common mistake is configuring:

~~~text
maxThreads = 200
maxTotal   = 200
~~~

merely assuming every thread needs a connection. This can open far too many database connections, raising memory/process overhead, lock contention, query concurrency, and scheduling overhead inside the database.

Conversely, setting:

~~~text
maxThreads = 300
maxTotal   = 5
~~~

can make sense for a mostly cached app where very few requests touch the DB, yet causes heavy queuing if every request queries the database.

The right ratio depends on:

- Fraction of requests actually touching the database.
- Connection **hold time**, not just individual SQL duration.
- Concurrent requests and arrival rate.
- Number of DataSources, Tomcat instances, and background jobs sharing the DB.
- Database max connections, CPU, I/O, locks, and transaction capacity.
- Gap between average load, p95, and bursts.
- Latency targets, timeouts, and load-shedding policies.

Choose values through realistic load testing rather than applying a universal "golden ratio".

## 13. Estimating connection concurrency with Little's Law

A useful approximation under relatively steady load:

\[
L \approx \lambda \times W
\]

Where:

- `L`: average **borrowed** connections.
- `lambda`: connection borrows per second (not necessarily equal to HTTP requests/second).
- `W`: average seconds each borrow holds the connection.

For example, an app completes around 120 DB visits per second, holding a connection for 0.15 seconds on average:

~~~text
Average borrowed connections
    ~= 120 borrows/s x 0.15 s/borrow
    ~= 18 connections
~~~

A pool with `maxTotal=30` can be a reasonable starting point to test, giving headroom for fluctuations. Still, this is an **average estimate**, guaranteeing neither p99 latency nor burst resilience.

If each request borrows two connections sequentially, `lambda` for the pool is nearly double the HTTP request rate. If a single request holds two connections concurrently from different pools, budget each pool separately and watch for cross-resource deadlock risks.

### Theoretical throughput ceiling from connection hold time

With 30 connections and a 0.20-second average hold time, a rough ceiling based on connection occupancy is:

~~~text
30 / 0.20 = ~150 connection holds per second
~~~

This is **no guarantee** the application sustains 150 requests/second; it ignores SQL CPU, locks, I/O, non-DB requests, contention, and overhead. When database latency rises, per-connection throughput drops sharply even though `maxTotal` stayed unchanged.

## 14. Connection budgets must span the entire cluster

A single Tomcat instance is only part of the system. The database has a global connection limit serving multiple consumers:

~~~text
Database connection budget
  ├─ Tomcat A: OrdersDB pool max 30
  ├─ Tomcat B: OrdersDB pool max 30
  ├─ Tomcat C: OrdersDB pool max 30
  ├─ Background workers / scheduler
  ├─ Migration / reporting
  └─ Admin / monitoring / reserved headroom
~~~

Example:

~~~text
Database maximum allowed                 = 120 connections
Reserve for background, admin, headroom  = 20 connections
Remaining budget for Tomcat web nodes    = 100 connections
3 nodes x maxTotal 30                    = 90 connections
Remaining slack within budget            = 10 connections
~~~

These figures are planning examples; real systems must account for other apps, replicas, bursts, secondary JPA/pool connections, and per-account database limits. Never take `max_connections`, subtract a handful, and let pools consume the rest. Databases often saturate CPU/I/O **well before** reaching max connections.

If autoscaling expands from 3 to 6 nodes while each keeps `maxTotal=30`, theoretical max jumps from 90 to 180 connections from node count alone. Budget for maximum scale, or introduce a suitable database proxy/pooler (such as PgBouncer where supported) with clear transaction/session semantics.

## 15. Why raising maxThreads can make failures worse

Suppose synchronous requests depend on the DB and the pool is already saturated. Increasing `maxThreads` from 200 to 400 lets more requests wait on connections simultaneously **without increasing** database throughput.

Likely side effects:

- Higher thread stack memory and thread scheduling overhead.
- Larger queues/waiters, inflating tail latency (p95/p99).
- More requests expiring at proxies/clients before completing.
- Retry storms as clients assume requests failed.
- Extra lock or DB connection pressure if `maxTotal` is also raised recklessly.
- Non-DB endpoints also suffer if they share the same Executor.

Conversely, too few worker threads can leave CPU and the database underutilized. The answer is not always shrinking threads, but setting **evidence-based limits**, trimming connection hold times, and controlling ingress load.

## 16. Timeouts sit at different layers

| Timeout | Location | Effect on expiration |
|---|---|---|
| HTTP Connector `connectionTimeout` | Tomcat Connector | Timeout waiting for connection/request data per protocol; not total SQL deadline |
| JDBC pool `maxWaitMillis` | DBCP2 DataSource | Maximum wait to borrow a connection; can throw SQLException |
| JDBC driver connect timeout | Driver/transport | Time to connect to DB; property name depends on driver |
| JDBC socket/read timeout | Driver/transport | Waiting on DB network I/O; not the same as query timeout |
| JDBC `Statement.setQueryTimeout(...)` | Statement/driver | Requests SQL execution limit if supported by driver |
| Transaction timeout | Transaction manager/framework | Caps transaction duration per transaction manager policy |
| Proxy upstream read timeout | Nginx/LB | Waiting for response/upstream bytes from Tomcat |
| Client request deadline | Browser/API client | Client gives up even while server keeps processing |
| DB server statement/lock timeout | Database | Caps query runtime / lock wait inside the DB |

Never flatten everything into a single 30-second timeout. Example of an incoherent order:

~~~text
Client timeout         = 2 seconds
JDBC pool maxWait      = 10 seconds
DB query timeout       = 60 seconds
Proxy read timeout     = 5 seconds
~~~

The client gives up before the worker even acquires a connection. Raising proxy timeouts does not cure connection leaks or unindexed SQL.

When setting deadlines, account for pool wait + SQL + app processing and establish sensible retry/cancellation behavior. In practice, some drivers/transactions do not abort immediately when the HTTP client disconnects; verify how statement/transaction cancellation behaves in your stack.

## 17. Long transactions are a common cause of pool exhaustion

Bad pattern:

~~~text
begin transaction
borrow JDBC Connection
SELECT / UPDATE order
call external payment API: wait 3 seconds
send notification: wait 1 second
commit
close connection
~~~

Connections and database locks stay held across network calls. With 30 concurrent requests doing this, a 30-connection pool has practically zero capacity left for other traffic.

Better design:

1. Borrow the connection **only when database work starts**.
2. Keep SQL/transactions concise.
3. Commit/rollback and return the connection.
4. Perform non-database work via suitable mechanisms.
5. When DB-to-messaging consistency is required, use a transactional outbox or workflow state machine instead of spanning transactions across network calls.

Never split transactions arbitrarily if business invariants demand atomicity. Instead, design explicit states, retries, idempotency, and compensation rather than hoping to hold connections forever.

## 18. Connection leaks and closing connections

A **connection leak** happens when the application borrows a connection and never returns it to the pool—for instance, an exception skips `close()` due to a missing `finally`, or code caches a Connection in a session/map.

Pattern to avoid:

~~~java
Connection conn = dataSource.getConnection();
PreparedStatement ps = conn.prepareStatement("SELECT 1");
// If executeQuery() throws, conn may never be closed.
ps.executeQuery();
~~~

Proper pattern:

~~~java
try (Connection conn = dataSource.getConnection();
     PreparedStatement ps = conn.prepareStatement("SELECT 1");
     ResultSet rs = ps.executeQuery()) {
    if (rs.next()) {
        // Process data.
    }
}
~~~

Close `ResultSet`, `PreparedStatement`, and `Connection` when finished. If manual transactions are enabled (`setAutoCommit(false)`), explicitly commit or roll back before returning the connection. Returning a connection with an open transaction forces pool/driver cleanup, risking errors or prolonged borrow times.

Never keep a `Connection` in `HttpSession`, static fields, mutable singletons, or share it across threads. A pool-lent `Connection` has a lifecycle tied to one unit of work.

### Detecting overly long-held connections

DBCP2 and other pools have configurable abandoned/leak tracking. Use them for **investigation**, never enabling aggressive auto-closing in production when legitimate long transactions exist. Reclaiming prematurely can kill healthy in-flight work.

Best practice is measuring **borrow duration**, request traces, DB transaction age, and thread stacks before diagnosing a leak.

## 19. Pool exhaustion is not always a leak

When `numActive = maxTotal` and `numIdle = 0`, at least four possibilities exist:

| Situation | Indicative signs | Remediation |
|---|---|---|
| Slow SQL | DB query latency rises, slow queries/locks increase | Query plans, indexes, locks, I/O |
| Transactions holding connections too long | High pool active while active DB SQL count is low | Audit transaction boundaries and external calls inside transactions |
| Connection leak | Active rises and never drops after traffic stops; threads hold no active queries | Audit close paths, profiler/leak detection |
| Pool too small for valid load | DB still has headroom, borrow waits rise with traffic | Increase cautiously after testing within DB budget and optimizing hold times |

Another case: database connections fail to open due to wrong credentials/TLS/network. The pool may show **zero available connections**, yet raising `maxTotal` or worker threads will not fix it.

Correlate pool and database logs together rather than diagnosing from a single metric.

## 20. Async Servlets and virtual threads do not make JDBC pools infinite

Async Servlets can free the HTTP worker thread while waiting on other work. Yet if that work runs blocking JDBC:

~~~text
Servlet request -> start async
    |
    v
Another executor -> DataSource.getConnection()
    |
    v
Wait on JDBC pool or execute SQL
~~~

then **a thread/task** in that executor still blocks waiting for the connection or DB response. Async saves the initial HTTP worker thread, yet **does not** increase total connections or make a blocking JDBC driver non-blocking.

Some Tomcat and JDK versions support **virtual-thread** executors. Virtual threads lower the memory cost of blocking threads, yet JDBC connection counts, database limits, lock contention, and timeouts **remain finite**. Never switch to virtual threads and assume unlimited concurrent SQL works.

To scale heavy DB access, consider caching, batching, queues, read replicas, query tuning, or appropriate data access patterns—not just changing thread types.

## 21. Multiple DataSources and shared resources

An application may use:

~~~text
jdbc/OrdersPrimary  -> pool maxTotal 30
jdbc/OrdersReadOnly -> pool maxTotal 20
jdbc/AuditDB        -> pool maxTotal 10
~~~

Independent pools enforce separate limits, yet they can all point to **one database server/cluster**. Total capacity planning must sum the connections that actually hit the database.

For example, a request reading an order and writing an audit log might borrow from two pools. Holding the Primary connection while waiting on the Audit pool can cause **cross-resource waiting** under load. If two transaction flows borrow pools in opposite orders, application-level deadlock risk also arises.

Solutions:

- Avoid holding multiple connections concurrently when unnecessary.
- Enforce a consistent pool acquisition order whenever multiple pools are needed simultaneously.
- Set explicit timeouts and failure handling.
- Keep transactions small; never hold connections across network calls or queue waits.
- Measure per DataSource, not merely total process JDBC connections.

A shared Tomcat Executor can serve multiple applications without **automatically sharing JDBC pools** across them; pool sharing depends on Resource/ResourceLink and explicit configuration.

## 22. Physical database connections and pool reuse

When a request calls `getConnection()`, the DataSource does not necessarily open a new TCP connection:

1. If an idle physical connection exists, return a logical handle.
2. If below the cap and expansion is permitted, open a new connection.
3. If all connections are busy, wait until one returns.
4. If the wait expires, throw an exception.
5. If a connection is broken or expired, validate and replace it.

Returning via `Connection.close()` normally allows physical connection reuse, avoiding repeated TCP, TLS, DB auth, and session setup handshakes.

However, keeping too many idle connections also consumes database resources. Balance `minIdle` and `initialSize` against workload and autoscaled instance counts.

Validation like `testOnBorrow` catches dead connections, though running `SELECT 1` before every borrow adds a round trip. Some pools support validation skip intervals or keepalives/background checks; choose per implementation and measure in practice.

## 23. Three-tier monitoring: Tomcat, DataSource, and database

### Tomcat requests/Executor

Monitor:

- Current threads busy and total/current thread counts.
- Request count, throughput, p50/p95/p99 latency.
- HTTP 5xx, timeouts, client aborts, connection resets.
- Which Connector/Executor actually serves the requests.
- Thread dumps when many workers stall on `getConnection()`.

### Connection pool

Monitor:

- Active/borrowed connections, idle connections, pool max.
- Borrow wait time and waiter counts if supported by the pool.
- Borrow timeouts/failures.
- Connection hold duration.
- Connection creation/destruction/validation failures.
- Leak/abandoned warnings and pool shutdown errors.

With Tomcat DBCP2, various metrics can be exposed via JMX or monitoring APIs when enabled. MBean/attribute names vary across versions, factories, and setups; never hardcode an ObjectName without verifying it.

### Database

Monitor:

- Active/idle database sessions and connection limits.
- Query execution time, lock waits, deadlocks.
- CPU, memory, I/O, buffer cache, disk latency.
- Slow queries, long-running transactions, blocked sessions.
- Connection/authentication errors and transaction rollbacks.
- Replication lag if using read replicas.

**Place all three tiers on a shared timeline.** For instance, pool active pinned at 30/30 alongside rising request latency and rising DB lock waits points to transaction contention; if the DB sits idle while pool active stays pinned, hunt for code leaks or external calls inside transactions.

## 24. Thread dumps reveal requests waiting on the pool

When Tomcat slows down, a thread dump often shows many workers inside connection pool call frames such as DataSource/borrowObject/getConnection.

Example JVM diagnostic command in authorized environments:

~~~bash
jcmd <JAVA_PID> Thread.print
~~~

This is an administrator command run on the target host/JVM, never exposed via an HTTP endpoint. Replace `<JAVA_PID>` with the real PID; requires proper JVM permissions and JDK tools if provided.

Never draw conclusions from a single thread dump. Compare multiple snapshots over time and correlate with pool active/idle/wait metrics, DB slow queries, and request traces.

Some runtimes show many threads in WAITING state that are not waiting on JDBC pools. Inspect stack traces and thread/executor names alongside the exact DataSource metrics.

## 25. Designing timeouts and overload behavior

When the pool is exhausted, requests need clear policies:

1. Wait at most a bounded time to borrow a connection.
2. If none is available, return an appropriate error (e.g., HTTP 503 when the DB is temporarily unavailable).
3. Record borrow-error metrics without exposing secrets or raw SQL.
4. Curb concurrent retries; apply backoff/jitter and idempotency for writes.
5. If queuing, use bounded queue sizes and bounded wait lifetimes.
6. When the database is overloaded, consider admission control/circuit breakers instead of letting every request queue indefinitely.

### Retries can worsen congestion

For example, every client retrying immediately on 503 while the pool is saturated spikes the arrival rate. If a POST already committed before the response reached the client, blind retries also create duplicate orders.

For write operations, use idempotency keys and status-check endpoints. For borrow errors, distinguish transient timeouts from permanent config mistakes like bad credentials or unreachable DB endpoints—never retry permanent misconfigurations indefinitely.

## 26. Pool sizing during rolling deployments and autoscaling

During new deployments, **old and new nodes can run concurrently**:

~~~text
Before rollout:
    3 nodes x 30 connections = 90

During rollout adding 1 canary node:
    4 nodes x 30 connections = 120
~~~

If the web-tier budget is 100 connections, the canary rollout risks breaching the budget even though steady-state 90 looks fine.

Capacity planning must account for:

- Peak node count during rolling updates (surge capacity).
- Pool initialization/warm-up behavior of new nodes.
- Scheduled jobs potentially running simultaneously on old and new versions.
- Number of DataSources per node targeting the same database.
- Headroom for admin, migrations, reporting, and incidents.
- How quickly old connections drain and close during shutdown.

A pool is bound to the Context/instance lifecycle. On redeploy, the application must **return all borrowed connections**, stop background jobs, and let the pool close/clean up properly. Never pin an old classloader's DataSource or Connection inside an unmanaged background thread.

## 27. JNDI DataSource vs. framework-managed pool?

Two common patterns exist:

**Container-managed via JNDI:** Tomcat creates the DataSource in Context and the application looks up `java:comp/env/jdbc/OrdersDB`. Pool settings live in Tomcat.

**Application-managed:** a framework like Spring Boot creates a HikariCP DataSource from application config. Tomcat still runs the request thread pool while the framework manages the connection pool.

Avoid accidentally creating **two pools** pointing to the same database because one part of the codebase uses JNDI while another falls back to the framework's default DataSource. That inflates real connections and distorts monitoring.

Choose one primary model and verify:

- Which Bean/DataSource is actually injected into services/DAOs.
- How many pool objects and physical connections appear at the database.
- Whether pool settings live in Tomcat Context or framework config.
- How the pool shuts down on Context stop and reopens after redeploy.
- Credential rotation and JDBC driver network/TLS behavior.

Even with a JNDI DataSource, frameworks can still manage transactions and access that DataSource via proper wiring; "container-managed resource" does not mean Tomcat manages every transaction itself.

## 28. Staging verification lab

**Context:** Tomcat 10.1, Java 17, PostgreSQL in a test environment; `/orders` app has a JDBC endpoint. Goal: observe how the thread pool behaves when the connection pool is small.

### Step A — configure two pools

Create a test Connector:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="40"
    minSpareThreads="10"
    connectionTimeout="20000" />
~~~

Create a DBCP2 JNDI DataSource:

~~~xml
<Resource
    name="jdbc/OrdersDB"
    auth="Container"
    type="javax.sql.DataSource"
    factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
    driverClassName="org.postgresql.Driver"
    url="jdbc:postgresql://db.internal:5432/orders"
    username="orders_app"
    password="EXAMPLE_ONLY_USE_SECRET_MANAGEMENT"
    maxTotal="5"
    maxWaitMillis="2000"
    maxIdle="5"
    minIdle="1" />
~~~

Both blocks must go into their **matching XML locations**: Connector inside `Service` in `server.xml`, Resource inside the approved Context descriptor. Password is a placeholder, not literal; Tomcat must be able to load the JDBC driver.

### Step B — observe synchronous requests

1. Deploy an endpoint running simple SQL via JNDI and returning connections with try-with-resources.
2. Issue single requests; log borrow time and hold time.
3. Use a staging-only load tool to ramp concurrent requests from 1 → 5 → 10 → 30.
4. Read pool active/idle metrics, Connector busy threads, and p95/p99 latency.
5. Watch when `numActive` hits 5: subsequent requests wait to borrow or time out depending on hold times.
6. Verify the app handles SQL/pool timeouts cleanly without leaking stack traces to clients.
7. Once load stops, active connections drop back to 0 and idle settles per pool settings.
8. Raise `maxTotal` incrementally **only if** the DB has headroom and pool waits are truly the bottleneck; measure results.
9. Trim hold time by removing network waits or unneeded logic inside transactions.
10. Inspect thread dumps and database query stats to separate pool waits from slow queries.

### Step C — controlled load test

If the environment has k6 and an internal lab endpoint, for example:

~~~javascript
import http from "k6/http";

export const options = {
    vus: 20,
    duration: "60s"
};

export default function () {
    http.get("https://staging.example.test/orders/internal/db-ping");
}
~~~

Run only against a protected staging endpoint with test data after confirming the tool is installed. Never use this script to stress production or a shared database without load-testing permission.

Record CPU/DB I/O alongside Tomcat/pool metrics before and after; never judge from a single requests/second number.

## 29. Common troubleshooting guide

| Symptom | Possible cause | Priority check |
|---|---|---|
| `CannotGetJdbcConnectionException` or SQLException under load | Pool exhausted or DB cannot open connections | Active/idle/wait, pool max, DB availability |
| HTTP latency climbs while Tomcat CPU stays low | Workers blocked on pool or DB I/O | Thread dumps, borrow wait, DB queries/locks |
| Raising maxThreads does not increase throughput | Database/pool is the bottleneck | Pool active, DB saturation, hold duration |
| Raising maxTotal makes the DB slower | Too many concurrent queries; lock/CPU/I/O contention | Database monitoring, revert change if needed |
| Pool active stays high after load stops | Leak or task/transaction holding connections | Try-with-resources, code paths, abandoned detection |
| Pool mostly idle yet many Tomcat requests wait | Thread/Executor or another dependency is the bottleneck | Busy threads, stack traces, other queues |
| Too many DB connections despite small per-node pools | Many nodes, multiple DataSources, rolling surge, or duplicate pools | Instance inventory, DB sessions per app |
| JNDI lookup `NameNotFoundException` | Wrong JNDI name, Context Resource not deployed | `java:comp/env`, Resource, resource-ref |
| JDBC driver `ClassNotFoundException` | Driver missing from container classpath | Tomcat libs, driver version, startup logs |
| `Invalid password` or SSL connection error | Wrong DB credentials/TLS | Secret rotation, JDBC URL, CA trust, network |
| Requests return 503 after a few seconds | `maxWaitMillis` timed out and app maps error to 503 | Pool metrics, borrow wait, retry policy |
| 502/504 from reverse proxy | Proxy timed out waiting on slow DB-backed request | Proxy timeout vs. JDBC pool/DB timeout |
| New connections fail after deployment | Driver/DB error or invalid pool config | Startup logs, pool JMX, DB connectivity |
| Queries sometimes fast, sometimes very slow | Lock contention, GC, I/O, or pool queuing | Trace splitting pool wait / SQL exec / response |
| Unclear which pool is in use | App-managed Hikari and JNDI pool coexist | Bean wiring, Resource definitions, DB session labels |

Never try fixing every problem by raising `maxTotal` or `maxThreads`. Identify whether **requests are waiting on threads, waiting on connections, waiting on the database, or waiting on another system**.

## 30. Security and DataSource permissions

A pool is a performance mechanism, not a business authorization boundary. When requests share a database account, the application must verify user/tenant permissions before accessing data.

Requirements:

- Use least-privilege DB accounts and separate read/write accounts if architecture calls for it.
- Never store passwords/secrets in source code, WARs, logs, or repositories.
- Use secret injection/PropertySource mechanisms supported by Tomcat and the environment; **never assume XML interpolates environment variables automatically**.
- Restrict network access from Tomcat to the database via firewalls/security groups.
- Evaluate TLS between Tomcat and the database, verifying CA/hostname per JDBC driver.
- Never return JDBC stack traces, SQL containing sensitive data, or credentials in HTTP responses.
- Avoid logging connection URLs if they embed secrets.
- If using remote JMX for pool metrics, protect JMX via network/identity policies; MBeans can expose sensitive operations.
- Never store a `Connection` in `HttpSession` or pass it across requests/users.

`auth=Container` on a JNDI Resource does not mean the database knows individual HTTP user identities; application authorization and database privileges are separate layers.

## 31. Production operations checklist

- [ ] Confirmed whether Connectors use dedicated worker threads or a shared `Executor`.
- [ ] Understood the differences between `maxThreads`, `maxConnections`, and `acceptCount`.
- [ ] Inventoried every DataSource and pool type: DBCP2, Tomcat JDBC Pool, HikariCP, or other.
- [ ] Configured exact pool parameter names without mixing `maxTotal` and `maxActive`.
- [ ] JNDI Resource names match, driver classpath is right, credentials are protected.
- [ ] Every code path uses `try-with-resources` or equivalent cleanup to return connections.
- [ ] Never hold connections across network calls, streaming responses, or long waits unnecessarily.
- [ ] Clear design for transaction boundaries, commit/rollback, and timeouts.
- [ ] Connection pool max budgeted across **all nodes and all DataSources**, including rollout surges.
- [ ] Database has sufficient connection budget and CPU/I/O headroom, not just max_connections.
- [ ] Metrics cover busy threads, borrow wait, active/idle connections, JDBC errors, and DB slow queries.
- [ ] Alerts exist for pool saturation, leaks, DB unavailability, and rising tail latency.
- [ ] Proxy, client, JDBC pool, query, and transaction timeouts do not conflict dangerously.
- [ ] Client retries use backoff/idempotency to prevent retry storms.
- [ ] Distinguished blocking JDBC from Async Servlets or virtual-thread executors.
- [ ] Real load measured in staging before modifying `maxThreads`/`maxTotal`.
- [ ] Ability to roll back pool/thread parameters if DB load worsens.
- [ ] Pools close and connections release cleanly during reload/redeploy/shutdown.
- [ ] DB ping endpoints or sensitive JMX ports are never exposed directly to the Internet.
- [ ] Runbooks clearly differentiate exhaustion from leaks, slow SQL, long transactions, or valid load.

**Conclusion:** Tomcat's thread pool governs concurrent request execution, while the JDBC connection pool governs how many units of work access the database concurrently through a DataSource. In synchronous Servlet requests, when `getConnection()` blocks, **the worker thread remains occupied**, letting database bottlenecks bubble up to the HTTP layer. Sound production design never blindly sets connection counts equal to thread counts; instead it measures connection hold time, caps load, budgets across the full cluster, returns resources promptly, and monitors Tomcat, pools, and the database together.
