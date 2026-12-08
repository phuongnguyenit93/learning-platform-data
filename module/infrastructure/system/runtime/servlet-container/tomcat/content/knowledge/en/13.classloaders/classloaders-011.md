# Reloading Applications and Webapp Classloader Lifecycle

When a Java web application on Apache Tomcat is **reloaded**, Tomcat does not merely call a Servlet again or reread a few configuration files. The container stops the web application Context lifecycle and restarts it, during which **the old Webapp ClassLoader stops serving and a new Webapp ClassLoader is typically created** to load the application's classes, resources, and libraries. `static` fields and singletons belonging to classes defined by the old loader do not automatically transfer to the new loader.

This mechanism allows updating code and refreshing a WAR's state without restarting the entire Tomcat instance. However, it introduces resource management requirements: threads, ThreadLocals, drivers, callbacks, caches, and objects created by the old classloader must be released at the right time. If any reference remains from an object outliving the Context, the old classloader cannot be garbage collected, causing a **classloader leak** and growing memory usage across reloads/redeploys.

## 1. Context: Tomcat hosting multiple applications in the same JVM

A single Tomcat instance can deploy multiple Contexts, such as `/orders`, `/reports`, and `/inventory`. Each Context typically has its own Webapp ClassLoader, loading from that specific application's `WEB-INF/classes` and `WEB-INF/lib`.

```mermaid
flowchart TB
    COMMON[Tomcat Common ClassLoader]
    ORDER[Webapp ClassLoader /orders]
    REPORT[Webapp ClassLoader /reports]
    INVENTORY[Webapp ClassLoader /inventory]
    COMMON --> ORDER
    COMMON --> REPORT
    COMMON --> INVENTORY
    ORDER --> A[OrderServlet and orders libraries]
    REPORT --> B[ReportServlet and reports libraries]
    INVENTORY --> C[InventoryServlet and inventory libraries]
```

This diagram illustrates class-loading relationships, not a claim about delegation order for every package. Tomcat has rules prioritizing application classes alongside exceptions for core classes and the Servlet API; exact details depend on Tomcat version and Loader configuration.

When reloading only `/orders`, the goal is reinitializing **Context `/orders`** without directly disrupting the lifecycle of `/reports` or `/inventory`. Nonetheless, the applications still share the same JVM, so a memory leak or heavy CPU activity from `/orders` can still affect the whole instance.

## 2. Distinguishing reload, restart, redeploy, and class hotswap

| Operation | Scope | Main effect on Webapp ClassLoader |
|---|---|---|
| **Reload Context** | Single Context | Stops the old web application and reinitializes it; usually creates a new Webapp ClassLoader for the same application definition |
| **Stop then start Context** | Single Context | Transitions the Context through stop and start lifecycles; classloader/runtime may be recreated |
| **Redeploy WAR** | Replaces application/artifact or deployment definition | Tears down the old version's lifecycle and initializes Context for the new version, usually with a new classloader |
| **Restart Tomcat** | Entire JVM/instance | Every Context stops; the JVM and all classloaders are recreated when the new process starts |
| **JVM HotSwap / instrumentation** | Tool-supported classes | Alters already-loaded classes via JVM mechanisms; not equivalent to Tomcat Context reload |

Reload is **not** asking Java to "redefine classes inside the old classloader." In the JVM, a class is tied to its defining loader; to load a different version of a class with the same name under normal mechanisms, the container creates a new loader and routes requests to new instances.

Reload is also not the same as swapping a WAR automatically. When releasing a new application version, use an explicit artifact-replacement/redeploy workflow instead of assuming a `reload` button will fetch a new build from somewhere unspecified.

## 3. Webapp ClassLoader follows the Context lifecycle

High-level steps in a deploy and reload cycle:

1. Tomcat locates the WAR, application directory, or Context descriptor.
2. The container creates and configures the Context, Webapp Loader, and required resources.
3. The Webapp ClassLoader loads the web application's classes and libraries; the container initializes Listeners, Filters, and Servlets per the Servlet API contract and configuration.
4. The Context serves requests using objects defined by the active loader.
5. Upon receiving a reload request, the Context transitions through its stop lifecycle; in-flight requests and tasks must be handled per stop policy.
6. Application and container cleanup/destroy callbacks execute per their respective lifecycles.
7. The old Webapp Loader/classloader is stopped and no longer serves as the active Context's loader.
8. The Context starts again with a new classloader, reloads code/resources, and instantiates fresh application objects.
9. The old classloader is actually reclaimed by the JVM **only when no strong references retain it or its classes/objects** and GC runs collection.

```mermaid
flowchart TD
    A[Running Context - Loader A] --> B[Reload requested]
    B --> C[Stop accepting and drain requests per lifecycle]
    C --> D[Filter, Servlet, Listener, and resource cleanup]
    D --> E[Stop Webapp Loader A]
    E --> F[Initialize Context and Webapp Loader B]
    F --> G[Initialize new Servlet, Filter, Listener]
    G --> H[Context serves requests with Loader B]
    E --> I{Is Loader A still referenced?}
    I -->|No| J[Eligible for GC reclamation]
    I -->|Yes| K[Classloader leak requiring investigation]
```

This is a logical model, not an official internal state diagram for every Tomcat version. Exact ordering among individual listeners, Servlets, Loaders, Managers, and resources depends on implementation and version. Do not write business code relying on internal ordering not guaranteed by the Servlet Specification.

## 4. Which components are reinitialized?

A reload affects far more state layers than just Servlet instances:

| Component | What to watch on reload |
|---|---|
| Servlets and Filters | Old instances go through stop lifecycle; new instances are created and `init()` is called accordingly |
| `ServletContextListener` | Receives Context destroy/initialize events per Servlet lifecycle |
| Webapp ClassLoader | A new loader defines application classes after reload |
| `static` fields on WAR classes | Old state does not automatically carry over to corresponding classes in the new loader |
| Spring ApplicationContext or framework container | Usually closes and recreates beans/context per framework Servlet lifecycle integration |
| In-JVM caches | Application-scoped caches are refreshed, whereas Common/global caches may not be |
| Application executors/threads | Must be stopped explicitly; long-lived threads can retain the old loader |
| Connection pools / JNDI resources | Depends on whether owned by the application or container; close via the proper owner |
| `HttpSession` | May be lost or preserved/restored depending on Session Manager, serialization, and config |
| Temp files, uploads, external data | Do not vanish just because the loader changed; require cleanup and persistence policies |

Do not use reload as a default tool to clear corrupted state. Data in databases, Redis, filesystems, shared caches, or `static` fields in the Common ClassLoader can persist across Context reloads.

## 5. Class identity changes after reload

The JVM determines runtime class identity from **binary name** and **defining classloader**. A class `com.example.Order` defined by loader A is not the same runtime type as `com.example.Order` defined by loader B after reload.

```text
Before reload: (com.example.Order, WebappLoader A)
After reload:  (com.example.Order, WebappLoader B)

Both types may share the same name and bytecode,
yet they are not identical in the JVM.
```

If a Common-level singleton retains an `Order` instance from loader A and the new application attempts to cast that instance to `Order` defined by loader B, a `ClassCastException` can occur despite identical class names.

Example code printing the defining loader:

```java
Class<?> type = com.example.Order.class;
System.out.println("Class: " + type.getName());
System.out.println("Defined by: " + type.getClassLoader());
```

In a diagnostic environment, comparing the classloader **before and after reload** confirms the class was redefined in a new loader. Do not treat printing the same package/class name as proof the application is running new code.

## 6. `static` state and singletons after reload

Consider a simple counter in `WEB-INF/classes`:

```java
package com.example.orders;

import java.util.concurrent.atomic.AtomicLong;

public final class OrderCounter {
    private static final AtomicLong TOTAL = new AtomicLong();

    private OrderCounter() {
    }

    public static long next() {
        return TOTAL.incrementAndGet();
    }
}
```

Within a running Context, concurrent requests share `OrderCounter.TOTAL` on the class defined by the active loader. After reload, when the class is loaded by the new loader, a fresh `TOTAL` instance exists and typically starts over from `0`.

Do not store order numbers, balances, job state, idempotency keys, or critical business state solely in `static` fields if data must survive reloads/restarts. Use a database, durable queue, or storage with explicit transactional semantics.

If `OrderCounter` sits in a JAR under `CATALINA_BASE/lib` and is defined by the Common ClassLoader, reloading a WAR does not reinitialize that class. A Common-level `static` singleton can even retain objects from the old WAR, causing a leak. Hence, **where a class is loaded** determines state scope, not class names or JAR names.

## 7. When does Tomcat reload automatically?

Tomcat provides the `reloadable` attribute on **Context**. This mode allows Tomcat to watch for changes to web application classes and JARs and trigger a reload when changes are detected.

Example Context descriptor with Loader:

```xml
<Context reloadable="true" />
```

This example merely illustrates syntax; Tomcat versions have specific rules and defaults. Do not assume every file change inside a WAR triggers reload, or that watchers pick up changes instantaneously. For Contexts using packaged WARs, replacing the artifact can trigger a **redeploy** rather than a mere reload, depending on `autoDeploy`, `unpackWARs`, and Host mechanics.

In production environments, automatic class watching should generally be disabled in favor of a controlled release process:

```xml
<Context reloadable="false" />
```

Reason: watching for changes adds background overhead, and uncontrolled file edits could reload a Context mid-traffic. `reloadable="false"` **does not** block operators from manually triggering reloads via Manager or prevent other Host redeploy mechanisms.

## 8. Differences among `reloadable`, `autoDeploy`, and Manager reload

| Mechanism | Watched / controlled target | Risk when misused |
|---|---|---|
| Context `reloadable` | Class/JAR changes within the app per Context/Loader monitoring | Unexpected reload when copying files or updating classes |
| Host `autoDeploy` | Artifacts and deployment descriptors watched by Host at runtime | Incomplete WAR copies or out-of-band edits triggering redeploy |
| Host `deployOnStartup` | Artifacts present when Host boots | Mistaken for a runtime watcher while Tomcat is running |
| Manager `/reload` | Explicit command to reload a Context | Mistaken for deploying a new WAR or a graceful rollout mechanism |
| Manager `/deploy?update=true` | Updates deployment via Manager | Can swap artifacts and drop runtime state/sessions unexpectedly |

In `server.xml`, Host can be configured as:

```xml
<Host name="localhost"
      appBase="webapps"
      autoDeploy="false"
      deployOnStartup="true"
      unpackWARs="true" />
```

There is no single switch controlling all reload/redeploy paths. Operations teams must standardize deployment methods, artifact write permissions, and change monitoring so watchers and CI/CD do not interfere with the same Context.

## 9. Manual reload via Tomcat Manager

The Tomcat Manager text API provides a command to reload a deployed Context:

```bash
curl --fail --user "$TOMCAT_USER:$TOMCAT_PASSWORD" \
  "https://tomcat-admin.example.internal/manager/text/reload?path=/orders"
```

This command is illustrative. Manager must be deployed, the account must hold an appropriate role (typically `manager-script` for the text API), and admin endpoints must be protected by HTTPS, internal networking, and authentication policies. Never expose Manager publicly just to enable reloads.

Before invoking reload, know:

1. Exact Context path and current Context state.
2. Which `appBase`/`docBase` holds the WAR currently served by Tomcat.
3. Whether in-flight requests and background tasks can finish or must be drained.
4. Whether sessions must be preserved across the reload.
5. Whether rollback or traffic re-enabling procedures exist if startup fails.

After running reload, verify API responses, Context logs, health endpoints, and the **build ID** reported by the application. A successful command return does not guarantee all external dependencies are ready or the new app meets full functional health.

## 10. Servlet/Filter/Listener lifecycle during a reload

When a Context stops, the container coordinates lifecycle callbacks per the Servlet API contract and Tomcat's implementation. Components typically hold these responsibilities:

- **Servlet:** finish permitted work and release resources in `destroy()`.
- **Filter:** clean up Filter resources and context in `destroy()`; request data must never be held in instance fields.
- **ServletContextListener:** close application-created objects in `contextDestroyed()`.
- **Async tasks:** stop accepting new work, complete/cancel safely, and never touch response/request after Context shutdown.
- **JNDI resources:** if owned by Tomcat, the container manages lifecycle; applications should not globally close resources they do not own.

Do not treat Servlet `destroy()` or `contextDestroyed()` as a JVM shutdown hook: reloading a Context **does not** terminate the JVM. Conversely, do not rely on callbacks executing if the process receives `SIGKILL`, crashes, or loses power.

Callbacks must have bounded timeouts or at least an explicit exit policy. A thread refusing to stop can stall reloads or outlive the reload and retain the old loader.

## 11. Designing cleanup for application-owned resources

Example of an application creating its own Executor in `ServletContextListener`:

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

@WebListener
public final class JobLifecycle implements ServletContextListener {
    private ExecutorService worker;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        worker = Executors.newFixedThreadPool(4);
        event.getServletContext().setAttribute("jobExecutor", worker);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext().removeAttribute("jobExecutor");
        if (worker == null) {
            return;
        }

        worker.shutdown();
        try {
            if (!worker.awaitTermination(20, TimeUnit.SECONDS)) {
                worker.shutdownNow();
            }
        } catch (InterruptedException interrupted) {
            worker.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

This illustrates resource lifecycle management. If tasks write to databases or call external services, `shutdownNow()` only issues an interrupt request; it **does not** automatically roll back business work or guarantee tasks stopped. Proper idempotency, transactions, retries, and drain policies are still required.

With Spring or CDI, prefer the framework's lifecycle mechanisms and let the container create/close beans. Avoid letting a framework manage an Executor while also shutting down the same Executor manually elsewhere; duplicate shutdown handling can cause race conditions on reload.

## 12. ThreadLocal and worker threads outliving the Context

Tomcat uses worker threads to serve many requests. A request may store data in a `ThreadLocal`:

```java
private static final ThreadLocal<String> TENANT = new ThreadLocal<>();

public void handle(String tenant, Runnable task) {
    try {
        TENANT.set(tenant);
        task.run();
    } finally {
        TENANT.remove();
    }
}
```

Problems arise if code forgets `remove()`: container pool worker threads survive across Context reloads, and a thread's ThreadLocal table can still hold objects from the old Webapp ClassLoader. This can both leak context across requests and prevent the classloader from being garbage collected.

Note: `ThreadLocal` is bound to the **current thread**, not the request or Webapp Context. Calling `remove()` on another thread **does not** clear entries on a worker thread used earlier. Therefore, you cannot clean it up thoroughly by sweeping once inside listener shutdown; cleanup must occur right at every request/task boundary via `finally`.

Do not store entire `HttpServletRequest`, `HttpSession`, JPA EntityManager, or large object graphs in ThreadLocals. Hold minimal context only when truly necessary, and use request attributes or explicit parameters whenever possible.

## 13. Thread Context ClassLoader (TCCL)

Each thread has a context classloader that libraries can use to look up classes or providers, such as with `ServiceLoader` and framework SPIs. Tomcat generally sets an appropriate TCCL when invoking web application code.

```java
Thread thread = Thread.currentThread();
ClassLoader current = thread.getContextClassLoader();
System.out.println("TCCL=" + current);
```

A self-created thread or shared pool task can retain the old Context's TCCL. If the thread outlives the stopped application, this TCCL reference alone prevents the old loader from being freed.

If you genuinely must switch the TCCL for an operation, restore the old value in `finally`:

```java
Thread currentThread = Thread.currentThread();
ClassLoader previous = currentThread.getContextClassLoader();

try {
    currentThread.setContextClassLoader(applicationLoader);
    invokeLibraryThatUsesServiceLoader();
} finally {
    currentThread.setContextClassLoader(previous);
}
```

Do not store `applicationLoader` or an old TCCL in a Common-level singleton for long-term reuse. If logic must run asynchronously, capture needed data and design an explicit task lifecycle; passing an indefinitely long-lived classloader is an anti-pattern.

## 14. Typical references causing classloader leaks

For the old loader to be GC'd, removing direct references to it is not enough: **every strong reference chain from living objects to classes/objects of the old loader must be severed**.

```mermaid
flowchart TD
    ROOT[GC Root: thread or Common static]
    ROOT --> REF[ThreadLocal / callback / MBean / cache]
    REF --> OBJ[Object created by old WAR]
    OBJ --> CLASS[Class defined by Loader A]
    CLASS --> LOADER[Webapp ClassLoader A]
```

| Reference retainer | Risk | Control measure |
|---|---|---|
| Self-created application thread | Thread or TCCL retains old WAR classes | Stop thread, let tasks finish, and check termination |
| `ThreadLocal`/MDC | Tomcat worker holds values from old WAR | `remove()`/clear at the end of every request and task |
| Executor/Timer/Scheduler | Queues or callbacks retain old lambdas/classloaders | Stop accepting work; shut down and drain queues per policy |
| `DriverManager` JDBC driver | Globally registered driver retains loader | Unregister application-registered drivers by proper owner |
| JMX MBean or JVM listener | Global registry holds application objects | Unregister in Context lifecycle |
| Static cache in Common library | Server-level singleton retains WAR objects | Evict entries on undeploy or avoid caching webapp objects |
| Custom logging framework/handler | Appenders, threads, or callbacks keep running | Stop application-owned logging resources |
| Thread context classloader | Long-lived thread retains old loader | Restore TCCL and shut down application threads |
| Native library / resource | Non-heap state outlives loader | Follow library load/unload mechanics and limits |

A temporary object inside a WAR pointing to another object **belonging to the same loader** does not cause a leak on its own once the entire graph is unreachable from GC roots. Leaks occur when there is a **reference outside the webapp's lifecycle**, not simply because Java has `static` fields.

## 15. JDBC drivers and container-managed resources

An application may place a JDBC driver in `WEB-INF/lib`, while Tomcat may create a datasource through a Common-level resource factory. The two models have different owners:

- Driver/datasource initialized and registered directly by the application: the application must close its pool and clean up driver registrations it created when the Context stops.
- Datasource created and managed by Tomcat via JNDI `<Resource>`: resource lifecycle belongs to the container; the application should generally just look up and use `DataSource` per contract rather than closing the entire Tomcat-owned pool itself.

Standard lookup example:

```java
import javax.naming.InitialContext;
import javax.sql.DataSource;

DataSource dataSource = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/Orders");
```

When fixing memory leaks, do not deregister every JDBC driver JVM-wide or close all datasources: doing so can break other applications on the same Tomcat. Clean up only resources your Context actually owns, and verify the classloader locations of drivers and factories.

## 16. Are sessions preserved on reload?

The Servlet API defines `HttpSession`, yet does not guarantee every reload/redeploy preserves all session attributes. Tomcat supports multiple Manager, persistence, and clustering configurations; exact behavior depends on version, configuration, attribute serializability, and Context path.

Factors to evaluate:

1. Are sessions held in Context RAM or external storage outside the JVM?
2. Does the Session Manager persist and restore sessions across the reload lifecycle?
3. Can attributes serialize/deserialize between classloaders A and B?
4. Does the new code still have compatible classes and `serialVersionUID`?
5. In a cluster, can requests route to another node while the Context stops?

If a `Cart` was stored in session using an old WAR class, after reload the new build may fail to read the serialized data if the class changed incompatibly. For critical data, prefer databases, distributed caches, or versioned session models. Do not treat a single successful reload in staging as a guarantee that sessions will survive all future releases.

## 17. In-flight requests during reload: drain traffic

Reload is not a zero-downtime mechanism by default. While the Context stops and restarts, requests can be interrupted, fail, or find no ready application to serve them. Long-running requests, Servlet async, WebSockets, SSE, file uploads, and background tasks require dedicated handling.

Production workflow across multiple instances:

1. Mark one instance not ready or deregister it from the load balancer.
2. Wait for the proxy/ingress to stop sending new requests and allow in-flight requests to drain within a timeout.
3. Perform the Context reload or redeploy on the drained instance.
4. Verify logs, health endpoints, the new classloader, and dependency readiness.
5. Return the instance to the pool, then repeat on the next instance.

If running a single Tomcat instance, reloads cause brief downtime. Schedule maintenance windows or notify users if traffic cannot be shifted. For safe rollbacks and zero-downtime releases, deploying the new version to another instance/group and shifting traffic is generally preferable to reloading in place on a single instance.

## 18. Observing classloaders from inside the application

In a test environment, you can log classloader identity and build version at application startup:

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public final class LoaderDiagnostic implements ServletContextListener {
    @Override
    public void contextInitialized(ServletContextEvent event) {
        ClassLoader loader = getClass().getClassLoader();
        event.getServletContext().log("Webapp loader=" + loader);
        event.getServletContext().log("Build=" +
                event.getServletContext().getInitParameter("buildId"));
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext().log("Stopping loader=" +
                getClass().getClassLoader());
    }
}
```

If logs record a new loader after reload, that matches the Context having been reinitialized. Combine this with build IDs and artifact checksums to verify **which code version** is running; a new loader could still have loaded the exact same old WAR.

Never log secrets, credentials, or all system properties. Never expose endpoints returning classpath/loader details to the Internet, as they reveal internal system structure.

## 19. Observing from the JVM: class unloading, threads, and Metaspace

On modern JDK/HotSpot builds, JVM diagnostic tools can observe class loading and class unloading. Example (run in authorized environments):

```bash
# List classloaders and related statistics (if supported by JVM).
jcmd <PID> VM.classloader_stats

# Thread dump to spot background threads retaining old code or TCCL.
jcmd <PID> Thread.print

# Heap histogram: one data point to spot abnormal object counts.
jcmd <PID> GC.class_histogram
```

Available commands depend on JDK, implementation, attach permissions, and runtime configuration. On some JVMs, commands may be unavailable or carry significant cost; verify before running in production. Use JFR, GC/class-loading logs, or heap dumps for deep analysis.

To log class load/unload events from startup on JDKs supporting unified logging, consider:

```text
-Xlog:class+load=info,class+unload=info
```

Class unloading does not necessarily happen immediately after a reload command. The garbage collector decides when to reclaim an eligible loader. Never call `System.gc()` repeatedly as a memory-leak fix: if strong references remain, GC cannot reclaim the old loader regardless of collection requests.

Metaspace growing after a couple of reloads can reflect caches, JIT, class loading, or normal GC behavior; conclude a leak only when there is evidence of **old loaders staying reachable and accumulating across multiple cycles**, especially with steadily growing retained memory.

## 20. Workflow to investigate classloader leaks after reload

A practical workflow:

1. Record reload timestamps, Context path, build ID, thread counts, and baseline heap/Metaspace before testing.
2. Perform controlled reloads on staging under representative traffic.
3. Inspect Tomcat logs at Context stop for warnings about unstopped threads, ThreadLocals, JDBC drivers, or unreleased resources.
4. Capture thread dumps to find `Timer`, `pool-*`, `scheduler-*`, or app-created threads still running after Context stop.
5. With evidence of unrecovered memory growth, capture a heap dump/JFR and trace retained reference paths from GC roots to old Webapp ClassLoaders.
6. Check common paths: Common static caches, ThreadLocalMap, TCCL, JMX registries, callbacks, datasources, and loggers.
7. Fix cleanup code in the resource owner's lifecycle; do not blindly purge objects or drivers JVM-wide.
8. Rerun multiple deploy/reload cycles and verify old loader counts stop growing persistently.

Do not rely solely on loaded class counts or short-term heap growth as proof. Cross-check dead loader counts, GC behavior, and retained graphs. If the JVM hosts multiple applications, classify objects by **Context/classloader** instead of blaming all memory pressure on the most recently reloaded Context.

## 21. Common errors and remediation

| Symptom | Possible cause | Remediation |
|---|---|---|
| Old code still runs after reload | Stale artifact, wrong `docBase`, or WAR not redeployed | Check WAR checksum, build ID, and Context deployment source |
| `ClassCastException` with same class name | Old loader object passed to new loader code | Trace both types' classloaders and Common singletons |
| `NoClassDefFoundError` only after reload | Old thread/callback ran after loader stopped or dependency failed to load | Stop tasks before Context stop; check stack trace and classpath |
| Tomcat warns app threads failed to stop | Executor, scheduler, or Timer was not shut down | Move cleanup into lifecycle and await termination with timeout |
| Logs warn of ThreadLocal leak | Worker retained values from an old request | `remove()` in `finally` on the right worker and inspect task decorators |
| Metaspace grows across reloads | Old loaders retained or classloading pressure | Combine classloader stats, heap dumps, and GC root analysis |
| Sessions lost after reload | Session Manager lacks persistence or attributes incompatible | Check Manager and serialization; store durable state outside JVM |
| Reload causes 503/connection resets for users | Context interrupted while proxy still sends traffic | Drain traffic and do rolling rollouts across multiple instances |
| App A fails after App B reloads | Shared Common library/cache/resource or JVM contention | Inspect common lib, global static state, and shared resources |
| `ClassNotFoundException` in background task | Task TCCL is wrong or library loaded in another loader | Analyze TCCL, Executor ownership, and SPI discovery |

## 22. Lab exercise: spotting new loaders and detecting leaks

The goal is observing loader lifecycle across two consecutive reloads in a test environment.

1. Deploy a WAR containing `LoaderDiagnostic` above and an endpoint returning `buildId` from `ServletContext`.
2. Call the endpoint multiple times; record the build ID and `Webapp loader=...` log lines.
3. Trigger Manager reload for that Context, wait for health check success, and call the endpoint again.
4. Compare loader identifiers before/after; confirm the WAR loaded from the right artifact source.
5. Record thread counts and classloader stats via JDK tools if supported.
6. Run several more reload cycles; observe leak warnings and memory trends.
7. Create an intentional Executor in testing and ensure `contextDestroyed()` shuts it down; verify workers exit before the new Context starts.
8. In a separate staging fault test, remove cleanup to observe thread leak warnings, then restore safe code and compare.

Never run intentional memory-leak experiments in production, never expose diagnostic endpoints publicly, and never write assertions assuming deterministic immediate GC unloading of classloaders.

## 23. Checklist for safe production reloads

- Confirm why a reload is needed; if a new WAR version is required, choose an appropriate redeploy/rollout.
- Verify the exact Host, Context path, `docBase`, and current build ID.
- Keep `reloadable` from triggering reloads outside the release pipeline unless truly needed.
- Drain requests before reloading and set reasonable timeouts for long/async requests.
- Stop schedulers, consumers, Executors, and app-created threads when the Context stops.
- Clear ThreadLocal/MDC in `finally`; never retain classloaders on long-lived threads.
- Unregister application-owned MBeans, callbacks, and drivers.
- Distinguish Tomcat-level datasources from application-created resources before closing.
- Assess session persistence, serialization, and cross-version compatibility.
- Keep artifacts immutable; verify checksums/build IDs after reload/redeploy.
- Monitor logs, thread dumps, heap/Metaspace, and classloader stats over multiple cycles.
- Maintain a rollback plan and enough instances if zero downtime is required.
- If strong resource/security isolation is needed, choose separate JVMs or containers rather than relying on Webapp ClassLoader reloads.

## 24. Self-check questions

1. Why does Tomcat normally create a new Webapp ClassLoader on Context reload rather than reloading classes into the old loader?
2. Does a `static` field belonging to a WAR retain its value after reload? When could it still persist?
3. Distinguish Context `reloadable`, Host `autoDeploy`, and Tomcat Manager `/reload`.
4. Why can a class with the same binary name before and after reload throw `ClassCastException`?
5. Why must `ThreadLocal.remove()` run on the exact worker thread that set it?
6. How can TCCL keep an old Webapp ClassLoader alive after undeploy?
7. Which component should close a datasource belonging to a Tomcat JNDI Resource?
8. Does reloading a Context guarantee preserving all HttpSessions? Which factors govern this?
9. Why is short-term Metaspace growth insufficient to conclude a classloader leak?
10. Design a staging test confirming no threads from an old WAR survive after three reloads.

## 25. Conclusion

Reloading a Context in Tomcat typically executes a **stop old app and initialize new app** lifecycle, where a fresh Webapp ClassLoader redefines the WAR's classes and runtime state. The old loader is not reclaimed merely because the Context stopped; the JVM reclaims it only once references from threads, ThreadLocals, TCCLs, caches, callbacks, drivers, and server-level resources have been released. Therefore, safe reloads require owner-aligned cleanup, session/async task control, classloader observability, and multi-cycle testing. For production systems, pair explicit artifact management, traffic draining, health checks, and rollout/rollback workflows rather than treating reload as a zero-disruption update mechanism.
