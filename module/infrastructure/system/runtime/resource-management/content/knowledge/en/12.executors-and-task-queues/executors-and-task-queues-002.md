# ThreadPoolExecutor and the Relationship Between Core Size, Max Size, and Queue

## Why Understand How ThreadPoolExecutor Accepts and Queues Tasks?

`ThreadPoolExecutor` is a common mechanism for reusing worker threads and coordinating asynchronous tasks in Java. Its configuration has three closely coupled parameters: core worker count (`corePoolSize`), maximum worker count (`maximumPoolSize`), and the work queue (`BlockingQueue`). Changing just one of these three values can dramatically alter task admission behavior.

A configuration with an unbounded queue can keep the pool running around `corePoolSize`, even if `maximumPoolSize` is set very high. A bounded queue lets the pool create extra workers when the queue is full up to `maximumPoolSize`, after which new tasks are rejected. `SynchronousQueue` stores no waiting tasks, so the pool can scale workers faster—but can also spawn too many threads if limits are not well chosen.

Understanding this policy helps control CPU, thread stacks, heap retained by queued tasks, wait times, and pressure on dependencies such as databases or HTTP services. In runtime resource management, a thread pool must be designed together with queue capacity, a rejection policy, timeouts, and a shutdown lifecycle.

## 1. Main Components of ThreadPoolExecutor

`ThreadPoolExecutor` implements `ExecutorService`. Callers submit a `Runnable` via `execute()` or a `Runnable`/`Callable` via `submit()`. The executor uses worker threads to run tasks and a `BlockingQueue` to hold waiting tasks.

| Component | Meaning | Operational Impact |
|---|---|---|
| `corePoolSize` | Core worker count the pool tries to maintain | Determines baseline workers under load |
| `maximumPoolSize` | Maximum workers allowed to exist | Caps expansion when the queue cannot accept more tasks |
| `workQueue` | Queue for tasks not yet taken by a worker | Determines whether tasks are queued or the pool creates new workers |
| `keepAliveTime` | Duration idle non-core workers are kept alive | Shrinks the pool after bursts |
| `allowCoreThreadTimeOut` | Allows core workers to time out when idle | Can reduce threads at low load; requires positive keep-alive time |
| `ThreadFactory` | Creates worker threads | Sets thread names, daemon flag, priority, and uncaught exception policy |
| `RejectedExecutionHandler` | Handles tasks when the executor cannot accept them | Applies backpressure, reports errors, or drops tasks according to semantics |

`corePoolSize` does not mean all core workers are always created when the executor is instantiated. By default, workers are typically created lazily as tasks arrive. You can call `prestartCoreThread()` or `prestartAllCoreThreads()` to start them eagerly.

### 1.1. Bounded Pool Initialization Example

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

final class NamedThreadFactory implements ThreadFactory {
    private final AtomicInteger sequence = new AtomicInteger(1);
    private final ThreadFactory delegate = java.util.concurrent.Executors.defaultThreadFactory();

    @Override
    public Thread newThread(Runnable task) {
        Thread thread = delegate.newThread(task);
        thread.setName("report-worker-" + sequence.getAndIncrement());
        return thread;
    }
}

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,                              // corePoolSize
        8,                              // maximumPoolSize
        30, TimeUnit.SECONDS,           // keepAliveTime
        new ArrayBlockingQueue<>(200),  // bounded capacity queue
        new NamedThreadFactory(),
        new ThreadPoolExecutor.AbortPolicy());
```

This pool starts up to four core workers under load. When all four workers are busy and space remains in the queue, new tasks are placed in the queue. Only when the queue is full does the pool attempt to create workers beyond core, up to eight workers. If all eight workers are busy and the queue remains full, new tasks are rejected with `RejectedExecutionException`.

The snippet illustrates the policy; the numbers 4, 8, and 200 must be chosen from the service's CPU budget, memory budget, processing time, and latency targets.

## 2. Task Acceptance Rule: Core, Queue, Then Max

The most important aspect of `ThreadPoolExecutor` is the decision order when `execute(task)` is called. Conceptually, it can be described as follows:

```mermaid
flowchart TD
    A[execute task] --> B{Worker count < core?}
    B -->|Yes| C[Try creating new worker to run task]
    C --> Z[Accepted or rejected]
    B -->|No| D{Executor RUNNING and queue accepts task?}
    D -->|Yes| E[Insert task into queue]
    E --> F{Re-check executor state}
    F -->|Shut down| G[Try removing task and reject]
    F -->|Still RUNNING| H{Worker count = 0?}
    H -->|Yes| I[Create worker to poll queued tasks]
    H -->|No| J[Task waits for worker]
    D -->|No| K{Worker count < max?}
    K -->|Yes| L[Try creating non-core worker]
    K -->|No| M[RejectedExecutionHandler]
    L --> Z
```

The actual execution path includes state checks and race-condition handling; the diagram emphasizes the admission policy:

1. If the current worker count is less than `corePoolSize`, the executor tries to create a new worker to run the task.
2. Once core is reached, the executor tries to put the task into the queue.
3. If the queue cannot accept the task, the executor tries to create a new worker up to `maximumPoolSize`.
4. If no worker can be added, the executor invokes `RejectedExecutionHandler`.

After enqueuing a task, the implementation re-checks the executor state to handle concurrent shutdown. Therefore, you should not reimplement this logic by merely checking `getActiveCount()` or `getQueue().size()` before deciding to submit; those values can change immediately after being read.

## 3. Relationship Between corePoolSize and maximumPoolSize

### 3.1. Small Core, Large Max

For example, `corePoolSize = 4`, `maximumPoolSize = 12`:

- When the worker count is below 4, incoming tasks can create new workers.
- Once 4 workers exist, new tasks are queued first.
- Only when the queue cannot accept more does the pool expand workers from 4 up to 12.
- When non-core workers stay idle longer than `keepAliveTime`, they can terminate.

This configuration fits cases where you want a lower baseline worker count and allow burst worker expansion when the queue fills. However, if the queue is too large or unbounded, the pool may rarely reach `maximumPoolSize`.

### 3.2. Core Equal to Max

For example, `corePoolSize = 8`, `maximumPoolSize = 8` creates a pool with a fixed worker size once load is high enough. After enough workers exist, new tasks are queued; when the queue is full, tasks are rejected.

This is a predictable choice for steady workloads, yet the queue must still be bounded. A fixed-size pool with an unbounded queue can retain tasks indefinitely and increase latency/heap when producers outpace consumers.

### 3.3. Zero Core or Very Large Max

`corePoolSize = 0` can be used in some handoff/idle-worker configurations, provided you understand queue and keep-alive behavior. A very large `maximumPoolSize` does not mean the system has enough CPU, RAM, or native threads to run that many workers.

Allowing a pool to create hundreds or thousands of platform threads can exceed process or container limits for stack memory, scheduler overhead, context switching, and retained task/object graphs. Always set a realistic max and a clear queue/rejection policy.

## 4. The Queue Determines When the Pool Scales

### 4.1. ArrayBlockingQueue

`ArrayBlockingQueue` has a fixed capacity and stores elements in an array. It makes bounding pending tasks straightforward:

```java
new ArrayBlockingQueue<Runnable>(500)
```

When the queue is full, `offer()` returns false; `ThreadPoolExecutor` can attempt to create non-core workers. If max is already reached, the task is rejected. Queue capacity counts elements, not bytes; if each task retains a very large payload, 500 tasks can still retain excessive heap.

### 4.2. LinkedBlockingQueue

`LinkedBlockingQueue` can be created with a bounded capacity:

```java
new LinkedBlockingQueue<Runnable>(500)
```

If no capacity is passed, the default limit is very large (`Integer.MAX_VALUE`), which is effectively unbounded in operations. With an unbounded queue, once the pool reaches core, tasks generally continue to be enqueued; `maximumPoolSize` has practically no scaling effect under normal conditions.

Linked queues incur per-node allocation overhead; large queue capacities can retain many task objects, lambda captures, request contexts, and payloads on the heap.

### 4.3. SynchronousQueue

`SynchronousQueue` stores no waiting elements. Each `put`/`offer` requires a consumer to receive it directly via handoff:

```java
new java.util.concurrent.SynchronousQueue<Runnable>()
```

With `ThreadPoolExecutor`, when existing workers are all busy and the queue cannot hand off, the pool can create new workers up to `maximumPoolSize`; if it cannot create one, the task is rejected. This suits direct handoff models where you want to avoid queue backlogs, but requires a bounded max thread count and admission control to avoid creating threads too quickly.

### 4.4. PriorityBlockingQueue

`PriorityBlockingQueue` dequeues tasks by priority order rather than FIFO. This standard queue has no fixed capacity; when used with `ThreadPoolExecutor`, tasks are generally enqueued instead of expanding the pool beyond core. It also carries a risk of starvation if low-priority tasks are continually bypassed by high-priority ones.

If you need a bounded priority queue, you must choose/implement an appropriate mechanism and explicitly manage ordering, fairness, and rejection. Do not assume `PriorityBlockingQueue` is bounded just because the executor has a `maximumPoolSize`.

### 4.5. Queue Behavior Comparison

| Queue | Stores Waiting Tasks? | Bounded by Default? | Effect on Pool |
|---|---|---|---|
| `ArrayBlockingQueue(capacity)` | Yes | Yes | When full, pool can expand workers beyond core up to max |
| `LinkedBlockingQueue(capacity)` | Yes | Yes if capacity is passed | When full, pool can expand workers beyond core up to max |
| `LinkedBlockingQueue()` | Yes | Effectively no (`Integer.MAX_VALUE`) | Pool usually stays at core; backlog can grow large |
| `SynchronousQueue` | No | Direct handoff | Pool tends to create workers whenever none are immediately available |
| `PriorityBlockingQueue` | Yes, by priority | No | Pool usually queues past core; requires separate starvation controls |

## 5. Understanding Behavior Through Concrete Scenarios

Assume a pool with core 4, max 8, and queue capacity 100:

| Scenario | Workers | Queue | Behavior on New Task |
|---|---:|---:|---|
| Idle / low load | 0–3 | Space available | Creates workers up to core first |
| 4 workers busy | 4 | 0 | Enqueues task |
| 4 workers busy, 99 queued tasks | 4 | 99 | Enqueues the 100th task |
| 4 workers busy, queue full | 4 | 100 | Tries creating the 5th worker |
| All 8 workers busy, queue full | 8 | 100 | Rejects new task |
| 8 workers, some non-core workers idle past keep-alive | Shrinks toward core | May still have queued tasks | Non-core workers can terminate when idle |

Note: a full queue does not mean workers have reached max. That is precisely when the pool tries to scale from core to max. If a new worker is created, the newly submitted task may be handed to that worker rather than placed in the queue.

## 6. Why Are Unbounded Queues Dangerous?

An unbounded queue may appear to prevent `RejectedExecutionException`, but it converts overload into backlog. When the arrival rate exceeds the processing rate, waiting tasks grow continuously.

Consequences:

- The queue retains `Runnable`, `Callable`, lambda captures, payloads, and request contexts.
- Heap grows and GC must process additional live objects.
- Queue wait increases, causing requests to exceed deadlines before even starting.
- Stale tasks may still execute even when their results are no longer useful.
- When workers slow down due to a dependency, the backlog slows recovery after a burst.
- `maximumPoolSize` does not help if an unbounded queue always accepts tasks.

For example: a service can only process 200 tasks/second, while producers send 350 tasks/second for 10 minutes. The queue grows by about 90,000 tasks without backpressure or rejection. If each task retains an average of 20 KiB of data and context, the payloads/task objects alone can hold nearly 1.8 GiB, excluding captured object graphs.

A queue needs a capacity aligned with the memory budget and maximum wait time. For large payloads, consider queuing only IDs/metadata and keeping data in a bounded external store.

## 7. Choosing Core, Max, and Queue by Workload

### 7.1. CPU-Bound Workloads

For tasks that primarily compute with little I/O waiting, the useful worker count is typically close to the actual CPUs allocated to the container/process. You can start with:

```java
int cpu = Runtime.getRuntime().availableProcessors();
int core = Math.max(1, cpu);
int max = core;
```

`availableProcessors()` reflects the processor count visible to the JVM; container CPU quota awareness depends on the JDK, OS, and configuration. Check the actual CPU limit and measure CPU throttling. Setting workers much higher than available CPUs usually increases context switching and contention rather than throughput.

### 7.2. I/O-Bound Workloads

I/O-bound tasks spend significant time waiting on databases, networks, or files. More workers than CPUs may be needed to utilize wait intervals, but the worker count must still fit within connection pool, remote service, memory, and thread stack limits.

A common heuristic for initial estimation is:

\[
N \approx C \times U \times \left(1+\frac{W}{S}\right)
\]

Where:

- `C`: available CPUs.
- `U`: target CPU utilization (0 to 1).
- `W`: average wait time of a task.
- `S`: average CPU service/compute time of a task.

This is only a starting point for experimentation. For asynchronous I/O or workloads with long-tail distributions, a simple formula may not fit. Measure queue wait, task duration, active workers, and downstream latency to adjust.

### 7.3. Choosing Queue Capacity by Wait Time

Queue capacity should not be chosen simply because "there is plenty of RAM left." Start from:

- Maximum wait time acceptable to callers.
- Steady-state processing throughput of the pool.
- Burst size the system must absorb.
- Average and high-percentile bytes retained by each queued task.
- Remaining deadline of a task when dequeued.

If a pool completes around 100 tasks/second and the target queue wait is at most 2 seconds, a queue of a few hundred tasks can be a starting point for testing; the final figure must be based on arrival bursts, service-time distribution, and memory per task. A larger queue does not increase system capacity; it only allows longer waiting.

### 7.4. Coordinating with Other Limits

A pool does not exist in isolation. A worker may hold connection leases, buffers, and request objects. Therefore, concurrency must respect all limits:

\[
N_{safe}=\min(N_{CPU},N_{memory},N_{connections},N_{threads},N_{downstream})
\]

Each value must be expressed in equivalent concurrency units. For instance, if a pool has 32 workers but the database pool only has 12 connections and each task holds a connection for its entire execution, up to 20 tasks may end up waiting for connections. If CPU preparation can finish before borrowing a connection and the connection is returned right after the query, lease duration decreases.

## 8. Rejection Policies and Backpressure

When the pool reaches max and the queue is full, the executor invokes `RejectedExecutionHandler`. This policy is part of the task admission contract and should not be left to chance.

### 8.1. AbortPolicy

`AbortPolicy` throws `RejectedExecutionException`:

```java
new ThreadPoolExecutor.AbortPolicy()
```

This is a clear choice when callers can handle overload by returning HTTP 429/503, retrying with backoff, or recording an error. Callers must decide whether tasks are safe to retry and avoid immediate retries that amplify load.

### 8.2. CallerRunsPolicy

`CallerRunsPolicy` runs the task on the thread calling `execute()` if the executor is not shut down. This slows down the producer and can create natural backpressure.

However, if the caller is an HTTP request thread, an event loop, or a thread handling critical callbacks, running a heavy CPU task inline can spike latency or block the entire event loop. Once the executor is shut down, this policy does not run the task and the task can be silently skipped. Check semantics before using it.

### 8.3. DiscardPolicy

`DiscardPolicy` drops rejected tasks without throwing an exception. It is only suitable for intentionally droppable work such as secondary metrics or best-effort updates. Do not use it for payments, data writes, or work requiring guaranteed execution unless another durable/retry mechanism exists.

### 8.4. DiscardOldestPolicy

`DiscardOldestPolicy` drops the task at the head of the queue and retries submitting the new task. This can fit some "latest state wins" workloads, though the caller of the evicted task may not be notified. It is also unsuitable for business FIFO ordering, non-droppable tasks, or priority queues.

### 8.5. Custom Policies

You can write a custom handler to:

- Increment rejection metrics and emit sampled logs.
- Offload tasks to a bounded durable queue.
- Reject based on tenant quota or deadline.
- Return a retryable error to the caller.
- Route tasks into a separate overload queue if capacity allows.

Do not block indefinitely inside a rejection handler waiting for queue space. The handler usually runs on the submitting thread; blocking there for long periods ties up producer/request threads and can exhaust another pool.

## 9. Bounded Pool Configuration Example for a Service

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

final class ReportWorkerService implements AutoCloseable {
    private final ThreadPoolExecutor executor;

    ReportWorkerService(int core, int max, int queueCapacity) {
        this.executor = new ThreadPoolExecutor(
                core,
                max,
                30,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(queueCapacity),
                new NamedThreadFactory(),
                new ThreadPoolExecutor.AbortPolicy());
    }

    void submit(Runnable task) {
        try {
            executor.execute(task);
        } catch (RejectedExecutionException rejected) {
            // Caller decides whether to return overload, retry with backoff, or persist durably.
            throw rejected;
        }
    }

    @Override
    public void close() {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    System.err.println("Executor did not terminate completely");
                }
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

`NamedThreadFactory` is the factory defined in the earlier example. The service owns the executor and closes it in `close()`. Callers of `submit()` must handle rejection according to business semantics. In real applications, record metrics, propagate deadlines/cancellation, handle tasks holding resources, and ensure shutdown follows dependency order.

## 10. Keep-Alive and Worker Lifecycle

### 10.1. KeepAliveTime

`keepAliveTime` is how long non-core workers can remain idle before terminating. By default, core workers do not time out; non-core workers shrink as load drops.

```java
executor.setKeepAliveTime(45, TimeUnit.SECONDS);
executor.allowCoreThreadTimeOut(true);
```

`allowCoreThreadTimeOut(true)` allows core workers to time out when idle as well; `keepAliveTime` must be greater than zero. This reduces thread count at low load, though it can add thread-creation overhead when traffic returns. For latency-sensitive workloads, keep core workers alive or prestart them to avoid cold starts.

### 10.2. Prestarting Core Workers

```java
executor.prestartAllCoreThreads();
```

Prestarting is useful when workers should be ready before traffic arrives. It allocates thread resources upfront, so include it in startup memory and container PID budgets.

### 10.3. ThreadFactory and Thread Naming

Prefixing thread names by service/pool makes thread dumps and profilers easier to read. `ThreadFactory` is also the place to set daemon status, priority, and uncaught exception handlers where appropriate. Do not lower priority or mark threads daemon just to hide lifecycle bugs; the executor owner must still shut down explicitly.

## 11. Proper Shutdown

An executor is a resource scoped to a component or service lifecycle. Do not create a new pool per request and abandon old ones, and do not allow individual requests to shut down a shared pool.

Key APIs:

- `shutdown()`: stops accepting new tasks and continues processing already-accepted tasks.
- `shutdownNow()`: attempts to stop running tasks via interrupt and returns waiting tasks that never started; it does not guarantee forced termination of running tasks.
- `awaitTermination(timeout, unit)`: waits for the executor to terminate within a deadline.

Tasks must cooperate with interrupts:

```java
void process(RunnableContext context) {
    while (!context.isComplete()) {
        if (Thread.currentThread().isInterrupted()) {
            cleanupTaskResources();
            return;
        }
        processNextChunk();
    }
}
```

This snippet illustrates checking for interruption at chunk boundaries. If a task blocks in I/O, enforce timeouts or use interruptible/closable APIs. Do not swallow `InterruptedException`; typically restore the interrupt flag or exit according to the task contract.

A typical shutdown sequence:

1. Stop admitting new requests/tasks at the service layer.
2. Call `shutdown()` on the executor.
3. Wait for running tasks and the queue to drain within a deadline.
4. On timeout, call `shutdownNow()` and ask tasks to stop cooperatively.
5. Handle unstarted tasks returned from `shutdownNow()` according to a retry or durable queue policy.
6. Close dependencies needed by workers only after workers have terminated or been cancelled per policy.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Unbounded queue | Backlog, heap retention, and latency grow | Use a bounded queue and rejection policy |
| Very large max | Spawns too many platform threads | Size based on CPU, memory, and downstream budgets |
| Assuming max is used before queue | Pool does not scale as expected | Understand core → queue → max order |
| Using default `LinkedBlockingQueue()` | Effectively unbounded queue; max has little effect | Pass an explicit capacity |
| Queue capacity too large | Tasks expire while waiting, retaining payloads long | Size by wait budget and bytes/task |
| `CallerRunsPolicy` on event loop | Blocks event loop with heavy tasks | Reject/defer or choose an appropriate pool |
| Discarding critical tasks | Silent loss of work | Abort or use a durable queue/retry |
| Creating executor per request | Thread leaks and repeated creation/destruction cost | Scope pool to service/component lifecycle |
| Shutting down shared pool from a request | Other requests get rejected | Only high-level owner shuts down |
| Task holding connection while queued | Connection pool exhaustion | Acquire dependencies close to point of use |
| Nested tasks waiting on `Future` in same pool | Thread starvation/deadlock | Avoid blocking nested submits or separate execution models |
| Swallowing interrupts | Prolonged or incomplete shutdown | Check interrupts and clean up cooperatively |
| Un-cleared `ThreadLocal` | Long-lived retention of request contexts/classloaders on workers | Clear context in `finally` after every task |

## 13. Measuring and Tuning the Pool

`ThreadPoolExecutor` exposes useful getters:

- `getPoolSize()`: current number of workers.
- `getActiveCount()`: approximate number of workers actively executing tasks.
- `getLargestPoolSize()`: largest number of workers ever reached.
- `getTaskCount()` and `getCompletedTaskCount()`: approximate scheduled and completed task counts.
- `getQueue().size()` and `remainingCapacity()`: queue depth and remaining capacity.

These getters are primarily for observability and can change concurrently; do not use them for synchronization or admission control in place of executor APIs.

Application-level metrics to add:

| Metric | Meaning |
|---|---|
| Queue wait time | Time from submission until a worker starts the task |
| Task execution time | Time a worker spends executing the task |
| Rejection count | Number of tasks not accepted |
| Queue depth and oldest task age | Backlog level and age of the longest-waiting task |
| Active/max workers | Worker utilization and how often max is hit |
| Completed/failed/cancelled | Task outcomes |
| Per-tenant in-flight | Concurrency per tenant if partitioned |
| CPU usage/throttling | Whether the pool exceeds CPU budget or is quota-throttled |
| Connection acquisition wait | Whether workers wait on database/HTTP pools |

### 13.1. Data-Driven Tuning

1. Start with conservative core/max and queue capacity.
2. Run representative load across multiple arrival rates.
3. Monitor queue wait, task duration, active workers, rejections, and p95/p99.
4. If few workers are active while the queue grows, look for bottlenecks such as locks, dependencies, or another pool.
5. If workers frequently hit max and the queue fills, verify whether CPU/downstream still has capacity before raising max.
6. If queue wait exceeds deadlines, shrink the queue or add real capacity; do not simply increase queue size.
7. If CPU throttling is high, adding workers usually worsens things; reduce concurrency or adjust CPU budget.
8. If memory grows with queue depth, reduce queue capacity or reduce bytes/task.
9. Test shutdown, cancellation, and rejection paths before shipping the configuration to production.

## 14. Nested Tasks and Thread Pool Starvation

A subtle bug occurs when tasks holding workers submit child tasks to the same pool and block on `Future.get()`. If all workers do this, child tasks sit in the queue with no free worker left to run them.

Conceptual example with a two-worker fixed pool:

```java
ExecutorService pool = java.util.concurrent.Executors.newFixedThreadPool(2);

Callable<Integer> parent = () -> {
    Future<Integer> child = pool.submit(() -> 42);
    return child.get(); // Can starve if both workers run parents.
};

Future<Integer> first = pool.submit(parent);
Future<Integer> second = pool.submit(parent);
int firstResult = first.get();
int secondResult = second.get();
```

If two parents occupy both workers and each parent waits for its child, neither child can start. The two `get()` calls on the caller do not free the workers held by the parents either. This is a thread-starvation deadlock. The fix is to avoid blocking nested submissions on the same pool, use asynchronous composition, separate pools by work type, or use an appropriate fork/join design.

Do not arbitrarily raise `maximumPoolSize` to mask starvation. If the queue is unbounded, the pool still will not scale beyond core under normal behavior; and even with a bounded queue, adding workers does not guarantee resolving dependency cycles.

## 15. Thread Pools and Virtual Threads

Platform thread pools bound the number of OS worker threads and fit CPU-bound workloads or blocking tasks with bounded concurrency. Virtual threads enable creating many lighter task threads for I/O-bound workloads, but they do not replace admission control.

An executor creating a virtual thread per task can allow a very high number of concurrent tasks. If each task holds a connection, direct buffer, or request payload, or calls a bounded downstream service, the system can still exhaust those resources. Use semaphores, bounded queues, rate limits, or bulkheads to bound concurrency toward dependencies.

Do not use a fixed platform thread pool just to "pool virtual threads"; virtual threads are typically created per task and the JVM manages scheduling them onto carrier threads. Choose the execution model according to the workload and the resources held by tasks.

## 16. ThreadPoolExecutor Configuration Checklist

Before putting a pool into production, verify:

1. Is the workload CPU-bound, I/O-bound, or mixed?
2. Does `corePoolSize` match CPU quotas and latency targets?
3. Does `maximumPoolSize` bound thread stacks, native memory, and downstream concurrency?
4. What type is the queue, is it bounded or unbounded, and what is its capacity?
5. Does the queue retain large payloads or request contexts for long periods?
6. Is the core → queue → max order and full-queue behavior understood?
7. Does the rejection policy fit task semantics and provide backpressure?
8. Do `keepAliveTime` and `allowCoreThreadTimeOut` fit burst/cold-start needs?
9. Does `ThreadFactory` use observable names and appropriate settings?
10. Is the pool created once per component lifecycle and shut down by the right owner?
11. Do tasks have timeouts, cancellation, and interrupt handling?
12. Can tasks submit nested work and block waiting on the same pool?
13. Are `ThreadLocal`/MDC/contexts cleared after every task?
14. Are queue wait, execution time, active workers, rejections, and oldest task age instrumented?
15. Has the pool been load-tested with bursts, slow downstreams, full queues, and shutdown?

## Conclusion

`ThreadPoolExecutor` admits tasks in order: create workers up to `corePoolSize`, then prefer queuing, expand workers up to `maximumPoolSize` only when the queue cannot accept the task, and finally invoke the rejection handler. Therefore, the queue dictates when the pool grows workers; an unbounded queue usually keeps max size ineffective and can retain an unbounded backlog.

Choose a bounded queue, core/max sizes aligned with CPU and workload type, keep-alive matched to bursts, a rejection policy with backpressure, and shutdown tied to owner lifecycle. Monitor queue wait, task duration, rejections, CPU, memory, and downstream pools to tune. A solid configuration bounds both workers and waiting work while keeping tasks within deadlines and runtime resource budgets.
