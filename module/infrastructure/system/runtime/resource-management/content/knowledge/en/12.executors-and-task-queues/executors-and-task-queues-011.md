# ForkJoinPool, Parallel Streams, and Contention on the Common Pool

Java provides `ForkJoinPool` to execute tasks that can be split into independent subtasks and combined back into a result. The pool uses work-stealing: each worker processes tasks in its own queue and can steal tasks from other workers when idle. This model fits many CPU-bound workloads such as array processing, numerical computation, data transformation, and decomposable reductions.

In typical Java applications, `parallelStream()` and many asynchronous `CompletableFuture` APIs use `ForkJoinPool.commonPool()` whenever no explicit executor is supplied. The common pool is a JVM-wide shared resource. A long-running parallel stream pipeline, a blocking `CompletableFuture` callback, or another library task can compete for workers and CPU with everything else.

Understanding `ForkJoinPool` is therefore not just about picking a worker count. You need to know whether tasks genuinely decompose well, whether they block, which components share the common pool, and when to isolate workloads onto dedicated executors. This lesson belongs to **RUNTIME_RESOURCE_MANAGEMENT**, focusing on thread budgets, CPU, queues, timeouts, and load limits so one task group never stalls the entire runtime.

## 1. How Does ForkJoinPool Work?

`ForkJoinPool` is an `ExecutorService` optimized for tasks decomposable in fork/join style. Instead of a single central queue from which every worker pulls, the pool maintains per-worker work queues and lets idle workers steal work from others.

Basic model:

1. A large task is split into smaller subtasks (`fork`).
2. A worker executes part of the work and can push subtasks onto its queue.
3. Another idle worker can steal a task to keep processing.
4. Subtask results are combined (`join`) into the final result.

Work-stealing balances load when branch execution times vary. Workers do not contend on a single central queue; they can pick up work from other workers.

### 1.1. Which Workloads Fit?

`ForkJoinPool` usually fits when:

- Work is primarily CPU-bound.
- Tasks split cleanly into independent pieces.
- Splitting and joining overhead is smaller than the speedup from parallelism.
- Branches are reasonably balanced or recursively subdivisible.
- Tasks do not tie up workers for long periods waiting on I/O or external dependencies.

Examples: summing a large array, transforming image tiles, partition-based data processing, statistical computation, or reductions over sufficiently large datasets.

### 1.2. Unsuitable for Prolonged Blocking Work

`ForkJoinPool` is designed to keep workers busy executing tasks that split or complete rapidly. If a worker blocks long in HTTP calls, JDBC, socket reads, `Thread.sleep()`, or waiting on a semaphore, that worker stops processing other tasks.

If many workers block simultaneously, remaining tasks wait even while the CPU sits idle. That is a form of starvation from a lack of usable workers. For prolonged blocking I/O, use a dedicated properly bounded executor, async APIs, or virtual threads depending on the architecture.

## 2. Work-Stealing and Task Decomposition

A `ForkJoinPool` worker typically pops its own tasks in an order matching its queue mode, while other workers steal from the opposite end of the queue. Exact ordering depends on pool mode and implementation; applications should rely on API contracts rather than assuming execution order.

The key requirement is choosing a good task granularity:

- Tasks too large keep one worker busy long while other workers sit idle.
- Tasks too small add excessive task creation, queuing, stealing, and joining overhead.
- Unbalanced splits leave one worker overloaded while others finish early.
- Overly deep recursion creates too many tasks and pressures heap/queues.

### 2.1. RecursiveTask Example

The following example sums a slice of an array. Below the threshold it runs sequentially; above it, it splits into two branches:

~~~java
import java.util.concurrent.RecursiveTask;

final class SumTask extends RecursiveTask<Long> {
    private static final int THRESHOLD = 10_000;

    private final long[] values;
    private final int start;
    private final int end;

    SumTask(long[] values, int start, int end) {
        this.values = values;
        this.start = start;
        this.end = end;
    }

    @Override
    protected Long compute() {
        int length = end - start;
        if (length <= THRESHOLD) {
            long sum = 0;
            for (int i = start; i < end; i++) {
                sum += values[i];
            }
            return sum;
        }

        int middle = start + length / 2;
        SumTask left = new SumTask(values, start, middle);
        SumTask right = new SumTask(values, middle, end);

        right.fork();
        long leftResult = left.compute();
        long rightResult = right.join();
        return leftResult + rightResult;
    }
}
~~~

The standard pattern is to fork one branch, compute the other inline on the current worker, and then join the forked result. Forking both branches is unnecessary; computing one inline cuts queue operations.

`THRESHOLD` must be calibrated by benchmarking representative data. Too small a threshold increases overhead; too large a threshold hurts load balancing. When per-element cost varies significantly, split by estimated cost rather than element count alone.

### 2.2. Running Tasks on a Dedicated Pool

You can create a dedicated `ForkJoinPool` for CPU-bound workloads that require isolation:

~~~java
import java.util.concurrent.ForkJoinPool;

int parallelism = Math.max(
        1, Runtime.getRuntime().availableProcessors() - 1);

ForkJoinPool pool = new ForkJoinPool(parallelism);
try {
    long result = pool.invoke(new SumTask(values, 0, values.length));
    System.out.println(result);
} finally {
    pool.shutdown();
}
~~~

A dedicated pool controls parallelism and lifecycle for that task group. `shutdown()` stops admitting new tasks and allows submitted tasks to finish; in production, await termination with a timeout and handle uncompleted/cancelled tasks if shutdown does not finish in time.

Never create a new `ForkJoinPool` per request. Pools are component-scoped shared resources; create once at the appropriate lifecycle point, reuse, and close when the component stops.

## 3. Parallelism Is Not a JVM-Wide Thread Cap

`ForkJoinPool` parallelism is the target number of concurrently active compute workers. It is not a cap on total threads across the JVM, nor even a hard ceiling on auxiliary threads inside the pool.

An application may simultaneously run:

- Common pool workers.
- Custom `ForkJoinPool` workers.
- `ThreadPoolExecutor` workers.
- HTTP server, database driver, scheduler, and messaging client threads.
- JVM background, GC, JIT, telemetry, and agent threads.

Raising common pool parallelism can therefore escalate CPU contention and native thread pressure, especially when the application already runs several other pools.

In common OpenJDK/HotSpot implementations, the default common pool parallelism is typically around `max(1, availableProcessors() - 1)`. The actual value depends on JDK, JVM flags, and container environment; inspect `ForkJoinPool.commonPool().getParallelism()` instead of inferring it from host core counts.

If the JVM does not accurately detect a container's CPU quota, `availableProcessors()` may not reflect the CPUs the container is actually permitted to consume. Verify container-aware JDK behavior and cross-check CPU throttling.

## 4. The Common Pool Is a JVM-Wide Shared Resource

`ForkJoinPool.commonPool()` returns the process-wide shared pool. It is the default pool used by many JDK APIs for async operations when no explicit executor is passed.

Common sources contending on the common pool:

- `parallelStream()` and parallel Stream pipelines.
- `CompletableFuture.supplyAsync()`, `runAsync()`, and async stages without an explicit executor, where the common pool applies.
- Library or application tasks submitted directly to the common pool.
- Certain internal JDK operations depending on API and version.

Consequently, two seemingly unrelated components can share workers. For instance, a CPU-bound parallel stream report can occupy most workers just when other `CompletableFuture` callbacks need to run.

### 4.1. The Common Pool Does Not Belong to Any Single Component Lifecycle

The common pool is created by the JVM and shared across the process. No single component owns it and none should call `shutdown` on it. When you need a pool with an explicit lifecycle, instantiate a dedicated `ForkJoinPool` or `ExecutorService` and manage its shutdown explicitly.

The common pool offers no API for one component to reserve an exclusive slice of workers. Adjusting its parallelism affects the shared pool globally, impacting all libraries and components in the same JVM.

### 4.2. Configuring the Common Pool

Certain HotSpot/OpenJDK system properties can be set at JVM startup, such as:

~~~bash
-Djava.util.concurrent.ForkJoinPool.common.parallelism=4
~~~

Related properties may include thread factory, exception handler, and maximum spare workers. Common property names:

- `java.util.concurrent.ForkJoinPool.common.parallelism`
- `java.util.concurrent.ForkJoinPool.common.threadFactory`
- `java.util.concurrent.ForkJoinPool.common.exceptionHandler`
- `java.util.concurrent.ForkJoinPool.common.maximumSpares`

Properties must be set before the common pool is first initialized. Verify valid values and exact behavior on your target JDK. Do not tune parallelism just to speed up one isolated benchmark; measure impact across all workloads in the process.

## 5. How Do Parallel Streams Use the Common Pool?

Parallel streams split a Stream pipeline into chunks and process them concurrently. On standard OpenJDK builds, parallel stream pipelines typically use the common `ForkJoinPool`. Because the Stream API provides no standard executor parameter per pipeline, avoid relying on implementation tricks to force a custom pool.

Example:

~~~java
long total = values.parallelStream()
        .mapToLong(this::expensiveCpuCalculation)
        .sum();
~~~

This fits best when:

- The dataset is large enough to amortize task-splitting overhead.
- Element transformations are independent.
- Operations are primarily CPU-bound without long blocking.
- Reductions are associative and do not rely on strict ordering unless required.
- The data source splits efficiently.

### 5.1. Avoid Side Effects on Shared State

Never mutate an unsynchronized shared collection across parallel workers:

~~~java
List<Result> results = new ArrayList<>();
values.parallelStream().forEach(value -> {
    results.add(transform(value)); // Not thread-safe.
});
~~~

Use an appropriate reduction or collector:

~~~java
List<Result> results = values.parallelStream()
        .map(this::transform)
        .toList();
~~~

`toList()` requires a JDK supporting that API (JDK 16+). On older JDKs, use an appropriate collector such as `collect(Collectors.toList())`. Ordering and mutability guarantees depend on the chosen API/collector.

Do not wrap the `add` call in `synchronized` just to make the buggy version work; that serializes critical sections and destroys parallel speedup.

### 5.2. Not Every Pipeline Should Be Parallel

Parallel streams carry splitting, task creation, coordination, and merging overhead. For small datasets or trivial transforms, a sequential stream is often faster.

Watch out when:

- The source splits poorly or has a weak `Spliterator`.
- Each element performs network or database I/O.
- Transformations use locks or shared mutable state.
- Output ordering is strict and forces heavy buffering.
- The dataset is too small to offset overhead.
- Multiple parallel pipelines run concurrently and contend on the same common pool.

Benchmark on representative data and measure throughput, latency, CPU, allocations, queue metrics, and pool stats. Never conclude from a single local dev run.

## 6. CompletableFuture and the Common Pool

`CompletableFuture` async methods that omit an executor normally use the common pool. Example:

~~~java
CompletableFuture<Result> future =
        CompletableFuture.supplyAsync(() -> calculate());
~~~

Omitting an executor puts this work in contention with parallel streams and other common pool users. For blocking tasks or workloads needing dedicated quotas, always pass an explicit executor.

Per the `CompletableFuture` API contract, if the common pool does not support a parallelism of at least 2, async methods without an explicit executor may spawn a new thread per task instead of using the common pool. Lowering common parallelism too aggressively is therefore not a safe way to curb threads; verify target JDK behavior and always pass an explicit executor for controlled workloads.

~~~java
ExecutorService ioExecutor = Executors.newFixedThreadPool(16);

CompletableFuture<Response> response =
        CompletableFuture.supplyAsync(
                () -> httpClientCall(),
                ioExecutor
        );
~~~

In production, avoid default `newFixedThreadPool()` when backlog must be bounded, because its factory queue is unbounded. Build a `ThreadPoolExecutor` with a bounded queue, timeouts, and an explicit rejection policy. The snippet above highlights passing an executor; add lifecycle management and load bounds in real systems.

Stages without the `Async` suffix may run on whichever thread completed the prior stage or on the registering thread depending on timing. Never assume every `CompletableFuture` callback runs on the common pool. Clearly distinguish async stages with executors from synchronous continuation stages.

## 7. Common Pool Contention and Starvation

Common pool contention happens when multiple workloads compete for workers or CPU. Starvation happens when workers remain stuck in waiting or blocking operations, leaving no workers available for other tasks.

A classic failure scenario:

1. Requests invoke `CompletableFuture.supplyAsync()` to call an external service.
2. Those tasks block waiting on responses.
3. Meanwhile, a report triggers `parallelStream()` for CPU work.
4. Most common pool workers are blocked; the report and other callbacks stall.
5. Latency spikes even though CPU utilization sits well below 100%, because workers are tied up on I/O.

If CPU is near 100% with many `RUNNABLE` workers, suspect CPU contention. If CPU is low while workers wait on sockets, locks, or `Future.get()`, investigate blocking and starvation.

### 7.1. Do Not Block Workers on External Dependencies

Avoid long HTTP calls, JDBC queries, or semaphore waits inside common pool tasks. Move I/O to a dedicated executor or true async APIs. Once I/O completes, hand off only CPU-bound computation to a compute pool.

Never use `parallelStream()` to fire batches of database queries. Doing so clogs the common pool while opening bursts of connections or contending on the connection pool. Limit concurrency at the query/client layer and batch work cleanly.

### 7.2. ManagedBlocker

When a `ForkJoinTask` must perform a blocking operation, `ForkJoinPool.ManagedBlocker` signals the pool that a worker is about to block so the pool can consider spawning a compensation worker.

Illustrative example with `BlockingQueue.take()`:

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ForkJoinPool;

final class QueueTake<T> implements ForkJoinPool.ManagedBlocker {
    private final BlockingQueue<T> queue;
    private T value;

    QueueTake(BlockingQueue<T> queue) {
        this.queue = queue;
    }

    @Override
    public boolean isReleasable() {
        if (value != null) {
            return true;
        }
        value = queue.poll();
        return value != null;
    }

    @Override
    public boolean block() throws InterruptedException {
        if (value == null) {
            value = queue.take();
        }
        return true;
    }

    T value() {
        return value;
    }
}

static <T> T takeWithManagedBlock(BlockingQueue<T> queue)
        throws InterruptedException {
    QueueTake<T> blocker = new QueueTake<>(queue);
    ForkJoinPool.managedBlock(blocker);
    return blocker.value();
}
~~~

`ManagedBlocker` merely notifies `ForkJoinPool` of an upcoming wait so it can attempt worker compensation per internal policy. It does not speed up I/O, does not allow infinite compensation workers, and does not replace timeouts or cancellation. If blocking dominates the workload, choose an appropriate executor or concurrency model from the start.

## 8. How to Isolate Workloads

Classify work before assigning pools:

| Work Type | Suitable Executor | Rationale |
|---|---|---|
| Decomposable CPU-bound computation | `ForkJoinPool` | Work-stealing balances subtasks |
| Simple parallel streams | Common pool per standard implementation | Convenient, though shares JVM-wide capacity |
| Blocking HTTP / JDBC | Dedicated bounded I/O executor or virtual threads with admission control | Keeps common pool workers free during waits |
| Background tasks with dedicated queues/SLAs | Bounded `ThreadPoolExecutor` | Controls workers, queues, and rejections |
| Periodic tasks | Component-shared `ScheduledExecutorService` | Clear lifecycle and worker count |
| CPU work needing isolation from common pool | Dedicated `ForkJoinPool` | Independent parallelism and lifecycle |

An application can maintain several executors, provided each pool has a clear owner, purpose, max workers, queue capacity, timeouts, rejection policy, and metrics. Creating too many tiny pools fragments capacity and inflates threads and native memory.

### 8.1. Separating CPU and I/O

A pipeline can be split into two stages:

1. An I/O executor fetches data from HTTP/databases under connection caps and timeouts.
2. A CPU executor processes fetched data using `ForkJoinPool` or a CPU-bound pool.

Do not hold connections or open response bodies while sitting in a long CPU queue if you can stream/batch reads and release resources early. When passing data between executors, bound queues by both item count and total bytes so bottlenecks do not simply migrate from threads to heap.

## 9. Common Pool and Nested Parallelism

Nested parallelism happens when a parallel stream or `ForkJoinTask` launches another parallel pipeline inside itself. It does not always multiply thread counts by both parallelisms because tasks may share the pool, yet it can spawn excessive tiny tasks, increase overhead, and make latency unpredictable.

Pattern to avoid:

~~~java
orders.parallelStream()
        .forEach(order ->
                order.getLines().parallelStream()
                        .forEach(this::calculateLine));
~~~

Every order creates another parallel pipeline for its lines. This can generate massive numbers of tiny tasks contending on the common pool. Instead, parallelize at one primary level or use explicit task decomposition with clear thresholds.

If one level varies widely in element count, split by estimated cost rather than blindly nesting parallel streams.

## 10. Exceptions, Cancellation, and Task Results

Tasks in `ForkJoinPool` can finish normally, be cancelled, or terminate with an exception. With `ForkJoinTask.join()`, child exceptions are propagated to callers as runtime exceptions or errors matching the failure type.

When designing tasks:

- Never swallow exceptions and return dummy defaults when callers must detect failures.
- Enforce caller-side timeouts if tasks can wait on dependencies.
- Cancel tasks when results are no longer needed, ensuring tasks check status or interrupts per contract.
- Never assume `cancel` stops blocking native calls or I/O.
- Close resources in `finally` or `try-with-resources` whether tasks succeed, fail, or cancel.

A cancelled task still holding a socket, connection, or buffer keeps consuming resources. Coordinate cancellation with internal resource lifecycles.

## 11. Monitoring ForkJoinPool

`ForkJoinPool` exposes useful approximate statistics:

| API | Meaning |
|---|---|
| `getParallelism()` | Target parallelism of the pool |
| `getPoolSize()` | Current worker thread count |
| `getActiveThreadCount()` | Estimated active workers |
| `getRunningThreadCount()` | Estimated workers not blocked in join or managed sync |
| `getQueuedTaskCount()` | Estimated tasks queued in worker queues |
| `getQueuedSubmissionCount()` | Estimated waiting external submissions |
| `getStealCount()` | Estimated total stolen tasks |
| `isQuiescent()` | Whether the pool currently appears idle |

These APIs return estimates that can change concurrently as you sample them. Never treat a single reading as exact proof of queue size or busy worker count.

Example:

~~~java
import java.util.concurrent.ForkJoinPool;

static void printPoolStats(ForkJoinPool pool) {
    System.out.printf(
            "parallelism=%d poolSize=%d active=%d running=%d " +
            "queuedTasks=%d queuedSubmissions=%d steals=%d quiescent=%s%n",
            pool.getParallelism(),
            pool.getPoolSize(),
            pool.getActiveThreadCount(),
            pool.getRunningThreadCount(),
            pool.getQueuedTaskCount(),
            pool.getQueuedSubmissionCount(),
            pool.getStealCount(),
            pool.isQuiescent()
    );
}
~~~

For the common pool:

~~~java
ForkJoinPool common = ForkJoinPool.commonPool();
printPoolStats(common);
~~~

### 11.1. Reading Metric Trends

Common interpretations:

- Rising queued submissions: external producers submit faster than the pool drains.
- High queued tasks with low active workers: workers may be blocked or pool lacks capacity.
- High active workers, high CPU, and growing queues: CPU-bound saturation or poor task granularity.
- Rapidly climbing steal count: work-stealing is active; not automatically a problem.
- Pool size exceeding parallelism: spare/compensation workers exist; check for blocking and pool bounds.
- Quiescent pool while application is slow: tasks are likely waiting in another executor, I/O, or dependency.

Always correlate pool metrics with CPU usage, CPU throttling, thread dumps, request latency, other executor queues, and connection pools.

## 12. Diagnosing with Thread Dumps and JFR

Thread dumps reveal where `ForkJoinPool` workers are spending time:

~~~bash
jcmd <pid> Thread.print -l
~~~

Worker names typically carry prefixes like `ForkJoinPool.commonPool-worker-` or custom pool names. Look for recurring stacks:

- `ForkJoinTask`/`ForkJoinPool` and `join()` indicate workers processing or awaiting subtasks.
- `CompletableFuture` and `Signaller` indicate waiting on completion.
- Socket/JDBC clients point to blocking I/O.
- `LockSupport.park()` can indicate idle workers waiting for work, synchronizers, or locks.
- Repeated application methods in `RUNNABLE` indicate CPU hotspots.

JFR adds CPU sampling, thread parking, monitor waits, socket I/O, and execution profiles depending on recording settings. Align timestamps with pool metrics.

Do not conclude a pool is stalled merely because many workers are `WAITING`; idle workers normally park waiting for tasks. Inspect queues, active/running counts, and stack traces together.

## 13. Tuning Parallelism and the Common Pool

Before tuning, diagnose the bottleneck:

| Symptom | Likely Cause | Action |
|---|---|---|
| CPU 100%, many `RUNNABLE` workers | CPU-bound saturation | Optimize algorithms/granularity; cap parallelism |
| Low CPU, workers blocked on I/O | Blocking occupying workers | Move to I/O executor or async/virtual threads |
| Queue growing, active near parallelism | Pool under-provisioned for demand | Measure task duration, check CPU quota and workload mix |
| Common pool shared by many components | Cross-application contention | Isolate SLA-sensitive workloads onto dedicated executors |
| High steals, low throughput | Tiny tasks, high overhead, or imbalance | Raise splitting threshold, optimize source/splitting |
| Workers awaiting peer `Future`s/locks | Starvation/dependency cycle | Redesign dependencies, avoid blocking joins in same pool |
| Pool size/spares rising under I/O load | Blocking/compensation | Check `ManagedBlocker`, timeouts, and blocking sources |

Never increase `common.parallelism` to cure blocking tasks. Adding workers spawns more threads without fixing slow dependencies—and can worsen CPU contention, native memory, and pressure on databases/HTTP services.

When the common pool is shared across workloads with differing SLAs, the durable fix is separating workloads and passing explicit executors to supporting APIs rather than trying to tune one global pool for every component in the process.

## 14. Bounding Load and Queues Around ForkJoinPool

`ForkJoinPool` excels at executing decomposable tasks, but should not serve as an unbounded admission queue for an entire application. When producers submit faster than the pool processes, waiting tasks and retained objects accumulate.

Control strategies:

- Cap concurrent heavy CPU requests/tasks.
- Use a semaphore to bound concurrent compute batches.
- Place a bounded queue at the intake layer before submitting to the pool.
- Reject or delay producers when capacity is exhausted.
- Cap input sizes and generated subtask counts.
- Process in chunks rather than creating one task per element.

A semaphore can cap large jobs:

~~~java
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

Semaphore permits = new Semaphore(4);

void submitLargeJob(Runnable job, Executor executor)
        throws InterruptedException {
    if (!permits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
        throw new RejectedExecutionException("Capacity exhausted");
    }
    AtomicBoolean released = new AtomicBoolean();
    Runnable guardedJob = () -> {
        try {
            job.run();
        } finally {
            if (released.compareAndSet(false, true)) {
                permits.release();
            }
        }
    };
    try {
        executor.execute(guardedJob);
    } catch (RuntimeException rejected) {
        if (released.compareAndSet(false, true)) {
            permits.release();
        }
        throw rejected;
    }
}
~~~

This example caps concurrent running or waiting jobs via permits. The atomic flag guarantees each permit is released once even if the executor runs the task inline and it throws. It assumes the executor rejects with an exception (such as `ThreadPoolExecutor` with `AbortPolicy`); if a policy drops tasks silently, a notification hook is needed to release the permit. Production systems must also align interrupts, shutdown, and timeouts with contracts. If the executor has its own queue, size the semaphore so active + queued jobs fit within budget.

## 15. Common Design Mistakes

1. **Using the common pool for everything:** unrelated workloads compete for workers and CPU.
2. **Running blocking I/O in parallel streams:** ties up common pool workers waiting on dependencies.
3. **Raising parallelism to fix blocking:** spawns more threads without removing the bottleneck.
4. **Creating a `ForkJoinPool` per request:** inflates threads and native memory while forfeiting reuse.
5. **Treating parallelism as a JVM-wide thread limit:** ignores other pools, framework threads, and compensation workers.
6. **Using parallel streams on small datasets:** overhead outweighs speedup.
7. **Splitting tasks too small:** creates excessive queue ops, steals, and joins.
8. **Splitting tasks too large:** unbalances workers and leaves one branch dragging.
9. **Using shared mutable state in parallel streams:** introduces races or forces heavy locking.
10. **Nesting parallel streams deeply:** multiplies task overhead and makes latency erratic.
11. **Treating the common pool as a bounded queue:** backlogs drive heap growth.
12. **Ignoring pool metrics:** cannot distinguish CPU saturation from blocked workers.
13. **Shutting down custom pools prematurely:** active tasks get interrupted or fail to finish.
14. **Omitting timeouts/cancellation:** tasks hold workers and resources longer than needed.

## 16. Procedure for Selecting and Operating ForkJoinPool

1. **Classify workloads:** CPU-bound, blocking I/O, scheduled, event-driven, or batch.
2. **Measure CPU budget:** determine container CPU quotas and concurrent pools.
3. **Check decomposability:** measure task sizes, split cost, imbalance, and join duration.
4. **Select pool:** common pool for simple parallel work when sharing capacity is acceptable; dedicated pool for isolation; separate I/O executor for blocking work.
5. **Set parallelism:** base on CPU quotas, benchmarks, and latency targets; never blindly match host core counts.
6. **Bound admission:** bounded queues/semaphores/rate limits at the intake layer.
7. **Manage lifecycle:** custom pools need owners, shutdown, and timeouts; never shut down the common pool.
8. **Monitor metrics:** parallelism, pool size, active/running, queues, steals, CPU, thread dumps, and request latency.
9. **Test under contention:** run parallel streams, `CompletableFuture`s, and background workloads together to observe common pool contention.
10. **Verify changes:** measure throughput, p95/p99 latency, CPU throttling, thread count, queues, and heap after every adjustment.

Whenever upgrading JDKs or changing container CPU limits, re-verify default parallelism and container-aware behavior. Never assume the common pool gets the same worker count across environments.

## 17. Common Pool Contention Diagnosis Checklist

- Identified every workload using `ForkJoinPool.commonPool()`.
- Distinguished `parallelStream()` from `CompletableFuture` async calls with explicit executors.
- Checked common pool parallelism and pool metrics.
- Captured thread dumps/JFR during latency spikes.
- Distinguished CPU-bound `RUNNABLE` workers from workers blocked on I/O, locks, or `Future`s.
- Checked container CPU quotas and throttling.
- Checked task granularity, splitting, and nested parallelism.
- Verified queues/backlogs and admission bounds.
- Offloaded blocking workloads to suitable executors where needed.
- Verified timeouts, cancellation, and resource cleanup.
- Tested mixed workloads to confirm components no longer stall one another.

## 18. Completion Criteria

An application uses `ForkJoinPool` effectively when:

- CPU-bound workloads decompose with sensible thresholds and correct reduction logic.
- Prolonged blocking I/O does not occupy the common pool uncontrollably.
- Workloads with separate SLAs/capacities are isolated onto appropriate executors.
- Parallelism matches actual container CPU budgets.
- The common pool is respected as a JVM-wide shared resource and never shut down by components.
- Parallel streams do not rely on implementation tricks to select custom executors.
- Queues and admission are bounded so backlogs cannot grow heap indefinitely.
- Pool metrics, thread dumps/JFR, and CPU metrics exist to diagnose contention.
- Tasks enforce timeouts/cancellation and release resources cleanly per lifecycle.
- Mixed-load tests confirm throughput and latency targets hold while multiple components share the runtime.

`ForkJoinPool` and the common pool enable Java applications to exploit parallelism efficiently for decomposable workloads, yet effectiveness depends on proper task classification and isolation. When the common pool is treated as a shared budget, CPU-bound tasks split cleanly, blocking I/O runs on dedicated executors, and admission is bounded, applications avoid having one parallel stream or async callback stall everything else.
