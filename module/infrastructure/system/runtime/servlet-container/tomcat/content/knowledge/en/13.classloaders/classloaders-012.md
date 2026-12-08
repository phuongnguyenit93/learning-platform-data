# Classloader Leaks via Threads, ThreadLocals, Drivers, and Shared Libraries

When a Java application is deployed as a WAR on Apache Tomcat, the container typically provides the application with its own Web Application ClassLoader. Consequently, two applications can use different library versions, and when a Context is reloaded or undeployed, Tomcat can discard the old classloader so its classes and objects are collected by the garbage collector (GC).

However, the old classloader disappears only when no strong reference path remains from GC roots to it. A self-created thread, a value lingering in a Tomcat worker's `ThreadLocal`, a JDBC driver registered with `DriverManager`, or a cache inside a shared library can retain the classloader after the application has stopped. Across multiple redeploys, old classloader generations accumulate, increasing heap, Metaspace, thread counts, or retained resources.

This lesson focuses on identifying reference-retaining paths, cleaning up properly according to the Context lifecycle, using Tomcat's built-in assistance mechanisms, and diagnosing leaks via logs, thread dumps, and heap dumps. Examples use Jakarta Servlet on Tomcat 10.1; for Tomcat 9, replace the `jakarta.servlet` namespace with `javax.servlet` and consult the documentation for that version.

## 1. Understanding classloader leaks from a GC perspective

### 1.1. A class is bound to the classloader that defined it

In the JVM, a class's identity is not only its fully qualified name, but also involves the classloader that defined that class. Two classes both named `com.example.Order` loaded by two different Web Application ClassLoaders are two distinct classes in the JVM.

When Tomcat reloads an application, the new version is normally created by a new Web Application ClassLoader. The old classloader and the classes it loaded should become eligible for GC once all objects and resources from the previous deployment are no longer referenced.

The core condition is: **there must be no strong reference path from any GC root to the old classloader or objects/classes it loaded**.

~~~mermaid
flowchart TD
    A["GC root: thread, static registry, or singleton"] --> B["Retained object"]
    B --> C["Class from old Webapp"]
    C --> D["Old WebappClassLoader"]
    D --> E["Class metadata, JARs, and related objects"]
    F["Tomcat reloads Context"] --> G["New WebappClassLoader"]
    G --> H["New application version"]
    D -. "Not collected while GC root retains reference path" .-> A
~~~

This diagram illustrates the reference-retention relationship. GC cannot collect objects that remain reachable; Tomcat calling `destroy()` or logging "Context stopped" does not automatically guarantee all references were released.

### 1.2. Observable symptoms

Classloader leaks typically surface after multiple reloads/redeploys:

- Post-GC heap usage rises steadily across deploys.
- Metaspace grows because class metadata of old classloader generations has not been freed.
- Thread count increases, especially threads named after the old application.
- Tomcat logs warnings that a web application started a thread or registered a JDBC driver without cleaning it up.
- JAR files from previous deployments remain locked or hard to replace on systems with file locking.
- Eventually `OutOfMemoryError: Metaspace`, heap pressure, or GC-induced application slowdowns occur.

A single Metaspace increase is insufficient to conclude a leak. The JVM can expand memory during warm-up, JIT, or legitimate class loading. Compare across multiple deploy cycles and inspect reference paths inside heap dumps.

## 2. Tomcat classloader boundaries and lifecycles

Tomcat maintains a classloader hierarchy. In a typical default configuration:

~~~text
Bootstrap (Java runtime)
    |
System
    |
Common
    |
    +-- Webapp A
    |
    +-- Webapp B
~~~

`Common` typically loads libraries configured via `common.loader`, including locations such as `$CATALINA_HOME/lib` and `$CATALINA_BASE/lib`. Each web application has its own classloader to load classes and JARs from `WEB-INF/classes` and `WEB-INF/lib`.

Tomcat also supports configuring `Server` and `Shared` classloaders via `server.loader` and `shared.loader`, though these two classloaders are typically not enabled in simple setups.

| Classloader / location | Typical lifetime | Consequence when retaining references |
|---|---|---|
| JVM / Bootstrap | JVM lifetime | Objects or static registries can persist for the entire JVM lifetime |
| System / Common | Tomcat instance lifetime | References to an old webapp can survive across many reloads |
| Shared, if configured | Tomcat lifetime | Applications share code; caches need isolation and per-Context cleanup |
| Webapp A | Context A lifetime | Eligible for collection after Context A unloads if unretained |
| Webapp B | Context B lifetime | Classloader-independent from A under standard configuration |

Webapps can use APIs provided by Common, whereas the reverse is not automatically safe: a singleton in Common holding an object belonging to a Webapp creates a reference path from a long-lived tier to something that should die after reload.

### 2.1. Classloader leaks differ from "loading too many classes"

Large applications can legitimately load thousands of classes. A classloader leak occurs when **no-longer-needed classloader generations remain retained after a Context has unloaded**. Look for old classloader generations rather than simply counting live classes.

### 2.2. Easy-to-miss point in delegation

Tomcat's Web Application ClassLoader usually searches `WEB-INF/classes` and `WEB-INF/lib` before certain parent classes, with mandatory exceptions for Java core classes and container-implemented Jakarta APIs. Thus, a shared library may appear in Common while an application also packages its own copy.

If both sides hold the same class name from different classloaders, `ClassCastException` or `LinkageError` can also occur. That is a classloading/versioning error; it differs from a classloader leak, though both can appear together in systems with poorly organized libraries.

## 3. Common classloader-retaining paths

| Reference source | Concrete example | Reference chain |
|---|---|---|
| Self-created application thread | `new Thread(...)`, `Timer`, scheduled executor | JVM thread → Runnable/TCCL → webapp class |
| Thread Context ClassLoader | Background thread using `setContextClassLoader(webappLoader)` | JVM thread → TCCL → WebappClassLoader |
| `ThreadLocal` on long-lived threads | Trace/security/request context values | Thread → ThreadLocalMap → webapp value |
| JDBC driver | Driver loaded from `WEB-INF/lib` registered in `DriverManager` | Long-lived registry → driver instance → classloader |
| Common/Shared libraries | Static cache, callback registry, singleton | Static field in parent loader → webapp object/class |
| JMX/RMI/listeners | Unregistered MBean or listener | System registry → listener/webapp object |
| Logging and cache providers | Appenders, shutdown hooks, ServiceLoader caches | Long-lived component → application class or object |

All of these paths share one rule: **a long-lived component must not retain objects with a shorter lifetime after the Context stops**.

## 4. Leaks via application-created threads

### 4.1. Threads outliving the Context

A Servlet or Listener might spawn a thread to run periodic tasks:

~~~java
// Buggy example: no stop mechanism.
Thread worker = new Thread(() -> {
    while (true) {
        refreshCache();
    }
}, "orders-background-worker");

worker.start();
~~~

If `refreshCache()` is defined in the WAR's code or the Runnable holds WAR objects, a live thread can retain the old classloader after reload. A thread can also retain the WebappClassLoader as its TCCL even when the Runnable holds few references to application objects.

Non-daemon threads can also block JVM exit when the application tries to shut down. Daemon threads do not keep the JVM alive at shutdown, yet still retain classloaders while running inside an active JVM. Making a thread a daemon does not fix a leak.

### 4.2. Thread Context ClassLoader (TCCL)

Every thread has a Context ClassLoader accessible via:

~~~java
ClassLoader loader =
    Thread.currentThread().getContextClassLoader();
~~~

Many Java APIs and frameworks use the TCCL to load classes or locate service providers. Threads spawned while an application handles requests can inherit the parent thread's TCCL. If the new worker keeps running after undeploy, its TCCL can retain the old WebappClassLoader.

If the application explicitly switches the TCCL to call a library, it must restore it in `finally`:

~~~java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(targetLoader);
    invokeLibraryThatUsesTccl();
} finally {
    thread.setContextClassLoader(previous);
}
~~~

Do not blindly reset the TCCL to `null` or the platform loader for all tasks: libraries may need the TCCL to reach application classes. What must be avoided is letting an altered TCCL leak into other tasks or long-lived threads.

### 4.3. Executors and schedulers

Common thread-creation sources:

- `Executors.newSingleThreadExecutor()`.
- `Executors.newScheduledThreadPool()`.
- `new Timer(...)`.
- Internal workers of HTTP clients, message consumers, or monitoring libraries.
- Executors created ad hoc inside Servlet code.
- Thread pools not bound to the Context lifecycle.

Calling `shutdown()` or `shutdownNow()` on an executor **does not guarantee** that tasks blocked on I/O or ignoring interrupts will stop. Tasks must enforce bounded timeouts, respond to cancellation, and release resources.

## 5. Example: managing an executor via the ServletContext lifecycle

The standard solution is tying resource ownership to a `ServletContextListener` rather than spawning ad-hoc threads per request.

Tomcat 10.1 example using Jakarta Servlet:

~~~java
package com.example.orders;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

@WebListener
public final class OrdersBackgroundLifecycle
        implements ServletContextListener {

    private final AtomicBoolean stopping = new AtomicBoolean();
    private ScheduledExecutorService scheduler;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        stopping.set(false);

        scheduler = Executors.newSingleThreadScheduledExecutor(task ->
            new Thread(task, "orders-maintenance")
        );

        scheduler.scheduleWithFixedDelay(
            this::runCycle,
            0,
            30,
            TimeUnit.SECONDS
        );
    }

    private void runCycle() {
        if (stopping.get()) {
            return;
        }

        try {
            // A bounded processing cycle with timeouts on all I/O.
            performBoundedMaintenance();
        } catch (Exception ex) {
            // Log error without retaining references to the old Context.
        }
    }

    private void performBoundedMaintenance() {
        // Replace with bounded, interruptible work.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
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
                        "orders-maintenance still running during stop"
                    );
                }
            }
        } catch (InterruptedException ex) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

This example clarifies ownership and timeout cleanup. Real applications need logging, metrics, thread naming, and cleanup of any separate clients/resources. If tasks execute HTTP or JDBC calls, those clients/queries themselves need timeouts; interrupts do not forcibly terminate all I/O.

**For schedulers owned by a framework or Tomcat, use the framework/container's own lifecycle APIs.** Creating extra executors just to avoid configuring lifecycle hooks usually produces hard-to-manage threads.

### 5.1. Cleanup must also run if init fails

If the third initialization step fails after two prior resources were created, the application must clean up those two resources. Do not rely completely on `contextDestroyed()`, because a failed startup can follow a different lifecycle path than normal shutdown.

### 5.2. WebSockets and asynchronous work

WebSocket sessions, async requests, scheduled jobs, and message consumers can outlive an HTTP request. Before the Context stops:

1. Stop accepting new work.
2. Cancel or finish running tasks within a bound.
3. Close sockets, consumers, timers, and pools.
4. Unregister listeners/callbacks.
5. Verify threads exited within the allotted deadline.

## 6. Leaks via ThreadLocals on long-lived threads

`ThreadLocal<T>` lets each thread hold its own value. It is useful for trace IDs, security contexts, or request-scoped data, yet easily creates leaks in Tomcat because worker threads are reused across many requests and redeploys.

### 6.1. Reference-retention path

~~~mermaid
flowchart LR
    A["Live Tomcat worker thread"] --> B["ThreadLocalMap"]
    B --> C["Entry value"]
    C --> D["Webapp object / Class"]
    D --> E["Old WebappClassLoader"]
    F["Context reload"] --> G["New WebappClassLoader"]
    E -. "Still reachable" .-> A
~~~

In Java's `ThreadLocalMap`, the `ThreadLocal` key is weakly referenced, whereas the value is held by a strong reference. The key disappearing does not immediately delete the value; the value can remain until ThreadLocalMap expunges stale entries or the thread exits. If the value belongs to the old WebappClassLoader, it can block GC.

Another case: a static `ThreadLocal` lives in a Common library while its value is an object created by a webapp. Because Common is long-lived and worker threads are reused, old webapp values can be retained as well.

### 6.2. Buggy code: set without remove

~~~java
private static final ThreadLocal<RequestContext> CURRENT =
    new ThreadLocal<>();

public void processRequest(String traceId) {
    CURRENT.set(new RequestContext(traceId));
    executeBusinessLogic();
    // Missing CURRENT.remove() if executeBusinessLogic throws.
}
~~~

After the request, the value remains on the thread. Subsequent requests may see stale context—causing data mixing—while also retaining the old classloader when the application unloads.

### 6.3. Correct code: remove in finally

~~~java
private static final ThreadLocal<RequestContext> CURRENT =
    new ThreadLocal<>();

public void processRequest(String traceId) {
    CURRENT.set(new RequestContext(traceId));

    try {
        executeBusinessLogic();
    } finally {
        CURRENT.remove();
    }
}
~~~

`remove()` must run on **the exact thread that called set**. Calling `remove()` from another thread does not clear values on the previous worker.

### 6.4. Applying in a Servlet Filter

For synchronous requests, a Filter can guarantee cleanup after the Servlet chain:

~~~java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;

import java.io.IOException;

@WebFilter(urlPatterns = "/*")
public final class RequestContextFilter implements Filter {

    private static final ThreadLocal<String> TRACE_ID = new ThreadLocal<>();

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {

        TRACE_ID.set(createTraceId());

        try {
            chain.doFilter(request, response);
        } finally {
            TRACE_ID.remove();
        }
    }

    private String createTraceId() {
        return java.util.UUID.randomUUID().toString();
    }
}
~~~

Note: a request can use Servlet async, dispatch to another thread, or use `CompletableFuture`. `ThreadLocal` does not propagate automatically across threads; cleanup in a synchronous Filter handles only the current thread. With async, design context propagation and cleanup per task/thread, and handle `AsyncListener` for completion, timeout, or error events.

### 6.5. Do not treat ThreadLocal as session storage

ThreadLocal is not bound to a user or an HTTP session. Worker threads are reused across different users; storing authentication/session details in a ThreadLocal without cleanup risks both cross-request data leaks and classloader leaks. Session data must be managed via proper mechanisms, not stored long-term in container ThreadLocals.

## 7. Leaks via JDBC DriverManager

### 7.1. Why do JDBC drivers easily retain classloaders?

`java.sql.DriverManager` maintains a JVM-wide driver registry. If a JDBC driver is loaded by a WebappClassLoader (e.g., JAR placed in `WEB-INF/lib`) and registered with `DriverManager`, that registry can retain the driver instance and its class after the Context stops.

Tomcat provides assistance to detect and deregister drivers loaded by a WebappClassLoader, yet applications should still clean up drivers they register themselves. This keeps ownership explicit and reduces reliance on container remediation.

### 7.2. Service Provider driver discovery

`DriverManager` supports service providers via `META-INF/services/java.sql.Driver`, with an important caveat in servlet containers: driver scanning triggers only under specific initialization conditions. Tomcat typically initializes DriverManager early via `JreMemoryLeakPreventionListener` while the active classloader is Common.

Consequently, a driver packaged privately in `WEB-INF/lib` should not assume JVM-wide SPI scanning will auto-register it. When the application manages the JDBC driver itself, verify explicitly how the driver is registered. For Tomcat-managed JNDI DataSources, placing the driver where Common can see it per Tomcat's DataSource documentation may be more appropriate.

### 7.3. Registering and deregistering by proper ownership

If the driver was registered by the application, deregister only drivers loaded by the application's own classloader when the application unloads:

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.sql.Driver;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Enumeration;

@WebListener
public final class JdbcDriverCleanupListener
        implements ServletContextListener {

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ClassLoader webappLoader = getClass().getClassLoader();

        Enumeration<Driver> drivers = DriverManager.getDrivers();

        while (drivers.hasMoreElements()) {
            Driver driver = drivers.nextElement();

            if (driver.getClass().getClassLoader() != webappLoader) {
                continue;
            }

            try {
                DriverManager.deregisterDriver(driver);
                event.getServletContext().log(
                    "Deregistered application JDBC driver: "
                        + driver.getClass().getName()
                );
            } catch (SQLException ex) {
                event.getServletContext().log(
                    "Failed to deregister JDBC driver", ex
                );
            }
        }
    }
}
~~~

This example considers only drivers returned by `DriverManager.getDrivers()` to the application's caller. That API filters by classloader visibility; hence it does not replace checking logs/heaps when special drivers or drivers registered from another loader are involved.

Never deregister drivers managed by Tomcat/Common on behalf of other applications. If a driver lives in `$CATALINA_BASE/lib` and serves shared DataSources, its lifecycle may belong to the container.

### 7.4. Connection pools must also be closed

Deregistering a JDBC driver does not automatically close connection pools, connections, or background cleanup threads created by a pooling library. Call `close()` or the pool's lifecycle stop on the proper owner before cleaning up the driver.

If a DataSource is created by a Tomcat JNDI Resource, do not close a shared pool out of scope. Know whether a resource belongs to the Context or server/global scope and clean up per pool/Context documentation.

## 8. Leaks via libraries in Common or Shared

### 8.1. Static caches retaining webapp objects

A library residing in `$CATALINA_BASE/lib` outlives WebappClassLoader. Suppose this library holds a static cache:

~~~java
// Class loaded by the Common ClassLoader.
public final class GlobalRegistry {

    private static final java.util.Map<String, Object> HANDLERS =
        new java.util.concurrent.ConcurrentHashMap<>();

    public static void register(String name, Object handler) {
        HANDLERS.put(name, handler);
    }

    public static void unregister(String name) {
        HANDLERS.remove(name);
    }
}
~~~

If a webapp registers an `OrdersHandler` object and fails to unregister on stop, `HANDLERS` retains the webapp object:

~~~text
Common ClassLoader
  -> GlobalRegistry.HANDLERS
    -> OrdersHandler (old-generation WebappClassLoader)
      -> class OrdersHandler
        -> old-generation WebappClassLoader
~~~

When the application redeploys, the registry may receive a new handler while retaining the old one. With an unchanged key, `put` may overwrite and release the old value, yet do not rely on that: different keys/versions, callback lists, or secondary caches can still keep references alive.

### 8.2. Using registration handles and unregistering

Well-designed registries should return a closeable handle:

~~~java
public interface Registration extends AutoCloseable {
    @Override
    void close();
}
~~~

The application holds the `Registration` and calls `close()` when the Context stops. This removes callbacks, listeners, or cache entries with clear ownership. Objects held by Common libraries must not outlive the Context if they reference webapp classes.

### 8.3. ServiceLoader and TCCL

Shared libraries sometimes call `ServiceLoader.load(MyService.class)` and use the TCCL to locate implementations inside a webapp. If the ServiceLoader or providers are cached in a Common singleton, that cache can retain webapp-created providers.

You must:

- Identify which classloader is used to look up providers.
- Avoid caching webapp providers JVM-wide without an eviction/unregistration hook.
- Remove providers/registrations when the Context stops.
- Restore the TCCL after invoking the library.
- Avoid using a static map keyed by `ClassLoader` without explicit cleanup.

`WeakHashMap<ClassLoader, Value>` does not automatically solve a leak when `Value` itself holds a strong back-reference to the key/classloader. Use explicit lifecycle management rather than merely swapping map implementations.

## 9. Other easily overlooked registries

An application or library may register resources in long-lived registries:

| Registry/resource | Reference retention path | Required cleanup |
|---|---|---|
| `MBeanServer` | MBean instance belonging to webapp | `unregisterMBean` with the exact ObjectName |
| JVM-wide listeners | Callbacks holding webapp objects | Unregister listener on Context stop |
| Logging backends | Appenders or async logging workers | Stop appender/context per framework |
| Timers, schedulers | Threads and tasks holding Runnables | Cancel and shut down executors |
| RMI/JMX services | Exported objects or callbacks | Unexport/unregister per API |
| Shutdown hooks | JVM retains hook threads | Remove hook if self-registered by app and still applicable |
| Caches in shared libraries | Static maps retaining classes/objects | Evict the Context's entries |
| HTTP clients, messaging clients | Pools, callbacks, and private workers | Close clients and stop workers |

Do not invoke cleanup on container-owned resources merely because the application accessed them. The rule is that **the component creating and registering a resource is responsible for tearing it down**, unless a framework contract specifies otherwise.

## 10. Tomcat support for detecting and mitigating classloader leaks

Tomcat includes several protective mechanisms, though they do not replace cleanup in application code.

### 10.1. JreMemoryLeakPreventionListener

`org.apache.catalina.core.JreMemoryLeakPreventionListener` pre-initializes several Java Runtime singletons while the TCCL is Common, preventing first-time singleton initialization from occurring under a webapp's TCCL.

A related example is `driverManagerProtection`, enabled by default in Tomcat 10.1, which proactively initializes DriverManager. This listener is placed at the `Server` level.

Many Tomcat distributions already include this listener in `server.xml`. Check your actual configuration before adding it to avoid duplicate declarations.

### 10.2. ThreadLocalLeakPreventionListener

`org.apache.catalina.core.ThreadLocalLeakPreventionListener` renews threads inside Tomcat Executor pools when a Context stops. Busy threads are replaced once they complete their current task and return to the pool.

Configuration example at Server level:

~~~xml
<Server port="-1">
    <Listener
        className="org.apache.catalina.core.ThreadLocalLeakPreventionListener" />

    <!-- Other Listeners, Services, Connectors, and Engines -->
</Server>
~~~

This illustrates declaration placement, not a complete `server.xml` to drop in directly. The listener applies only to Contexts enabling `renewThreadsWhenStoppingContext` and compatible executors. It does not manage threads spawned directly by applications.

### 10.3. Protective attributes on Context

Several Context attributes in Tomcat 10.1 relate to leaks:

~~~xml
<Context
    renewThreadsWhenStoppingContext="true"
    clearReferencesThreadLocals="true"
    clearReferencesStopThreads="false" />
~~~

Meaning:

- `renewThreadsWhenStoppingContext`: enables thread renewal on related Executors when the Context stops, if the appropriate listener is configured.
- `clearReferencesThreadLocals`: instructs Tomcat to attempt clearing webapp-related ThreadLocal references. In Tomcat 10.1, the default is `true`.
- `clearReferencesStopThreads`: if enabled, Tomcat may attempt to stop webapp threads using the deprecated `Thread.stop()`, risking instability. Default is `false` and not recommended in production.

**Do not enable `clearReferencesStopThreads=true` as a routine leak fix.** Fix task and executor lifecycles instead. Verify attribute names, default values, and limitations on your exact running Tomcat version.

### 10.4. Limits of automatic mechanisms

Tomcat can log or attempt to clear certain known references, such as JDBC drivers or ThreadLocals. However:

- It cannot safely force-terminate tasks blocked on I/O.
- It cannot know about every third-party library's singletons or static caches.
- It cannot automatically close all framework-owned resources.
- It may miss indirect reference paths spanning multiple objects.
- Reflection-based reference clearing depends on JVM/module accessibility and Tomcat version.

Upon seeing leak warnings, trace the cause and fix it in the application or library rather than merely silencing logs.

## 11. What do Tomcat logs typically report?

Typical messages when a webapp stops/reloads:

| Log clue | Likely meaning |
|---|---|
| Web application registered JDBC driver but failed to unregister | Application driver was not deregistered |
| Web application appears to have started a thread but failed to stop it | Application thread remains alive after Context stop |
| ThreadLocal key/value created by web application | Tomcat detected a ThreadLocal reference potentially retaining the classloader |
| Illegal access to stopped web application | An old thread/callback attempted to load a class or resource after Context stopped |
| Metaspace grows across reloads | Old classloader may remain; inspect heap dumps and GC roots |

Warning messages are strong evidence, not the final verdict. Sometimes Tomcat managed to clean up partially; other times a leak goes undetected by Tomcat. Always correlate timestamps, Context names, thread names, and application versions.

### 11.1. Do not mask leaks with frequent restarts

Restarting the entire JVM makes old classloaders disappear because the whole process terminates. This may temporarily restore service, yet leaves the root cause unfixed. As the application keeps reloading/deploying frequently, the leak will return.

## 12. Diagnosing via thread dumps

### 12.1. Capturing thread dumps when lingering threads are suspected

On a server with JDK tools, select the exact Tomcat PID:

~~~bash
jcmd <PID> Thread.print -l
~~~

Alternatively:

~~~bash
jstack -l <PID>
~~~

Capture thread dumps before and after redeploy. Compare thread names, states, stack traces, and classes belonging to the old application version.

Pay attention to:

- Threads carrying names of the old application.
- Threads executing code from `WEB-INF/classes` or JARs in `WEB-INF/lib`.
- Scheduler, HTTP client, or database cleanup workers that have not stopped.
- Threads in `WAITING` inside queues of executors that no longer have an owner.
- Threads attempting to invoke classes of a stopped Context.

Standard thread dumps show stacks/states, yet do not always display the TCCL or the entire `ThreadLocalMap`. To prove a reference-retention path, a heap dump or specialized tooling is usually required.

### 12.2. Distinguishing legitimate threads from leaked threads

Tomcat workers can sit in `WAITING` while idle. Do not treat every `WAITING` thread as hung. Combine checks on:

- Whether the Context lifecycle has stopped.
- Whether the thread was created by the app or the container.
- Whether the stack trace is running old-version code.
- TCCL and reference paths to the old WebappClassLoader.
- Whether the thread persists across multiple redeploy cycles.

## 13. Diagnosing via heap dumps and Metaspace

### 13.1. Capturing metrics before/after deploy

Record at consistent milestones:

1. After JVM warm-up and stabilization.
2. After the first deploy/reload.
3. After multiple redeploys.
4. After an appropriate GC cycle.

Track heap, Metaspace, loaded class counts, and thread counts. Steadily rising metrics are more suspicious than a single snapshot.

Common diagnostic commands:

~~~bash
jcmd <PID> VM.classloaders
jcmd <PID> VM.metaspace
jcmd <PID> Thread.print -l
~~~

Depending on JDK version, commands and options may vary. Run `jcmd <PID> help` to confirm supported commands on your actual JVM.

### 13.2. Heap dumps and Path to GC Roots

With sufficient permissions and disk space, capture a heap dump:

~~~bash
jcmd <PID> GC.heap_dump /secure-diagnostics/tomcat-leak.hprof
~~~

Heap dumps can contain sensitive data, credentials, and user objects. Store them in a protected location, restrict access, and delete them per policy. Capturing a dump can impact performance or cause a pause; plan accordingly for the environment.

Open the dump in a tool such as Eclipse Memory Analyzer (MAT):

1. Search for `org.apache.catalina.loader.ParallelWebappClassLoader` or `WebappClassLoaderBase`.
2. Check whether multiple loader instances exist for the same stopped Context.
3. Inspect classes/objects loaded by the old loader.
4. Run `Path to GC Roots`, typically excluding weak/soft/phantom references, to spot suspicious strong references.
5. Classify the root as Thread, static field, DriverManager, MBeanServer, or cache.
6. Trace back to the code or library that created the reference.

Do not conclude a classloader leak merely from seeing multiple classloaders in a heap dump while multiple Contexts remain legitimately active. Each active Context has its own classloader, and parallel deployment can also keep versions side by side.

### 13.3. Manager find leaks

Tomcat Manager includes a feature to detect web applications that were stopped/reloaded while their old classloaders remain present. This check can trigger a full GC and impact the system. Run it only in test environments or controlled maintenance windows, and confirm results with a profiler/heap dump.

Never expose Tomcat Manager or JMX publicly for diagnostic tools. Allow access only to authenticated operators on an administrative network.

## 14. Identifying root causes by GC root

| GC root/reference path in dump | Common cause | Fix |
|---|---|---|
| `Thread.contextClassLoader` → old webapp loader | Long-lived thread holds old TCCL | Stop thread; restore TCCL if temporarily switched |
| `Thread.target` / Runnable → webapp class | Unshut-down executor/timer | Bind lifecycle to Context; bound and cancel tasks |
| `Thread.threadLocals` → webapp value | Missing `ThreadLocal.remove()` | Clean up in `finally` on the exact thread |
| `DriverManager` registry → JDBC Driver | Driver not deregistered | Use a listener cleaning up the webapp's drivers |
| Common static map → webapp object | Cache/callback retains app object | Unregister/evict the registration properly |
| `MBeanServer` → webapp MBean | MBean not unregistered | Unregister when Context stops |
| Logger/Appender/scheduler → webapp | Logging backend or client not closed | Stop context/appender/pool per framework |
| Registry → `ServiceLoader`/provider | Provider cached in long-lived loader | Clear cache and remove provider per lifecycle |

Prioritize fixing **the earliest reference-retaining path** from a long-lived component to webapp objects. Setting a random field to `null` will not solve the problem if another registry or thread still retains the object.

## 15. Production workflow for handling classloader leaks

### Step 1: Capture the incident

Record the Context path, WAR version, reload/undeploy timestamp, JVM PID, Java/Tomcat versions, and heap/Metaspace growth. Collect warning logs from the same window.

### Step 2: Narrow down the reference source

Start from the clearest signal:

- Thread warning logs → thread dump.
- JDBC warning logs → check driver registration and pool lifecycle.
- ThreadLocal logs → audit Filters, interceptors, and tracing/security contexts.
- No clear log → heap dump, old classloader, and Path to GC Roots.
- Static references from Common → audit server-scope caches/registries/JMX.

### Step 3: Identify the resource owner

For each object/registry:

- Who created it?
- When was it registered?
- Does it belong to the Context, a framework, Tomcat, or the JVM?
- Who must close/unregister it?
- Are cleanup callbacks invoked when the Context stops?
- Is there a bounded timeout for tasks to stop?

### Step 4: Fix and test on staging

Create a multi-redeploy test under representative workload; monitor thread counts, Metaspace, and old classloader counts after GC. If the old reference path remains, keep tracing other GC roots.

### Step 5: Roll out and verify

Deploy gradually, verify warnings do not reappear, throughput/latency stay stable, other applications' cleanup is unaffected, and shared resources are never accidentally deregistered.

Do not restart the entire cluster just to "clear Metaspace" when availability can be preserved via rolling restarts after applying a fix.

## 16. Lab exercise: creating and fixing a controlled leak

The goal is observing an old WebappClassLoader retained after redeploy and then proving the cause was fixed.

### 16.1. Preparation

Use Tomcat 10.1 + Java 17/21 in a lab environment. Create a WAR `leak-lab.war` with a health endpoint and a Listener tracking init/destroy. Create a separate directory for logs and heap dumps.

### 16.2. Scenario A: background thread leak

1. Add an infinite-loop thread inside the listener with no cleanup.
2. Deploy the WAR and call the endpoint to start the task.
3. Reload the Context several times via Tomcat Manager or the lab deploy workflow.
4. Check warning logs and thread dumps; multiple old application threads should appear.
5. Capture a heap dump and trace the GC root path from the thread to the old WebappClassLoader.
6. Fix the listener with a stop flag, cancellation, `shutdown()`, and bounded `awaitTermination()`.
7. Repeat redeploy cycles and compare thread counts and old loaders.

Run fault scenarios only in a lab JVM. If the test process must be forcefully killed, ensure no production data or shared services are connected.

### 16.3. Scenario B: ThreadLocal leak

1. Create a Filter storing a webapp object in a `ThreadLocal` while intentionally omitting `remove()`.
2. Send multiple requests across Tomcat worker threads.
3. Redeploy and inspect logs and heap dumps.
4. Add `try/finally` with `remove()`.
5. Retest under the same load and same number of redeploy cycles.

If a leak does not appear immediately, that does not prove code is safe: ThreadLocalMap may have expunged stale entries or Tomcat may have renewed threads. Rely on reference paths and code behavior rather than expecting a specific warning to appear every time.

### 16.4. Scenario C: JDBC driver or shared library

With a mock driver or Common registry in the lab:

1. Register a webapp object into a JVM-lifetime registry.
2. Redeploy and locate the old object in a heap dump.
3. Add unregistration in `contextDestroyed()`.
4. Repeat the test and verify the registry no longer retains old objects.

Prefer a mock registry rather than touching a real shared database driver.

### 16.5. Evidence collection table

| Metric | Before fix | After fix |
|---|---|---|
| Old application threads after redeploy | Record measurement | Record measurement |
| Reachable old WebappClassLoaders | Record measurement | Record measurement |
| Metaspace after equivalent cycles | Record measurement | Record measurement |
| JDBC/ThreadLocal/thread warnings in logs | Record logs | Record logs |
| GC root path to old loader | Record reference path | No unintended retention path |
| Context stop finishes within timeout | PASS/FAIL | PASS/FAIL |

## 17. Prevention checklist before releasing a WAR

- [ ] Every application-created executor, scheduler, Timer, and message consumer has a clear owner.
- [ ] Listener/Bean lifecycles run stop/close with finite deadlines.
- [ ] All long tasks enforce timeouts/cancellation and respond to interrupts.
- [ ] Temporarily altered TCCL is restored inside `finally`.
- [ ] Every `ThreadLocal.set()` has a matching `remove()` on the same thread, even when exceptions occur.
- [ ] Async tasks and callbacks clean up on their corresponding workers/dispatches.
- [ ] App-registered JDBC drivers are deregistered when the Context stops.
- [ ] DataSources/pools are closed by the exact component that created them.
- [ ] Caches and registries in Common/Shared retain no webapp callbacks/objects after unload.
- [ ] MBeans, listeners, logging appenders, shutdown hooks, and SPI registrations are cleaned up per lifecycle.
- [ ] Tomcat memory-leak prevention listeners and Context options are verified for your version.
- [ ] `clearReferencesStopThreads=true` is not enabled as a primary production measure.
- [ ] Multiple redeploys have been tested while monitoring Metaspace, thread counts, logs, and old classloaders.
- [ ] A safe plan exists for capturing heap/thread dumps when investigation is needed.

## 18. Key takeaways

1. **Classloader leaks are reachability problems:** an old classloader remains retained by a GC root after webapp unload.
2. **Lifecycles must be explicit:** Context-created resources must stop or unregister when the Context stops.
3. **Threads and TCCL are common leak sources:** unstopped tasks or old context loaders retained on long-lived threads.
4. **ThreadLocal requires remove on the exact thread:** especially with reused Tomcat workers, async tasks, and thread pools.
5. **DriverManager lives at the JVM level:** webapp-registered drivers must be deregistered by proper ownership.
6. **Common/Shared outlive Webapps:** static caches and callbacks in shared libraries must not retain objects from old deployments.
7. **Tomcat assists but cannot fix every bug:** listeners and clear-reference options mitigate only certain leak types.
8. **Evidence is required:** compare across multiple redeploys and use Path to GC Roots to pinpoint the exact reference path.

After this lesson, learners should be able to distinguish classloader leaks from normal heap/Metaspace usage, identify leak sources across threads, ThreadLocals, JDBC, and shared libraries, write proper Servlet Context lifecycle cleanup, use Tomcat's prevention features cautiously, and set up a lab proving a fix with thread dumps, heap dumps, and metrics.

## References

- [Apache Tomcat 10.1 — Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): classloader hierarchy, Common/Shared, and Webapp.
- [Apache Tomcat 10.1 — Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): `renewThreadsWhenStoppingContext`, `clearReferencesThreadLocals`, and `clearReferencesStopThreads`.
- [Apache Tomcat 10.1 — Lifecycle Listener Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/listeners.html): `JreMemoryLeakPreventionListener` and `ThreadLocalLeakPreventionListener`.
- [Apache Tomcat 10.1 — JNDI Datasource How-To](https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html): `DriverManager`, service providers, JDBC drivers, and memory leaks.
- [Apache Tomcat 10.1 — Manager App How-To](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): reload, undeploy, and leak diagnostic features.
- [Apache Tomcat 10.1 — Loader Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/loader.html): WebappLoader and class/resource loading scope.
