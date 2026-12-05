# Sizing Thread Pools Based on Workload Characteristics

## 1. Why is there no single right worker count for every application?

Thread pool size directly affects throughput, latency, and resource consumption. A pool that is too small can leave CPUs or downstream services idle while tasks still wait. A pool that is too large can increase context switches, stack memory, lock contention, and open connections; throughput can even drop when adding workers.

Therefore, **pool size must be based on workload characteristics and measured data**, not solely on CPU core count or a fixed formula. The first question is whether tasks primarily compute on the CPU or spend most of their time waiting on I/O, locks, or other resources.

In modern Java, `ThreadPoolExecutor` remains the right tool for bounding platform threads and controlling queues. For many blocking tasks, virtual threads since Java 21 open a one-thread-per-task model; in that case, external resources must be limited instead of fixing the number of virtual threads.

After this lesson, you can:

- Distinguish CPU-bound and I/O-bound workloads, concurrency and parallelism.
- Estimate initial platform worker counts from CPU count, wait ratio, and processing time.
- Choose `corePoolSize`, `maximumPoolSize`, and bounded queues.
- Measure throughput, p95/p99 latency, CPU, queue wait, and rejection rate to tune.
- Separate workload groups with different characteristics to keep one task type from bottlenecking another.
- Know when to consider virtual threads and how to limit database connections, API quotas, or finite resources.

## 2. Distinguishing concurrency and parallelism

These two concepts are related yet not synonymous:

- **Concurrency:** multiple tasks having overlapping progress within the same time period. A single CPU can interleave multiple tasks.
- **Parallelism:** multiple tasks literally running simultaneously on multiple processing units.

A thread pool with 100 workers does not mean the machine can run 100 CPU-bound tasks in parallel. If the JVM is only allocated 8 available CPUs, the number of compute tasks actually running simultaneously is usually bounded near that level; the remaining workers may wait to be scheduled.

Simple diagram:

```text
CPU-bound, 8 CPU khả dụng

Worker:  T1 T2 T3 T4 T5 T6 T7 T8 T9 T10 ...
CPU:     [T1][T2][T3][T4][T5][T6][T7][T8]
          chạy song song trên các CPU khả dụng
         T9, T10 ... phải chờ hoặc luân phiên

I/O-bound

Worker A: [CPU][chờ mạng................][CPU]
Worker B: [CPU][chờ DB.....][CPU]
Worker C: [CPU][chờ mạng........][CPU]
           Khi A chờ I/O, CPU có thể xử lý B hoặc C.
```

For CPU-bound tasks, creating more workers than available CPUs usually does not increase compute capacity; it can raise context-switching overhead. For I/O-bound tasks running on platform threads, having more workers can help keep the CPU working while other workers wait on I/O, yet downstream resource limits must still be accounted for.

## 3. Identifying workload characteristics

Before choosing worker counts, understand how a task's time breaks down:

| Characteristic | CPU-bound | I/O-bound |
| --- | --- | --- |
| Primary time spent | Computation, compression, encryption, image processing, algorithms | Waiting on HTTP, database, files, message brokers |
| CPU while task is active | Usually high | Usually low during wait phases |
| Adding workers | Beneficial near available parallel CPUs, then easily saturates | Can increase concurrency to hide wait time |
| Common bottlenecks | CPU, memory bandwidth, internal locks | Connection pools, API quotas, sockets, downstream latency |
| Tools to consider | Fixed pool or work-stealing for splittable tasks | Bounded platform pool or virtual threads |

A real task can be both CPU-bound and I/O-bound. For example, handling a request involves calling an external service, decoding payloads, and computing. Measure or estimate CPU time and wait time separately instead of labeling the whole system by one operation.

### 3.1. Measuring CPU time and wait time

For a representative task, denote:

- `C`: CPU time required to finish the computation part.
- `W`: time the task waits on I/O or other resources.
- `T = C + W`: task response time in the simple model.

Example of a request needing about 20 ms CPU and waiting 80 ms total:

```text
C = 20 ms
W = 80 ms
T = 100 ms
W/C = 4
```

The task spends 80% of its time waiting under this model. Adding platform-thread workers can let the CPU handle other requests while the current request waits, up until downstream limits or CPU saturate.

Do not use total wall-clock time to infer CPU time if the system is also affected by queues, scheduler, GC, or lock contention. Observe CPU utilization, thread states, profilers, or tracing to understand which portion is truly CPU and which is waiting.

## 4. Initial estimate for CPU-bound workloads

For independent CPU-bound tasks, a common starting point is a worker count near the available CPUs the JVM can use:

\[
N_{\text{threads}} \approx N_{\text{CPU}}
\]

In some workloads with brief waits or needing to mask system latency, `N_CPU + 1` can be tried as an additional measurement point. This is neither a mandatory rule nor guaranteed better than `N_CPU`.

Get available CPUs via the runtime API:

```java
int processors = Runtime.getRuntime().availableProcessors();
System.out.println("Available processors: " + processors);
```

`availableProcessors()` returns the number of processors available to the JVM. In container environments, cross-check the result against CPU limits/quotas and the running JDK configuration. Do not take physical core counts from an external hardware sheet and assume the JVM can use all of them.

### 4.1. Fixed pool example for CPU-bound work

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

int cpuCount = Runtime.getRuntime().availableProcessors();

ExecutorService cpuExecutor =
        Executors.newFixedThreadPool(cpuCount);
```

This is a starting configuration, not a final conclusion. If each task retains significant memory, contends on the same lock, or uses libraries with internal threads, the suitable worker count may be lower. If significant wait time exists, measure the workload before raising worker counts.

### 4.2. Why does adding excessive workers slow down CPU-bound work?

When runnable workers far exceed CPU count:

- The operating system must time-slice more threads.
- Context switching and scheduling overhead increase.
- Threads may contend for cache, memory bandwidth, and locks.
- Many tasks allocating memory concurrently can raise GC pressure.
- Throughput does not rise proportionally, while p95/p99 latency can worsen.

Do not observe only total CPU utilization. 100% CPU can indicate machine saturation, yet low CPU can also occur because workers are blocked on locks, queues are unprocessed, or downstream is unresponsive.

## 5. Initial estimate for I/O-bound platform threads

For platform threads, a commonly used heuristic to estimate initial concurrency is:

\[
N_{\text{threads}}
\approx
N_{\text{CPU}} \times U_{\text{CPU}}
\times \left(1 + \frac{W}{C}\right)
\]

Where:

- `N_CPU`: available CPUs for the JVM.
- `U_CPU`: target CPU utilization, from 0 to 1 (e.g., 0.8).
- `W`: average wait time in a task.
- `C`: average CPU time of a task.

The intuition of the formula: while one worker waits on I/O, another worker can use the CPU. If `W/C` is large, more concurrent tasks may be needed to sustain target CPU utilization.

### 5.1. Calculation example

Suppose:

- The JVM has 8 available CPUs.
- Target CPU utilization is 80%.
- A task needs 20 ms CPU and 80 ms waiting.

Then:

\[
N \approx 8 \times 0.8 \times (1 + 80/20)
= 6.4 \times 5
= 32
\]

The number 32 is an **initial trial point for platform-thread concurrency**, not a proven optimal value. It assumes independent tasks, a relatively stable wait ratio, and downstream capacity to serve that concurrency level.

If the database only allows 20 connections, configuring 32 workers all trying to hold connections can create a queue at the connection pool rather than increasing throughput. In that case, limit database concurrency or separate executors for other operations.

### 5.2. Example estimation function in Java

```java
public final class PoolSizing {
    private PoolSizing() {
    }

    public static int estimatePlatformThreads(
            int availableProcessors,
            double targetCpuUtilization,
            double waitSeconds,
            double computeSeconds) {

        if (availableProcessors < 1) {
            throw new IllegalArgumentException(
                    "availableProcessors must be positive");
        }
        if (targetCpuUtilization <= 0.0
                || targetCpuUtilization > 1.0) {
            throw new IllegalArgumentException(
                    "targetCpuUtilization must be in (0, 1]");
        }
        if (waitSeconds < 0.0 || computeSeconds <= 0.0) {
            throw new IllegalArgumentException(
                    "wait must be non-negative and compute positive");
        }

        double estimate = availableProcessors
                * targetCpuUtilization
                * (1.0 + waitSeconds / computeSeconds);

        return Math.max(1, (int) Math.ceil(estimate));
    }

    public static void main(String[] args) {
        int threads = estimatePlatformThreads(8, 0.80, 0.080, 0.020);
        System.out.println(threads); // 32
    }
}
```

This function only computes a heuristic. It does not measure CPU/wait time, does not check database connection limits, does not configure queues, and does not guarantee performance. Input values must be obtained from representative workloads or controlled benchmarks.

## 6. Why is the formula not the final answer?

The formula `N_CPU × U_CPU × (1 + W/C)` is a simplified model. It can deviate significantly if:

- `W` varies heavily with load or has a long tail latency.
- Multiple tasks simultaneously wait on an overloaded database or API.
- Tasks hold locks while waiting on I/O.
- Each worker holds significant memory or native resources.
- Downstream limits connections, request rate, or concurrent sessions.
- Multiple pools contend for CPU within one JVM.
- A real request spawns additional tasks on other executors.

If adding workers makes downstream queues longer, wait time `W` increases accordingly, and the formula then suggests adding even more workers. This can become a self-amplifying overload loop. Therefore, do not use the formula to justify expanding concurrency when downstream is already saturated.

Set concurrency limits according to the smallest resource in the processing path, then measure throughput and latency as load increases.

## 7. Queue, corePoolSize, and maximumPoolSize also affect actual size

`ThreadPoolExecutor` does not simply create workers up to `maximumPoolSize` as soon as core workers are busy. The default algorithm:

1. Create workers up to `corePoolSize`.
2. Once core is reached, try putting the task into `workQueue`.
3. Only when the queue refuses the task, try creating workers beyond core up to `maximumPoolSize`.
4. When neither queuing nor worker creation succeeds, invoke the rejection handler.

Example:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

int core = 8;
int max = 16;
int queueCapacity = 200;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        core,
        max,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(queueCapacity),
        new ThreadPoolExecutor.AbortPolicy());
```

In this configuration, the pool usually runs with 8 workers first. New tasks are queued; only when the queue is full does the pool have a chance to grow to 16. Thus, `maximumPoolSize` is not a target concurrency continuously maintained.

### 7.1. Large or small queue?

A large queue absorbs short-term bursts, yet holds many waiting tasks and can increase latency. A small queue makes the system react to overload earlier, yet rejections can happen frequently if bursts exceed processing capacity.

Do not choose capacity based solely on a worker count. Base it on:

- How many tasks can wait and still remain useful before their deadline.
- Data size referenced by each task.
- Incoming bursts and recovery time after bursts.
- Downstream ability to process backlog.
- Retry and idempotency policies at the calling layer.

If tasks expire after 2 seconds, a queue holding 10 minutes of backlog does not improve the system; it merely delays failure and consumes memory.

## 8. Limiting by downstream resources

Worker pool size should not exceed what downstream resources can usefully serve.

| Resource | Limits to consider |
| --- | --- |
| Database | Connections in pool, session limits, and query processing capacity |
| HTTP service | Rate limits, concurrent requests, latency, and quotas |
| File system | IOPS, file descriptor count, bandwidth |
| Message broker | Consumers, partitions, prefetch, and processing limits |
| External CPU service | Compute capacity and allocated concurrency |

If a request needs a database connection, a semaphore or connection pool can limit concurrent requests using the database. Remaining workers may wait for permits or connections; monitor wait times on that resource itself.

### 8.1. Semaphore as a bulkhead

```java
import java.util.concurrent.Callable;
import java.util.concurrent.Semaphore;

final class DatabaseGate {
    private final Semaphore permits = new Semaphore(20);

    <T> T withPermit(Callable<T> operation) throws Exception {
        permits.acquire();
        try {
            return operation.call();
        } finally {
            permits.release();
        }
    }
}
```

The example limits at most 20 concurrent operations entering the database region. In real applications, define a timeout when waiting for a permit if requests have deadlines.

A semaphore does not make the database faster by itself. It protects downstream from excessive concurrent requests and gives the rest of the application more controllable overload behavior.

## 9. Separating executors by work type

Do not use a single pool for every type of task if their characteristics differ sharply. A long-blocking task can occupy workers and force short CPU-bound tasks to wait; a heavy image-processing batch can starve I/O requests of workers.

A common structure:

```text
                 Request / Message
                         |
              +----------+----------+
              |                     |
              v                     v
       CPU-bound tasks        Blocking I/O tasks
              |                     |
              v                     v
       Fixed / ForkJoinPool   I/O executor / Virtual threads
              |                     |
              v                     v
       CPU / memory bound      DB / HTTP / file limits
```

Separating pools creates bulkheads: one load type cannot easily consume all workers of another type. However, multiple pools can still contend for CPU together; total JVM-wide concurrency must still be considered.

### 9.1. Do not create a new pool per request

Executors are usually long-lived resources at application/service scope. Creating a new pool for each request leads to many worker groups, difficulty controlling total thread count, and difficulty closing lifecycles properly.

Manage executors as service dependencies, share within appropriate scopes, and close when the component/application finishes. If a framework already manages an executor, use the framework's lifecycle rather than creating duplicate pools.

## 10. Virtual threads change how we think about I/O concurrency

Since Java 21, virtual threads are an official feature. For workloads primarily waiting on I/O, you can use:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> callRemoteService());
    executor.submit(() -> queryDatabase());
}
```

This model creates one virtual thread per task. Virtual threads are lighter than platform threads across many blocking workloads because the JVM can pause a virtual thread when it waits on supported APIs and use the platform thread to run another virtual thread.

**No need to apply platform-thread sizing formulas to pick a virtual thread count.** Instead:

- Create a virtual thread for each suitable blocking task.
- Limit concurrent operations on finite resources using connection pools, semaphores, or bulkheads.
- Set timeouts and deadlines for HTTP/database calls.
- Monitor waiting tasks, in-use permits, latency, and downstream errors.
- Do not use virtual threads to make CPU-bound tasks run faster than available CPUs.

### 10.1. Virtual threads are not an infinite resource

Light virtual threads do not mean the application can accept an infinite number of tasks. Each task can still hold:

- Heap memory for stack/frames and local data.
- Request bodies, object graphs, buffers.
- Connections or permits.
- Sockets, file handles, or native resources.

If accepting more than processing capacity, the application can still exhaust heap or overload downstream. Input, active request counts, or resources used by tasks still need limits.

### 10.2. Do not use a fixed platform-thread pool to reuse virtual threads

Virtual threads are designed for a per-task creation model, not pooling and reusing like platform threads. Use `newVirtualThreadPerTaskExecutor()` or an appropriate thread-per-task mechanism; limit external resources rather than grouping virtual threads into a small pool.

## 11. Measuring before tuning

A good pool configuration must be verified with a production-like workload. At minimum, observe:

| Metric | What to understand |
| --- | --- |
| Throughput | Completed tasks per second |
| p50/p95/p99 latency | Median and tail latency |
| CPU utilization | Whether CPU is saturated or has headroom |
| Queue size / queue wait | How long tasks wait before running |
| Active workers / pool size | How many workers are actively working |
| Rejected tasks | Whether overload or shutdown occurred |
| Downstream pool wait | Wait time for DB connections, HTTP permits... |
| GC / heap / allocation rate | Whether raising concurrency increases memory pressure |
| Context switches / thread state | Whether too many workers are runnable or blocked |

Do not look solely at average latency. A system with good p50 yet spiking p99 may be accumulating a queue or have a slow task group holding workers too long.

### 11.1. Using Little's Law to understand concurrency

Little's Law describes a steady-state relationship:

\[
L = \lambda \times W
\]

Where:

- `L`: average number of work items in the system (being processed and waiting, within the measured boundary).
- `λ`: average throughput, completed work items per second.
- `W`: average time a work item spends in the system.

For example, if the system completes 200 requests/second and average time from acceptance to completion is 0.25 seconds:

\[
L = 200 \times 0.25 = 50
\]

About 50 requests on average reside within the measured system boundary. This is observed concurrency, **not synonymous with needing 50 worker threads**: some requests may be waiting in queues, for connections, or on I/O.

Little's Law helps reveal the relationship among throughput, latency, and in-flight requests. It does not choose `corePoolSize` by itself; distinguish requests in the system from workers actively running.

## 12. Controlled pool tuning process

A practical process:

1. **Classify workloads.** Separate CPU-bound, I/O-bound, scheduled tasks, long-blocking tasks, and work with differing deadlines.
2. **Measure baseline.** Record throughput, p50/p95/p99, CPU, queue wait, active workers, rejections, and downstream latency.
3. **Pick a starting point.** CPU-bound starts near available CPUs; I/O-bound platform threads can use heuristic `N_CPU × U_CPU × (1 + W/C)` to test.
4. **Bound queues and resources.** Set a bounded queue if backpressure is needed; bound DB/API via pools or semaphores.
5. **Change one variable at a time.** Adjust workers, queue capacity, or downstream concurrency separately to observe cause and effect.
6. **Load test at multiple levels.** Include steady load, bursts, and slow-downstream cases; track tail latency and rejections.
7. **Choose a balance point.** Prioritize SLAs, stability, and recoverability rather than solely maximizing throughput in a short benchmark.
8. **Verify on deployment.** Container CPU limits, memory limits, replica counts, and cluster-wide total connections can differ from local environments.

### 12.1. Example test result table

Suppose testing three worker configurations on the same workload; the figures below only illustrate reading results, not reference benchmarks:

| Workers | Throughput | p95 latency | CPU | Queue wait p95 |
| ---: | ---: | ---: | ---: | ---: |
| 8 | 700 req/s | 180 ms | 55% | 25 ms |
| 16 | 950 req/s | 220 ms | 82% | 45 ms |
| 32 | 970 req/s | 520 ms | 95% | 240 ms |

From 16 to 32 workers, throughput rises only slightly while p95 latency and queue wait degrade markedly. The 32-worker configuration is not a good choice merely for having more workers. Check whether CPU is saturated, downstream is congested, and tasks are contending for resources.

## 13. Signs a pool is too small or too large

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| CPU still low, queue growing, workers all busy waiting on I/O | Insufficient concurrency to hide wait time | Measure W/C and check downstream limits before adding workers |
| High CPU, throughput stops rising when adding workers | CPU saturated or contention rising | Reduce workers, profile CPU, inspect locks/context switches |
| p99 latency grows with queue size | Backlog exceeds processing capacity | Reduce input, bounded queue, deadlines, and backpressure |
| DB connection pool wait rises | Too many tasks waiting for connections simultaneously | Limit DB concurrency and check query latency |
| Many workers blocked on same lock | Critical section or synchronization design bottleneck | Profile locks, shrink lock scope, or partition state |
| Rejections spike suddenly | Pool/queue hit limits or executor shut down | Check bursts, service time, and retry policy |
| Heap/GC grows alongside worker count | Each task holds many objects or backlog too large | Shrink queue, payloads, concurrency; check allocations |

Do not react to every rising queue by raising `maximumPoolSize`. If the cause is a slow database, adding workers may just create more requests waiting on the database.

## 14. Common design mistakes

| Mistake | Why it causes problems | Remedy |
| --- | --- | --- |
| Choosing worker count solely by core count | Ignores wait ratio and downstream limits | Classify workload and measure C/W |
| Treating the sizing formula as a mandatory value | Formula is only a heuristic with simplified assumptions | Benchmark and tune to SLAs |
| Raising max while using an unbounded queue | Queue accepts tasks first so max is usually unused | Use a bounded queue if scaling to max is needed |
| Using an overly large pool for CPU-bound work | Increases context switches and contention | Start near available CPU count |
| Using cached pool as a concurrency limit | Cached pool can create very many platform threads | Use a bounded pool or semaphore |
| Creating a pool per request | Total worker count grows uncontrollably | Manage executors at service/application scope |
| Sharing one pool for short tasks and long blocking tasks | Long tasks occupy workers needed by low-latency tasks | Separate executors or use virtual threads for I/O |
| Not limiting DB/API when raising workers | Downstream overloads, latency cascades | Bulkheads, connection pools, rate limits |
| Measuring average while ignoring p99 | Misses tail latency and queueing | Track percentiles and queue wait |
| Benchmarking only steady load | Misses behavior under bursts or downstream failures | Test steady load, bursts, and degraded dependencies |

## 15. Complete configuration example for a platform-thread workload

The example below illustrates configuring a bounded `ThreadPoolExecutor` from an initial estimate. Values must be calibrated using production-like metrics:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class WorkerPoolFactory {
    private WorkerPoolFactory() {
    }

    public static ThreadPoolExecutor createIoPool(
            int workerCount,
            int queueCapacity) {

        if (workerCount < 1 || queueCapacity < 1) {
            throw new IllegalArgumentException(
                    "workerCount and queueCapacity must be positive");
        }

        AtomicInteger sequence = new AtomicInteger();
        ThreadFactory threadFactory = task -> new Thread(
                task,
                "remote-io-" + sequence.incrementAndGet());

        return new ThreadPoolExecutor(
                workerCount,
                workerCount,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(queueCapacity),
                threadFactory,
                new ThreadPoolExecutor.AbortPolicy());
    }
}
```

Here `corePoolSize` equals `maximumPoolSize`, so the number of platform-thread workers is kept fixed. The queue has finite capacity; when both workers and queue are full, the caller receives `RejectedExecutionException` so it can respond with overload or apply a controlled retry policy.

The name `createIoPool` is only an example. Before using it, ensure `workerCount` does not exceed the concurrency downstream can serve; if workers must wait on a much smaller connection pool, put a semaphore/connection pool in place or lower the worker count accordingly.

## 16. Self-check exercises

### Exercise 1: CPU-bound

A JVM is allocated 8 available CPUs and runs independent computation tasks with almost no I/O wait. Around how many platform-thread workers should testing start with?

**Answer:** Start near 8 workers, then benchmark nearby levels. Do not assume 32 or 64 workers will increase throughput; CPU-bound work usually saturates near available parallel CPUs.

### Exercise 2: I/O-bound via heuristic

A task has `C = 10 ms`, `W = 90 ms`, the JVM has 4 available CPUs, and target CPU is 75%. What is the initial estimate from the formula?

**Answer:**

\[
4 \times 0.75 \times (1 + 90/10)
= 3 \times 10 = 30
\]

Around 30 platform threads is a starting point for testing, not the optimal answer. You must check database/API limits and real latency.

### Exercise 3: Unbounded queue

A pool has `corePoolSize = 8`, `maximumPoolSize = 40`, and uses an unbounded `LinkedBlockingQueue`. Why does the pool usually not grow to 40 under high load?

**Answer:** Upon reaching 8 workers, `ThreadPoolExecutor` tries the queue first. An unbounded queue usually accepts the task, so the branch for growing workers beyond core is not triggered.

### Exercise 4: Throughput increases yet p99 worsens

When raising workers from 16 to 32, throughput increases 2% while p99 latency doubles and DB pool wait rises sharply. Should 32 workers be kept?

**Answer:** There is no basis to keep it. Signs indicate concurrency may be pushing a bottleneck onto the database. Try reducing workers or limiting DB concurrency, then re-measure throughput and tail latency.

### Exercise 5: Virtual threads

A service has thousands of requests primarily waiting on HTTP I/O. Should a fixed pool of 500 virtual threads be created for reuse?

**Answer:** No. Virtual threads are designed around a thread-per-task model, not pooling for reuse. Use `newVirtualThreadPerTaskExecutor()` and limit concurrent requests or downstream resources via semaphores, connection pools, and rate limits.

### Exercise 6: Choosing worker count for mixed workload

A task consists of 15 ms CPU, 45 ms HTTP wait, and then 20 ms CPU. How should this workload be classified?

**Answer:** This is a mixed workload, having both CPU and I/O. Total C/W can be measured, yet individual phases should also be observed and HTTP concurrency limited. If a shared pool gets occupied by long-waiting tasks, consider virtual threads or separating workloads.

### Exercise 7: Little's Law

A system completes 120 requests/second, with average time in the system equal to 0.5 seconds. What is the average number of requests in the system according to Little's Law?

**Answer:**

\[
L = 120 \times 0.5 = 60
\]

About 60 requests are within the measured boundary. Do not conclude 60 workers are needed; some requests may be waiting in queues or on I/O.

## 17. Reference documentation

- [Java SE 25 API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): core/max configuration, queue, workers, and rejection.
- [Java SE 25 API — Executors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html): pool creation factories and virtual-thread-per-task executor.
- [Java SE 25 API — Runtime.availableProcessors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html#availableProcessors()): number of processors available to the JVM.
- [Java SE 25 API — Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): limiting concurrency on resources.
- [Java SE 25 API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): platform threads and virtual threads.
- [Java SE 25 API — ForkJoinPool](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): work-stealing pool for splittable tasks.

**Takeaway:** Pool sizing is a workload-driven decision. CPU-bound work usually starts near available CPUs; I/O-bound platform threads can use the `W/C` ratio to estimate initial concurrency, yet must bound downstream and validate against throughput, tail latency, queue wait, CPU, and resources. With virtual threads, create a thread per task and limit finite resources instead of fixing a virtual-thread pool.
