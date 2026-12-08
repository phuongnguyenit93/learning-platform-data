# Application Resources to Release on Destroy

When Tomcat stops a web application, redeploys a WAR, or removes a Context, the application must release every resource it created and owns. Common examples include thread pools, schedulers, message consumers, file watchers, sockets, external clients, caches, JVM-global listeners, and MBeans. Failing to close them properly allows resources to keep running after shutdown, pins the old classloader on the heap, inflates thread counts, or causes subsequent redeploys to fail.

Servlets follow an explicit lifecycle: the container initializes instances, invokes `service()` to process requests, and invokes `destroy()` when removing an instance from service. For resources shared across the entire web application, `ServletContextListener` provides Context-scoped initialization and cleanup hooks. Choose the right lifecycle hook, establish clear resource ownership, and bound cleanup timeouts so shutdown never hangs.

## 1. Understand the lifecycle before cleaning up

### 1.1. Lifecycle of a Servlet

For a standard Servlet instance, the container manages these primary stages:

1. Load the class and instantiate the Servlet.
2. Call `init()` exactly once for that instance after instantiation succeeds.
3. Call `service()` for incoming requests; multiple requests may run concurrently on the same instance.
4. When taking the instance out of service, call `destroy()` so the Servlet can release resources.
5. Once `destroy()` completes, the instance no longer handles requests.

For example, a Servlet configured with `loadOnStartup` may initialize at application startup, whereas a lazily loaded Servlet may be instantiated only when the first request matches its mapping. Regardless of when `init()` runs, `destroy()` remains the callback for cleaning up Servlet-instance resources.

```mermaid
stateDiagram-v2
    [*] --> NotLoaded
    NotLoaded --> Initializing: Container instantiates
    Initializing --> Ready: init() succeeds
    Initializing --> Failed: init() fails
    Ready --> Servicing: Request dispatched
    Servicing --> Ready: service() finishes
    Ready --> Destroying: Container removes instance
    Destroying --> Destroyed: destroy() completes
    Destroyed --> [*]
    Failed --> [*]
```

`service()` can be invoked concurrently from multiple threads. Consequently, resources stored in Servlet fields must support concurrent access or be properly synchronized. `destroy()` should not assume application activity stops automatically simply because undeploy started; coordinate in-flight work, particularly async requests and background tasks.

### 1.2. `Servlet.destroy()` vs. `ServletContextListener.contextDestroyed()`

These two callbacks operate at different scopes:

| Callback | Scope | What to release |
|---|---|---|
| `Servlet.destroy()` | Single Servlet instance | Executors, caches, clients, or resources created and owned exclusively by that Servlet |
| `Filter.destroy()` | Single Filter instance | Filter-private resources, such as clients or buffers created by the Filter |
| `ServletContextListener.contextDestroyed()` | Entire web application/Context | Resources shared across multiple Servlets/Filters, schedulers, and application-level services |
| Framework lifecycle callbacks | Framework-managed beans or application contexts | Resources registered and lifecycle-managed by the framework |

Per the Servlet specification, listeners receive context initialization events before Filters and Servlets initialize; context destruction events fire after the application's Filters and Servlets have been destroyed. Therefore, if a shared resource must remain usable during `Servlet.destroy()`, assign ownership so the listener does not close it prematurely. A straightforward pattern is letting the listener own shared resources and close them only in `contextDestroyed()`; Servlets merely use the resource without closing something they do not own.

Servlet code examples here use the `jakarta.servlet` namespace for Tomcat 10 and later. For Tomcat 9, replace Servlet API imports with `javax.servlet`; Java SE packages such as `java.sql`, `java.util.concurrent`, and `java.io` stay unchanged.

### 1.3. Context redeploy is not JVM shutdown

When Tomcat redeploys a WAR, the JVM normally keeps running to serve other applications. JVM shutdown hooks are not triggered simply because one Context stops. Therefore, never place web application cleanup inside `Runtime.addShutdownHook()` expecting it to run on redeploy.

Cleanup must attach to Servlet, Filter, Context, or framework lifecycles. JVM shutdown hooks suit standalone Java programs or process-wide components with matching lifecycles. If a third-party library registers a JVM shutdown hook, verify whether it exposes a deregister/unregister API for web application shutdown.

## 2. Identifying resource ownership

### 2.1. Three categories of resources

Before calling `close()`, `shutdown()`, or `unregister()`, verify whether the application truly owns that resource.

| Category | Examples | Responsibility on Context stop |
|---|---|---|
| Application-owned | Custom executors, schedulers, self-managed HTTP clients, file watchers, custom consumers | The application must stop and release them |
| Container-managed | Tomcat-configured JNDI `DataSource`, Tomcat `Executor`, container-provided resources | The container manages lifecycle; the application must not shut down shared resources |
| Borrowed/per-operation | JDBC `Connection`, `Statement`, `ResultSet`, streams opened per request | Close immediately when the operation ends, typically via try-with-resources; do not wait for `destroy()` |

Accidentally closing a container-managed resource can break other applications sharing it. Conversely, failing to close application-owned resources leaks threads, sockets, or classloaders.

### 2.2. Ownership principles

Follow these principles:

- The component creating a resource defines how it is closed.
- Components borrowing a resource release only the borrowed handle per API contracts.
- Every shared resource must have one clear lifecycle owner.
- Never let two components assume ownership and close the same resource twice.
- When a resource is injected by a framework or container, read its lifecycle contract before calling `close()`.
- When transferring ownership, explicitly document who closes and who merely consumes.

For example, an application looks up a Tomcat-managed `DataSource` via JNDI. The application closes each `Connection` after use, yet never calls `close()` on the container-managed `DataSource` when a Servlet destroys. If the application instantiates its own HikariCP pool in code, the application owns that pool and must close it when the Context stops.

### 2.3. Resource closing order

If resource A depends on resource B, close A before B. For instance, stop consumers before closing the connection they read from; stop schedulers before closing clients invoked by scheduled tasks; wait for tasks to finish before closing pools.

A typical sequence:

1. Mark the application as shutting down to reject new work.
2. Stop accepting new messages, scheduled runs, and tasks.
3. Ask running tasks to finish or cancel per policy.
4. Close dependent consumers, subscriptions, and clients.
5. Close underlying application-owned pools or root resources.
6. Unregister JVM-wide listeners, MBeans, hooks, and references.
7. Clear context attributes or caches holding unneeded objects.

Never close a connection pool while consumers or workers can still check out new connections from it.

## 3. Resources that must be released

### 3.1. Threads, Executors, and Schedulers

Application-created threads are a top cause of classloader leaks. A running thread can pin WAR classes via its `Runnable`, context classloader, `ThreadLocal`, or static fields. If a Context undeploys while its thread keeps running, the garbage collector cannot reclaim the old classloader.

Resources to audit:

- Application-created `ExecutorService` and `ScheduledExecutorService`.
- Manually spawned `Thread` or `Timer` instances.
- Periodic scheduled tasks.
- Consumer loops using `while (running)`.
- Threads waiting on queues, sockets, or futures.
- `ThreadFactory` instances setting context classloaders to the web application.

For application-owned executors, call `shutdown()` to reject new tasks, wait with a bounded `awaitTermination()`, and only then consider `shutdownNow()`. `shutdownNow()` merely sends interrupts; tasks must cooperate with interruption to stop cleanly.

Never call `shutdown()` on an Executor managed by Tomcat or a shared framework if the application only borrows it. Always trace where the resource was created and who owns its lifecycle.

### 3.2. JDBC Connections and DataSources

For JDBC:

- Close `ResultSet`, `Statement`, and `Connection` after every operation.
- Use try-with-resources to avoid leaking connections on exceptions.
- If the `DataSource`/pool was created by the application, close the pool when the Context stops.
- If the `DataSource` comes from JNDI and is managed by Tomcat, do not close the container-managed pool.
- Never store a JDBC `Connection` in a static field or share a connection across requests.

Per-request cleanup example:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "select status from orders where id = ?")) {

    statement.setString(1, orderId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            String status = resultSet.getString("status");
            // Process result
        }
    }
}
```

With a pooled `DataSource`, `Connection.close()` usually returns the connection to the pool rather than closing the physical database socket. It remains mandatory after every borrow.

### 3.3. HTTP clients, sockets, and external connections

Applications may create HTTP clients, WebSocket clients, LDAP contexts, SMTP transports, Redis clients, message broker clients, or raw sockets. Depending on the library, invoke `close()`, `shutdown()`, `stop()`, or `disconnect()` per its API.

Do not assume any class named `Client` frees itself upon losing references. A client may own background connection pools, selector threads, timers, or connection managers. Check library documentation to learn:

- Whether the client spawns background threads.
- Whether the client is safe to share across requests.
- Whether closing blocks synchronously until threads exit.
- Whether a close timeout exists.
- Whether the client can reopen after `close()` or must be recreated.

If a client is created once for the entire Context, close it during Context lifecycle teardown. If created per request, close it immediately after the request via try-with-resources when supported.

### 3.4. Message consumers and subscriptions

Kafka, JMS, AMQP, or other broker consumers typically spawn background threads and hold open network connections. When the Context stops:

1. Stop fetching new messages or pause the consumer.
2. Allow in-flight messages to finish within a bounded timeout.
3. Commit/ack according to broker and business semantics.
4. Cancel polling loops or workers.
5. Close consumers/clients and release subscriptions.

Never acknowledge a message before processing finishes if doing so could lose data when the process stops. Conversely, if unacknowledged messages are redelivered by the broker, handlers must be idempotent or deduplicate retries.

If a consumer is framework-managed, rely on the framework's lifecycle. Never call close from both a listener and a framework bean unless an explicit idempotent contract exists.

### 3.5. File watchers, schedulers, and OS resources

Objects such as `WatchService`, file channels, streams, memory-mapped files, native handles, and timers can hold off-heap or OS resources. Close them once work finishes or when the Context stops.

File watchers typically run a thread blocked in `take()` or `poll()`. On shutdown, close the `WatchService` or signal the thread to exit its loop. Do not merely flip a boolean `running=false` if the thread is blocked in an operation that never inspects that flag.

### 3.6. Listeners, MBeans, hooks, and ThreadLocals

Registrations extending beyond the Context must be removed:

- JMX MBeans registered by the application in `MBeanServer`.
- JDBC drivers registered directly by the web application.
- Globally registered logging appenders/handlers or listeners.
- JVM shutdown hooks registered by libraries.
- Listeners on shared event buses, cache providers, or registries.
- `ThreadLocal` variables holding application objects on long-lived threads.

For `ThreadLocal` on Tomcat request threads, call `remove()` inside `finally` during request handling. You cannot rely on `Servlet.destroy()` to clear `ThreadLocal` entries across all Tomcat worker threads, because those threads belong to the container and may subsequently serve other applications.

## 4. Choosing the right callback to release resources

### 4.1. Resources private to one Servlet: `destroy()`

If a resource serves only a single Servlet instance, the Servlet can create it in `init()` and close it in `destroy()`.

```java
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

@WebServlet(urlPatterns = "/reports", loadOnStartup = 1)
public class ReportsServlet extends HttpServlet {
    private ExecutorService reportExecutor;

    @Override
    public void init() throws ServletException {
        reportExecutor = Executors.newFixedThreadPool(2);
    }

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        // Handle request; if using the executor, bound queue sizes,
        // timeouts, and manage async request states properly.
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().write("Reports endpoint");
    }

    @Override
    public void destroy() {
        if (reportExecutor != null) {
            reportExecutor.shutdown();
            try {
                if (!reportExecutor.awaitTermination(10, TimeUnit.SECONDS)) {
                    reportExecutor.shutdownNow();
                }
            } catch (InterruptedException ex) {
                reportExecutor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
        super.destroy();
    }
}
```

Here the executor belongs solely to this Servlet, so the Servlet owns shutting it down. If an executor is shared across multiple Servlets, transfer ownership to a Context-level component rather than having individual Servlets shut down the same pool.

### 4.2. Shared resources: `ServletContextListener`

A service shared among multiple Servlets can be created in `contextInitialized()` and closed in `contextDestroyed()`.

```java
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public class ApplicationLifecycle implements ServletContextListener {
    private ApplicationResources resources;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        resources = ApplicationResources.create();
        context.setAttribute(ApplicationResources.class.getName(), resources);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (resources != null) {
            resources.close();
            event.getServletContext().removeAttribute(
                    ApplicationResources.class.getName());
            resources = null;
        }
    }
}
```

`ApplicationResources` is an application-defined class owning shared resources and providing an idempotent `close()`. Servlets retrieve it from `ServletContext` for use without closing it themselves. If initialization fails midway, the `create()` factory must clean up already-created resources before throwing an exception.

### 4.3. Example resource manager with bounded shutdown

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ApplicationResources implements AutoCloseable {
    private final ExecutorService workers = Executors.newFixedThreadPool(4);
    private final ExecutorService scheduler =
            Executors.newSingleThreadScheduledExecutor();
    private final AtomicBoolean closing = new AtomicBoolean(false);

    public static ApplicationResources create() {
        ApplicationResources resources = new ApplicationResources();
        try {
            // Initialize required clients, consumers, or scheduled tasks.
            return resources;
        } catch (RuntimeException ex) {
            resources.close();
            throw ex;
        }
    }

    public boolean isClosing() {
        return closing.get();
    }

    @Override
    public void close() {
        if (!closing.compareAndSet(false, true)) {
            return;
        }

        // Stop scheduler first so no new work is dispatched.
        scheduler.shutdown();
        workers.shutdown();

        awaitOrInterrupt(scheduler, 5);
        awaitOrInterrupt(workers, 10);

        // Close dependent clients/resources after workers stop.
    }

    private static void awaitOrInterrupt(ExecutorService executor,
                                         long timeoutSeconds) {
        try {
            if (!executor.awaitTermination(timeoutSeconds, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                    // Log that the executor did not stop; do not wait forever.
                }
            }
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

This example illustrates a lifecycle owner. In real applications, reject new tasks when `isClosing()` is `true`, close consumers/clients in dependency order, and log warnings if executors fail to terminate. `shutdownNow()` cannot force code that ignores interrupts to stop; the final timeout simply prevents lifecycle shutdown from hanging indefinitely.

### 4.4. Failed initialization must also clean up

If `init()` or `contextInitialized()` creates several resources and a later step fails, already-created resources must be closed. Do not wait for `destroy()` or `contextDestroyed()` to clean up a partially failed initialization.

A safe pattern:

1. Create resources in local variables.
2. Once subsequent steps succeed, assign resources to fields/owners.
3. On exception, close local resources already created in reverse order.
4. Propagate the initialization failure so the container knows the application/Servlet is not ready.

Never swallow initialization exceptions and leave the application half-initialized. If cleanup itself throws, log both the original failure and the cleanup error without exposing secrets.

## 5. Cleanup when requests, async requests, and Contexts end

### 5.1. Per-request resources must close immediately

Never keep single-request resources open until `destroy()`. Resources such as JDBC connections, statements, result sets, input streams, and output streams should be closed right when the operation finishes.

```java
try (InputStream input = request.getInputStream()) {
    // Read request body and process within current request.
}
```

For streams obtained from the Servlet API, follow container and framework contracts; do not close the response stream prematurely before the response finishes. For files or streams opened by application code, use try-with-resources to guarantee closing even on exceptions.

### 5.2. Async requests require dedicated tracking

When a Servlet calls `startAsync()`, `service()` may return while the request remains active in async mode. Tasks submitted to a separate executor may continue executing after the initial request thread has been released.

Therefore, when a Context stops, account for:

- Active `AsyncContext` instances.
- Corresponding tasks currently running or queued.
- `AsyncListener` callbacks for `onComplete`, `onTimeout`, `onError`, and `onStartAsync`.
- Mechanisms to cancel tasks and prevent workers from writing responses after completion.
- Maximum grace periods for async requests to finish before Context shutdown completes.

Do not assume calling `Servlet.destroy()` automatically cancels submitted tasks. Applications need an explicit registry/tracking mechanism whenever tasks outlive the initial Servlet invocation.

### 5.3. Do not close resources while requests still use them

If a shared resource is actively serving requests, closing it too early causes request failures. Shutdown designs should model explicit states:

- `RUNNING`: accepting requests and new work.
- `DRAINING`: rejecting or redirecting new work, waiting a bounded time for in-flight requests/tasks to finish.
- `CLOSING`: closing resources in dependency order.
- `CLOSED`: no longer accepting any work.

These states represent an application design model rather than mandatory Servlet API enums. On Tomcat, the container manages request/Servlet lifecycles while the application coordinates its own background tasks and owned resources.

### 5.4. Context shutdown is not JVM shutdown

When a Context stops, the application must finish cleanup while the JVM keeps running. Therefore:

- Do not wait for JVM shutdown hooks to close WAR resources.
- Never call `System.exit()` from a Servlet or Listener.
- Never terminate the Tomcat process just to stop one application.
- Never spawn new non-daemon threads during cleanup.
- Never insert long `Thread.sleep()` calls hoping tasks terminate on their own.

## 6. Avoiding classloader leaks and thread leaks

### 6.1. Why can resources pin an old classloader?

Tomcat normally creates a dedicated web application classloader per Context. Upon redeploy, the old classloader can be garbage-collected only when zero references remain to classes or objects it loaded.

References can escape Context scope via:

- Running background threads holding a context classloader pointing to the old WAR.
- `ThreadLocal` values on container threads holding WAR objects.
- Static registries in shared libraries holding callbacks/listeners from the WAR.
- JVM shutdown hooks retaining WAR Runnables/classes.
- Globally registered MBeans holding application instances.
- JDBC drivers loaded by the webapp classloader and retained by `DriverManager`.
- Timers, schedulers, caches, or event buses retaining WAR tasks/subscribers.

### 6.2. Stopping threads cleanly

Never call `Thread.stop()` to force threads to exit. It is unsafe because it can halt threads mid-way through mutating shared state.

Instead, use:

- `ExecutorService.shutdown()` to stop accepting new tasks.
- `Future.cancel(true)` or interruption when tasks support cancellation.
- `volatile` or atomic status flags so background loops notice shutdown.
- Timeouts on blocking calls and close APIs that wake blocked threads.
- Bounded `awaitTermination()`.
- Closing underlying resources to unblock threads as defined by the library API.

Consumer loop example:

```java
private final AtomicBoolean running = new AtomicBoolean(true);

public void runConsumer() {
    while (running.get() && !Thread.currentThread().isInterrupted()) {
        Message message = consumer.poll(Duration.ofMillis(500));
        if (message != null) {
            process(message);
        }
    }
}

public void stopConsumer() {
    running.set(false);
    consumer.wakeup(); // Use only if the consumer API supports wakeup.
}
```

`consumer.wakeup()` is an API-specific example, not a universal method on all message clients. Use the stop/interrupt API supported by your actual library.

### 6.3. ThreadLocal must be cleared per request

Tomcat threads are pooled and reused across requests, often outliving individual web applications. If an application stores objects in `ThreadLocal` without calling `remove()`, pool threads pin those objects and the WAR classloader across redeploys.

```java
private static final ThreadLocal<UserContext> CURRENT_USER =
        new ThreadLocal<>();

public void doFilter(ServletRequest request,
                     ServletResponse response,
                     FilterChain chain)
        throws IOException, ServletException {
    try {
        CURRENT_USER.set(resolveUser(request));
        chain.doFilter(request, response);
    } finally {
        CURRENT_USER.remove();
    }
}
```

Clearing inside `finally` guarantees cleanup even if a Filter or Servlet throws an exception. Do not try to iterate over all Tomcat threads inside `destroy()` to wipe `ThreadLocal`s; applications do not own the container's thread pool.

### 6.4. JDBC drivers and MBeans

If an application registers a JDBC driver itself, deregister that application-registered driver when the Context stops. Never deregister shared drivers owned by the container or another application.

Similarly, if an application registers MBeans in the JVM-wide `MBeanServer`, unregister the exact `ObjectName` during lifecycle cleanup. Namespace MBean names by application/context to avoid collisions across redeploys.

Tomcat includes leak-detection checks for common pitfalls during stop/reload, yet container warnings never replace proper cleanup in application code. Review redeploy logs and monitor classloader counts, thread counts, and heap usage across multiple consecutive redeploys.

## 7. Resources managed by Tomcat or frameworks

### 7.1. Do not shut down container resources

Some resources are provisioned by Tomcat via JNDI or server-level configuration. Applications only hold usage rights, not lifecycle ownership. Examples:

- JNDI `DataSource` declared in `Context` or `GlobalNamingResources`.
- `Executor` declared in `server.xml` and wired to Connectors.
- Container-managed Realms or resources.
- Tomcat-managed loggers/handlers.

Applications must release borrowed handles, such as JDBC `Connection`s, without shutting down shared pools. When multiple Contexts share a resource, one Context closing it breaks other applications.

### 7.2. Framework-managed bean lifecycles

With Spring or similar frameworks, beans are created and destroyed alongside the application context. When a bean owns an executor or client, declare a destroy method or implement the framework's lifecycle interface.

Do not close the same bean in both `ServletContextListener` and a framework callback unless cleanup is idempotent and ownership is clear. Pick a single owner responsible for closing the resource; all other components merely invoke the service.

For instance, in Spring, a bean can use `@PreDestroy` to close its owned resources. Exact support depends on Spring version and Jakarta/Javax annotation API configuration; verify dependencies rather than assuming lifecycle annotations are always present.

### 7.3. Separating resources by scope

A system can span multiple lifecycle scopes:

| Scope | Examples | Appropriate lifecycle |
|---|---|---|
| Per request | JDBC `Connection`, file stream | `try-with-resources`, `finally` |
| Single Servlet | Buffers or executors serving only that Servlet | `init()` / `destroy()` |
| Single web application | Shared services, schedulers, consumers | `ServletContextListener` or framework context |
| Whole Tomcat instance | Shared executors, server-level JNDI resources | Tomcat/service manager configuration and lifecycle |
| Whole JVM or process | MBean server, hooks, shared registries | Process-level owner; webapps must deregister what they registered |

## 8. Designing safe cleanup

### 8.1. Cleanup must be idempotent

A `close()` method must be safe when called multiple times, especially given multiple shutdown paths: initialization failures, undeploys, timeouts, and framework callbacks.

Use an `AtomicBoolean` to ensure only one thread runs cleanup. Avoid unsynchronized booleans when multiple threads might call `close()`.

### 8.2. Cleanup must be time-bounded

Never wait indefinitely in `destroy()` or `contextDestroyed()`. External dependencies may fail to respond; if cleanup hangs, Tomcat redeploys or shutdowns stall as well.

Best practices:

- Enforce timeouts on each wait step.
- Log which resources failed to stop and how long cleanup waited.
- Request interrupt/cancellation upon timeout if supported by the API.
- Avoid tearing down underlying dependencies while workers still use them unless enforcing a hard cutoff.
- Ensure cleanup never waits on the very thread executing cleanup.

### 8.3. Handling exceptions while closing multiple resources

When closing multiple resources, a failure closing one should not skip closing the rest. Wrap each close in `try/catch`, log the error, and continue. With try-with-resources, Java preserves close failures as suppressed exceptions.

Example:

```java
List<AutoCloseable> resources = List.of(
        messageConsumer,
        externalClient,
        localCache);

for (AutoCloseable resource : resources) {
    try {
        resource.close();
    } catch (Exception ex) {
        logger.warn("Could not close application resource: {}",
                resource.getClass().getName(), ex);
    }
}
```

Order the list by dependency: consumers/workers before the clients or pools they rely on. The example above illustrates resilient cleanup; real code must use an appropriate logger and avoid logging sensitive data.

### 8.4. What never to do in destroy

- Never call `System.exit()` or `Runtime.halt()`.
- Never use `Thread.stop()`.
- Never wait indefinitely via `join()` or `awaitTermination()`.
- Never spawn new non-daemon threads to continue work after the Context stops.
- Never invoke network APIs without timeouts.
- Never close container-managed resources or resources owned by another application.
- Never log tokens, passwords, session cookies, or private keys.
- Never assume async requests and background tasks automatically stop when `destroy()` is called.

## 9. Diagnosing hung redeploys or resource leaks

### 9.1. Symptoms

| Symptom | Possible cause |
|---|---|
| Tomcat warns web application threads did not stop | Application- or library-created threads are still running |
| Heap grows after every redeploy | Old classloader pinned by static caches, `ThreadLocal`, MBeans, or hooks |
| Thread count climbs continuously | Executors/schedulers not shut down or new threads spawned on every init |
| Ports remain occupied after redeploy | Application-created sockets/servers were not closed |
| JDBC driver memory leak warnings | Webapp-registered driver was not deregistered |
| Context takes long to stop | `destroy()` or listeners waiting on network/tasks without timeouts |
| Requests fail during stop/redeploy | Shared resources closed while active requests still use them |
| Tasks keep logging after undeploy | Background workers still running or callbacks still registered |

### 9.2. Reading Tomcat logs

When a Context stops, inspect logs for:

- Messages showing `destroy()` and `contextDestroyed()` execution.
- Warnings about non-terminating threads.
- Warnings about lingering JDBC drivers or registered MBeans.
- Exceptions during `close()`, `shutdown()`, or framework lifecycle callbacks.
- Confirmation that the Context stopped cleanly rather than remaining partially active.

Do not check logs after only a single redeploy. Some leaks only become apparent across multiple deploy/undeploy cycles.

### 9.3. Inspecting thread dumps

When Tomcat fails to stop or thread counts spike abnormally, capture a thread dump:

```bash
jcmd "$TOMCAT_PID" Thread.print
```

Look for threads named after the application, executors, schedulers, consumers, or external libraries. Read stack traces to see whether threads are blocked on queues, sockets, JDBC, locks, or `Thread.sleep()`.

Inspect thread context classloaders using appropriate diagnostic tools. Threads carrying old WAR names or stack traces pointing into an unloaded classloader indicate a leak to investigate.

### 9.4. Inspecting heap and classloaders

If a classloader leak is suspected:

1. Capture a heap dump when multiple old classloaders accumulate.
2. Search for `WebappClassLoader` instances belonging to stopped Contexts.
3. Trace paths to GC roots retaining those classloaders.
4. Audit threads, `ThreadLocal`, static maps, MBeans, JDBC drivers, shutdown hooks, and caches.
5. Fix lifecycle cleanup and repeat multiple redeploy cycles to confirm old classloaders no longer accumulate.

Heap dumps can contain user data, tokens, and sensitive secrets. Protect dump files, restrict access, and delete them according to organizational data policies.

## 10. Practice: managing resources of a web application

Suppose the `orders` application has these components:

- A `ScheduledExecutorService` running cache synchronization jobs.
- A consumer receiving events from a message broker.
- A JNDI `DataSource` managed by Tomcat.
- An HTTP client shared across requests.
- An MBean exposing application metrics.

**Step 1 — Inventory and ownership.** Mark the scheduler, consumer, HTTP client, and MBean as application-owned; mark the `DataSource` as container-managed. Document who creates each, who uses it, and its close API.

**Step 2 — Choose lifecycle owner.** Use `ServletContextListener` or a framework application context to own the scheduler, consumer, HTTP client, and MBean. Servlets retrieve services from context and never close shared resources directly.

**Step 3 — Initialize with rollback.** Create resources in dependency order. If initializing the consumer or MBean fails, close previously created resources and throw an explicit startup error.

**Step 4 — Process requests.** Each request borrows a JDBC `Connection` from the JNDI `DataSource`, closing the connection/statement/result set via try-with-resources. Never close the `DataSource`.

**Step 5 — Begin shutdown.** Mark the Context as stopping, halt the scheduler from dispatching new tasks, pause the consumer, and reject new tasks.

**Step 6 — Drain active work.** Allow the consumer to finish in-flight messages within a bounded window. Shut down executors with timeouts; if exceeded, issue interrupts/cancellations per API support.

**Step 7 — Close resources.** Close the consumer first, wait for workers to stop, close the HTTP client and remaining application-owned resources; unregister MBeans and listeners. Do not shut down Tomcat's JNDI `DataSource`.

**Step 8 — Verify after redeploy.** Redeploy the application repeatedly in a test environment. Monitor thread counts, log warnings, MBean counts, classloader counts, and heap usage to confirm no abnormal growth.

## 11. Pre-release application checklist

Before deploying a WAR to production, verify:

- Every resource has a single clear owner.
- Per-request resources close immediately within the request.
- Servlet-private resources close inside `destroy()`.
- Shared resources close in Context/framework lifecycle teardown.
- Executors and schedulers use bounded queues, shutdown hooks, and timeouts.
- Background workers support stop/cancel and never pin old classloaders.
- Active `AsyncContext` instances/tasks are tracked and terminated gracefully.
- JDBC `Connection`s are closed; container-managed `DataSource`s are never shut down by the application.
- HTTP clients, consumers, sockets, file watchers, and subscriptions are closed per API.
- `ThreadLocal` entries are removed inside request `finally` blocks.
- Application-registered MBeans, JDBC drivers, hooks, and listeners are deregistered.
- Cleanup is idempotent, continues when one close fails, and never waits forever.
- Cleanup logs omit secrets and sensitive data.
- Repeated stop/redeploy tests show no abnormal growth in threads, heap, or classloaders.

## 12. Key takeaways

- `Servlet.destroy()` is for resources owned by a single Servlet instance; `ServletContextListener.contextDestroyed()` is for application-wide shared resources.
- Redeploying a Tomcat Context does not trigger JVM shutdown; never rely on JVM shutdown hooks as the primary cleanup mechanism for a WAR.
- Distinguish application-owned, container-managed, and borrowed resources before calling `close()` or `shutdown()`.
- Close JDBC `Connection`/`Statement`/`ResultSet` per operation; never close Tomcat-managed JNDI `DataSource`s.
- Stop executors, schedulers, consumers, watchers, sockets, and clients in dependency order with finite timeouts.
- Async requests and background tasks can outlive initial Servlet method returns; track and manage them separately.
- `ThreadLocal` values on request threads must be cleared in `finally`; never wait for `destroy()` to clean container threads.
- Deregister MBeans, JDBC drivers, listeners, and shutdown hooks created by the application to prevent classloader leaks.
- Cleanup must be idempotent, time-bounded, exception-resilient, and free of sensitive log leaks.
- Inspect logs, thread dumps, and heap after repeated redeploys to catch leaks early.

## Official references

- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1)
- [Jakarta Servlet API — Servlet](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/servlet)
- [Jakarta Servlet API — ServletContextListener](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/servletcontextlistener)
- [Jakarta Servlet API — AsyncListener](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/asynclistener)
- [Apache Tomcat 11 — Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html)
- [Apache Tomcat 11 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-resources-howto.html)
- [Apache Tomcat 11 — JNDI DataSource How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-datasource-examples-howto.html)
- [Apache Tomcat 11 — JMX Remote Lifecycle and Monitoring](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Java SE — ExecutorService](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java SE — ThreadLocal](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ThreadLocal.html)
- [Java SE — AutoCloseable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html)
