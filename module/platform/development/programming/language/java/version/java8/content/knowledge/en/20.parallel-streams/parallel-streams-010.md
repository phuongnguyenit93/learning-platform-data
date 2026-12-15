# Nested Pipelines and Resource Contention in Java Parallel Streams

In Java, a Stream can create a **sub-pipeline directly inside `map`, `flatMap`, or `forEach`**. When both the outer pipeline and inner pipeline use `parallel()`/`parallelStream()`, the program has **nested parallelism**. This syntax is valid, yet **more layers of parallelism do not mean more performance**. Scheduling overhead, waiting for results, CPU contention, locks, and connections can outweigh useful work.

Common examples involve hierarchical data: `batches → scores`, `orders → orderLines`, `departments → employees`, `files → records`. A system may also nest HTTP, database, or file-write calls inside each step; this is where **resource contention** easily slows down the entire application.

Lesson objectives:
- Recognize forms of nested pipelines and **choose which layer to parallelize**.
- Distinguish **correctness**, **thread-safety**, and **performance**.
- Understand the role of `ForkJoinPool`/common pool and types of resource contention.
- Avoid writing to shared `ArrayList`, `HashMap`, counters, or unnecessary synchronization.
- Know when to use `reduce`, `collect`, `groupingByConcurrent`, `ExecutorService`, batching, and concurrency limits.
- Measure properly before optimizing, without asserting one variant is always fastest.

The `Stream`, `ForkJoinPool`, and `ExecutorService` APIs remain actively used knowledge in modern Java. Examples run on **JDK 17+**; newer syntax such as `record` and `Stream.toList()` added after Java 8 will be clearly noted.

## 1. Five ways to organize multi-level data processing

Suppose we have `List<Batch> batches`, where each `Batch` holds a `List<Integer> scores`. We want to sum all `scores`. Here are the options:

**(1) Both layers sequential** — simple baseline:

```java
long sum = batches.stream()
        .mapToLong(b -> b.scores().stream()
                .mapToLong(Integer::longValue).sum())
        .sum();
```

**(2) Outer parallel, inner sequential** — each batch is an independent unit of work:

```java
long sum = batches.parallelStream()
        .mapToLong(b -> b.scores().stream()
                .mapToLong(Integer::longValue).sum())
        .sum();
```

**(3) Outer sequential, inner parallel** — process batches one by one, but each batch can be split:

```java
long sum = batches.stream()
        .mapToLong(b -> b.scores().parallelStream()
                .mapToLong(Integer::longValue).sum())
        .sum();
```

**(4) Both layers parallel** — nested parallel stream:

```java
long sum = batches.parallelStream()
        .mapToLong(b -> b.scores().parallelStream()
                .mapToLong(Integer::longValue).sum())
        .sum();
```

**(5) Flatten then parallelize once** — no batch boundary needed during aggregation:

```java
long sum = batches.stream()
        .flatMapToLong(b -> b.scores().stream()
                .mapToLong(Integer::longValue))
        .parallel()
        .sum();
```

No option is fastest by default. With 1,000 batches of 3 numbers each, processing sequentially inside each batch while parallelizing the outer level usually makes sense to **test**. If there are only 2 batches each containing millions of numbers, check partitioning at the inner/flattened level. If all computations are light, sequential processing can be faster by avoiding overhead. Measure on real data.

`parallelStream()` **does not create one thread per element**, and two parallel calls **do not create two separate thread pools**. The runtime splits work into tasks and uses available workers.

## 2. Complete Java 17+ example: equal results, different execution schedules

Create file `NestedPipelineDemo.java`:

```java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class NestedPipelineDemo {
    record Batch(String name, List<Integer> scores) {}

    public static void main(String[] args) {
        List<Batch> batches = List.of(
                new Batch("A", List.of(1, 2, 3)),
                new Batch("B", List.of(4, 5)),
                new Batch("C", List.of(6)));

        long nested = batches.parallelStream()
                .mapToLong(b -> b.scores().parallelStream()
                        .mapToLong(Integer::longValue).sum())
                .sum();

        long outerOnly = batches.parallelStream()
                .mapToLong(b -> b.scores().stream()
                        .mapToLong(Integer::longValue).sum())
                .sum();

        long innerOnly = batches.stream()
                .mapToLong(b -> b.scores().parallelStream()
                        .mapToLong(Integer::longValue).sum())
                .sum();

        long onePipeline = batches.stream()
                .flatMapToLong(b -> b.scores().stream()
                        .mapToLong(Integer::longValue))
                .parallel()
                .sum();

        Map<String, Long> totals = batches.parallelStream()
                .collect(Collectors.toMap(
                        Batch::name,
                        b -> b.scores().stream()
                                .mapToLong(Integer::longValue).sum()));

        System.out.println("nested = " + nested);
        System.out.println("outerOnly = " + outerOnly);
        System.out.println("innerOnly = " + innerOnly);
        System.out.println("onePipeline = " + onePipeline);
        System.out.println("per batch = " + new TreeMap<>(totals));
    }
}
```

```bash
javac -encoding UTF-8 NestedPipelineDemo.java
java NestedPipelineDemo
```

```text
nested = 21
outerOnly = 21
innerOnly = 21
onePipeline = 21
per batch = {A=6, B=9, C=6}
```

**Explanation:** All options yield the same mathematical sum: `1+2+3+4+5+6 = 21`. `TreeMap` prints the Map in sorted key order so stdout is fixed; `Collectors.toMap` does not guarantee key order of the returned Map and the example assumes unique batch names. No timings appear in stdout because this lesson **does not use a single run to draw speed conclusions**.

`record` requires Java 16+, `List.of` requires Java 9+. If strictly targeting JDK 8, replace `record` with a class having constructor/getters and `List.of` with `Arrays.asList`; Stream, `Collectors`, and `parallelStream` mechanics have existed since Java 8.

## 3. Why can nested parallelism slow things down?

An outer pipeline splits batches into tasks; each task may in turn create parallel tasks to process its inner list. Tasks must be scheduled and results combined. When too small, **organizational overhead** can exceed the benefit of multiple workers.

```text
outer parallel stream
  ├─ batch A → inner parallel → task → task → combine
  ├─ batch B → inner parallel → task → task → combine
  └─ batch C → inner parallel → task → task → combine
                       ↓
              shared CPU / worker pool
                       ↓
                outer reduction
```

Main sources of overhead:
- **Task creation/scheduling:** partitioning input, enqueuing tasks, work-stealing, and combining results.
- **Nested completion:** the outer task needs the inner pipeline's result before completing the `mapToLong` step; execution/waiting details depend on the implementation.
- **CPU contention:** many tasks want to run simultaneously while physical cores are finite.
- **Cache and memory bandwidth:** multiple workers accessing memory or the same cache line; increased allocation/GC.
- **Imbalance:** one very heavy batch while others are very light. Splitting by batch may not distribute work evenly.
- **Competition with other workloads:** the application may simultaneously execute multiple parallel streams, fork/join tasks, or other work.

Do not deduce thread count equals `number of batches × elements`. Many tasks do not mean creating that many threads. What must be evaluated is **how many tasks genuinely need CPU or wait on resources concurrently**, not counting occurrences of the word `parallel`.

### `flatMap` is not a universal speedup silver bullet

Flattening into a single pipeline can reduce structural complexity and cut nested operations. However, work splitting depends on the source and `Spliterator`; with one huge batch and many tiny batches, a pipeline with `flatMapToLong` may not partition optimally in every case. If batch info or per-group results must be preserved, flattening may require carrying group keys and adding a grouping step.

## 4. `ForkJoinPool`, common pool, and resource sharing

In common JDKs, parallel streams use `ForkJoinPool`'s task execution mechanism with **work-stealing**. When invoked from an ordinary application thread, parallel stream tasks typically use `ForkJoinPool.commonPool()`; when already inside a `ForkJoinPool` worker, the pool context may differ. This is an implementation detail worth knowing when diagnosing, **not a Stream API promise that every pipeline always uses the common pool**.

`ForkJoinPool` fits dividable computational work where workers steal tasks from each other to balance load. However, **the common pool is a process-wide shared resource**. If one feature pushes many heavy tasks into it, other work needing the common pool can slow down.

Notes:
- `Stream.parallel()` enables parallel mode but **does not accept an `Executor` parameter**. There is no `parallelStream(executor)` API in standard `Stream`.
- Do not call `ForkJoinPool.commonPool().shutdown()` to "clean up a stream's resources"; this is a shared pool and shutdown does not act like on a private pool.
- Do not arbitrarily change `java.util.concurrent.ForkJoinPool.common.parallelism` JVM-wide just because one pipeline is slow: changing global settings can affect many libraries.
- A custom `ForkJoinPool` can fit specialized task architectures, yet running a parallel stream inside a custom pool's task involves implementation details. If a strict coordination contract is needed, design directly with `ExecutorService`/fork-join tasks instead of assuming Stream lets you pick an executor.
- **Nested parallel does not cause deadlock by default.** Deadlock/starvation risk comes from task dependencies, holding locks, blocking, and resource design.

## 5. Resource contention: it is not just CPU

**Contention** occurs when multiple tasks need the same finite resource: CPU, mutexes, counters, database connections, HTTP connections, query throughput, disk bandwidth, or the memory allocator.

| Resource | Situation in nested pipeline | Consequence | Mitigation |
| --- | --- | --- | --- |
| CPU | Many compute tasks at once | Overhead, core contention, flat throughput | Choose one layer, increase batch size, benchmark |
| `synchronized`/`Lock` | Every mapper updates the same object | Blocks workers, serializes work | Shrink critical section; accumulate locally via collector |
| `AtomicInteger` | All elements increment a shared variable | Contended writes/cache-line contention | `count()`, `sum()`, `reduce()` |
| `ConcurrentHashMap` | Many elements write to one hot key | Hotspot despite thread-safe structure | Different partitioning, inspect key skew, proper collector |
| DB connection pool | Each line item queries, pool has 8 connections | Connection waits, timeouts | Batch queries, limit concurrency, avoid N+1 |
| HTTP/API | Many requests blocked/waiting on rate limits | 429s, backlog, retry storms | Rate limits, backpressure, timeouts/cancel, batching |
| Files/disk | Many workers reading same device | I/O queue grows, bandwidth flat | Measure throughput, consider sequential/batch I/O |
| Heap/GC | Each task allocates Maps/lists/buffers | Allocation/GC and memory pressure | Reduce intermediate allocations, avoid deeply nested pipelines |

**Thread-safe does not mean fast.** A `ConcurrentHashMap` or `AtomicInteger` can keep data correct while still being a hotspot. Conversely, a program running fast in a few test runs does not prove correctness if it has a data race.

## 6. Common mistake: shared mutable state in lambdas

### Writing to a shared `ArrayList` is unsafe

```java
List<Integer> results = new ArrayList<>();

IntStream.range(0, 10_000)
        .parallel()
        .forEach(results::add); // WRONG: ArrayList.add is not thread-safe.
```

This is a **counter-example**, not recommended code. Multiple workers modifying `ArrayList` concurrently can cause lost updates or corrupt the data structure. Results "looking right" on one machine do not make the approach valid.

Replace with a collector/terminal operation:

```java
List<Integer> results = IntStream.range(0, 10_000)
        .parallel()
        .boxed()
        .toList(); // Java 16+
```

`Stream.toList()` produces an **unmodifiable** list and preserves encounter order if the source is ordered. On Java 8 you can use `collect(Collectors.toList())`; that API does not guarantee concrete implementation class or mutability of the list. If a mutable list is needed, pick an explicit collector or copy.

### `AtomicInteger` is synchronization-correct, yet creates a contention point

```java
AtomicInteger count = new AtomicInteger();
IntStream.range(0, 10_000)
        .parallel()
        .forEach(i -> count.incrementAndGet());
System.out.println(count.get()); // 10000
```

`incrementAndGet` is atomic, yet every task competes to update **a single memory location**. If only counting is needed, avoid writing shared state:

```java
long count = IntStream.range(0, 10_000)
        .parallel()
        .count(); // 10000
```

When a concurrent counter for many independent tasks is genuinely needed, `LongAdder` can help under high contention, though you should not turn a pure `count()` into a side effect just to use concurrent APIs.

### `synchronized` can serialize part of the work

```java
Object lock = new Object();
long total = IntStream.range(0, 1_000)
        .parallel()
        .mapToLong(i -> {
            synchronized (lock) {
                return i;
            }
        })
        .sum();
// total == 499500
```

Illustrative snippet running inside a method that imported `IntStream`. The result is right, yet all tasks pass through a single critical section. For simple summation, `IntStream.range(0, 1000).asLongStream().sum()` expresses the problem better without locks.

Do not hold a lock while waiting on HTTP/DB/Future/inner tasks. If task A holds a lock and waits for task B while B must acquire that same lock, a **circular wait** can occur. Deadlocks come from dependency design, **not because a code fragment contains `parallel()` twice**.

## 7. Use reduction instead of updating shared state

`sum()`, `count()`, `reduce()`, and `collect()` are designed to combine results from work chunks. With an associative operation, valid identity, and stateless accumulator, the runtime can aggregate multiple local results without forcing every mapper to write to an external variable.

Example:

```java
long total = IntStream.rangeClosed(1, 10_000)
        .parallel()
        .asLongStream()
        .sum();
// 50005000
```

With custom mutable collectors, enforce rules for `supplier`, `accumulator`, `combiner`, and characteristics. Do not use a single mutable `ArrayList` as a shared result container across partitions unless the collector is genuinely designed to be concurrent.

### `groupingBy` and `groupingByConcurrent`

- `Collectors.groupingBy` supports parallel collection, typically via multiple local Maps **merged** in the combiner step. This can be costly with large datasets and many keys.
- `Collectors.groupingByConcurrent` uses a concurrent collector, potentially avoiding some merge overhead and working well for certain grouping tasks; **it does not guarantee element order within each group**. Downstream collectors integrate via the Collector contract, which does not make arbitrary external structural modifications safe.
- With skewed key distributions, a few ultra-frequent keys can cause contention. Concurrent collections **do not mean lock-free** or faster for every workload.
- If encounter order of lists per group matters, consider `groupingBy` or another collector with suitable semantics.

The choice depends on correctness and performance benchmarks, not replacing every collector with a Concurrent variant whenever `parallel()` is present.

## 8. Complete example: safe parallelism and deterministic results

Create file `SafeAggregationDemo.java`:

```java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class SafeAggregationDemo {
    public static void main(String[] args) {
        long sum = IntStream.rangeClosed(1, 10_000)
                .parallel()
                .asLongStream()
                .sum();

        long count = IntStream.range(0, 10_000)
                .parallel()
                .count();

        Map<Integer, Long> grouped = IntStream.range(0, 10_000)
                .parallel()
                .boxed()
                .collect(Collectors.groupingByConcurrent(
                        n -> n % 4,
                        Collectors.counting()));

        List<Integer> ordered = IntStream.range(0, 5)
                .parallel()
                .boxed()
                .toList();

        AtomicInteger atomic = new AtomicInteger();
        IntStream.range(0, 10_000)
                .parallel()
                .forEach(x -> atomic.incrementAndGet());

        System.out.println("sum = " + sum);
        System.out.println("count = " + count);
        System.out.println("grouped = " + new TreeMap<>(grouped));
        System.out.println("ordered = " + ordered);
        System.out.println("atomic = " + atomic.get());
    }
}
```

```bash
javac -encoding UTF-8 SafeAggregationDemo.java
java SafeAggregationDemo
```

```text
sum = 50005000
count = 10000
grouped = {0=2500, 1=2500, 2=2500, 3=2500}
ordered = [0, 1, 2, 3, 4]
atomic = 10000
```

`count` and `sum` need no shared mutable accumulator inside lambdas. `groupingByConcurrent` returns stable counts; `TreeMap` serves only to print keys in order. `ordered` preserves encounter order, even though when workers process elements is unspecified. `atomic` is thread-safe and correct, **yet that does not prove this shared update pattern has good performance**.

## 9. Blocking I/O: where nested parallel easily exposes weaknesses

When a mapper performs HTTP, database, file I/O, or waits on a mutex/semaphore, the worker may have to **block and wait** instead of computing. `ForkJoinPool` manages task splitting, yet does not guarantee compensating enough workers in all **unmanaged blocking I/O** or external synchronization scenarios. `ForkJoinPool.ManagedBlocker` is an API supporting declared blocking; it is not an automatic fix for every I/O call inside a stream.

The following snippet **illustrates a dangerous structure only**, not standalone Java code because business variables are omitted:

```java
orders.parallelStream().forEach(order ->
        order.lines().parallelStream().forEach(line ->
                externalService.process(line)));
```

If both levels trigger operations requiring connections from a finite pool, tasks can wait on each other indirectly. Timeouts and retries can add load onto the system. If every element opens a query, there is also **N+1 queries** risk.

Solutions usually worth trying first:
1. **Batch I/O** and query once for multiple elements, if the backend supports it.
2. **Limit concurrent requests** according to connection pool, service resources, and SLA.
3. **Bounded timeouts, cancellation, and retries**, avoiding retry storms.
4. **Bounded queue/backpressure** if task generation rate exceeds processing rate.
5. Separate **CPU-bound** (parallel stream may fit) from **I/O-bound** (usually needs a different resource coordination model).

With Java 21+, virtual threads can fit many synchronous blocking I/O tasks, yet they **do not increase CPU cores or database connections**. Traffic limits must still be enforced. Do not use `parallelStream` as an API rate limiter.

## 10. Complete example: Executor bounding worker count

Sometimes work must be coordinated outside Streams with control over how many tasks run concurrently. `ExecutorService` and `ThreadPoolExecutor` are the current tools for this.

Create `BoundedTasksDemo.java`:

```java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class BoundedTasksDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            List<Callable<Integer>> tasks = List.of(
                    () -> 1,
                    () -> 4,
                    () -> 9,
                    () -> 16);

            int sum = 0;
            for (Future<Integer> future : pool.invokeAll(tasks)) {
                sum += future.get();
            }
            System.out.println("bounded sum = " + sum);
        } finally {
            pool.shutdown();
        }
    }
}
```

```bash
javac -encoding UTF-8 BoundedTasksDemo.java
java BoundedTasksDemo
```

```text
bounded sum = 30
```

`newFixedThreadPool(2)` runs at most two tasks at once on pool workers, rather than creating four workers for four `Callable`s. `invokeAll` waits for work to finish and returns `Future`s in input list order. `shutdown()` stops accepting new tasks; the small sample program waits for all `Future`s before shutting down.

**Do not confuse worker limits with full backpressure:** `Executors.newFixedThreadPool` uses a queue without a fixed size bound. With continuous task production, design a bounded queue or blocking/rejection policy with `ThreadPoolExecutor` and timeouts/cancellation when needed. A two-worker pool can still accumulate millions of waiting tasks without backpressure.

The example uses `try/finally` to run on JDK 17+. Lifecycle APIs such as `close()` on `ExecutorService` differ across JDK versions; when targeting JDK 17, explicit `shutdown`/`awaitTermination` and interruption handling is clearer than assuming automatic closing with `try-with-resources`.

## 11. How do deadlock, starvation, blocking, and contention differ?

| Term | Meaning | Example |
| --- | --- | --- |
| **Contention** | Multiple tasks competing for a finite resource | 12 tasks waiting on one mutex or 4 connections |
| **Blocking** | A task waiting on I/O, locks, Futures, or quotas | Slow HTTP, exhausted connection pool |
| **Starvation** | A task lacks sufficient progress opportunity because resources stay occupied | Long work queue, task waits indefinitely |
| **Deadlock** | Parties with dependencies wait on each other in a cycle | Outer holds lock A, waits on inner; inner waits on A |
| **Oversubscription** | Too much runnable work relative to effective processing capacity | Scheduling many tasks while CPU/memory is saturated |

Nested parallel **does not automatically produce deadlock**; a pure computational sum can run completely fine. Deadlock requires a real dependency cycle, typically involving locks, task joins, or resources held while waiting on other work. Inspect thread dumps, lock owners, pool state, and wait chains when suspecting deadlock, instead of labeling every slowdown a deadlock.

You can have **thread-safe yet high contention**. With `synchronized`, correctness is protected by locks, yet throughput drops if the critical section is too large. With `AtomicInteger`, updates are atomically correct, yet multiple cores contend on the same variable.

## 12. Ordering, side effects, and associativity of reduce

- `parallelStream().forEach(System.out::println)` **does not guarantee order**. Do not use stdout from `forEach` to determine pipeline element order.
- `forEachOrdered` keeps encounter order when the source is ordered, but can incur coordination overhead and reduce parallel benefits.
- `Stream.toList()` returns a list in encounter order if the source is ordered, without promising mappers always run in that order or on the same thread.
- Lambdas should be **non-interfering and stateless**. Do not modify a source `ArrayList` while Stream traverses it, even when running sequentially; modifying the source can corrupt results or throw exceptions.
- Do not abuse `peek`/`map` for mandatory side effects. Some terminal ops like `count()` can optimize away traversing every element under suitable conditions; side effects may not run as expected.
- `reduce(identity, accumulator)` must ensure valid identity and **associativity** when correct results across multiple partitions are required. Subtraction is not a simple associative combining op; `double` addition has order-dependent rounding error in many cases.
- When using a custom mutable collector, accumulators/combiners must follow the contract. Do not share one mutable container across all partitions unless the collector is genuinely designed concurrent and satisfies safety requirements.

## 13. Checklist for choosing strategy by workload

| Situation | Try first | Avoid |
| --- | --- | --- |
| Very few groups, each with a few items | Sequential at both levels | Enabling parallel just to "optimize" |
| Many independent, CPU-bound groups, fairly uniform cost | Outer `parallelStream`, inner sequential | Adding inner parallel without measuring |
| Few groups, each very large | Inner parallel or improve partitioning | Splitting outer into too few tasks |
| No per-group results needed | Single `flatMap...parallel` pipeline | Keeping unnecessary nested pipelines |
| Need per-group results | Outer parallel, inner sequential, proper collector | Unsynchronized shared mutable Map/List |
| Has blocking DB/HTTP | Batch + bounded executor/concurrency + timeouts | Using parallel stream as rate limiter |
| Many values per key | Measure `groupingBy` vs `groupingByConcurrent` | Assuming concurrent is always faster |
| Must preserve result order | Collect in encounter order/`forEachOrdered` | Using `forEach` and relying on log order |

These are guidelines **for benchmarking**, not universal performance conclusions. Deciding factors are core count, per-item cost, group count, source size, skew level, external resource latency, and concurrent load from the rest of the application.

## 14. Proper performance measurement and diagnosis

1. **Have a sequential baseline.** Ensure every variant returns identical values; correctness must be checked before performance.
2. **Use representative data.** Test uniform groups, heavily skewed groups, many small batches, large batches, and high request rates.
3. **Warm up then measure multiple times.** JVM JIT, GC, allocation, machine load, and caches can fluctuate strongly; for microbenchmarks use **JMH** rather than a single `System.nanoTime()`.
4. **Measure throughput and latency**, not just single-task duration. For services, inspect p95/p99 latency and one workload's impact on others.
5. **Observe resources.** CPU usage, blocked threads, queues, connection waits, GC, allocation, fork/join active tasks, thread dumps, and I/O speed.
6. **Pick the simpler option meeting goals.** If outer-only and nested give similar performance, outer-only is usually easier to control.
7. **Check exceptions and resource cleanup.** Do not ignore Future failures, timeouts, or cancellation. Do not use parallel streams on I/O sources like `Files.lines` and forget to close the Stream when needed.

The rule "more threads = faster" easily misleads. When CPU is saturated, adding runnable work increases context switching/cache pressure; when I/O is saturated, adding requests increases queues and timeouts. Diagnose the true **limiting resource** before choosing concurrency level.

## 15. Common mistakes

1. **Two layers of `parallelStream()` expecting double speedup.** Usually just creates extra task decomposition and overhead.
2. **Using a shared `ArrayList`/`HashMap` in `forEach`.** Data races and potential data corruption.
3. **Wrapping every write in a coarse `synchronized`.** May keep data right while nullifying most parallelism.
4. **Using `AtomicInteger` for counting when `count()` already works.** Correct yet creates needless contention.
5. **Assuming `groupingByConcurrent` preserves element order within groups.** No such guarantee exists.
6. **Confusing thread pool with connection pool.** 16 workers do not create 16 connections if the DB pool allows only 8.
7. **Assuming virtual threads (Java 21+) speed up CPU-bound work.** Virtual threads help many I/O-waiting tasks, not create extra CPU cores.
8. **Doing uncontrolled blocking inside the common pool.** Tasks can wait on resources and affect other workloads.
9. **Assuming nested parallel always deadlocks.** Deadlock depends on wait cycles/locks/resources, not Stream syntax.
10. **Relying on `forEach` order when parallel.** Callback order can vary.
11. **Optimizing based on a few elements and one run.** Insufficient evidence of performance.
12. **Reusing a Stream after a terminal operation.** `collect`, `sum`, `count` consume the pipeline; obtain a fresh Stream from the collection when rerunning.

## 16. Self-check exercises

**Question 1.** Why isn't `groups.parallelStream().map(g -> g.items().parallelStream()...)` guaranteed faster than parallelizing only the outer level?  
**Answer:** It requires extra scheduling, splitting, and task merging; both layers still compete for finite CPU/workers and resources. Performance must be benchmarked.

**Question 2.** Does every `parallelStream()` call create its own pool?  
**Answer:** No. The Stream API makes no such guarantee; common JDKs use `ForkJoinPool`, typically the common pool from ordinary callers.

**Question 3.** Does `AtomicInteger` solve data races when incrementing a counter? Does it guarantee good speed?  
**Answer:** `incrementAndGet` is atomic for accurate counting, yet many tasks may contend on the same variable; `count()` is usually better.

**Question 4.** In a parallel stream, is calling `ArrayList.add` on one shared list safe?  
**Answer:** No. Use `collect`/`toList` or a mechanism with an appropriate contract.

**Question 5.** Why is using a parallel stream to run 10,000 queries on an 8-connection pool risky?  
**Answer:** Connections remain finite. Tasks can wait, increasing queues, timeouts, and retries; batching/concurrency limits are needed.

**Question 6.** Is `groupingByConcurrent` always fast and guaranteed to preserve order within groups?  
**Answer:** No. It can suffer hotspots and contention, and does not guarantee encounter order within each group.

**Question 7.** If ordered output is needed from an ordered Stream, should you use `forEach` or `forEachOrdered`?  
**Answer:** `forEachOrdered`, or collect data into an ordered list/array and then display it, depending on requirements.

**Question 8.** Does deadlock happen by default when using nested parallel?  
**Answer:** No. It only occurs when there is a dependency/wait cycle, usually involving holding locks or resources.

**Question 9.** When only the sum of all items is needed, why consider `flatMapToLong` followed by a single `parallel()`?  
**Answer:** It reduces nested structure and expresses a single computation pipeline; however, partitioning efficiency still depends on the source and must be measured.

**Question 10.** Why shouldn't Java 17 assume `ExecutorService` works in `try-with-resources`?  
**Answer:** `ExecutorService`'s `AutoCloseable`/`close` API was added in later versions. On JDK 17, use `shutdown()` in `finally` with appropriate waiting and task cleanup policies.

## 17. Conclusion

**Parallel layering is an architectural decision, not just replacing `stream()` with `parallelStream()`.** Nested parallel streams can be correct and occasionally useful, yet can also increase scheduling overhead, locking, memory pressure, or I/O resource saturation. Start with a sequential pipeline as a baseline, parallelize one layer only with good reason, use reductions/collectors instead of mutable state, and bound concurrency for external resources. Evaluate based on **correctness + real throughput/latency**.

### Official Java API documentation

- [java.util.stream — Parallelism, non-interference, statefulness, side effects, concurrent reduction](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html)
- [Stream — parallel, flatMap, reduce, collect, forEach, forEachOrdered](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html)
- [Collectors — groupingBy, groupingByConcurrent, and standard collectors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html)
- [ForkJoinPool — commonPool, work-stealing, ManagedBlocker](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.html)
- [ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html) and [ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html) — lifecycle, worker, and queue management.
