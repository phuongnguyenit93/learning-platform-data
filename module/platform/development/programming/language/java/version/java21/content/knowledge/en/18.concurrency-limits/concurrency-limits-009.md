# Coordinating CPU-Bound Tasks with Right-Sized Parallel Executors

CPU-bound tasks spend most of their time performing computations, data processing, or algorithms with little waiting on I/O. For this type of load, performance depends primarily on the number of CPU cores available to the process. Creating huge numbers of threads does not increase compute capacity; it can increase context switching, CPU contention, and memory usage.

In Java 21, pick an executor whose worker count matches CPU capacity, bound waiting tasks, and measure performance with realistic workloads. Virtual threads are great for many blocking tasks, but are not a way to speed up CPU-bound computation. Common choices for compute work are a ThreadPoolExecutor backed by platform threads with a fixed worker count, or ForkJoinPool for work that can be split into recursive subtasks.

## 1. Distinguishing concurrency from parallelism

These two concepts are often confused:

- **Concurrency:** multiple tasks can make progress over the same time span; they may take turns using resources.
- **Parallelism:** multiple tasks literally execute at the exact same instant on different processing units.

An application may have thousands of tasks alive while only a few are executed by CPUs at any given moment. For CPU-bound tasks, increasing workers far beyond available CPUs rarely increases throughput.

For example, if the JVM is given 8 available processors, a group of roughly 8 CPU-bound workers can utilize those 8 processors in parallel. Creating 200 workers to compute together usually just makes them contend for those 8 processors.

## 2. Why do CPU-bound tasks need bounded parallelism?

A worker continuously running CPU-bound computations occupies CPU processing time. Unlike I/O-bound tasks, it rarely waits to yield the worker to another task.

If worker count greatly exceeds available CPUs, the operating system must frequently switch between runnable threads. This adds overhead:

- Increased context switching.
- Potentially lower CPU cache efficiency as workers rotate constantly.
- Threads contending on locks or shared data.
- p95/p99 latency can climb even without higher throughput.
- Higher memory consumption for threads and task state.

Therefore, CPU-bound executors should have a finite worker count. When all workers are busy, the system needs an explicit policy for new tasks: place into a bounded queue, reject, or apply backpressure.

## 3. Estimating worker count from available CPUs

You can start with:

```java
int processors = Runtime.getRuntime().availableProcessors();
```

This method returns the number of processors currently available to the JVM according to the runtime environment. Inside containers, the value typically reflects CPU limits visible to the JVM rather than the host machine's total physical cores.

For predominantly CPU-bound workloads, initial worker count should generally be around available processors:

```java
int parallelism = Math.max(
        1,
        Runtime.getRuntime().availableProcessors()
);
```

This is a starting point to benchmark, not an optimal figure for every application. You may choose lower if:

- The process must share CPUs with other services.
- Some workers are reserved for other work within the same application.
- The algorithm is limited by memory bandwidth or lock contention.
- Underlying native libraries spawn their own compute threads.
- The goal is stable latency rather than saturating CPU.

If tasks combine significant computation with waiting time, measure the ratio of CPU time to wait time before selecting worker count. Formulas for workloads with wait time can suggest more workers than CPUs, but should not be applied blindly to pure CPU-bound tasks.

## 4. Using ThreadPoolExecutor with fixed workers and bounded queues

For a set of independent compute tasks, ThreadPoolExecutor lets you control platform thread count, queue size, and task rejection policy.

The example below configures max workers from available processors and bounds the queue:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

int parallelism = Math.max(
        1,
        Runtime.getRuntime().availableProcessors()
);

int queueCapacity = 200;

ThreadPoolExecutor cpuExecutor = new ThreadPoolExecutor(
        parallelism,
        parallelism,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(queueCapacity),
        Thread.ofPlatform().name("cpu-worker-", 0).factory(),
        new ThreadPoolExecutor.AbortPolicy()
);
```

Meaning of parameters:

| Parameter | Meaning |
|---|---|
| corePoolSize | Core worker level; threads are normally created as tasks arrive and kept in the pool |
| maximumPoolSize | Maximum workers; set equal to corePoolSize to maintain fixed parallelism |
| keepAliveTime | Time excess workers above core can wait before eviction; has no significant effect when core equals max |
| workQueue | Queue of waiting tasks; ArrayBlockingQueue provides finite capacity |
| ThreadFactory | Creates platform threads with observable names |
| RejectedExecutionHandler | Decides behavior when the executor accepts no more tasks |

When all workers are busy and the queue is full, AbortPolicy throws RejectedExecutionException. The calling layer can catch this exception to reject requests, return an overload status, or route work to another storage mechanism if business rules allow.

A capacity of 200 here is purely illustrative. Choose queue size based on memory budget, max task wait time, and processing speed; long queues can increase latency even when no task is rejected.

Do not default to unbounded queues for systems receiving continuous traffic. Unbounded queues can mask overload temporarily, yet waiting tasks still consume memory and latency steadily worsens.

### Closing the executor properly

ExecutorService implements AutoCloseable in Java 21, so try-with-resources can be used when a scope of work has clear start and end points:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

int parallelism = Math.max(
        1,
        Runtime.getRuntime().availableProcessors()
);

try (var executor = new ThreadPoolExecutor(
        parallelism,
        parallelism,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        Thread.ofPlatform().name("cpu-worker-", 0).factory(),
        new ThreadPoolExecutor.AbortPolicy()
)) {
    Future<Long> result = executor.submit(() -> calculateRange(0, 1_000_000));
    System.out.println(result.get());
}
```

Upon exiting the try block, close() initiates orderly shutdown and waits for accepted tasks to finish. For an executor living for the application lifecycle, close it during application shutdown rather than creating and closing one per request.

## 5. Policies when the executor runs out of capacity

When workers are all busy and the queue is full, RejectedExecutionHandler determines what happens to new tasks.

| Policy | Behavior | When to consider |
|---|---|---|
| AbortPolicy | Throws RejectedExecutionException | Suitable when the caller must know the task was rejected |
| CallerRunsPolicy | Calling thread executes the task directly | Can exert backpressure if the caller thread is allowed to perform CPU work |
| DiscardPolicy | Drops the new task silently | Only use when losing tasks is explicitly acceptable behavior |
| DiscardOldestPolicy | Drops the head of the queue and retries submitting the new task | Only use when dropping older work is explicitly designed and controlled |

In API servers, CallerRunsPolicy can force request threads to run computations instead of the executor. While that can sometimes slow down request intake, it can also stall event loops or critical coordination threads. Because tasks run outside pool workers, multiple concurrent calling threads can also push running computations above the configured worker count; CallerRunsPolicy is not a strict CPU concurrency cap. Know which threads call submit before selecting this policy.

AbortPolicy is usually easier to observe and control: the calling layer gets a rejection signal to report overload or apply admission control. Never silently drop tasks if the caller is waiting for a result.

### Why avoid fixed thread pools by default?

`Executors.newFixedThreadPool(n)` limits worker count, yet uses an unbounded queue. Thus, it limits running tasks without limiting waiting tasks. When incoming work persistently outpaces processing speed, the queue can grow very large.

If overload control is needed, use ThreadPoolExecutor with a bounded queue and an explicit rejection policy. A fixed thread pool can still fit workloads with pre-bounded task counts, but it does not provide backpressure on its own.

## 6. Using ForkJoinPool for splittable work

ForkJoinPool suits compute work that can be split into independent subtasks and then combined. It uses work-stealing: workers can take tasks from other workers' queues once their own queue is empty.

This model fits divide-and-conquer algorithms, for example:

- Summing or computing statistics over large arrays.
- Processing trees or hierarchical data structures.
- Partitioning datasets into independent slices.
- Recursive computations divisible into smaller parts.

Example using RecursiveTask to sum an array slice:

```java
import java.util.concurrent.RecursiveTask;

final class SumTask extends RecursiveTask<Long> {
    private static final int THRESHOLD = 10_000;

    private final int[] values;
    private final int start;
    private final int end;

    SumTask(int[] values, int start, int end) {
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

        left.fork();
        long rightResult = right.compute();
        long leftResult = left.join();

        return leftResult + rightResult;
    }
}
```

Running the task with a ForkJoinPool at a specified parallelism level:

```java
import java.util.concurrent.ForkJoinPool;

int parallelism = Math.max(
        1,
        Runtime.getRuntime().availableProcessors()
);

try (ForkJoinPool pool = new ForkJoinPool(parallelism)) {
    long total = pool.invoke(new SumTask(values, 0, values.length));
    System.out.println(total);
}
```

The THRESHOLD needs benchmarking. If tasks are split too fine, task creation and scheduling overhead can outweigh computation. If split too coarse, there may not be enough parallel tasks to utilize CPUs.

ForkJoinPool can also run blocking tasks, yet unmanaged blocking can reduce parallelism. For CPU-bound workloads, keep tasks short, avoid I/O waits, and avoid shared locks.

## 7. Choosing ForkJoinPool vs. ThreadPoolExecutor

The two executors serve different workload models:

| Criterion | ThreadPoolExecutor | ForkJoinPool |
|---|---|---|
| Task model | Many independent tasks submitted to a queue | Tasks that split and fork/join |
| Worker count | Explicit core/max configuration | Pool parallelism configuration |
| Queue | Can choose bounded queue to control backlog | Internal work-stealing queues |
| Rejection | Handler when queue is full or executor shuts down | Not a general application admission-control mechanism |
| Best suited for | Independent tasks, batches, per-request CPU work | Divide-and-conquer, recursion, work-stealing |
| Notes | Must pick queue capacity and rejection policy | Avoid long blocking and overly tiny tasks |

If each request is an independent computation, ThreadPoolExecutor with fixed workers and a bounded queue is usually straightforward to operate. If a single large computation splits into recursive branches, ForkJoinPool usually fits better.

Do not pick ForkJoinPool just because "parallel" is associated with it. Task structure and coordination patterns are the deciding factors.

## 8. CompletableFuture and dedicated CPU executors

CompletableFuture's async methods let you execute a computation step on an executor. When no executor is passed to methods like supplyAsync or thenApplyAsync, they generally use ForkJoinPool.commonPool().

In applications with mixed workloads, pass an explicit executor to isolate CPU work from other tasks:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

int parallelism = Math.max(
        1,
        Runtime.getRuntime().availableProcessors()
);

try (var cpuExecutor = new ThreadPoolExecutor(
        parallelism,
        parallelism,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy()
)) {
    CompletableFuture<Long> result =
            CompletableFuture.supplyAsync(
                    () -> calculateRange(0, 1_000_000),
                    cpuExecutor
            ).thenApplyAsync(
                    value -> normalize(value),
                    cpuExecutor
            );

    System.out.println(result.get());
}
```

The executor in this example has fixed workers, a bounded queue, and explicit rejection at capacity. Callers must handle `RejectedExecutionException` if submission can occur when the executor is full or shutting down.

Stages without the Async suffix may run on the thread that completed the previous stage or the thread completing the CompletableFuture operation. Async stages without an explicit executor use CompletableFuture's default executor. Pass an explicit executor for heavy CPU steps needing isolation.

Avoid designs in the same pool where parent tasks submit subtasks and synchronously block waiting for them when all workers can become occupied by parent tasks. That can cause starvation or deadlock depending on pool structure. With ForkJoinTask, use ForkJoinPool's fork/join pattern; with ThreadPoolExecutor, avoid blocking synchronously on subtasks within the same bounded-worker pool.

## 9. Why are virtual threads suboptimal for CPU-bound work?

Virtual threads are designed to handle many tasks with wait time, especially blocking I/O. A continuous CPU-bound task rarely parks, so the virtual thread still needs a carrier thread to execute the computation.

If tens of thousands of virtual threads are created purely to compute:

- Parallel computation remains bounded by available carriers and CPUs.
- Remaining virtual threads wait to be scheduled, creating no extra CPU capacity.
- Task state and memory still must be managed.
- It is harder to cap concurrent computations with a capacity-bounded queue using only a virtual-thread-per-task executor.

Do not tune the virtual-thread scheduler parallelism to replace application-level CPU limits. The scheduler is the execution mechanism for virtual threads; it is not admission control for distinct CPU-bound task groups.

You can use virtual threads in an I/O-handling request and offload the compute step to a dedicated CPU-bound executor. This cleanly separates the two resource types:

- Virtual threads coordinate requests and wait on I/O.
- The CPU-bound executor bounds concurrently executing computations.

## 10. Task granularity and avoiding contention

To utilize CPUs well, each task should perform enough work that scheduling overhead does not dwarf the computation. If tasks perform only a few operations before submitting more tasks, overhead can exceed parallel gains.

Useful principles:

- Partition data into appropriately sized chunks.
- Favor independent tasks, each operating on its own partition.
- Minimize writing to the same mutable variable from multiple workers.
- Accumulate local results and combine at the end rather than locking per operation.
- Avoid excessive temporary object allocation inside hot loops.
- Measure multiple chunk sizes and worker counts to find the sweet spot.

For example, when summing an array, each task can sum its own slice, then sub-totals are combined. This reduces contention compared to every worker constantly updating a single shared sum variable.

If an algorithm is memory-bandwidth bound, adding workers past a threshold may yield no throughput gain. That is why benchmarking on representative data and hardware is essential.

## 11. Task cancellation and shutdown

CPU-bound tasks do not stop immediately when a Future is canceled. Calling `cancel(true)` tells the executor to interrupt the thread running the task. Compute code must actively check interruption if it supports cancellation:

```java
long calculate(int limit) {
    long result = 0;

    for (int i = 0; i < limit; i++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new java.util.concurrent.CancellationException();
        }

        result += expensiveCalculation(i);
    }

    return result;
}
```

Do not check interruption too frequently inside tight micro-loops if that check noticeably impacts the algorithm; check per block of work instead. When canceling, decide whether intermediate data can be discarded or requires cleanup.

For long-lived executors, a typical shutdown sequence is:

1. Stop accepting new tasks with shutdown().
2. Wait for running and queued tasks to complete using awaitTermination().
3. If the timeout elapses, call shutdownNow() to request interrupts on running tasks and reclaim unstarted tasks.
4. Ensure the application accounts for rejected or canceled tasks.

Do not assume an interrupt will stop a computation if the task ignores the interrupt flag.

## 12. Measuring and tuning parallelism

Using availableProcessors for worker count is a starting point. To tune, run representative benchmarks across multiple parallelism levels, such as:

- 1 worker.
- Half of available processors.
- Roughly available processors.
- A moderately higher level to test for oversubscription.

Monitor metrics:

| Metric | Question to answer |
|---|---|
| Throughput | How many tasks complete per second? |
| CPU utilization | Is CPU used effectively or already saturated? |
| Task queue depth | Does the queue grow steadily or fill up frequently? |
| Rejection count | How many tasks are rejected? |
| p50/p95/p99 latency | Do completion times stay stable as load increases? |
| Context switches | Do they spike sharply as workers increase? |
| Allocation and GC | Do tasks allocate excessive objects or cause memory pressure? |
| Lock contention | Do workers spend significant time waiting on locks? |

Benchmarks should use representative data, run long enough for JVM warmup, and be repeated multiple times. Avoid drawing conclusions from a single short run or looking only at CPU utilization. Reaching 100% CPU does not automatically mean throughput is optimal.

## 13. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating thousands of threads for CPU-bound tasks | Oversubscription and context switching | Cap workers according to available CPUs |
| Using virtual-thread-per-task for pure CPU computation | No extra CPU power; tasks compete for carriers | Use a CPU-bound executor with finite parallelism |
| Using a fixed thread pool with an unbounded queue for uncontrolled load | Backlog and memory grow continuously | Use ThreadPoolExecutor with a bounded queue |
| Using ForkJoinPool for long-blocking tasks | Workers get tied up, reducing parallelism | Separate I/O from CPU tasks or use a suitable executor |
| Splitting tasks too small | High scheduling overhead | Benchmark and increase chunk size |
| Every worker updating the same mutable data | Lock contention and cache contention | Partition data and aggregate local results |
| Ignoring RejectedExecutionException | Rejected tasks receive no proper handling | Design explicit admission/rejection policies |
| Synchronously waiting on subtasks in a bounded pool | Starvation or deadlock | Use fork/join properly or design non-blocking pipelines |

## 14. Process for selecting a CPU-bound executor

You can follow this process:

1. Confirm tasks are truly CPU-bound via profiling or measuring CPU time vs. wait time.
2. Read available processors with Runtime.getRuntime().availableProcessors().
3. Choose ThreadPoolExecutor with bounded workers for independent tasks, or ForkJoinPool for divide-and-conquer algorithms.
4. If using ThreadPoolExecutor, set queue capacity and RejectedExecutionHandler per load policy.
5. Separate CPU workloads from I/O and task groups with different SLAs.
6. Reduce contention through data partitioning and local results.
7. Measure throughput, latency, queue depth, rejections, context switching, and GC.
8. Tune parallelism, queue capacity, and chunk size from benchmark results.
9. Design timeouts, cancellation, and shutdown so tasks do not outlive their intended lifecycle.

## Conclusion

For CPU-bound tasks in Java 21, parallelism should align with available processors and the algorithm's actual behavior. ThreadPoolExecutor with fixed workers and a bounded queue suits independent tasks needing load control; ForkJoinPool suits divide-and-conquer and work-stealing workloads. Virtual threads help process many blocking tasks, yet do not accelerate CPU computations and do not replace bounded-parallelism executors. Measure workloads, control queues and rejections, minimize contention, and tune worker counts based on throughput and latency.

## References

- [Java SE 21 API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [Java SE 21 API — ForkJoinPool](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ForkJoinPool.html)
- [Java SE 21 API — RecursiveTask](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/RecursiveTask.html)
- [Java SE 21 API — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java SE 21 API — CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Java SE 21 API — Runtime.availableProcessors()](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Runtime.html)
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
