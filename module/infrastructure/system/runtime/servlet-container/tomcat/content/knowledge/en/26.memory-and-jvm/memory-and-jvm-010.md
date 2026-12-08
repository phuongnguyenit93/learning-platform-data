# Background Threads, `ThreadLocal`, and Libraries That Leak Resources

A Java web application running in **Apache Tomcat** can be redeployed without restarting the entire JVM. Tomcat stops the old Context and creates a new `WebappClassLoader` for the newly deployed WAR. In theory, once no references point to the old WAR's code, objects, and resources, the garbage collector (GC) can reclaim them. In practice, an unstopped **background thread**, a **`ThreadLocal`** value on a worker thread, a **JDBC driver**, an MBean, or a callback in a shared library can retain references to the **old `WebappClassLoader`**.

After several redeployments, the service may still return HTTP 200 while Metaspace, heap, native memory, thread counts, file descriptors, or DB connections climb steadily. Worse still, a job from an older WAR version may keep running and writing data using outdated business logic. This is the kind of incident that raising `-Xmx` or scheduling periodic JVM restarts rarely solves at the root.

This lesson focuses on three common resource-retention sources in a servlet container lifecycle: **background threads and Executors**, **`ThreadLocal`/MDC/TCCL**, and **libraries registering or creating resources without cleanup**. The goal is to understand **which GC root retains objects**, identify **who owns each resource**, implement proper **startup/shutdown lifecycles**, and verify that a WAR can stop and redeploy without leaving behind old code or stale data.

> Servlet examples use `jakarta.servlet.*` (for Tomcat 10+). For Tomcat 9 use `javax.servlet.*`. Tomcat leak detection/cleanup details and resource-closing APIs vary across Tomcat, JDK, and library versions; always verify against your running version before applying to production.

## 1. GC Works Properly, Yet the Classloader Stays Retained

Java GC reclaims objects **no longer reachable from GC roots**. If an object is no longer needed by the application yet remains reachable through a live thread, a static registry in a parent classloader, a JNI reference, or a JVM management structure, GC cannot arbitrarily collect it.

In Tomcat, the typical sequence is:

1. WAR version A deploys with `WebappClassLoader` A.
2. During initialization, A creates a scheduler, listener, or registers a callback into a JVM-lifetime registry.
3. A is undeployed; Tomcat stops Context A and deploys version B.
4. Unstopped threads/callbacks still hold objects/classes loaded by `WebappClassLoader` A.
5. GC sees A still reachable from a GC root and cannot reclaim that loader.
6. Across repeated redeployments, B, C, D… appear while several old loaders remain alive.

~~~mermaid
flowchart TD
    ROOT[GC root: live Thread or JVM registry] --> REF[Live reference]
    REF --> OBJ[Object from WAR A]
    OBJ --> CLS[Class loaded by WebappClassLoader A]
    CLS --> OLD[Old WebappClassLoader A]
    OLD --> META[Classes, metadata, and object graph]
    NEW[New WebappClassLoader B] -.-> |Cannot clear reference A| OLD
~~~

**Static fields inside a WAR class do not cause permanent leaks on their own**: if neither `WebappClassLoader` nor its classes are reachable anymore, the whole graph can be collected. Leaks happen when **an object outliving the WAR** holds a backward reference into a WAR class or object.

### 1.1. Distinguishing Symptoms

| Type | Example | Symptoms |
|---|---|---|
| Heap object retention | `ThreadLocal` retaining request objects; cache never evicting | Post-GC heap live set rises |
| Classloader/Metaspace retention | Background thread pinning old WAR classes | Multiple old `WebappClassLoader`s, Metaspace rises |
| Native/thread leak | Unclosed threads, direct buffers, socket handles | Thread count, RSS, file descriptors rise |
| External resource leak | JDBC pool, HTTP client, queue consumer staying connected | DB sessions or external connections fail to drop |
| Logical stale worker | Old-version job still running post-redeploy | Duplicate jobs, data written by stale code |

One incident can combine multiple types simultaneously. For example, an unstopped scheduler can pin loader A while also holding an HTTP client with its connection manager and queued scheduled tasks.

## 2. Context Lifecycle and Cleanup Timing

Simple lifecycle timeline:

~~~mermaid
sequenceDiagram
    participant T as Tomcat JVM
    participant A as Webapp Context A
    participant R as App-owned Scheduler/SDK
    participant B as Webapp Context B
    T->>A: Deploy WAR A
    A->>R: Create and register resources
    T->>A: Stop/undeploy
    A->>R: Cancel, close, unregister, await
    Note over R: If cleanup is skipped, reference A stays alive
    T->>B: Deploy WAR B
    B->>R: New resource may collide with A
~~~

Tomcat invokes lifecycle hooks per Servlet/Context rules, including `ServletContextListener.contextDestroyed()` on Context stop. Frameworks like Spring also expose bean destroy hooks. You cannot leave all cleanup to the container: Tomcat does not know the semantics of custom jobs, cloud SDKs, message consumers, or file watchers created by your app.

| Resource | Typical owner | How to terminate |
|---|---|---|
| WAR-created `ScheduledExecutorService` | Webapp | Cancel futures, shutdown, await termination |
| Per-request `ThreadLocal` | Setting code/Filter/Callback | `remove()` in `finally` on the exact thread |
| Tomcat-managed JNDI `DataSource` | Tomcat Context/factory | Container stops pool; app still must return `Connection`s |
| WAR-created connection pool | Application/DI container | Close pool on bean destroy/Context stop |
| HTTP/gRPC/queue consumer SDK | Component creating SDK | Close/dispose/shutdown per library API |
| `WatchService`/Timer/metrics exporter | Application | Stop tasks, close resources, unregister |
| MBean/listener in JVM registry | Registering component | Unregister the exact created registration |
| Tomcat Connector or shared `Executor` | Server/Tomcat | WARs must never shut down shared container resources |

Rule: **whoever creates or registers a resource must provide a matching close/unregister path and prove cleanup works**. Never shut down another WAR's or Tomcat's server-wide shared resources.

### 2.1. Cleanup Is Also Business Logic

Stopping a job affects in-flight tasks: unacknowledged queue messages, outgoing payment requests, uncommitted transactions, or half-written uploads. Therefore shutdown requires **quiescing** (rejecting new work), cancellation/deadlines, completion/recovery logic, and idempotency. Never kill threads abruptly and assume data stays consistent.

## 3. Why Does a Background Thread Pin `WebappClassLoader`?

A live `Thread` can retain an old loader via multiple paths:

- `Thread.contextClassLoader` (TCCL) inherited or set to `WebappClassLoader` A.
- `Runnable`/`Callable` target whose class resides in WAR A.
- Delayed task queue holding lambdas/method references capturing A's beans or services.
- `ThreadLocalMap` retaining values loaded from WAR A.
- Active call stack frames executing A's code or library callbacks.

~~~text
GC Root
  -> Live Thread "orders-refresh-1"
       -> contextClassLoader: WebappClassLoader(A)
       -> Runnable target: OrdersRefreshJob (loaded by A)
       -> OrdersService -> HTTP client -> active sockets
       -> ThreadLocalMap -> RequestContext from A
~~~

**Merely resetting TCCL to the system classloader is insufficient** if the `Runnable` or thread-local value still references classes from A. Conversely, altering TCCL carelessly can break `ServiceLoader`, JDBC, JNDI, or provider discovery.

### 3.1. Thread Context ClassLoader

Many Java frameworks use TCCL to locate SPI providers and resources:

~~~java
ClassLoader current =
    Thread.currentThread().getContextClassLoader();
System.out.println(current);
~~~

If a thread spawns while its parent carries the WAR's TCCL, it inherits that context classloader per `Thread`/`ThreadFactory` rules. A thread surviving undeploy keeps the old loader alive even if business logic no longer handles requests.

**TCCL is not an ownership mechanism.** The durable fix is terminating tasks, releasing callbacks/resources, and joining/awaiting the thread. Change TCCL only with a clear reason and tested library discovery.

## 4. Background Task Patterns Prone to Leaking

### 4.1. Spawning `Thread`s with No Stop Point

Pattern to avoid:

~~~java
new Thread(() -> {
    while (true) {
        pollQueue();            // May block indefinitely.
        refreshCache();
    }
}, "orders-background").start();
~~~

This holds no reference to stop, has no deadline, ignores interruption, and likely retains WAR beans. Every redeploy leaves behind another stale worker. If `pollQueue()` throws and retries tightly, it also spikes CPU/logs.

`setDaemon(true)` **does not** cause the thread to stop when a Context undeploys; daemon status only governs whether the JVM can exit when no non-daemon threads remain. Both daemon and non-daemon threads pin classloaders and resources.

### 4.2. `Timer`, `ScheduledExecutorService`, and Task Queues

A `Timer` owns a dedicated thread; omitting `cancel()` leaves it running post-deploy. For `ScheduledExecutorService`:

- Retain the `ScheduledFuture<?>` reference so you can cancel it.
- Keep scheduled tasks bounded and avoid unintended overlapping runs.
- On stop, reject new tasks, cancel tasks, and shut down the executor.
- Await termination for a **bounded** time; log an error if tasks fail to stop.
- Ensure I/O inside tasks uses timeouts and supports closing/cancellation.
- With `ScheduledThreadPoolExecutor`, `setRemoveOnCancelPolicy(true)` helps purge cancelled delayed tasks sooner.

Calling `shutdownNow()` sends interrupts and returns queued tasks; it **cannot guarantee** a task blocked inside a driver, socket, native call, or lock stops. Task code must cooperate with cancellation.

### 4.3. `CompletableFuture` and the Common Pool

~~~java
CompletableFuture.runAsync(() -> performBackgroundWork());
~~~

When no `Executor` is passed, async operations typically execute on `ForkJoinPool.commonPool()` per JDK rules; that pool lives for the entire JVM, outside WAR lifecycles. Any task/callback retaining beans, TCCL, or objects from an old deploy keeps the old loader alive until completion.

For webapp tasks, supply an app-owned `Executor` with bounded queues/concurrency and clean shutdown. If work must survive redeploys, offload it to a durable external job/queue service rather than an unbounded common pool.

### 4.4. Libraries Spawning Threads Internally

An app can leak threads without calling `new Thread()`. Examples:

- HTTP client connection pools/reapers, Netty/gRPC event loops.
- Kafka/RabbitMQ consumers, schedulers, cache refreshers.
- File watchers, async logging appenders.
- Metrics/tracing SDK exporters and background flushers.
- JDBC driver cleanup/housekeeping threads.

Termination methods may be `close()`, `shutdown()`, `dispose()`, or stopping a container bean depending on **library version**. Never assume all SDKs share identical cleanup APIs.

## 5. `ThreadLocal`: When Request Data Outlives the Request

`ThreadLocal<T>` stores per-**thread** state, not per-HTTP-request state. Tomcat reuses worker threads across requests; if a request calls `set()` without `remove()`, the value persists when that worker handles subsequent requests.

Broken example:

~~~java
public final class CurrentUser {
    public static final ThreadLocal<String> ID = new ThreadLocal<>();
}

// Request A runs on worker 7:
CurrentUser.ID.set("alice");
processOrder();
// Missing CurrentUser.ID.remove() before worker handles request B.
~~~

Consequences:

1. Request B can read user/tenant A's context, causing corrupted audits or data leaks.
2. Large objects/sessions/contexts stay reachable in the thread's map, preventing timely heap reclamation.
3. If the Tomcat worker survives across redeploys and the value belongs to an old WAR, it pins the old `WebappClassLoader`.

### 5.1. Weak Keys Do Not Mean Weak Values

In HotSpot's implementation, `ThreadLocalMap.Entry` holds a weak reference to the `ThreadLocal` key, yet holds the value via a **strong reference** until the entry is expunged by map cleanup.

~~~mermaid
flowchart TD
    T[GC Root: Tomcat worker Thread] --> M[Thread.threadLocals]
    M --> E[ThreadLocalMap.Entry]
    E -.->|Weak| K[ThreadLocal key]
    E -->|Strong| V[Context object loaded by WAR A]
    V --> L[Old WebappClassLoader A]
~~~

Even after the key is GC'd and becomes stale, the value can linger until the map scans/expunges entries. Marking the key `static final` does not replace value cleanup. `remove()` affects **only the calling thread**, not all JVM threads.

### 5.2. Proper `try/finally` Pattern

~~~java
public final class RequestActor {
    private static final ThreadLocal<String> CURRENT = new ThreadLocal<>();

    public static void withActor(String actorId, Runnable work) {
        String previous = CURRENT.get();
        try {
            CURRENT.set(actorId);
            work.run();
        } finally {
            // Preserve nested scopes if present.
            if (previous == null) {
                CURRENT.remove();
            } else {
                CURRENT.set(previous);
            }
        }
    }

    private RequestActor() {}
}
~~~

In Filters and callbacks, call `set()` before work and `remove()` inside `finally`. For nested scopes, restore previous values as shown above. Never store `HttpServletRequest`, `HttpSession`, JDBC `Connection`, full security principal graphs, or request bodies in `ThreadLocal` when a tiny correlation ID suffices.

### 5.3. `InheritableThreadLocal` Is Not a Request Context Propagator

`InheritableThreadLocal` copies values only when a **child thread is created**; it does not safely update per request inside thread pools. A pool thread created during request A later serving request B still carries stale data. That poses a severe security risk for MDC, tenant IDs, and security contexts.

Never turn on `InheritableThreadLocal` just to "fix missing request IDs in async." Explicitly capture and clean up context inside each executed task.

## 6. MDC, Logging Contexts, and Security Contexts

SLF4J MDC, Log4j `ThreadContext`, and security framework contexts bind to threads. Without cleanup, subsequent requests log another user's/tenant's request ID.

Jakarta Servlet Filter example using SLF4J:

~~~java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import org.slf4j.MDC;
import java.io.IOException;

public final class CorrelationFilter implements Filter {
    @Override
    public void doFilter(ServletRequest req, ServletResponse resp,
                         FilterChain chain)
            throws IOException, ServletException {
        // In practice obtain ID created/normalized by a trusted edge.
        String requestId = resolveRequestId(req);
        try (MDC.MDCCloseable ignored =
                 MDC.putCloseable("requestId", requestId)) {
            chain.doFilter(req, resp);
        }
    }

    private String resolveRequestId(ServletRequest req) {
        // Illustrates cleanup only, not a full trust boundary.
        return java.util.UUID.randomUUID().toString();
    }
}
~~~

On Tomcat 9, imports use `javax.servlet.*`. `MDC.putCloseable` clears that key upon leaving scope, though it does not clear `ThreadLocal`s owned by other libraries.

**Do not wait until `contextDestroyed()` to call `remove()`.** Destroy listeners often run on a completely different thread; calling `remove()` there only touches the lifecycle thread's map, leaving request workers dirty. Cleanup belongs right where values are set.

## 7. Async and Executors: Set and Clear Context on the Executing Thread

MDC and `ThreadLocal` do not propagate reliably across `CompletableFuture`, executor tasks, timer callbacks, async Servlets, or HTTP client callbacks.

~~~text
Tomcat worker A:
  Filter sets requestId=R1
  Service submits async task
  Filter finally -> removes MDC on worker A

Executor worker B:
  Runs task without automatically having requestId R1
~~~

A clean pattern captures **only the minimal immutable data**, never the entire `ServletRequest`:

~~~java
String correlationId = obtainRequestId(request);
executor.execute(() -> {
    try (MDC.MDCCloseable ignored =
                 MDC.putCloseable("requestId", correlationId)) {
        handleAsyncOperation();
    }
});
~~~

With nested tasks or multi-key MDCs, copy/restore contexts cleanly so executor workers never retain stale entries. `DispatcherType.ASYNC` on a Servlet Filter covers only **corresponding async dispatches**, not arbitrary callbacks run by executors.

For Servlet async:

- Use `AsyncListener` to handle complete/timeout/error transitions.
- Store minimal context in request attributes where appropriate instead of retaining entire requests in long-lived `Runnable`s.
- Enforce cancellation and cleanup on client disconnects or Context stops.
- Prevent tasks from prior deployments from writing data indefinitely post-redeploy.

## 8. A Scheduler with Clear Lifecycle in `ServletContextListener`

Example creating a bounded scheduler per Context, canceling tasks, and awaiting termination in `contextDestroyed()`:

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Level;
import java.util.logging.Logger;

@WebListener
public final class RefreshSchedulerListener implements ServletContextListener {
    private static final Logger LOG =
            Logger.getLogger(RefreshSchedulerListener.class.getName());

    private ScheduledThreadPoolExecutor scheduler;
    private ScheduledFuture<?> refreshTask;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        AtomicInteger sequence = new AtomicInteger();
        ThreadFactory factory = runnable -> {
            Thread t = new Thread(
                runnable, "orders-refresh-" + sequence.incrementAndGet());
            // Daemon flag does not fix memory leaks.
            t.setDaemon(false);
            return t;
        };

        scheduler = new ScheduledThreadPoolExecutor(1, factory);
        scheduler.setRemoveOnCancelPolicy(true);
        refreshTask = scheduler.scheduleWithFixedDelay(
            this::refreshSafely, 5, 60, TimeUnit.SECONDS);
    }

    private void refreshSafely() {
        if (Thread.currentThread().isInterrupted()) {
            return;
        }
        try {
            // Short demo; replace with logic enforcing DB/HTTP timeouts.
            Thread.sleep(200);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } catch (Exception e) {
            LOG.log(Level.WARNING, "Refresh failed", e);
        }
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (refreshTask != null) {
            refreshTask.cancel(true);
        }
        if (scheduler == null) {
            return;
        }
        scheduler.shutdownNow();
        try {
            if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
                LOG.severe("Refresh thread did not stop before deadline");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            LOG.warning("Interrupted during scheduler shutdown");
        }
    }
}
~~~

This is **lifecycle illustration code**, not a complete production scheduler. Note:

- `shutdownNow()` only signals interrupt; tasks blocked on non-interruptible I/O may keep running.
- Configure connect/read/query timeouts and close SDKs/sockets to unblock threads.
- `awaitTermination` uses a finite deadline; log/alert on failure rather than faking a clean shutdown.
- `scheduleWithFixedDelay` halts future runs if an unchecked exception escapes; add proper error handling/logging without swallowing fatal `Error`s.
- One scheduler per webapp/instance **does not make a job run once per cluster**; use distributed leader election/job scheduling if singleton execution is required.
- `ThreadFactory` can inherit TCCL from creation context; stopping threads cleanly is primary, rather than relying on TCCL tweaks.

### 8.1. Shutdown Order May Need Customization

Typical order: mark stopping → stop accepting new tasks → cancel timers/subscriptions → close dependencies to unblock I/O → shut down executors and await → unregister registries. An SDK may need connections closed **before** joining threads blocked on those sockets. Stop hooks must be **idempotent**: safe even if initialization failed partway or resources already closed.

Never hold database transactions open while waiting on scheduler shutdown. For jobs with business side effects, design acknowledgments, idempotency, and recovery to avoid duplicate work across redeploys.

## 9. `ThreadLocal` Is Not the Only Classloader Leak

JVM-lifetime registries can hold callbacks registered by a webapp:

~~~text
GC Root
  -> Global registry in parent classloader
     -> listener / MBean / callback from WAR A
        -> app service
           -> WebappClassLoader A
~~~

Examples:

- `MBeanServer` holding an unregistered app MBean.
- Static maps in Common-classloader libraries holding WAR callbacks/beans.
- Async logging appenders or metrics exporters with app workers.
- Cache managers/file watchers holding unregistered listeners.
- JDBC `DriverManager` holding a driver loaded by the webapp classloader.

Fix properly by **unregistering/closing the exact resources registered by the webapp**. Never use reflection to wipe private `Thread.threadLocals` across all JVM threads, never shut down Tomcat-wide shared resources, and never delete another WAR's registrations.

## 10. JDBC Drivers, JNDI Pools, and the `DriverManager` Registry

A JDBC connection pool retains physical connections, housekeeping tasks, driver references, and callbacks. When checking leaks, **identify who created the pool**:

- **Tomcat-managed JNDI `DataSource`:** Created by the container via Context factory. Container handles stopping the pool; app still must close every borrowed `Connection`.
- **Application-managed pool:** E.g., HikariCP or another pool instantiated inside the WAR/DI container. The application is responsible for closing the pool in framework destroy hooks or `ServletContextListener`.
- **Shared/global resource:** A `DataSource` or driver configured at Common classloader level for multiple Contexts. No single WAR may close/deregister it while sibling apps use it.

Example Tomcat JNDI Resource:

~~~xml
<Context>
    <Resource name="jdbc/OrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal:5432/orders"
              username="DB_USER_FROM_MANAGED_CONFIG"
              password="DB_SECRET_FROM_MANAGED_CONFIG"
              maxTotal="20" />
</Context>
~~~

This illustrates DBCP 2 only. User/secret strings here are **placeholders**; never commit real passwords to files. Use proper secret management/property substitution. `javax.sql.DataSource` is a Java SE API—**do not rename it to `jakarta.sql.DataSource`** when upgrading Servlets to Jakarta.

### 10.1. `DriverManager` Outlives Any WAR

`java.sql.DriverManager` is a JDK API holding a JVM-wide driver registry. If a driver loaded by **`WebappClassLoader` A** registers with `DriverManager`, the registry can retain the old WAR's driver/class after Context stop.

Tomcat versions include checks that warn and attempt to deregister webapp-registered drivers on stop. Treat this as **preventive help**, not a replacement for closing app-owned pools and driver-specific background threads.

If your app registers JDBC drivers itself, track webapp-owned drivers and deregister them cleanly. Snippet illustrating loader filtering:

~~~java
import java.sql.Driver;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Enumeration;

public final class WebappDriverCleanup {
    public static void deregisterOwned(ClassLoader appLoader)
            throws SQLException {
        Enumeration<Driver> drivers = DriverManager.getDrivers();
        while (drivers.hasMoreElements()) {
            Driver driver = drivers.nextElement();
            if (driver.getClass().getClassLoader() == appLoader) {
                DriverManager.deregisterDriver(driver);
            }
        }
    }
}
~~~

**Limitation:** `DriverManager.getDrivers()` obeys caller-classloader visibility rules, so this snippet does not guarantee visibility or permission over every driver JVM-wide. Run in the right app context and clean up only drivers genuinely owned by the app. Never deregister drivers living in `$CATALINA_BASE/lib`/Common classloader; other WARs may depend on them.

Some drivers spawn cleanup threads or expose custom shutdown APIs depending on version. Consult your exact JDBC driver docs rather than guessing a `shutdown()` call.

### 10.2. `Connection.close()` Does Not Always Close the TCP Socket

With pooled `DataSource`s, `connection.close()` normally **returns the logical connection to the pool** rather than closing the underlying pool/driver. Thus two cleanup layers exist:

1. **Per request/transaction:** use `try-with-resources` to return `Connection`, `Statement`, and `ResultSet` promptly.
2. **On Context stop:** the resource owner closes the pool, stops housekeeping threads, and closes sockets per contract.

Never stash connections in `HttpSession`, thread-locals, or long-lived tasks across transactions. Forgetting `Connection.close()` exhausts pools even without any classloader leak across redeploys.

## 11. HTTP SDKs, Message Consumers, Caches, and File Watchers

Some libraries spawn threads lazily upon the first API call rather than at object construction. Resource inventories must record **class/version, creation trigger, thread/connection owner, and close API**.

| Resource | Post-redeploy retention clue | Reclamation method |
|---|---|---|
| Apache HttpClient/OkHttp or client SDK | Connection manager/reaper, open sockets | Close client/dispatcher/pool per version docs |
| Netty/gRPC | `EventLoopGroup` threads, channels, direct memory | Gracefully shut down event loops/channels |
| Kafka/RabbitMQ consumer | Consumer/poll threads, subscriptions, broker sessions | Stop polling/receiving, close consumer/connection, handle acks |
| File `WatchService` | Watcher thread, file descriptors | `close()` service, cancel tasks, and await |
| Cache refresh | Timers/scheduled callbacks and cache manager | Cancel refresh, close cache/manager |
| OpenTelemetry/metrics exporter | Batch/flush threads, queues, SDK state | Flush/shut down app-owned exporter/provider |
| Async logging appender | Queues/workers/file/socket handles | Stop app-owned logging context/appender |
| Quartz or other scheduler | Job threads, trigger stores/sessions | Shut down scheduler per contract |
| JMX MBean/listener | Registry holds object from old WAR | Unregister exact `ObjectName` or listener |

### 11.1. HTTP Client Lifecycles Vary by Version

Do not assume `java.net.http.HttpClient` exposes the same `close()` API across every JDK release; lifecycle APIs changed across JDK versions. Nor do `Apache HttpClient`, `OkHttp`, and `Netty` close identically. Identify the exact client your app creates, whether thread pools are shared, and write cleanup against the deployed library version's tested API.

### 11.2. Stale Jobs Running Are a Data Problem, Not Just Memory

An unstopped consumer from WAR A keeps polling queues after WAR B launches. When both run simultaneously:

- Users receive duplicate notifications.
- Two code versions apply conflicting business rules to events.
- Bad acks/retries drop or duplicate messages.
- Stale callbacks write to a database schema already migrated for the new release.

Combine stop lifecycles, queue consumer semantics, **idempotency**, and ownership handoff. Never glance solely at thread counts and declare business state safe.

## 12. JMX, Shared Static Registries, and Logging Contexts

Not every classloader leak originates from a WAR-spawned thread. A **parent/JVM-level registry** can pin old WAR objects:

~~~mermaid
flowchart TD
    ROOT[GC Root] --> REG[Global registry / MBeanServer / shared cache]
    REG --> LISTENER[Listener, MBean, or callback created by WAR A]
    LISTENER --> APP[Application service, logger, or manager]
    APP --> OLD[WebappClassLoader A]
    STOP[Context A stopped] -.->|Not unregistered| REG
~~~

### 12.1. JMX MBeans

When an app registers an MBean via `MBeanServer.registerMBean(...)`, record the `ObjectName` and unregister if app-owned. Remove MBean listeners cleanly too. Never unregister Tomcat Connector, JVM, or sibling-WAR MBeans.

### 12.2. Shared Static Maps

If a Common-classloader library maintains a `static Map<ContextId, Callback>`, storing a WAR-A lambda makes the longer-lived Common library pin A's objects. Unregister/remove listeners on Context stop. By contrast, a `static Map` living wholly inside `WebappClassLoader` A is collectible once no external GC roots point to loader A.

### 12.3. JULI Logging and Application Loggers

Tomcat uses JULI/container logging, while webapps may bundle Logback or Log4j 2 with async appenders. Shut down **only the app-owned logging context**, avoiding Tomcat's shared logging backend. If app-owned async loggers run worker threads, queues, or socket appenders, flush and stop them per policy so the classloader can release.

### 12.4. Never Reflectively Scrub `Thread.threadLocals`

Legacy blog posts sometimes suggest reflecting into every thread's `ThreadLocalMap` to purge entries. That breaks across JDK module boundaries, corrupts third-party library state, and hides scoping bugs. Clean up **where values are set** and use official library lifecycle/registration APIs.

## 13. How Tomcat Detects and Helps Mitigate Leaks

Tomcat emits warnings when `WebappClassLoader` stops, spotting uncleaned threads, `ThreadLocal`s, and JDBC registrations. Logs may reference `WebappClassLoaderBase.clearReferencesThreads` or messages like:

~~~text
The web application [orders] appears to have started a thread
named [orders-refresh-1] but has failed to stop it.
This is very likely to create a memory leak.
~~~

~~~text
The web application [orders] created a ThreadLocal with a key of type
[...] and a value of type [...] but failed to remove it when the
web application was stopped.
~~~

Exact wording varies by version. **Warnings do not prove Tomcat cleaned it up**, nor that all leaks were caught. If old workers continue after stop, you may see:

~~~text
Illegal access: this web application instance has been stopped already.
Could not load [...].
~~~

That indicates a callback/thread trying to load classes/resources from a stopped Context; inspect stack traces to find the real resource owner.

### 13.1. `ThreadLocalLeakPreventionListener`

Tomcat includes a listener that renews worker threads on Context stop under supported conditions and Executors:

~~~xml
<!-- Illustrates placement under <Server>; check against your Tomcat config. -->
<Listener className="org.apache.catalina.core.ThreadLocalLeakPreventionListener" />
~~~

It reduces `ThreadLocal` retention risk on **Tomcat-managed executor threads** via gradual thread renewal. However, it:

- Does not scrub `ThreadLocal`s on app/library threads.
- Does not stop WAR-owned `new Thread()`, `Timer`, or schedulers.
- Does not replace `ThreadLocal.remove()` in request/task code.
- Does not clear registry callbacks, JDBC/HTTP clients, or external resources.
- Requires verifying placement, version, and Executor compatibility before enabling.

### 13.2. `JreMemoryLeakPreventionListener`

`org.apache.catalina.core.JreMemoryLeakPreventionListener` prevents certain **JRE/JDK lazy initializations** from firing with a webapp TCCL and pinning the loader unintentionally. It does not clean up third-party SDKs or app threads. Treat it as preventive armor, not a substitute for fixing leaks.

### 13.3. Beware Forcibly Stopping Threads

Never use `Thread.stop()` or reckless thread-termination flags: threads can abandon locks, JDBC transactions, or half-written buffers. When graceful stop stalls, find which I/O blocks, add deadlines, and call the resource's close/cancel API. If a live JVM is heavily leaking, perform a **rolling replace/restart** after saving evidence per incident policy—yet still fix the root cause in code.

## 14. `Runtime.addShutdownHook()` Does Not Handle WAR Redeploys

Another anti-pattern:

~~~java
Runtime.getRuntime().addShutdownHook(
    new Thread(() -> stopApplicationResources())
);
~~~

JVM shutdown hooks run when the **JVM shuts down** in JDK-supported exits, **never** when a single WAR Context undeploys/redeploys. Worse, registering a WAR callback holds the hook `Thread` inside the JVM and pins the classloader until process exit.

Apps registering shutdown hooks must know when to remove them explicitly, yet for WAR lifecycles always prefer `ServletContextListener.contextDestroyed()` or framework destroy callbacks instead of JVM-level hooks.

## 15. Separating Heap, Metaspace, Native Memory, and Leak Signals

Never look at one heap chart and assume all classloaders were freed. Resources originate and measure differently:

| Signal | Likely area to investigate | Notes |
|---|---|---|
| Post-GC heap live set rises | Object graphs/caches/`ThreadLocal` values | Must find GC roots, not just compare max heap |
| Metaspace climbs across redeploys | Un-unloaded classes/old `WebappClassLoader` | Need classloader evidence; Metaspace can also grow legitimately |
| Thread count rises per deploy | Unstopped background threads/timers/SDKs | Check thread names and stacks at stop |
| RSS/native climbs while heap stays flat | Thread stacks, direct buffers, native pools, JNI | Can trigger container OOMKill before heap fills |
| File descriptors climb | Sockets, file watchers, log appenders, SDK leaks | Check OS/proxies/dependencies |
| DB sessions climb | Unclosed app-owned pools/`Connection`s | Separate JNDI pool lifecycle from request connections |
| Metaspace flat yet bad data post-deploy | Old jobs/consumers still active | Logical resource leaks can still exist |
| Post-redeploy errors | Callbacks loading from stopped Context, stale SDKs | Check Context stop warnings and stacks |

**Rising Metaspace does not automatically prove a memory leak.** Frameworks legitimately generate classes/proxies; class unloading has GC-dependent timing. Proof requires showing **stopped old loaders remain reachable from GC roots** after proper observation cycles.

### 15.1. Restarting Tomcat Is Mitigation, Not a Root-Cause Fix

Restarting the JVM wipes all process threads/registries/resources, returning memory to baseline. Yet if the WAR still leaves unstopped schedulers, future redeployments will leak again. Restarts also disrupt sibling WARs, active sessions, WebSockets, queue consumers, and in-flight requests; use rolling/draining workflows to preserve availability.

## 16. Runbook for Diagnosing a `WebappClassLoader` Leak

### Step 1 — Verify Versions, Context, and Timestamps

Document:

- Tomcat/JDK versions, Context path, WAR build ID, and deploy method.
- Number of redeploys without a JVM restart.
- Context stop log timestamps and thread/`ThreadLocal`/JDBC warnings.
- Thread count, post-GC heap, Metaspace used, RSS, and file descriptors.
- DB/HTTP connections, queue consumers, scheduler tasks, and MBeans.
- Affected instances, canaries, and healthy nodes.

Do not conclude from a different Tomcat instance's dashboard on the same host. If the new WAR looks fine while old threads corrupt data, treat business impact urgently too.

### Step 2 — Thread Dump to Locate Owners

On a host with JDK tools and authorization:

~~~bash
# Illustrative PID: replace with the verified Tomcat JVM PID.
jcmd 24680 Thread.print
~~~

Hunt for `orders-refresh-1`, `pool-...-thread-...`, HTTP/Netty SDK event loops, JDBC cleanup threads, and `Timer-*`. Compare stacks, names, counts, and app versions. `WAITING`/`TIMED_WAITING` does not mean harmless—idle threads still pin TCCL/`Runnable`s. `RUNNABLE` also does not automatically mean burning CPU since native I/O can appear `RUNNABLE`.

### Step 3 — Identify Retained Classloaders and GC Roots

Depending on JDK/HotSpot, `jcmd` offers classloader/class diagnostics. Check supported commands first:

~~~bash
jcmd 24680 help
jcmd 24680 VM.classloader_stats
jcmd 24680 GC.class_histogram
~~~

Commands may be unsupported or trigger pauses/GCs with high cost; never run blindly in production. When a heap dump is justified:

~~~bash
# May trigger Full GC; large file containing secrets/sessions/user data.
jcmd 24680 GC.heap_dump /secure/diagnostics/tomcat-heap.hprof
~~~

Save heap dumps to secure paths with ample disk and restricted access; never publish or keep them indefinitely. In a heap analyzer, locate `WebappClassLoaderBase`/old loaders for that Context and trace **Path to GC Roots**: live `Thread` → TCCL, `ThreadLocalMap` → value, `MBeanServer`/registry → callback, driver/pool/executor → app service.

### Step 4 — NMT and JFR When Appropriate

If HotSpot Native Memory Tracking was enabled at startup via the proper flag:

~~~bash
jcmd 24680 VM.native_memory summary
~~~

If NMT is disabled, do not expect full data. NMT adds overhead. With JFR on a supporting JDK, a time-bounded recording helps monitor thread/allocation/I/O activity:

~~~bash
# Secured path; supported options vary by JDK.
jcmd 24680 JFR.start name=redeploy_check settings=profile duration=120s filename=/secure/diagnostics/redeploy.jfr
~~~

JFR also adds overhead and can capture sensitive data. Never record continuously without bounds, and do not expect JFR alone to name resource owners; stack/lifecycle analysis remains necessary.

### Step 5 — Map Evidence to Action

~~~mermaid
flowchart TD
    A[Threads/Metaspace/resources grow after redeploy] --> B{Old WebappClassLoader still reachable?}
    B -->|Unknown| C[Heap/Classloader evidence + GC roots]
    B -->|Yes| D{Who holds reference?}
    D -->|Live Thread/TCCL| E[Cancel, timeouts, close, await]
    D -->|ThreadLocalMap value| F[Remove in finally on worker]
    D -->|JMX/Driver/Registry| G[Unregister/close by owner]
    D -->|SDK/Pool| H[Shut down per library and version]
    C --> D
    E --> I[Repeat staging redeploys]
    F --> I
    G --> I
    H --> I
    I --> J[Zero old loaders/threads/jobs and stable SLIs]
~~~

If evidence is inconclusive, mark it **under investigation** rather than guessing every JVM memory rise is a classloader leak.

## 17. Testing Redeploys Properly

A trustworthy test **stops the Context while keeping the JVM alive**, rather than restarting Tomcat from scratch every cycle:

1. Deploy WAR A; record baseline thread count, Metaspace, live heap, open sockets/FDs, and external registrations.
2. Exercise code paths that allocate resources: HTTP requests, auth, JDBC, HTTP SDKs, scheduled tasks, queue consumers, and async callbacks.
3. Undeploy/redeploy the WAR via production-like tooling without restarting the JVM.
4. Inspect Tomcat stop logs confirming tasks canceled and library resources closed.
5. Repeat 5–10 cycles or enough to see trends; never run uncontrolled loops in production.
6. Check thread names and old loader retention/GC roots inside the same JVM.
7. Confirm old WAR jobs stopped running, with zero duplicate consumers or stale callbacks.
8. Run smoke/load tests comparing startup, request latency, errors, DB connections, and heap/Metaspace.

### 17.1. PASS/FAIL Requires Multi-Signal Evidence

| Check | PASS | FAIL |
|---|---|---|
| App-owned threads | Stopped within deadline | Old-version threads still alive |
| Scheduled tasks | No jobs from stopped Context | Old and new jobs run concurrently |
| `ThreadLocal`/MDC | Zero stale context on reused workers | User/tenant/request ID leaks across requests |
| JDBC/HTTP SDKs | App-owned pools/clients closed | DB sessions/sockets climb across redeploys |
| Registries | App-owned MBeans/listeners/caches unregistered | Registry pins objects from old WAR |
| `WebappClassLoader` | Old loaders collectible once valid refs end | Old loader retained via confirmed GC root |
| JVM resources | Threads/Metaspace/FDs plateau cleanly | Linear climb across redeployments |
| User-facing SLIs | Login/APIs/queues stay healthy | Cleanup causes 5xx errors or dropped messages |

Never make "Metaspace dropped immediately after one stop" the sole PASS criterion; class unloading/GC timing varies. Prove **zero retention leaks** and safe service behavior.

## 18. Production Scenario: Each Redeploy Adds Refresh Workers

Suppose service `orders` runs on three Tomcat instances. After several hot WAR updates, one node shows:

~~~text
Before redeploy:  threads=170, Metaspace used≈180 MiB
After redeploy 1: threads=174, Metaspace≈196 MiB
After redeploy 2: threads=178, Metaspace≈212 MiB
After redeploy 3: threads=182, Metaspace≈227 MiB

Tomcat: web application [orders] appears to have started thread
[orders-refresh-1] but failed to stop it.
~~~

Hypothetical data for analysis. Thread dumps reveal `orders-refresh-*` workers holding TCCLs of old WARs, some still calling external APIs.

Remediation:

1. **Mitigation:** halt further redeploys on the failing node; preserve evidence; consider rolling node replacement if memory nears exhaustion and SLOs are at risk.
2. **Find owner:** trace back to the `ThreadFactory`, `ScheduledExecutorService`, or SDK creating the threads.
3. **Fix:** store scheduler/future references; cancel, shutdown, await; add I/O timeouts and close SDKs; block callbacks from continuing past Context stop.
4. **Business check:** verify whether old jobs fired duplicate requests/writes; add idempotency if needed.
5. **Validation:** run multi-cycle staging redeploys confirming flat thread counts and zero retained old loaders.
6. **Rollout:** canary deploy, watching stop logs, readiness, GC/Metaspace, JVM resources, and user experience.

**Merely raising `MaxMetaspaceSize` or setting `setDaemon(true)` does not fix this.** A JVM restart recovers temporarily, while multi-redeploy tests prove the root cause is gone.

## 19. Production Scenario: Thread Count Flat Yet `ThreadLocal` Pins Loader

A Servlet Filter uses `ThreadLocal<SecurityContext>` for principal/tenant data. An error return or async callback sets values without calling `remove()`. Tomcat pool threads survive redeploy, pinning WAR A objects inside `ThreadLocalMap`.

Symptoms:

- Thread count stays flat.
- Metaspace climbs steadily across deployments.
- Heap analysis reveals `Thread → ThreadLocalMap → value → old WAR class`.
- Risk of subsequent requests reading stale tenant/security context.

Remediation:

1. Enforce cleanup in `finally` on the **exact thread calling `set()`**.
2. Audit exception paths, error dispatches, timeouts, and async executor tasks.
3. Store minimal context rather than entire Servlet requests/sessions.
4. Test concurrent requests and worker thread reuse.
5. Redeploy inside the same JVM and verify old loader reachability.
6. Even with Tomcat's thread-renewal listener reducing retention, still fix the code because context contamination **happens even before redeploy**.

## 20. Common Mistakes

| Mistake | Why it fails | Right fix |
|---|---|---|
| Making all app threads daemon | Threads outlive Context stop | Implement stop/close/await |
| Calling `shutdownNow()` and ignoring the result | Tasks stuck on non-interruptible sockets stay alive | Add timeouts, close dependencies, await, and alert |
| Using `Thread.stop()` | Corrupts locks/transactions | Cooperative cancellation |
| Calling `ThreadLocal.remove()` once in `contextDestroyed()` | Only affects lifecycle thread | Clean up right on request/worker threads |
| Using `InheritableThreadLocal` for pooled tasks | Stale/cross-tenant data | Pass context explicitly and clean up |
| Using common pool for unbounded tasks | Outside WAR lifecycle | Bounded app-owned executor |
| Capturing `HttpServletRequest` in long callbacks | Retains large graph past request scope | Capture minimal immutable data |
| Deregistering all JDBC drivers JVM-wide | Breaks sibling WARs | Deregister only app-owned drivers |
| Shutting down shared Tomcat `Executor` | Breaks all sharing WARs | Stop only WAR-created resources |
| Assuming Tomcat fixes every leak | Detects/mitigates only certain cases | Use app/library lifecycle APIs |
| Relying on frequent restarts | Leaks recur on hot redeploys | Test repeated redeploys in same JVM |
| Silencing container warning logs | Loses diagnostic clues | Find thread/`ThreadLocal`/registry owner |
| Viewing only heap, ignoring RSS/Metaspace/FDs | Misses native/resource leaks | Monitor all resource categories |
| Writing heap dumps to public paths | Exposes cookies, secrets, PII | Secure diagnostics and retention |
| Ignoring duplicate consumer jobs | Causes business side effects | Proper shutdown and idempotency |

## 21. Pre-Production Checklist

### A. Ownership and Lifecycle

- [ ] Inventoried app-owned resources: schedulers, executors, HTTP SDKs, JDBC pools, queue consumers, watchers, metrics, JMX, and logging.
- [ ] Every resource has an explicit owner and library-version-compatible shutdown action.
- [ ] Shutdown stops new work before canceling/closing; tasks have deadlines and bounded queues.
- [ ] `awaitTermination` or equivalent bounded join verified.
- [ ] Never used daemon flags, TCCL overrides, or `Thread.stop()` in place of cleanup.
- [ ] Jobs meant to survive redeploys run in an independent durable scheduler/worker.
- [ ] Never accidentally closed Tomcat shared resources or sibling-WAR resources.

### B. `ThreadLocal`/MDC and Async

- [ ] Every `ThreadLocal.set()` on workers has matching `remove()`/restore in `finally`.
- [ ] Never retained `HttpServletRequest`, `HttpSession`, JDBC `Connection`, or large objects in long-lived `ThreadLocal`s.
- [ ] MDC/security context cleared on success, error, and early return paths.
- [ ] Executor/async callbacks pass minimal context and clean up on the executing worker.
- [ ] Never used `InheritableThreadLocal` to propagate request scope across thread pools.
- [ ] Tested cross-request/cross-tenant contamination and async timeouts.

### C. Libraries and Registries

- [ ] App-owned `DataSource`/HTTP clients/SDKs closed; `DriverManager` managed per loader.
- [ ] Queue consumers, Netty/gRPC event loops, watchers, and scheduled jobs genuinely stop.
- [ ] App-owned metrics exporters, MBeans, listeners, and logging appenders unregistered/stopped.
- [ ] Zero old jobs writing data after Context stop; idempotency verified where needed.
- [ ] Avoided reflective hacks wiping private `ThreadLocalMap` fields.

### D. Verification and Incident Response

- [ ] Checked Tomcat stop warnings for threads, `ThreadLocal`, JDBC, and classloaders.
- [ ] Tracked thread counts, Metaspace, post-GC heap, RSS/native, FDs, DB sessions, and SDK connections.
- [ ] Tested multiple redeploy rounds in the same JVM rather than clean restarts only.
- [ ] Proven old `WebappClassLoader`s are not retained unexpectedly instead of eyeing one heap chart.
- [ ] Thread dumps/JFR/heap dumps collected with proper permissions, space, and retention.
- [ ] Runbook ready for rolling node replacement when leaks threaten availability.
- [ ] Post-fix checks verify user-facing SLIs and business integrity, not just memory/thread counts.

## Conclusion

In Tomcat, **post-redeploy memory leaks are usually reference and lifecycle bugs, not GC "forgetting to free memory."** Live threads, `ThreadLocal` values on pooled workers, TCCLs, JDBC `DriverManager`, JMX registries, and third-party SDK callbacks can keep old WAR classes and objects alive, keeping `WebappClassLoader` and its heap/Metaspace reachable.

The solution is clarifying **who creates each resource, who closes it, and when**: cancel/shutdown/await background jobs with timeouts; call `ThreadLocal.remove()` on the exact thread in `finally`; close app-owned pools/SDKs; and unregister callbacks, loggers, and JMX beans on Context stop. Tomcat's warnings and listeners help yet cannot replace application ownership. Declare a fix complete only when **repeated redeployments inside the same JVM leave zero old classloaders, stray workers, or unintended side effects**, while user SLOs remain met.
