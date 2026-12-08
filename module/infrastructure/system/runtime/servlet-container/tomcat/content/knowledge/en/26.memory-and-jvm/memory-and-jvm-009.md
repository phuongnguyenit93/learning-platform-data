# Memory Leaks After Repeated Redeployments

A Java application on Apache Tomcat can appear stable right after startup, yet JVM memory climbs after each **WAR reload, redeploy, or undeploy-and-redeploy cycle**. After a dozen rounds, Metaspace rises, GC works harder, thread counts look abnormal, request latency degrades, or the container is `OOMKilled`. Restarting Tomcat entirely resets resources to normal, yet until the leak source is fixed, subsequent redeployments repeat the failure.

Within the **Memory and JVM** chapter of module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, this lesson explains **classloader leaks**—where a `WebappClassLoader` belonging to a stopped WAR remains pinned by a strong reference path, preventing the JVM from reclaiming its objects and class metadata. We distinguish heap leaks from Metaspace/native memory; trace retainers such as threads, `ThreadLocal`, JDBC, JMX, schedulers, logging, HTTP clients, WebSocket, and caches; implement cleanup via Jakarta Servlet lifecycles; use Tomcat's built-in protections; and verify via JMX, GC logs, `jcmd`, JFR, heap dumps, and GC roots.

**Goal:** once the old Context stops completely, zero resources owned by it remain active, and the old classloader becomes eligible for GC because no strong references remain. "Eligible for GC" differs from "GC must collect it the instant undeploy finishes"; class unloading depends on JVM timing and state.

Examples target **Tomcat 11.0.29** (Jakarta Servlet 6.1) and supporting JDKs. Exact class names, attributes, and behavior vary across Tomcat/JDK/GC versions and frameworks. Heap dumps, forced GCs, or fault injection must only run in staging or approved production windows after evaluating latency, disk, security, and rollback.

## 1. Why Can Redeploying Leave Memory Behind?

### 1.1. Per-Webapp Classloaders

Tomcat separates container classloaders from each WAR's classloader:

```text
                   Bootstrap / Platform / System
                               |
                             Common
                       +-------+-------+
                       |               |
           WebappClassLoader A   WebappClassLoader B
              /orders              /billing
```

`WEB-INF/classes` and `WEB-INF/lib` of a WAR are loaded inside its dedicated application classloader. When `/orders` stops and a new WAR deploys, a fresh classloader instance is created:

```text
Before: /orders release 001 -> WebappClassLoader @A
Stop:   Context release 001 is stopped
After:  /orders release 002 -> WebappClassLoader @B

Expected: old @A unreachable -> GC can reclaim
Leak:     external strong reference -> old @A remains reachable
```

If old classloaders stay reachable, they pin class metadata and associated object graphs. Every redeploy adds another retained generation even though users only see the newest WAR.

### 1.2. One GC Root Suffices to Pin an Entire Classloader

```mermaid
flowchart LR
    G[GC root: live Thread] --> C[Thread.contextClassLoader]
    C --> W[Old WebappClassLoader]
    W --> K[Classes and metadata]
    W --> O[Resources and linked objects]
```

Or:

```text
GC Root: Tomcat worker Thread
  -> Thread.threadLocals
  -> Value loaded by old WAR
  -> Class -> defining WebappClassLoader @old
```

The object directly holding the reference may be tiny, yet it blocks collecting a huge memory graph. Therefore do not look solely for objects with huge byte counts; find the **retaining path to a GC root**.

### 1.3. Not Every Old Classloader Is a Leak

- The webapp still has in-flight requests or incomplete async Servlets.
- Pools are inside a shutdown grace period.
- GC hasn't had a chance to unload classes yet.
- Parallel deployment intentionally keeps the old version alive for active `HttpSession`s.
- Frameworks have legitimate warm-up caches inside the active Context.

Concluding a leak requires **a stopped Context**, an adequate observation window, controlled redeploy cycles, and proof of a retaining path holding the old classloader.

## 2. Distinguishing Heap, Metaspace, and Native Memory

### 2.1. Java Heap

The heap holds ordinary objects: caches, collections, `ThreadLocal` values, session state, request/response data, and app libraries. Heap leak sign: retained objects or used heap **after comparable meaningful GCs** climbing steadily across stop/deploy cycles under identical workloads.

Heap jumping during class loading and pool initialization before flattening out is not a leak. Evaluate the slope post-warm-up and post-GC, not merely committed heap.

### 2.2. Metaspace and Class Metadata

HotSpot typically stores class metadata in **Metaspace** in native memory, alongside regions such as Compressed Class Space depending on the JVM. Retained classloaders prevent classes from unloading:

```text
java.lang.OutOfMemoryError: Metaspace
java.lang.OutOfMemoryError: Compressed class space
```

Raising `-Xmx` alone will not cure a Metaspace leak. Raising `-XX:MaxMetaspaceSize` only buys time without removing the root retaining the loader.

### 2.3. Native Memory, Thread Stacks, and RSS

A webapp leaking threads or HTTP clients can also inflate:

- Stacks/native state of threads and timers.
- Direct buffers, native allocators, SSL state.
- JIT code cache or mapped files.
- OS socket buffers and file descriptors.
- RSS/cgroup memory usage.

Therefore flat post-GC heap alongside rising RSS does not prove there is no leak. Monitor heap, metaspace, direct/native, thread counts, and OS/container metrics together.

### 2.4. Diagnostic Cue Table

| Sign | First suspicion | Check |
|---|---|---|
| Old `WebappClassLoader`s increase every redeploy | Loader retention | Heap roots/dominators |
| Metaspace climbs in staircases | Loaders/classes failing to unload | Classloader stats + GC |
| Thread count climbs per deploy cycle | Unstopped Executor/Timer | Thread dump, owner, TCCL |
| Post-GC heap climbs with traffic | Cache/session/queue leak | Heap histogram and retained sizes |
| RSS climbs while heap stays flat | Direct/native/threads/mmap | NMT + OS/cgroup |
| FD count climbs | Socket/file/resource leak | OS FDs and pool metrics |
| Usage rises then drops after warm-up | Possibly normal | Repeat cycles and GC baseline |

## 3. Why Does Restarting the JVM Cure Symptoms When Redeploying Does Not?

Restarting the whole process kills every thread and classloader inside it; the OS reclaims all process resources. Redeploying one Context must clean up **inside a still-running JVM**. A singleton in the Common classloader, a global JMX registration, or an unstopped thread does not vanish merely because the WAR was swapped.

Suppose a WAR loads many classes and spawns one scheduler thread on init without stopping it on destroy:

```text
Cycle 0: current loader only
Cycle 1: current loader + 1 old loader
Cycle 2: current loader + 2 old loaders
Cycle 3: current loader + 3 old loaders
...
Cycle N: current loader + N old loaders
```

This is a conceptual model, not default Tomcat memory numbers. In practice multiple independent roots may retain the same loader; fixing only one root may not suffice.

**Parallel deployment note:** Tomcat can legitimately retain two versions of the same context path (e.g., `orders##001.war` and `orders##002.war`). Assess leaks only after the old version genuinely stops/undeploys, not just when the new WAR file appears.

## 4. Map of Old-Classloader Retainers

| Source | Why it retains old WAR | Remediation |
|---|---|---|
| Application-created `Thread` | Live `Thread` → TCCL/`Runnable`/stack | Stop, interrupt/join within deadline |
| `Executor`/`ScheduledExecutor` | Workers + queued tasks | Cancel, shutdown, await |
| `java.util.Timer` | `TimerThread` + `TimerTask` | `cancel()` and purge as needed |
| `ThreadLocal` on Tomcat worker | `ThreadLocalMap` → webapp value/class | `remove()` in `finally` per task |
| Static registry in Common | Parent singleton → webapp callback | Unregister during teardown |
| JDBC `DriverManager` | JVM-wide driver registration | Deregister app-owned driver |
| App-owned JDBC pool | Maintenance threads/connections/MBeans | `close()` pool, stop clients |
| JMX `MBeanServer` | Registered MBean class loaded by WAR | Unregister app-owned `ObjectName` |
| Logback/Log4j async | Appender threads, context, MDC | Stop logger context and clear MDC |
| HTTP client | Connection cleanup thread/executor | Close client/connection manager |
| Broker consumer/listener | Callback registered on shared bus | Unsubscribe/stop consumer |
| Metrics/tracing callbacks | Registry/agent retains app object | Unregister and shutdown |
| WebSocket/Servlet async | Long-lived sessions/tasks/callbacks | Close/complete and clean up |
| Reflection/SPI caches | Parent/shared cache holds `Class<?>` | Official cache cleanup APIs |
| Native/JNI resources | JVM-global native state | Design lifecycle; often process isolation |

Use this table to generate hypotheses, not to assume every library leaks by default. Identify the **owner** and **actual retaining path** before changing code.

## 5. Thread Context ClassLoader (TCCL) as a Common Leak Source

### 5.1. Threads Inherit the Context ClassLoader

When Tomcat runs WAR code, the worker thread normally carries the webapp's TCCL to load resources/SPIs. Any thread spawned from that code can **inherit TCCL**. If the app spawns a thread and never stops it:

```java
Thread worker = new Thread(() -> {
    while (true) {
        performBackgroundWork();
    }
}, "orders-background-worker");
worker.start();
```

The thread survives Context stop; it can pin the old `WebappClassLoader` via TCCL, `Runnable`, stack frames, or callbacks.

### 5.2. Changing TCCL Does Not Replace Stopping the Thread

```java
worker.setContextClassLoader(ClassLoader.getSystemClassLoader());
```

Do not treat this as a general "fix." If the `Runnable` and thread state belong to the WAR, strong references remain. Overriding TCCL carelessly can also break SPI lookups and resource loading.

**Fix:** stop tasks, shut down threads/executors, await within a deadline, and drop object graphs. Never use `Thread.stop()` or unsafe thread termination.

### 5.3. Daemon Threads Still Pin Classloaders

`thread.setDaemon(true)` only changes JVM exit conditions; it does not terminate the thread on redeploy. A daemon thread living for hours pins old classloader versions just like a non-daemon thread.

### 5.4. Thread Dumps and Evidence Limits

If threads named `orders-worker-*` multiply after each redeploy, suspect a worker leak; yet thread dumps mostly show stacks and states, not always TCCL. You still need heap roots/JFR/diagnostics to prove which loader the thread retains.

## 6. `ThreadLocal` on Tomcat Worker Threads

### 6.1. Mechanism

`ThreadLocal` values bind to the executing **Thread**, not automatically to the HTTP request. Tomcat reuses worker threads across many requests and across Context generations.

```mermaid
flowchart TD
    T[GC Root: Tomcat worker thread] --> M[Thread.threadLocals]
    M --> V[Value: old OrderRequestContext]
    V --> K[Class loaded by old WAR]
    K --> L[Old WebappClassLoader]
```

This also happens when the `ThreadLocal` key sits in a Common library while the value belongs to `WebappClassLoader`, or indirectly via referenced objects.

### 6.2. Broken Example

```java
final class TenantHolder {
    static final ThreadLocal<TenantContext> CURRENT = new ThreadLocal<>();

    static void enter(TenantContext tenant) {
        CURRENT.set(tenant);
    }

    // BUG: missing remove.
}
```

If a request calls `enter()` and returns without cleanup, the value stays attached to the worker thread.

### 6.3. Proper Pattern: `finally` and `remove`

```java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import java.io.IOException;

public final class TenantFilter implements Filter {
    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        try {
            TenantHolder.enter(resolveTenant(request));
            chain.doFilter(request, response);
        } finally {
            TenantHolder.CURRENT.remove();
        }
    }

    // resolveTenant is an application method to be implemented.
}
```

`set(null)` is not equivalent to `remove()` in `ThreadLocalMap` internals. With async dispatch, callbacks, or off-thread executors, manage context **on each thread/task**; never assume the Filter's `finally` cleans up other threads.

### 6.4. MDC, Security Context, and ORM `ThreadLocal`s

Logging MDCs, tenant contexts, transaction/session holders, and security contexts commonly use `ThreadLocal`. Always call the framework's published cleanup API at the end of every request/task, including exception paths. Avoid `InheritableThreadLocal` for passing context across thread pools without explicit cleanup/propagation contracts.

## 7. Jakarta Servlet Lifecycle Is the Place to Manage Resources

### 7.1. Standard Listener

For Tomcat 11:

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public final class AppLifecycle implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        // Initialize app-owned resources.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        // Stop accepting new work, cancel tasks, close pools, unregister.
    }
}
```

`contextDestroyed()` is the container's Context-stop lifecycle callback. **It is not guaranteed to run** on process crashes or `SIGKILL`; external leases/locks/consumers still need TTLs or recovery mechanisms.

### 7.2. `ScheduledExecutorService` Cleanup Example

```java
package com.example.orders;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

@WebListener
public final class OrdersScheduler implements ServletContextListener {
    private ScheduledExecutorService executor;
    private ScheduledFuture<?> future;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newSingleThreadScheduledExecutor();
        future = executor.scheduleWithFixedDelay(
            this::checkQueue, 5, 30, TimeUnit.SECONDS);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (future != null) future.cancel(true);
        if (executor == null) return;

        executor.shutdown();
        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    event.getServletContext().log(
                        "Scheduler did not stop before deadline");
                }
            }
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    private void checkQueue() {
        // Sample logic; network calls must have timeouts/cancellation.
    }
}
```

This is a lifecycle example, not a complete production scheduler. `shutdownNow()` sends interrupts and returns unstarted tasks; it cannot force threads to stop if tasks ignore interrupts or block on I/O without timeouts.

### 7.3. Teardown Ordering Matters

For a WAR with schedulers, consumers, HTTP clients, pools, and tracing:

1. Enter draining state and reject new work.
2. Cancel future scheduled runs; stop subscriptions/consumers.
3. Let in-flight requests/tasks finish within a deadline.
4. Close clients, connection pools, and app-owned database/resource handles.
5. Unregister callbacks, listeners, MBeans, and metric observers.
6. Flush/stop app-owned logging/tracing via framework APIs.
7. Verify threads/`ThreadLocal`s are cleared or stopped.

Never close the DB pool before active transactions have a chance to commit or roll back; teardown order must mirror the dependency graph.

## 8. JDBC `DriverManager`, JNDI, and Connection Pools

### 8.1. `DriverManager` Is a JVM-Wide Registry

A JDBC driver loaded from a WAR can register with `java.sql.DriverManager`. If the global registry keeps a driver instance tied to the old classloader after stop, the loader cannot unload.

Tomcat checks and clears some webapp-registered JDBC drivers at stop, yet treat that as **secondary defense**—not a substitute for cleaning up app-owned resources.

### 8.2. App-Owned Pools Must Close Themselves

A pool created by the WAR (e.g., HikariCP) spawns maintenance threads, background tasks, JMX registrations, and DB sockets. If the WAR owns the pool, call `close()`/shutdown in lifecycle teardown after consumers stop using it.

If a Tomcat JNDI `DataSource` is container-managed or shared, respect **resource ownership**: an app must never close a global pool serving sibling Contexts.

### 8.3. JDBC Warnings Are a Clue, Not Always the Whole Cause

A log warning like:

```text
The web application registered the JDBC driver but failed
to unregister it when the web application was stopped.
```

helps spot an issue. Yet the old classloader can still be pinned by a housekeeper thread, MBean, or callback even after `DriverManager` cleanup runs. Inspect all GC root paths.

### 8.4. Deregister Within the Right Scope

In special cases where you must manually deregister a WAR-registered driver, filter strictly for driver instances loaded by that WAR's classloader per contract. **Never wipe all JDBC drivers JVM-wide**, as that breaks sibling WARs or Common-classloader resources.

## 9. Logging, JMX, and Global Registries

### 9.1. Logging Also Holds Background Resources

A WAR can bundle Logback, Log4j 2, SLF4J bridges, JUL handlers, and async appenders. Live log workers, appenders, or MDC `ThreadLocal`s can retain callbacks/classes from a stopped WAR.

Tomcat's JULI `ClassLoaderLogManager` tracks JUL loggers/handlers per webapp classloader, yet **does not** automatically shut down separate logging frameworks bundled inside a WAR.

### 9.2. Cleaning MDC

```java
try {
    MDC.put("requestId", safeRequestId);
    processRequest();
} finally {
    MDC.remove("requestId");
}
```

Use your logging framework's MDC API with a properly initialized backend. If setting multiple context keys, clean up every key added by the task rather than wiping MDC blindly across shared operations.

### 9.3. JMX `MBeanServer` Can Pin WAR Classes

```java
MBeanServer server = ManagementFactory.getPlatformMBeanServer();
server.registerMBean(bean, objectName);
```

If `bean` is defined by `WebappClassLoader`, leaving the registration after Context stop pins the classloader.

On destroy:

```java
if (server.isRegistered(objectName)) {
    server.unregisterMBean(objectName);
}
```

Track exact `ObjectName`s and ownership; never unregister Tomcat/platform MBeans or MBeans registered by other WARs.

### 9.4. Observer, Metrics, and SPI Registries

The same rule applies everywhere:

```text
registerListener(listener)  -> unregisterListener(listener)
addObserver(observer)       -> removeObserver(observer)
subscribe(topic, handler)   -> unsubscribe(topic, handler)
registerGauge(callback)     -> unregisterGauge(callback)
registerMBean(bean)         -> unregisterMBean(objectName)
```

If a registry sits in **parent/Common** while the callback sits in the child WAR, the parent-to-child reference pins the old classloader. Clean up in `contextDestroyed` or framework lifecycle hooks rather than using reflection on private JVM fields when official APIs exist.

## 10. HTTP Clients, Timers, WebSocket, and Servlet Async

### 10.1. HTTP Clients Created Inside a WAR

HTTP clients or connection managers may spawn idle-connection reaper threads, DNS refreshers, schedulers, callbacks, and tracing hooks. If the WAR owns the client, **close both the client and connection manager** via version-appropriate APIs after tasks finish using it.

Simply setting `httpClient = null` will not kill the pool. If a background thread still points to that object, the old classloader stays pinned.

### 10.2. `java.util.Timer` Has Its Own Thread

`Timer` runs a `TimerThread` and `TimerTask`s. Call `cancel()` on shutdown so no WAR tasks remain scheduled. Prefer `ScheduledExecutorService` with clear ownership and shutdown semantics.

### 10.3. Message Consumers and Broker Listeners

Kafka clients, JMS consumers, MQTT listeners, and similar SDKs run poll loops/executors. On Context stop, cancel subscriptions, stop consumers, and await in-flight handlers within a deadline.

In a cluster, an old consumer continuing to run post-redeploy causes more than memory leaks: it **double-processes events**, fires notifications with outdated logic, or holds unexpected DB connections.

### 10.4. WebSocket Sessions

`jakarta.websocket.Session` and endpoint callbacks belong to the WAR/JVM holding the socket. Tomcat attempts to close connections on Context stop; applications must still clean up room subscriptions, send queues, scheduled heartbeats, broker callbacks, and related state.

HTTP session replication **does not** copy live WebSocket connections to another JVM.

### 10.5. Servlet Async

If a request calls `startAsync()` and a task fails to call `complete()` or mishandles timeouts/errors, the app can retain request, response, Context, and callbacks far longer than intended. Use `AsyncListener` with strict cancellation policies, and avoid storing `AsyncContext` in static maps lacking eviction.

### 10.6. Shutdown Hooks Do Not Handle Context Teardown

`Runtime.addShutdownHook()` runs only during **JVM shutdown** in supported JDK scenarios; redeploying a single WAR inside a live JVM **never triggers JVM shutdown hooks**. Moreover, registering a WAR-based hook lets the JVM itself hold the hook `Thread` and pin the classloader.

Stop resources in `contextDestroyed()`; reserve JVM shutdown hooks strictly for JVM-wide components with explicit deregistration.

## 11. How Tomcat Detects and Mitigates Some Classloader Leaks

### 11.1. What Happens When a Context Stops?

Tomcat's `WebappClassLoaderBase` and lifecycle listeners inspect/clean certain references:

- WAR-started threads.
- `ThreadLocal` keys/values belonging to the webapp.
- Webapp-loaded JDBC drivers.
- Certain JRE caches / resource registries.
- Container-known callbacks/objects.
- Thread renewal to curb `ThreadLocal` retention on container-managed pools.

Depending on category, Tomcat logs WARNING/SEVERE messages, clears partial references, or merely warns. **There is no guarantee Tomcat can clean every retaining root** created by application code or libraries.

### 11.2. Warnings in Catalina Logs

Simplified examples (exact wording varies by release):

```text
The web application [orders] appears to have started a thread
named [orders-scheduler] but has failed to stop it.
This is very likely to create a memory leak.

The web application [orders] registered a JDBC driver
but failed to unregister it when the web application was stopped.

The web application [orders] created a ThreadLocal but failed
to remove it when the web application was stopped.
```

Warnings **point you in a direction**; they do not prove the leak persists forever or that it's the only leak. If Tomcat clears one root while another remains, the old loader still cannot unload.

### 11.3. Why Avoid `clearReferencesStopThreads=true`?

Certain Context/classloader properties tell Tomcat to attempt forcibly stopping webapp threads, such as `clearReferencesStopThreads` and `clearReferencesStopTimerThreads`.

**Forcibly stopping threads can be unsafe**, aborting transactions mid-flight, leaving locks/shared state corrupted, and breaking shared components. Tomcat 11 disables these forced-stop flags by default. Fix the application so threads terminate cleanly via cooperative cancellation.

### 11.4. Do Not Copy All `clearReferences*` Flags from Legacy Guides

Historic Apache Wiki memory-leak docs describe Tomcat 6/7. Workarounds, defaults, and JDK internal access have changed since then. On modern JDKs, reflective access into JDK internals is restricted by module encapsulation.

Enable only flags documented for your exact Tomcat version after weighing trade-offs. Never sprinkle broad `--add-opens` flags as a "leak cure" without a confirmed retaining path.

## 12. Two Leak-Prevention Listeners in Tomcat 11

### 12.1. `JreMemoryLeakPreventionListener`

Certain JRE singletons initialized lazily retain the calling thread's TCCL on first use. If triggered first from a request thread carrying `WebappClassLoader`, that JVM-lifetime singleton pins the WAR's loader.

Tomcat's `org.apache.catalina.core.JreMemoryLeakPreventionListener` eagerly initializes known singletons while TCCL is Common, cutting first-use leak risk.

Attributes in Tomcat 11.0.29:

| Attribute | Purpose | Default |
|---|---|---|
| `driverManagerProtection` | Triggers `DriverManager` early | `true` |
| `urlCacheProtection` | Prevents certain JAR/resource locking via URL caching | `true` |
| `appContextProtection` | Workaround for AWT `AppContext` | `false` |
| `initSeedGenerator` | Initializes seed generator early if needed | `false` |
| `classesToInitialize` | List of classes to initialize eagerly | Empty |

Do not add arbitrary classes to `classesToInitialize`; static initializers carry side effects and startup cost.

### 12.2. `ThreadLocalLeakPreventionListener`

`org.apache.catalina.core.ThreadLocalLeakPreventionListener` triggers **thread renewal in Executor pools** when a Context stops, curbing `ThreadLocal`-related retention. Active threads are replaced one by one **as tasks finish and return to the pool**, rather than being killed mid-request.

Documented requirements:

- Listener configured under `<Server>`.
- Context has `renewThreadsWhenStoppingContext="true"` (Tomcat 11 default is `true`).
- Executor `threadRenewalDelay` supports renewal (non-negative).
- Pool/threads must be Tomcat-managed.

Do not assume this listener cleans `ThreadLocal`s on app-created Executors outside Tomcat's pool.

### 12.3. Safe Reference Configuration Fragment

```xml
<Server port="-1">
    <Listener className="org.apache.catalina.core.JreMemoryLeakPreventionListener"/>
    <Listener className="org.apache.catalina.core.ThreadLocalLeakPreventionListener"/>

    <!-- Keep other Listeners, Services, and GlobalNamingResources intact. -->
</Server>
```

This is **not** a complete `server.xml`. `port="-1"` illustrates disabling the TCP shutdown port; adjust per organizational policy. Do not overwrite existing configs or add duplicate listeners.

If setting explicitly on a Context:

```xml
<Context renewThreadsWhenStoppingContext="true"/>
```

Never use Context flags to replace `ThreadLocal.remove()` in code. Treat the listener as **defense in depth**.

### 12.4. Renewal Carries a Cost

If a shared Executor serves multiple Contexts, cycling threads adds cold-start cost, extra allocations, and brief capacity dips. Test under realistic workloads, especially if redeploying very frequently.

## 13. Manager `findleaks`: Detecting Old Context Classloaders

### 13.1. Official Endpoint

Tomcat Manager exposes:

```text
GET /manager/text/findleaks
GET /manager/text/findleaks?statusLine=true
```

This checks for stopped/reloaded/undeployed webapps whose old-version classes remain loaded. If `/orders` leaks across multiple cycles, its context path may repeat in the output.

### 13.2. Important Warnings from Tomcat Docs

- The diagnostic may trigger a **full garbage collection**.
- Explicit GC may be disabled via JVM flags like `-XX:+DisableExplicitGC` or behave differently by collector.
- Results are directional only and require confirmation via a heap profiler.
- Requires the Host to use `StandardHost` or a compatible subclass.
- Tomcat Manager is a sensitive admin surface requiring strict roles and network ACLs.

**Never call `findleaks` in health checks, CI smoke requests, or periodic production polling.** Use it strictly in staging or approved diagnostic windows.

### 13.3. Example Call in a Lab

```bash
# Only in an authorized internal environment.
# Manage credentials via a secret manager; never commit to Git.
curl --silent --show-error \
  --user "$MANAGER_USER:$MANAGER_PASSWORD" \
  'http://127.0.0.1:8080/manager/text/findleaks?statusLine=true'
```

When using shell variables, guard against leaking credentials in process lists, environments, command history, and logs. In production, enforce TLS/loopback/bastion admin channels and short-lived credentials.

Illustrative response:

```text
OK - Found memory leaks in:
 /orders
 /orders
```

Two lines reveal neither exact leaked bytes nor root cause; run heap dump/GC roots for proof. Equally, an empty result **does not** prove there are no native memory leaks.

## 14. Checking GC and Class Unloading Before Taking a Heap Dump

### 14.1. Charts to Place Side-by-Side

- Post-GC used heap and old-generation occupancy.
- Metaspace used/committed, plus compressed class space if enabled.
- Loaded/unloaded classes.
- GC pause durations, frequency, and CPU.
- Thread counts, daemon threads, and open FDs.
- Process RSS/cgroup memory.
- Redeploy counts and release IDs.
- Public latency, 5xx rates, and heap/Metaspace OOMs.

### 14.2. Sawtooth vs Staircase

Heap sawtooth rising on allocation and dropping on GC is normal. If the **post-GC floor** climbs step-by-step across redeployments alongside old loader counts and Metaspace, suspect classloader retention.

```text
Normal:
Heap used      /\/\   /\/\   /\/\
Post-GC floor  -------------------

Suspect leak:
Heap used      /\/\    /\/\     /\/\
Post-GC floor  ___/-----/-------/----
Redeploy          ^        ^
```

Conceptual diagram only. Warm-up caches, session growth, and GC timing vary; never diagnose solely from one graph.

### 14.3. Class Unloading Is Not Instantaneous

JVMs/collectors can defer class unloading. Right after Context stop, a snapshot taken before a qualifying GC can still show classes without a long-term retaining root. Repeat measurements **under matching config, workload, and observation timing**.

Never call `System.gc()` routinely in production to "keep things clean"—it causes pauses and cannot break strong references.

### 14.4. GC Logging on Modern HotSpot

Example staging JVM option:

```text
-Xlog:gc*,safepoint:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
```

Illustrative HotSpot unified logging config. Ensure directories are writable, rotation fits, JDK version matches, and overly verbose logging isn't left consuming disk/I/O long-term.

## 15. `jcmd` Diagnostics from Lightweight to Heavyweight

### 15.1. Identify the Process

Run under an authorized operator account and confirm the **exact Tomcat PID**:

```bash
jcmd -l
jcmd <PID> VM.command_line
```

Replace `<PID>` with the real PID. Command-line output can contain secrets/sensitive JVM properties; redact before sharing.

### 15.2. Classloader Statistics

```bash
jcmd <PID> VM.classloader_stats
```

On supporting HotSpot JVMs, output breaks down class counts/metadata per classloader. Distinct `WebappClassLoader` instances have separate identities despite identical class names.

Do not declare "one loader still exists" a leak right after reload: distinguish active Contexts, parallel deployments, GC deferral, and stopped old Contexts.

### 15.3. Thread Dump

```bash
jcmd <PID> Thread.print -l
```

Scan for thread names and stacks tied to the WAR or its libraries:

```text
orders-metrics
orders-housekeeper
orders-kafka-consumer
orders-async-logger
```

Illustrative names only. Thread dumps show live threads, though TCCL does not always print in stacks; use heap retaining paths to prove which loader a thread pins.

### 15.4. Class Histogram

```bash
jcmd <PID> GC.class_histogram
```

This command can trigger a safepoint/GC or significant overhead depending on heap/JDK. Histograms show counts/bytes per class without GC roots, and cannot distinguish two classes of the same name loaded by different classloaders like a full heap analyzer does.

### 15.5. Heap Dump

```bash
jcmd <PID> GC.heap_dump /secure/dumps/orders-after-6-redeploys.hprof
```

**Caution:** heap dumps may contain passwords, JWTs, session data, PII, and business payloads; files can be gigabytes and capture can trigger pauses/live-set collections. Never run in production without approval, never write to near-full filesystems, enforce ACLs/encryption/retention, and delete per policy.

To track progression, capture two labeled samples with metadata (release, cycle, GC state, traffic) instead of one unlabeled dump.

### 15.6. Java Flight Recorder

```bash
jcmd <PID> JFR.start \
  name=redeployCheck \
  settings=profile \
  duration=2m \
  filename=/secure/recordings/redeploy-check.jfr
```

JFR helps analyze allocation pressure, thread activity, GC, and class-loading events when enabled. It does not produce a full dominator tree like a heap dump.

### 15.7. Native Memory Tracking

If suspecting RSS/native memory, enable NMT at JVM startup (after assessing overhead):

```text
-XX:NativeMemoryTracking=summary
```

Then run:

```bash
jcmd <PID> VM.native_memory summary
jcmd <PID> VM.native_memory baseline
# After an authorized redeploy cycle:
jcmd <PID> VM.native_memory summary.diff
```

NMT **is not total RSS/kernel/cgroup memory**. You cannot retroactively enable full NMT on an already-running JVM with `jcmd` alone.

## 16. Heap Dumps and Path to GC Roots

### 16.1. Workflow in a Heap Analyzer

Using Eclipse Memory Analyzer (MAT) or an equivalent profiler:

1. Open the dump in an access-controlled environment.
2. Search for `org.apache.catalina.loader.WebappClassLoaderBase` and subclasses like `ParallelWebappClassLoader`.
3. Separate the current Context's loader from old loaders.
4. Inspect the dominator tree and retained heap.
5. Run "Path to GC Roots" with appropriate reference exclusions.
6. Verify genuinely strong roots: `Thread`, `ThreadLocalMap`, `MBeanServer`, global singletons, JNI.
7. Walk from the root to the **owning application or library class/field**.
8. Plan cleanup in the exact owner's lifecycle hook.

Never hardcode a single loader class name; Tomcat versions and custom Loaders can use different subclasses.

### 16.2. Shallow vs Retained Heap

- **Shallow heap**: bytes occupied directly by the object itself.
- **Retained heap**: heap reclaimable if the object were dropped per the dominator graph.

An old `WebappClassLoader` may have a tiny shallow heap while retaining a massive object graph. Retained heap **does not automatically represent Metaspace/native memory**; never add it straight onto RSS.

### 16.3. Two Common Retaining Paths

```text
GC Root: Thread "orders-metrics"
  -> contextClassLoader
  -> WebappClassLoader @old
```

Fix: stop the scheduler thread cleanly.

```text
GC Root: Platform MBeanServer
  -> RegisteredMBean
  -> OrdersIndicator from old WAR
  -> defining WebappClassLoader @old
```

Fix: unregister app-owned MBeans.

### 16.4. Mind Reference Strength

Weak/soft/phantom references differ from strong references. A path passing through a weak reference is rarely the root blocking classloader GC. Focus on **strong-retaining paths** via tool filters.

## 17. Designing Repeated-Redeploy Experiments

### 17.1. Staging Test Setup

Use a **dedicated** Tomcat instance with:

- Matching JDK, GC, Tomcat patch, and WAR artifact.
- Matching memory limits and startup flags.
- Matching traffic mix, user/session counts, and resource dependencies.
- Consistent redeploy cycles and warm-up windows.
- Consistent measurement methods for GC and old loaders.
- No unrelated work modifying JVM state between cycles.

### 17.2. Sample Procedure

```text
Baseline:
  Start JVM and WAR
  Warm up representative traffic
  Collect heap-after-GC, Metaspace, threads, RSS

For cycle 1..10:
  Deploy replacement / stop old Context correctly
  Exercise bounded traffic
  Confirm old Context is stopped
  Wait for intended observation/GC window
  Record old loader count, class count, threads, heap, RSS
Compare trends and inspect GC roots if anything grows
```

With parallel deployment, separate old Contexts legitimately kept alive for `HttpSession`s from stopped old Contexts; otherwise the test compares apples to oranges.

### 17.3. Simulated Leak Data Table

| Redeploy cycle | Reachable old loaders | Threads | Post-GC heap (MiB) | Metaspace used (MiB) |
|---:|---:|---:|---:|---:|
| 0 | 0 | 70 | 220 | 145 |
| 1 | 1 | 71 | 232 | 158 |
| 2 | 2 | 72 | 242 | 170 |
| 3 | 3 | 73 | 255 | 183 |
| 5 | 5 | 75 | 280 | 206 |
| 10 | 10 | 80 | 338 | 267 |

These are **hypothetical numbers for pattern recognition**, not Tomcat benchmarks. One extra old loader plus one thread per cycle strongly hints at a lifecycle bug; verify retaining paths to confirm.

### 17.4. Post-Fix Pass Criteria

- Old stopped loaders do not grow unboundedly across cycles.
- Context-owned threads/FDs/pool connections shut down and close.
- Post-GC heap, Metaspace, and RSS settle onto a reasonable plateau.
- Catalina stops logging corresponding thread/JDBC/`ThreadLocal` warnings.
- The app still passes all business flows post-deploy.
- Zero duplicate consumers, scheduled jobs, or log appenders exist.

Do not require class counts to match baseline **to the exact byte**: JIT, class loading, and shared caches warm up naturally.

## 18. Lab: Creating and Fixing a Thread Leak

### 18.1. Intentionally Broken Sample — Isolated Staging Only

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public final class LeakyListener implements ServletContextListener {
    private Thread worker;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        worker = new Thread(() -> {
            while (true) {
                try {
                    Thread.sleep(1_000);
                } catch (InterruptedException ignored) {
                    // BUG: ignores interruption and refuses to stop.
                }
            }
        }, "leaky-orders-worker");
        worker.setDaemon(true);
        worker.start();
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        // BUG: fails to interrupt/join the thread.
    }
}
```

**Never deploy to production.** This deliberately leaks to show why daemon threads still pin loaders even after Context stops.

### 18.2. Fixed Version with Stop and Join

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public final class FixedListener implements ServletContextListener {
    private volatile boolean running;
    private Thread worker;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        running = true;
        worker = new Thread(() -> {
            while (running && !Thread.currentThread().isInterrupted()) {
                try {
                    Thread.sleep(1_000);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        }, "orders-worker");
        worker.start();
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        running = false;
        if (worker == null) return;
        worker.interrupt();
        try {
            worker.join(5_000);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
        if (worker.isAlive()) {
            event.getServletContext().log(
                "Worker did not stop within deadline");
        }
    }
}
```

In production prefer Executors/managed lifecycles, and ensure blocking I/O enforces timeouts. `join(5000)` cannot force an uncooperative thread to stop; if still alive, investigate the task code.

### 18.3. Lab Verification

1. Deploy the broken version and run three controlled redeploys.
2. Check thread names, classloader stats, and warnings.
3. If needed, run staging-only Manager `findleaks` or a heap analyzer.
4. Swap in the fixed version and repeat under identical load.
5. Verify old loaders are GC'd under normal conditions and thread counts stay flat.
6. Confirm no secondary retaining roots remain.

Never rely on one heap graph snapshot to claim every leak is gone.

## 19. Parent Classloaders, Static Caches, and Dependency Placement

### 19.1. Static Singletons in Common Can Retain a WAR

```text
Common classloader
    -> GlobalRegistry.INSTANCE
    -> old OrdersListener object
    -> Class<OrdersListener>
    -> old WebappClassLoader
```

Every registration needs a matching unregistration. Moving JARs from `WEB-INF/lib` up into `$CATALINA_BASE/lib` does not automatically fix leaks; sometimes it creates longer-lived roots.

### 19.2. Internal WAR Static Fields Alone Do Not Prove a Leak

A closed graph of old WAR instances and static fields **can be GC'd together** if no external roots hold them. A large static cache becomes a post-stop classloader leak only when an external strong reference pins it.

Distinguish **active caches used by the current app** from **stopped-app caches pinned by external roots**.

### 19.3. Class Identity Includes the Defining Loader

Two `com.example.OrderService` classes loaded by two different `WebappClassLoader`s are **two distinct `Class` objects**, despite identical fully qualified names. Inspect loader identity/context version in dumps rather than class names alone.

### 19.4. JDK Internal Caches and Module Encapsulation

Some Java/JRE caches and reflection/serialization/SPI caches retain references. Prefer official framework/JDK cleanup APIs or documented Tomcat listeners. Avoid using reflection on private JDK internals or opening `--add-opens` broadly as a default workaround.

## 20. Distinguishing Normal Warm-Up from Classloader Leaks

### 20.1. When a Fresh JVM Serves Traffic

First uses of JSP compilation, JSON serializers, ORM proxies, reflection, JIT, expression language, and library service providers load additional classes and grow Metaspace. Many caches initialize only when specific endpoints run.

Comparing an un-warmed baseline against a warmed-up node that hit more endpoints skews class counts. Keep workloads equivalent and wait for steady state.

### 20.2. Committed Memory May Not Immediately Return to OS

After objects are GC'd, the JVM/allocator may retain committed heap/Metaspace for reuse; RSS does not necessarily drop instantly. Therefore:

```text
RSS still high after GC
```

**is insufficient** to prove a classloader leak. Check old `WebappClassLoader` instances, strong roots, used/committed breakdowns, and multi-cycle trends.

### 20.3. Growth Causes May Lie Outside Redeploys

- Un-evicted HTTP session/tenant caches.
- Unbounded message queues/backpressure buffers.
- JDBC pools expanding under load.
- Request objects retained in current-app static caches.
- Thread counts scaling with traffic.
- TLS/native buffers and OS socket states.
- Observability agents or profilers storing heavy metadata.
- OS page cache/cgroup accounting.

Use deploy timelines and memory breakdowns to classify causes. "OOM after redeploy" does not automatically mean "redeploy caused a classloader leak."

## 21. Runbook: Metaspace Climbs After Every Release

### 21.1. Sample Timeline

```text
Monday 09:00: Fresh Tomcat process, Metaspace used 145 MiB
Monday 15:00: After 3 redeploys, used 205 MiB
Tuesday:      After 6 redeploys, used 278 MiB
Wednesday:    After full JVM restart, used 150 MiB
```

Hypothetical example. This pattern is suspicious yet still requires verifying old loaders and roots.

### 21.2. Step 1 — Protect the Service First

If Metaspace approaches its cap, GC/latency degrades, 5xx spikes, or JVM crash looms:

- Check SLOs/error budgets and headroom.
- Pause automated redeployments if safe and permitted.
- Shift traffic to healthy nodes and schedule rolling JVM restarts as **mitigation**.
- Capture essential evidence before restart **if it does not raise outage risk**.
- Never trigger heap dumps on a near-OOM node with tight disk.

Restarting clears old process roots without fixing lifecycle bugs—document it strictly as a temporary workaround.

### 21.3. Step 2 — Scope the Issue

- One WAR or all WARs?
- One node or the whole cluster?
- Only after reload/redeploy, or rising even without deploys?
- Are parallel deployments or lingering sessions active?
- Did JVM flags, libraries, JDBC drivers, or logging configs change?
- Which threads/JDBC/`ThreadLocal`s do Catalina warnings name?
- Does old classloader count rise linearly with deploy cycles?

Record WAR, Tomcat, and JDK versions alongside timestamps.

### 21.4. Step 3 — Gather Low-Impact Evidence First

Start with heap/Metaspace dashboards, GC logs, class counts, thread counts, JMX, and warning logs. When authorized, run `jcmd VM.classloader_stats` and `Thread.print` on a canary node.

Take a heap dump only when diagnostic value outweighs pause, disk, and sensitive-data risks.

### 21.5. Step 4 — Fix the Root, Not Symptoms

In a heap analyzer, inspect the stopped old loader:

- If `Thread → TCCL`: stop the executor/timer.
- If `ThreadLocalMap → value`: `remove()` per task lifecycle.
- If `MBeanServer`: unregister app MBeans.
- If `DriverManager`/pool: deregister in scope, close app pools.
- If global logging/metrics registry: remove callbacks and close logger context.
- If native/JNI: audit ownership and consider process isolation.

One classloader may have **multiple independent roots**. Fixing one root does not guarantee reclamation until all are cleared.

### 21.6. Step 5 — Verify the Fix

Fix the resource-creating source and run at least several redeploy cycles under representative load; measure old loaders, Metaspace, threads, FDs, and 5xx. Roll out only when zero functional or saturation regressions appear.

To purge pre-existing leaks already created by older versions in a live JVM, a controlled full JVM restart may be needed after deploying the fix, as new code cannot always reach old orphaned threads/leaks.

## 22. Runbook: RSS Climbs While Heap Stays Stable

### 22.1. Example

```text
Heap used after GC = 260 MiB (stable)
Metaspace used     = 150 MiB (stable)
Process RSS        = 650 MiB -> 1.5 GiB after redeploys
```

This points to a native/thread/direct-memory leak rather than old classloader heap retention.

### 22.2. What Else to Collect?

| Source | Data |
|---|---|
| OS/container | RSS, cgroup memory, limits, `OOMKilled` reason |
| JVM NMT | Java Heap, Class, Thread, Code, Internal, Arena categories |
| Thread dump | Thread counts, stack traces, and owners |
| Buffer pools | Direct/mapped buffer counts/bytes if exposed by JVM |
| OS FDs/sockets | Open descriptors, `ESTABLISHED` sockets, mapped files |
| TLS/native libraries | Contexts, allocations, and library versions |
| App resources | Open JDBC connections, broker consumers, async pools |

NMT misses external off-JVM and kernel allocations; investigate RSS vs NMT gaps rather than blindly labeling them leaks.

### 22.3. Correlating with Redeploys

If WAR background threads climb per cycle alongside NMT `Thread` growth, fix thread teardown. If direct buffers/socket connections climb per deploy, check HTTP clients, TLS pools, WebSocket subscriptions, and connection closing.

Never tweak OS sysctls or shrink `-Xmx` to squeeze RSS before locating the growing region.

## 23. Preventive Monitoring on Tomcat Clusters

### 23.1. Useful Metrics and Logs

| Signal | Meaning | Notes |
|---|---|---|
| Metaspace used/committed | Class metadata growth | Compare within same release/workload |
| Total loaded/unloaded classes | Whether class unloading happens | Affected by GC timing |
| Post-GC heap/old gen | Retained heap growth | Look beyond max heap alone |
| Live/daemon threads | Thread-based resource leaks | Verify names/owners |
| Process RSS/cgroup usage | Total footprint and OOM risk | Distinct from JVM heap |
| Open FDs/socket counts | Resource leaks | Compare against limits |
| App JDBC pool count/connections | App-owned pools lingering | Distinguish from shared pools |
| JMX registered MBeans | Lingering callbacks/contexts | Valid shared MBeans may exist |
| Deployment count/release ID | Leak time axis | Overlay on event timelines |
| Catalina leak warnings | Clues at Context stop | Insufficient alone to prove root |
| p95 latency/5xx/GC pauses | Customer impact | Page on SLOs, not slopes alone |

Metric names and exporters vary; Tomcat does not emit out-of-the-box Prometheus metrics for every GC root or old classloader.

### 23.2. Smarter Alerts Than Static Thresholds

An alert like "Metaspace > 500 MiB" misfires if a WAR legitimately uses 650 MiB. Combine:

- Growth rate per redeploy.
- Class unloading activity.
- Headroom against `MaxMetaspaceSize`/container limit.
- Live threads/FDs per release.
- GC pressure and latency/error impact.

Use windows long enough to separate warm-up from unbounded growth.

### 23.3. Protect Telemetry from Cardinality and PII

Never put per-classloader object IDs, raw session IDs, user IDs, or full exception messages in metric labels. Stick to low-cardinality labels like `service`, `node`, `release`, `environment`, and templated Contexts. Keep detailed root info strictly inside protected logs/dumps with defined retention.

### 23.4. Health Checks Cannot Prove Leak-Free Redeploys

A `/health/ready` returning HTTP 200 cannot tell if old loaders were GC'd. Never invoke Full GCs or `findleaks` from readiness probes. Separate **serving new requests** from **cleaning up post-redeploy resources**.

## 24. Safety When Collecting and Sharing Evidence

### 24.1. Heap Dumps Are Sensitive Data

HPROF files can expose:

- JWTs, access tokens, passwords/cookies in strings.
- User sessions and form data.
- SQL queries and database connection credentials.
- API client headers and HTTP payload buffers.
- Business documents and personal data.

Classify heap dumps as sensitive snapshots with encryption, ACLs, access logging, retention limits, and secure deletion. Never upload them to public issues, gists, or unapproved web tools.

### 24.2. Performance Impact

Capturing heap dumps eats disk and induces safepoints/pauses; class histograms and explicit GCs also cause latency spikes. JFR/NMT vary in overhead. When gathering production evidence:

1. Get approval for timing and blast radius.
2. Verify disk/headroom/monitoring.
3. Prefer canary or drained nodes if possible.
4. Bound capture duration and size.
5. Watch errors/latency post-capture.
6. Store artifacts securely per retention rules.

### 24.3. Never Use Forced Stops Just to Clear Memory

Force-killing a thread mid-transaction corrupts business state. Emergency full JVM restarts require readiness/draining and failover plans to avoid dropping traffic, sessions, or background jobs. The long-term goal remains **proper lifecycle cleanup**.

## 25. Common Mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| Raising `-Xmx` only | Metaspace/native leaks keep growing | Identify memory region and root |
| Relying on full restarts after every release | Masks WAR lifecycle bugs | Fix code and add redeploy regression tests |
| Calling `System.gc()` after every deploy | Causes GC pauses; cannot break strong refs | Clean up owning references |
| Calling a leak right after stop upon seeing an old loader | Unloading deferred or parallel Context active | Use steady windows + GC roots |
| Relying on RSS post-GC | RSS is not retained heap | Check heap, NMT, Metaspace, cgroups |
| Setting threads daemon without stopping them | Threads still retain old WAR | Cancel/shutdown/join |
| Ignoring interrupts | Background threads never exit | Respect cooperative cancellation |
| Just setting `executor = null` | Worker threads stay alive | Cancel tasks + shutdown/await |
| Resetting TCCL to system while keeping `Runnable` | Old classes stay referenced | Stop the thread cleanly |
| `ThreadLocal.set(null)` instead of `remove` | Entry can linger | `remove()` in `finally` |
| Cleaning `ThreadLocal` only on request threads | Async workers retain values | Clean up on every task |
| Adding listeners without stopping app executors | Listeners don't stop app threads | Implement explicit teardown |
| Enabling `clearReferencesStopThreads=true` | Can leave locks/transactions broken | Avoid forced thread stops |
| Deregistering all JDBC drivers | Breaks sibling applications | Scope strictly by owner |
| Closing shared JNDI pools from a WAR | Breaks sibling services | Respect ownership boundaries |
| Unregistering all MBeans | Deletes Tomcat's own MBeans | Unregister only app-owned `ObjectName`s |
| Keeping logging/tracing callbacks in global statics | Parent root pins old WAR | Unregister and close cleanly |
| Moving all JARs into Tomcat `lib` | Can create Common static roots | Design clean classloader boundaries |
| Relying solely on Manager `findleaks` | Omits roots, triggers Full GC | Use profiler and multi-cycle tests |
| Treating histograms as GC root graphs | Shows only counts/bytes by class | Inspect Dominator/Path to GC Roots |
| Dumping heap on a near-OOM node | Pauses, disk full, outage, secret risk | Use staging/canaries with approval |
| Deliberately testing thread leaks in production | Leaks real production resources | Use isolated staging |
| Ignoring JDK/Tomcat versions | Flags/defaults don't match | Check exact version docs |
| Counting class names only | Misses defining loader identity | Inspect `(Class, loader)` pairs |
| Mixing active parallel deploys into leak checks | False positives | Inspect only stopped Contexts |
| Stopping background consumers without commit waits | Lost/duplicated business events | Drain, await, enforce idempotency |

## 26. Release Checklist: Zero Leaks After Redeployment

### Ownership and Lifecycle

- [ ] Every thread, executor, scheduler, client, pool, and subscription has an explicit owner.
- [ ] `contextDestroyed()` or framework disposal halts new work and cleans up cleanly.
- [ ] Cancellation enforces deadlines; blocking I/O enforces timeouts.
- [ ] No orphaned timers or daemon worker threads remain.
- [ ] `ThreadLocal`/MDC/`SecurityContext` cleared in `finally` on every task.
- [ ] Async Servlets, WebSockets, and broker consumers close and unsubscribe cleanly.
- [ ] App-owned JDBC pools close; container-owned `DataSource`s are never closed by apps.
- [ ] JDBC registrations, MBeans, and metrics/listeners are cleaned up by owner.
- [ ] App-owned async logging/tracing appenders shut down properly.
- [ ] JVM shutdown hooks are not misused for Context teardown.
- [ ] No parent/static registries hold callbacks from stopped WARs.

### Tomcat/JVM

- [ ] Documented Tomcat/JDK/GC versions, Contexts, and parallel deployment modes.
- [ ] Reviewed `JreMemoryLeakPreventionListener` role.
- [ ] Evaluated `ThreadLocalLeakPreventionListener` against Executors/Contexts.
- [ ] Left forced thread-stop flags disabled by default.
- [ ] Monitored heap, Metaspace, threads, RSS, and FDs.
- [ ] Procedures ready to capture classloader stats and GC logs.
- [ ] Manager/JMX restricted to admin networks and proper roles.
- [ ] Heap dumps and JFR files handled as sensitive data.
- [ ] Never used explicit GC as a health check.

### Verification

- [ ] Ran repeated stop/deploy cycles in staging under representative traffic.
- [ ] Evaluated old loaders only after old Contexts truly stopped.
- [ ] Confirmed old loader count does not climb linearly.
- [ ] Confirmed thread counts, FDs, and app-owned pool conns stay flat across cycles.
- [ ] Confirmed post-GC heap, Metaspace used, and RSS plateau sensibly.
- [ ] Zero remaining Tomcat warnings for fixed resources.
- [ ] Heap GC root paths prove zero abnormal retention.
- [ ] Application workflows, health, auth, and DB behavior remain intact.
- [ ] Verified no duplicate scheduled tasks or broker consumers exist.
- [ ] Canary/rollback/emergency full JVM restart plans documented.

## 27. Key Takeaways

- Context redeployments usually create a **new `WebappClassLoader`**; the old loader requires zero remaining strong references to be eligible for class unloading.
- **Classloader leaks** can grow Heap, Metaspace, live thread counts, and native memory across cycles.
- Custom threads, `ThreadLocal`s on pooled workers, JDBC/global registries, JMX MBeans, logging, schedulers, HTTP clients, and callbacks are common roots.
- Static fields inside a WAR **do not automatically leak the classloader** if the entire graph has no external GC roots.
- Daemon threads do not stop on undeploy; cooperative `shutdown/cancel/await` contracts matter.
- Call `ThreadLocal.remove()` in `finally` on **every task/thread**, including async execution.
- `ServletContextListener.contextDestroyed()` handles WAR teardown, while crashes/`SIGKILL` still require external recovery.
- `JreMemoryLeakPreventionListener` and `ThreadLocalLeakPreventionListener` assist yet do not replace app-owned resource cleanup.
- Never enable `clearReferencesStopThreads=true` blindly to paper over leaks.
- `/manager/text/findleaks` triggers Full GC and has limits; restrict to staging/approved diagnostics, never health probes.
- Metrics spot trends; `jcmd`, heap dumps, and **Path to GC Roots** prove causes.
- Class unloading is deferred; warm-up/parallel deployment can legitimately increase classes.
- Heap dumps carry sensitive data, trigger pauses, and eat disk; treat them as secret-bearing artifacts.
- JVM restarts clear old process leaks, yet **only fixing lifecycle code** prevents recurrence.
- Strong practice means explicit ownership, bounded teardown, multi-round redeploy tests, and telemetry correlation.

## Official References

This lesson references **Apache Tomcat 11.0.29 (2026-11-09)**, Jakarta Servlet, HotSpot/JDK, and Apache Wiki documentation as of **2026-11-28**. The historical *MemoryLeakProtection* wiki describes many Tomcat 6/7 workarounds useful for understanding GC roots, yet defaults should not be copied verbatim to Tomcat 11.

- [Apache Tomcat 11 — Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html)
- [Apache Tomcat 11 — Context Configuration Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Lifecycle Listener Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/listeners.html)
- [Apache Tomcat 11 — Manager App / Finding memory leaks](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html#Finding_memory_leaks)
- [Apache Tomcat 11 — WebappClassLoaderBase API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/loader/WebappClassLoaderBase.html)
- [Apache Tomcat 11 — ThreadLocalLeakPreventionListener API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/core/ThreadLocalLeakPreventionListener.html)
- [Apache Tomcat 11 — JreMemoryLeakPreventionListener API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/core/JreMemoryLeakPreventionListener.html)
- [Apache Tomcat — Memory Leak Protection (historical wiki)](https://cwiki.apache.org/confluence/display/TOMCAT/MemoryLeakProtection)
- [Apache Tomcat 11 — Logging How-To](https://tomcat.apache.org/tomcat-11.0-doc/logging.html)
- [Apache Tomcat 11 — JNDI DataSource How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-datasource-examples-howto.html)
- [Jakarta Servlet 6.1 — ServletContextListener API](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/ServletContextListener.html)
- [Oracle JDK 21 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/21/troubleshoot/diagnostic-tools.html)
- [Oracle JDK 21 — The jcmd Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html)
- [Oracle JDK 21 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html)
- [Eclipse Memory Analyzer](https://eclipse.dev/mat/)
