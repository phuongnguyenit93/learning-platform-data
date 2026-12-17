# `ThreadFactory`, Thread Naming, and Identifying Component Ownership

## 1. Why Is Thread Identification Necessary?

In a Java server application, threads can be created by many components: the HTTP server, request-processing executors, schedulers, database clients, messaging libraries, GC, the JIT compiler, and background tasks. When thread count climbs, a thread hangs, or a task fails to finish, operators need to answer:

- Which component created this thread?
- Which executor/pool does it belong to and what kind of work does it serve?
- Who is responsible for shutting down the executor and waiting for the thread to finish?
- Is the thread running, waiting on a queue, blocked on I/O, or waiting on a lock?
- How many threads are allowed within that component's budget?

Default names like `Thread-7` or `pool-2-thread-1` provide insufficient context. A clear naming convention makes threads identifiable in thread dumps, logs, JFR, and dashboards. **`ThreadFactory`** is the standard hook for applying thread-creation conventions to executors and factory-accepting APIs.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, platform threads are runtime resources with native costs and limits imposed by the JVM, OS, and containers. `ThreadFactory` handles naming, setting creation-time attributes, and associating threads with components; the executor is what controls worker counts, queues, admission, and lifecycle.

## 2. What Is `ThreadFactory`?

**`ThreadFactory`** is an interface in the **`java.util.concurrent`** package used to create a thread for a `Runnable` task:

~~~java
public interface ThreadFactory {
    Thread newThread(Runnable r);
}
~~~

Executors call this method when they need to create a worker thread. The factory returns an unstarted `Thread`; the executor is responsible for starting and managing the worker according to its implementation.

A `ThreadFactory` is typically responsible for:

- Naming threads by service, component, role, and sequence number.
- Choosing daemon vs. non-daemon according to the work's lifecycle.
- Attaching an `UncaughtExceptionHandler` to record errors escaping the thread.
- Selecting the context class loader per application policy.
- Setting priority if there is a verified requirement.
- Creating the thread type matching the API in use, such as platform threads.

`ThreadFactory` does not cap thread counts, bound queues, manage task timeouts, or shut down pools by itself. Those policies belong to the executor or the component owning the executor.

### 2.1. Worker Creation Lifecycle

~~~mermaid
flowchart TD
    A[Component creates Executor] --> B[Executor needs worker]
    B --> C[Calls ThreadFactory.newThread]
    C --> D[Factory sets name and attributes]
    D --> E[Returns unstarted Thread]
    E --> F[Executor starts worker]
    F --> G[Worker picks up and runs tasks]
    G --> H{Pool shutdown or worker exits?}
    H -->|Worker still needed| G
    H -->|No longer needed| I[Executor manages termination]
    I --> J[Component confirms shutdown complete]
~~~

An executor can invoke the factory multiple times over its lifetime. With `ThreadPoolExecutor`, workers are typically created as needed to satisfy core pool size or load exceeding current capacity. When a worker dies due to an unhandled failure, the executor may create a replacement worker if policy and pool state allow.

### 2.2. Contract of `newThread`

The factory should return a new, unstarted `Thread` bound to the exact `Runnable` passed in. Do not start the thread inside the factory because the executor needs to manage when workers start. Never return the same `Thread` instance across multiple calls.

The interface allows a factory to return `null` if it cannot create a thread. An executor may then fail to spawn a new worker; tasks might stay in the queue or go unexecuted depending on executor state and policy. In application-managed factories, log thread creation failures and design limits so failures are observable.

## 3. Naming Conventions for Platform Threads

A thread name should answer three questions: which service, which component, and what role the thread serves. A short, stable format is usually easier to use than names packed with excessive metadata.

Examples:

~~~text
checkout-api-http-worker-1
checkout-api-db-pool-2
checkout-api-cache-refresh-1
checkout-api-report-scheduler-3
~~~

You can define a convention:

~~~text
<service>-<component>-<role>-<sequence>
~~~

| Name part | Meaning | Example |
|---|---|---|
| service | Application or service name | `checkout-api` |
| component | Component creating/registering the pool | `db`, `http`, `report` |
| role | Primary type of work | `worker`, `scheduler`, `listener` |
| sequence | Sequence number scoped to the factory/pool | `1`, `2`, `3` |

Thread names must remain stable over the worker's lifetime. Do not embed request IDs, user IDs, emails, or personal data in thread names because names appear in logs, dumps, and monitoring tools. Request/trace metadata should be logged in task logs or per-task tracing contexts.

### 3.1. One Factory per Component or Pool

Creating a dedicated factory per pool ensures the prefix clearly identifies the owner. If unrelated executors share a single factory, thread names will not reveal which pool owns the worker.

For instance, a database query pool and an email-sending pool should have distinct prefixes even within the same service. This naming supports:

- Filtering thread dumps by prefix.
- Spotting pools spawning too many workers.
- Correlating threads with executor metrics.
- Finding threads holding connections, buffers, or contexts too long.
- Distinguishing application workers from JVM- or library-created threads.

Names are diagnostic labels, not proof of ownership or security boundaries. True ownership must still be enforced through executor references, component lifecycles, and application registries/metrics.

### 3.2. Sequences and Uniqueness

Use an atomic counter if the factory can be called concurrently by multiple threads. The counter should belong to the factory or pool being identified. If a factory is shared across pools, sequences stay unique while prefixes no longer pinpoint individual owners.

There is no need to persist global sequences across process restarts. Thread names only need to be unique enough to distinguish workers within a process and aid investigation. When identifying instances across processes, combine service/pool names with an instance ID in logs or telemetry rather than stuffing long IDs into each thread name.

## 4. Implementing a Custom `ThreadFactory`

You can implement `ThreadFactory` by constructing a `Thread`, setting its name, and configuring attributes before returning it.

~~~java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

public final class NamedPlatformThreadFactory implements ThreadFactory {
    private final String prefix;
    private final AtomicInteger sequence = new AtomicInteger();
    private final boolean daemon;
    private final Thread.UncaughtExceptionHandler exceptionHandler;

    public NamedPlatformThreadFactory(
            String prefix,
            boolean daemon,
            Thread.UncaughtExceptionHandler exceptionHandler) {
        this.prefix = prefix;
        this.daemon = daemon;
        this.exceptionHandler = exceptionHandler;
    }

    @Override
    public Thread newThread(Runnable task) {
        Thread thread = new Thread(
            task, prefix + "-" + sequence.incrementAndGet());

        thread.setDaemon(daemon);
        if (exceptionHandler != null) {
            thread.setUncaughtExceptionHandler(exceptionHandler);
        }
        return thread;
    }
}
~~~

This factory works on modern JDKs and Java versions providing the `Thread(Runnable, String)` constructor. The `AtomicInteger` counter guarantees unique names when multiple `newThread` calls happen concurrently.

Ensure `prefix` is non-empty and contains only component-identifying information. In production code, validate `prefix` in the constructor to avoid null, overly long, or non-conforming names.

### 4.1. Configuring `UncaughtExceptionHandler`

Example creating a handler that logs the thread name and error:

~~~java
Thread.UncaughtExceptionHandler handler = (thread, error) -> {
    System.err.printf(
        "Uncaught exception on %s: %s%n",
        thread.getName(), error);
};

ThreadFactory factory = new NamedPlatformThreadFactory(
    "checkout-api-db-worker",
    false,
    handler);
~~~

This handler is invoked when an exception escapes a `Runnable` running directly on the thread and terminates the thread. It is a last-resort error recorder, not a substitute for business error handling inside tasks.

There is an important difference with executors:

- Tasks submitted via **`execute()`** that throw a `RuntimeException`/`Error` escaping the worker loop can terminate the worker; `UncaughtExceptionHandler` may be called.
- Tasks submitted via **`submit()`** are normally wrapped in `FutureTask`; exceptions are stored inside the `Future` and do not escape the worker thread in the usual way. The handler is not necessarily invoked. Callers must read `Future.get()` or use separate task error observation.

Do not assume `UncaughtExceptionHandler` will see every exception in a pool. Record task errors, worker errors, and thread creation errors separately.

### 4.2. Do Not Swallow Errors in the Handler

`UncaughtExceptionHandler` should emit structured logs, metrics, or notifications to monitoring. Do not attempt to continue using a corrupted worker state. If a task is recoverable, handle errors at the task/service layer and define explicit retry/idempotency rules.

Do not perform long blocking operations inside the handler because the thread is terminating. If alerts must be sent to a remote system, push events to a bounded channel with its own lifecycle.

## 5. Using `Thread.ofPlatform()` on JDK 21+

Starting in Java 21, the Thread Builder API configures platform threads in a more readable way. You can create a factory from the builder:

~~~java
import java.util.concurrent.ThreadFactory;

ThreadFactory factory = Thread.ofPlatform()
    .name("checkout-api-db-worker-", 1)
    .daemon(false)
    .uncaughtExceptionHandler((thread, error) ->
        System.err.printf(
            "Uncaught exception on %s: %s%n",
            thread.getName(), error))
    .inheritInheritableThreadLocals(false)
    .factory();
~~~

With a name prefix and start index, the builder generates names formatted as prefix plus sequence. The returned factory can be passed to an executor. **`inheritInheritableThreadLocals(false)`** prevents new workers from automatically inheriting `InheritableThreadLocal` values from the creating thread; this option helps avoid accidentally carrying request or initialization component contexts onto long-lived workers.

Using the Thread Builder API requires JDK 21 or later. On older JDKs, use a traditional `ThreadFactory` implementation and configure attributes via corresponding APIs.

Not every attribute should be identical across all services. Context class loaders, daemon flags, and priorities must follow runtime/framework policies. In particular, do not force the context class loader to the system loader if a server/plugin application needs its own class loader to load resources or providers.

## 6. Daemon and Non-Daemon Threads

Platform threads can be daemon or non-daemon:

- **Non-daemon:** keeps the JVM alive while non-daemon threads remain active.
- **Daemon:** does not prevent the JVM from exiting when only daemon threads remain.

`ThreadFactory` must set daemon status before the thread starts. Choosing wrongly can cause the application to exit before background work completes or hang shutdown due to unstopped threads.

| Work type | Typically suitable policy | Reason |
|---|---|---|
| Request workers needing completion or controlled shutdown | Non-daemon | Lifecycle must be managed explicitly |
| Critical schedulers needing flush/cleanup | Usually non-daemon | Must stop and wait within a deadline |
| Best-effort telemetry acceptable to lose on process exit | Can be daemon if library supports it properly | Avoid keeping the JVM alive solely for auxiliary work |
| Library-managed threads | Follow library contract and guidance | Avoid interfering against library semantics |

Daemon is not a substitute for shutdown. Daemon threads can terminate on JVM exit without finishing cleanup. If threads hold files, sockets, connections, or native resources, explicit lifecycle and cleanup are required.

## 7. `ThreadFactory` and Executor Ownership

A component creating an executor must hold the executor reference and take responsibility for its lifecycle. `ThreadFactory` only describes how workers are created.

A clear ownership discipline:

1. The component initializes the executor and factory.
2. The component registers the executor with the appropriate lifecycle/shutdown hook.
3. The executor accepts tasks and manages workers.
4. When the component stops, it stops accepting new tasks.
5. The executor shuts down and waits for running tasks within a deadline.
6. If the deadline expires, the component applies a cancel/interrupt policy.
7. The component confirms executor termination or logs surviving workers.

Never let multiple components assume they own the same executor. Components borrowing a shared executor must not shut it down; the owner must expose explicit submit/close or lifecycle APIs.

### 7.1. Bounded `ThreadPoolExecutor` Example

`ThreadFactory` does not cap thread counts. Worker and queue limits must be set on the executor:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadFactory dbFactory = new NamedPlatformThreadFactory(
    "checkout-api-db-worker",
    false,
    (thread, error) -> System.err.printf(
        "Worker %s terminated: %s%n", thread.getName(), error));

ThreadPoolExecutor dbExecutor = new ThreadPoolExecutor(
    8,
    8,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(256),
    dbFactory,
    new ThreadPoolExecutor.AbortPolicy());
~~~

This example creates up to eight workers and a queue capacity of 256 tasks. When workers are busy and the queue is full, `AbortPolicy` rejects tasks with `RejectedExecutionException`. Callers must handle rejections according to business semantics, such as returning an overload error, bounded retry, or backpressure.

Do not use `CallerRunsPolicy` mechanically. This policy can make the submitting thread run the task, altering latency and pulling request threads into work meant for a separate pool. Choose rejection policies based on caller capacity and requirements.

### 7.2. Shutting Down an Executor with a Deadline

~~~java
import java.util.List;
import java.util.concurrent.TimeUnit;

dbExecutor.shutdown();

try {
    if (!dbExecutor.awaitTermination(30, TimeUnit.SECONDS)) {
        List<Runnable> notStarted = dbExecutor.shutdownNow();
        System.err.printf(
            "Executor stopped waiting; %d queued tasks were not started%n",
            notStarted.size());

        if (!dbExecutor.awaitTermination(10, TimeUnit.SECONDS)) {
            System.err.println("Executor still has active workers");
        }
    }
} catch (InterruptedException interrupted) {
    dbExecutor.shutdownNow();
    Thread.currentThread().interrupt();
}
~~~

This snippet illustrates a bounded shutdown and wait sequence. In real applications, place this inside the component's lifecycle, ensure only the owner calls `shutdown`, and record rejected/cancelled tasks. `shutdownNow()` requests worker interruption; tasks must cooperate with interruption and never ignore interrupts arbitrarily.

## 8. Identifying Owners via Thread Dumps and Logs

Thread names help locate worker groups, though they must be correlated with actual state.

Example names:

~~~text
checkout-api-db-worker-1
checkout-api-db-worker-2
checkout-api-http-worker-1
checkout-api-report-scheduler-1
~~~

In thread dumps, you can filter by prefix to inspect:

- How many workers belong to the database pool?
- Which workers are `RUNNABLE`, `BLOCKED`, `WAITING`, or `TIMED_WAITING`?
- Are many workers waiting on the same monitor/lock?
- Which workers are waiting on sockets or databases?
- Are there threads with a pool name whose owning component no longer exists?

Thread names are typically kept in logs and dumps, so use stable, searchable names. Do not rename threads per task; doing so destroys worker identity and adds noise during investigations.

### 8.1. Thread Names and Log Contexts

Thread names describe long-lived workers. Request IDs, trace IDs, tenants, or user contexts vary per task. These two kinds of metadata should not be mixed.

For executors that reuse workers, pass context at task submission boundaries. A wrapper can capture trace context on submit, restore it before running, and clear it in `finally`. Putting context into `ThreadLocal` only when a worker is created leaves it static across tasks and stale.

~~~java
Runnable contextualTask(Runnable task, TraceContext captured) {
    return () -> {
        TraceContext previous = TraceContextHolder.get();
        try {
            TraceContextHolder.set(captured);
            task.run();
        } finally {
            if (previous == null) {
                TraceContextHolder.clear();
            } else {
                TraceContextHolder.set(previous);
            }
        }
    };
}
~~~

This is a conceptual example; `TraceContextHolder` is an application-provided abstraction. In real code, define nested-context semantics and guarantee cleanup even when tasks throw exceptions.

### 8.2. `ThreadLocal` and `InheritableThreadLocal`

`ThreadLocal` binds values to a thread. When workers are long-lived and reused, values can persist across tasks unless removed or reset. This can retain large object graphs and leak data between requests.

`InheritableThreadLocal` copies values by inheritance when a child thread is created. In a thread pool, workers are typically created once and reused; they do not automatically pick up fresh contexts for each task. Therefore, context propagation must happen at task submission/execution, not rely on worker creation.

## 9. Context Class Loader and Thread Ownership

Threads have a context class loader (TCCL), often used by `ServiceLoader`, frameworks, logging, or libraries to locate classes/resources. New threads can inherit the context class loader from their creating thread.

A long-lived worker can retain an application/plugin classloader even after the component stops. In redeploy environments, this can prevent the classloader from being garbage collected.

Policies should be clear:

- Choose the classloader appropriate for the component running on the worker.
- If a task requires a different context class loader, set it around the task and restore it in `finally`.
- When the executor stops, ensure workers terminate and no callbacks/listeners still hold the classloader.
- Do not force the system classloader onto every thread if the application relies on its own TCCL.

`ThreadFactory` is the right place to set a worker's initial TCCL; a task decorator is the right place to switch context per task.

## 10. Priority and Other Thread Properties

Thread priority is a hint to the JVM/OS scheduler, not a guarantee that higher-priority threads finish first. How priorities map depends on platform and JVM.

Do not raise priority to cure an overloaded thread pool or bad latency. Doing so can starve other threads of CPU and make the system unpredictable. Optimize admission, queues, concurrency, and dependencies first.

`ThreadFactory` can also set names, daemon status, and exception handlers. As for thread groups, remember they do not replace executor ownership and several `ThreadGroup` APIs are legacy. Do not rely on groups for thread budgeting or shutdown management.

## 11. Platform Threads and Resource Budgets

Every platform thread is typically tied to an operating system native thread. It incurs creation, scheduling, stack, and runtime structure costs. Many platform threads can increase:

- Native memory reserved for stacks and thread structures.
- PID/thread counts permitted by the container or OS.
- Context switching and scheduler overhead.
- Concurrent connections, sockets, or requests the application can keep open.
- Shutdown duration and thread dump investigation cost.

Stack size is configured via the JVM, typically with **`-Xss`** for platform threads. Stacks may be reserved in address space and committed gradually as used; do not multiply `-Xss` by thread count and treat the result as exact RSS. Still, rising thread counts can drive up native memory and virtual address space significantly.

### 11.1. Overall Thread Budget

A thread budget is not just the workers explicitly created by application code. It must also include:

- HTTP server/client threads.
- Application executors and schedulers.
- Database drivers, messaging clients, and background libraries.
- GC workers, JIT compilers, reference handlers, cleaners, and other runtime threads.
- Agent, profiler, or telemetry threads.
- Temporary threads created by native/JNI tasks.

A conceptual model:

\[
T_{process} =
T_{application} + T_{libraries} + T_{JVM} + T_{agents} + T_{temporary}
\]

Against container or OS PID/thread limits, preserve headroom rather than allocating the entire budget to application pools.

### 11.2. Thread Budgeting by Component

Building a per-owner table helps spot which pools take the largest share:

| Component | Max workers | Queue limit | Work type | Dependency/limit |
|---|---:|---:|---|---|
| HTTP application | 32 | Server-configured | Request handling | CPU, downstreams |
| Database pool worker | 8 | 256 | Queries/transactions | Database connection count |
| Report worker | 4 | 32 | Batch/CPU + I/O | Storage and memory |
| Scheduler | 2 | Schedule-driven | Periodic jobs | Concurrent jobs |
| Event listener | 6 | 128 | Message consumption | Broker and partitions |

These figures are examples only. Sum max workers with JVM/library background threads and compare against the PID limit. Never let individual components pick pool sizes independently without a shared total budget.

## 12. Choosing Concurrency by Workload Type

For CPU-bound work, having far more runnable workers than effective CPUs can increase context switching without improving throughput. Start testing around effective CPU count and measure throughput, latency, and CPU.

For I/O-bound work, workers can wait on network, disk, or databases, so thread count can exceed core count. However, it must not grow without bounds: concurrency remains constrained by connection pools, rate limits, memory, queues, and dependency serving capacity.

Distinguish clearly:

- **CPU capacity:** actual cores/quota available to the process.
- **Concurrency:** number of tasks currently running or waiting simultaneously.
- **Parallelism:** number of tasks genuinely executing in parallel on CPUs at one instant.
- **Queue capacity:** number of tasks allowed to wait before rejection or backpressure.

`ThreadFactory` sets worker names and attributes; the executor caps concurrency; queues and rejection policies control backlog. All three must be designed together.

## 13. `ThreadFactory` with `ScheduledExecutorService`

Schedulers also need thread names identifying owner and role. Example:

~~~java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.TimeUnit;

ThreadFactory schedulerFactory = new NamedPlatformThreadFactory(
    "checkout-api-cache-refresh",
    false,
    (thread, error) -> System.err.printf(
        "Scheduler %s failed: %s%n", thread.getName(), error));

ScheduledExecutorService scheduler =
    Executors.newScheduledThreadPool(2, schedulerFactory);

scheduler.scheduleWithFixedDelay(
    this::refreshCache,
    0,
    30,
    TimeUnit.SECONDS);
~~~

In this example, two workers are created as needed. If a periodic task throws an unhandled exception, continuation behavior depends on the scheduling method used; with `scheduleAtFixedRate`/`scheduleWithFixedDelay`, an exception can suppress future runs of that task. Handle errors inside the task, emit metrics, and define a retry policy.

Schedulers have their own lifecycle. When the component stops, cancel schedules and shut down the scheduler; do not rely on daemon threads to skip cleanup.

## 14. Where Do Virtual Threads Differ from Platform Threads?

Virtual threads (standardized in JDK 21) have a different cost model from platform threads. Many virtual threads can be multiplexed onto a smaller number of carrier platform threads. Thus, do not apply platform-thread budget formulas verbatim to virtual threads.

For this lesson, `ThreadFactory` and naming conventions still must match the thread type:

- Use **`Thread.ofPlatform().factory()`** when platform threads are needed.
- Use **`Thread.ofVirtual().factory()`** when intentionally creating virtual threads on a supported runtime.
- Do not use virtual threads to bypass database connection, file descriptor, rate limit, or memory bounds.
- Do not create a platform thread per request just because `ThreadFactory` makes it convenient.

Virtual threads do not remove the need to bound downstream resources. When many virtual threads wait on a small connection pool, the connection pool remains the true bottleneck.

## 15. Observing Thread Count and State

### 15.1. `ThreadMXBean`

The JVM provides **`ThreadMXBean`** via `ManagementFactory` to observe thread counts:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean threadBean =
    ManagementFactory.getThreadMXBean();

int current = threadBean.getThreadCount();
int peak = threadBean.getPeakThreadCount();
long totalStarted = threadBean.getTotalStartedThreadCount();

System.out.printf(
    "current=%d peak=%d totalStarted=%d%n",
    current, peak, totalStarted);
~~~

These metrics report total JVM threads, not just workers of a single pool. To identify owners, combine thread names, executor metrics, and component registries.

`ThreadMXBean` also supports deadlock detection and fetching thread info/dumps via appropriate APIs. A thread dump helps identify `RUNNABLE`, `BLOCKED`, `WAITING`, or `TIMED_WAITING` states and current stack traces.

### 15.2. Diagnostic Tools

- **`jcmd <pid> Thread.print`:** captures a thread dump on supported JVMs.
- **`jstack <pid>`:** thread dump utility.
- **JFR:** observes `ThreadStart`/`ThreadEnd`, parks, monitor contention, execution samples, and other runtime events depending on configuration.
- **Executor metrics:** pool size, active count, queue size, completed task count, and rejected tasks.
- **Container metrics:** PID/thread count, CPU throttling, and memory pressure.

Do not merely count threads. A pool with 20 workers and a constantly growing queue may be overloaded; a pool with 100 workers mostly `WAITING` may be holding unneeded resources. Combine thread count with state, queue wait, task duration, and downstream latency.

### 15.3. Per-Owner Metrics

Metrics should carry bounded labels such as `service`, `component`, and `pool`. Avoid putting request IDs or user IDs into labels because cardinality can grow without bounds.

Useful metrics:

| Metric | Meaning |
|---|---|
| `pool_size` | Current number of workers |
| `active_workers` | Number of workers executing tasks |
| `queue_depth` | Number of waiting tasks |
| `queue_wait_time` | Time tasks wait before running |
| `task_duration` | Task execution time |
| `completed_tasks` | Total completed tasks |
| `rejected_tasks` | Rejected tasks |
| `thread_creation_failures` | Worker creation failures if recorded by the application |
| `shutdown_duration` | Time taken by the executor to terminate |

Thread names aid per-worker investigation; per-pool metrics support trend and budget tracking.

## 16. Common Mistakes

- **Using default names:** makes it hard to identify owners across many executors and libraries.
- **Sharing one factory across all pools:** prefixes no longer identify specific components.
- **Thinking `ThreadFactory` limits worker count:** counts belong to the executor, queue, and admission policy.
- **Starting threads inside `newThread`:** breaks the contract letting the executor manage workers.
- **Returning the same `Thread` instance:** threads cannot be restarted once terminated.
- **Using daemon instead of shutdown:** work and cleanup may be cut short on JVM exit.
- **Expecting `UncaughtExceptionHandler` to catch `submit()` failures:** exceptions normally live inside `Future` and must be read.
- **Putting request IDs in thread names:** workers are reused across tasks and names stop being stable.
- **Relying on `InheritableThreadLocal` for per-task context:** pool workers inherit only at creation, not on each run.
- **Failing to remove `ThreadLocal`:** long-lived workers can retain old objects or contexts.
- **Raising priority to fix overload:** priority does not replace concurrency budgets and backpressure.
- **Sizing pool limits independently per component:** total threads can exceed PID limits or memory budgets.
- **Not shutting down executors:** workers retain threads, classloaders, sockets, or other resources past the component lifecycle.

## 17. Checklist for Designing `ThreadFactory` and Thread Ownership

- [ ] Every major executor has a `ThreadFactory` and a prefix indicating component/role.
- [ ] Thread names are short, stable, and free of personal data or request-specific IDs.
- [ ] Factory creates a new, unstarted `Thread` bound to the exact `Runnable`.
- [ ] Sequence generation is safe when the factory is called concurrently.
- [ ] Daemon status, context class loader, and exception handler match the lifecycle.
- [ ] Task exceptions are observed for both `execute()` and `submit()`/`Future`.
- [ ] Owning components hold the executor reference and manage shutdown.
- [ ] Executors have worker, queue, and rejection policy bounds.
- [ ] Total thread budget includes application, library, JVM, and agent threads.
- [ ] CPU-bound and I/O-bound workloads have separate concurrency budgets.
- [ ] `ThreadLocal`/contexts are cleared or restored after every task.
- [ ] Thread count, pool size, queue depth, task latency, and rejections are monitored.
- [ ] Shutdown has a deadline and handles interruption properly.

## 18. Practical Principles

- Use `ThreadFactory` to standardize how worker threads are created and identified.
- Use a naming convention based on service, component, role, and sequence.
- Create separate factories for pools needing distinct ownership visibility.
- Treat thread names as diagnostic signals; true ownership resides in component lifecycles and executor references.
- Use executors to bound workers, queues, and rejection policies.
- Set exception handlers for thread-escaping errors while also observing exceptions inside `Future`.
- Choose daemon and context class loader per the work's contract.
- Build an overall budget for platform threads, stack/native memory, and PID limits.
- Propagate context at task boundaries and clean up `ThreadLocal` in `finally`.
- Observe thread dumps alongside pool metrics, CPU, queues, and dependency latency.

`ThreadFactory` provides a consistent foundation for naming and configuring platform threads. When every pool has a clear naming convention and owner, thread dumps, logs, and metrics become far easier to interpret; combined with executor bounds and lifecycle shutdown, applications can keep thread counts, native resources, and per-component accountability under control at runtime.
