# Assuming a Parallelizable Graph Always Runs Faster

## Learning Objectives

After this lesson, learners can:

- Distinguish a graph's potential for parallel execution from actual speedup.
- Explain work, critical path, parallelism, and resource limits.
- Apply Amdahl's Law and Gustafson's Law to understand speedup bounds.
- Identify scheduling, task creation, synchronization, and merge overhead.
- Choose appropriate task granularity and concurrency levels.
- Analyze contention, locks, queues, false sharing, and memory bandwidth.
- Distinguish CPU-bound from I/O-bound workloads.
- Identify oversubscription, thread starvation, and connection pool limits.
- Understand the effects of partition skew, data movement, and backpressure.
- Evaluate throughput, latency, tail latency, speedup, and efficiency.
- Use CompletableFuture/ForkJoinPool properly and run controlled benchmarks.

In **Dataflow Programming**, a graph tells you which computations are data-independent and can become ready at the same time. However, readiness does not mean the runtime has enough CPU, memory, network, connections, or workers to run them all simultaneously. Even with ample resources, the cost of task creation, scheduling, synchronization, data transfer, and result merging can still exceed the time saved.

A graph with many parallel branches only indicates an opportunity to exploit concurrency. Actual performance also depends on total work, the longest dependency path, task size, actual resources, and how the runtime schedules tasks.

Therefore, the right question is not "can the graph run in parallel?" but "given this workload and these resource limits, which parts of the work can overlap, what is the overhead, and does the critical path shrink?".

## 1. Parallelism Potential and Actual Speed

Consider a graph with two independent branches followed by a merge:

```mermaid
flowchart TD
    INPUT["Input"] --> A["Task A"]
    INPUT --> B["Task B"]
    A --> JOIN["Combine"]
    B --> JOIN
    JOIN --> OUTPUT["Output"]
```

Task A and Task B do not depend on each other's output. If run sequentially, time is roughly A's time plus B's time. If run concurrently, ideal time is roughly the slower task plus the combine cost.

However, the runtime may:

- Have only one available worker.
- Be busy running other tasks.
- Have to wait for a connection or lock.
- Have to copy/serialize input for each branch.
- Be bottlenecked by memory bandwidth or I/O.
- Spend time creating, dispatching, and joining tasks.

### 1.1. Parallelism is an opportunity, not a guarantee

A node may be ready yet still wait for a scheduler or resource. Two nodes with no data dependency can still contend for the same lock, connection pool, rate limit, or buffer.

### 1.2. Concurrency differs from parallel execution

- **Concurrency:** multiple tasks make overlapping progress; one task can wait on I/O while another runs.
- **Parallel execution:** multiple tasks genuinely run at the same instant across multiple execution resources/cores.

An event loop can handle many concurrent requests on a single thread without executing multiple CPU instructions in parallel. Conversely, a parallel compute pool can run multiple CPU-bound tasks across multiple cores.

### 1.3. Graph execution time is not just the sum of node times

For independent nodes, the runtime can overlap execution time. For dependent nodes, downstream nodes must wait for inputs. The longest dependency path determines the lower bound on execution time, even with very many workers.

## 2. Work, Critical Path, and Ideal Bounds

Two concepts help analyze a graph:

- **Work (W):** total amount of work across all nodes, assuming sequential execution.
- **Critical path (D):** total time/cost along the longest dependency path in the graph.

With \(p\) identical workers, a simple lower bound on execution time is:

\[
T_p \geq \max\left(\frac{W}{p}, D\right)
\]

This is an idealized bound that ignores scheduling, synchronization, data movement, contention, and idle time.

### 2.1. Example with a long critical path

```mermaid
flowchart LR
    A["A: 8 ms"] --> C["C: 20 ms"]
    B["B: 7 ms"] --> C
    C --> D["D: 10 ms"]
```

A and B can run concurrently. C must wait for both. D must wait for C. Ideal time is approximately 8 + 20 + 10 = 38 ms—not the 45 ms sum of all nodes, and not 20 ms just because many workers exist.

### 2.2. Adding workers does not shorten dependencies

If a graph has a chain A → B → C → D where each node needs the preceding node's output, increasing worker count does not shorten the critical path. To improve it, you must optimize nodes on the critical path, reduce their I/O/latency, or change the algorithm/dependencies.

### 2.3. Wide graph with tiny nodes

A graph with thousands of independent nodes can create many tiny tasks. If each task does only a few microseconds of work while scheduling/queue overhead also takes a few microseconds, parallel execution can be slower than sequential execution or batched processing.

### 2.4. Wide graph with skewed data

If most partitions are small and one partition is huge, other workers finish early and then wait for the hot partition. High worker counts cannot fix uneven work distribution unless the algorithm redistributes the workload.

## 3. Amdahl's Law: The Sequential Portion Bounds Speedup

Amdahl's Law describes the speedup limit when part of a workload cannot be parallelized.

Let \(f\) be the fraction of work that can run in parallel, and \(1-f\) be the sequential fraction. With \(p\) workers, ideal speedup is:

\[
S(p)=\frac{1}{(1-f)+\frac{f}{p}}
\]

As \(p\) approaches infinity:

\[
S_{\max}=\frac{1}{1-f}
\]

### 3.1. Example: 90% parallelizable

If 90% of the work can be parallelized and 10% remains sequential:

| Workers \(p\) | Ideal speedup by Amdahl's Law |
| ---: | ---: |
| 1 | 1.00x |
| 2 | 1.82x |
| 4 | 3.08x |
| 8 | 4.71x |
| 16 | 6.40x |
| Infinity | 10.00x |

Increasing workers from 8 to 16 only improves speedup from roughly 4.71x to 6.40x. The sequential fraction increasingly dominates.

### 3.2. Overhead drives results even lower

The basic Amdahl formula does not fully account for task scheduling, locks, queues, serialization, and contention. In practice, these costs can grow with \(p\), making speedup lower than predicted or even negative.

### 3.3. How to use Amdahl's Law

Use the model to ask:

- Which parts truly cannot be parallelized?
- Can the critical path or sequential portion be reduced?
- Is it worth optimizing a small node that is not on the critical path?
- Do additional workers still deliver meaningful marginal gains?

Do not treat the formula as an exact forecast without measuring the workload and overhead.

## 4. Gustafson's Law: Workload Can Grow with Resources

Gustafson's Law considers the case where, as more processors become available, we solve a larger problem in roughly fixed time rather than keeping the workload fixed.

With \(\alpha\) as the sequential fraction of runtime on \(p\) processors, ideal scaled speedup is:

\[
S(p)=p-\alpha(p-1)
\]

### 4.1. Meaning

In data processing, when a cluster grows larger, the system can process more records, more partitions, or larger data windows within the same time window. The benefit is not only shorter runtime for a fixed input; it is also larger problem scale handled.

### 4.2. Amdahl and Gustafson do not contradict each other

- Amdahl asks: for the same fixed workload, how much does adding resources reduce execution time?
- Gustafson asks: if workload scales alongside resources, how much larger a problem can be solved in similar time?

Both assume idealized models. Networking, storage, skew, coordination, and operational costs can still limit scalability.

## 5. Scheduling and Coordination Overhead

Every task can incur:

- Creating the task/future/callback.
- Enqueueing the task.
- Scheduler picking a worker.
- Context switching or handoff.
- Synchronizing state and completion.
- Passing inputs/outputs.
- Merging results and propagating exceptions.

```mermaid
flowchart TD
    CREATE["Create task"] --> QUEUE["Enqueue"]
    QUEUE --> SCHED["Scheduler dispatch"]
    SCHED --> RUN["Execute work"]
    RUN --> COMPLETE["Publish completion"]
    COMPLETE --> JOIN["Join / merge result"]
```

If RUN is very small, the remaining steps can dominate total cost.

### 5.1. Task granularity

Granularity is the amount of work in a single task.

- Tasks too small: scheduling overhead, queue traffic, and coordination dominate.
- Tasks too large: fewer distribution opportunities, higher load imbalance, and stragglers.
- Moderate tasks: enough work to amortize overhead while still balancing evenly.

There is no universal optimal size for every pipeline. It depends on CPU cost, I/O latency, payload size, scheduler, and worker count.

### 5.2. Batching and chunking

Instead of spawning a task per record, records can be grouped into chunks:

```mermaid
flowchart LR
    R["Many records"] --> CHUNK["Chunk / batch"]
    CHUNK --> T1["Task 1"]
    CHUNK --> T2["Task 2"]
    CHUNK --> T3["Task 3"]
    T1 --> MERGE["Merge"]
    T2 --> MERGE
    T3 --> MERGE
```

Batching reduces per-record overhead but increases memory usage and wait latency for a batch to fill. Bound record count, byte size, and flush interval.

### 5.3. Work stealing

Some schedulers use work stealing so idle workers pull tasks from busy workers' queues. This helps load balancing but is not free: queue contention, locality, task granularity, and task dependencies still affect efficiency.

### 5.4. Overly wide fan-out/fan-in

Creating tens of thousands of futures for a single request puts pressure on heap, queues, and the scheduler. Use bounded concurrency, chunking, or a sliding window to limit in-flight tasks.

## 6. Contention: Independent Tasks Can Still Compete

A data dependency graph does not always show resource contention. Two input-independent tasks can still contend for:

- Locks or monitors.
- Shared maps/counters.
- Connection pools.
- Thread pools.
- Queues or buffers.
- CPU cache lines.
- Memory bandwidth.
- Disk/network throughput.
- External service rate limits.

### 6.1. Lock contention

If many workers need the same lock, they must wait for one another. Adding workers can increase lock contention and reduce throughput.

Possible solutions include:

- Shrinking critical sections.
- Using partition-local state and then merging.
- Using an appropriate concurrent data structure.
- Reducing shared-state updates via batching.
- Changing the algorithm to avoid shared mutable state.

Do not replace synchronized with lock-free just because it sounds faster; lock-free algorithms can still suffer CAS retries and are harder to verify.

### 6.2. False sharing

False sharing occurs when threads update independent variables that reside on the same CPU cache line. Cache coherence forces the cache line to bounce between cores, degrading performance even without a data race.

It commonly shows up in counter/metric arrays or frequently updated data structures. Use a profiler and benchmarks to confirm; do not pad every field based on guesswork.

### 6.3. Shared queues

A central queue can become a bottleneck when all producers/consumers contend on the same lock or cache line. Partitioned queues, per-worker queues, or batching can reduce contention, at the cost of extra complexity and merge/ordering semantics.

### 6.4. Connection pools and rate limits

If you have 100 workers while the database allows 20 connections, at most around 20 queries can use connections at once; the rest wait. If an external API allows 100 requests/second, adding workers only lengthens queues and can trigger timeouts/retries.

## 7. Memory Bandwidth, Cache, and Data Movement

CPU may not be the bottleneck. When many workers read/write large memory regions simultaneously, memory bandwidth or cache locality can cap throughput.

### 7.1. Parallel data copying is not free

Adding workers to copy the same volume of data can increase contention on the memory subsystem. If the workload has already hit the bandwidth ceiling, adding cores will not speed up copying.

### 7.2. Cache locality

Tasks accessing memory clustered together are usually faster than tasks chasing scattered object graphs. Partitioning by key or contiguous chunks can improve locality.

### 7.3. Data movement between nodes

In distributed dataflow, shuffles or remote fetches can cost more than computation. If parallelism forces more serialization and network transfer, total runtime can increase.

### 7.4. Object allocation and GC

Many parallel tasks creating temporary objects can spike allocation rates. GC must collect many objects at once, raising pause times or CPU overhead. Parallelism can shift the bottleneck from CPU compute to the allocator/GC.

### 7.5. Vectorization and batching

Processing multiple elements at once can leverage cache, SIMD/vectorized operators, and amortize call overhead. For some workloads, increasing batch size helps more than increasing task count.

## 8. CPU-Bound and I/O-Bound Need Different Parallelization Approaches

| Workload type | Characteristics | Concurrency guideline |
| --- | --- | --- |
| CPU-bound | Tasks continuously consume CPU | Near available core count is usually the starting point for measurement |
| I/O-bound | Tasks frequently wait on network/disk/services | May need more concurrent operations than cores, bounded by downstream capacity |
| Mixed | Alternates between compute and I/O | Separate executors/pools or stages by work type when needed |

### 8.1. CPU-bound

If tasks saturate CPU continuously, creating more threads than cores adds no compute capacity. It increases context switching, cache eviction, and scheduling overhead.

### 8.2. I/O-bound

Concurrency helps hide latency: while request A waits on the network, request B can progress. Yet raising concurrency unboundedly exhausts connections, grows queues, hits rate limits, and worsens p99 latency.

### 8.3. Blocking calls on a compute pool

If blocking tasks occupy all workers of a CPU compute pool, other continuations have no workers left to run. Use a dedicated executor or non-blocking APIs for I/O when appropriate.

### 8.4. Thread pools do not have infinite capacity

Threads carry stack, scheduling, and lifecycle costs. Executor queues can also grow unboundedly if producers outpace consumers. Use bounded queues, rejection/backpressure policies, and metrics.

## 9. Oversubscription and Starvation

Oversubscription occurs when runnable tasks/threads far exceed execution capacity. High concurrency can benefit I/O-bound workloads, whereas for CPU-bound workloads it typically adds overhead.

### 9.1. Thread starvation

A finite worker pool can be completely occupied by tasks blocking on continuations scheduled onto that same pool. Those continuations have no free workers to run, causing starvation or deadlock.

### 9.2. ForkJoinPool and blocking

ForkJoinPool suits decomposable tasks and work stealing. Arbitrary blocking I/O inside workers reduces effective parallelism. ForkJoinPool provides `ManagedBlocker` for certain declared blocking cases, though it is not a substitute for proper executor design.

### 9.3. CompletableFuture common pool

`*Async` methods without an explicit `Executor` use the default async facility, typically `ForkJoinPool.commonPool()`. This pool is shared JVM-wide; other workloads can compete for the same workers. For blocking I/O or isolated workloads, pass an explicit executor.

### 9.4. Nested parallelism

A task already running on a parallel stream calling a library with its own thread pool, or a stage spawning extra parallel tasks, can cause oversubscription. Designate one owner responsible for managing concurrency at each resource boundary.

## 10. Backpressure and Downstream Limits

A graph can produce output faster than downstream nodes can process it. Continuing to fan out grows queues and memory usage.

```mermaid
flowchart LR
    FAST["Fast producer"] --> Q["Bounded queue"]
    Q --> SLOW["Slow consumer"]
    Q --> BP["Backpressure / reject / drop"]
```

### 10.1. Queue growth

If a producer emits 10,000 items/s while a consumer handles 5,000 items/s, backlog grows by roughly 5,000 items/s without throttling. Adding upstream workers can make backlog grow even faster.

### 10.2. Bounded queues

A bounded queue caps memory and forces the system to pick a policy when full:

- Block the producer.
- Reduce demand/upstream rate.
- Reject the task/item.
- Drop according to policy.
- Spill to disk if semantics allow.

Each policy has distinct correctness and latency impacts.

### 10.3. Reactive Streams demand

Subscribers request items matching their processing capacity. If upstream ignores demand or an internal operator buffers unboundedly, backpressure breaks at that boundary.

### 10.4. Concurrency limits

Bounding in-flight operations is usually more effective than spawning unlimited tasks and letting them all wait. Use semaphores, bounded executors, connection pools, or operator concurrency limits.

### 10.5. Backpressure affects latency

When queues grow long, items wait longer before processing. Throughput may stay high in the short term while tail latency degrades. Monitor queue wait and end-to-end latency, not just CPU.

## 11. Partition Skew and Stragglers

In distributed dataflow, total stage duration is often dominated by the slowest task.

```mermaid
flowchart TD
    INPUT["Partitioned input"] --> P1["Partition 1: 1 MB"]
    INPUT --> P2["Partition 2: 1 MB"]
    INPUT --> P3["Partition 3: 80 MB"]
    P1 --> END["Stage completion"]
    P2 --> END
    P3 --> END
```

The first two tasks finish early, but the stage must wait for the large partition. Adding executors does not split an already-running partition.

### 11.1. Signs of skew

- A few tasks show unusually large input/shuffle reads.
- Task duration p99 is many times higher than the median.
- One executor stays busy long while others sit idle.
- Uneven disk/network spill.

### 11.2. Mitigating skew

- Repartition by a better key.
- Salt hot keys and merge partial results.
- Pre-aggregate before shuffles.
- Broadcast small tables when join strategy fits.
- Use skew-aware joins/AQE if supported by the runtime.
- Isolate hot keys or large workloads separately.

### 11.3. Parallelism does not replace load balancing

Worker count is only the number of places tasks can run. To utilize them effectively, work must be partitioned evenly enough and the scheduler must be able to distribute it.

## 12. Ordering, Merging, and Tail Latency

Parallelization can change completion order. If a sink requires global ordering, the system may have to buffer early results while waiting for slower ones.

### 12.1. Ordered merge

Ordered merges can increase memory and latency because early completions must wait for earlier sequence numbers. If business logic only requires per-key ordering, enforcing global order is an unnecessary constraint.

### 12.2. Stragglers impact p99

A single slow branch may barely affect the average yet dominate p99 for fan-in requests. With `allOf`/`thenCombine`, the final result generally waits for all required branches to complete.

### 12.3. Timeouts and partial results

If returning partial results is permissible, define clearly which data may be missing, how completeness is flagged, and how to reconcile later. Do not silently turn timeouts into successes.

### 12.4. Hedged requests

Some systems send duplicate requests when the first request is too slow to reduce tail latency. This increases load and is only safe when operations are idempotent or deduplicated. Do not use hedging as a default fix for every bottleneck.

## 13. Java 17: Two Independent Branches Do Not Guarantee Faster Execution

This example submits two independent branches and combines their results. The executor can constrain concurrency, and total wall time depends on resources/overhead:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class ParallelBranches {
    static long computeA() {
        return cpuWork(20_000_000);
    }

    static long computeB() {
        return cpuWork(18_000_000);
    }

    static long cpuWork(int iterations) {
        long value = 1;
        for (int i = 1; i <= iterations; i++) {
            value = value * 31 + i;
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Long> a =
                CompletableFuture.supplyAsync(ParallelBranches::computeA, executor);
            CompletableFuture<Long> b =
                CompletableFuture.supplyAsync(ParallelBranches::computeB, executor);

            CompletableFuture<Long> combined = a.thenCombine(b, Long::sum);
            System.out.println(combined.get(30, TimeUnit.SECONDS));
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

The two operations do not depend on each other's results, yet the example does not prove the parallel version is faster than the sequential version. Results also depend on available cores, CPU quotas, JIT warmup, memory/cache, and other workloads on the machine.

### 13.1. If the executor has only one worker

Replacing `newFixedThreadPool(2)` with a single-worker pool still submits both tasks independently, but they will run sequentially in the pool. The graph is parallel in dependencies, yet the executor provides no parallel execution.

### 13.2. If tasks perform blocking I/O

Do not use a small CPU pool to block workers on long network/database calls. Use a non-blocking client or a dedicated executor for blocking I/O, bounding concurrency to downstream capacity.

## 14. Java 17: Bounded Concurrency for I/O

A `Semaphore` can cap concurrent operations to a service:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.Semaphore;

public class BoundedIoCalls {
    private final Semaphore permits = new Semaphore(20);
    private final Executor ioExecutor;

    public BoundedIoCalls(Executor ioExecutor) {
        this.ioExecutor = ioExecutor;
    }

    public CompletableFuture<String> callAsync(String request) {
        return CompletableFuture.supplyAsync(() -> {
            boolean acquired = false;
            try {
                permits.acquire();
                acquired = true;
                return blockingRemoteCall(request);
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Interrupted", error);
            } finally {
                if (acquired) {
                    permits.release();
                }
            }
        }, ioExecutor);
    }

    private String blockingRemoteCall(String request) {
        return "response:" + request;
    }
}
```

The example illustrates capping concurrent calls holding a permit at 20. In production, add timeouts on acquire and remote calls, metrics for permits in use/waiting, an overload policy, and guaranteed release on every path.

A semaphore does not by itself bound tasks sitting in the executor queue. If a caller creates millions of futures at once, the queue can still grow. You need bounded submission or an upstream sliding window.

## 15. Parallel Streams and the Common Pool

Parallel Streams can help for sufficiently large collections, CPU-bound operations, and easily splittable partitions. However, do not convert `stream()` to `parallelStream()` without checking:

- Are operations stateless and free of shared mutable state interference?
- Is the combiner associative and valid for parallel reduction?
- Is encounter order required?
- Is the workload large enough to amortize fork/join overhead?
- Is there blocking I/O or external service calls?
- Is the common pool already used by other workloads?

### 15.1. Shared mutable accumulators

Do not mutate a shared `ArrayList` or `HashMap` from parallel tasks without proper collector/concurrency semantics. Use reductions/collectors designed for parallel execution.

### 15.2. forEach and forEachOrdered

`forEach` on a parallel stream does not guarantee encounter order. `forEachOrdered` preserves order at the cost of extra coordination and reduced parallelism. Require ordering only when the contract needs it.

### 15.3. Blocking inside parallel streams

Parallel streams typically use `ForkJoinPool.commonPool()`. Blocking I/O can occupy workers and slow down other computations. Move I/O to an appropriate executor/client.

### 15.4. Do not benchmark inside unit tests

Unit tests should verify correctness. Benchmarks require warmup, measurement iterations, stable inputs, and a controlled environment.

## 16. Measuring Speedup and Parallel Efficiency

Core metrics:

\[
Speedup(p)=\frac{T_1}{T_p}
\]

\[
Efficiency(p)=\frac{Speedup(p)}{p}
\]

where \(T_1\) is sequential baseline time and \(T_p\) is time with \(p\) workers, measured on the same workload and under comparable conditions.

### 16.1. Interpretation

- Speedup = 1: no faster than baseline.
- Speedup > 1: improvement achieved.
- Speedup < 1: parallel version is slower.
- Efficiency drops as \(p\) rises: extra resources do not translate proportionally into speedup.

Efficiency is not the only goal. A system may improve latency nicely despite lower efficiency, or increase throughput by processing a larger workload.

### 16.2. Throughput and latency

Throughput measures records/requests per second. Latency measures how long a single request/record takes to complete. Increasing concurrency can increase throughput while also increasing queueing and p99 latency.

### 16.3. Measure p50/p95/p99

Averages can hide stragglers. With fan-out/fan-in, the p99 of a slow branch can dominate end-to-end p99. Track per-stage latency and queue wait.

### 16.4. JMH

JMH is suited for microbenchmarking CPU operations, transformations, reductions, or serialization. Use warmups, forks, measurement iterations, and avoid dead-code elimination.

### 16.5. Load testing

Load tests fit pipelines with brokers, networks, databases, backpressure, and sinks. Measure throughput, p95/p99, error rates, queue depth, CPU, memory, GC, and downstream saturation.

### 16.6. Baselines must be fair

Comparing sequential and parallel versions must use:

- Identical input and output semantics.
- Identical JDK/JVM flags and hardware.
- Identical warmup and measurement counts.
- No overlapping CPU contention between runs.
- Setup/merge time included if it is part of the production execution path.

## 17. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Assuming independent nodes will run concurrently | Ignores worker/resource limits | Check executor capacity and scheduler |
| Adding workers to a dependency chain | Critical path does not shrink | Optimize nodes on the critical path |
| Creating tasks that are too small | Scheduling overhead exceeds compute | Batch/chunk and measure granularity |
| Creating tasks that are too large | Load imbalance and stragglers | Split tasks finely enough to balance |
| Oversubscribing CPU-bound work | Higher context-switching/cache contention | Size to cores/quotas and cap workers |
| Sharing locks on hot paths | Workers wait on each other | Partition-local state, shrink critical sections |
| Ignoring false sharing | Cache coherence overhead | Profile and lay out state when evidenced |
| Using a small pool for blocking I/O | Thread starvation | Dedicated executor or non-blocking client |
| Submitting unbounded futures | Queue/memory growth | Bounded submission and sliding windows |
| Increasing concurrency past DB/API capacity | Timeouts, rate limits, and retry storms | Bound to downstream capacity |
| Ignoring memory bandwidth | Adding cores fails to raise throughput | Reduce copies, improve locality, batch |
| Ignoring data skew | A few tasks dominate the stage | Repartition, salt, pre-aggregate |
| Requiring unnecessary global ordering | Increased buffering and latency | Key/partition ordering if sufficient |
| Assuming parallelStream is always faster | Common pool contention or overhead | Benchmark realistic workloads |
| Measuring with a single run | Noisy results from JIT/GC/load | JMH or load tests with warmup |
| Measuring only average latency | Hides p99 and stragglers | Measure percentiles and stage breakdowns |
| Forgetting merge/serialization costs | Misses end-of-graph costs | Measure end-to-end |

## 18. Decision Process for Whether to Parallelize

1. **Measure baseline:** sequential time, throughput, p95/p99, CPU, memory, and I/O.
2. **Draw the dependency graph:** identify independent branches and the critical path.
3. **Check side effects:** shared state, transactions, ordering, and idempotency.
4. **Classify the workload:** CPU-bound, I/O-bound, or mixed.
5. **Determine capacity:** cores/quotas, executor slots, connection pools, rate limits, and memory.
6. **Estimate overhead:** task creation, queues, synchronization, copies, and merges.
7. **Choose granularity:** batch/chunk to amortize overhead without creating stragglers.
8. **Bound in-flight work:** bounded executors, semaphores, demand, or sliding windows.
9. **Check partition skew:** input sizes and task durations by partition.
10. **Roll out small changes:** add concurrency at boundaries with clear benefits.
11. **Benchmark fairly:** same workload, warmup, multiple iterations, and percentiles.
12. **Observe downstream:** queues, connections, network, disk, and error rates.
13. **Compare speedup/efficiency:** find where marginal gains diminish.
14. **Verify correctness:** ordering, exceptions, cancellation, retries, and output equality.
15. **Keep concurrency controlled:** configure to capacity, with metrics and limits.

## 19. Practice Exercises

### Exercise 1: Critical path

A graph has A = 10 ms and B = 8 ms running independently; C = 20 ms requires both A and B; D = 5 ms requires C.

1. What is the ideal time when A and B run in parallel?
2. What is the time if A, then B, then C, then D run sequentially?
3. Why does adding 16 workers not make C start before A/B complete?

### Exercise 2: Amdahl's Law

A workload is 20% sequential and 80% parallelizable.

1. What is the maximum speedup according to Amdahl's Law?
2. What is the ideal speedup with 4 workers?
3. Why are real-world results usually lower?

### Exercise 3: Task granularity

Processing each record takes 2 microseconds; creating/dispatching a task takes 5 microseconds.

1. Why can one task per record be slow?
2. How does a batch of 100 records change per-record overhead?
3. What risks does an overly large batch introduce?

### Exercise 4: I/O concurrency

A service allows only 30 concurrent requests. A pipeline creates 500 futures at once.

1. Why do 500 futures not mean 500 requests can make progress?
2. How can concurrency be bounded?
3. Which metrics detect queueing?

### Exercise 5: Contention

8 workers concurrently update an unsynchronized mutable HashMap.

1. What correctness bugs can occur?
2. Why does adding workers not help?
3. Name two alternative designs.

### Exercise 6: Partition skew

A stage has 99 tasks finishing in 2 seconds and one task finishing in 40 seconds.

1. What is the earliest time the stage can finish?
2. Why might adding executors not solve this?
3. Name two ways to reduce skew.

### Exercise 7: CompletableFuture

Two independent futures are created with `supplyAsync` but share a single-threaded executor.

1. Can they be submitted independently?
2. Do they actually run CPU work in parallel?
3. If the tasks are blocking, what can happen?

### Exercise 8: Evaluating a benchmark

A parallel version increases throughput by 30%, but p99 latency doubles and queue depth keeps rising.

1. Can you conclude the system is better?
2. What signs point to overload?
3. What adjustments should be tested?

### Reference Answers

- **Exercise 1:** A and B complete after max(10, 8) = 10 ms; then C takes 20 ms and D takes 5 ms, totaling 35 ms. Sequentially it is 10 + 8 + 20 + 5 = 43 ms. C needs both inputs, so dependencies do not change when workers increase.
- **Exercise 2:** The sequential portion is 20%, so max speedup is 1/0.2 = 5x. With 4 workers: 1/(0.2 + 0.8/4) = 2.5x. Reality includes scheduling, synchronization, data movement, contention, and resource limits.
- **Exercise 3:** The 5-microsecond overhead exceeds the 2-microsecond compute, so tasks are too small. Batching 100 records amortizes 5 microseconds down to ~0.05 microseconds/record if dispatched once per batch. Overly large batches raise memory, wait latency, retry cost, and can cause load imbalance.
- **Exercise 4:** 500 futures only represent 500 scheduled items; the service handles only 30 concurrent requests, while the rest wait in queues/permits. Use a semaphore, bounded executor, client connection limit, or sliding window. Track in-flight count, queue wait, pool pending, timeouts, and downstream latency.
- **Exercise 5:** HashMap can lose updates, corrupt internal structure, or return inconsistent results. Workers contend on shared mutable state and suffer data races. Use ConcurrentHashMap with appropriate operations, or partition-local maps followed by a merge; locks can be used if the critical section is small and atomicity is required.
- **Exercise 6:** The stage needs at least 40 seconds because it must wait for the slowest task. Adding executors does not split an in-progress task/partition. Repartition, salt hot keys, pre-aggregate, or isolate hot partitions.
- **Exercise 7:** Yes, both futures are submitted independently. With a single-thread executor, they do not execute CPU work simultaneously; the worker runs one task at a time. If tasks block, the second task and continuations must wait, causing starvation/latency.
- **Exercise 8:** No; higher throughput paired with doubled p99 and growing backlog signals overload/queueing. Try lowering concurrency, bounding in-flight work, increasing capacity at the true bottleneck, tuning batching, or improving downstream; monitor error rates and end-to-end latency.

## Summary

A dataflow graph with many independent nodes only indicates an opportunity for parallelism. Actual speedup is constrained by the critical path, sequential fractions, scheduling/coordination overhead, task granularity, contention, memory bandwidth, networking, I/O, and partition skew. Amdahl helps explain limits for fixed workloads; Gustafson describes handling larger workloads as resources grow. Adding workers can boost throughput while worsening queues, p99 latency, and downstream contention. Classify CPU-bound vs. I/O-bound work, bound concurrency to capacity, use appropriate batching/chunking, and maintain backpressure. Finally, measure baselines and run fair benchmarks using throughput, speedup, efficiency, percentile latency, queue depth, and resource metrics; keep changes only when end-to-end gains are demonstrated with correctness preserved.
