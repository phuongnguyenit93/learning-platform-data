# Detecting Unreturned Connections

In Apache Tomcat, Java applications commonly access databases using a container-provided **JNDI DataSource**. The DataSource uses a **JDBC connection pool** to reuse physical connections. Each HTTP request, scheduler, or background task borrows a Connection, runs SQL, and then calls **Connection.close()** to return the connection to the pool.

If a code path fails to return a connection after use, that connection remains in the **borrowed/active** state. Repeating this drains the pool, causing subsequent requests to stall on **getConnection()**, time out, or fail. This phenomenon is a **connection leak**; it differs from the database seeing valid physical connections sitting idle inside the pool for reuse.

This lesson belongs to the **JNDI and Resources** chapter of the module on operating **Apache Tomcat as a servlet container**. The goal is to recognize signs of pool exhaustion; separate leaks from slow SQL, long transactions, and undersized pools; collect metrics, stack traces, JMX, and DB diagnostics; understand the two common pools **Tomcat DBCP 2** and **Tomcat JDBC Pool**; fix JDBC code; and verify after deployment.

## 1. Lifecycle of a JDBC connection borrowed from a pool

~~~mermaid
flowchart LR
    Req["Servlet / Repository / Job"]
    DS["JNDI DataSource"]
    Pool["Connection Pool"]
    Conn["Physical JDBC connections"]
    DB[("Database")]

    Req -->|"getConnection()"| DS
    DS -->|"borrow"| Pool
    Pool <--> Conn
    Conn <--> DB
    Req -->|"close(): return"| Pool
~~~

A normal connection usage cycle:

1. Tomcat initializes the JNDI Resource containing JDBC pool configuration.
2. Application code looks up or is injected with a **javax.sql.DataSource**.
3. When SQL is needed, code calls **dataSource.getConnection()**.
4. The pool returns an **active** connection handle/wrapper.
5. The application executes queries, updates, or transactions.
6. The application closes ResultSet and Statement, followed by **connection.close()**.
7. The pool reclaims the handle, resets/returns the connection to the **idle** list if still reusable, or closes the physical connection per policy.

**Closing a pooled Connection does not necessarily close the database socket.** It typically signals to the pool that the application is done with it.

| Object | Role | Typical usage scope |
|---|---|---|
| javax.sql.DataSource | Connection provider, potentially backed by a pool | Lives for application/container lifetime |
| java.sql.Connection | Borrowed handle holding transaction state | Lives for one short unit of work |
| PreparedStatement | SQL command on a Connection | Lives within SQL execution scope |
| ResultSet | Result rows | Closed when reading finishes |
| Physical DB session | Underlying connection managed by the pool | Can span across many HTTP requests |

### 1.1. The javax.sql namespace remains valid on Tomcat 10+

**javax.sql.DataSource**, **javax.naming.InitialContext**, and **java.sql.Connection** are Java SE APIs. They keep their **javax.sql/javax.naming/java.sql** namespaces when an application upgrades from Tomcat 9 to Tomcat 10.1 or Tomcat 11.

The javax → jakarta changes affect Servlet, JSP, and corresponding Jakarta EE APIs; **there is no jakarta.sql.DataSource** replacing javax.sql.DataSource.

## 2. What is a connection leak?

A Connection is leaked when code **leaves it marked as borrowed in the pool even though the work that owned it has finished**.

Example pool with maxTotal 12:

~~~text
Time         Active   Idle   Waiting
00:00        2        6      0
00:05        5        3      0
00:10        9        1      0
00:15        12       0      3
00:20        12       0      9
~~~

If traffic, query duration, and background jobs have not grown significantly yet active climbs steadily and never drops after requests complete, suspect a leak.

### 2.1. Common causes

- Forgetting to call close().
- Returning early before the close() statement.
- SQLException or RuntimeException bypassing close().
- Storing a Connection in a Servlet field, static map, session, or ThreadLocal.
- Async tasks using a Connection without lifecycle management.
- Holding a transaction open while calling an external service.
- Returning a ResultSet/lazy stream to a caller without clear Connection ownership.
- Background jobs or scheduled tasks failing to release connections when canceled.
- Creating a DataSource/pool manually and failing to close it when the application undeploys.

**High active duration alone does not prove a leak**: legitimate long queries or transactions also hold Connections while active.

## 3. Distinguishing active, idle, and physical connections

| Measurement | Meaning |
|---|---|
| Active/borrowed | Connections issued to application code and not yet returned |
| Idle/available | Connections sitting in the pool ready for the next borrow |
| Pool size | Total connections managed by the pool as defined by its implementation |
| Max pool | Upper connection limit of the pool |
| Waiting/borrowers | Threads currently waiting to acquire a connection |
| Borrow latency | Time spent acquiring a Connection from the pool |
| Borrow timeouts/errors | Failed borrows due to timeout/error |
| DB session count | Physical connections seen by the DB, not necessarily equal to active |

Example:

~~~text
Tomcat pool: active=8, idle=4
Database: 12 sessions from user orders_app
~~~

Seeing 12 sessions on the DB makes complete sense because both the 8 borrowed and 4 idle connections may hold physical connections. On the DB, even a borrowed connection shows **idle** if no SQL is running at the exact moment of inspection.

### 3.1. Why looking at the database alone is insufficient

When a connection returns to the pool, the database may still see an open session awaiting the next query. Conversely, a connection leaked on the JVM side without running SQL appears idle on the database.

Therefore, knowing whether connections are returned requires reading **pool metrics** or application logic, not guessing solely from database session state.

## 4. Symptoms of pool exhaustion in Tomcat apps

Production signs:

- Database-backed read/write APIs slow down, time out, or return 500 errors.
- HTTP worker threads block inside DataSource.getConnection().
- Active stays pinned at pool max with idle near 0 for extended periods.
- Waiting threads and borrow wait times climb.
- Non-DB endpoints continue responding normally.
- Restarting Tomcat restores health briefly before the issue returns with traffic.
- One node in a cluster fails while others remain healthy.
- Certain batch jobs take unexpectedly long while other requests starve for connections.

Each symptom is only a **signal**. For instance, DB lock contention can stall valid queries so all connections legitimately remain active. Without comparing SQL/transaction latency, it is easy to misdiagnose contention as a leak.

## 5. JNDI Resource and DataSource in Tomcat

Example resource using **Tomcat DBCP 2** in a Context descriptor:

~~~xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal.example:5432/orders"
        username="orders_app"
        password="REPLACE_VIA_DEPLOYMENT_SECRET"
        initialSize="2"
        minIdle="2"
        maxIdle="8"
        maxTotal="12"
        maxWaitMillis="10000"
        testOnBorrow="true"
        validationQuery="SELECT 1" />
</Context>
~~~

**This is an educational example**, not a production configuration to use verbatim. Password is a placeholder; Tomcat does not automatically expand every environment-variable syntax without a configured property source/secret injection mechanism. Configure real secrets, pool sizes, and JDBC drivers for your actual environment.

Application lookup of DataSource:

~~~java
import javax.naming.InitialContext;
import javax.sql.DataSource;

DataSource ds = (DataSource)
    new InitialContext().lookup(
        "java:comp/env/jdbc/OrdersDB"
    );
~~~

Optional reference in WEB-INF/web.xml:

~~~xml
<resource-ref>
    <description>Orders JDBC pool</description>
    <res-ref-name>jdbc/OrdersDB</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
~~~

### 5.1. JNDI lookup is not borrowing a Connection

Looking up a DataSource does not mean a request borrowed a connection. **dataSource.getConnection()** is what checks out a handle from the pool.

You can cache or inject a long-lived DataSource, yet **never cache a Connection** in the same way.

### 5.2. Which classloader holds the JDBC driver?

A JNDI Resource is managed by Tomcat. The JDBC driver must be available in a classloader visible to the factory/pool; many deployments place the driver JAR in **$CATALINA_BASE/lib** or a configured common library location.

Never assume a driver in WEB-INF/lib is automatically visible to a container-managed pool; verify the classloader and docs for your exact Tomcat version.

## 6. Identify the pool factory before enabling leak detection

Tomcat commonly uses two pool families:

| Property | Tomcat DBCP 2 | Tomcat JDBC Pool |
|---|---|---|
| Factory | org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory | org.apache.tomcat.jdbc.pool.DataSourceFactory |
| Pool maximum | maxTotal | maxActive |
| Borrow wait time | maxWaitMillis | maxWait |
| Abandoned removal | removeAbandonedOnBorrow / removeAbandonedOnMaintenance | removeAbandoned |
| Abandoned threshold | removeAbandonedTimeout | removeAbandonedTimeout |
| Log on reclamation | logAbandoned | logAbandoned |
| Suspect detection without active removal | Metrics/tracing or version-supported tools | suspectTimeout when properly configured |
| Management | DBCP JMX/MBeans | Tomcat JDBC Pool JMX |

If factory is omitted, default behavior depends on the Tomcat Resource factory/version. **Never copy JDBC Pool's maxActive into DBCP expecting it to enforce maxTotal.**

### 6.1. Configuration units to remember

- DBCP 2 **maxWaitMillis**: milliseconds in versions supporting this attribute.
- Tomcat JDBC Pool **maxWait**: milliseconds.
- **timeBetweenEvictionRunsMillis**: milliseconds.
- **removeAbandonedTimeout**: seconds.
- Tomcat JDBC Pool **suspectTimeout**: seconds.

Always check the behavior of the **actual factory and version**, especially across Tomcat or pool library upgrades.

## 7. Establish a baseline with metrics

Before enabling any automatic reclamation, measure:

1. Per-minute average and peak active connections.
2. Average idle connections.
3. Active/max ratio.
4. Waiting threads or queued borrow requests.
5. Connection borrow duration (p50/p95/p99).
6. Borrow timeout counts.
7. SQL execution latency and transaction duration.
8. Request throughput by route.
9. Running background jobs.
10. Real connections used per Tomcat node.

~~~mermaid
flowchart LR
    A["Active / idle / waiters"]
    B["Request throughput"]
    C["SQL / transaction latency"]
    D["Borrow stack / request trace"]
    Root["Identify source of pool exhaustion"]

    A --> Root
    B --> Root
    C --> Root
    D --> Root
~~~

A slow leak typically causes **the active baseline to creep upward across traffic cycles**. A normal traffic spike pushes active up and then lets it drop once the workload finishes.

### 7.1. Do not alert just because active touches max for a few seconds

A pool can sit near max under high load while returning every Connection properly. Good alerts combine:

~~~text
sustained high active
AND idle near 0
AND rising borrow wait or timeouts occurring
~~~

For slow leaks, also watch whether active drops back down when request volume subsides.

## 8. DBCP 2: configuring abandoned connection detection

Tomcat DBCP 2 can evaluate whether connections are abandoned:

- **removeAbandonedOnBorrow**: checks during borrow when pool scarcity meets configured conditions.
- **removeAbandonedOnMaintenance**: checks during the maintenance/eviction cycle when enabled.
- **removeAbandonedTimeout**: elapsed threshold before considering a connection abandoned.
- **logAbandoned**: logs details, typically including the borrow stack trace, when abandoned handling triggers.

Example **for staging / controlled investigation only**:

~~~xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal.example:5432/orders"
        username="orders_app"
        password="REPLACE_VIA_DEPLOYMENT_SECRET"
        maxTotal="12"
        maxWaitMillis="10000"
        removeAbandonedOnBorrow="true"
        removeAbandonedOnMaintenance="true"
        removeAbandonedTimeout="180"
        logAbandoned="true"
        timeBetweenEvictionRunsMillis="30000" />
</Context>
~~~

**Important:** this setup can **reclaim/close borrowed connections**, not merely log them. Measure legitimate query/transaction durations before enabling in production.

### 8.1. Why doesn't removeAbandonedOnBorrow log continuously?

In many DBCP 2 versions, removeAbandonedOnBorrow triggers only under specific pool scarcity conditions; not every overdue connection is checked on every single borrow.

Therefore, seeing no logs immediately does not prove there is no leak. Understand the exact trigger conditions of your DBCP version.

### 8.2. Why does maintenance require timeBetweenEvictionRunsMillis?

To scan for abandoned connections via **removeAbandonedOnMaintenance**, a maintenance cycle must actually run. Without the evictor/maintenance timer enabled, the setting may not execute as expected.

### 8.3. Risk of falsely reclaiming valid connections

A 4-minute batch SQL job with a 180-second timeout can be flagged as abandoned depending on how the pool tracks last-used time. Closing a connection mid-transaction can cause:

- SQL failures.
- Transaction rollbacks or messy error handling.
- HTTP 500 responses.
- Retries that overload the DB.
- False-positive abandoned logs from healthy workloads.

**Abandoned removal is only a secondary safety net, never a substitute for fixing code and bounding transactions.**

## 9. Tomcat JDBC Pool: suspectTimeout and abandoned removal

To use **Tomcat JDBC Pool**, the Resource selects its factory:

~~~xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal.example:5432/orders"
        username="orders_app"
        password="REPLACE_VIA_DEPLOYMENT_SECRET"
        initialSize="2"
        minIdle="2"
        maxIdle="8"
        maxActive="12"
        maxWait="10000"
        jmxEnabled="true"
        suspectTimeout="120"
        timeBetweenEvictionRunsMillis="30000" />
</Context>
~~~

This pattern monitors **suspect connections** given an active pool/cleaner cycle, **without enabling removeAbandoned**.

### 9.1. Core differences

| Mechanism | Meaning |
|---|---|
| suspectTimeout | Detects/logs connections suspected of being held too long; does not reclaim by default |
| removeAbandoned | Permits closing connections considered abandoned |
| removeAbandonedTimeout | Threshold for abandoned removal |
| logAbandoned | Logs details/stacks related to abandoned handling |
| jmxEnabled | Exposes management info via JMX where supported |
| timeBetweenEvictionRunsMillis | Configured pool cleaner interval |

**Starting with passive observation rather than active reclamation** is usually safer for systems with long queries/transactions. Still, test that suspect logs and JMX listeners genuinely work in your version.

### 9.2. If automatic removal must be enabled

Example attributes for Tomcat JDBC Pool:

~~~xml
removeAbandoned="true"
removeAbandonedTimeout="240"
logAbandoned="true"
~~~

Do not treat these attributes as 1:1 equivalents of **DBCP 2's removeAbandonedOnBorrow/OnMaintenance**. Trigger conditions, intervals, and reclamation behavior differ.

Never set timeouts artificially low just to make logs show up sooner; that risks severing connections running valid transactions.

## 10. JMX/MBeans: observing the pool inside the JVM

Tomcat and its pools can expose metrics via **JMX**. Exact MBean/ObjectNames and attributes depend on the pool, Context, version, and config.

Values to look for:

- Active/borrowed connections.
- Idle/available connections.
- Pool size and limits.
- Waiters or wait count if supported.
- Borrow timeouts/errors.
- Pool-specific suspect/abandoned counters where available.

Procedure:

1. Identify the JNDI Resource and real factory.
2. Verify JMX is enabled on the pool.
3. Use an authorized JMX tool or exporter within the management network.
4. Browse existing MBeans rather than guessing ObjectNames from Internet examples.
5. Borrow/return a connection in staging and watch active/idle change.
6. Build dashboards segmented by **Tomcat node, Context, and pool name**.

### 10.1. Never expose remote JMX to the Internet

JMX/RMI can grant sensitive read or administrative control. Require authenticated/TLS connections or expose exporters solely on secured management networks.

JDBC dashboards have no need to read passwords or dump full connection strings containing credentials.

## 11. Abandoned logs: what does the stack trace tell you?

Simulated log:

~~~text
WARN abandoned JDBC connection
Resource: jdbc/OrdersDB
Borrow stack:
  com.example.orders.repository.OrderRepository.findOrders(OrderRepository.java:84)
  com.example.orders.service.OrderService.search(OrderService.java:122)
  com.example.orders.web.OrderServlet.doGet(OrderServlet.java:67)
~~~

This is **illustrative**, not a fixed log format.

Analysis steps:

1. Record the Tomcat node, pool, and timestamp.
2. Locate the code path calling **getConnection()**.
3. Trace all **return/throw/cancel/timeout** branches from that point.
4. Check whether ResultSet, PreparedStatement, and Connection always close.
5. Cross-check SQL latency, DB locks, and transaction durations.
6. Correlate with request IDs or job IDs if present.
7. Fix the root cause, write a regression test, and compare metrics before/after.

### 11.1. The borrow stack does not always pinpoint the leaking line

The stack shows where the connection was borrowed. The actual bug may sit in an upstream service holding the connection during a network call, or a downstream exception skipping close.

Understand **connection ownership** and **hold duration** rather than just staring at the line number of getConnection().

### 11.2. Diagnostic tracing also has overhead

Capturing stack traces on borrow increases CPU, memory, and log volume. Enable it only on the affected pool during an investigation window. Never record DB passwords, raw SQL containing PII, or tokens in logs.

## 12. Thread dumps when getConnection() stalls

A request waiting on the pool may appear as:

~~~text
http-nio-8080-exec-27 TIMED_WAITING
  at ...GenericObjectPool.borrowObject(...)
  at ...BasicDataSource.getConnection(...)
  at ...OrderRepository.findOrders(...)
  at ...OrderServlet.doGet(...)
~~~

Exact class/frame names vary by pool version.

**A thread waiting to borrow is rarely the leaker.** It is a request **blocked from getting a connection**—usually the victim once the pool has drained.

Look instead for:

- Threads executing slow queries.
- Jobs holding transactions open.
- Uncleaned async tasks.
- Borrow stacks of connections currently active.
- Pool metrics and DB wait events.

### 12.1. Limitations of thread dumps

A leaked connection may have been borrowed by an already-finished HTTP request whose thread returned to the worker pool. A current thread dump will not always capture the leaking request's stack.

That is why **borrow-time stack logging or application tracing** is an important complement.

## 13. Database diagnostics: helpful, yet no substitute for pool metrics

On PostgreSQL, an appropriately privileged query:

~~~sql
SELECT
    pid,
    usename,
    application_name,
    state,
    wait_event_type,
    wait_event,
    now() - backend_start AS connection_age,
    now() - state_change AS state_age
FROM pg_stat_activity
WHERE datname = 'orders'
ORDER BY state_change ASC;
~~~

Useful distinctions:

- **active**: a query is actively executing.
- **idle**: database session is awaiting commands.
- **idle in transaction**: a transaction remains open even though no query is currently running.
- **wait_event**: wait category such as lock or I/O depending on the database.

**Idle in transaction** warrants investigation because it holds locks and DB resources. Even so, JVM-side pool borrowed/idle counts must be inspected separately.

### 13.1. Never KILL database sessions without understanding impact

Killing a session rolls back active transactions, causes request errors, and triggers retries. If application code genuinely leaks connections, the pool simply opens new sessions and repeats the failure.

Only terminate sessions under an incident response process when you understand the owner/transaction and recovery plan.

### 13.2. On MySQL/MariaDB or other DBs

Use processlist/performance_schema or vendor diagnostic tools. Never assume every **Sleep/idle** session is a connection leak; pools intentionally hold idle physical connections for reuse.

## 14. Example leak caused by early return

**Intentionally flawed example:**

~~~java
public boolean exists(DataSource ds, long orderId)
        throws SQLException {

    Connection connection = ds.getConnection();

    if (orderId <= 0) {
        return false; // Bug: connection is never closed.
    }

    boolean found = queryOrder(connection, orderId);

    connection.close();
    return found;
}
~~~

If orderId <= 0, the connection is never returned. If queryOrder() throws SQLException or RuntimeException, the trailing close() is skipped too.

### 14.1. Why closing at the end of a method is not enough

Paths that exit a method early:

- Early returns.
- Exceptions preparing statements.
- Exceptions in executeQuery.
- Exceptions mapping ResultSet.
- Cancellations, timeouts.
- Future edits introducing another branch.

Never patch this by scattering close() across every branch and trusting developers to remember them forever.

## 15. The right way: try-with-resources

Repository example:

~~~java
package com.example.orders.repository;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public class OrderRepository {

    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean exists(long id) throws SQLException {
        if (id <= 0) {
            return false;
        }

        String sql = "SELECT 1 FROM orders WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps =
                     connection.prepareStatement(sql)) {

            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                return rs.next();
            }
        }
    }
}
~~~

What this gets right:

1. Validates input before borrowing when possible.
2. DataSource is a long-lived dependency; Connection lives strictly within one method scope.
3. PreparedStatement uses parameter binding.
4. ResultSet, Statement, and Connection close in reverse order.
5. Even on early return or exception inside try, Java closes all successfully opened resources.

### 15.1. Closing order

~~~text
try (
    Connection c = ...
    PreparedStatement ps = ...
    ResultSet rs = ...
) {
    ...
}

On exit:
  rs.close()
  ps.close()
  c.close()  -> returned to pool
~~~

Try-with-resources supports **suppressed exceptions**, preserving the primary exception even if closing a resource also fails.

## 16. Never cache a Connection in a Servlet or service singleton

Bad pattern:

~~~java
public class OrderServlet extends HttpServlet {

    private Connection sharedConnection;

    public void init() throws ServletException {
        sharedConnection = getDataSource().getConnection();
    }

    // Requests use sharedConnection.
}
~~~

Servlets handle many concurrent requests. Storing a shared Connection in a field can:

- Keep a connection borrowed until the Context stops.
- Interleave transactions across requests.
- Cause race conditions and undefined driver behavior.
- Fail to recover when the physical connection drops.
- Block redeploy/garbage collection when uncleaned.

**Cache the DataSource, never cache a Connection.** Every unit of work should borrow and return within a clear scope.

### 16.1. ThreadLocal<Connection> is dangerous too

Tomcat reuses HTTP worker threads. An unremoved ThreadLocal can retain connections across requests, mix transactions, and pin old classloaders.

If a framework transaction manager uses ThreadLocal internally, follow the framework's lifecycle; never stash Connections in your own long-lived ThreadLocal.

## 17. Transactions: commit, rollback, and release

When disabling autoCommit, manage transactions explicitly:

~~~java
public void transfer(DataSource ds, long fromId, long toId)
        throws SQLException {

    try (Connection connection = ds.getConnection()) {
        connection.setAutoCommit(false);

        try {
            debit(connection, fromId);
            credit(connection, toId);
            connection.commit();

        } catch (SQLException | RuntimeException failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                failure.addSuppressed(rollbackError);
            }
            throw failure;
        }
    }
}
~~~

This example focuses on rollback and close; production code also needs policies for **resetting autoCommit, isolation, readOnly/schema** upon returning to the pool, or using a properly configured transaction manager.

### 17.1. Close does not replace commit

Never assume connection.close() commits an open transaction. Behavior when returning with an open transaction depends on the driver/pool; complete commit/rollback properly and never leave transactions dangling.

### 17.2. Long transactions look like connection leaks

A transaction holding a connection while calling external REST APIs, sending email, or awaiting user input keeps active high even if it eventually closes.

Keep transactions short, limit work done while a Connection is borrowed, and adjust architecture where needed.

## 18. Async and background jobs: Connection ownership

Flawed pattern:

~~~java
Connection connection = dataSource.getConnection();

executor.submit(() -> {
    process(connection);
});

// Unclear which thread or when close() runs.
~~~

If the task fails to run, is canceled, or throws, the connection can remain held forever. Passing a Connection across threads also introduces concurrency hazards.

Better pattern:

~~~java
executor.submit(() -> {
    try (Connection connection = dataSource.getConnection()) {
        process(connection);
    } catch (SQLException ex) {
        reportFailure(ex);
    }
});
~~~

The task needing a connection **borrows and returns it itself**. The ExecutorService must have lifecycle management, bounded queues, timeouts, and shutdown on Context stop.

### 18.1. Never hold a JDBC connection while waiting on network calls

Suboptimal:

~~~java
try (Connection c = dataSource.getConnection()) {
    Order order = loadOrder(c, id);
    PricingResult pricing = remotePricingService.call(order);
    return combine(order, pricing);
}
~~~

If remotePricingService slows down, the connection stays borrowed while running zero SQL.

When business logic allows:

~~~java
Order order;

try (Connection c = dataSource.getConnection()) {
    order = loadOrder(c, id);
}

// Connection has already been returned.
PricingResult pricing = remotePricingService.call(order);
return combine(order, pricing);
~~~

Never split a transaction if doing so breaks business atomicity. Whenever not required, **borrow as late as possible and return as early as possible**.

## 19. Lazy ResultSets and streaming responses

A subtle bug occurs when a repository method returns a **ResultSet, Stream, or Iterator** requiring an open Connection, without clearly assigning close responsibility to the caller.

Example scenario:

~~~text
Repository opens Connection + executeQuery
  -> returns lazy iterator
Controller streams HTTP response
  -> client disconnects mid-stream
  -> iterator is never closed
  -> Connection stays borrowed
~~~

To stay safe:

- Prefer reading/mapping needed data inside the JDBC scope.
- For large streams, use closeable wrappers with explicit lifecycle management.
- When clients cancel/disconnect, clean up JDBC resources in finally/try-with-resources.
- Never let a slow HTTP consumer hold a DB connection indefinitely when avoidable.

## 20. Summing pool limits across the Tomcat cluster

Example:

~~~text
Tomcat A: OrdersDB pool maxTotal=30
Tomcat B: OrdersDB pool maxTotal=30
Tomcat C: OrdersDB pool maxTotal=30

Combined nominal limit of the three pools: 90 connections
~~~

If the database also serves background jobs, analytics, migrations, admin consoles, or other apps, total demand can exceed **database max_connections**.

### 20.1. Raising maxTotal is not a leak fix

If every request drops a connection, a 10-connection pool drains fast; a 100-connection pool merely takes slightly longer to drain while hammering the DB harder.

Raise pool size only when:

- Evidence confirms code returns connections properly.
- The database has headroom.
- Load tests show throughput/latency gains.
- All pools and services fit within the budget.
- Borrow wait bounds and alerts are in place.

### 20.2. Bounded max wait

A reasonable maxWait/maxWaitMillis lets requests fail predictably instead of tying up HTTP threads endlessly. Still, aggressive client retries can worsen saturation; pair with backoff, circuit breakers, or load shedding.

## 21. Observing connection owners via tracing

Pool metrics show active counts without telling you **who holds the connections**. Add controlled tracing:

~~~text
Borrow:
  traceId=req-123
  route=GET /orders/api/orders
  operation=OrderRepository.search
  borrowedAt=10:01:02.005

Return:
  traceId=req-123
  heldMs=48
  returnedAt=10:01:02.053
~~~

Useful details:

- Connection held duration.
- Corresponding route/service/job.
- Query duration.
- Time inside transaction.
- Connection close success/failure.
- Count of borrows missing a return event.

### 21.1. Protect secrets while tracing

Never log passwords, session cookies, raw Authorization headers, tokens, connection strings with secrets, or sensitive SQL literals. Never use traceId as a metric label with unbounded cardinality.

Log route templates and fixed operation names; apply sampling and proper retention limits.

### 21.2. Custom wrappers can leak too

If wrapping DataSource/Connection yourself to measure borrow/close:

- Ensure close is forwarded accurately.
- Clean tracking maps on close/failure.
- Never hold strong references to returned connections.
- Respect exceptions, unwrapping, and JDBC API contracts.
- Ensure thread-safe logic and test concurrency.

Prefer built-in pool instrumentation or proven libraries when available.

## 22. Diagnostic workflow when production runs out of connections

### Step 1: Identify scope

Example:

~~~text
/orders/api/orders: 500s and rising latency
/health/live: still responding
Tomcat CPU: not excessive
DataSource: jdbc/OrdersDB
~~~

### Step 2: Capture metrics per node/pool

Record active, idle, max, waiting, borrow timeouts, request rate, and SQL latency. If only one pool is drained, do not waste time investigating unrelated JNDI resources.

### Step 3: Collect evidence

- Abandoned/suspect logs if available.
- Thread dumps.
- Application traces from routes/jobs.
- DB query/transaction wait state.
- Most recent deploy timestamp and WAR version.

Do not restart immediately if critical diagnostics can be captured safely first.

### Step 4: Identify root cause

Could be:

- Missing close/early return.
- An exception path.
- Async task holding a connection.
- Slow SQL query or lock.
- Long transaction.
- Undersized pool or DB max connections.
- Connection validation/network failures.

### Step 5: Mitigate under control

- Pause the leaking workload if permitted.
- Drain the failing node from the load balancer.
- Roll back a regressing release.
- Raise capacity only when DB headroom exists and risks are understood.
- Consider abandoned reclamation after measuring valid queries/transactions.
- Restart nodes per procedure if needed, without treating restarts as a root fix.

### Step 6: Fix and verify

Apply try-with-resources, short transaction scopes, async cleanup, regression tests, and load tests. Verify active returns to baseline, waiting/timeouts drop, and suspect stacks vanish under real traffic.

## 23. Hands-on: reproducing a leak in staging

**Never leak intentionally in production.** Use isolated test Tomcat and DB instances with a small pool to observe behavior.

Steps:

1. Create a JNDI DataSource in staging with a small maxTotal.
2. Write a test endpoint with a branch that omits close.
3. Send controlled requests to the buggy branch.
4. Watch active climb and idle fall.
5. Observe borrow timeouts and suspect/abandoned logs once thresholds trigger.
6. Inspect thread dumps of waiting threads.
7. Fix the endpoint with try-with-resources.
8. Reset the test environment to a clean state.
9. Rerun the same workload.
10. Verify active returns to baseline after every cycle.

Sample **solely for isolated staging**:

~~~java
public void brokenHandler(DataSource ds, boolean skip)
        throws SQLException {

    Connection c = ds.getConnection();

    if (skip) {
        return; // Intentional leak.
    }

    try (PreparedStatement ps =
                 c.prepareStatement("SELECT 1")) {
        try (ResultSet rs = ps.executeQuery()) {
            rs.next();
        }
    }

    c.close();
}
~~~

Fixed version:

~~~java
public void fixedHandler(DataSource ds, boolean skip)
        throws SQLException {

    try (Connection c = ds.getConnection()) {
        if (skip) {
            return;
        }

        try (PreparedStatement ps =
                     c.prepareStatement("SELECT 1");
             ResultSet rs = ps.executeQuery()) {
            rs.next();
        }
    }
}
~~~

### 23.1. Pass criteria

| Check | Before fix | After fix |
|---|---|---|
| Active returns to baseline after request | No on leak branch | Yes |
| Stalls at getConnection under small test load | Possible | Not from this leak branch |
| Abandoned logs on error branch | Possible | Gone once handled |
| Resource returned on early return | No | Yes |
| Resource returned on SQLException | Uncertain | Yes |
| Regression test added | No | Yes |

## 24. Unit and integration testing for lifecycle

### 24.1. Unit tests

Use fake/mock DataSources and Connection wrappers counting borrows/closes where appropriate:

- Success path returns connection.
- Early return path returns connection.
- SQLException path returns connection.
- RuntimeException path returns connection.
- Statement and ResultSet are closed.
- Connection never retained in fields/static maps.
- No uncleaned async tasks remain.

### 24.2. Integration tests

Use the actual target pool factory:

- Verify JNDI lookup.
- Execute a multi-request workload.
- Read active/idle from the real pool after each cycle.
- Allow reasonable time for async/maintenance and assert return to baseline.
- Test valid slow queries so detectors do not falsely reclaim them.
- Test pool exhaustion to confirm controlled timeouts and error handling.

### 24.3. One node can hide errors in aggregated metrics

Across multiple Tomcat nodes, a single node might leak because only it runs a job or holds a different WAR revision. Dashboards need **node, Context, pool** labels, not just cluster-wide active sums.

## 25. Leaks on redeploy and shutdown

Beyond per-request leaks, lifecycle bugs can arise:

- App creates its own pool yet omits closing it on Context destruction.
- Schedulers keep running after webapp undeploy.
- Background listeners/broker consumers retain DataSources and Connections.
- ThreadLocals or static caches pin the old classloader.
- Async requests never finish.
- JDBC drivers or worker threads outlive their lifecycle.

### 25.1. Who owns the pool?

When Tomcat creates a **JNDI Resource** and manages the Context pool, the app only looks up and uses the DataSource. **Never cast DataSource to the pool implementation and close the whole pool per request.**

When the application creates its own pool, the application must close it on shutdown using the corresponding API.

### 25.2. Cleaning up background jobs promptly

In shutdown lifecycle:

1. Stop scheduling new jobs.
2. Close subscriptions/listeners.
3. Wait for/cancel tasks within a time limit.
4. Ensure every worker returns borrowed JDBC connections.
5. Shut down ExecutorService.
6. Release application-owned pools.
7. Issue no new JDBC requests after Context stops.

## 26. Securing JNDI configuration and monitoring

- Keep DB credentials in a secret store or protected deployment mechanism.
- Restrict read permissions on Context XML and keystores.
- Use least-privilege DB accounts.
- Never log passwords/tokens into abandoned logs or JMX dashboards.
- Restrict access to JMX/metrics exporters.
- Never expose database or JMX ports to untrusted networks.
- Plan credential rotation and verify pool recovery afterward.
- Never KILL database sessions outside incident response procedures.

**Enabling abandoned removal without fixing the root cause** can drop active counts briefly while breaking transactions and destroying diagnostic evidence.

## 27. Production checklist

- [ ] Identified exact JNDI Resource, Context, and Tomcat node.
- [ ] Confirmed pool factory is DBCP 2 or Tomcat JDBC Pool.
- [ ] Never mixed maxTotal with maxActive or maxWaitMillis with maxWait.
- [ ] Verified time units on timeout/maintenance settings.
- [ ] Monitored active, idle, max, waiting, and borrow latency.
- [ ] Correlated active counts with HTTP throughput and SQL latency.
- [ ] Never concluded solely from idle database sessions.
- [ ] Alerts configured for sustained pool exhaustion or rising borrow timeouts.
- [ ] Abandoned/suspect logging used under control.
- [ ] Abandoned timeout never set below legitimate workload durations.
- [ ] Captured borrow stacks and located paths missing close().
- [ ] Separated threads waiting to borrow from tasks holding Connections.
- [ ] JDBC code uses try-with-resources for Connection/Statement/ResultSet.
- [ ] Never store Connections in Servlet fields, HttpSession, caches, or ThreadLocal.
- [ ] Async/background tasks borrow and return Connections themselves.
- [ ] Explicit transaction commit/rollback without holding connections long.
- [ ] Streaming/lazy results clean up cleanly on cancellation.
- [ ] Combined pool limits across all nodes fit within the DB connection budget.
- [ ] Never raise maxTotal to mask an unfixed leak.
- [ ] JMX/logs protected without leaking secrets.
- [ ] Tested early returns, SQLExceptions, cancellations, and slow queries.
- [ ] Drain, rollback, and restart plans ready for severe incidents.
- [ ] Per-node/Context/pool metrics and post-fix regression tests exist.
- [ ] Resources clean up on application redeploy or shutdown.

## 28. Summary

**Detecting unreturned connections** in Tomcat requires understanding the lifecycle **JNDI DataSource → Connection.borrow → SQL/transaction → Connection.close → return to pool**. Long-held active connections do not automatically mean a leak; however, rising active counts that never drop to baseline, falling idle counts, and waiting/timing-out borrowers demand immediate investigation.

Six core principles:

1. **DataSource is long-lived, Connection is short-scoped.** Closing a pooled Connection normally returns it to the pool.
2. **Observe the pool before diagnosing.** Combine active/idle/borrow wait with query latency, thread dumps, DB diagnostics, and borrow stacks.
3. **DBCP 2 and Tomcat JDBC Pool have distinct abandoned mechanisms.** Verify exact factory, timeouts, and trigger conditions.
4. **Logging and suspect detection gather evidence; automatic removal risks breaking valid transactions.** Never set low thresholds recklessly.
5. **Try-with-resources, clear transaction scopes, and async cleanup are the real fixes.** Enlarging the pool never cures leaks.
6. **Across multiple Tomcat nodes, budget connections and observe every pool.** Restarting is only temporary recovery if code still leaks.

A well-run Tomcat system not only avoids **getConnection() timeouts**, it can **trace where connections were borrowed, pinpoint why they were not returned, fix the leaking code path, and prove with tests that every connection returns to the pool on time**.
