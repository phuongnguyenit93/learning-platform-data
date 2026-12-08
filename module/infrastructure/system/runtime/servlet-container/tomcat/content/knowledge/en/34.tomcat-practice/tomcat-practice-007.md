# Configuring a JNDI DataSource and Observing Connection Pool Exhaustion on Tomcat

Java web applications frequently need database connections while handling requests. Opening a new physical connection, authenticating, and closing it on every request grows expensive under load. A connection pool maintains a reusable group of connections; the application borrows one when needed and returns it to the pool by closing the `Connection` object. Apache Tomcat can manage this pool and publish it via JNDI so applications look it up under a stable name.

This lab sets up a JNDI `DataSource` using the Tomcat JDBC Connection Pool, accesses it from a Servlet application, enables JMX metrics, and reproduces pool exhaustion in a test environment. Through this, you will distinguish pool exhaustion from database downtime, connection leaks, and slow queries. The configurations below use the Tomcat JDBC pool bundled with Tomcat; other pools such as Commons DBCP2 use different attribute names and semantics.

## Objectives

After this lab, you will be able to:

- Declare a `DataSource` inside a Tomcat Context and look it up via its JNDI name.
- Place the JDBC driver in the right classloader location so Tomcat can initialize the `DataSource`.
- Configure connection limits, wait timeouts, validation checks, and idle eviction policies.
- Use try-with-resources to return connections to the pool promptly.
- Monitor active, idle, wait count, and related pool metrics via JMX.
- Reproduce pool exhaustion in a test environment and diagnose the cause from metrics.
- Size a pool based on database capacity limits and application instance counts.

## 1. Understanding JNDI DataSources and Connection Pools

`DataSource` is the standard JDBC abstraction for obtaining database connections. When Tomcat manages the `DataSource`, the container initializes the pool, holds connection settings, and binds the resource under a JNDI name. The application looks up the resource through its web application component environment, typically using the full name:

~~~text
java:comp/env/jdbc/AppDB
~~~

Operational flow:

~~~mermaid
flowchart TD
    A[Servlet / Service] --> B[JNDI lookup]
    B --> C[DataSource]
    C --> D[Tomcat JDBC Pool]
    D --> E{Idle connection available?}
    E -->|Yes| F[Borrow connection]
    E -->|No, below limit| G[Create new connection]
    E -->|At maxActive| H[Wait up to maxWait]
    G --> F
    H -->|Connection returned| F
    H -->|Wait timeout| I[SQLException]
    F --> J[Execute SQL]
    J --> K[close Connection]
    K --> L[Connection returns to pool]
    L --> D
~~~

Calling `close()` on a pooled connection normally just returns it to the pool so Tomcat can reuse it for subsequent requests. Therefore, closing connections remains mandatory; omitting `close()` leaves the pool believing the connection is still borrowed by the application.

### 1.1. Participating Components

- **JNDI name:** the name used by the application to look up the resource, e.g., `jdbc/AppDB`.
- **DataSource:** the JDBC object providing `getConnection()`.
- **Connection pool:** manages physical database connections, issuing and reclaiming logical handles.
- **JDBC driver:** library implementing the database protocol, e.g., PostgreSQL or MySQL driver.
- **Tomcat Context:** web application scope where the JNDI resource is declared.
- **JMX:** management interface used to inspect pool metrics and runtime state.

JNDI itself does not create a pool. It is a naming and lookup mechanism; the actual pool is created by the factory declared on the `Resource`.

## 2. Preparing the Lab Environment

You will need:

- A running Tomcat instance and a deployable web application.
- A JDK compatible with your Tomcat version.
- A test database, such as PostgreSQL or MySQL.
- The matching JDBC driver for that database.
- An HTTP testing tool such as `curl` and a JMX inspection tool such as JConsole or VisualVM with JMX support.

In this lab, examples use PostgreSQL with database `appdb`, user `app_user`, and context path `/orders`. Replace the URL, database name, user, and driver to match your environment.

### 2.1. Placing the JDBC Driver in the Right Location

Container-managed `DataSource` instances are instantiated by Tomcat's container classloader. Accordingly, the JDBC driver must reside in a library directory visible to Tomcat, typically:

~~~text
CATALINA_BASE/lib/
~~~

or:

~~~text
CATALINA_HOME/lib/
~~~

For PostgreSQL, the driver file might be `postgresql-42.x.x.jar`. For MySQL Connector/J, the driver class name is typically `com.mysql.cj.jdbc.Driver`. Do not place the driver solely inside the WAR's `WEB-INF/lib` and expect Tomcat's JDBC pool to find it: `WebappClassLoader` is a child classloader, whereas the pool factory is instantiated by the container. After adding or replacing a driver in `lib`, restart Tomcat so the classloader reloads libraries.

Pick a driver version compatible with both your JDK and database server. Never place multiple versions of the same driver inside `lib` simultaneously; doing so can cause the classloader to load an unexpected version.

### 2.2. Identifying the Right CATALINA_BASE

One host may run multiple Tomcat instances sharing `CATALINA_HOME` while keeping separate `CATALINA_BASE` directories. An instance's context descriptors, `lib`, logs, and configuration live under `CATALINA_BASE`. Before editing files, verify which instance the service runs and inspect that instance's startup logs.

## 3. Declaring the JNDI DataSource

You can declare the `Resource` in an application-specific Context descriptor. For context path `/orders`, create:

~~~text
CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

Example configuration using the Tomcat JDBC Connection Pool:

~~~xml
<Context>
    <Resource
        name="jdbc/AppDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://127.0.0.1:5432/appdb"
        username="app_user"
        password="change-me"
        initialSize="2"
        maxActive="20"
        maxIdle="10"
        minIdle="2"
        maxWait="5000"
        testOnBorrow="true"
        validationQuery="SELECT 1"
        validationQueryTimeout="3"
        testWhileIdle="true"
        timeBetweenEvictionRunsMillis="30000"
        minEvictableIdleTimeMillis="60000"
        jmxEnabled="true" />
</Context>
~~~

Key attributes:

| Attribute | Meaning | Illustrative Value |
|---|---|---:|
| name | Resource name in the application's JNDI environment. | jdbc/AppDB |
| auth | Entity managing resource authentication. | Container |
| type | Resource type exposed to the application. | javax.sql.DataSource |
| factory | Factory creating the DataSource. | Tomcat JDBC DataSourceFactory |
| driverClassName | JDBC driver class name. | org.postgresql.Driver |
| url | JDBC connection URL to the database. | jdbc:postgresql://... |
| initialSize | Connections created when the pool initializes. | 2 |
| maxActive | Maximum concurrent active connections leased at once. | 20 |
| maxIdle | Maximum idle connections retained in the pool. | 10 |
| minIdle | Minimum idle connections the pool tries to maintain. | 2 |
| maxWait | Maximum wait time to borrow a connection, in milliseconds. | 5000 |
| testOnBorrow | Validate connections before handing them to the application. | true |
| validationQuery | SQL statement used to test connection health. | SELECT 1 |
| validationQueryTimeout | Timeout for the validation query, in seconds. | 3 |
| testWhileIdle | Validate idle connections during maintenance sweeps. | true |
| timeBetweenEvictionRunsMillis | Interval between idle eviction/validation sweeps. | 30000 |
| minEvictableIdleTimeMillis | Minimum idle duration before a connection is eligible for eviction. | 60000 |
| jmxEnabled | Enable JMX MBean registration for pool metrics. | true |

This is a starter configuration for practice, not an optimal production baseline for every workload. `maxActive=20` means one instance can hold up to 20 concurrent connections; across multiple instances, total database connections multiply accordingly. Always compute aggregate database load before applying production values.

### 3.1. Protecting Credentials

The `password` value above is a placeholder only. Never commit real passwords into repositories, WARs, or shared config files. In live environments, inject secrets via your platform's secure configuration mechanism, lock down read permissions on Context descriptors and logs, rotate credentials periodically, and use least-privilege database accounts.

Never log JDBC URLs containing credentials, usernames/passwords, or raw connection strings. When logging failures, record only the resource name and sanitized error details for diagnostics.

### 3.2. Declaring resource-ref in web.xml

In the application's `WEB-INF/web.xml`, declare the resource required by the application:

~~~xml
<resource-ref>
    <description>Database connection pool for the orders application</description>
    <res-ref-name>jdbc/AppDB</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
~~~

`res-ref-name` is a relative name within the component environment. Tomcat links this name to the `Resource` declared in the Context. The application looks it up via `java:comp/env/jdbc/AppDB`. `javax.sql.DataSource` remains part of Java SE and continues to be used even on Tomcat versions running the Jakarta Servlet API.

If using annotations, you can inject the resource with `@Resource` by JNDI name. Whether using injection or `InitialContext`, ensure the name in code matches `res-ref-name` and the Context `Resource`.

### 3.3. Shared Resources via GlobalNamingResources

When multiple applications genuinely need to share a single `DataSource`, you can declare the `Resource` inside `GlobalNamingResources` in `server.xml` and link it into each Context using `ResourceLink`. This creates container-wide sharing and requires careful control over access, lifecycle, and combined load across applications.

Condensed example:

~~~xml
<Server>
    <GlobalNamingResources>
        <Resource
            name="shared/AppDB"
            auth="Container"
            type="javax.sql.DataSource"
            factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
            driverClassName="org.postgresql.Driver"
            url="jdbc:postgresql://127.0.0.1:5432/appdb"
            username="app_user"
            password="change-me"
            maxActive="30"
            maxWait="5000" />
    </GlobalNamingResources>
</Server>
~~~

Inside the application Context:

~~~xml
<Context>
    <ResourceLink
        name="jdbc/AppDB"
        global="shared/AppDB"
        type="javax.sql.DataSource" />
</Context>
~~~

These are illustrative snippets that must be placed properly inside your real `server.xml` and Context descriptor. Use `GlobalNamingResources` only when sharing is explicitly required; if different WARs need distinct versions or connection settings, per-Context `DataSource` resources are usually easier to manage.

## 4. Looking Up and Using the DataSource in Java

Applications should not instantiate their own pools or read credentials directly when Tomcat manages the `DataSource`. Look up the JNDI resource and obtain a connection when starting database work.

Example utility class for looking up the `DataSource`:

~~~java
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;

public final class DataSources {
    private DataSources() {
    }

    public static DataSource orders() {
        try {
            InitialContext context = new InitialContext();
            try {
                return (DataSource) context.lookup("java:comp/env/jdbc/AppDB");
            } finally {
                context.close();
            }
        } catch (NamingException ex) {
            throw new IllegalStateException(
                    "Cannot find JNDI DataSource jdbc/AppDB", ex);
        }
    }
}
~~~

Once looked up successfully, the `DataSource` reference can be cached at application scope. Never close the `DataSource` after individual requests; the pool belongs to the Tomcat Context lifecycle.

Example query using try-with-resources:

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public String findStatus(long orderId) throws SQLException {
        String sql = "SELECT status FROM orders WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, orderId);

            try (ResultSet resultSet = statement.executeQuery()) {
                if (!resultSet.next()) {
                    return null;
                }
                return resultSet.getString("status");
            }
        }
    }
}
~~~

When the `try` blocks exit, `ResultSet`, `PreparedStatement`, and `Connection` close in reverse order. On a pooled `Connection`, `close()` returns the connection to the pool for reuse. Never retain a `Connection` in static fields, HTTP sessions, or long-lived objects spanning multiple requests.

### 4.1. Transaction Management

For transactions spanning multiple SQL statements, keep transaction boundaries short and explicit:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        updateOrder(connection, orderId);
        insertAuditRecord(connection, orderId);
        connection.commit();
    } catch (SQLException ex) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            ex.addSuppressed(rollbackError);
        }
        throw ex;
    }
}
~~~

Never call external APIs, send emails, or wait on user input while holding an open transaction and connection unnecessarily. The longer connections are held, the more concurrent connections are required. If a transaction stalls or waits on database locks, the pool can exhaust even without traffic rising.

### 4.2. Closing Connections on Every Code Path

Common mistakes:

- Closing the connection only on the success path while forgetting exception paths.
- Returning a connection to the pool before finishing reading a `ResultSet`.
- Storing a `Connection` in a field shared across multiple threads.
- Borrowing a connection and then making lengthy outbound service calls.
- Starting a transaction without committing or rolling back on failure.

Prefer try-with-resources. When using manual `finally` blocks, ensure `close` runs on all paths and handle close exceptions cleanly. Never call `close()` on the Tomcat-managed `DataSource` inside individual requests.

## 5. Configuring and Understanding Pool Limits

Tomcat JDBC pool exposes parameters to bound resource usage and control waits.

### 5.1. Distinguishing Key Parameters

- **maxActive:** maximum connections that can be leased concurrently. This is the primary knob for bounding load placed on the database.
- **maxIdle:** maximum idle connections kept in the pool. When idle count exceeds this, the pool can close excess connections.
- **minIdle:** minimum idle connections the pool strives to maintain.
- **initialSize:** connections created at pool startup.
- **maxWait:** maximum time to wait for a connection before throwing an error, in milliseconds.
- **validationQuery:** SQL statement used to verify connection health.
- **testOnBorrow:** validates a connection before leasing it to the application.
- **testWhileIdle:** validates idle connections during background maintenance sweeps.
- **removeAbandoned:** optional policy to reclaim connections held longer than a configured threshold.

If `maxWait` is too large, requests hang for long periods while tying up worker threads waiting on connections. If `maxWait` is too small, requests fail prematurely during brief load spikes. Choose timeouts aligned with target latency and outer-layer timeouts; never use infinite wait times.

### 5.2. Calculating maxActive from Database Limits

Never pick `maxActive` solely based on Tomcat's thread count. Aggregate connections across all clients must fit within database limits:

~~~text
Maximum total connections
  = Tomcat instances × maxActive per instance
  + worker/batch connections
  + connections from other services
  + admin and monitoring connections
~~~

For example, with 3 Tomcat instances at `maxActive=20`, the web tier alone can open up to 60 connections. If the database permits 100 connections, you must still subtract budgets for batch jobs, other apps, migrations, and administration. Only the remaining budget can be allocated to this pool.

More connections do not automatically mean higher throughput. Databases often slow down under excessive concurrent queries due to CPU, I/O, lock, and buffer contention. Measure query times and database load before increasing `maxActive`.

### 5.3. Choosing a Validation Strategy

`testOnBorrow` tests connections immediately before application use. This catches dead connections early at the cost of an extra check on the borrow path. `testWhileIdle` removes broken idle connections during maintenance sweeps. `validationQuery` must suit the target database and driver.

Avoid running every validation check aggressively without measuring overhead. For databases and drivers supporting JDBC `isValid()`, consider matching pool validation settings. When using `validationQuery`, configure `validationQueryTimeout` so validation queries do not block indefinitely.

### 5.4. Reclaiming Abandoned Connections

Tomcat JDBC pool can detect overdue borrowed connections via `removeAbandoned` and `removeAbandonedTimeout`. `logAbandoned` logs stack traces showing where connections were borrowed to help hunt down leaks.

Example attributes for temporary diagnostic use only:

~~~xml
removeAbandoned="true"
removeAbandonedTimeout="120"
logAbandoned="true"
~~~

Enable abandonment recovery only after understanding your application's legitimate connection hold times. Long-running reports or transactions can be falsely flagged as abandoned if the timeout is too short. `logAbandoned` adds logging overhead; enable it only during diagnostics or per reviewed operations policy. Never treat `removeAbandoned` as a substitute for closing connections properly.

## 6. Monitoring the Connection Pool via JMX

With `jmxEnabled=true`, Tomcat JDBC pool registers an MBean so JMX tools can inspect pool state. Attach JConsole or VisualVM to the right Tomcat process, locate the pool's MBean, and inspect attributes/counters exposed by your pool version. Exact ObjectNames and attribute lists vary by version, resource name, and initialization mode; browse live MBeans rather than hardcoding names from another host.

Metrics to monitor:

| Metric | Meaning | Warning Signal |
|---|---|---|
| Active | Connections currently leased to the application. | Rises steadily and hits `maxActive`. |
| Idle | Connections ready for the next borrow. | Drops to 0 while requests keep asking for connections. |
| Size | Total connections currently held in the pool. | Consistently hits `maxActive` under high load. |
| WaitCount | Number of waiters or wait events as reported by the pool. | Climbs rapidly when the pool cannot keep up. |
| BorrowedCount | Total connection borrow operations. | Compare with `ReturnedCount` for divergence trends. |
| ReturnedCount | Total connection return operations. | Lags unusually behind `BorrowedCount`, suggesting leaks or slow holds. |
| Abandon count / abandoned info | Connections detected or reclaimed under abandonment policy. | Sudden increases warrant checking code that holds connections. |

Exact counter names and semantics depend on the Tomcat JDBC pool version. Read MBean descriptions and verify units when building dashboards. Distinguish instantaneous gauges such as `Active`/`Idle` from cumulative counters such as `BorrowedCount`/`ReturnedCount`.

### 6.1. Securing JMX

Never expose unauthenticated JMX ports to the Internet or user networks. JMX can permit reading runtime state and, depending on configuration, modifying runtime behavior. Restrict access to management networks, enable authentication and TLS for remote JMX, apply least privilege, and audit administrative actions. When using JConsole locally on the Tomcat host, prefer controlled local attachment.

### 6.2. Combining Pool Metrics with Application Logs and Metrics

JMX shows pool state while request logs and metrics show user impact. Combine:

- HTTP 500 and 503 error rates.
- Connection acquisition wait times.
- Query execution durations and connection hold times.
- Concurrent requests, busy threads, and executor queue depth.
- Pool `Active`/`Idle`/`WaitCount`.
- CPU, memory, database connection counts, lock waits, and query latency.

If `Active` hits `maxActive`, `Idle` hits 0, and `WaitCount` climbs alongside request latency, there is strong evidence the pool is a bottleneck. If `Active` stays low while database calls still time out, investigate network, database health, DNS, TLS, or driver issues before enlarging the pool.

## 7. Reproducing Connection Pool Exhaustion

Practice in a local or staging environment against a test database. Never run intentional exhaustion tests in production where you could starve other applications sharing the database.

### Step 1: Restrict the Pool to a Small Size

Temporarily set:

~~~xml
initialSize="1"
maxActive="3"
maxIdle="2"
minIdle="1"
maxWait="2000"
jmxEnabled="true"
~~~

Keep the driver, URL, and `validationQuery` settings from the earlier configuration. Restart or redeploy the Context so Tomcat creates the updated pool.

### Step 2: Create a Lab Endpoint That Holds a Connection

In the demo app, create an endpoint enabled only under a test profile. It borrows a connection, runs a simple query, and holds the connection for several seconds to simulate a slow operation:

~~~java
try (Connection connection = dataSource.getConnection()) {
    try (PreparedStatement statement =
            connection.prepareStatement("SELECT 1")) {
        statement.execute();
    }

    // Used only in the lab to simulate a long connection hold time.
    Thread.sleep(5000);
}
~~~

This snippet is an illustrative method body; a full endpoint needs `InterruptedException` handling, duration bounds, and access control. Never put `sleep` in production business logic. The goal here is holding a controlled number of connections to observe queuing.

### Step 3: Send Concurrent Requests

Send concurrent requests to the test endpoint using a load generator such as JMeter, k6, or `hey`. With `maxActive=3`, when more than three requests hold connections concurrently, extra requests must wait for a connection to return. When waits exceed `maxWait`, the pool throws a connection acquisition error.

Do not ramp requests high enough to overload the Tomcat machine or database. Stop the test once you have observed `Active`, `Idle`, and `WaitCount` as planned.

### Step 4: Observe via JMX

While load is running, open the pool MBean and record:

1. Does `Active` climb to 3?
2. Does `Idle` drop to 0?
3. Does `WaitCount` rise starting with the fourth concurrent request?
4. After roughly 5 seconds, are connections returned so waiting requests proceed?
5. With `maxWait=2000` ms, do requests waiting longer than 2 seconds receive a `SQLException`?

After load stops, `Active` should return to 0 and `Idle` should recover per `minIdle`/`maxIdle`. If `Active` fails to drop, inspect the endpoint for unclosed branches, running threads, or open transactions.

### Step 5: Restore Configuration

Remove or lock down the test endpoint, restore pool sizing appropriate for real traffic, redeploy, and verify metrics normalize. Never leave lab-sized `maxActive` limits in a shared environment.

## 8. Distinguishing Pool Exhaustion from Similar Failures

| Observation | Pool Exhaustion | Database/Network Error | Connection Leak |
|---|---|---|---|
| Active | Often equals `maxActive` | May stay low or rise with load | Climbs steadily and rarely drops |
| Idle | Often 0 when waiters exist | Connections may sit idle yet unusable | Trends steadily down to 0 |
| WaitCount | Climbs as requests wait | May not climb if errors happen after borrowing | Climbs as leaks drain the pool |
| Typical error | Pool wait timeout borrowing connection | Connect timeout, socket timeout, validation failure, or SQL exception | Pool timeouts after uptime, possibly with abandoned logs |
| Investigation path | Hold times, `maxActive`, and concurrency | DB health, DNS, routing, firewall, TLS, driver, and validation | Find code that borrows without closing connections |

These indicators narrow the search rather than offering absolute proof. A slow database causes connections to be held longer, which in turn exhausts the pool. Pool exhaustion can be a symptom of slow queries or leaks; verify both root cause and immediate bottleneck.

### 8.1. Active Stays High Without Abandoned Logs

Connections may be closed properly yet held too long inside slow transactions, slow queries, or external calls. Measure duration from `getConnection()` to `close()`, and inspect running queries and lock waits. Do not rely solely on `removeAbandonedTimeout` to catch long connection holds.

### 8.2. BorrowedCount Climbs Faster Than ReturnedCount

Cumulative counters can show divergence between borrows and returns over a window. Compute deltas over the same interval and compare against in-flight requests. Brief divergence is normal while requests are executing; persistent divergence after load stops points to unreturned connections or counter semantics requiring verification.

### 8.3. Active Stays Low While Requests Still Hang

If the pool is idle, look for latency elsewhere: DNS, physical TCP connection setup, TLS handshake, database authentication, query execution, locks, or external services. Measure connection acquisition time separately from SQL execution time to determine whether delays happen before or after receiving a connection.

## 9. Fixing and Optimizing Exhausted Pools

Follow an evidence-based order:

1. Fix every branch that fails to close connections and ensure transactions always commit or roll back.
2. Shorten connection hold times; avoid external API calls inside transactions whenever possible.
3. Optimize queries, indexes, locking, and transaction isolation using execution plans and database metrics.
4. Confirm the database can accept connections and network paths are healthy.
5. Configure finite `maxWait` so requests do not hang indefinitely, aligned with proxy and client timeouts.
6. Recalculate aggregate `maxActive` across all instances and apps before raising limits.
7. Tune `minIdle`/`maxIdle` to balance connection creation cost against database resources.
8. Add alerts for sustained `Active` near `maxActive`, `Idle` at 0, and rising `WaitCount`.

Never raise `maxActive` merely to hide timeout errors. When a database is already saturated, enlarging the pool slows queries down further and causes more requests to fail together. When the database is temporarily unavailable, map dependency failures to HTTP 503 per application contract and apply bounded client retries where appropriate.

## 10. Lab Completion Checklist

- [ ] JDBC driver resides in a `lib` directory visible to the Tomcat instance and matches JDK/database versions.
- [ ] `Resource` is declared in the right Context under the right JNDI name.
- [ ] `web.xml` declares `resource-ref` matching the resource name.
- [ ] Application successfully looks up `java:comp/env/jdbc/AppDB`.
- [ ] `Connection`, `Statement`, and `ResultSet` are closed on every execution path.
- [ ] `maxActive`, `maxWait`, `maxIdle`, and `minIdle` fit within the database connection budget.
- [ ] `validationQuery` and timeout suit the database and driver.
- [ ] JMX is enabled and restricted to controlled management networks.
- [ ] Observed `Active`, `Idle`, and `WaitCount` during a bounded load test.
- [ ] Reproduced pool exhaustion in a test environment and explained the root cause.
- [ ] Restored configuration after the lab and confirmed the pool normalized.
- [ ] Credentials are never committed to source control, WARs, or logs.

## 11. Long-Term Operational Principles

A JNDI `DataSource` decouples connection configuration from application code and lets Tomcat manage pool lifecycle. Pool effectiveness depends on how the application borrows and returns connections, transaction durations, query efficiency, and database capacity. A large pool cannot compensate for slow queries or connection leaks.

When a pool runs dry, examine `Active`, `Idle`, `WaitCount`, borrow wait time, connection hold duration, and database metrics together. Use that evidence to determine whether connections are held too long, queries are slow, the database is unresponsive, or pool limits are mis-sized. After applying a fix, re-run a controlled test and confirm requests, logs, JMX, and the database all return to steady state.
