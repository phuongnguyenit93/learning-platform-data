# Diagnosing Tomcat Failing to Stop Due to Background Tasks or Unclosed Resources

## 1. Scope and Objectives

A Java application running on **Apache Tomcat** may serve requests normally yet fail to stop cleanly during a WAR redeploy, web application stop, or full Tomcat process shutdown. The stop command runs and connectors may stop accepting requests, yet the JVM stays alive; or shutdown hangs inside an application destroy callback, waiting on an executor or closing an external connection. Common culprits include application-created background threads, periodic tasks without cancellation logic, incomplete asynchronous requests, unclosed connection pools, held I/O resources, and global references pinning the webapp classloader.

This lesson belongs to the **Troubleshooting** chapter in the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module. It focuses on separating web application shutdown from JVM exit, identifying the task or resource owner, and fixing lifecycle management so Tomcat can stop and restart safely.

After completing this lesson, learners will be able to:

- Distinguish stopping a context, stopping Tomcat, and exiting the JVM.
- Identify unmanaged threads, un-shutdown executors, and blocked lifecycle callbacks.
- Collect thread dumps, Catalina logs, and runtime metrics to pinpoint the root cause.
- Manage lifecycles for executors, schedulers, JDBC, HTTP clients, sockets, streams, `ThreadLocal`, and shared resources.
- Handle async Servlets and WebSockets cleanly during application shutdown.
- Design graceful shutdown, request draining, finite timeouts, and repeated redeploy tests.

Examples use Tomcat 10.1, Jakarta Servlet, and Java 17+. Log filenames, configuration attributes, and implementation details can vary across Tomcat versions, JVMs, frameworks, and service/container runners. Always check against your running version.

## 2. Distinguishing Three Stop States

Before hunting for the root cause, establish precisely what has not completed:

| State | What is stopped? | Completion signal |
|---|---|---|
| Stopping a web application/context | Servlets, filters, listeners, sessions, and webapp resources | Context transitions to stopped/undeployed; app can be redeployed |
| Stopping Tomcat Server | Contexts, services, connectors, executors, and container components | Tomcat lifecycle completes; server no longer accepts requests |
| Exiting the JVM | Entire Java process | PID/process terminates; OS reclaims process resources |

These three states are related but distinct. For example, Tomcat may stop its connectors and undeploy the context cleanly while an application-created non-daemon thread keeps running. That thread can pin the webapp classloader and keep the JVM alive long after container components have shut down.

Conversely, if `ServletContextListener.contextDestroyed()` blocks indefinitely on a network call, context shutdown itself may never finish. A forgotten file descriptor or JDBC connection does not necessarily keep the JVM alive on its own; however, tasks waiting on that resource, un-shutdown pools, or blocked cleanup code can stall shutdown indefinitely.

```mermaid
flowchart TD
    A["Receive stop command"] --> B["Stop accepting new traffic / drain"]
    B --> C["Tomcat stops contexts"]
    C --> D["Destroy callbacks and app cleanup"]
    D --> E["Stop connectors, services, and container"]
    E --> F["JVM exits"]
    D --> G{"Task or cleanup hanging?"}
    G -- "Yes" --> H["Thread dumps + logs + identify owner"]
    H --> I["Cancel task / close resource with timeout"]
    I --> D
    G -- "No" --> E
```

If logs show contexts and connectors stopped while the process remains alive, hunt for background threads, shutdown hooks, or non-Tomcat components still running. If logs stall mid-destroy callback or component stop, investigate whatever is blocking that lifecycle step before chasing remaining threads.

## 3. Common Symptoms

### 3.1. Tomcat Stopped, Yet the Java Process Remains Alive

- The stop script returns or logs report contexts/connectors stopped, yet the Java PID stays running.
- Thread dumps still contain application-named threads such as `inventory-scheduler`, `report-worker-1`, `Timer-0`, or `pool-4-thread-1`.
- The JVM exits only after the background thread finishes, or after an administrator force-kills the process.
- Repeated redeploys multiply threads with identical names or keep old classloaders pinned.

This is the classic signature of threads or executors not managed alongside the webapp lifecycle. Still, inspect stack traces to distinguish threads actively doing work from threads waiting on queues, sockets, or native I/O.

### 3.2. Stop Command Hangs During Context Destruction

- Logs record stop/undeploy starting but never print completion.
- The lifecycle thread blocks in `awaitTermination()`, `join()`, JDBC, an HTTP call, a lock, or file I/O.
- `contextDestroyed`, `@PreDestroy`, `Servlet.destroy`, or framework shutdown hooks run excessively long.
- A background task holds a lock that cleanup needs to acquire, causing a deadlock.

Never raise shutdown timeouts indefinitely to mask this behavior. Cleanup must enforce deadlines, log progress, and define behavior when a resource refuses to close cleanly.

### 3.3. Thread/Classloader or Driver Warnings in Logs

Tomcat may emit warnings such as:

```text
The web application [...] appears to have started a thread named [...]
but has failed to stop it. This is very likely to create a memory leak.

The web application [...] registered the JDBC driver [...]
but failed to unregister it when the web application was stopped.
```

Exact wording varies by version. These warnings indicate that the webapp left behind threads or JDBC driver registrations after the context stopped. They are strong evidence of a classloader leak risk on redeploy, though not every warning is necessarily the sole reason the JVM fails to exit.

Other warnings may mention unremoved `ThreadLocal` values, unregistered MBeans, or global resources. Read the entire log window around stop time to see which context and resources are cited.

## 4. Finding the Thread or Operation Holding Up Shutdown

### 4.1. Capturing Multiple Thread Dumps

A thread dump is a point-in-time snapshot of all thread stacks. Take at least two or three snapshots spaced 5–10 seconds apart to see whether threads make progress or stay stuck at the exact same call site.

On Linux:

```bash
jcmd <PID> Thread.print -l > thread-dump-1.txt
sleep 10
jcmd <PID> Thread.print -l > thread-dump-2.txt
```

On Windows PowerShell:

```powershell
jcmd.exe <PID> Thread.print -l | Out-File -Encoding utf8 thread-dump-1.txt
Start-Sleep -Seconds 10
jcmd.exe <PID> Thread.print -l | Out-File -Encoding utf8 thread-dump-2.txt
```

Replace `<PID>` with the Tomcat JVM PID. Run under the same account or sufficient permissions to attach to the JVM, using a `jcmd` matching the running Java version. If attach fails, check OS permissions, JDK/JRE version, and process launch method. `jstack -l <PID>` is an alternative where available.

### 4.2. Spotting Suspect Threads

| Common name or stack | What to verify |
|---|---|
| `inventory-scheduler`, `report-worker-*` | Thread created by app or library; locate creation site and shutdown mechanism |
| `pool-N-thread-N` | Thread from `ExecutorService`; identify owning executor and queued/running tasks |
| `Timer-N` | Likely `java.util.Timer` without `cancel()` |
| `ForkJoinPool.commonPool-worker-*` | Task using the common pool; check `CompletableFuture` or libraries submitting async work |
| `http-nio-8080-exec-*` | Tomcat worker thread; check which request is still running or blocked |
| Thread waiting in `SocketInputStream.read` or HTTP client | Likely waiting on network; check connect/read timeouts and cancellation |
| Thread waiting in `CountDownLatch.await`, `Future.get`, or `join` | Code waiting on another task; check for deadlocks or incomplete work |
| Thread in `BLOCKED` state | Waiting on a monitor; inspect lock/monitor section of dump to find lock holder |

Thread names are only hints. `http-nio-8080-exec-*` threads waiting while the server runs can be completely normal; an idle pool does not prove a leak. Always inspect stacks, states, owners, and dump timestamps.

### 4.3. Reading Stacks and Correlating Logs

Look for these details in each dump:

- Which application or library method the thread is executing; is the stack inside a destroy callback?
- Whether the thread is waiting on network, database, filesystem, queue, or lock.
- Whether another thread holds a monitor that cleanup is waiting to enter.
- Whether the thread disappears between dumps or stays pinned on the same stack.
- Whether duplicate threads accumulate after each deploy/redeploy.

Match dump timestamps against Catalina logs, application logs, connection pool logs, and load balancer logs. If a thread is mid-SQL query, check whether query timeouts exist; if waiting on an HTTP client, inspect deadlines and cancellation hooks. Never draw conclusions from `WAITING` or `TIMED_WAITING` status alone.

### 4.4. Identifying Which Webapp Owns a Thread

Assign recognizable names when creating threads, executors, and owning components. Tomcat can warn about threads tied to a web application when stopping its context; basic thread dumps do not always show the context classloader clearly. When needed, log the application name, classloader identity, and component lifecycle at creation and teardown.

Threads spawned by a webapp typically inherit the app's context classloader. If a thread survives undeploy, it can pin the old classloader along with static caches, classes, and objects. Repeated redeploys then accumulate multiple classloaders and push up memory usage even without traffic growth.

## 5. Cause 1: Background Threads or `ExecutorService` Not Shut Down

### 5.1. Why Custom Threads Cause Trouble

Java threads default to **non-daemon** unless configured otherwise. As long as one non-daemon thread runs, the JVM cannot exit naturally. That work could be a reporting scheduler, queue worker, polling loop, message consumer, or library-spawned background thread.

The snippet below illustrates a faulty implementation:

```java
public class BadWorker {
    public void start() {
        new Thread(() -> {
            while (true) {
                pollAndProcess();
            }
        }, "inventory-worker").start();
    }

    private void pollAndProcess() {
        // Read a queue or call an external system.
    }
}
```

This thread has no stop flag, ignores interrupts, and keeps no reference for cancellation. When the webapp undeploys, Tomcat has no way to terminate this business loop safely.

Do not fix this merely by calling `thread.setDaemon(true)`. A daemon thread stops blocking JVM exit, yet it can still pin the classloader, hold sockets or files open, or leave partial writes behind when the JVM terminates. Manage its lifecycle properly and close resources explicitly.

### 5.2. Managing a Scheduler in `ServletContextListener`

An application can create a scheduler in `contextInitialized` and stop it in `contextDestroyed`. The example below uses finite timeouts and a recognizable thread name:

```java
package example;

import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

@WebListener
public class BackgroundTaskLifecycle implements ServletContextListener {
    private ScheduledExecutorService scheduler;
    private volatile boolean stopping;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        scheduler = Executors.newSingleThreadScheduledExecutor(task -> {
            Thread thread = new Thread(task, "inventory-scheduler");
            thread.setDaemon(false);
            return thread;
        });

        scheduler.scheduleWithFixedDelay(() -> {
            if (stopping) {
                return;
            }
            try {
                runMaintenance();
            } catch (RuntimeException ex) {
                context.log("Scheduled maintenance failed", ex);
            }
        }, 10, 60, TimeUnit.SECONDS);
    }

    private void runMaintenance() {
        // Perform one bounded unit of work.
        // Network/DB operations must enforce their own timeouts.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        stopping = true;
        ScheduledExecutorService current = scheduler;
        if (current == null) {
            return;
        }

        current.shutdown();
        try {
            if (!current.awaitTermination(10, TimeUnit.SECONDS)) {
                current.shutdownNow();
                if (!current.awaitTermination(5, TimeUnit.SECONDS)) {
                    event.getServletContext().log(
                        "Scheduler did not terminate within shutdown deadline");
                }
            }
        } catch (InterruptedException ex) {
            current.shutdownNow();
            Thread.currentThread().interrupt();
        } finally {
            scheduler = null;
        }
    }
}
```

This illustrates a pattern for **webapp-owned resources**. In production code, ensure tasks cannot reschedule after shutdown begins, and ensure internal operations enforce timeouts and respond to interrupts. If a task blocks on an un-timed API or holds an indefinite lock, `shutdownNow()` only sends an interrupt; it does not guarantee the thread exits.

Never swallow `InterruptedException`. When catching it during cleanup, halt work appropriately and restore the interrupt flag via `Thread.currentThread().interrupt()` unless rethrowing.

### 5.3. `ExecutorService` Shutdown Pattern

Standard shutdown sequence:

1. Stop accepting new tasks via `shutdown()`.
2. Wait a finite period for running tasks via `awaitTermination(timeout, unit)`.
3. On timeout, call `shutdownNow()` to request cancellation via interrupt.
4. Wait another finite period; if tasks remain alive, log owner and state for investigation.

`shutdownNow()` does not forcibly kill threads. Tasks must cooperate by checking interrupts, using timed APIs, and closing resources in `finally`. Avoid unbounded `awaitTermination` calls or untimed `Future.get()` inside destroy callbacks.

With `CompletableFuture`, supply an application-owned executor rather than accidentally offloading long-running work onto `ForkJoinPool.commonPool()`. Never shut down the common pool, as it is shared across the JVM. Track managed futures, cancel work appropriately, and ensure tasks can terminate.

For `java.util.Timer`, call `cancel()` and consider `purge()` to clear canceled tasks from the queue. For framework schedulers, use the framework's official lifecycle APIs instead of spawning detached threads outside managed lifecycles.

## 6. Cause 2: Unclosed I/O, JDBC, and Client Pools

### 6.1. Resources That Must Be Closed

| Resource | Failure mode if left open | Management approach |
|---|---|---|
| Files / `InputStream` / `OutputStream` | Holds file handles, buffers, or file locks | `try-with-resources`, close on all branches |
| Sockets / HTTP response bodies | Keeps connections and I/O threads open | Set connect/read/call timeouts, close responses/clients |
| JDBC `Connection` / `Statement` / `ResultSet` | Exhausts pool, holds transactions or cursors | `try-with-resources`, roll back on errors |
| Executors / queues / consumers | Workers keep running or blocking indefinitely | Stop intake, drain/cancel, shut down |
| JMS / Kafka / message clients | Consumers keep polling or firing callbacks | Stop consumers and close clients per API |
| Metrics / tracing / logging SDKs | Exporter threads or unflushed buffers remain | Call close/shutdown with a deadline |
| Globally registered MBeans / drivers | Pins classloader or objects after undeploy | Unregister exact resources registered by the app |

A single unclosed file handle rarely keeps the JVM alive, yet it can block file deletion/replacement or exhaust OS file-descriptor limits. An unclosed database connection can exhaust the pool, leaving shutdown cleanup waiting forever for another connection. Map the dependency between held resources and waiting threads.

### 6.2. Using `try-with-resources` for JDBC and Streams

Example:

```java
String sql = "SELECT id, name FROM product WHERE active = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setBoolean(1, true);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            process(resultSet.getLong("id"), resultSet.getString("name"));
        }
    }
}
```

`try-with-resources` guarantees `close()` runs whether the block exits normally or via exception. If a DB operation runs slow, you still need query and pool timeouts. Connections close only after leaving the block; an unbounded processing loop can still hold a connection too long.

### 6.3. Distinguishing Container-Managed vs. Application-Managed Resources

If an application looks up a `DataSource` from Tomcat JNDI, the pool may be **container-managed**. The webapp must close borrowed `Connection`, `Statement`, and `ResultSet` objects; it must not close the shared `DataSource` itself or deregister container-owned drivers.

If the application instantiates HikariCP or another pool directly, the application owns that pool and must call its shutdown/close API during its lifecycle. Establish clearly who creates, configures, and closes each resource before adding teardown code—closing a shared resource can break neighboring applications.

## 7. Cause 3: HTTP Clients, Sockets, or External Calls Without Timeouts

A shutdown callback may wait on an external API, database, DNS lookup, message broker, or filesystem. Without timeouts, a single call can block longer than the system's shutdown budget.

Example timeout policy for an HTTP call:

```java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .build();

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://service.example.test/health"))
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request, HttpResponse.BodyHandlers.ofString());
```

This uses `java.net.http.HttpClient` and requires importing classes from `java.net.http`, `java.net.URI`, and `java.time.Duration`. `connectTimeout` caps connection setup; `HttpRequest.timeout` caps total request duration. One timeout does not cover every layer: DNS, proxies, TLS, streaming bodies, and third-party client libraries may have separate timeout settings.

In Java 17, `HttpClient` lacks a `close()` API; track in-flight requests/futures, cancel active work appropriately, and consume/close response bodies per usage pattern. Lifecycle methods `close()/shutdown()` for `HttpClient` arrived in newer Java releases (such as Java 21). Therefore, when closing client pools or SDKs, consult the API for your actual library and JDK version rather than assuming uniform close methods.

When canceling a background task, invoke the corresponding cancel/close API and verify the outcome. Never let destroy callbacks wait indefinitely on network calls. For app-managed sockets, closing the socket unblocks threads stuck in reads; treat socket-close exceptions as an expected branch during shutdown.

## 8. Cause 4: Unfinished Async Servlets, WebSockets, and Request Tasks

### 8.1. Async Servlets Must Have a Completion Path

When a Servlet invokes `request.startAsync()`, the request enters asynchronous mode. The application becomes responsible for completing it via `AsyncContext.complete()` or handling timeouts/errors as designed. If background work stalls, never calls `complete()`, or ignores timeouts, requests linger and retain state and resources.

Structural example:

```java
AsyncContext async = request.startAsync();
async.setTimeout(15_000);

executor.execute(() -> {
    try {
        String result = performBoundedWork();
        async.getResponse().getWriter().write(result);
    } catch (IOException | RuntimeException ex) {
        async.getRequest().getServletContext()
            .log("Async request failed", ex);
    } finally {
        try {
            async.complete();
        } catch (IllegalStateException alreadyCompleted) {
            // Timeout/error path may have already completed the request.
        }
    }
});
```

This snippet is illustrative; production code must synchronize response writing and resolve races between background tasks, timeouts, client disconnects, and callbacks. Use an `AsyncListener` to handle `onTimeout`, `onError`, and `onComplete`; ensure `complete()` runs exactly once, cancel background tasks when appropriate, and never write to the response after completion.

The executor backing async requests must also enforce lifecycle management and queue bounds. Never spawn an unbounded new thread per async request.

### 8.2. WebSockets and Long-Lived Connections

WebSocket sessions persist long after the initial HTTP handshake finishes. When stopping a context, the application should:

- Stop accepting new sessions or messages per application rules.
- Track open sessions and send close frames with an appropriate close reason.
- Stop application-created heartbeats, schedulers, and listeners.
- Wait a bounded time for close callbacks; log any sessions that fail to close cleanly.
- Release buffers, queues, and session references afterward.

Never retain sessions indefinitely in static collections. In multi-node setups, track which node owns each session and never attempt to close local resources from another node.

## 9. Cause 5: `ThreadLocal`, Classloaders, JDBC Drivers, and Global Resources

### 9.1. Clearing `ThreadLocal` After Every Request or Task

Thread pools reuse worker threads. If a request stores user, tenant, or correlation data in a `ThreadLocal` without clearing it, subsequent requests may read stale data, and the stored value can pin webapp objects across redeploys.

Safe pattern:

```java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

public void handle(String requestId) {
    REQUEST_ID.set(requestId);
    try {
        processRequest();
    } finally {
        REQUEST_ID.remove();
    }
}
```

Apply the same discipline to logging MDCs, security contexts, transaction contexts, and tenant contexts. Always clean up inside `finally` so it executes even when exceptions occur.

### 9.2. Classloader Leaks from Threads and Static References

Each webapp typically uses its own classloader. If a long-lived thread retains the webapp's context classloader, or a global library holds a webapp object or class, garbage collection cannot reclaim the old classloader after redeploy.

Common sources include:

- Unstopped threads or executors started by the webapp.
- Uncleared `ThreadLocal` values on shared pool threads.
- Static registries, caches, or listeners holding webapp objects.
- JDBC drivers registered by the webapp and never deregistered by their owner.
- Unregistered MBeans, RMI targets, logging appenders, or global callbacks.
- Shutdown hooks registered on every deploy pinning old classloaders.

Tomcat provides leak detection warnings and certain mitigation helpers depending on version. Never rely on container-forced cleanup instead of proper application teardown. Do not use `Thread.stop()` or forced thread-killing configs as routine fixes: killing a thread inside a transaction or critical section can corrupt data and application state.

### 9.3. JDBC Drivers and MBeans

If a webapp registers a JDBC driver itself, deregister only the driver created by that webapp when the context stops. Do not iterate `DriverManager.getDrivers()` and deregister every visible driver: some may belong to the container or neighboring apps.

Similarly, unregister webapp-registered MBeans by their `ObjectName` during cleanup. If a global registry holds webapp objects, the old classloader remains pinned. Log registrations and unregistrations for auditability.

### 9.4. Caution with Shutdown Hooks

`Runtime.addShutdownHook()` binds hooks to **JVM shutdown**, not per-webapp undeploy lifecycles. Redeploying a single WAR does not stop the JVM, so shutdown hooks do not replace `ServletContextListener.contextDestroyed()`. Registering a hook on every deploy creates duplicate hooks pinning old classloaders.

Register JVM shutdown hooks only when you truly own the process lifecycle and enforce single registration. For webapp resources, use Servlet, framework, or container lifecycles. Never call `System.exit()` from webapp code to force termination; that brings down the entire Tomcat instance and every other application sharing that JVM.

## 10. Graceful Shutdown Sequence for Applications and Tomcat

A reliable shutdown sequence sets time budgets on every step and remains observable:

1. **Drain traffic:** mark the instance unready, remove it from the load balancer or service discovery, and wait for in-flight requests within a deadline.
2. **Stop new work:** pause schedulers, consumers, polling loops, and incoming message intake.
3. **Finish or cancel tasks:** wait a finite time for active tasks; once the deadline expires, trigger interrupts/cancellations.
4. **Close app-owned resources:** HTTP clients, self-managed pools, message clients, streams, sockets, MBeans, and registries.
5. **Let the container stop contexts and connectors:** verify lifecycle callbacks finished and connectors stopped serving.
6. **Confirm JVM exit:** if the PID stays alive, take thread dumps to locate remaining owners rather than immediately killing the process.

Detailed stop ordering across connectors, contexts, and services is managed by Tomcat's container lifecycle. Load balancer draining is an external operational step; application callbacks must handle remaining in-flight tasks during stop.

### 10.1. Stopping Tomcat via Script or Service Manager

Standard Tomcat installations on Unix-like systems:

```bash
$CATALINA_HOME/bin/catalina.sh stop
```

On Windows:

```powershell
& "$env:CATALINA_HOME\bin\shutdown.bat"
```

Standard shutdown scripts typically send a command to the shutdown port configured on `<Server>` in `server.xml`. If the shutdown port is disabled (e.g., `port="-1"`), port-based stop scripts will not work; use the appropriate process or service manager instead. Never expose the shutdown port to public networks; protect it per deployment topology.

When running Tomcat under systemd, Windows Service, Kubernetes, or Docker, stop through the service manager and verify signal delivery to the JVM. In Docker, use an entrypoint that forwards signals directly to the Java process (exec form) and configure a grace period sufficient for drain and cleanup. If a shell wrapper swallows signals, the JVM may never receive the stop signal on time.

**Never default to `kill -9` or force kill.** Force killing is a last resort after assessing risk and accepting skipped cleanup; it bypasses callbacks, skips buffer flushes, and can leave inconsistent state in external systems.

### 10.2. Grace Periods Must Exceed Cleanup Deadlines

If a load balancer waits 20 seconds while the application needs 45 seconds to drain, requests get severed mid-cleanup. Conversely, allowing a 10-minute callback wait stretches deployments and can exceed orchestrator deadlines.

Design a consistent time budget covering:

- In-flight request drain duration.
- Background task and network call timeouts.
- Executor shutdown wait duration.
- Client pool and SDK close duration.
- Service manager / orchestrator grace period.

Timeout layers must align mathematically and be verified under realistic load. Avoid reusing one generic timeout across every application.

## 11. Configurations and Shortcuts That Hide Rather Than Fix

| Practice | Why it fails to fix root cause | Proper approach |
|---|---|---|
| Making all threads daemon | JVM may exit, yet tasks/resources leak or get severed mid-work | Stop threads via lifecycle with finite deadlines |
| Raising shutdown timeout endlessly | Deployments hang longer without identifying stuck tasks | Finite timeouts, dumps, and owner logging |
| Calling `Thread.stop()` | Terminates mid-update or inside critical locks | Cooperative interrupts, cancel APIs, resource close |
| Calling `System.exit()` from a WAR | Kills the entire JVM and neighboring apps | Let Tomcat/service manager manage process exit |
| Adding shutdown hooks on every deploy | Hooks bind to JVM, pin classloaders, miss undeploys | Use Servlet/framework lifecycles |
| Shutting down shared pools | Breaks other components or applications | Verify ownership before closing |
| Swallowing interrupts | Tasks ignore stop signals | Halt work and restore the interrupt flag |
| Unbounded `awaitTermination()` | Destroy callback may hang forever | Finite wait, `shutdownNow()`, diagnose survivors |
| Suppressing warning logs | Hides symptoms while threads/resources still leak | Fix where threads or registrations are created |

## 12. Testing and Verifying After Remediation

Do not test only a single Tomcat exit. Verify repeated context stops, redeploys, and restarts without accumulating threads, file descriptors, or classloaders.

### 12.1. Test Matrix

| ID | Scenario | Expected outcome |
|---|---|---|
| S01 | Stop app while idle | Context stops within deadline; zero app-owned threads remain |
| S02 | Stop while scheduler runs a task | Task finishes or honors interrupt; scheduler exits with log |
| S03 | Stop while task waits on HTTP/DB | Timeout/cancel fires; destroy callback does not hang indefinitely |
| S04 | Stop with active async requests | Timeout/error/complete paths execute; requests do not linger |
| S05 | Stop with open WebSockets | Sessions close per policy; heartbeats and workers terminate |
| S06 | Repeated WAR redeploys | Thread, classloader, and resource counts stay flat |
| S07 | Full Tomcat server stop | Connectors/contexts stop and JVM exits within grace period |
| S08 | Stop when external backend is unresponsive | Cleanup honors deadlines; logs identify any unclosed component |

### 12.2. Before-and-After Comparison

Record at baseline and after each stop/redeploy cycle:

- Total JVM threads and threads matching app-created name prefixes.
- Active requests, async requests, and open WebSocket sessions.
- Executor queue depth and active task counts.
- JDBC/HTTP connection counts and pool states.
- Open file descriptors/handles and temp directory sizes if applicable.
- Heap/classloaders across repeated redeploys; take heap dumps and inspect retained paths if needed.
- Elapsed time from stop initiation to context stopped and PID exit.

Some background JVM/Tomcat threads exist normally while the server runs. Evaluate against baseline, ownership, and post-stop behavior rather than expecting total JVM threads to hit zero before process exit.

### 12.3. Repeated Redeploy Drill

1. Start Tomcat and record thread counts, pool metrics, and PID.
2. Deploy the application; confirm schedulers/consumers initialize exactly once.
3. Send requests and trigger observable background tasks.
4. Undeploy/redeploy per procedure; capture lifecycle logs and take thread dumps if old threads persist.
5. Repeat several cycles in a test environment; compare thread names, classloaders, and resource counts.
6. Stop Tomcat entirely; verify PID exits within the operational deadline.

If each deployment spawns another `inventory-scheduler`, look for duplicate initialization or skipped cleanup. If a single lingering thread keeps the JVM alive, inspect stack dumps to see what it is waiting on.

## 13. Quick Isolation Table

| Symptom | Primary suspect | Evidence to gather | Remediation direction |
|---|---|---|---|
| Context stopped, PID stays alive | Non-daemon thread outside container | Thread dumps, thread names, stacks | Manage threads/executors via lifecycle |
| Stop hangs in destroy callback | Unbounded cleanup wait or deadlock | Callback stack, lock owner, timeouts | Set deadlines, cancel tasks, remove unbounded waits |
| Thread warnings after undeploy | Unstopped worker/scheduler | Catalina logs and thread dumps | Stop scheduler, interrupt, wait finitely |
| JDBC driver warnings | App-registered driver left registered | Driver logs, classloader ownership | Deregister only app-owned drivers |
| Thread count climbs per redeploy | Thread/classloader leak | Duplicate thread names, heap/classloaders | Stop threads, clear `ThreadLocal`/static registries |
| Stop waits on JDBC/HTTP | Query or network call lacking timeout | Stacks, pool metrics, client logs | Set query/connect/read/call timeouts and cancel |
| Async requests never finish | Missing `complete()` or timeout handler | Async metrics, request traces | Complete/cancel properly in lifecycle |
| JVM exits only after long delay | Periodic task, shutdown hook, or pool alive | Multi-snapshot thread dumps | Identify owner and bound cleanup time |
| Shutdown script has no effect | Shutdown port disabled/wrong or bad service signal | `server.xml`, service logs, PID | Use proper stop mechanism and signal |

## 14. Hands-On Exercise

**Setup:** Tomcat 10.1 running `inventory.war`. The app runs a scheduler every minute to check data plus a pool for background work.

Run in a lab environment:

1. Create a scheduler named `inventory-scheduler` and intentionally omit cleanup. Deploy the app, then undeploy it; observe Tomcat warnings and surviving threads.
2. Capture two thread dumps 10 seconds apart. Locate the scheduler thread, read its stack, and trace the creating code.
3. Add a `ServletContextListener` managing the scheduler following Section 5.2; ensure tasks honor interrupts and external calls enforce timeouts.
4. Redeploy, let the task run, then undeploy. Confirm the thread terminates within deadline and cleanup messages appear in logs.
5. Add a task making a timed HTTP call; test when the external endpoint is unresponsive and verify the destroy callback still finishes.
6. Repeat redeploys several times and compare thread counts, executor queues, and resources against baseline.
7. Stop Tomcat via script/service manager; confirm the PID exits cleanly without force kill.

Report template:

| Field | Value to record |
|---|---|
| Tomcat / Java | Version and launch mode |
| Artifact | WAR name, build ID |
| Operation | Context stop, redeploy, or server stop |
| Suspect thread | Name, state, stack, and owner |
| Resources | Executor, JDBC, HTTP, sockets, MBeans, or `ThreadLocal` |
| Cleanup | APIs called, deadlines, and outcomes |
| Stop duration | From start of stop to context stopped/PID exit |
| Result | PASS/FAIL with logs and dumps as evidence |

Never mark PASS merely because the stop command exited 0. Confirm the context and process actually reached the expected states.

## 15. Completion Criteria

A Tomcat hang-on-stop incident is considered resolved when:

- You know clearly whether it stalled at context stop, server stop, or JVM exit.
- Logs and thread dumps identify the exact thread, callback, or resource owner causing the delay.
- Every app-owned thread/executor has a clear initialization point and teardown point.
- Background tasks respond to interrupts/cancellations, and all waits and I/O enforce deadlines.
- JDBC, HTTP clients, streams, sockets, async requests, WebSockets, `ThreadLocal`, and registries are cleaned up by their owners.
- Repeated redeploys do not steadily increase threads, classloaders, or resources.
- Graceful shutdown finishes within the operational budget without routine force kills.
- Logs, thread dumps, metrics, and a report allow others to reproduce and verify the fix.

When troubleshooting, follow the chain **lifecycle state → surviving thread/callback → waited resource → owning component → bounded cancellation**. Addressing the application lifecycle directly prevents recurring thread warnings and stalled deployments after releases.
