# Resource Lifecycle on Reload, Redeploy, and Shutdown

Java applications running on Apache Tomcat routinely use resources that do not belong to a single request: JDBC connection pools, JNDI DataSources, Jakarta Mail Sessions, JMS clients, executors, caches, HTTP clients, or resources placed in `GlobalNamingResources`. These resources can hold sockets, threads, connections, native memory, and Java objects. When a web application is **reloaded**, **redeployed**, or when Tomcat **shuts down**, closing them improperly—or failing to close them—can disrupt requests, pin old classloaders, exhaust database connections, or break other applications.

A critical rule in Jakarta Servlet and Tomcat is distinguishing **borrowed application resource handles**, **Context-managed JNDI resources**, **Server-managed global JNDI resources**, and **application-created resources**. Not every object retrieved from `InitialContext.lookup()` should be closed via `close()` by the application when a Context stops. Conversely, if an application creates its own executor or connection pool and forgets to destroy it, Tomcat usually cannot know how to shut it down cleanly.

This lesson belongs to the **JNDI and Resources** chapter of the Apache Tomcat operations module. Using Tomcat **10.1** and modern Java/Jakarta Servlet as context, it covers identifying ownership, distinguishing lifecycle events, using `Resource`/`ResourceLink` and `closeMethod`, scheduling safe shutdowns, handling pool/JDBC leaks, monitoring state, and verifying across repeated deployments.

> **Guiding principle:** Whichever component creates and owns a resource is responsible for destroying it, unless a container or library contract specifies otherwise. **Always close a JDBC `Connection` borrowed from a pool; never close a Tomcat-managed `DataSource` yourself; always close pools your application created itself.** With a `ResourceLink` to a global resource, one webapp stopping does not allow the shared resource itself to be stopped.

## 1. Why is resource lifecycle a production issue?

A WAR deploy can look successful while previous-version resources remain behind:

- Active connections never returned to the pool.
- Background threads continuing to run code loaded by the old WAR's classloader.
- Global singletons holding references to objects from an undeployed Context.
- Reconnect logic spinning up new pools while old pools stay unclosed.
- Resources closed by one webapp while another webapp still depends on them.
- Stop/restart signals arriving from an orchestrator while background tasks miss the deadline.
- JNDI lookups failing after Context stop while old tasks keep retrying.
- Databases hitting `max_connections` after repeated redeploys.

These symptoms tie closely to Tomcat architecture, servlet lifecycles, classloaders, WAR deployment, and production operations. Simply restarting the whole JVM only masks the problem temporarily; fixing it permanently requires knowing **who owns each resource and at which milestone it closes**.

### 1.1. Different resource types

| Resource | Example | Cleanup cost |
|---|---|---|
| JDBC connection | A borrowed `java.sql.Connection` | Transaction, socket/connection lease, statements |
| Connection pool | DBCP 2 or Tomcat JDBC pool | Multiple physical connections, housekeeping threads, MBeans |
| JNDI object | `java:comp/env/jdbc/OrdersDB` | Object factory, resource instance, naming entry |
| Global resource | `GlobalNamingResources` + `ResourceLink` | Shared across Contexts, Server scope |
| Executor/timer | `ScheduledExecutorService` | Threads, queues, unfinished tasks |
| Messaging/HTTP client | JMS consumer, HTTP connection manager | Sockets, listeners, async callbacks |
| Application cache | Local cache, file watcher | References to webapp classes and memory |
| Servlet instance/listener | Servlet, Filter, `ServletContextListener` | Cleanup callbacks tied to Context lifecycle |

Never equate `JNDI lookup` with `new Connection`. Lookup normally returns a DataSource/handle; calling `getConnection()` yields a connection from the pool that must be returned with `close()`.

## 2. Ownership hierarchy: JVM, Server, Context, application, request

Tomcat maintains distinct lifetime scopes:

~~~mermaid
flowchart TD
    J["JVM process"] --> S["Tomcat Server"]
    S --> G["GlobalNamingResources"]
    S --> H["Host/Engine and Contexts"]
    H --> A["Context /orders: JNDI namespace"]
    H --> B["Context /billing: JNDI namespace"]
    A --> R["Resource: jdbc/OrdersDB"]
    B --> L["ResourceLink: jdbc/SharedDB"]
    L --> G
    A --> P["App-owned executor/cache"]
    R --> C["JDBC Connection borrowed per request"]
~~~

This diagram is logical and does not assert every resource is instantiated immediately on startup. Actual creation may happen on first JNDI lookup or during eager factory/pool initialization.

| Scope | Created when | Typically ends when | Owner |
|---|---|---|---|
| Request/transaction | Connection borrowed or Statement opened | Operation finishes, even on exception | Borrowing code |
| Application-owned object | App creates client, pool, executor | App/Context stops or bean destroyed | Application/framework |
| Context JNDI Resource | Per Context config and factory; often lazy on lookup | Context stop/reload/undeploy | Tomcat Context |
| Global JNDI Resource | Server global config and factory | Server stop, or separate lifecycle management | Tomcat Server |
| JVM singleton/registry | When class/provider initializes | JVM stop or explicit unregistration | Runtime or creating component |

**Base cleanup decisions on real ownership, not where code happens to run.** A webapp can look up a global DataSource without becoming the owner of the global pool.

## 3. An application's JNDI namespace

Tomcat gives each web application a naming context, normally accessed under `java:comp/env`. For example:

~~~text
java:comp/env/
    jdbc/OrdersDB
    mail/NotificationSession
    config/RetryLimit
~~~

This is not a filesystem directory. JNDI is a namespace-based object/resource naming and lookup mechanism.

### 3.1. Example Resource declaration in Context

Context descriptor fragment for an application's JDBC pool:

~~~xml
<Context>
    <Resource name="jdbc/OrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal:5432/orders"
              username="orders_app"
              password="VALUE_PROVIDED_BY_SECURE_CONFIG"
              initialSize="2"
              maxTotal="20"
              maxIdle="8"
              minIdle="2"
              maxWaitMillis="5000"
              testOnBorrow="true"
              validationQuery="SELECT 1"
              singleton="true"
              closeMethod="close" />
</Context>
~~~

This is an **illustrative fragment**, not a file to copy straight into production. `password` is only a placeholder; Tomcat does not automatically resolve arbitrary placeholder strings. Use a secret/configuration source implemented and verified for your system.

Key notes:

- `Resource.name="jdbc/OrdersDB"` is relative to `java:comp/env`.
- `type="javax.sql.DataSource"` **still** uses the `javax.sql` package on Tomcat 10.1; Jakarta migration did not alter Java SE JDBC APIs.
- `BasicDataSourceFactory` is Tomcat's bundled DBCP 2; `maxTotal`/`maxWaitMillis` belong to this pool.
- `singleton=true` means lookups of the resource return the same factory/context-managed instance; this **does not** mean one single Connection for all requests.
- `closeMethod="close"` asks Tomcat to invoke the zero-argument method on the resource when no longer needed. For Context `DataSource`s supporting DBCP 2's `AutoCloseable` and compatible default pools, Tomcat 10.1 provides default closing; declaring it explicitly makes policy easier to audit.
- If switching to `org.apache.tomcat.jdbc.pool.DataSourceFactory`, pool attributes differ (e.g., `maxActive`/`maxWait`); never copy DBCP 2 attributes verbatim into Tomcat JDBC pool.

### 3.2. Declaring dependencies in web.xml

`resource-ref` can be added to document the application's requirements:

~~~xml
<resource-ref>
    <res-ref-name>jdbc/OrdersDB</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
~~~

In Tomcat, when the Resource is already declared in Context, duplicating it in `web.xml` is not strictly required, yet keeping `resource-ref` is useful to document the deployment contract.

### 3.3. Looking up the DataSource in the application

~~~java
import javax.naming.InitialContext;
import javax.sql.DataSource;

DataSource ds = (DataSource) new InitialContext()
    .lookup("java:comp/env/jdbc/OrdersDB");
~~~

Lookup returns a DataSource. The lookup operation itself does not mean an open JDBC Connection is reserved for the request.

Never cache `InitialContext` or a Context-specific DataSource in a static cache surviving across redeploys in a shared classloader. When using `@Resource` injection or framework-managed injection, still understand who owns the resource.

## 4. Connections borrowed from a pool must be returned

This is the most critical cleanup layer at request level.

### 4.1. Proper Java pattern with try-with-resources

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long countOrders() throws SQLException {
        String sql = "SELECT COUNT(*) FROM orders";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                 connection.prepareStatement(sql);
             ResultSet rows = statement.executeQuery()) {

            if (rows.next()) {
                return rows.getLong(1);
            }
            return 0L;
        }
    }
}
~~~

`Connection.close()` on a pool-issued Connection typically **returns the lease to the pool** rather than immediately closing the physical socket. When the pool resource itself closes, the pool closes its physical connections per its implementation.

Every borrow must close completely inside `finally` or try-with-resources, even on timeouts, exceptions, or canceled requests.

### 4.2. What not to do

~~~java
// WRONG: holding a Connection long-term in a field/session.
static Connection sharedConnection;

// WRONG: running a statement without closing the borrowed connection.
dataSource.getConnection().createStatement().executeQuery("SELECT 1");

// WRONG: app closing a container-owned JNDI pool itself.
((AutoCloseable) dataSource).close();
~~~

A `Connection` should never be shared across concurrent requests by default. Never put a Connection/PreparedStatement into `HttpSession`, a singleton, or a static field expecting it to remain safe across reloads.

### 4.3. Transactions still open on stop

If a stop occurs while a transaction has neither committed nor rolled back:

- The application must enforce deadlines, statement/query timeouts, and cancellation handling.
- Cleanup must roll back or resolve transactions per policy.
- Stopping the pool can cause tasks currently holding connections to fail.
- Never rely on the pool itself to decide business commit semantics.

**Closing a connection does not replace transaction semantics.** Use an appropriate transaction manager/framework or explicit rollback when managing transactions manually.

## 5. Singleton Resource, closeMethod, and instantiation timing

Per Tomcat 10.1 documentation, `Resource` includes attributes such as:

| Attribute | Meaning |
|---|---|
| `name` | JNDI name relative to `java:comp/env` |
| `type` | Java type expected by the application |
| `auth` | `Container` or `Application` |
| `singleton` | If `true`, lookups return a single instance for this resource definition |
| `closeMethod` | Zero-argument method name to clean up a singleton |
| `scope` | `Shareable` or `Unshareable` per resource manager semantics |
| `factory` | Object factory used to create the resource |

`singleton` defaults to `true`. If `singleton=false`, `closeMethod` is ignored per configuration contract. Never set `singleton=false` thinking "then the pool does not need cleanup": each lookup can instantiate a separate instance, making teardown harder to manage.

### 5.1. When is a Resource actually created?

JNDI bindings are configured during Context startup, yet the factory may instantiate the object **upon first lookup**. Connection pools may also open connections per `initialSize`/implementation initialization behavior. Therefore:

- Context started does not prove every pool has opened connections.
- Pool active=0 does not prove the resource has not been created.
- Context startup succeeding does not guarantee the database is reachable if no Connection has ever been borrowed.
- Use a time-bounded readiness check to verify real dependencies.

### 5.2. closeMethod is not magic

Tomcat can only invoke a method that the resource/factory actually provides. For custom resource types, specify the right cleanup method and verify it truly frees resources.

~~~xml
<!-- Illustrative custom resource with a zero-argument close() method -->
<Resource name="service/ExternalClient"
          type="com.example.shared.ExternalClient"
          factory="com.example.tomcat.ExternalClientFactory"
          singleton="true"
          closeMethod="close" />
~~~

Do not copy this fragment without providing the factory/class in the right classloader. For custom factories, verify cleanup experimentally across reload and stop rather than trusting the XML attribute alone.

### 5.3. Avoid fake closeMethod values or accidentally leaving it blank

- `closeMethod="close"` only works when the object has a matching method.
- `closeMethod=""` can disable default cleanup for certain DataSources per Context docs.
- For resource types lacking a default closeMethod, Tomcat has no way to know how to close them automatically.
- If the method throws an exception, inspect logs and verify connections/threads were released.

Never dismiss a resource cleanup exception as harmless: it can leave an entire pool alive inside the JVM.

## 6. GlobalNamingResources and ResourceLink: ownership differs from Context

Tomcat has a **global** namespace at the `Server` level. A Resource declared in `GlobalNamingResources` does not appear automatically under `java:comp/env` in each webapp; a `ResourceLink` is required.

### 6.1. Declaring a Server-wide shared DataSource

Fragment in `$CATALINA_BASE/conf/server.xml`:

~~~xml
<GlobalNamingResources>
    <Resource name="jdbc/SharedReporting"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal:5432/reporting"
              username="report_reader"
              password="VALUE_FROM_SECURE_CONFIG"
              maxTotal="30"
              maxWaitMillis="5000"
              singleton="true"
              closeMethod="close" />
</GlobalNamingResources>
~~~

`closeMethod="close"` is declared explicitly on the global DBCP 2 resource to ensure pool cleanup on Server shutdown. Default `closeMethod` details between Context resources and global resources must be verified against your exact version/factory docs; **never assume every global DBCP 2 pool closes automatically without declaring and testing it**.

### 6.2. Context access via ResourceLink

In Context `/orders`:

~~~xml
<Context>
    <ResourceLink name="jdbc/Reports"
                  global="jdbc/SharedReporting"
                  type="javax.sql.DataSource" />
</Context>
~~~

In Context `/billing`, a different link name may be used:

~~~xml
<Context>
    <ResourceLink name="jdbc/SharedBillingReports"
                  global="jdbc/SharedReporting"
                  type="javax.sql.DataSource" />
</Context>
~~~

Application `/orders` looks up `java:comp/env/jdbc/Reports`; `/billing` looks up `java:comp/env/jdbc/SharedBillingReports`. Both link to the global resource.

**When a Context stops or reloads, that Context's ResourceLink is removed from its naming namespace, yet the global pool should not be closed.** The global pool may still serve other applications; the owner is Server, not the individual webapp looking it up.

### 6.3. When should you avoid sharing a global DataSource?

- Applications with differing trust levels that must not share database credentials.
- One application having burst loads that exhaust the shared pool and starve the rest.
- Need for independent secret rotation or independent release lifecycles.
- Need to attribute connection leaks and metrics accurately to an owner.
- Separate isolation, quota, tenant, or compliance requirements.

If shared, enforce pool capacity, DB privileges, and change workflows acceptable to all sharing apps. `ResourceLink` does not create independent per-app quotas.

## 7. Application-owned vs. container-owned resources: who closes what?

Practical distinction table:

| Resource/handle | Created by? | Closed by? | When |
|---|---|---|---|
| `Connection` borrowed from JNDI `DataSource` | Code calling `getConnection()` | **Borrowing code** calls `close()` | End of operation/transaction |
| Context JNDI `DataSource` | Tomcat `Resource`/factory | **Tomcat** per Context lifecycle | Context stop/reload/undeploy |
| Global JNDI `DataSource` | Tomcat `GlobalNamingResources` | **Tomcat Server** | Server lifecycle |
| `ResourceLink` | Context configuration | Tomcat unbinds per Context | Context stop |
| App-created `HikariDataSource` | App code/framework | App/framework | Bean destroy / Context stop |
| App-created `ExecutorService` | App code | App/framework | Stop accepting tasks then shutdown |
| JNDI `Mail Session` | Container/factory | Per factory/owner; do not assume close() | Per resource type |
| Custom JNDI object | Container/factory | Tomcat via `closeMethod` if declared/supported | When resource is no longer needed |
| App-created JMS client/consumer | App or framework | App/framework | Context stop or bean destroy |

Looking up a JNDI resource **does not make the application its owner** merely because the app stores the reference in a field.

### 7.1. Anti-pattern: accidentally closing a global DataSource

~~~java
// WRONG: DataSource may belong to Tomcat/Server or be shared.
DataSource shared = lookup("java:comp/env/jdbc/Reports");
((AutoCloseable) shared).close();
~~~

If this is a global resource linked by multiple Contexts, closing it inside one app's `contextDestroyed()` drops connections for all other apps.

### 7.2. Anti-pattern: failing to close app-created resources

~~~java
// WRONG: app creates an executor without shutting it down on Context stop.
ScheduledExecutorService scheduler =
    Executors.newScheduledThreadPool(4);
scheduler.scheduleAtFixedRate(this::poll, 0, 10, TimeUnit.SECONDS);
~~~

Surviving threads keep the old WebappClassLoader alive after reload, leaking both threads and Metaspace.

### 7.3. Do not blindly close "every object implementing close()"

Some objects expose `close()` while belonging to a different lifecycle. The right practice is not scanning via reflection to call close, but knowing the owner and cleanup contract.

## 8. What is Reload, and which resources are affected?

**Context Reload** tells Tomcat to stop and restart a web application at the same Context path. It is not a full JVM restart.

A reload can be triggered via Manager, `reloadable` configuration in development, or changes to watched resources.

### 8.1. High-level lifecycle

~~~mermaid
sequenceDiagram
    participant T as Tomcat Context
    participant A as App / Servlet listeners
    participant N as Context JNDI Resource
    participant G as Global Resource
    T->>A: Context running
    A->>N: Lookup DataSource and borrow Connection
    Note over T: Reload requested
    T->>A: Stop requests/tasks per lifecycle
    A->>A: Destroy app-owned clients/executors
    T->>N: Cleanup Context-owned Resource
    Note over G: Global Resource stays alive while Server runs
    T->>T: Create new Context/classloader generation
    T->>N: Configure/initialize new Context Resource
    T->>A: Initialize new application instance
~~~

Exact internal ordering in the container has multiple steps and depends on version/implementation. Never write code assuming all JNDI resources remain usable throughout `contextDestroyed()` or that all requests halt instantaneously when reload begins.

### 8.2. Resources that normally reset on reload

- Servlets/Filters/Listeners are destroyed and recreated.
- The old webapp classloader can be replaced, depending on reload sequence.
- Context JNDI namespace is rebuilt; Context resources may be cleaned up and recreated.
- Context-owned pools start a fresh generation.
- App-owned schedulers/clients must stop.
- GlobalNamingResources do not recreate themselves simply because one webapp reloaded.

### 8.3. What does NOT happen automatically

Reload **does not**:

- Restart the JVM or reset static objects in the Common classloader.
- Force arbitrary app-created threads to terminate safely.
- Reclaim unreturned Connections left open by buggy code.
- Close a shared global pool simply because one Context reloaded.
- Guarantee every user preserves their HTTP session; that depends on Session Manager/persistence.

Therefore test for resource leaks across **multiple** reloads, not just one.

## 9. How Redeploy differs from Reload

**Redeploy** usually removes the old deployment and deploys a new WAR/descriptor artifact. It can alter Resource configuration, libraries, version, Context metadata, and classloaders.

| Event | General impact | What to verify |
|---|---|---|
| Context Reload | Stop/start same Context | App-owned cleanup, old Context pool, thread leaks |
| WAR Redeploy | Undeploy and deploy version/metadata | Resource config, classloader, JNDI, sessions |
| Undeploy | Remove Context without starting a new one | Lingering connections/threads/JMX after stop |
| Parallel deployment | Multiple versions on same Context path | Separate lifecycle per version; shared vs. split resources |
| Server shutdown | Stop Contexts and Server components | Global pools, shutdown deadline, external dependencies |
| Process kill | Forced OS/JVM termination | No guarantee Java cleanup callbacks execute |

### 9.1. Does changing a Resource declaration require restarting Tomcat?

If the resource is declared in a Context descriptor and the Context is redeployed, the new Context resource definition can take effect when the Context reinitializes. If the resource is declared in `GlobalNamingResources` inside `server.xml`, Server-level config changes normally require restarting Tomcat per ops procedure rather than merely reloading a WAR.

Never edit `server.xml`, reload a Context, and assume the global DataSource changed.

### 9.2. Updating driver JARs across redeploys

For a Tomcat-managed JNDI DataSource, the JDBC driver normally needs to live in a classloader visible to the factory/container, such as `$CATALINA_BASE/lib`. A driver solely in `WEB-INF/lib` may fail to initialize properly under the object factory/JVM DriverManager in some setups.

To upgrade a JDBC driver placed in the Common classloader, redeploying the WAR alone will not replace classes already loaded into Common. Plan a Tomcat restart and test compatibility. Never mix multiple driver versions across Common and WAR without knowing classloading precedence.

## 10. Parallel deployment and per-version resources

Tomcat supports WAR names like `orders##v1.war`, `orders##v2.war`. Both serve Context path `/orders` while running as two distinct Context versions.

~~~text
/orders##v1  -> Context v1 -> Context Resource v1
/orders##v2  -> Context v2 -> Context Resource v2
           \                /
            -> Global Resource (if both link to it)
~~~

### 10.1. Two cases

**Separate Context Resources:** each version gets its own pool if each Context declares its own `Resource`. During overlap, total database connections can **nearly double** for identical maxTotal settings.

**Shared Global ResourceLink:** both v1 and v2 share one global pool. Pool count stays flat across versions, yet the two versions share capacity and credentials; verify schema backward compatibility.

### 10.2. Cleaning up the old version

Tomcat manages retiring older versions according to Host configuration and sessions. However, an old version may still hold active sessions/threads or resources to clean up; do not drop it too early while requests run, nor keep it indefinitely inflating pools/Metaspace.

Monitor:

- Active Context version count.
- Connection pool count per Context.
- Sessions still bound to the old version.
- Threads referencing the old classloader.
- Total DB connections across all nodes.
- Whether the old pool closes once the old version undeploys.

## 11. Tomcat Shutdown: order of responsibilities

When the process receives a stop signal or an administrator runs shutdown, multiple cleanup layers run:

~~~mermaid
flowchart TD
    A["Stop accepting new traffic"] --> B["Drain in-flight requests and jobs"]
    B --> C["Application lifecycle: Servlet/Filter/Listener destroy"]
    C --> D["Stop app-owned schedulers, HTTP/JMS clients"]
    D --> E["Context JNDI Resource cleanup"]
    E --> F["Server-global Resource cleanup"]
    F --> G["JVM exits"]
    B -. "Timeout/forced termination" .-> H["Callbacks not guaranteed"]
~~~

This diagram illustrates **operational order of responsibility**, not an absolute guarantee of Tomcat's internal callback sequence. Orchestrators or load balancers must coordinate readiness/draining with the JVM stop command.

### 11.1. Never use shutdown hooks to replace Servlet lifecycle

`Runtime.addShutdownHook` runs during normal JVM shutdown, yet **never runs when a single WAR reloads or undeploys**. If a hook retains an application classloader reference, it also causes a memory leak on redeploy.

For app-owned resources, use Servlet lifecycles or framework bean destroy hooks. Use JVM shutdown hooks only when the true lifecycle owner is the JVM itself and unregister them when needed.

### 11.2. SIGTERM and SIGKILL

- SIGTERM normally gives the process a chance for controlled shutdown.
- SIGKILL/forced kill executes zero Java cleanup logic.
- If Kubernetes `terminationGracePeriodSeconds` or a service manager timeout is too short, unfinished tasks get terminated mid-flight.
- Systems must remain safe under abrupt shutdown: transactions, queue acks, lock leases, idempotency, and retries must be designed independently.

Zero downtime is never guaranteed merely by calling `awaitTermination` inside a Listener.

## 12. Designing bounded stop/drain procedures

A sound shutdown flow typically includes:

1. Stop accepting new background tasks.
2. Drain the node from the load balancer or return readiness failure per strategy.
3. Wait up to a deadline for in-flight requests/transactions.
4. Cancel or finish scheduled jobs.
5. Close app-owned clients/consumers and executors.
6. Return all borrowed Connections.
7. Let the container close Context JNDI Resources.
8. If shutting down the whole JVM, let Server clean up global Resources.
9. Audit logs, metrics, remaining open connections, and deadline adherence.

### 12.1. Readiness vs. liveness

- **Liveness:** whether the process is still healthy/alive.
- **Readiness:** whether the instance can accept new traffic without errors.

During draining, readiness transitions to unready before the process stops. Verify how your ingress/sidecar/service discovery actually reacts instead of assuming readiness changes propagate instantaneously.

### 12.2. Budgets need explicit deadlines

Illustrative rollout budget:

~~~text
Termination grace period: 45 seconds

0–5s:      deregister/readiness + propagation
5–30s:     bounded in-flight requests/transactions
30–40s:    app-owned schedulers, clients, consumers stop
40–45s:    final cleanup and JVM exit margin
~~~

Numbers are illustrative. Real values depend on workload, orchestrator, database, and SLOs. If legitimate queries run 90 seconds, a 45-second deadline cannot make those transactions safe by itself; adjust timeouts or rollout strategy.

## 13. ServletContextListener for cleaning up app-owned resources

The snippet below illustrates an app **creating its own executor** while obtaining its DataSource via Tomcat-managed JNDI.

~~~java
package com.example.orders;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.sql.Connection;
import java.sql.Statement;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import javax.naming.InitialContext;
import javax.sql.DataSource;

@WebListener
public final class OrdersResourceLifecycle
        implements ServletContextListener {

    private final AtomicBoolean stopping = new AtomicBoolean();
    private ScheduledExecutorService scheduler;
    private DataSource dataSource;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        try {
            dataSource = (DataSource) new InitialContext()
                .lookup("java:comp/env/jdbc/OrdersDB");

            stopping.set(false);
            scheduler = Executors.newSingleThreadScheduledExecutor(task ->
                new Thread(task, "orders-report-job")
            );

            scheduler.scheduleWithFixedDelay(
                this::runHealthWork,
                10, 30, TimeUnit.SECONDS
            );
        } catch (Exception ex) {
            stopOwnedExecutor(event);
            throw new IllegalStateException(
                "Failed to initialize application resources", ex);
        }
    }

    private void runHealthWork() {
        if (stopping.get()) {
            return;
        }

        try (Connection c = dataSource.getConnection();
             Statement st = c.createStatement()) {
            st.setQueryTimeout(3); // Driver support must be verified.
            st.execute("SELECT 1");
        } catch (Exception ex) {
            // Record redacted metric/log; never log passwords/secret URLs.
        }
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        stopOwnedExecutor(event);
        dataSource = null;

        // DO NOT close() Tomcat-owned JNDI DataSource.
    }

    private void stopOwnedExecutor(ServletContextEvent event) {
        stopping.set(true);
        ScheduledExecutorService pool = scheduler;
        scheduler = null;

        if (pool == null) {
            return;
        }

        pool.shutdown();
        try {
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                pool.shutdownNow();

                if (!pool.awaitTermination(2, TimeUnit.SECONDS)) {
                    event.getServletContext().log(
                        "orders-report-job has not stopped");
                }
            }
        } catch (InterruptedException ex) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

### 13.1. Why doesn't the example call DataSource.close?

`dataSource` is a JNDI object obtained from Context; **Tomcat owns that resource**. The app only borrows/closes each `Connection`. When the Context stops, Tomcat handles cleanup according to the Resource definition and factory.

### 13.2. Limitations of this example

- If `Statement.setQueryTimeout` is unsupported by the driver, the task can hang in I/O; configure proper JDBC socket/connect and query timeouts.
- `shutdownNow` only interrupts/cancels tasks; it does not guarantee blocking I/O halts immediately.
- Cleanup callbacks can encounter resources already stopping; avoid performing new JNDI lookups late during teardown.
- If initialization creates multiple app-owned resources and fails halfway, clean up everything created so far instead of assuming `contextDestroyed` always runs.
- In production, prefer framework-managed schedulers/lifecycle managers rather than spawning ad-hoc threads everywhere.
- With multiple jobs, enforce metrics, backpressure, bounded concurrency, timeouts, and idempotency.

## 14. What if the application creates its own connection pool?

When code actually instantiates a pool, such as `HikariDataSource` or a `BasicDataSource` via an app constructor/factory (not container-managed JNDI), the application/framework itself must close it.

Conceptual example:

~~~java
public final class OwnedPoolComponent {
    private com.zaxxer.hikari.HikariDataSource pool;

    public void start() {
        com.zaxxer.hikari.HikariConfig cfg =
            new com.zaxxer.hikari.HikariConfig();

        cfg.setJdbcUrl("jdbc:postgresql://db.internal:5432/orders");
        cfg.setMaximumPoolSize(12);
        // Credentials must come from a protected secret source.
        pool = new com.zaxxer.hikari.HikariDataSource(cfg);
    }

    public void stop() {
        if (pool != null) {
            pool.close();  // Pool created by this component itself.
            pool = null;
        }
    }
}
~~~

This uses an external library API not bundled in JDK/Tomcat; use only when the dependency is configured.

If a framework manages the component (such as a Spring Bean with a destroy callback), avoid both calling `close` manually in a listener and letting the framework close it without understanding semantics. Pick **one clear owner** and **one cleanup point**.

### 14.1. Risk of accidentally creating two pools

If the same app declares a JNDI DataSource in Tomcat while also creating a Hikari pool in code for the same database:

- Total connections can double.
- Metrics mismatch when inspecting only one pool.
- Credential rotation and timeouts diverge.
- One pool closes while the other stays alive via an old classloader.
- Incident responders struggle to locate leak sources.

Inventory all datasources and enforce one clear ownership model per database/use case.

## 15. DriverManager, JDBC drivers, and classloader leaks

`DriverManager` is a JVM-wide registry. A JDBC driver loaded by WebappClassLoader and registered without deregistration can pin the old classloader after redeploy.

Tomcat has listeners/mechanisms to detect and clean up certain JDBC drivers on Context stop, yet applications should not rely entirely on container remediation.

### 15.1. Ownership rules

- Driver in `$CATALINA_BASE/lib` shared by container/pools: managed under Common/Server lifecycle.
- Driver loaded/registered by the app from `WEB-INF/lib`: the app may need to deregister its own driver.
- Never deregister a Common driver in use by other applications.
- Never assume closing a pool removes all registered drivers or static driver threads.

### 15.2. Example cleanup for webapp-owned drivers

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.sql.Driver;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Enumeration;

@WebListener
public final class WebappJdbcDriverCleanup
        implements ServletContextListener {

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ClassLoader owner = getClass().getClassLoader();
        Enumeration<Driver> drivers = DriverManager.getDrivers();

        while (drivers.hasMoreElements()) {
            Driver driver = drivers.nextElement();

            if (driver.getClass().getClassLoader() != owner) {
                continue;
            }

            try {
                DriverManager.deregisterDriver(driver);
            } catch (SQLException ex) {
                event.getServletContext().log(
                    "Could not deregister owned JDBC driver", ex);
            }
        }
    }
}
~~~

This only applies when the app genuinely owns those drivers and can see them through `DriverManager.getDrivers()`. DriverManager enforces caller/visibility filtering; verify real results via logs/heap dumps if a driver exhibits special behavior.

## 16. Threads, TCCL, and ThreadLocal after Context stop

An app-created background thread can hold:

- A Runnable/callback instantiated from a WAR class.
- A Thread Context ClassLoader (TCCL) pointing to the old WebappClassLoader.
- A `ThreadLocal` value whose class came from the WAR.
- A JDBC Connection or client retaining app classes/libraries.
- A Common-library registry/cache holding webapp objects.

~~~text
GC root: running Thread
  -> thread target / TCCL / ThreadLocalMap
  -> object or class from old WAR
  -> old WebappClassLoader
  -> metadata/JARs/heap of previous deployment
~~~

Thus "we closed the DataSource" is insufficient if a background thread remains alive. Tasks need lifecycle control, cancellation, and time bounds. `ThreadLocal.remove()` must run on the exact thread that called `set()`; one call inside `contextDestroyed` cannot clear values across all worker threads.

Tomcat provides leak-mitigation listeners like `JreMemoryLeakPreventionListener` and `ThreadLocalLeakPreventionListener`, though they cannot replace proper application cleanup.

## 17. Not all JNDI resources have a close API

Some JNDI resources are not pools:

| Type | Example | Lifecycle handling |
|---|---|---|
| `Environment` | Integer or config string | No connections/threads to close |
| `javax.mail.Session` / Jakarta Mail Session | Email client config | Session itself is not a client to close; any opened Transport must be closed |
| `DataSource` | JDBC pool | Return Connection after use; container manages pool |
| `ResourceLink` | Alias to global object | Never auto-close global object on app stop |
| Custom `ObjectFactory` | HTTP client, cache, remote connector | Has custom cleanup contract, possibly via `closeMethod` |
| JMS Connection/Consumer | Library-specific messaging resources | Close consumer/session/connection per API and owner |
| File/URL resource | URL or metadata | Depends on actual object; do not assume close |

Never assume every object is `(AutoCloseable)`. If a factory creates a singleton needing cleanup, consult the factory docs and configure `closeMethod` accordingly.

### 17.1. Custom factories can hold hidden resources

A custom factory can open sockets or spawn timers during the first lookup. If it returns a plain POJO with no close mechanism, those threads/sockets survive Context unload.

Checklist for custom factories:

- Does the object belong to Context or Global?
- Are factory/classes loaded by Common or WebappClassLoader?
- Are resources opened on factory init or on lookup?
- Is there a safe/idempotent zero-argument `close()`?
- Are `singleton` and `closeMethod` configured appropriately?
- Have repeated reloads/redeploys been tested to verify zero leftover threads/sockets?

## 18. Updating pool settings and rotating secrets

A DataSource can use username/password, URL, TLS certificates, and pool settings like `maxTotal`, `maxWaitMillis`, or `validationQuery`.

### 18.1. Context Resource

When modifying Context-specific Resource config, plan an appropriate reload/redeploy to instantiate the pool with new settings. Existing connections may still be borrowed until draining completes. Never edit XML and assume a running pool updates all attributes immediately.

### 18.2. Global Resource

Changing a Resource in `GlobalNamingResources` is normally a Server-level change requiring a Tomcat restart / rolling restart to apply reliably. Reloading a single WAR does not guarantee the global pool/credentials are recreated.

### 18.3. Database credential rotation

Safe procedure:

1. Create new credentials in the database/secret store per policy.
2. Update the config source, version, and permissions.
3. Rebuild/rotate the pool via a rollout at the true owner scope (Context or Server).
4. Run readiness queries and smoke tests.
5. Verify the new pool uses the new credentials and the old pool has zero borrowed connections.
6. Revoke old credentials only after every node has switched.
7. Cross-check DB sessions/logs and update runbooks.

Never log JDBC passwords in startup exceptions or dumps. Never delete old credentials before the last node finishes switching, or you will trigger an outage.

## 19. Tracking pools and calculating capacity

A pool opens multiple physical connections. Across multiple Tomcat nodes, Contexts, and WAR versions, total connections must be calculated against the deployment topology.

### 19.1. Capacity example

Suppose:

~~~text
4 Tomcat nodes
each node runs 2 active Context versions
each Context version has maxTotal = 20
each version has its own Context-local pool

Theoretical upper bound = 4 x 2 x 20 = 160 connections
~~~

If the database limits connections to 120, parallel deployment rollouts can exhaust connections even when steady state looked healthy beforehand. This is an illustrative config ceiling; actual connections depend on borrows, initialSize, pool implementation, and connection establishment.

If Context versions share **a single global pool per Tomcat node**, the calculation changes. Never double-count pools when ResourceLinks actually point to one global resource.

### 19.2. Key metrics

| Metric | Meaning |
|---|---|
| Active/borrowed connections | Connections currently in use |
| Idle connections | Reusable connections available |
| Waiters / borrow wait | Requests waiting for pool Connections |
| Creation/destruction count | Churn or reconnect rate |
| Validation failures | Stale/broken DB connections caught |
| Abandoned/suspect warnings | Unusually long borrows |
| DB session count | Database-side view |
| Housekeeping threads | Remaining pool/scheduler threads |
| Old WebappClassLoader count | Leak indicator across deploy generations |

Exact metric names depend on DBCP 2, Tomcat JDBC pool, JMX exporters, or APMs. Never assume identical MBean or field names across implementations.

### 19.3. Pool cleanup may not be instantaneous

After reload, DB connection counts may fall gradually depending on close timing, network timeouts, or database observation intervals. Yet **if they fail to drop across repeated redeploys**, hunt for leaked borrows, lingering threads, unclosed pools, or legitimate global pool traffic.

Never diagnose a leak solely because a global pool retains connections: that may be intended behavior.

## 20. Abandoned connections: rescue net, not a bug fix

Tomcat JDBC pool and DBCP 2 offer attributes to detect/terminate long-borrowed connections, with differing names and semantics.

Example for **Tomcat JDBC pool**, not DBCP 2:

~~~xml
<Context>
    <Resource name="jdbc/OrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal:5432/orders"
              username="orders_app"
              password="VALUE_FROM_SECURE_CONFIG"
              initialSize="2"
              maxActive="20"
              maxIdle="8"
              maxWait="5000"
              testOnBorrow="true"
              validationQuery="SELECT 1"
              logAbandoned="true"
              suspectTimeout="120"
              removeAbandoned="false"
              jmxEnabled="true"
              singleton="true"
              closeMethod="close" />
</Context>
~~~

### 20.1. Why not enable removeAbandoned carelessly?

A legitimate slow query can be treated as abandoned if the timeout is too low. Reclaiming an active connection mid-operation can break transactions and throw unexpected exceptions.

- Start with `suspectTimeout` to detect issues first (with matching logging/monitoring).
- Pick timeouts matching real workloads.
- Account for `logAbandoned` overhead when capturing stack traces.
- Pair with query/socket timeouts and proper Connection closing in code.
- Treat `removeAbandoned` as a temporary damage-limiter, not a replacement for proper cleanup.

## 21. Diagnosing errors caused by reload/redeploy

### 21.1. Symptom matrix

| Symptom | Possible cause | Check |
|---|---|---|
| New Context comes up yet DB connections double | Old pool still alive or parallel deployment versions active | Count pools per Context/version and node |
| Tomcat logs JDBC driver not deregistered | Old-classloader driver still in DriverManager | Check driver owner, classloader, cleanup |
| Context takes long to stop | Background tasks or queries not finishing | Thread dumps, transaction timeouts, listener logs |
| New Context hits `NameNotFoundException` | Wrong/unconfigured JNDI name or ResourceLink | Compare `java:comp/env` and Context descriptor |
| `ClassNotFoundException` for driver | Driver invisible to JNDI factory/Common | Check JAR placement and restart scope |
| `Cannot get a connection, pool exhausted` | Borrow leak, traffic spike, DB saturation | Active/idle/waiters and try-with-resources code |
| App A reload causes JDBC errors in B | A accidentally closed global DataSource | Check ResourceLink ownership and `close()` calls |
| Reload ignores new secret | Edited global Server resource yet only reloaded Context | Rolling restart at right owner scope |
| Metaspace climbs across redeploys | Old WebappClassLoader still reachable | Heap dump, Path to GC Roots |
| Old tasks hit DB after stop | Executor was never shut down | Thread dump, listener/`contextDestroyed` |
| Startup fails after editing pool properties | Mixed DBCP 2 and Tomcat JDBC pool factories/attributes | Check pool factory and config reference |
| Connections fail after rollback | Backward-incompatible schema/credential change | Release/change records and DB migrations |

### 21.2. Reading logs along a timeline

Collect:

- Deploy/reload/undeploy timestamps.
- Context path and version.
- JNDI Resource name and factory type.
- Listener `contextInitialized`/`contextDestroyed` logs.
- Pool/JDBC driver errors and DB reachability.
- Pool counts before/after.
- Thread counts and heap/Metaspace.
- Ingress/orchestrator deadlines.

Never record passwords, full JDBC URLs containing secrets, or session tokens in logs or tickets.

## 22. Diagnosing with thread dumps and heap dumps

When JDK tools are available in a managed environment:

~~~bash
jcmd <PID> Thread.print -l
jcmd <PID> VM.metaspace
jcmd <PID> VM.classloaders
~~~

Supported `jcmd` commands vary by JDK; check `jcmd <PID> help`.

If suspecting a classloader leak and authorized to take a heap dump:

~~~bash
jcmd <PID> GC.heap_dump /secure-diagnostics/tomcat-resources.hprof
~~~

Heap dumps can contain credentials, sessions, customer data, and sensitive objects. Control access permissions, retention, and performance/pause impact strictly.

### 22.1. Path to GC Roots

In Eclipse Memory Analyzer or equivalent tools:

1. Locate `WebappClassLoaderBase`/`ParallelWebappClassLoader` instances belonging to stopped Contexts.
2. Inspect driver, scheduler, pool, ThreadLocal, or custom client instances.
3. Trace strong reference chains back to GC roots.
4. Separate valid global resources from stale Context instances.
5. Identify the code or registry holding the reference.
6. Fix at the right owner and retest across multiple redeploy cycles.

Do not inspect one heap snapshot while multiple Contexts are legitimately running and label all classloaders as leaks.

### 22.2. Caution regarding internal cleanup ordering

If logs show `contextDestroyed` running while a JNDI lookup already fails, do not jump to blaming Tomcat. Container lifecycles involve multiple steps, and applications should not rely on fresh JNDI lookups inside teardown callbacks. Keep references acquired while the Context was running, stop app-owned tasks early, return Connections promptly, and let Tomcat manage its own pools.

## 23. Kubernetes, systemd, and VMs: impact on resource lifecycle

### 23.1. Kubernetes

For containerized Tomcat:

- Readiness probes must reflect ability to accept requests.
- `preStop`/termination grace periods must coordinate with draining, though exact traffic cutover ordering is never guaranteed.
- SIGTERM gives the JVM a graceful shutdown chance; hitting the deadline triggers SIGKILL.
- DB pools can lose connections abruptly; applications must handle transaction retries/recovery safely.
- During rolling updates, old Pods and new Pods hold pools concurrently for a window.

When configuring `maxSurge`, budget peak connections across **old + new Pods**, not just steady-state replica count.

### 23.2. systemd or service managers

Check stop timeouts, signal policies, and when the service manager forces process termination. Never raise timeouts indefinitely to mask hung tasks; instead set proper I/O and cleanup timeouts.

### 23.3. Traditional VMs / bare-metal servers

Even without an orchestrator, deployment scripts must:

- Drain the node from the load balancer.
- Wait with a bounded timeout for in-flight requests to finish.
- Stop/redeploy or restart at the right scope.
- Verify health checks, DB metrics, and logs.
- Roll back artifacts/configs on error.

## 24. Modifying shared resources in multi-application systems

A shared global pool saves connections, yet tightens operational coupling.

### 24.1. Example risks

~~~text
/orders -> ResourceLink jdbc/SharedReporting
/billing -> ResourceLink jdbc/SharedReporting

Operator edits credentials or maxTotal on the global pool
        |
        +-- Can impact both /orders and /billing
~~~

If one app calls `close()` on the global DataSource, the other fails immediately. If an operator restarts Tomcat to modify a global Resource, every Context in the instance is affected.

### 24.2. Change policy

- Only server/platform operators manage shared pools.
- All application owners review schema/capacity/credential changes together.
- Never allow a single WAR to alter shared pool lifecycles.
- Use canary/rolling restarts per node.
- Define quotas/capacity, timeouts, DB permissions, and dedicated monitoring.
- When strong isolation is needed, split DataSources or instances instead of sharing ResourceLinks.

## 25. Lab exercise: observing resource lifecycle across three events

Lab uses Tomcat 10.1, Java 17/21, test PostgreSQL or equivalent DB. Never use production DBs or real secrets.

### Step 1. Prepare two applications

Create:

- `orders.war`: Context-local JNDI `jdbc/OrdersDB` and endpoint `/orders/health/db`.
- `billing.war`: uses `ResourceLink` to global `jdbc/SharedReporting`.
- A lab endpoint returning only DB reachability and request ID, never passwords or sensitive metadata.
- A `ServletContextListener` with an app-owned scheduled executor and cleanup as in Section 13.

### Step 2. Measure baseline

Record:

~~~text
Tomcat PID:
Contexts: /orders and /billing
OrdersDB pool: active / idle / total
SharedReporting pool: active / idle / total
DB connection count:
Application threads:
WebappClassLoader count:
Time:
~~~

If pools initialize lazily, hit the endpoints to borrow Connections before recording the baseline.

### Step 3. Reload /orders

Using Tomcat Manager in the lab or an approved workflow, reload `/orders`.

Verify:

1. `contextDestroyed` runs on the old Context under normal lifecycle.
2. Old app-owned scheduler stops.
3. Context-local pool cleans up per Resource lifecycle.
4. `/orders` reinitializes and borrows Connections from the new pool.
5. Global pool used by `/billing` keeps operating normally.
6. No lingering old classloaders or threads remain.

### Step 4. Redeploy /orders with a new version

Replace `orders.war` with test v2 while keeping Context resource config. Verify:

- Pool lifecycle behaves as designed.
- No Connections from v1 remain unintentionally held.
- Version/Context path matches expectations.
- App does not close the JNDI DataSource itself.
- No warnings appear about v1 JDBC drivers/threads.

### Step 5. Test accidentally closing the pool in an isolated lab

Only in an isolated environment, write a **flawed** variant calling `close()` on the shared global DataSource from `/billing`. Observe how other apps sharing the pool are disrupted, then **remove the anti-pattern** and restore the pool.

Never run this destructive test on shared staging or production. If restricted, use a unit test/mock of the owner contract instead of closing a live pool.

### Step 6. Test full JVM shutdown

Drain the lab node from any load balancer and stop Tomcat normally. Verify:

- App-owned threads exit.
- Context-local pool closes.
- Global pool closes at Server lifecycle per `closeMethod` and factory.
- DB sessions drop within expected timing.
- Logs show no abnormal stop timeout or leak warnings.

### Step 7. Test forced shutdown

In the lab only, kill the process without a graceful period. Expect Java cleanup **not to be guaranteed**; the DB eventually drops broken connections per TCP/DB timeouts. Business logic must tolerate incomplete operations cleanly.

### Step 8. Comparison table

| Test | Before | After | PASS if |
|---|---|---|---|
| Context-local pool after reload | Record metric | Record metric | Old pool holds no unintended connections |
| App-owned executor | Thread count | Thread count | Old threads vanish |
| Global pool when /orders reloads | Record state | Record state | Other apps keep running |
| Parallel deployment | Pool count | Pool count | Total connections stay within budget |
| Redeploy v2 | Old version resources | New version resources | No old classloader retained |
| Server shutdown | DB sessions | DB sessions | Context and global cleanup succeed |
| Forced kill | Record failure | Record recovery | System recovers consistently |
| Secret rotation | Credential version | New version | No unplanned connection drops |

## 26. Production checklist before reload, redeploy, or restart

### Ownership and configuration

- [ ] Resource inventory classified by JVM/Server/Context/application/request.
- [ ] Every DataSource has a clear owner, factory, and lifecycle scope.
- [ ] Context-local Resources have suitable `singleton` and `closeMethod`.
- [ ] Global resources have proper `ResourceLink`s and Server-level cleanup rather than per-webapp cleanup.
- [ ] Never close container-managed DataSources inside listeners/beans.
- [ ] App-owned pools/executors/clients have destroy callbacks.
- [ ] JDBC drivers in Common/Webapp managed in the right classloader.
- [ ] Never mix DBCP 2 and Tomcat JDBC pool attributes.

### Application code

- [ ] `Connection`, `Statement`, and `ResultSet` closed via try-with-resources.
- [ ] Never store Connections in static fields, singletons, or HTTP sessions.
- [ ] Background tasks enforce deadlines, cancellation, I/O timeouts, and cleanup.
- [ ] Never use JVM shutdown hooks to replace Context lifecycle.
- [ ] ThreadLocals removed on the exact owning thread; executors do not retain old TCCLs.
- [ ] Partial startup failures clean up any already-created resources.
- [ ] Avoid fresh JNDI lookups during shutdown when handles already exist and lifecycle is ending.
- [ ] Never log JDBC passwords, secrets, session tokens, or full heap dumps.

### Rollout and operations

- [ ] Total Connections budgeted across nodes × versions × pools.
- [ ] Readiness/drain windows give requests/transactions sufficient time.
- [ ] Context Resource edits paired with reload/redeploy plans.
- [ ] Global Resource edits paired with restart/rolling restart plans.
- [ ] Credential rotation never revokes old secrets prematurely.
- [ ] Health checks actually test borrowing/returning a connection where appropriate.
- [ ] Active/idle/waiters, DB sessions, thread counts, and Metaspace are monitored.
- [ ] Alerts watch for leftover old pools/drivers/threads after redeploy.
- [ ] Rollback plans cover artifacts, configs, and DB compatibility.
- [ ] Tested graceful stop and documented forced-kill limitations.

## 27. Target outcomes after this lesson

After this lesson, learners should be able to:

1. Distinguish lifecycles of JDBC Connections, DataSource pools, JNDI Resources, ResourceLinks, and app-owned executors.
2. Explain why a JNDI lookup does not imply application ownership of the resource.
3. Configure Context Resources with appropriate `singleton` and `closeMethod`.
4. Declare global DataSources in `GlobalNamingResources` and link them via `ResourceLink` without closing shared pools accidentally.
5. Use try-with-resources to return JDBC Connections, Statements, and ResultSets.
6. Clean up app-owned resources via ServletContextListener/framework lifecycles.
7. Analyze differences among reload, redeploy, parallel deployment, and full server shutdown.
8. Estimate connection growth when multiple versions/nodes run concurrently.
9. Detect classloader leaks, thread leaks, and JDBC driver leaks on Context stop.
10. Design draining, secret rotation, metrics, lab tests, and operational runbooks for resource changes.

Core principle: **borrow a resource, return the handle on time; create a resource, take responsibility for closing it; use a Tomcat-managed resource, let Tomcat close it within its proper scope.** Above all, one Context stopping has no business arbitrarily terminating a global resource still serving other Contexts.

## References

- [Apache Tomcat 10.1 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html): namespaces, Context Resources, GlobalNamingResources, and ResourceLink.
- [Apache Tomcat 10.1 — Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): Resource/closeMethod/singleton, Context reload, and parallel deployment.
- [Apache Tomcat 10.1 — GlobalNamingResources Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/globalresources.html): global Resource lifecycle and closeMethod.
- [Apache Tomcat 10.1 — JNDI DataSource Examples](https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html): connection pools and DriverManager.
- [Apache Tomcat 10.1 — Tomcat JDBC Connection Pool](https://tomcat.apache.org/tomcat-10.1-doc/jdbc-pool.html): Tomcat JDBC pool, timeouts, JMX, abandoned/suspect connections.
- [Apache Tomcat 10.1 — Host Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): autoDeploy, deployment lifecycle, and Host.
- [Apache Tomcat 10.1 — Cluster How-To](https://tomcat.apache.org/tomcat-10.1-doc/cluster-howto.html): session/cluster behavior during rolling upgrades.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): ServletContextListener and application lifecycle.
- [Java SE 17 — AutoCloseable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html): try-with-resources and close semantics.
