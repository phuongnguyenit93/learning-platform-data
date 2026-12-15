# Fork/Join: Common Parallelism and Impact Across Libraries

**Parent topic:** Fork/Join. **Focus:** Understanding `ForkJoinPool.commonPool()`, `common parallelism` levels, and how the shared pool affects `CompletableFuture`, parallel streams, `Arrays.parallelSort`, `ConcurrentHashMap` bulk operations, and software/libraries built on Fork/Join. Learn how to observe, test, avoid starvation from blocking I/O, and isolate work groups when different SLAs are required.

**Audience:** Java 8+ developers operating multithreaded applications. The foundational APIs `ForkJoinPool`, `ForkJoinTask`, `CompletableFuture`, and Stream remain **supported in current Java**. The standalone programs below use **Java 17+**, specifying `javac`/`java` commands and reliable stdout. APIs added in **Java 19+** are explicitly noted and are not used in `--release 17` programs.

> **Key takeaway upfront:** The common pool is a **shared execution resource within a single JVM**, not "one pool per library." When one work group occupies common pool resources, other groups depending on it **may** experience increased wait times even when initiated by completely different APIs. **Common parallelism** is a target number of active workers, **not** a hard cap on tasks, requests, created threads, or a promise that all programs execute with exactly that many parallel workers. Do not arbitrarily raise or shrink common parallelism to "fix" a blocking I/O task; when resource isolation is needed, proactively choose a separate `Executor` for critical workloads.

## 1. What Does Fork/Join Handle?

Fork/Join is a model that splits a problem into parts that can be processed in parallel and merges the results. `ForkJoinPool` is an `ExecutorService` using a **work stealing** mechanism: workers have their own work queues and can "steal" work from other workers when idle. This is useful for CPU-bound tasks that decompose into relatively short subtasks.

Example of an array-summation problem:

```text
                       Sum(1..1000)
                      /             \
               Sum(1..500)       Sum(501..1000)
                  /    \            /    \
                 ...   ...         ...   ...
                      join results
```

When a `RecursiveTask` calls `fork()` to push a piece of work and later `join()` to retrieve its result, the pool can distribute pieces across workers. The goal is to **reduce CPU processing time** when split/merge overhead is reasonable, not to increase concurrency endlessly.

### 1.1. Three Commonly Confused Entities

- `ForkJoinPool`: the object managing the **worker set and scheduling**; may be the common pool or an application-created private pool.
- `ForkJoinTask`: the unit of computation executed by the pool; common implementations are `RecursiveTask<V>` (returns a result) and `RecursiveAction` (returns no result).
- `ForkJoinPool.commonPool()`: returns a **shared common pool** existing at the JVM level (not created anew on each call).

`ForkJoinPool.commonPool() == ForkJoinPool.commonPool()` is true by reference within the same JVM. A `new ForkJoinPool(2)` is **distinct** from the common pool, has its own parallelism and lifecycle, and should be shut down appropriately when no longer needed.

### 1.2. Work Stealing Does Not Mean All Parallel APIs Use the Same Executor

A library **may** be built on `ForkJoinPool` yet create its own pool, or use `ThreadPoolExecutor`, virtual threads, or a non-blocking event loop instead. The word "parallel" in an API name **does not prove** it uses the common pool.

Distinguish among:

1. **API guarantees** documented in Javadoc, such as `CompletableFuture` async methods without an `Executor`.
2. **Typical JDK implementation behavior**, such as parallel streams called from application code outside a Fork/Join worker typically executing via the common pool.
3. **Third-party library behavior**, which may configure private executors or change schedulers across versions.

Never guess the executor from thread names without verifying the library's contract.

## 2. What Is Common Parallelism?

`ForkJoinPool.getCommonPoolParallelism()` returns the **target parallelism level** of the common pool. `ForkJoinPool.commonPool().getParallelism()` queries the target level of that pool itself.

In normal operation, this level relates to the number of CPUs the JVM considers available, common pool configuration, and JDK version. Do not hardcode formulas like "always N-1" or "always N" across all JVMs, containers, and configurations. **Read the value directly in the live process**, as the JVM may see a different CPU quota/count than the physical host.

Other related concepts:

| Metric | Meaning | Should Not Be Misunderstood As |
| --- | --- | --- |
| `Runtime.getRuntime().availableProcessors()` | Available processors as seen by the JVM | Absolute physical cores on the host |
| `ForkJoinPool.getCommonPoolParallelism()` | Common pool target parallelism | Maximum request count |
| `pool.getParallelism()` | Target parallelism of the pool | Exact threads currently running |
| `pool.getPoolSize()` | Workers started and not yet terminated | Workers actively executing CPU code |
| `pool.getRunningThreadCount()` | Estimated workers not blocked by join/managed sync | Tasks waiting in queues |
| `pool.getActiveThreadCount()` | Estimated workers running or stealing tasks | Successful business requests |
| `pool.getQueuedTaskCount()` | Estimated tasks in worker queues | Total unstarted tasks overall |
| `pool.getQueuedSubmissionCount()` | Estimated submitted tasks not yet running | Tasks inside worker queues |
| `pool.getStealCount()` | Estimated total completed steals | A complete throughput metric |

**Core point:** Parallelism of 4 does not mean only 4 tasks are created, nor does it guarantee only 4 threads ever exist. The pool may use spare workers when existing workers are recognized as blocked via supported mechanisms. Conversely, available workers do not create extra physical CPUs.

### 2.1. Parallelism Is Not Queue Size

Parallelism configuration bounds the target **active worker capacity**; it does not impose a maximum number of submitted requests. Very many tasks can sit in queues, each consuming metadata/memory and increasing latency. When **admission/backpressure** is needed, use dedicated capacity controls rather than treating `getParallelism()` as a quota.

### 2.2. Parallelism Is Not Speed

Increasing from 4 to 8 does not guarantee doubling throughput:

- If the machine only has 4 effective cores, 8 CPU-heavy tasks will contend for CPU.
- Code may have locks, shared state, memory bandwidth contention, cache misses, or GC bottlenecks.
- Overly small tasks spend more on split/queue/join overhead than real work.
- I/O-dependent tasks spending time waiting may bottleneck on downstream resources, not CPU.
- Workloads sharing the common pool contend with each other.

**Prioritize classifying the work and measuring actual CPU** before tuning parallelism.

## 3. Who Can Use the Common Pool in Current Java?

Several different APIs may touch the same resource:

| Component | When Shared? | Guarantee to Understand |
| --- | --- | --- |
| `ForkJoinPool.commonPool().submit(...)` | Called directly | **Definitely** submits to the common pool |
| `ForkJoinTask.fork()` | When running outside a specific Fork/Join worker | Has mechanism using common pool for external forks |
| `CompletableFuture.supplyAsync(supplier)` | No executor passed | Defaults to common pool when parallelism > 1; low-parallelism exception applies |
| `CompletableFuture.runAsync(runnable)` | No executor passed | Same default rule |
| `thenApplyAsync(fn)`, `thenCombineAsync(...)` | No executor passed | Uses `CompletableFuture`'s default async executor |
| `parallelStream()` and `stream().parallel()` | JDK parallel pipeline | Typically uses common pool, though Stream API does not commit to a specific executor name |
| `Arrays.parallelSort(...)` | Array large enough for parallel tasks | JDK docs explicitly state common pool is used for parallel tasks |
| `Arrays.parallelPrefix(...)` / `parallelSetAll(...)` | Parallelizable array operations | Depends on JDK implementation and granularity; check Javadoc/runtime |
| `ConcurrentHashMap` bulk `forEach/search/reduce` | When `parallelismThreshold` permits | Javadoc specifies parallel computations use the common pool |
| Third-party libraries | If the library chooses default FJP / `CompletableFuture` async | Do **not** assume all libraries share the pool; check contract and configuration |

**Important consequence:** Module A using `parallelStream` can suffer latency impact when Module B uses `CompletableFuture.runAsync` for blocking work, because both may need workers from the same pool. An `Arrays.parallelSort` on a large array can also contend for workers with bulk `ConcurrentHashMap` reductions inside the same JVM.

Do not assume every call to each API always creates an actual task on a common pool worker. Libraries may take a **sequential** branch for small data or execute part of the work on the **calling thread**. Distinguish the **possibility** of using the common pool from a **guarantee** that every element runs on a pool worker.

## 4. `CompletableFuture`: Default Cross-Module Impact

Standard `CompletableFuture` specifies that async methods **without an `Executor` argument** primarily use `ForkJoinPool.commonPool()`, **if the pool supports more than one parallel worker**. At lower parallelism, the standard implementation uses an executor that creates one thread per async task. For non-static methods, subclasses may override `defaultExecutor()` (Java 9+ API), so do not assume every subclass behaves identically.

Example:

```java
CompletableFuture<String> fromNetwork =
        CompletableFuture.supplyAsync(
                () -> blockingRemoteCall()); // No executor!
```

This is an **illustrative anti-pattern** where `blockingRemoteCall()` is undefined; it is not a standalone program.

**Risks:**

1. With no explicit executor selected, blocking tasks can occupy shared workers.
2. Other libraries running CPU tasks on the common pool may have to wait.
3. Conversely, a pipeline can be impacted when `parallelStream`/`parallelSort` runs heavy CPU work.
4. When `getCommonPoolParallelism() <= 1`, standard `CompletableFuture` may create a **new thread per async task**, not "one shared worker." Forcing parallelism low can unexpectedly spike thread counts.
5. Changing common parallelism changes resources **for the entire JVM**, not just one submodule.

### 4.1. Three Callback Forms Do Not Behave Identically

```java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(
                this::fetchBlocking, ioExecutor)
        .thenApply(this::parseTiny)
        .thenApplyAsync(this::cpuHeavy, cpuExecutor);
```

This is a **snippet inside a class** without declaring `Result`, the methods, or the executors.

- `supplyAsync(..., ioExecutor)` dispatches the blocking operation to a dedicated I/O pool.
- `thenApply(...)` is **not async**; the callback may execute on the thread completing the stage or another thread triggering completion. It is **not** guaranteed to stay on the I/O executor, nor does it **automatically switch** to the CPU executor.
- `thenApplyAsync(..., cpuExecutor)` dispatches the CPU-heavy step to the specified CPU executor.
- Writing `thenApplyAsync(this::cpuHeavy)` **without an executor** generally reverts to the default executor/common pool rather than **inheriting** `ioExecutor`.

### 4.2. When the Callback Is Blocking I/O

With blocking HTTP/JDBC, the `supplyAsync` thread can remain held until I/O finishes. "Async" here means **the caller does not wait directly**, not that the underlying API becomes non-blocking.

If a library already offers a non-blocking API returning `CompletableFuture` like `HttpClient.sendAsync` (Java 11+), use the returned future directly and chain onto it instead of wrapping it in `supplyAsync(() -> client.sendAsync(...).join())`. Pushing `join` onto a worker just to block waiting for another future wastes worker resources.

### 4.3. Cross-Module Starvation

Suppose Library X has 20 `CompletableFuture.supplyAsync` calls waiting on slow queries; Library Y uses `parallelStream` for CPU computation over a dataset; Module Z runs parallel array operations. If all rely on the common pool in the same JVM, waiting workers can reduce workers available to serve Y/Z computations.

This is a **slowdown/starvation risk**, not a claim of "guaranteed deadlock" on every JDK. `ForkJoinPool` has worker compensation for certain recognized blocking patterns, but **no guarantee** of compensating for all external blocking I/O or synchronization.

## 5. Parallel Stream: "Parallel" Does Not Mean "Dedicated Pool"

Expressions:

```java
long sum = data.parallelStream()
        .mapToLong(this::calculate)
        .sum();

long other = data.stream()
        .parallel()
        .mapToLong(this::calculate)
        .sum();
```

This is an **illustrative snippet inside a class** where `data` and `calculate` are undefined. Both request parallel execution of the pipeline, yet the Stream API **provides no executor parameter** on `parallel()` or `parallelStream()`.

In common JDKs, parallel streams run via Fork/Join and typically involve the common pool when the caller is outside Fork/Join. However:

- The `java.util.stream` spec **does not commit to a fixed pool** in all circumstances.
- A pipeline started inside a ForkJoin worker may be affected by how the implementation picks the current pool; **do not rely on this behavior as a guaranteed public API for isolation**.
- The calling thread may execute **part** of the pipeline; do not assert that every element is mapped by `ForkJoinPool.commonPool-worker-N`.
- For small element counts or lightweight work, parallel execution can be **slower** than sequential due to split/merge overhead.

### 5.1. Stream Lambda Requirements

Mapper/filter/reducer functions used in a parallel stream should be **stateless and non-interfering**, and must not mutate the traversed data source when the source does not support concurrent mutation. Example:

```java
List<Integer> output = new ArrayList<>();
data.parallelStream().forEach(output::add); // Wrong for ArrayList.
```

This is an **anti-pattern** where `data` is undeclared, not safe code. `ArrayList.add` is not thread-safe when workers write concurrently.

The right approach is usually an appropriate collector:

```java
List<Integer> output = data.parallelStream()
        .map(x -> x * 2)
        .toList();
```

This is a method snippet with `data` of type `List<Integer>`; `Stream.toList()` was added in **Java 16+**, so it works on Java 17+ but **will not compile on Java 8**. On Java 8, use `collect(Collectors.toList())` and do not assume the resulting collection shares the same mutability contract across APIs.

### 5.2. What Does Blocking Inside a Mapper Cause?

`parallelStream().map(x -> synchronousHttpCall(x))` can make workers wait on the network. This usually conflicts with CPU-bound Fork/Join goals and easily slows down other work sharing the pool. Use proper I/O APIs, a dedicated I/O executor, and **cap concurrent requests**.

Do not merely increase `common.parallelism` for this case; raising it may add workers, but it does not solve connection pools, downstream rate limits, or memory pressure.

### 5.3. Are Nested Parallel Streams Safe?

A parallel stream invoking another parallel stream can spawn many more subtasks and significantly raise scheduling complexity. Some inner operations run few tasks, while others can cause contention. Do not assume two levels of parallelism yield effective "squared parallelism."

For nested data processing, it is usually better to choose **one split level with sufficient granularity**, avoiding `parallel()` at every layer. Computing the same result does not imply similar performance; use profiling and benchmarks.

## 6. `Arrays.parallelSort` and `parallelPrefix`: Not Isolated Modules

`Arrays.parallelSort` in Java 8+ uses a sort-merge algorithm that can split an array into parts and sort/merge them. Javadoc explicitly states the **ForkJoin common pool** is used to execute the parallel tasks; for small arrays, the algorithm may fall back to a sequential branch.

```java
Integer[] values = {8, 1, 5, 3, 2};
Arrays.parallelSort(values);
System.out.println(Arrays.toString(values));
// [1, 2, 3, 5, 8]
```

This is a **method snippet** importing `java.util.Arrays`. This array is far too small to benchmark Fork/Join, though the sort is still correct.

### 6.1. Why Does This Affect "Seemingly Unrelated Libraries"?

Module A may call `Arrays.parallelSort` while aggregating a report; Module B launches `CompletableFuture.supplyAsync` without an executor; Module C runs `parallelStream`. If these implementations share the common pool, they can contend for workers and cache/CPU. Performance degradation surfaces in **Module B**, while the cause comes from **Module A's** large report run.

Do not conclude Module B is slowed down by the pool solely from one thread-dump snapshot. Measure queues, CPU, latency, and time correlation across workloads.

### 6.2. `parallelPrefix` and `parallelSetAll`

`Arrays.parallelPrefix` applies an accumulation in parallel. The combining function should be **associative and side-effect-free** per contract. `Arrays.parallelSetAll` also uses parallel execution to apply an index-based generator.

**Watch out for floating-point addition:** Floating-point arithmetic is not strictly associative over real numbers due to order-dependent rounding, so parallel `double` prefix/reductions can differ slightly from sequential results. Do not treat that discrepancy as proof that the common pool corrupted data; it is a constraint of floating-point operations and associativity order.

## 7. `ConcurrentHashMap` Bulk Operations Also Add Load to the Common Pool

`ConcurrentHashMap` provides bulk operations:

- `forEach(parallelismThreshold, action)` and transformer overloads.
- `search(parallelismThreshold, searchFunction)`.
- `reduce...(...)`, `reduceValuesToInt`, `reduceEntries`, and overloads.

These methods accept `parallelismThreshold` — an **estimated element-count threshold** for choosing sequential execution vs. splitting into subtasks:

- `Long.MAX_VALUE`: **suppresses parallelism** for this bulk operation.
- `1`: encourages maximum parallelism per the bulk operation's mechanism, if data/resources permit.
- An intermediate threshold: trades off overhead against throughput.

`ConcurrentHashMap` Javadoc confirms that the common pool is used for parallel computations in bulk operations. **This threshold is not a worker count**; `parallelismThreshold=1` does not mean "run one thread," but rather the entry-count threshold to start splitting work.

### 7.1. Example: Summing Values with Threshold 1

```java
ConcurrentHashMap<String, Integer> values =
        new ConcurrentHashMap<>();
values.put("a", 2);
values.put("b", 3);
values.put("c", 4);

int total = values.reduceValuesToInt(
        1,
        Integer::intValue,
        0,
        Integer::sum);
// total == 9
```

This is a method snippet importing `java.util.concurrent.ConcurrentHashMap`. `basis=0` is the additive identity; `Integer::sum` is associative and commutative for `int` arithmetic modulo $2^{32}$, fitting a non-overflowing demo.

### 7.2. Parallel Execution Does Not Provide a Map-Wide Atomic Snapshot

`ConcurrentHashMap` allows concurrent updates while a bulk operation runs; a `reduce` call does not necessarily represent an **atomic map-wide snapshot** if writers continue modifying entries. `parallelismThreshold` only controls work splitting; it **does not** turn `reduce` into a snapshot transaction.

If a strict audit total is needed under concurrent writers, synchronization/snapshotting must be designed per domain requirements. `reduceValuesToLong(1,...)` does not guarantee a final result consistent with a single linearizable instant across the entire map.

### 7.3. Do Not Use the Threshold to "Isolate from Other Libraries"

A library calling `ConcurrentHashMap.forEach(1, ...)` may use the common pool. Raising the threshold to `Long.MAX_VALUE` removes parallel splitting for that specific bulk call, but **does not isolate all calls** in the application and does not replace executor design. Choose thresholds based on map size, per-entry cost, CPU availability, and benchmarks.

## 8. Java 17+ Program: Multiple APIs Computing Results Together

Create **`CommonPoolConsumersDemo.java`**:

```java
import java.util.Arrays;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ForkJoinPool;
import java.util.stream.IntStream;

public class CommonPoolConsumersDemo {
    public static void main(String[] args) {
        ForkJoinPool common = ForkJoinPool.commonPool();

        System.out.println("Same common instance: "
                + (common == ForkJoinPool.commonPool()));

        CompletableFuture<Integer> future =
                CompletableFuture.supplyAsync(() -> 21)
                        .thenApplyAsync(n -> n * 2);
        System.out.println("CF result: " + future.join());

        int parallelSum = IntStream.rangeClosed(1, 1_000)
                .parallel()
                .sum();
        System.out.println("Parallel sum: " + parallelSum);

        Integer[] numbers = {8, 1, 5, 3, 2};
        Arrays.parallelSort(numbers);
        System.out.println("Sorted: " + Arrays.toString(numbers));

        ConcurrentHashMap<String, Integer> map =
                new ConcurrentHashMap<>();
        map.put("a", 2);
        map.put("b", 3);
        map.put("c", 4);

        int mapSum = map.reduceValuesToInt(
                1, Integer::intValue, 0, Integer::sum);
        System.out.println("Map bulk sum: " + mapSum);

        int taskResult = common.submit(() -> 7).join();
        System.out.println("Task result: " + taskResult);
    }
}
```

Run:

```bash
javac --release 17 CommonPoolConsumersDemo.java
java CommonPoolConsumersDemo
```

**Stdout:**

```text
Same common instance: true
CF result: 42
Parallel sum: 500500
Sorted: [1, 2, 3, 5, 8]
Map bulk sum: 9
Task result: 7
```

**Proper interpretation:**

1. Both `ForkJoinPool.commonPool()` calls return the same pool object in the JVM.
2. `CompletableFuture.supplyAsync/thenApplyAsync` omit an executor, so they use the default executor mechanism described in Javadoc; worker names are not checked because very low parallelism settings can trigger fallback.
3. `IntStream` sums `1..1000` to `500500`, a mathematical result independent of task ordering; how many workers the parallel stream uses is an execution detail not asserted in this stdout.
4. `Arrays.parallelSort` can use the common pool when actually splitting an array; the small demo array may sort sequentially.
5. `ConcurrentHashMap.reduceValuesToInt(1,...)` produces `9`; snapshot skew under concurrent writers does not occur because the demo has no concurrent writers.
6. `common.submit(() -> 7)` **definitely** submits to that pool.
7. No call prints scheduling order, thread IDs, or processor counts; that is why stdout is **deterministic** in standard JDK 17+ environments.

This demo verifies several APIs and their results; it is **not** a contention/common-pool benchmark or proof that every operation always uses a common pool worker.

## 9. Cross-Impact: A Shared Pool Can Be Occupied by Blocking

`ForkJoinPool` is optimized for work that can fork and join effectively. In a request-serving application, a common mistake is putting blocking network/DB/stream-read tasks into an async stage without specifying an executor.

Risky architectural example:

```java
CompletableFuture<Data> a =
        CompletableFuture.supplyAsync(
                () -> jdbcRepository.load(id));

CompletableFuture<Summary> b =
        CompletableFuture.supplyAsync(
                () -> cpuHeavyReport());
```

This is **illustrative code missing declarations**, not a standalone program. Both `supplyAsync` calls pick the default async executor. If the JDBC side waits on a connection or socket for a long time, the CPU report part may have to compete with other tasks for workers.

### 9.1. What Is Thread Starvation?

**Starvation** occurs when a group of tasks does not receive sufficient execution time/resources within the needed timeframe, even though they are ready to run. It differs from **deadlock**: deadlock is a wait cycle that can never make progress; starvation can simply be waiting far too long.

Possible scenario:

```text
common pool target parallelism = P
        |
        +-- many tasks A waiting on blocking I/O
        +-- CPU stage B ready to run
        +-- parallel stream C splitting work
        +-- Arrays.parallelSort D submitting tasks
        |
        V
active CPU capacity drops / queue wait grows
        |
        +-- latency of B/C/D increases even though code did not change
```

The diagram is a **risk model**, not a fixed scheduling specification for every JDK. Many join/managed-blocking cases can be compensated with workers by the pool, so one cannot claim a blocking task permanently holds exactly one of the `P` workers.

### 9.2. Worker Compensation and `ManagedBlocker`

`ForkJoinPool` can detect some cases where a worker is blocked by a join or `ForkJoinPool.ManagedBlocker` and add workers to maintain parallelism. `ForkJoinPool.managedBlock(blocker)` lets you declare a potentially blocking operation per the `ManagedBlocker` contract.

**However:**

- Worker compensation is a runtime capability, **not** a promise that every wait or blocked I/O is compensated.
- Javadoc warns there is no guarantee of proper adjustment for blocking I/O or unmanaged synchronization.
- Extra workers do not create extra physical CPUs; they help avoid leaving CPUs idle while tasks are waiting.
- Spare-worker limits and JVM resources can restrict compensation.
- Adding work-stealing/`managedBlock` everywhere **does not replace timeouts and backpressure** for DB/network.

In service design, it is usually better to **avoid using the common pool for long blocking I/O**, rather than trying to rescue it with `managedBlock` when executors can be separated from the start.

### 9.3. Can `join()` Help or Introduce Risk?

In pure CPU Fork/Join, `RecursiveTask.join()` includes coordination to avoid pointless waiting when a worker can execute other work. However, if a task running in a small executor **submits a child task to that same executor and performs a blocking wait the scheduler cannot resolve**, it can cause starvation or deadlock.

Do not conclude "every `join` deadlocks" — that is false. Distinguish `RecursiveTask.fork()/join()` in divide-and-conquer algorithms from `CompletableFuture.join()` blocking a thread waiting for I/O or dependent futures. With `CompletableFuture`, prefer `thenCompose`/`thenCombine` over callbacks that spawn child tasks and block waiting for their results.

## 10. Isolating with Explicit Executors: A Practical Strategy

The goal of splitting pools is to prevent **a slow dependency** from directly occupying workers needed by **critical CPU computations**. With `CompletableFuture`:

```java
CompletableFuture<Data> loaded =
        CompletableFuture.supplyAsync(
                () -> blockingLoad(), ioExecutor);

CompletableFuture<Result> calculated =
        loaded.thenApplyAsync(
                data -> cpuTransform(data), cpuExecutor);
```

This is an **architectural pattern** with hypothetical methods/types; it does not run standalone.

- `ioExecutor`: a pool serving blocking I/O, sized by connections/downstream capacity, with explicit queue/admission controls.
- `cpuExecutor`: a pool dedicated to CPU work, choosing parallelism based on available CPUs and actual measurements.
- `thenApplyAsync(..., cpuExecutor)`: intentionally moves the CPU-heavy stage onto the CPU executor.
- If `thenComposeAsync(..., cpuExecutor)` returns an I/O future, that I/O future **does not turn into** CPU work; its inner stage still follows its own executor.
- Tiny callbacks like renaming a field can use non-async `thenApply` to avoid overhead; do not force every stage to be async at all costs.

### 10.1. This Is Scheduling Isolation, Not Absolute Physical CPU Isolation

Both executors **still share CPU, RAM, GC, network, and DB** of the JVM/machine. Separate pools prevent CPU workers from being directly trapped inside a blocking I/O call, but if both groups burn CPU or allocate heavily, they still affect one another.

When genuinely different SLAs/priorities are required, beyond separate executors you may also need admission control, thread priority policies, process/container isolation, and downstream resource controls.

### 10.2. Do Not Create a New Executor per Request

`Executors.newFixedThreadPool(4)` per request creates new worker groups and queues, adding memory overhead and shutdown complexity. Manage pools at the service or module lifecycle level with bounds and observability. The worker count `4` is purely **illustrative**, not applicable to every application.

### 10.3. Fixed Thread Pools Have an Unbounded Default Queue

`Executors.newFixedThreadPool(n)` creates a pool with a fixed worker count, but its default queue can hold a huge number of tasks. If a service receives unbounded load, simply "having a separate pool" is **not enough** to prevent queue growth, OOM, or high latency.

Consider `ThreadPoolExecutor` with a bounded `ArrayBlockingQueue`, a `RejectedExecutionHandler`, or semaphores/rate limiters/admission control. When the queue is full, return an explicit overload error instead of silently accumulating tasks or dragging event-loop threads into blocking I/O via `CallerRunsPolicy`.

## 11. Runnable Java 17+: While I/O Waits, CPU Still Progresses

Create **`IsolatedExecutorStagesDemo.java`**:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class IsolatedExecutorStagesDemo {
    static String simulatedBlockingIo(
            CountDownLatch started,
            CountDownLatch release) {
        started.countDown();

        try {
            release.await();
            return "loaded";
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("interrupted", ex);
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService io = Executors.newSingleThreadExecutor(
                task -> new Thread(task, "io-worker"));
        ExecutorService cpu = Executors.newSingleThreadExecutor(
                task -> new Thread(task, "cpu-worker"));

        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            CompletableFuture<String> blocked =
                    CompletableFuture.supplyAsync(
                            () -> simulatedBlockingIo(
                                    started, release),
                            io);

            started.await();

            CompletableFuture<Integer> fastCpu =
                    CompletableFuture.supplyAsync(
                            () -> 21 * 2, cpu);

            System.out.println("CPU while IO waits: "
                    + fastCpu.get(3, TimeUnit.SECONDS));

            release.countDown();
            System.out.println("IO result: " + blocked.join());

            CompletableFuture<String> routed =
                    CompletableFuture.supplyAsync(
                            () -> Thread.currentThread()
                                    .getName(), io)
                            .thenApplyAsync(
                                    first -> first + " -> "
                                            + Thread.currentThread()
                                                    .getName(),
                                    cpu);

            System.out.println("Route: " + routed.join());
        } finally {
            release.countDown();
            io.shutdown();
            cpu.shutdown();
            io.awaitTermination(3, TimeUnit.SECONDS);
            cpu.awaitTermination(3, TimeUnit.SECONDS);
        }
    }
}
```

Run:

```bash
javac --release 17 IsolatedExecutorStagesDemo.java
java IsolatedExecutorStagesDemo
```

**Stdout when the machine provides normal execution time:**

```text
CPU while IO waits: 42
IO result: loaded
Route: io-worker -> cpu-worker
```

`fastCpu.get(3, TimeUnit.SECONDS)` sets a **test-protection deadline**: on an unusually overloaded machine, the program might throw `TimeoutException` instead of printing the first line. This is a reasonable trade-off for a deadline-guarded concurrency test, not a completion-time guarantee on every machine.

**Why this example is useful:**

1. Latch `started` confirms the I/O thread has entered the waiting function.
2. Meanwhile, a CPU task is still dispatched to the other executor without waiting for the I/O thread to return.
3. `release` opens **only after** the CPU result is retrieved, clearly demonstrating worker isolation.
4. The `routed` pipeline sends the supplier to the I/O executor and the CPU continuation to the CPU executor; thread names are used only to verify executor selection, not as request IDs.
5. `finally` opens the latch even on exception, shuts down the pools, and awaits termination with a bound so the JVM does not stay alive indefinitely.
6. `CountDownLatch.await` is merely a **wait simulation**, not representative of real HTTP/JDBC throughput.

**Do not use this demo to conclude that splitting pools makes every application faster.** It verifies a specific scheduling property; performance must be measured with load tests and real-environment metrics.

## 12. Creating a Private `ForkJoinPool` for Divide-and-Conquer Algorithms

If a library or application directly implements a `RecursiveTask` algorithm, it can create a private pool with explicit parallelism:

```java
ForkJoinPool reportPool = new ForkJoinPool(2);

try {
    long result = reportPool.invoke(
            new SumTask(1, 1_001));
} finally {
    reportPool.shutdown();
}
```

This is a snippet inside a class with `SumTask` (defined in the full example below). `2` is the parallelism of the **private pool**, leaving the global common pool untouched. For algorithms with moderate-to-large CPU tasks, this isolates execution scheduling from default `CompletableFuture` calls.

### 12.1. When Should You Create a Private Pool?

Reasonable justifications:

- Heavy CPU reporting needing a different parallelism level or SLA than normal workloads.
- Wanting separate measurement/bounding for Fork/Join task streams.
- Deeply decomposed, costly `RecursiveTask` computations.
- Wanting application-controlled pool lifecycle.
- Not wanting one module to use a pool shared across other services.

Do not create **hundreds of private pools**, as that causes CPU oversubscription and high management overhead; private pools are not free.

### 12.2. Why Not Force a Parallel Stream to Run on a Private `ForkJoinPool` via Tricks?

Some examples place `parallelStream` inside `privatePool.submit(() -> ...).join()` and observe it using `privatePool` workers on some JDKs. However, the Stream API **provides no executor parameter** and does not promise how pool selection works when called from a ForkJoin worker. That may be an implementation detail and **should not be relied upon to provide isolation as a long-term API contract**.

When the primary requirement is **executor control**, prefer APIs taking an `Executor` parameter, write `RecursiveTask`/`ForkJoinPool` yourself for divide-and-conquer algorithms, or pick a parallel-processing library that publishes an explicit scheduler. Do not write tests relying on thread names and treat that as a `parallelStream` contract.

## 13. Runnable Java 17+: `RecursiveTask` on a Private Pool

Create **`PrivateForkJoinPoolDemo.java`**:

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;

public class PrivateForkJoinPoolDemo {
    static final class SumTask extends RecursiveTask<Long> {
        private final int from;
        private final int toExclusive;

        SumTask(int from, int toExclusive) {
            this.from = from;
            this.toExclusive = toExclusive;
        }

        @Override
        protected Long compute() {
            if (toExclusive - from <= 100) {
                long sum = 0;
                for (int n = from; n < toExclusive; n++) {
                    sum += n;
                }
                return sum;
            }

            int middle = (from + toExclusive) >>> 1;
            SumTask left = new SumTask(from, middle);

            left.fork();
            long right = new SumTask(
                    middle, toExclusive).compute();

            return left.join() + right;
        }
    }

    public static void main(String[] args) {
        ForkJoinPool privatePool = new ForkJoinPool(2);

        try {
            System.out.println("Private parallelism: "
                    + privatePool.getParallelism());
            System.out.println("Different from common: "
                    + (privatePool != ForkJoinPool.commonPool()));
            System.out.println("Private sum: "
                    + privatePool.invoke(
                            new SumTask(1, 1_001)));
        } finally {
            privatePool.shutdown();
        }
    }
}
```

Run:

```bash
javac --release 17 PrivateForkJoinPoolDemo.java
java PrivateForkJoinPoolDemo
```

**Stdout:**

```text
Private parallelism: 2
Different from common: true
Private sum: 500500
```

**Explanation:**

- `new ForkJoinPool(2)` creates a private pool with target 2.
- `privatePool != ForkJoinPool.commonPool()` is `true` because they are two distinct instances.
- `SumTask` splits the sum `1..1000` into segments, computes the right part in the current worker, `fork`s the left part, and `join`s the result; the final sum is `500500`.
- `shutdown` only stops the private pool. Do not call `shutdown` on the common pool hoping to drain all async work in the application.
- The threshold `100` is an **illustrative threshold**; in practice, choose based on problem size and overhead rather than using `100` as a production constant.

### 13.1. Fork/Join Does Not Suit Every Task Type

If every subtask calls blocking APIs or holds long locks, work-stealing advantages can be curtailed. For blocking I/O, choose an appropriate I/O executor or virtual threads; for divide-and-conquer CPU work, a private `ForkJoinPool` can make sense. Do not replace a `ThreadPoolExecutor` that manages queues and backpressure well with a `ForkJoinPool` just because "Fork/Join" sounds faster.

## 14. Testing Parallel Streams, Prefix Operations, and Side Effects Properly

A test like:

```java
stream.parallel().forEach(
        x -> nonThreadSafeList.add(x));
```

is an anti-pattern if the list is unsynchronized. When multiple workers add elements, items can be lost or state corrupted; this bug comes from shared mutable state, not from "common parallelism being too small."

**Good practice:** use map/reduce/collect with stateless and associative functions when deterministic results are needed, then verify against an independent expected value.

### 14.1. Runnable Java 17+: Scheduling-Order-Independent Results

Create **`SafeParallelOperationsDemo.java`**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.IntStream;

public class SafeParallelOperationsDemo {
    public static void main(String[] args) {
        long sumOfSquares =
                IntStream.rangeClosed(1, 1_000)
                        .parallel()
                        .mapToLong(x -> (long) x * x)
                        .sum();

        List<Integer> doubled =
                IntStream.rangeClosed(1, 5)
                        .parallel()
                        .map(x -> x * 2)
                        .boxed()
                        .toList();

        int[] prefix = {2, 1, 0, 3};
        Arrays.parallelPrefix(prefix, Integer::sum);

        System.out.println("Squares: " + sumOfSquares);
        System.out.println("Doubled: " + doubled);
        System.out.println("Prefix: " + Arrays.toString(prefix));
    }
}
```

Run:

```bash
javac --release 17 SafeParallelOperationsDemo.java
java SafeParallelOperationsDemo
```

**Stdout:**

```text
Squares: 333833500
Doubled: [2, 4, 6, 8, 10]
Prefix: [2, 3, 3, 6]
```

**Why it is deterministic:** The sum-of-squares formula for `1..1000` yields `333833500` without `long` overflow. `IntStream.rangeClosed` is an **encounter-ordered** source; `toList()` preserves encounter order when the source is ordered per contract. `Arrays.parallelPrefix` with `int` addition yields a fixed prefix sum on small data. There is no shared mutable `ArrayList.add` inside a mapper.

If `forEach` is used, action order is not guaranteed in a parallel pipeline; `forEachOrdered` can preserve encounter order when required, though it may add synchronization and reduce throughput. Do not enforce order when business logic does not actually need it.

## 15. Configuring Common Parallelism: JVM-Wide, Not per Library

A historical system property still supported by the JDK:

```text
java.util.concurrent.ForkJoinPool.common.parallelism
```

It can be passed at JVM startup, for example:

```bash
java -Djava.util.concurrent.ForkJoinPool.common.parallelism=2 CommonParallelismProbe
```

On **JDK 17** and versions prior to JDK 19, this is one of the mechanisms for configuring the common pool. However, in **current JDK 26 Javadoc**, using this system property is noted as **discouraged**, and `ForkJoinPool.setParallelism(int)` is documented as the option for adjusting target parallelism (added in **Java 19**). **Do not call `setParallelism` from code compiled with `--release 17`**, because that API does not exist in that target.

**What not to do:** in a shared library, arbitrarily modify the common pool configuration for the entire JVM just to speed up one part. That can alter scheduling/throughput/latency for `CompletableFuture`, parallel streams, `Arrays.parallelSort`, CHM bulk ops, and other application code.

### 15.1. Several Other Properties from `ForkJoinPool` Javadoc

Current JDKs also support these common-pool configuration system properties:

| Property | Brief Meaning |
| --- | --- |
| `java.util.concurrent.ForkJoinPool.common.parallelism` | Target parallelism of the common pool; JDK 26 recommends avoiding it if possible |
| `java.util.concurrent.ForkJoinPool.common.threadFactory` | Class implementing `ForkJoinWorkerThreadFactory` for the common pool |
| `java.util.concurrent.ForkJoinPool.common.exceptionHandler` | Handler for uncaught worker exceptions |
| `java.util.concurrent.ForkJoinPool.common.maximumSpares` | Limit on extra workers when maintaining target parallelism; JDK 26 documents default 256 |

**Do not treat `maximumSpares=256` as a promise that the JVM always spawns 256 extra workers**; it is a JDK design cap, while actual spare creation depends on wait conditions, resources, and runtime algorithms.

Do not set the parallelism property to `0` trying to "turn off" all async tasks. Javadoc strongly warns that some tasks may not execute as expected, and implementations may exhibit special behavior for intrinsically async tasks.

### 15.2. The `setParallelism` API Is for JDK 19+ Only

In Java 19+ code, one can call:

```java
ForkJoinPool common = ForkJoinPool.commonPool();
int previous = common.setParallelism(newTarget);
```

This is a **method snippet for JDK 19+**, not standalone: `newTarget` is undeclared. According to JDK 26 Javadoc, `setParallelism(int)` adjusts target parallelism for future worker creation/use/termination; it may throw `UnsupportedOperationException` if the common pool's parallelism was already configured via system property, and `IllegalArgumentException` for invalid arguments.

Because this change affects the **entire common pool**, call it only from a configuration/operations point authorized to coordinate the whole application, backed by measurements and a rollback plan. Do not change it between requests or inside isolated tests if tests can run concurrently with other code in the same JVM.

### 15.3. When Should the Property Be Set?

System properties configuring the common pool are read when the pool is initialized. Do not call `System.setProperty(..., "8")` after a library has already used the common pool and expect workers to change target immediately; that is not a reliable reconfiguration mechanism. To test startup properties in a clean JVM, pass `-D...` **at startup**, not mid-program.

### 15.4. Parallelism = 1 and Special `CompletableFuture` Behavior

In standard `CompletableFuture`, the default async executor may use **one new thread per async task** when the common pool does not support more than one parallel worker. Hence lowering common parallelism to 1 **does not mean** every `CompletableFuture.supplyAsync` runs sequentially on one worker.

A program may switch from shared workers to spawning thread-per-task under low parallelism; thread counts, memory pressure, and latency behavior can change drastically. This is why low parallelism should not be used as a service concurrency limit.

## 16. Runnable Java 17+: Printing the JVM's Actual Configuration

Create **`CommonParallelismProbe.java`**:

```java
import java.util.concurrent.ForkJoinPool;

public class CommonParallelismProbe {
    public static void main(String[] args) {
        ForkJoinPool pool = ForkJoinPool.commonPool();

        System.out.println("Available CPUs: "
                + Runtime.getRuntime().availableProcessors());
        System.out.println("Common parallelism: "
                + ForkJoinPool.getCommonPoolParallelism());
        System.out.println("Pool target: "
                + pool.getParallelism());

        String configured = System.getProperty(
                "java.util.concurrent.ForkJoinPool.common.parallelism",
                "<unset>");
        System.out.println("Property: " + configured);

        System.out.println("Pool size now: " + pool.getPoolSize());
        System.out.println("Active estimate: "
                + pool.getActiveThreadCount());
        System.out.println("Queued submissions estimate: "
                + pool.getQueuedSubmissionCount());
    }
}
```

Run:

```bash
javac --release 17 CommonParallelismProbe.java
java CommonParallelismProbe
java -Djava.util.concurrent.ForkJoinPool.common.parallelism=2 CommonParallelismProbe
```

**Output values vary dynamically by machine/JVM**, for example on a multi-CPU machine with no prior tasks:

```text
Available CPUs: <CPUs visible to the JVM>
Common parallelism: <target>
Pool target: <target>
Property: <unset> or startup value
Pool size now: <created workers>
Active estimate: <estimate>
Queued submissions estimate: <estimate>
```

The block above is an **output format template**, not fixed stdout, because machine/container resources and common pool usage history vary. When run with `-D...=2` in an environment supporting this configuration as documented by the JDK, the `Property` line is `2`; other numbers must be read directly, not hardcoded.

**Do not compare "Pool size now" with "Common parallelism" and conclude there is a bug if they differ.** The pool may not have created workers yet or may have spare workers. Active/queue numbers are point-in-time observations, not correctness tests.

## 17. Observing and Diagnosing a Congested Common Pool

If latency suddenly spikes across multiple modules under rising load, analyze across layers:

### 17.1. `ForkJoinPool` Metrics

| Metric | Used to Analyze | Limitation |
| --- | --- | --- |
| `getParallelism()` | Common pool target | Does not indicate actual thread count |
| `getPoolSize()` | Existing workers | Can differ from target |
| `getRunningThreadCount()` | Workers not blocked in join/managed sync | Estimate only |
| `getActiveThreadCount()` | Workers active/stealing | Can overestimate |
| `getQueuedSubmissionCount()` | Externally submitted tasks not yet started | Estimate, not all tasks |
| `getQueuedTaskCount()` | Tasks waiting in worker deques | Excludes external submissions |
| `getStealCount()` | Completed tasks stolen by other workers | Not proof of optimal pool by itself |
| `isQuiescent()` | Pool appears idle | May not reflect instantaneous state |
| `pool.toString()` | Snapshot info for quick diagnosis | Not a stability-guaranteed metrics format |

Do not pick **one** metric such as high/low steal count to judge good/bad. A high steal count can indicate effective splitting or simply lots of tiny tasks; combine it with throughput, queue wait, CPU, and workload characteristics.

### 17.2. JFR and Thread Dumps

In current Java, **Java Flight Recorder (JFR)**, thread dumps, and profiling can help identify:

- Whether workers are in CPU code or waiting on `SocketInputStream`/JDBC/locks.
- Tasks running far too long relative to pool granularity.
- Worker counts and `CompletableFuture.join/get` wait points.
- CPU saturation/GC and memory allocation from creating too many tasks.
- Correlation between batch `parallelSort`/parallel stream peaks and async request latency.

Good practice: **tag workloads** at the application metrics/log/tracing layer to identify which module submitted which task. Default common worker names are a hint, not **definitive proof** that all code comes from the same source; threads can be renamed via custom factories and non-async callbacks can run on the caller.

### 17.3. Do Not Confuse "Pool Out of Threads" with "Host Out of CPU"

- **Many workers blocked while CPU is idle:** possible starvation from blocking I/O, locks, or dependencies.
- **CPU saturated, workers busy:** increasing parallelism can worsen contention; optimize algorithms/reduce tasks, cap input.
- **Queues growing while CPU is idle:** target may be too low, dependencies blocked, or submission/task granularity wrong.
- **Latency rising while pool is idle:** the cause may lie in network/database, GC, request admission, or elsewhere.

Because the common pool is shared, inspect the **entire JVM**, not just one module's thread dump.

## 18. Lifecycle and Daemon Nature of the Common Pool

`ForkJoinPool.commonPool()` has a JVM-bound lifecycle, not a private pool owned by one component.

- `commonPool().shutdown()` and `shutdownNow()` **have no effect on the run state** of the common pool per Javadoc. Do not use them to "stop library X" or "reset the pool."
- Current `ForkJoinPool` initializes workers as **daemon threads**; a running async task is insufficient to keep the JVM alive if the main thread exits and no non-daemon threads remain. For CLI batch/jobs, actively await results or `awaitQuiescence` per contract before process exit.
- `System.exit(...)` terminates the JVM; in-flight common pool work is not automatically guaranteed to finish before exit.
- **Private** pools must have proper `shutdown`/`awaitTermination` lifecycles. Java 19+ offers `ExecutorService.close()`, while Java 17 examples here use `shutdown` for compatibility.

### 18.1. Do Not Let Shared Unit Tests Pollute the Application Process

A unit test spawning thousands of blocking tasks on the common pool can slow down or make flaky other tests in the same JVM. Prefer creating a dedicated executor per test (and closing it), using time-bounded results/latches, and making no assumptions about common worker counts.

Similarly, do not mutate common pool system properties mid-run across tests in one JVM: some code will have initialized the pool and some will not, leading to irreproducible results. If startup configuration must be tested, run each case in a **fresh JVM**.

## 19. Third-Party Libraries: Verify Before Tuning

A library or framework may:

1. Call `CompletableFuture.supplyAsync` without an executor, thereby using the default.
2. Declare its own `Executor` or scheduler for its operations.
3. Use Reactor/Rx/event loops/async HTTP clients with a different threading model.
4. Use parallel streams or parallel array operations internally.
5. Return a `CompletionStage` completed by an event loop, while non-async callbacks run on whichever caller completes the stage.
6. Use a bounded thread pool managed by the framework's configuration.

Saying broadly that "every Java library automatically shares `commonPool`" is **wrong**. Good investigation means reading executor/scheduler config docs, verifying actual code paths (profiling, thread dumps, staging tests), and measuring latency correlations.

### 19.1. Ripple Effects Are Often Hard to Spot

For example, Service A implements logging/batch reporting with `parallelStream`, Service B uses default `CompletableFuture` to process results, and Service C uses `Arrays.parallelSort`. Inside one JVM, A's activity can slow down B/C. Operators seeing `TimeoutException` in B might blame the network, when in fact requests **waited in the queue before even starting I/O**.

Therefore, separate:
- **Executor queuing** time.
- **CPU execution** time.
- **I/O/connection wait** time.
- Request-to-response time.
- Timeout/rejection rates and resource usage.

No "common parallelism=64" tuning replaces these metrics.

### 19.2. Is Replacing a Library's Default Executor Feasible?

If an API has an overload taking `Executor`, passing a private executor is usually best. If a framework exposes scheduler configuration, configure the framework properly. If a library **provides no configuration**, you may need to change how it is called, pick another API, file an issue, or isolate the workload in another process/container. **Do not** alter the global common pool simply because an executor option is not immediately obvious.

## 20. Resource Limits: Common Pool Is Not Backpressure

A traffic spike can create tens of thousands of `CompletableFuture`s, subtasks, or requests. Even if common parallelism is 8, task objects on the heap can still grow huge. A target of 8 **does not reject the 9th task**, does not guarantee a bounded queue, and does not limit I/O connections.

For blocking I/O needing SLAs, consider:

- A service-lifecycle-managed I/O executor.
- A bounded queue (`ArrayBlockingQueue`, configured `ThreadPoolExecutor`) or admission semaphore.
- Real timeouts for HTTP/JDBC/sockets, not only `CompletableFuture.orTimeout`.
- Clear overload responses/`RejectedExecutionException` at submission boundaries.
- Bounded retries with backoff when business semantics allow.
- Concurrency limits aligned with connection pools/downstream capacity.
- Observability for both **queue wait** and execution time.

### 20.1. `CompletableFuture` Timeouts Do Not Automatically Interrupt I/O

`CompletableFuture.orTimeout(...)` (Java 9+) can complete the future exceptionally upon deadline, but **does not guarantee that blocking I/O is cancelled or sockets are closed**. Likewise, `CompletableFuture.cancel(true)` does not interrupt underlying tasks in the standard implementation. Thus if the CPU/common pool is stuck on an unconfigured-timeout I/O client, adding `orTimeout` **only speeds up when the caller sees the error**, without freeing the worker.

### 20.2. Java 21+ Virtual Threads: Another Option for Blocking I/O

Since Java 21, virtual threads are officially supported. `Executors.newVirtualThreadPerTaskExecutor()` fits many tasks primarily **waiting on blocking I/O**, letting the runtime utilize platform carrier threads more efficiently when APIs support unmounting. However, virtual threads **do not make heavy CPU work run faster** and **do not** remove connection limits, downstream quotas, or the need for admission control. Do not treat virtual threads as part of Java 8 or Java 17.

For mixed CPU and I/O pipelines, virtual-thread-per-task can handle appropriate blocking calls while a bounded CPU executor handles compute stages. Measure the real architecture instead of assuming it is always faster than traditional pools.

## 21. Designing Configuration Changes and Cross-Impact Testing

Suppose a system truly has a shared-pool issue:

1. **Collect a baseline:** throughput, p50/p95/p99, CPU usage, common pool metrics, GC, I/O latency, queue wait.
2. **Classify call sites:** default async `CompletableFuture`, parallel streams, `parallelSort`, CHM bulk ops, direct Fork/Join code, third-party libraries.
3. **Find blocking/expensive tasks:** especially blocking HTTP/JDBC in `commonPool`, nested parallel streams, and reductions with long callbacks.
4. **Isolate critical workloads** with explicit executors and capacity controls; avoid tweaking globals first.
5. **Re-measure end-to-end** under production-like concurrent load, not just an array sum.
6. **If common parallelism must change**, identify who owns JVM-wide decisions; test one change at a time with a rollback plan.
7. **Test both directions:** does throttling batch work help request latency? Does the batch still meet its SLA? Does total concurrency overload CPU quotas or DB pools?
8. **Prevent regressions:** correctness tests focus on logic; load tests focus on performance, avoiding assertions on worker names or fixed core counts.

### 21.1. Recommended Test Scenarios

| Scenario | What to Measure / Verify |
| --- | --- |
| CPU-only `CompletableFuture` | Pipeline throughput/latency without other load |
| CPU-only parallel stream | Correctness and CPU scaling on sufficiently large elements |
| Two concurrent workloads | p95/p99 latency and queue wait of each workload |
| One slow I/O dependency | Whether common workers block and whether CPU jobs are delayed |
| Isolating I/O to a separate executor | CPU stage still launches while I/O worker waits |
| Large `Arrays.parallelSort` | Impact on concurrent async workloads |
| CHM bulk `threshold=1` vs `MAX_VALUE` | Do overhead/worker usage change as expected? |
| Low common parallelism | Does default `CompletableFuture` fall back to thread-per-task? |
| Container CPU limits | Does JVM see fewer CPUs than host; what is the pool target? |
| Many requests hitting one service | Are queues/admission bounded? |
| JVM shutdown with in-flight async tasks | Does the app wait for critical tasks to finish? |
| Callbacks using shared mutable state | Are there races/lost updates under parallel execution? |

Do not measure a single size like "100 tasks" and generalize to all workloads. Task granularity, callback length, and core count strongly determine scheduling overhead.

## 22. Common Mistakes About Common Parallelism

1. **Thinking `commonPool()` creates a new pool every time:** it returns the JVM's shared instance.
2. **Thinking each library gets its own common pool:** code paths choosing the common pool can share workers.
3. **Thinking every library uses the common pool:** third-party libraries and frameworks may pick other executors.
4. **Thinking common parallelism is the maximum task count:** queued tasks can be far higher.
5. **Thinking `getParallelism() == getPoolSize()` at all times:** target differs from live worker count.
6. **Thinking common parallelism equals physical host cores:** JVM/container/config may differ.
7. **Thinking raising parallelism adds physical CPUs:** it only changes scheduling, not core count.
8. **Thinking `parallelStream` accepts an executor argument:** the API offers no direct executor selection.
9. **Using the trick of calling parallel stream inside a custom `ForkJoinPool` as an API contract:** not as portable as an explicit executor.
10. **Thinking every parallel stream element always runs on a common worker:** the caller may participate, and small pipelines may run sequentially.
11. **Using `parallelStream` with blocking HTTP/JDBC:** workers wait and impact other workloads.
12. **Using `CompletableFuture.supplyAsync(blockingCall)` without an executor and assuming isolation:** default typically uses the common pool.
13. **Using `thenApplyAsync(fn)` without an executor and assuming it inherits the prior IO pool:** default async executor may differ.
14. **Thinking `thenApply(fn)` definitely runs on the prior executor:** non-async continuations may run on the completing thread or caller.
15. **Thinking `Arrays.parallelSort` has a private pool:** Javadoc specifies the common pool for parallel tasks.
16. **Thinking `ConcurrentHashMap.parallelismThreshold=1` means one worker:** it is an entry-count threshold, not a thread count.
17. **Thinking CHM bulk `reduce` is an atomic snapshot while writers run:** there is no guarantee of a single-instant map total.
18. **Thinking CHM threshold `MAX_VALUE` disables all `commonPool` usage app-wide:** it only affects that bulk operation.
19. **Thinking the common pool compensates for all blocked I/O:** docs state unmanaged blocking has no compensation guarantee.
20. **Thinking every `join()` deadlocks:** `ForkJoinTask` join uses cooperative mechanisms; risk depends on workflow and executor.
21. **Thinking every `join()` is always safe:** nested blocking waits on small worker pools can starve/deadlock.
22. **Setting `-D...common.parallelism=1` and thinking every `CompletableFuture` uses one worker:** standard implementation uses thread-per-task fallback.
23. **Setting `common.parallelism=0` to harmlessly "disable threads":** Javadoc warns it can prevent progress.
24. **Calling `System.setProperty` after common pool initialization expecting live reconfiguration:** startup properties are not a runtime tuning API.
25. **Using `ForkJoinPool.setParallelism` in Java 17 code:** the method was added in Java 19.
26. **Having a library automatically alter common parallelism on a large request:** causes unpredictable global effects.
27. **Calling `commonPool.shutdown` to stop a module:** has no shutdown effect on the common pool per contract.
28. **Relying on daemon common threads to finish saving data after `main` exits:** critical work must be awaited.
29. **Reading only `getQueuedTaskCount` and ignoring external submissions:** not the full queue total.
30. **Treating higher `getStealCount` as always better:** merely a helper metric, not a direct SLA indicator.
31. **Testing against `common-worker-N` thread names:** worker names/counts and policies can change.
32. **Using `Thread.sleep` to prove all workers starve:** sleep does not represent real I/O, and compensation behavior may differ.
33. **Running benchmarks without warmup on tiny arrays:** overhead can dominate reality.
34. **Using shared `ArrayList.add` inside parallel `forEach`:** data race regardless of worker count.
35. **Mutating a source list while streaming it:** violates non-interference for most non-concurrent sources.
36. **Using a non-associative reduction and expecting identical results across schedules:** results can be wrong or non-deterministic.
37. **Using the global common pool as an infinite retry queue:** no dedicated admission/backpressure.
38. **Confusing a non-async `CompletionStage` callback with a separate submission:** callback can run on the completing thread.
39. **Concluding Module A broke Module B from one thread dump:** must measure queue wait, CPU, downstream, and traces.
40. **Only raising worker counts when a DB is connection-bottlenecked:** fails to fix the real bottleneck and can worsen overload.

## 23. Code Review and Operations Checklist

- [ ] Are **call sites** directly using `ForkJoinPool.commonPool()` known?
- [ ] Are any `CompletableFuture.supplyAsync/runAsync/thenApplyAsync` calls on critical paths missing explicit executors?
- [ ] Are those stages **CPU-bound**, **blocking I/O**, or **non-blocking callbacks**?
- [ ] Are there parallel streams with mappers/filters performing HTTP/JDBC/locks/sleep?
- [ ] Do large `Arrays.parallelSort`/`parallelPrefix` or CHM bulk operations run concurrently with latency-sensitive requests?
- [ ] Is **common target parallelism** distinguished from actual pool size and active threads?
- [ ] Has the CPU count actually visible to the JVM inside containers been verified?
- [ ] Is it understood that JDK Streams do not commit to a custom-executor selection API?
- [ ] Are mapper/reducer functions kept stateless, non-mutating on the source, and associative where required?
- [ ] Is blocking I/O isolated to a dedicated executor or compatible virtual-thread model?
- [ ] Do private executors have bounded capacity/backpressure and downstream timeouts?
- [ ] Are `join/get` calls inside workers waiting on futures that may need the same worker avoided?
- [ ] Is one reasonable level of parallelism chosen instead of nested parallelism everywhere?
- [ ] Is using the global `common.parallelism` property to patch a single module avoided?
- [ ] If using `setParallelism`, have JDK 19+, JVM-wide authority, and configuration exceptions been verified?
- [ ] Are `getQueuedTaskCount` and `getQueuedSubmissionCount` measured separately without misinterpreting a single number?
- [ ] Are throughput, p95/p99 latency, queue wait, CPU, GC, rejections, and downstream latency monitored?
- [ ] Is resource contention tested under load from **multiple modules simultaneously**, rather than testing one API in isolation?
- [ ] Are important async tasks awaited or cleanly completed before JVM exit?
- [ ] Are private pools shut down properly without attempting to shut down the common pool?
- [ ] Do unit tests produce deterministic output independent of scheduling order or random thread names?
- [ ] Are benchmarks run before claiming parallelism tuning speeds up the system?

## 24. Review Questions

1. Does `ForkJoinPool.commonPool()` create a new instance on each call?
2. Is common parallelism the running worker count, physical CPU count, or a **target level**?
3. Why can `getPoolSize` differ from `getParallelism`?
4. Can two modules using `CompletableFuture.supplyAsync` without an executor contend for resources?
5. How do `CompletableFuture.thenApply` and `thenApplyAsync` differ regarding where the callback runs?
6. If common parallelism does not support more than one worker, what mechanism can standard `CompletableFuture` use?
7. Does the parallel stream API have an `Executor` parameter? Can you assume all code paths definitely run on the common pool?
8. Why can `Arrays.parallelSort` affect the latency of other `CompletableFuture` async tasks in the same JVM?
9. Does `ConcurrentHashMap.forEach(1,fn)` mean using one worker?
10. What does `parallelismThreshold=Long.MAX_VALUE` mean for CHM bulk operations?
11. Why can blocking I/O in the common pool cause starvation?
12. Does `ForkJoinPool.managedBlock` guarantee compensating for every waiting socket?
13. If you want a separate Fork/Join pool for `RecursiveTask`, which API allows an explicit target parallelism?
14. If you want a `CompletableFuture` CPU stage to run on a dedicated executor, which call should you use?
15. Does `getQueuedTaskCount` include unstarted external submissions?
16. Should you use `ForkJoinPool.commonPool().shutdown()` to "stop" a library?
17. When setting the `common.parallelism` system property at JVM startup, which APIs can be affected?
18. Why is setting the property to `1` insufficient to cap total async tasks?
19. Was `ForkJoinPool.setParallelism` introduced in Java 8 or Java 19?
20. If CPU utilization is 100% and a parallel stream is slow, will raising common parallelism definitely help?
21. Why is using `Thread.currentThread().getName()` as a fixed assertion for parallel streams non-portable?
22. Why must queue wait and downstream latency be measured separately rather than only looking at response time?
23. When a JDK Stream runs inside a private `ForkJoinPool` worker, may you rely on current-pool selection as an API contract?
24. When a service handling blocking I/O needs at most N connections, does setting `common.parallelism=N` enforce that resource limit?

**Suggested answers:** (1) No, shared instance. (2) Target parallelism, not a request quota or actual worker count. (3) Workers may not be created yet or spares may be added when blocked. (4) Yes. (5) `thenApply` does not select an executor; `thenApplyAsync` uses the default or explicit executor. (6) Standard `CompletableFuture`'s thread-per-task fallback. (7) No, and the Stream API provides no specific executor guarantee in all circumstances. (8) Parallel tasks can share common workers. (9) No, it is an entry-count threshold. (10) Suppresses parallel splitting for that bulk operation. (11) Workers waiting on I/O cannot serve CPU tasks. (12) No. (13) `new ForkJoinPool(n)` combined with `invoke/submit`. (14) `thenApplyAsync(fn, cpuExecutor)`. (15) No. (16) It has no effect on stopping the common pool. (17) Default `CompletableFuture`, parallel stream implementations, `Arrays.parallelSort`, CHM bulk ops, and direct common tasks. (18) Async fallback is not strictly one worker; queues remain unbounded. (19) Java 19. (20) No. (21) Scheduling, worker factories, and fallbacks can vary. (22) To distinguish executor, CPU, and network/DB bottlenecks. (23) Do not rely on implementation details. (24) No, separate connection pools/semaphores/admission are needed.

**Conclusion:** Common parallelism sets the **target worker level of `ForkJoinPool.commonPool()`**, yet a single JVM can have **many libraries sharing the pool**, from default async `CompletableFuture`, `Arrays.parallelSort`, and `ConcurrentHashMap` bulk methods to parallel streams in JDK implementations. When one workload involves blocking I/O, heavy CPU, or large queues, it can raise latency in seemingly unrelated code. **Read actual pool configuration**, keep **blocking I/O out of the common pool**, specify an explicit `Executor` where supported, use a private `ForkJoinPool` for decomposition algorithms needing isolation, control admission, and measure **latency/queue/CPU/downstream**. Do not treat raising `common.parallelism` as a universal fix; and remember `setParallelism` is a **Java 19+** API, while Java 17 examples use compatible APIs. All of this Java knowledge remains directly applicable today without relying on obsolete date/threading techniques.

## Official Java References — Current APIs

- `ForkJoinPool` Java SE 26: `commonPool`, parallelism, work-stealing, `managedBlock`, system properties, `setParallelism`, worker metrics, shutdown: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinPool.html
- `ForkJoinTask`, `RecursiveTask`: fork/join, pool-specific submission, and divide-and-conquer algorithms: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinTask.html and https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/RecursiveTask.html
- `CompletableFuture`: default asynchronous executor, fallback under low common parallelism, async vs non-async, explicit executor: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html
- `java.util.stream`: parallel pipelines, stateless/non-interference, side effects, ordering, and reduction: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html
- `Arrays`: `parallelSort`, `parallelPrefix`, and `parallelSetAll`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html
- `ConcurrentHashMap`: `parallelismThreshold` and bulk operations using the common pool: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html
- `ThreadPoolExecutor`: bounded queues, rejection, and capacity: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html
- `ExecutorService`: lifecycle and private pool management: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html
- `HttpClient` and `CompletableFuture` async I/O (Java 11+): https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html
