# Application-Created Threads and Lifecycle Management Responsibilities

Tomcat uses threads to process requests, manage connectors, and perform background container work. Web applications may also need to run asynchronous tasks, send notifications, run scheduled jobs, or generate reports. Whenever an application creates its own threads or thread pools, the application bears full responsibility for managing their entire lifecycle.

If a thread continues running after an application is undeployed or reloaded, it can keep the application's class loader pinned in memory, continue accessing closed resources, or prevent Tomcat from shutting down cleanly. Therefore, thread management is part of the web application lifecycle, not merely a technical choice for parallel execution.

## 1. Threads in an Application Running on Tomcat

### 1.1. Tomcat Already Has a Request-Processing Thread Pool

With an HTTP Connector, Tomcat accepts connections and dispatches request-processing work to worker threads. The container's thread pool is configured via the Connector or an Executor. Example:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    minSpareThreads="10"
    acceptCount="100" />
~~~

In this simple configuration, Tomcat uses the Connector's thread pool to handle requests. Each synchronous request typically occupies a worker thread while the servlet and filters process that request.

With NIO, an idle keep-alive socket does not necessarily occupy a worker thread for the entire wait period. The thread pool mainly serves request processing work, while the connector manages sockets and I/O events.

The application does not own these worker threads. Do not arbitrarily stop them, rename them, change their priority, alter their context class loader, or store long-lived references to Tomcat's request-processing threads.

### 1.2. When Does an Application Need Its Own Threads?

An application may need to handle work outside the current request, such as:

- Generating a large report after a user submits a request.
- Sending emails or notifications after saving data.
- Processing a small scheduled batch.
- Consuming and handling internal events.
- Performing I/O tasks independent of the response lifecycle.
- Running periodic background tasks such as data synchronization or cleaning up expired records.

For example, an endpoint receives a report generation request. If processed synchronously, the client must keep the request open for the entire report generation duration. The application can offload work to an executor and return an accepted status. However, if work must not be lost when the JVM stops, a persistent queue or external job scheduler is usually more suitable than an in-memory thread.

### 1.3. Application Threads vs. Container Threads

| Thread Type | Who Creates and Manages It | Lifecycle |
|---|---|---|
| Connector worker thread | Tomcat | Follows Connector/Executor lifecycle |
| Catalina or Tomcat component thread | Tomcat | Follows container lifecycle |
| Thread created by app with `new Thread` | Application | Application must stop and release it |
| Worker of app-created `ExecutorService` | Application | Application must shut down when Context stops |
| Thread created by third-party library | Depends on library and integration | Must explicitly identify library start/close APIs |
| Thread provided by an external managed runtime | Managed by runtime | Follows that runtime's contract |

Ownership boundaries matter. An application should only manage threads or executors it created itself, or resources whose library contract delegates management to the application.

## 2. Why Must Self-Created Threads Be Bound to the Web Application Lifecycle?

### 2.1. WARs Can Be Reloaded or Undeployed

Tomcat can stop a Context to undeploy, redeploy a WAR, or reload an application. During that process, the application's class loader can be garbage-collected once related components have stopped and no references remain.

If an application creates an indefinitely running thread without stopping it, the thread survives after the Context stops. That thread may continue holding:

- The web application's class loader.
- Classes and objects loaded from `WEB-INF/classes` or `WEB-INF/lib`.
- A closed `ServletContext`, service, cache, or datasource.
- `ThreadLocal` values containing request- or user-bound data.
- System resources such as sockets, files, schedulers, or connections.

Repeated redeploys can then cause thread counts and memory usage to grow over time. This is a form of resource leak and can lead to a web application class loader memory leak.

### 2.2. A Live Thread Does Not Mean the Application Is Still Validly Operating

After an application stops, an old thread may keep running even though the resources it uses have been released. Common consequences:

- Writing logs or updating the database after the application has shut down.
- Calling a singleton service that has already been closed.
- Using classes from an old class loader.
- Holding sockets or file descriptors open.
- Submitting new tasks to an already shut down executor.
- Spawning additional child threads so cleanup never finishes.

Tomcat can detect and log certain web-application-created threads that are still alive when the Context stops. Protective mechanisms may try to mitigate thread leak impact, but they do not replace the application's cleanup responsibility.

Do not rely on Tomcat stopping threads for you. Java provides no safe way to arbitrarily force-stop a thread executing business logic.

### 2.3. Do Not Use `Thread.stop()`

`Thread.stop()` was deprecated because it can halt a thread at an arbitrary point, including while holding locks or updating data structures. This can leave inconsistent state and produce hard-to-reproduce bugs.

The standard way to stop is cooperative termination:

1. Call `shutdown()` or send a stop signal.
2. The thread checks a flag or reacts to interruption.
3. The thread exits its loop and releases resources in `finally`.
4. The owner waits for a finite timeout.
5. If timed out, issue `shutdownNow()` or `interrupt()` as a stronger cancellation request.
6. Log if the thread still fails to terminate.

Interruption is a cooperative stop signal, not a forceful kill command. Task code must actively support interruption.

## 3. Risks of Creating Threads Directly

### 3.1. Creating a Thread per Request

The following example is problematic in an application under load:

~~~java
protected void doPost(
        HttpServletRequest request,
        HttpServletResponse response) throws IOException {

    Thread thread = new Thread(() -> {
        generateReport();
    });

    thread.start();
    response.setStatus(HttpServletResponse.SC_ACCEPTED);
}
~~~

Each request spawns a new thread. Under high concurrent requests, thread count can grow without bound. Every thread requires a stack, memory, and OS scheduling resources. A massive thread count causes context switching, inflates memory footprint, and makes the system unresponsive.

The snippet also keeps no reference to the thread to manage shutdown. When the application reloads, the thread can keep running and retain the old class loader.

### 3.2. Infinite-Loop Threads Without a Stop Condition

A background loop like this will not terminate on its own when the Context stops:

~~~java
new Thread(() -> {
    while (true) {
        pollQueue();
        sleepForAWhile();
    }
}).start();
~~~

Without a stop flag, interrupt handling, and cleanup, the thread can run for the entire JVM lifetime. There must be an owner managing the thread and an explicit shutdown signal.

### 3.3. Daemon Threads Do Not Solve Lifecycle Management

Calling `setDaemon(true)` is no substitute for shutdown. A daemon thread does not block JVM exit, yet it can survive across web application reloads and continue retaining the class loader or resources.

Daemon status only affects JVM exit rules when no non-daemon threads remain. It does not automatically close datasources, sockets, files, `ThreadLocal`s, or references into the application.

### 3.4. Avoid Static Executors Outliving Multiple Reloads

A static executor inside a web application class still belongs to the class loader that loaded that class. If a thread or a server-level component holds a reference to that executor, the old class loader may never be reclaimed.

When the Context reloads, the newly loaded class creates another executor while the old executor stays active. After multiple reloads, pool and thread counts keep climbing.

It is better to create executors within the application lifecycle and shut them down when `ServletContext` is destroyed. Avoid storing application executors in global server-level static registries without explicit registration, deregistration, and cleanup mechanisms.

## 4. Managing Thread Pools with `ExecutorService`

### 4.1. Why Use `ExecutorService`?

`ExecutorService` separates task submission from thread creation and management. Applications can cap worker counts, bound queues, track status, and centralize shutdown.

Example:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);

executor.submit(() -> {
    generateReport();
});
~~~

This short snippet is convenient for illustrating the API, yet `Executors.newFixedThreadPool()` uses an unbounded queue. If tasks are submitted faster than they are processed, the queue can grow endlessly and consume memory.

For production applications, configure `ThreadPoolExecutor` with a bounded queue and an explicit rejection policy.

### 4.2. Configuring a Bounded Pool

Example:

~~~java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        8,
        60,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        threadFactory,
        new ThreadPoolExecutor.AbortPolicy()
);
~~~

Meaning:

| Parameter | Value | Meaning |
|---|---|---|
| `corePoolSize` | 4 | Core number of workers |
| `maximumPoolSize` | 8 | Maximum number of workers |
| `keepAliveTime` | 60 seconds | Time workers above core can stay idle before reclamation |
| `workQueue` | 100 tasks | Bounded queue |
| `RejectedExecutionHandler` | `AbortPolicy` | Throws `RejectedExecutionException` when task cannot be accepted |

A bounded queue sets a clear limit on waiting work. When both pool and queue are full, the application must decide whether to reject, run on the caller, or apply another policy.

`CallerRunsPolicy` can provide backpressure by forcing the submitting thread to run the task. However, if the submitting thread is a Tomcat request worker, that request will be held longer. Choose policies based on latency requirements and load tolerance; never use a rejection policy without knowing which thread will execute the task.

### 4.3. Naming Threads and Handling Errors

A custom thread factory helps identify threads in thread dumps and logs:

~~~java
AtomicInteger sequence = new AtomicInteger(1);

ThreadFactory threadFactory = task -> {
    Thread thread = new Thread(
            task,
            "orders-worker-" + sequence.getAndIncrement());

    thread.setDaemon(false);
    thread.setUncaughtExceptionHandler((t, error) ->
            LOGGER.log(Level.SEVERE,
                    "Uncaught error on " + t.getName(), error));

    return thread;
};
~~~

Thread names should include the feature or application name, avoiding generic names like `Thread-1`. When running multiple Tomcat instances, consider adding an instance identifier to distinguish them.

`UncaughtExceptionHandler` only catches exceptions escaping a thread's `run()`. For tasks submitted via `submit()`, exceptions are typically captured inside the `Future`; the application must read `Future.get()` or handle errors inside the task itself. Do not assume the handler logs every task failure.

### 4.4. Choosing Worker Count by Work Type

Do not mechanically set thread count equal to CPU count:

- CPU-bound tasks are normally limited by core count and context switching overhead.
- I/O-bound tasks may need more workers because part of the time is spent waiting on I/O.
- Tasks calling external services need timeouts, concurrency limits, and retry mechanisms.
- Potentially long-running tasks need appropriate queues and backpressure.

An oversized pool causes CPU contention, raises memory footprint, and creates load spikes on databases or downstream APIs. An undersized pool grows queues and increases latency. Measure processing duration, queue depth, active threads, and rejection counts to tune.

## 5. Binding Executor Lifecycle to `ServletContext`

### 5.1. Using `ServletContextListener`

`ServletContextListener` receives callbacks when a web application initializes and when it is destroyed. This is the right place to create and close application-scoped shared resources, including application-owned executors.

The example below creates a pool with a bounded queue on application startup and shuts it down on application stop:

~~~java
package com.example.web;

import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Level;
import java.util.logging.Logger;

@WebListener
public class AppExecutorLifecycleListener
        implements ServletContextListener {

    public static final String EXECUTOR_ATTRIBUTE =
            AppExecutorLifecycleListener.class.getName() + ".executor";

    private static final Logger LOGGER =
            Logger.getLogger(AppExecutorLifecycleListener.class.getName());

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();

        AtomicInteger sequence = new AtomicInteger(1);
        ThreadFactory threadFactory = task -> {
            Thread thread = new Thread(
                    task,
                    "shop-worker-" + sequence.getAndIncrement());

            thread.setDaemon(false);
            thread.setUncaughtExceptionHandler((t, error) ->
                    LOGGER.log(Level.SEVERE,
                            "Uncaught error on " + t.getName(), error));
            return thread;
        };

        ExecutorService executor = new ThreadPoolExecutor(
                4,
                8,
                60,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(100),
                threadFactory,
                new ThreadPoolExecutor.AbortPolicy());

        context.setAttribute(EXECUTOR_ATTRIBUTE, executor);
        LOGGER.info("Application executor initialized");
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ServletContext context = event.getServletContext();

        Object value = context.getAttribute(EXECUTOR_ATTRIBUTE);
        context.removeAttribute(EXECUTOR_ATTRIBUTE);

        if (!(value instanceof ExecutorService)) {
            return;
        }

        ExecutorService executor = (ExecutorService) value;
        executor.shutdown();

        try {
            if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                LOGGER.warning("Executor did not stop in 30 seconds; interrupting tasks");
                executor.shutdownNow();

                if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                    LOGGER.severe("Executor still has running tasks after shutdownNow");
                }
            }
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }

        LOGGER.info("Application executor shutdown sequence finished");
    }
}
~~~

This example uses the `jakarta.servlet` namespace, suitable for Tomcat 10 and later. Tomcat 9 uses the `javax.servlet` Servlet API, so imports and dependencies must follow the older namespace.

The listener creates exactly one executor per Context initialization. When the application reloads, `contextDestroyed()` is invoked to stop the pool before the old class loader is released.

### 5.2. Why Are `shutdown` and `awaitTermination` Needed?

- `shutdown()` stops accepting new tasks while allowing already-submitted tasks to finish.
- `awaitTermination()` waits for the pool to terminate within a finite duration.
- `shutdownNow()` requests running tasks to stop via interruption and returns tasks still waiting in the queue.
- `Thread.currentThread().interrupt()` restores the interrupt status if the cleanup thread itself was interrupted.

Do not wait indefinitely inside `contextDestroyed()`, because shutting down one application must not hang Tomcat forever. The wait interval should match shutdown SLAs and maximum task duration.

`shutdownNow()` does not guarantee every task stops immediately. Tasks must check interruption or use interrupt-aware APIs. If a task is stuck in I/O without timeouts, it may fail to finish within the grace window. Queued tasks that had not started and are returned by `shutdownNow()` will not automatically resume; if continuation or retry after shutdown is needed, job state must be persisted in durable storage.

### 5.3. Retrieving the Executor from a Servlet

A Servlet can fetch the executor from `ServletContext` and submit tasks:

~~~java
ExecutorService executor = (ExecutorService) getServletContext()
        .getAttribute(AppExecutorLifecycleListener.EXECUTOR_ATTRIBUTE);

if (executor == null || executor.isShutdown()) {
    response.sendError(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
    return;
}

try {
    executor.execute(() -> {
        try {
            reportService.generate(reportId);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            LOGGER.log(Level.INFO, "Report task interrupted");
        } catch (Exception ex) {
            LOGGER.log(Level.SEVERE, "Report generation failed", ex);
        }
    });

    response.setStatus(HttpServletResponse.SC_ACCEPTED);
} catch (RejectedExecutionException ex) {
    response.sendError(HttpServletResponse.SC_SERVICE_UNAVAILABLE,
            "Background task capacity is full");
}
~~~

This is an illustrative example; `reportService`, `reportId`, logger, and imports belong to the specific application. Before submitting a task, validate inputs and copy needed values out of the request.

Do not pass `HttpServletRequest`, `HttpServletResponse`, request-scoped objects, or unsafe mutable data to background tasks. The request lifecycle may end right after the servlet returns its response. Tasks should accept immutable DTOs or IDs and load required data independently via appropriate services.

### 5.4. HTTP 202 Does Not Mean the Task Has Completed

When a servlet returns `202 Accepted`, it only signals that the request was accepted for processing. The application needs a way for clients to check status, such as a job ID and status endpoint.

If running or queued tasks are lost on JVM stop, application redeploy, or executor shutdown, an in-memory executor cannot guarantee recovery. For business-critical work, persist the job to a database or message broker before returning 202, then run workers with retry and idempotency mechanisms.

## 6. Task Cancellation and Proper Interrupt Handling

### 6.1. Interruption Is a Cooperative Signal

A task may wait in `Thread.sleep()`, `BlockingQueue.take()`, or `Future.get()`. These methods typically throw `InterruptedException` when the thread is interrupted.

Common handling pattern:

~~~java
try {
    while (!Thread.currentThread().isInterrupted()) {
        processNextItem();
    }
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
} finally {
    closeResources();
}
~~~

Catching `InterruptedException` without restoring interrupt status or exiting work can cause tasks to ignore shutdown requests.

When the API allows rethrowing `InterruptedException`, propagate it to the caller. If it cannot be rethrown, restore interrupt status via `Thread.currentThread().interrupt()` and exit or transition to an appropriate termination path.

### 6.2. Do Not Swallow Interrupts

Bad example:

~~~java
try {
    Thread.sleep(1000);
} catch (InterruptedException ex) {
    LOGGER.warning("Interrupted");
}
~~~

Once caught, the interrupt flag has been cleared by throwing the exception. If code keeps looping, the thread may fail to notice the stop request.

Better approach:

~~~java
try {
    Thread.sleep(1000);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
~~~

### 6.3. Use Timeouts for I/O

Interruption cannot always abort a blocking I/O call. When calling HTTP clients, JDBC, sockets, or external services, configure appropriate connect timeouts, read timeouts, and overall timeouts.

Never allow background tasks to wait indefinitely on an external service. A non-exiting task holds a worker thread and can prolong shutdown.

### 6.4. Canceling a `Future` When Needed

If the application keeps a task's `Future`, it can call:

~~~java
future.cancel(true);
~~~

The `true` argument requests interrupting the thread running the task if any. The task must still support interruption to exit. `cancel(true)` does not undo side effects that already occurred and does not guarantee business transactions roll back.

For stateful tasks, design idempotency and a mechanism to determine how far a task progressed.

## 7. `ScheduledExecutorService` and Periodic Tasks

### 7.1. Scheduling with an Executor

Applications can use `ScheduledExecutorService` for instance-scoped periodic jobs:

~~~java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

ScheduledFuture<?> future = scheduler.scheduleWithFixedDelay(
        this::refreshCache,
        10,
        60,
        TimeUnit.SECONDS);
~~~

This example runs `refreshCache` after 10 seconds, then waits 60 seconds after each run finishes before running again.

`ScheduledExecutorService` is an application-created resource and must also be shut down when the Context stops. If a periodic task throws an unhandled exception, subsequent scheduled executions of that periodic task will silently cease. Handle errors inside the task and log appropriately.

### 7.2. `fixedRate` vs. `fixedDelay`

| API | Scheduling Calculation | Best Suited For |
|---|---|---|
| `scheduleAtFixedRate` | Executions aligned to periodic timestamps | Work needing a relatively steady cadence |
| `scheduleWithFixedDelay` | Waits an interval after the previous run ends | Work that must not overlap and needs rest between runs |

If one run takes longer than the fixed-rate period, subsequent executions of the same periodic task do not run concurrently; they may start later than originally scheduled. With fixed-delay, the delay begins after the prior execution finishes.

Do not use in-memory schedulers as a distributed scheduling system. When running multiple Tomcat instances, each instance can spin up a scheduler and run the same job. To guarantee single execution, use distributed locks, leader election, a job store, or a centralized cluster-aware scheduler.

### 7.3. Stopping the Scheduler

When the Context stops, cancel scheduled tasks and shut down the scheduler:

~~~java
future.cancel(true);
scheduler.shutdown();

if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
    scheduler.shutdownNow();
}
~~~

Place this inside cleanup code that handles `InterruptedException`, restores interruption, and ensures `shutdown` is called even if a prior cleanup step fails.

With multiple scheduled tasks, retain their `ScheduledFuture`s or configure `ScheduledThreadPoolExecutor` shutdown policies appropriately. Never discard references to a scheduler with no way left to stop it.

## 8. Servlet Asynchronous Processing and Container Threads

### 8.1. When to Use Async Servlets?

Servlet asynchronous processing allows a request to avoid holding a request-processing worker thread for the entire wait time. The application calls `request.startAsync()`, then completes the response with `AsyncContext.complete()` or dispatches to another servlet.

Requirements:

- The Servlet and relevant filters must support async.
- The application must manage timeouts, errors, and `AsyncContext` completion.
- Do not write to the response after the async context has completed or expired.

Declaration example:

~~~java
@WebServlet(value = "/status", asyncSupported = true)
public class StatusServlet extends HttpServlet {
    // ...
}
~~~

### 8.2. `AsyncContext.start()`

The Servlet API provides `AsyncContext.start(Runnable)` to ask the container to run an async task. The container manages the execution thread per the Servlet runtime's mechanism:

~~~java
protected void doGet(
        HttpServletRequest request,
        HttpServletResponse response) {

    AsyncContext async = request.startAsync();
    async.setTimeout(30_000);

    async.start(() -> {
        try {
            HttpServletResponse asyncResponse =
                    (HttpServletResponse) async.getResponse();

            asyncResponse.setContentType("text/plain;charset=UTF-8");
            asyncResponse.getWriter().write("Async work completed");
        } catch (IOException ex) {
            LOGGER.log(Level.WARNING, "Async response failed", ex);
        } finally {
            async.complete();
        }
    });
}
~~~

This is a minimal example illustrating the API. Production applications should register an `AsyncListener` to handle timeouts, errors, and completion, while avoiding calling `complete()` multiple times when timeout/error callbacks can fire concurrently.

### 8.3. Async Does Not Mean Durable Work

Async Servlets free request workers while waiting for a result, yet the task still lives inside the Tomcat process. When the JVM stops, running tasks are not automatically saved to resume later.

If work must survive redeploys, restarts, or host failures, place the work in a durable system such as a message broker or job store. Use async Servlets for long-lived request/response exchanges that stay within the process lifecycle.

## 9. Context ClassLoader and `ThreadLocal`

### 9.1. Context ClassLoader

Every Java thread has a context class loader (TCCL). Many libraries use the TCCL to locate classes, resources, or service providers.

A thread spawned from a request thread can inherit the parent thread's TCCL, which is usually the web application class loader. If that thread survives after the application reloads, it can retain the old class loader in memory.

The primary defense is stopping and releasing threads on time. Do not simply change the TCCL to mask a thread leak.

If creating long-lived threads in a different scope, clearly determine which TCCL libraries expect and reset it per usage contract. Mechanically setting the TCCL to the system class loader can break resource or service provider lookup in libraries.

### 9.2. `ThreadLocal` on Reused Worker Threads

`ThreadLocal` stores data bound to a thread, not automatically bound to a request lifecycle. Because Tomcat reuses worker threads across requests, `ThreadLocal` values can be seen by subsequent requests if the application fails to clear them.

Example:

~~~java
private static final ThreadLocal<String> CURRENT_USER =
        new ThreadLocal<>();

public void doFilter(
        ServletRequest request,
        ServletResponse response,
        FilterChain chain) throws IOException, ServletException {

    try {
        CURRENT_USER.set(resolveUser(request));
        chain.doFilter(request, response);
    } finally {
        CURRENT_USER.remove();
    }
}
~~~

Always remove `ThreadLocal` in `finally`, even if a filter or servlet throws an exception. For application-created threads, also clear `ThreadLocal` data when tasks finish if threads are reused across tasks.

A `ThreadLocal` holding objects from the web application can form a reference chain preventing the old class loader from being garbage-collected.

### 9.3. Do Not Hold Request-Scoped Objects in Background Tasks

Do not store `HttpServletRequest`, `HttpSession`, request attributes, or request-created objects into a queue to process after the request completes.

Instead, extract required data into immutable DTOs or IDs. Background tasks should reload data from services or repositories under their own transaction and security contexts.

## 10. Threads Created by Third-Party Libraries

Some libraries spawn threads internally when initializing clients, schedulers, connection pools, or listeners. Applications must read library documentation to find out:

- Which methods start threads or workers.
- Which methods close the client, pool, or scheduler.
- Whether `close()` waits for threads to terminate.
- Whether shutdown timeouts exist.
- Whether resources can be shared across multiple applications.
- Whether the library registers MBeans, shutdown hooks, or global callbacks.

For example, if an application creates a message consumer or an HTTP client with a connection pool, it must close it in `contextDestroyed()` or the framework's lifecycle manager.

Do not call `System.exit()` or register per-web-application JVM shutdown hooks. Shutdown hooks run only when the JVM exits, not when a WAR is undeployed or reloaded. Hooks can keep references to the application's class loader and cause leaks.

When using Spring, CDI implementations, or other frameworks, use the framework's lifecycle mechanism to close beans and resources owned by the framework. Avoid adding a duplicate independent listener managing the same resources.

## 11. Jakarta Concurrency and Tomcat's Scope

Jakarta Concurrency defines services such as `ManagedExecutorService`, `ManagedScheduledExecutorService`, and context propagation for compliant Jakarta EE environments.

Tomcat focuses on being a Servlet container and does not ship the full Jakarta EE Platform. Therefore, you cannot assume a resource like `java:comp/DefaultManagedExecutorService` is always available in plain Tomcat.

If an application needs managed concurrency, verify which runtime or implementation actually provides that service and configure integration accordingly. On standalone Tomcat, applications can manage their own `ExecutorService` bound to the `ServletContext` lifecycle or use framework-provided facilities.

Do not simply declare a JNDI name expecting the container to automatically create a managed executor. JNDI is only a lookup mechanism; the actual resource implementation and lifecycle must be provided.

## 12. Monitoring Threads and Detecting Thread Leaks

### 12.1. Inspecting via Thread Dumps

When Tomcat slows down or refuses to stop, thread dumps help determine:

- Which threads are running and which are waiting.
- Whether threads belong to Connectors, executors, or the application.
- Whether threads are blocked on I/O, locks, or queues.
- Whether threads carry application-specific names.
- Whether duplicate threads with the same name accumulate across redeploys.

Capture thread dumps using JDK tools:

~~~bash
jcmd <PID> Thread.print
~~~

Or:

~~~bash
jstack <PID>
~~~

Replace `<PID>` with Tomcat's process ID. Thread dumps may contain class names, paths, and sensitive data in stacks or local variables depending on tools; handle them as internal operational data.

### 12.2. Monitoring Executors

Collect these metrics:

| Metric | Meaning |
|---|---|
| Pool size | Total current workers |
| Active count | Workers currently executing tasks |
| Queue size | Waiting tasks |
| Completed task count | Tasks finished |
| Rejected task count | Tasks rejected |
| Task duration | Execution time |
| Shutdown state | Whether executor has received shutdown request |

If queue size grows steadily, task submission rate exceeds processing rate. Adding threads does not always fix this; downstream systems may get overloaded further.

### 12.3. Verification After Redeploy

In a test environment, you can:

1. Record thread count and thread names before deployment.
2. Deploy the application and trigger some background tasks.
3. Undeploy or reload the application.
4. Inspect cleanup logs and executor status.
5. Take a thread dump after the Context stops.
6. Confirm no old application threads, old schedulers, or tasks accessing closed resources remain.
7. Redeploy multiple times and watch thread count and heap usage.

Do not rely solely on total JVM thread count because Tomcat and other libraries also spawn threads. Use thread names, stack traces, and class loaders to identify owners.

## 13. Common Issues and Fixes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Tomcat logs warning about unstopped threads on reload | Infinite app thread or un-shut down executor | Close executor in `contextDestroyed()` and handle interrupts |
| Thread count increases after every redeploy | New pool created without stopping old pool | Bind pool to `ServletContext` and centralize cleanup |
| Tomcat fails to stop within expected time | Task blocked in I/O or ignoring interrupts | Set I/O timeouts, check interrupts, bound cleanup wait |
| Heap grows after reloads | Surviving threads or static registries retaining webapp class loader | Inspect TCCL, `ThreadLocal`, static references, and shutdown hooks |
| Queue grows continuously | Producer submits tasks faster than workers process them | Bound queues, apply backpressure, reject tasks, or offload to broker |
| Requests slow down when submitting tasks | `CallerRunsPolicy` runs tasks on request threads | Re-evaluate rejection policy and capacity |
| Task fails with no `UncaughtExceptionHandler` log | Task submitted via `submit()` and exception resides in `Future` | Read `Future` or handle exceptions inside the task |
| Job runs multiple times across instances | Each Tomcat runs its own scheduler | Use distributed locks or centralized scheduler/job store |
| `ThreadLocal` leaks data across requests | Forgot `remove()` on reused worker threads | Remove in `finally` |
| Task uses request objects after response finishes | Passed request-scoped objects into background task | Extract immutable DTOs/IDs and load data independently |

## 14. Production Thread Management Checklist

Before deploying background tasks, verify:

1. Is a dedicated thread really necessary, or can Servlet async or framework mechanisms be used?
2. Who owns the threads, executors, schedulers, and resources used by tasks?
3. Are executor workers and queues bounded?
4. Is task rejection handled as an appropriate response?
5. Do tasks have timeouts for databases, HTTP clients, and I/O?
6. Do tasks respond to interruption and release resources in `finally`?
7. Are executors shut down when `ServletContext` is destroyed?
8. Is shutdown wait time bounded?
9. Are request/response/session objects ever saved or passed into background tasks?
10. Are `ThreadLocal`s removed after every task/request?
11. Do TCCL or static references retain old class loaders after redeploy?
12. Do third-party libraries have explicit close/shutdown APIs?
13. Could schedulers run redundantly across multiple Tomcat instances?
14. Does critical work require a durable queue/job store rather than process memory?
15. Have thread dumps and thread counts been checked across multiple redeploys?

## 15. Conclusion

Application-created threads are the application's responsibility. Tomcat manages Connector worker threads and internal container threads; applications must not treat those threads as their own resources. For application-created thread pools or schedulers, maintain clear ownership, capacity limits, error handling, and a shutdown sequence bound to the web application lifecycle.

`ServletContextListener` is a suitable place to initialize and close application-owned executors. `ExecutorService` with a bounded queue keeps workload under control, while interruption, timeouts, and cleanup allow tasks to terminate safely. When asynchronous processing is needed within a request, consider Servlet async; when work must survive restarts or run exactly once across multiple instances, use a persistent queue or scheduler.

Proper thread management allows Tomcat to shut down and redeploy cleanly, prevents memory leaks, avoids overload from unbounded thread creation, and ensures every web application's resources are released on time.

## References

- [Apache Tomcat 11 – Executor Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/executor.html): shared thread pool configuration for Connectors.
- [Apache Tomcat 11 – HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): `maxThreads`, `minSpareThreads`, `maxConnections`, and `acceptCount` attributes.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/): web application lifecycle, `ServletContextListener`, and asynchronous processing.
- [Jakarta Servlet API – ServletContextListener](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/servletcontextlistener): callbacks for initializing and destroying `ServletContext`.
- [Jakarta Servlet API – AsyncContext](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/asynccontext): executing and managing asynchronous requests.
- [Jakarta Concurrency](https://jakarta.ee/specifications/concurrency/): specification for managed executors and concurrency in Jakarta EE environments.
- [Java SE – ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): task submission, `shutdown`, `awaitTermination`, and executor management.
- [Java SE – Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html): thread lifecycle, interruption, daemon status, and context class loader.
