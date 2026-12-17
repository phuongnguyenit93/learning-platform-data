# Parallelism Limits for CPU-Bound Work

CPU-bound work spends most of its time computing: encryption, compression, decompression, image transformation, data analysis, statistical calculations, or algorithmic processing. As concurrent tasks increase, throughput may grow until the CPU approaches full capacity. Beyond that point, adding threads usually only increases CPU contention, context switching, runnable queues, and memory dedicated to threads.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, parallelism limits are how an application controls its CPU and thread budget. The goal is to choose a concurrent CPU-bound task count suited to the number of CPUs the process is actually permitted to use, while bounding queued work so the system keeps latency, memory, and resilience within acceptable bounds.

## 1. Distinguishing Parallelism and Concurrency

Two concepts are often used interchangeably:

- **Concurrency:** multiple tasks coexist and make progress over a period of time. They may take turns on the same CPU.
- **Parallelism:** multiple tasks actually execute at the exact same instant across different CPUs or processing cores.

A system with 4 available CPUs can run at most roughly 4 compute-heavy threads simultaneously without sharing CPU time with other compute-heavy threads. It can still manage hundreds of waiting tasks, but it should not let all of them contend for CPU simultaneously.

CPU-bound work typically exhibits these traits:

- Threads remain runnable for most of the processing duration.
- CPU time accounts for a large share of wall-clock time.
- Adding workers initially increases throughput, followed by diminishing returns.
- Beyond CPU capacity, latency and scheduler wait times climb.
- Tasks may compete for CPU caches, memory bandwidth, and the garbage collector.

I/O-bound work behaves differently: threads frequently wait on network, disk, databases, or external services. More concurrent tasks than CPUs may be needed to hide wait times. Therefore, do not apply the same thread limit to both CPU-bound and I/O-bound work.

A real-world request may include both types. For instance, an API reads data from a database and then computes a report. The I/O stage and the compute stage can be separated into two distinct bounded executors, preventing requests waiting on the database from occupying workers intended for CPU work.

## 2. Determining Actually Available CPUs

The starting point is the CPU count visible to the JVM:

```java
int availableCpus = Runtime.getRuntime().availableProcessors();
```

This value generally reflects the number of logical processors the JVM is permitted to use. In container environments, the result depends on the JVM version and how the runtime detects CPU/cgroup limits. Older configurations or environments can cause the JVM to see host CPUs instead of the container's allocated quota.

Do not assume physical CPUs, physical cores, and logical CPUs are identical. Hyper-threading or SMT can expose multiple logical CPUs on the same physical core. A workload may benefit from those logical CPUs, but the improvement depends on pipeline utilization, caches, and memory bandwidth.

Check three pieces of information:

1. The CPU count detected by the JVM via `availableProcessors()`.
2. The container/orchestrator CPU quota or CPU limit.
3. Actual CPU consumed by the application and time spent throttled under load.

If the JVM misdetects limits, adjust runtime or JVM settings to match the deployment environment. Some JVMs provide options to control the processor count the JVM uses for sizing and ergonomics; verify that option for the running version instead of hardcoding a value divorced from quota.

**Available CPU count is a starting point for choosing parallelism, not proof that every workload achieves peak performance at that exact number.** Synchronization overhead, GC, memory, and other processes sharing the quota can make optimal parallelism lower.

## 3. Estimating CPU Demand from Task Cost

Required CPU cores can be estimated from the incoming task rate and average CPU time per task:

**Required CPU cores ≈ tasks/second × CPU seconds/task**

For example, a service receives 500 tasks per second. Each task consumes an average of 0.004 CPU seconds:

**500 × 0.004 = 2 CPU cores**

If you want to keep target utilization at 70% to leave room for GC, background tasks, and traffic variance:

**Planned vCPUs ≈ 2 / 0.70 ≈ 2.86**

Evaluation can begin on a configuration around 3 vCPUs. This is a capacity estimate for a measured workload, not a rigid allocation rule. If individual tasks vary widely in cost, analyze by task type or CPU time distribution instead of relying on a single average.

Also distinguish CPU time from wall-clock time:

- **CPU time:** the time the CPU actually spends executing the task's code.
- **Wall-clock time:** elapsed time from start to completion, including time waiting on scheduling, locks, I/O, and other resources.

For purely CPU-bound tasks, CPU time and wall-clock time are close when running alone. When multiple tasks contend for CPU, wall-clock time can spike sharply while CPU time for the same calculation stays nearly constant.

## 4. Choosing Initial Parallelism

For purely CPU-bound work, start with a worker count near the available CPU count. Then measure neighboring configurations, such as:

- max(1, P - 1) workers if CPU must be reserved for background tasks or other components.
- P workers to utilize the available CPUs.
- P + 1 workers to test whether the workload benefits from masking brief stalls.
- A higher level in a controlled benchmark to clearly observe the saturation point.

Here P is the effective CPU count the application can use. Do not treat 2P or another fixed multiplier as a default configuration. When tasks are purely CPU-bound, increasing workers past the CPU count typically causes threads to contend for execution time. Some workloads may still benefit from higher counts due to cache misses, GC, or brief waits, but data must prove it.

If the application runs multiple CPU-bound work groups, calculate the total budget. For example, two executors with 8 workers each do not mean the application uses only 8 workers; up to 16 tasks may contend for CPU simultaneously. Set process-wide limits or partition the quota across groups.

If multiple replicas share a single node, limits must be accounted for at the node/container scheduler level. Each replica independently sizing workers to visible CPUs can cause oversubscription if replicas share a host quota or host CPUs.

## 5. Bounding Worker Count and Queue Size

Limiting worker count only bounds currently running tasks. It does not automatically bound waiting tasks.

For instance, `Executors.newFixedThreadPool(n)` creates a pool with a fixed worker count but uses an unbounded queue. When task arrival exceeds processing speed, the queue can grow indefinitely, retaining objects, payloads, and references in the heap. CPU remains maximally busy while latency, memory, and wait times grow without bound.

For services requiring load control, define all of the following:

- **Worker limit:** number of CPU-bound tasks running concurrently.
- **Queue capacity:** number of tasks allowed to wait.
- **Admission policy:** behavior when both workers and queue are full.
- **Deadline/timeout:** maximum time a task remains useful to wait or process.

A queue that is too small may reject work during short traffic bursts. A queue that is too large retains a deep backlog, increases memory usage, and may cause tasks to expire before execution. Queue capacity should be grounded in memory budget and permissible wait time.

Simple queue memory estimate:

**Queue memory ≈ queue size × bytes retained per task**

If each task retains an average payload of 64 KiB and the queue holds 1,000 tasks, queued payloads alone can occupy roughly 62.5 MiB, excluding object headers, wrappers, closures, and other referenced data.

Approximate wait time can be estimated when the queue is FIFO and processing rate is relatively stable:

**Queue wait ≈ tasks ahead / completion rate**

This is only an estimate. If tasks vary greatly in cost, a count-based queue may poorly reflect wait time; consider classifying work or bounding by estimated total cost.

## 6. Using ThreadPoolExecutor with a Bounded Queue

The example below creates a pool dedicated to CPU-bound tasks with a fixed worker count, a bounded queue, and an explicit rejection policy:

```java
int parallelism = Math.max(
        1,
        Runtime.getRuntime().availableProcessors());

int queueCapacity = 200; // Example; choose based on memory and deadline.

ThreadPoolExecutor cpuExecutor = new ThreadPoolExecutor(
        parallelism,
        parallelism,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(queueCapacity),
        Executors.defaultThreadFactory(),
        new ThreadPoolExecutor.AbortPolicy()
);
```

With this configuration:

- At most `parallelism` workers run simultaneously.
- At most `queueCapacity` tasks wait in the queue.
- When the pool is busy and the queue is full, `AbortPolicy` throws `RejectedExecutionException`.
- The caller can translate overload into an appropriate response, retry with backoff, or persist the work for alternative handling.

Example submitting a task:

```java
try {
    Future<Result> future = cpuExecutor.submit(
            () -> calculate(input));
    handleResultLater(future);
} catch (RejectedExecutionException overloaded) {
    recordOverload();
    throw new ServiceOverloadedException(overloaded);
}
```

In this example, `Result`, `calculate`, `handleResultLater`, `recordOverload`, and `ServiceOverloadedException` are application-defined types or functions; Java imports are omitted to focus on pool configuration and rejection handling.

Do not catch `RejectedExecutionException` and silently drop the task if business logic requires processing guarantees. Rejection must surface as an observable result handled at the calling layer.

For an application-scoped pool, instantiate the pool in the service lifecycle layer and close it on service shutdown. Do not create a new executor per request, as that defeats total parallelism limiting.

When shutting down an executor used for batch or application work:

```java
cpuExecutor.shutdown();

if (!cpuExecutor.awaitTermination(30, TimeUnit.SECONDS)) {
    List<Runnable> notStarted = cpuExecutor.shutdownNow();
    recordTasksNotStarted(notStarted);
}
```

Tasks that never started must be handled per business contract: canceled, retried, or persisted. If tasks hold resources such as buffers or files, cleanup must also cover tasks returned during shutdown.

## 7. Choosing an Overload Policy

When both workers and the queue are full, the system must behave deterministically. No single policy fits all workloads.

| Policy | Behavior | When appropriate | Risks to control |
|---|---|---|---|
| Abort/reject | Immediately reject new tasks | Interactive APIs needing explicit overload feedback | Callers must handle rejection errors |
| Caller-runs | Submitting thread executes the task itself | Can apply backpressure to the producer | Request threads may slow down or consume unexpected CPU |
| Blocking admission | Producer waits until space opens | Internal pipelines allowing bounded waiting | May hold threads and propagate stalls |
| Intentional drop | Drop work that is safe to lose | Metrics, refreshes, or replaceable work | Must record drop counts and scope |
| Durable queue | Persist work for later processing | Batch or tasks requiring durability | Must bound backlog, storage capacity, and expiration |

For synchronous APIs, failing fast on overload usually avoids holding requests and resources for extended periods. For internal pipelines, blocking admission can create backpressure but needs timeouts so producers do not wait indefinitely.

`CallerRunsPolicy` can throttle submission rates because the submitting thread must execute the task. However, if the submitting thread is an event loop or a request thread with a tight deadline, this policy can stall many other requests. Know clearly which thread will execute tasks under overload.

Do not use `DiscardPolicy` or `DiscardOldestPolicy` for tasks that must complete unless there is a mechanism to persist, report status, or clean up dropped tasks. When tasks hold resources, dropping a task must be accompanied by releasing resources with proper ownership.

## 8. Choosing the Right Executor for the Work Type

### ThreadPoolExecutor

Appropriate when you need a fixed worker count, a bounded queue, a custom thread factory, and an explicit rejection policy. This is an easily controllable choice for services handling submit/complete CPU-bound tasks.

### ForkJoinPool

Appropriate for work that can be split into many small independent parts and then merged. Fork/join uses work stealing: idle workers can steal tasks from other workers' queues to balance load.

Illustrative divide-and-conquer sum example:

```java
final class SumTask extends RecursiveTask<Long> {
    private final long[] values;
    private final int start;
    private final int end;
    private final int threshold;

    SumTask(long[] values, int start, int end, int threshold) {
        this.values = values;
        this.start = start;
        this.end = end;
        this.threshold = threshold;
    }

    @Override
    protected Long compute() {
        if (end - start <= threshold) {
            long sum = 0;
            for (int i = start; i < end; i++) {
                sum += values[i];
            }
            return sum;
        }

        int middle = (start + end) >>> 1;
        SumTask left = new SumTask(values, start, middle, threshold);
        SumTask right = new SumTask(values, middle, end, threshold);

        left.fork();
        long rightResult = right.compute();
        return left.join() + rightResult;
    }
}

int parallelism = Math.max(
        1,
        Runtime.getRuntime().availableProcessors());

ForkJoinPool pool = new ForkJoinPool(parallelism);
try {
    long total = pool.invoke(
            new SumTask(values, 0, values.length, 10_000));
} finally {
    pool.shutdown();
}
```

The threshold determines when to stop splitting and compute directly. If tasks are too small, task creation, scheduling, and join overhead may exceed computation. If tasks are too large, workers can become imbalanced as one branch holds most of the work. Measure thresholds on representative data.

### Parallel Streams

Parallel streams can be convenient for splittable data transformations, but they normally use the common `ForkJoinPool`. Calling `parallel()` does not create an isolated limit per request. Multiple concurrent requests running parallel streams can contend on the common pool and make total parallelism hard to control.

Avoid parallel streams for tasks with blocking I/O, hard-to-synchronize side effects, or tiny costs without benchmarking. If an application needs explicit per-service CPU limits, use an executor with a dedicated budget and avoid letting unrelated pipelines share a common pool.

### Virtual Threads

Virtual threads help manage large numbers of I/O-waiting tasks at lower cost than platform threads in many cases. They do not increase available CPU count. For CPU-bound tasks, thousands of virtual threads still compete for the same logical CPUs; bound active heavy computations using a limited executor or semaphore.

## 9. Avoid Mixing CPU-Bound and I/O-Bound Work in the Same Pool

Suppose a pool has 8 workers. Some tasks execute CPU-bound calculations while others wait on databases or HTTP. If I/O tasks occupy workers while waiting, CPU work may fail to run even when CPU is idle. Conversely, if CPU tasks occupy all workers, completed I/O tasks may not be handled promptly.

A design that is usually easier to operate separates the two groups:

- **CPU executor:** workers close to effective CPU count, bounded queue, reject on overload.
- **I/O executor or async I/O mechanism:** concurrency based on connection limits, downstream dependencies, timeouts, and memory.

Separating pools does not increase hardware capacity. It allocates budgets and prevents one work type from starving workers needed by the other. Continue bounding connection pools and downstream concurrency; over-expanding I/O concurrency can overload databases or other services.

## 10. Splitting Work Appropriately and Avoiding Overhead

Increasing parallelism only helps when each task contains enough computation to offset coordination overhead. Three scenarios exist:

- **Tasks too small:** enqueueing, object creation, synchronization, and joining overhead can exceed computation time.
- **Tasks too large:** too few tasks to distribute; one worker can hold most of the work while others sit idle.
- **Uneven tasks:** equal item counts do not guarantee equal CPU time.

Choose batch sizes based on actual computation time, not merely record count. If data complexity varies, consider splitting by estimated cost or using work stealing for dynamic distribution.

Avoid spawning a new thread per item or per request. Continually creating threads increases stack memory, initialization cost, context switching, and makes concurrent task counts hard to control. Use an application-lifecycle-managed executor.

Beyond CPU, parallel tasks can simultaneously allocate many objects or buffers. Increasing workers from 4 to 16 can raise concurrent allocation and pressure the heap/GC. Therefore, measure memory and allocation alongside CPU throughput.

## 11. Monitoring Signs of Oversubscription and CPU Saturation

Oversubscription occurs when more tasks are runnable than the CPU can serve efficiently. Signs include:

- CPU usage hovers near quota or allocated limits.
- Runnable thread count and scheduler wait times rise.
- Context switches climb rapidly when adding workers.
- Throughput stays nearly flat while p95/p99 latency climbs.
- Container CPU throttling increases.
- Queue depth and queue wait time increase.
- GC pauses or allocation pressure rise due to many active tasks.
- Other services on the same node degrade from CPU contention.

Track the following metrics:

| Category | Metrics | How to use |
|---|---|---|
| CPU | Process/container CPU usage, CPU quota, throttled time | Determine actual usage and real limits |
| Thread | Active, runnable, blocked workers, total threads | Distinguish computing workers from waiting workers |
| Executor | Pool size, active count, queue depth, completed, rejected | Check limits and backlog health |
| Latency | Queue wait, task execution time, p50/p95/p99 | Separate wait time from compute time |
| JVM | Allocation rate, GC pauses, heap occupancy | Detect memory costs introduced by higher parallelism |
| OS | Context switches, load/run queue, files/sockets if relevant | Find resource contention at host/container level |

High CPU usage is not inherently a fault if throughput and latency meet targets. Conversely, low CPU with rising queues may point to lock contention, slow dependencies, another saturated pool, or tasks that are not actually CPU-bound.

Inspect metrics per executor and per task type. A single JVM-wide CPU figure does not reveal which pool generates pressure or which tasks carry high compute cost.

## 12. Benchmarking and Selecting Limits Using Data

Do not select worker counts solely by core count or intuition. Benchmark with data, task sizes, and an environment close to production.

A practical workflow:

1. Measure a sequential version to establish baseline CPU time and throughput.
2. Measure effective CPU count and quota in the actual environment.
3. Run worker levels around P sequentially, such as max(1, P - 1), P, P + 1, and a higher level to observe the saturation point.
4. Keep data, warm-up duration, iteration counts, and JVM flags constant across runs.
5. Record throughput, CPU usage, p95/p99, queue wait, context switches, throttling, allocation, and GC.
6. Run with bounded queues and test behavior when producers submit faster than processing capacity.
7. Run a soak test long enough to verify thread, heap, and queue stability.
8. Test shutdown, task rejection, and handling of unstarted work.

Do not measure only total wall time of a single run. Separate JIT warm-up time, steady-state processing time, and queue wait time. When comparing parallelism levels, use multiple runs and inspect result distributions to avoid concluding from an anomalous run.

Example benchmark table template when P = 4:

| Workers | Throughput | p95 latency | CPU | Queue wait | Notes |
|---:|---:|---:|---:|---:|---|
| 2 | Record measured | Record measured | Record measured | Record measured | Low parallelism |
| 4 | Record measured | Record measured | Record measured | Record measured | Compare with effective CPU count |
| 5 | Record measured | Record measured | Record measured | Record measured | Test adding one worker |
| 8 | Record measured | Record measured | Record measured | Record measured | Observe oversubscription |

This template must be populated with real measurements, not assumed figures. Choose a worker level whose throughput meets demand while latency, CPU quota, and memory stay within budget.

## 13. Example: Handling Load Exceeding Capacity

Suppose a CPU executor has 4 workers and averages 100 tasks/second per worker. Total capacity is approximately 400 tasks/second. Producers send 600 tasks/second during a sustained burst.

If the system admits every task into an unbounded queue, the backlog grows by roughly 200 tasks per second. After 60 seconds, the queue can grow by roughly 12,000 tasks if processing capacity stays constant and no tasks are canceled or rejected.

Raising workers from 4 to 12 does not guarantee 3x throughput, because the CPU only has 4 effective processing units. When CPU is already saturated, extra workers mainly increase contention and runnable task counts.

How to handle it:

- Keep workers within benchmark-verified CPU limits.
- Size queue capacity according to memory budget and maximum wait time.
- When the queue is full, reject or apply backpressure with timeouts.
- If work can be deferred, write to a durable queue with bounded storage and deadlines.
- If work can be skipped, drop only task types permitted by business rules and record metrics.
- Optimize algorithms or lower per-task cost if long-term demand exceeds current capacity.
- Scale CPU or replicas when infrastructure budget exists and dependencies have headroom.

If producers later drop to 300 tasks/second after the spike, the 4-worker pool retains roughly 100 tasks/second of spare capacity to drain the backlog. Ideal drain time for 12,000 tasks is roughly 120 seconds, assuming each worker maintains prior throughput with no added overhead. Actual time may be longer due to uneven tasks, GC, retries, and shifting load.

## 14. Parallelism Limit Design Checklist

- [ ] Confirm work is genuinely CPU-bound via profiling or CPU time.
- [ ] Measure JVM-visible CPUs and actual container CPU quota.
- [ ] Pick initial parallelism near effective CPUs and benchmark neighboring levels.
- [ ] Sum workers across all executors in the process and co-located replicas on the same node.
- [ ] Use pools with bounded worker counts and bounded queues.
- [ ] Choose rejection/backpressure policies aligned with business requirements.
- [ ] Separate CPU-bound and I/O-bound pools when resource demands differ.
- [ ] Avoid relying on the common `ForkJoinPool` or parallel streams when strict isolated budgets are required.
- [ ] Do not treat virtual threads as a way to increase CPU capacity.
- [ ] Monitor CPU throttling, runnable threads, context switches, queue wait, and p95/p99.
- [ ] Measure heap, allocation, and GC as worker counts increase.
- [ ] Implement paths for shutdown, rejection, cancellation, and unstarted tasks.
- [ ] Test steady-state, spike, soak, and recovery scenarios with representative data.

Limiting parallelism for CPU-bound work is deliberate allocation of CPU capacity. When worker counts, queues, and admission policies are designed together, the application utilizes CPU efficiently, keeps wait times bounded, and prevents traffic spikes from turning into prolonged oversubscription.
