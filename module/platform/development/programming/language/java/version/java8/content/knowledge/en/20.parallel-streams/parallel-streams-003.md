# Common ForkJoinPool and Shared Resources in Java Parallel Streams

## Lesson Objectives

After this lesson, you can:

1. Explain the common ForkJoinPool, how fork/join splits and merges work, and the work-stealing mechanism.
2. Understand which execution resources parallelStream() typically uses in OpenJDK, and distinguish implementation behavior from Stream API guarantees.
3. Identify contention over CPU, workers, connection pools, I/O, memory, and synchronization locks when multiple features run concurrently in the same JVM.
4. Use stateless, non-interfering operations and proper collectors, avoiding shared mutable state.
5. Understand the harm of blocking I/O in a pool meant for dividable computation and the limited role of ManagedBlocker.
6. Choose among parallelStream(), a dedicated ExecutorService, a dedicated ForkJoinPool, and virtual threads when practical requirements differ.
7. Observe, benchmark, test, and manage lifecycle without affecting other tasks.

**Version scope:** The ForkJoinPool.commonPool and Stream.parallel concepts have existed since Java 8 and **still apply on current JDKs**. Complete programs use Java 17+ to run standalone; features available from Java 21+ are clearly distinguished. This lesson does not teach legacy APIs or practices.

## 1. ForkJoinPool and work-stealing

ForkJoinPool is an ExecutorService supporting divide-and-conquer computation: **fork** a large task into smaller tasks; **join** to combine results. Under the *work-stealing* mechanism, a worker that runs out of work can take tasks from another worker's queue to balance load.

Example summing squares of numbers from 1 to 8:

~~~text
              [1,2,3,4,5,6,7,8]
                    /     \
            [1,2,3,4]    [5,6,7,8]
             /     \       /    \
          [1,2]   [3,4] [5,6]  [7,8]
             |       |     |      |
           1+4    9+16  25+36  49+64
             \      /      \    /
                30            174
                       |
                      204
~~~

Task splitting can occur across different levels. The diagram only illustrates the idea; Java does not promise to split into exactly four branches or create exactly four workers. Addition produces the correct result regardless of how branches are regrouped within a non-overflowing range.

**Parallelism** is the pool's target level of parallelism, not a guarantee that that many threads are running on the CPU at all times. Active workers, queued tasks, and actual throughput also depend on load, JDK, host, and environment limits.

## 2. The common pool is a JVM-wide resource

**ForkJoinPool.commonPool()** returns the common ForkJoinPool: a single shared pool within **the same JVM process**, not newly created per call, per module, per request, or per Stream.

~~~java
// Snippet: requires importing java.util.concurrent.ForkJoinPool
ForkJoinPool common = ForkJoinPool.commonPool();
~~~

The common pool helps reuse workers and reduces the cost of creating dedicated pools for many small tasks. In return, if multiple tasks share it, they compete for execution capacity. The common pool in JVM A is not an OS-wide shared pool with JVM B; two JVMs still contend for physical CPU and host memory like other processes.

| Concept | What to understand |
|---|---|
| Common pool | Shared ForkJoinPool within a single JVM |
| Worker | Thread used by the pool to process tasks |
| ForkJoinTask | Unit of computation that can be forked/joined |
| Parallelism | Target parallelism level, not a fixed thread count |
| Work-stealing | Workers take additional tasks to balance load |
| CPU core | Hardware resource, which may also be used by other processes |

**Do not call commonPool().shutdown() as if it were your own pool.** Java documentation explicitly states that calls to shutdown/shutdownNow do not change the running state of the common pool; attempting to close it is still an ownership design error. For application-created pools, manage shutdown according to the appropriate lifecycle.

## 3. Does Parallel Stream actually run on the common pool?

A Stream pipeline can be switched to parallel mode using Collection.parallelStream() or BaseStream.parallel():

~~~java
long sum = java.util.stream.LongStream.rangeClosed(1, 1000)
        .parallel()
        .map(n -> n * n)
        .sum();
~~~

This is a snippet compilable inside a Java method, not a standalone program.

In common **OpenJDK** implementations, when calling parallelStream from an ordinary thread, processing is typically split into ForkJoinTasks and uses the **common pool**. The calling thread may also participate directly. However, **the Stream API contract has no Executor parameter**, does not guarantee a specific pool, does not fix task counts, and does not guarantee a lambda runs on a specific thread.

Therefore:

- Do not infer that all lambdas run on threads named ForkJoinPool.commonPool-worker-*.
- Do not infer that the calling thread always stays out of the computation.
- Do not assume the task count equals the core count, worker count, or element count.
- Do not use Thread.currentThread().getName() as a business key.
- Do not rely on lambda execution order to infer result order.

Parallel mode affects **how processing is carried out**, while transformation correctness must follow the Stream contract: behavioral parameters should typically be *stateless* (not relying on changing external state) and *non-interfering* (not modifying the data source during traversal).

With an ordered List source, operations with ordering guarantees must preserve the correct result order, even though lambdas may execute in different orders. For instance, map(...).toList() on a List returns results in encounter order. Stream.toList() has existed since Java 16; it returns an unmodifiable List.

## 4. Why can different features affect one another?

Suppose a JVM simultaneously serves HTTP requests, runs a batch job, and uses CompletableFuture:

~~~text
HTTP request A -> parallelStream() --------\
                                            \
Batch job B ----> parallelStream() ----------> Shared CPU and worker group
                                            /   (typically the common pool
Async task C ----> CompletableFuture -------/    in OpenJDK)
                                                  |
                                            CPU / heap / GC
~~~

The three workloads may each be individually correct yet **contend for workers, CPU, and memory**, causing HTTP request latency to rise while a heavy batch job runs. The common pool is only one shared point; if tasks also access DB, HTTP, or files, contention increases on those resources.

For CompletableFuture.supplyAsync(...) calls and async methods that do not specify an Executor, modern JDKs typically use the common pool as the default executor. Oracle Java 25 explicitly documents using the common pool for async methods without an Executor. Older versions and configurations may have different fallback behavior when parallelism is very low; **do not rely on this fallback behavior for resource isolation**.

If you need to specify exactly where tasks are submitted, pass an Executor:

~~~java
// Snippet, with compute and executor supplied by the application:
CompletableFuture<Result> future =
        CompletableFuture.supplyAsync(this::compute, executor);
~~~

**Important:** Placing parallelStream inside a CompletableFuture task running on a dedicated Executor does not guarantee that all subtasks of the Stream also use that Executor. The fact that a JDK implementation sometimes uses the current thread's pool is an implementation detail, not a stable API for choosing a Stream's Executor.

## 5. Types of shared resources that commonly cause bottlenecks

| Resource | Scenario | Consequence |
|---|---|---|
| CPU | Multiple CPU-bound tasks running concurrently | CPU saturation, context switches, increased latency |
| Common pool workers | Long-running tasks or blocking workers | Other tasks may have to wait |
| Heap and GC | Many intermediate buffers/Lists/Maps | Increased allocation and GC pressure |
| Database connection pool | Multiple workers making concurrent JDBC calls | Connection waits, timeouts |
| HTTP connection pool | Multiple workers sending outbound requests | Connection waits, remote rate-limiting |
| synchronized/Lock | Multiple workers acquiring the same lock | Contention makes pipeline nearly sequential |
| Disk/socket I/O | Tasks waiting for data | Workers are occupied even while CPU may be idle |
| ThreadLocal | State attached to reused workers | State leaks or mix-ups across tasks |

For example, an endpoint serving many users, where each request calls parallelStream to query the DB for dozens of IDs. If the connection pool has 10 available connections, creating 100 tasks does not create 100 connections. More tasks may simply **lengthen the connection-borrowing queue** and increase timeout risk.

There is no automatic "double the workers = double the speed" relationship: the limiting resource could be CPU, locks, connection pools, external services, memory bandwidth, or the algorithm.

## 6. Example 1 — pure CPU computation and deterministic result

A suitable case for parallel Stream is sufficiently large data that can be split evenly, where each element is independent and CPU work is relatively substantial. The small program below verifies **semantics**, not to be used as a benchmark.

Create file **ParallelCompute.java**:

~~~java
import java.util.List;
import java.util.stream.IntStream;
import java.util.stream.LongStream;

public class ParallelCompute {
    public static void main(String[] args) {
        long sumSquares = LongStream.rangeClosed(1, 10)
                .parallel()
                .map(n -> n * n)
                .sum();

        List<Integer> squares = IntStream.rangeClosed(1, 5)
                .parallel()
                .map(n -> n * n)
                .boxed()
                .toList();

        System.out.println("sumSquares=" + sumSquares);
        System.out.println("squares=" + squares);
    }
}
~~~

Compile and run with JDK 17+:

~~~text
javac --release 17 ParallelCompute.java
java ParallelCompute
~~~

Stdout:

~~~text
sumSquares=385
squares=[1, 4, 9, 16, 25]
~~~

- n -> n*n is a pure function and does not access a shared counter.
- long addition to sum squares does not overflow in the example; with real data, check the numeric range.
- The List is built in the encounter order of IntStream.rangeClosed, not the order in which workers finish computing.
- The example dataset is too small to conclude parallel is faster than sequential. In practice, partitioning/scheduling/merging overhead can dominate runtime.

## 7. Shared mutable state: safety and performance bugs

The following snippet is **wrong** if run in parallel:

~~~java
// COUNTER-EXAMPLE (requires importing List, ArrayList, IntStream)
List<Integer> values = new ArrayList<>();
IntStream.range(0, 1000)
        .parallel()
        .forEach(values::add);
~~~

ArrayList is not safe when multiple threads modify its structure concurrently. Results may lose data, corrupt contents, or throw errors; observing 1000 elements in a few test runs does not prove the design is correct.

### Use a contract-compliant reduction

~~~java
// Snippet; resulting List is unmodifiable since Java 16.
List<Integer> values = IntStream.range(0, 1000)
        .parallel()
        .boxed()
        .toList();
~~~

If a specifically mutable ArrayList is needed:

~~~java
// Snippet.
List<Integer> values = IntStream.range(0, 1000)
        .parallel()
        .boxed()
        .collect(java.util.stream.Collectors.toCollection(
                java.util.ArrayList::new));
~~~

In a normal collector without CONCURRENT, Stream can use **separate intermediate containers for processing chunks**, and then merge them. Thus an ArrayList used properly through a collector can be safe even though ArrayList itself is not thread-safe. This differs from multiple threads concurrently calling add on **the same global ArrayList**.

An AtomicInteger can protect incrementing a counter; Collections.synchronizedList can protect List updates. However, synchronization increases contention and does not automatically satisfy business ordering requirements. For counting/summing problems, use count(), mapToLong(...).sum(), counting(), summingInt(), or an appropriate collector.

**Do not modify the source:** the snippet below is also wrong for a normal source ArrayList:

~~~java
// COUNTER-EXAMPLE: mutating the source being traversed.
List<Integer> source = new ArrayList<>(List.of(1, 2, 3));
source.parallelStream().forEach(n -> source.add(n * 10));
~~~

Non-interference also applies to sequential Streams: do not modify a non-concurrent source while a terminal operation is running.

## 8. Example 2 — collector instead of a shared HashMap

When summing and counting by group, use a collector so the library manages accumulation state. Do not manually write forEach updating a shared HashMap.

Create file **SafeParallelGrouping.java**:

~~~java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

public class SafeParallelGrouping {
    record Sale(String id, String region, int amount) {}

    public static void main(String[] args) {
        List<Sale> sales = List.of(
                new Sale("O1", "North", 120),
                new Sale("O2", "South", 50),
                new Sale("O3", "North", 80),
                new Sale("O4", "West", 40),
                new Sale("O5", "South", 70)
        );

        Map<String, Integer> amounts = sales.parallelStream()
                .collect(Collectors.groupingBy(
                        Sale::region,
                        TreeMap::new,
                        Collectors.summingInt(Sale::amount)
                ));

        ConcurrentMap<String, Long> counts = sales.parallelStream()
                .unordered()
                .collect(Collectors.groupingByConcurrent(
                        Sale::region,
                        Collectors.counting()
                ));

        System.out.println("amounts=" + amounts);
        System.out.println("counts=" + new TreeMap<>(counts));
    }
}
~~~

Run:

~~~text
javac --release 17 SafeParallelGrouping.java
java SafeParallelGrouping
~~~

Stdout:

~~~text
amounts={North=200, South=120, West=40}
counts={North=2, South=2, West=1}
~~~

**Learning points:**

1. groupingBy with TreeMap::new produces key-sorted results, and downstream summingInt sums amounts within each group.
2. groupingByConcurrent returns a ConcurrentMap and allows concurrent reduction without requiring encounter order; it can improve performance in some workloads but must not be assumed faster by default.
3. ConcurrentMap itself does not promise iteration order, so the program explicitly creates a TreeMap when printing.
4. If the result is Map<K, List<T>>, even if the Map is concurrent, the lists inside each group are **not automatically safe** for the application to mutate concurrently after collect.
5. Arithmetic problems still need non-overflowing numeric types when real data has large values.

## 9. Blocking I/O in the common ForkJoinPool

ForkJoinPool fits many kinds of splittable CPU work. When a worker blocks on JDBC, synchronous HTTP, slow file reads, Thread.sleep, or a synchronized lock, that worker cannot perform useful computation while waiting.

~~~text
worker A: running CPU computation
worker B: waiting for database connection
worker C: waiting for HTTP response
worker D: waiting for monitor lock
          |
          +-- subsequent tasks may be delayed
~~~

This is a symptom diagram, not an assumption that the pool has exactly four workers.

### ManagedBlocker is not magic

Java provides ForkJoinPool.ManagedBlocker and ForkJoinPool.managedBlock(...) to express certain synchronous waits; the pool **may** create or activate a spare worker when appropriate. The Java API does not promise compensation for every blocking I/O operation. Nor does ManagedBlocker create extra database connections, bypass remote rate limits, or eliminate network latency.

Practical choices:

- **CPU-bound, independent data:** try sequential Stream first, and choose parallelStream only after verifying effectiveness.
- **Blocking I/O:** use an Executor/async API with bounded concurrency, timeouts, and backpressure; avoid pushing unbounded tasks into the pool.
- **Java 21+:** virtual threads fit many I/O-waiting workloads, but they do not turn parallelStream into a virtual-thread stream and do not make CPU-bound work exceed core count.
- **Mixed work:** separate I/O calls and CPU transformations when resource control per category is needed.

## 10. Measuring the common pool without guessing threads

Diagnostic snippet:

~~~java
// Requires importing java.util.concurrent.ForkJoinPool.
ForkJoinPool pool = ForkJoinPool.commonPool();
int parallelism = pool.getParallelism();
int poolSize = pool.getPoolSize();
int active = pool.getActiveThreadCount();
long queued = pool.getQueuedTaskCount();
long steals = pool.getStealCount();
~~~

Values are **snapshots dependent on timing and environment**, so there is no fixed stdout.

| API | What it measures | Do not misunderstand |
|---|---|---|
| getParallelism() | Target parallelism level | Not the number of threads processing at every moment |
| getPoolSize() | Current worker count according to pool | Can change with load |
| getActiveThreadCount() | Estimate of active workers | Not an exact synchronized measurement |
| getQueuedTaskCount() | Estimate of tasks queued in worker queues | Does not include all application backlog |
| getStealCount() | Cumulative work-steal count | Does not by itself prove fast/slow |

Runtime.availableProcessors() also depends on JVM/container/cgroup; do not assume exact worker count equals cores minus one. When investigating performance, look simultaneously at CPU, GC, allocation, connection pool wait time, p95/p99 latency, and throughput. You can use JFR for runtime analysis and JMH for methodical microbenchmarks; do not measure fast/slow using System.currentTimeMillis around a few-element pipeline.

### Configuring common parallelism

The common pool has JVM-wide configuration mechanisms. The system property java.util.concurrent.ForkJoinPool.common.parallelism exists in the JDK, though modern Java documentation advises caution when using it; some JDKs also have APIs to adjust parallelism with version/configuration constraints. Increasing workers for one endpoint can affect CompletableFutures and other processing sharing the common pool.

**Do not treat global configuration as the first solution** for DB/I/O bottlenecks or for a single pipeline. Observe the bottleneck first and then choose where to place real limits.

## 11. Example 3 — Dedicated Executor for a task group with an execution budget

If the requirement is a group of CPU tasks with its own thread limit, passing an ExecutorService explicitly makes much clearer sense than wrapping parallelStream in a lambda hoping the Stream uses that pool.

Create file **DedicatedExecutorDemo.java**:

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.stream.IntStream;

public class DedicatedExecutorDemo {
    public static void main(String[] args)
            throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            List<CompletableFuture<Integer>> futures =
                    IntStream.rangeClosed(1, 5)
                            .mapToObj(n ->
                                    CompletableFuture.supplyAsync(
                                            () -> n * n, executor
                                    )
                            )
                            .toList();

            int sumSquares = futures.stream()
                    .mapToInt(CompletableFuture::join)
                    .sum();

            System.out.println("tasks=" + futures.size());
            System.out.println("sumSquares=" + sumSquares);
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
~~~

Run:

~~~text
javac --release 17 DedicatedExecutorDemo.java
java DedicatedExecutorDemo
~~~

Stdout:

~~~text
tasks=5
sumSquares=55
~~~

Explanation:

- All five CompletableFutures are submitted **explicitly** to the executor. At most two worker threads are created per the fixed thread pool configuration; the five tasks may wait in the queue.
- Creating tasks via **sequential** IntStream avoids introducing another uncontrolled layer of parallelism.
- After submitting all tasks, the calling thread joins the results. Do not block workers inside the same executor waiting for tasks that only that executor can complete.
- The example shuts down the program-owned pool. In a server, it is usually better to own and reuse an executor per component lifecycle rather than creating a new pool per request.
- A fixed thread pool **does not mean** the task queue has a bounded size. Under heavy load, there must be backpressure, semaphores, rejected-execution policies, or mechanisms limiting queued/running tasks.

A dedicated executor does not create new CPUs. If there are many large pools in the same JVM, oversubscription can degrade performance.

## 12. Example 4 — Dedicated ForkJoinPool using direct fork/join APIs

If you need to actively choose a ForkJoinPool, you can submit ForkJoinTask/RecursiveTask **directly** instead of relying on internal Stream API pool behavior.

Create file **DedicatedForkJoinDemo.java**:

~~~java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;

public class DedicatedForkJoinDemo {
    private static final class SumSquares extends RecursiveTask<Long> {
        private final int from;
        private final int toExclusive;

        SumSquares(int from, int toExclusive) {
            this.from = from;
            this.toExclusive = toExclusive;
        }

        @Override
        protected Long compute() {
            if (toExclusive - from <= 3) {
                long sum = 0;
                for (int n = from; n < toExclusive; n++) {
                    sum += (long) n * n;
                }
                return sum;
            }

            int mid = (from + toExclusive) / 2;
            SumSquares left = new SumSquares(from, mid);
            SumSquares right = new SumSquares(mid, toExclusive);

            left.fork();
            long rightResult = right.compute();
            return left.join() + rightResult;
        }
    }

    public static void main(String[] args) {
        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            long result = pool.invoke(new SumSquares(1, 11));
            System.out.println("sumSquares=" + result);
        } finally {
            pool.shutdown();
        }
    }
}
~~~

Run:

~~~text
javac --release 17 DedicatedForkJoinDemo.java
java DedicatedForkJoinDemo
~~~

Stdout:

~~~text
sumSquares=385
~~~

- The custom-created pool has a target parallelism of 2, independent of the common pool.
- RecursiveTask is **invoked directly** on the chosen pool. Fork/join splits the range [from, toExclusive) and then combines the summed results.
- Forking one branch, computing the other directly, and joining helps reduce unnecessary task creation; in practice, the splitting threshold should be chosen based on workload.
- Finally, the program-owned pool is shut down.
- The pattern pool.submit(() -> items.parallelStream()...) may have different pool-usage behavior across implementations; **do not treat it as an official Executor contract of Stream**.

## 13. Common mistakes when sharing resources

### 13.1. Nested parallelism without a budget

~~~java
// Counter-example of a structure that can cause overload:
// requests and process belong to the application, not a standalone program.
requests.parallelStream().forEach(request ->
        request.items().parallelStream().forEach(this::process));
~~~

Two layers of parallel can increase tasks, lock contention, and overhead. Establish **one primary parallelism boundary** based on workload; do not blindly add parallel() at every level.

### 13.2. Calling I/O inside map

~~~java
// Warning snippet, blockingClient belongs to the application.
var results = ids.parallelStream()
        .map(blockingClient::fetch)
        .toList();
~~~

If DB/HTTP connections are limited, multiplying tasks does not make the service faster. Account for total wait time, limit concurrency, and use timeouts and proper backpressure mechanisms.

### 13.3. Using ThreadLocal to carry request context

ThreadLocal holds data per **thread**, not per element or request. Pool workers are reused, and stages of the same element are not guaranteed by the API to run on the same thread. Therefore, do not assume context in ThreadLocal will follow an entire parallel pipeline. Prefer passing context explicitly. If using ThreadLocal in thread-pool systems, design cleanup and lifetime scope clearly.

### 13.4. Fire-and-forget and lifecycle

ForkJoinPool workers are typically daemon threads. Do not submit unjoined tasks and exit the program expecting the common pool to keep the JVM alive until work finishes. For tasks that must complete, manage Futures, join/get, or coordinate lifecycle explicitly.

### 13.5. Waiting for results inside tasks of a pool that is too small

If every worker of a small executor is running task A, and task A blocks waiting for task B which can only run in **that same executor**, you can create deadlock/starvation. ForkJoinPool supports certain specific join patterns, but does not make all forms of synchronous waiting safe. Avoid arbitrary future.get()/join() inside work on the same pool; design dependencies and composition clearly.

### 13.6. Assuming forEachOrdered eliminates all risks

forEachOrdered guarantees executing actions in encounter order, but it can reduce useful parallelism and does not fix mutable/shared state in earlier stages. When the goal is to build an ordered List, use map(...).toList() if appropriate.

### 13.7. Ignoring exceptions, timeouts, or cancellation

parallelStream does not automatically give each I/O task a timeout, retry, request limit, or a complete cancellation flow. If a workflow needs deadline management, consider Executor/Future and client APIs that support timeouts/cancellation.

## 14. Decision checklist

Before using parallelStream(), answer:

1. Is the data large enough and reasonably splittable? Is the work mainly CPU or blocking I/O?
2. Are lambdas stateless, non-interfering, and not mutating the source or external state?
3. Does the reduction have an associative identity/combiner when needed, and can numeric data overflow?
4. Is encounter order required, or is an unordered/concurrent collector needed?
5. What are the limits on CPU, workers, memory, DB/HTTP connections, rate limits, and locks?
6. Could this work affect other requests or jobs in the same JVM?
7. Do you need to limit in-flight tasks or queue length, wait time, and timeouts?
8. If creating a dedicated Executor/ForkJoinPool, which component manages its lifecycle and shutdown?
9. Have you benchmarked sequential vs. parallel and measured throughput, p95/p99 latency, GC, CPU, and connection waits?
10. Are you relying on parallelStream's thread names, worker count, or internal pool as a guarantee?

## 15. Self-check questions

**Question 1.** Is the common pool a new pool created on every parallelStream call?

*Answer:* No. It is a shared JVM resource in common implementations, which can be contended by multiple tasks.

**Question 2.** Can you assert that parallelStream always uses the exact number of workers equal to the core count?

*Answer:* No. The Stream API does not guarantee worker counts, thread names, or a fixed scheduling plan.

**Question 3.** Why is parallel forEach(sharedArrayList::add) wrong, whereas collect(toCollection(ArrayList::new)) is valid?

*Answer:* The former mutates the same mutable List from multiple threads; a normal collector manages intermediate containers and combines parts according to contract.

**Question 4.** If 100 tasks query the DB while the connection pool has only 10 connections, will increasing common parallelism definitely help?

*Answer:* No. Tasks may simply wait longer for connections; you need to control concurrency and measure the real bottleneck.

**Question 5.** To ensure tasks use a dedicated pool, should you just place parallelStream inside CompletableFuture.supplyAsync(..., executor)?

*Answer:* Do not treat that as an API guarantee. Submit tasks explicitly using an Executor, or use ForkJoinTask/ForkJoinPool directly.

**Question 6.** Do virtual threads help CPU processing run faster than the core count?

*Answer:* No. Virtual threads mainly help models with many I/O-waiting tasks; connection limits and rate limits are still required.

## Maintained reference documentation

- Oracle Java SE 25 — ForkJoinPool: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.html
- Oracle Java SE 25 — ForkJoinPool.ManagedBlocker: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.ManagedBlocker.html
- Oracle Java SE 25 — Stream package: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html
- Oracle Java SE 25 — CompletableFuture: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html
- Oracle Java SE 25 — Collectors: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html
- Oracle Java SE 25 — ExecutorService: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html
- Oracle Java SE 25 — Thread and virtual threads: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html

**Takeaway:** The common pool helps reuse fork/join resources within the JVM, but parallelStream is only worth using when the computation obeys the contract, the data fits, and performance is measured. For workloads requiring SLA isolation, I/O throttling, or explicit task management, intentionally use Executor/ForkJoinPool along application boundaries.
