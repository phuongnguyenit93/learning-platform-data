# Blocking Operations, Shared Thread Pools, and the Limits of parallelStream

In Java, adding `.parallel()` or replacing `stream()` with `parallelStream()` can make a pipeline use multiple threads to process data. This is appealing when a system needs a speedup. However, if callbacks **query a database synchronously, wait on HTTP, sleep, wait for a lock, or wait on a Future**, parallelization is not simply "add threads to run faster." **Blocked** tasks do no computational work while waiting; they can tie up execution resources in a **shared thread pool**, causing contention with unrelated tasks.

A misleading example:

~~~java
List<Result> results = ids.parallelStream()
    .map(id -> repository.loadById(id)) // Synchronous I/O, can block.
    .toList();
~~~

The snippet looks like a functional `map`, yet `repository.loadById` can occupy a thread while waiting for a network connection. If multiple concurrent requests run similar pipelines, they can contend on the same execution pool and the repository's connection limit. `parallelStream` does not let you explicitly specify an isolated pool, per-operation timeouts, or a cap on in-flight queries with that syntax alone.

This lesson belongs to the **Concurrency and Parallelism** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will connect function purity, immutable data, associative combination, and lazy evaluation with **execution model selection**. The goal is to know when `parallelStream` fits CPU computation, when blocking makes things worse, and how to use `ExecutorService` or specialized mechanisms to control I/O.

Examples target **Java 17**. They do not rely on virtual threads since that is not a standard Java 17 feature; Java 21 will be noted in the version comparison section. Details of Fork/Join and the common pool reflect typical JDK implementations, while clearly distinguishing **API contracts** from **implementation characteristics**.

## 1. Objectives After This Lesson

You should be able to:

- Distinguish **concurrency**, **parallelism**, and **blocking operations**.
- Describe how a terminal operation triggers a `parallelStream` pipeline and why it does not mean "one thread per element."
- Explain the role of `ForkJoinPool.commonPool()` in common implementations, resource contention across tasks, and the limits of pool control.
- Distinguish **CPU-bound, pure, stateless** transformations from **blocking I/O** or effectful callbacks.
- Identify the consequences of `Thread.sleep`, `Future.get`, JDBC, synchronous HTTP, locks, and semaphores running on a bounded pool.
- Explain why `parallelStream` does not automatically provide **backpressure, timeouts, retries, idempotency, cancellation, or exactly-once guarantees**.
- Choose appropriate collectors, reductions, `Spliterator` sources, and order-preserving operations for parallel pipelines.
- Design I/O handling using executors with clear lifecycle rules, bounded in-flight tasks, and explicit error policies.
- Measure **latency, throughput, allocation, wait times, and resource utilization** before choosing an execution strategy.

## 2. Concurrency, Parallelism, and Blocking Are Three Different Axes

**Concurrency** means multiple tasks can be *in progress* and interleaved. **Parallelism** means at a given instant multiple tasks are actually running on distinct computing resources. **Blocking** means the executing thread cannot proceed with its current work until an external condition is satisfied.

~~~text
Concurrency (single CPU, interleaved schedule):
Thread A: [work] [wait]        [work]   [done]
Thread B:        [work] [work] [wait]   [done]

Parallelism (two CPUs/cores executing simultaneously):
Core 1:  [A computing] [A continues]
Core 2:  [B computing] [B continues]

Blocking I/O (worker holds slot without computing):
Worker:  [send req] [===== network wait =====] [receive result]
CPU:     [other work may need its own execution resources]
~~~

An application with 200 HTTP requests waiting is **concurrent**, yet does not need 200 CPU computations running **in parallel**. Conversely, summing a large array can utilize multiple cores briefly without any I/O.

### Classifying Several Operations

| Operation | Usually Primarily Bounded By | Can Block Thread? |
| --- | --- | --- |
| Hashing, filtering numbers, matrix transforms | CPU and memory bandwidth | Typically does not wait on I/O |
| `Thread.sleep(...)` | Wait duration | Yes; thread sleeps |
| JDBC `executeQuery()` | Database/connections/network | Can block |
| `HttpClient.send(...)` | Network and server | Can block |
| `Future.get()` | Other task completion | Can block |
| `BlockingQueue.take()` | Element availability in queue | Can block |
| `Semaphore.acquire()` | Permit release | Can block |
| Contended `synchronized` | Lock held by another thread | Can block |
| `HttpClient.sendAsync(...)` | Network, yet returns a future immediately | Initiating call usually does not wait for response; continuation must be organized properly |

Looking only at a callback's return type is insufficient. Two functions can share the signature `Function<Id, Result>` while one computes purely and the other performs synchronous I/O. **Behavior** determines the suitable execution model.

## 3. `parallelStream` Changes Execution Mode, Not the Data Model

~~~java
import java.util.List;

class SequentialAndParallel {
    static List<Integer> squares(List<Integer> numbers) {
        return numbers.stream()
            .map(n -> n * n)
            .toList();
    }

    static List<Integer> squaresParallel(List<Integer> numbers) {
        return numbers.parallelStream()
            .map(n -> n * n)
            .toList();
    }
}
~~~

Both express the same transformation chain **List → Stream → map → List**. The difference is that the second pipeline is marked **parallel**, permitting tasks to execute across multiple threads.

Common misconceptions:

1. `parallelStream()` does not immediately traverse elements before a terminal operation. A Stream pipeline generally executes upon `toList`, `sum`, `collect`, `reduce`, or another terminal.
2. `parallel()` configures the pipeline mode; it does not mean "start running in the background." Normal terminal calls still **wait for work to complete** before returning a value.
3. There is no promise of **one thread per element**. The runtime can split the sequence into larger chunks and distribute them across workers.
4. The thread calling the terminal operation may also participate in processing. Never assume all callbacks run solely on pool worker threads.
5. With an encounter-ordered source and an order-preserving terminal like `toList`, **result value order** can be preserved even though **callback execution order/timing** is not guaranteed like a sequential loop.

### Stream Is Not a Future

~~~java
long sum = java.util.stream.LongStream.rangeClosed(1, 1_000)
    .parallel()
    .sum();

System.out.println(sum); // 500500
~~~

`sum()` returns a `long` after finishing calculation. This is not an API returning `Future<Long>` so the caller can move on and collect the result later. If an application needs to coordinate asynchronous tasks, use a suitable abstraction (such as `CompletableFuture` or an executor) rather than assuming `parallelStream` manages asynchronous task lifecycles.

## 4. Fork/Join: Splitting Work and Combining Results

In common Java implementations, parallel streams use **Fork/Join** to split data chunks into subtasks and combine results.

~~~text
                    [0 .. 999]
                      /    \
               [0 .. 499]  [500 .. 999]
                 /  \         /   \
             [0..249] ...   ...  [750..999]
                 │                │
                 ▼                ▼
          worker computes  worker computes
                 └── combine ... ┘
                        │
                        ▼
                   final result
~~~

`ForkJoinPool` is designed primarily for **divide, process, and combine** tasks. It uses **work stealing**: when a worker empties its local queue, it can steal work from other workers' queues.

This generally suits computations with:

- Large, easily splittable data.
- Substantial per-element CPU work.
- Pure callbacks without shared mutable state.
- Results combinable under valid laws.

Primitive sum example:

~~~java
import java.util.stream.LongStream;

long count = LongStream.range(0, 1_000_000)
    .parallel()
    .filter(n -> n % 3 == 0)
    .count();

System.out.println(count); // 333334
~~~

Here there is no database, file, network, or external state inside callbacks. The runtime can split work; the count result remains deterministic.

**Fork/Join does not mean every callback is fit for parallel execution**. If a branch ties up a worker waiting on a connection or another task, that worker is unavailable for computation while blocked.

## 5. Shared Thread Pool: `ForkJoinPool.commonPool()`

The JDK provides a shared `ForkJoinPool` across the Java process:

~~~java
import java.util.concurrent.ForkJoinPool;

ForkJoinPool common = ForkJoinPool.commonPool();

System.out.println(
    "Configured parallelism: " +
    common.getParallelism()
);

System.out.println(
    "Common pool parallelism: " +
    ForkJoinPool.getCommonPoolParallelism()
);
~~~

In common JDK implementations, ordinary parallel stream work runs via Fork/Join, typically sharing the **common pool** and potentially also using the invoking thread. The common pool is also used by default by many async APIs, such as `CompletableFuture.supplyAsync(...)` without an explicit executor, depending on environment and implementation details.

### Shared Does Not Mean "One Pool Per Call"

~~~text
Request A ── parallelStream() ──┐
                                │
Request B ── parallelStream() ──┼── same shared execution resource
                                │     ForkJoinPool.commonPool()
Scheduled job ─ parallelStream()┤          /     |     \
                                │       worker worker worker
Async task ── supplyAsync() ────┘
~~~

If request A runs many blocking callbacks, request B and background jobs can suffer in **queue wait time, latency, and CPU utilization**. This is a **shared resource contention** problem, invisible when reading a single pipeline in isolation.

### Distinguish Stream Contracts From Pool Details

**The Stream API contract does not allow callers to specify an executor via `parallelStream()` or `parallel()`.** Which pool a parallel stream uses and how it coordinates with the calling thread are details of the running JDK; do not base library contracts on unguaranteed assumptions.

Wrapping a parallel stream inside `ForkJoinPool.submit(() -> stream.parallel()...)` sometimes causes it to use the submitting pool on certain JDKs, yet **that is not an official Stream API for configuring an isolated pool**. When execution boundaries, quotas, or lifecycles must be contractually enforced, design with `ExecutorService`, `CompletableFuture` with an explicit executor, or an appropriate processing framework.

### Common Pool Size Is Not an Ideal I/O Limit

`getCommonPoolParallelism()` reflects the pool's target parallelism level, not "how many DB connections should run," "how many queries per request," or "all threads in the system equal this number." JVM/container settings, pool configuration, source characteristics, and other pools all interact.

Do not tune `java.util.concurrent.ForkJoinPool.common.parallelism` as a default optimization for an API just because callbacks inside are blocking: altering the common pool affects the entire application and still does not address connection limits, timeouts, or retry policies.

## 6. Observing Threads: Illustration, Not a Measurement

~~~java
import java.util.List;
import java.util.stream.IntStream;

public class ParallelThreadObservation {
    public static void main(String[] args) {
        List<String> observations =
            IntStream.range(0, 12)
                .parallel()
                .mapToObj(n ->
                    n + ":" + Thread.currentThread().getName()
                )
                .toList();

        observations.forEach(System.out::println);
    }
}
~~~

Running this may show `main` and several workers; exact thread names, participating worker counts, and work splits **are not standardized test assertions**.

`toList()` on an encounter-ordered stream like `IntStream.range` returns elements in source encounter order, even though callbacks may evaluate across multiple threads. Do not equate:

- **Element order in the result**.
- **Order callbacks start**.
- **Order callbacks finish**.
- **Thread names and counts used**.

Performance measurement must observe actual workloads, not a few printed thread names. In particular, `System.out.println` inside callbacks is **synchronized I/O**, which can distort parallel speed measurements.

## 7. What Do Blocking Operations Do to Workers in a Bounded Pool?

A blocking callback forces the executing thread to **wait** rather than progressing other work:

~~~java
import java.util.concurrent.TimeUnit;

static String slowLookup(int id) {
    try {
        TimeUnit.MILLISECONDS.sleep(100);
        return "item-" + id;
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("lookup interrupted", ex);
    }
}
~~~

This simulates **wait time**, not real network access. Sleeping 100 ms consumes no useful compute CPU; it stalls the waiting thread's execution slot.

~~~java
import java.util.List;
import java.util.stream.IntStream;

List<String> fetched = IntStream.range(0, 20)
    .parallel()
    .mapToObj(id -> slowLookup(id))
    .toList();
~~~

Result-wise, the pipeline produces 20 strings in numeric order. Yet to finish, it must endure all 20 waits. **Concurrent blocking count, available workers, and other tasks sharing the pool** heavily influence completion time.

### Not Simply "Blocking One Worker Equals Losing One Core"

While a worker waits on network or sleeps, the CPU can schedule other threads. The main issue is that **the pool has a bounded active task capacity**; a blocked worker stops advancing pool tasks during the wait. Fork/Join includes certain compensation mechanisms when blocking is declared, yet you must never assume the pool can or will spawn infinite workers to cover arbitrary I/O calls.

### Bottlenecks Can Lie Downstream of the JVM

Suppose a database pool has only 10 connections while a pipeline attempts 100 concurrent queries. Many calls wait for connections, the database faces heavier contention, and throughput **does not scale with thread count**.

**More concurrency helps only when downstream systems and execution resources can absorb it.** Raising concurrency can worsen *average latency*, *p95*, and timeout rates.

## 8. Common Blocking Sources in Real Pipelines

| Blocking Source | Example | What Must Be Controlled |
| --- | --- | --- |
| Synchronous HTTP | `HttpClient.send(...)` | Connections, deadlines, retries, target server load |
| JDBC/ORM | `DataSource.getConnection()`, queries | Connection pool, transactions, DB timeouts |
| Synchronous file read | `InputStream.read(...)` | I/O limits, closing resources |
| Lock waiting | `synchronized`, `Lock.lock()` | Lock scope, lock order, contention |
| Waiting on another task | `Future.get()`, `CompletableFuture.join()` | Dependency graph, starvation, timeouts |
| Condition waiting | `BlockingQueue.take()`, `Semaphore.acquire()` | Progress guarantees, cancellation, interruption |
| Active/timed wait | `Thread.sleep(...)` | Wasting execution slots while waiting |

Different blocking kinds require different remedies. For instance, an async HTTP client may avoid holding the calling thread while waiting for responses, yet still requires **request caps**, timeout tracking, and response error handling. Even a dedicated executor with many platform threads can still accumulate huge queues or exhaust connections.

## 9. Contending With Default `CompletableFuture` Work

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Long> future =
    CompletableFuture.supplyAsync(() -> calculate());

long value = future.join();
~~~

Without an executor argument, many async `CompletableFuture` operations use the default executor (typically the common Fork/Join pool, subject to configuration/JDK exceptions). If parallel streams in the same JVM also use that pool, they can **share and contend for workers**.

An architecture worth examining:

~~~text
API A
  └── request handler
       └── parallelStream()
            └── repository.load()  ← blocking

API B
  └── supplyAsync(compute)         ← needs workers for CPU

Job C
  └── parallelStream()
       └── aggregate()             ← needs workers to merge results
~~~

When API A creates heavy concurrent blocking, latencies of B and C can spike even though B and C never touch the repository. That is why **JVM-wide impact** must be evaluated, not just isolated single-request benchmarks.

### Specify an Executor When Control Is Needed

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;

ExecutorService ioExecutor =
    java.util.concurrent.Executors.newFixedThreadPool(8);

CompletableFuture<String> loaded =
    CompletableFuture.supplyAsync(
        () -> slowLookup(7),
        ioExecutor
    );

// Caller/owner must shut down ioExecutor per lifecycle.
~~~

Here the pool is passed **explicitly** to `supplyAsync`. This does not make `slowLookup` non-blocking: it simply moves blocking onto threads dedicated to that purpose. Moreover, `newFixedThreadPool` uses an unbounded queue by default; **you must bound submitted work** or configure a bounded-queue executor when load can spike.

## 10. Waiting on Other Work Within the Same Execution Pool

A riskier scenario than independent I/O is **task A holding a worker while waiting for B**, where B also needs a worker from the same bounded pool.

~~~text
Bounded pool

Worker 1: Task A ──► waits Future B.get() ──► [blocked]
Worker 2: Task C ──► waits Future D.get() ──► [blocked]

Queue:     [Task B] [Task D] [Task E] ...
             │        │
             └────────┴── need workers to run while workers wait
~~~

If the scheduler lacks support or capacity compensation, this structure can cause **thread starvation deadlock**: running tasks wait on queued tasks that never get scheduled. Not every `Future.get()` inside Fork/Join deadlocks; Fork/Join handles certain join patterns specially and may compensate when work declares blocking. Still, never assume a **nested dependency chain** is safe simply because it sits inside `parallelStream`.

### A Design to Avoid

~~~java
// Illustrates hazardous structure; do not use in production:
ids.parallelStream()
    .map(id -> {
        Future<Result> future = submitToSharedPool(id);
        return future.get(); // Blocks waiting on work in the same bounded pool.
    })
    .toList();
~~~

This is not a complete Java block: `submitToSharedPool`, `Result`, and exception policies are illustrative. The design flaw is **submitting work to a shared resource and blocking that same resource waiting on it**.

When dependencies exist, make the task graph, load limits, and waiting mechanisms explicit. With `CompletableFuture`, use `thenApply`, `thenCompose`, and `allOf` to compose dependencies without calling `get()` inside per-element callbacks; still manage executors and deadlines.

### Do Not Solve This With Unbounded Threads

Increasing worker counts only **pushes limits further out**. If waiting tasks scale with requests or dependencies stall, the system can still exhaust pools, queues, connections, or memory. Sustainable solutions start from **task dependencies and bounded admission control**.

## 11. Where `parallelStream` Fits: CPU-Bound and Lawful Combiners

A pipeline benefits from parallel execution when there is **ample data, relatively heavy per-element work, and independently combinable results**.

~~~java
import java.util.stream.LongStream;

public final class PureCpuAggregation {
    private PureCpuAggregation() {}

    static long mix(long input) {
        long x = input;
        for (int i = 0; i < 120; i++) {
            x ^= x << 13;
            x ^= x >>> 7;
            x ^= x << 17;
        }
        return x;
    }

    static long checksumSequential(int size) {
        return LongStream.range(0, size)
            .map(PureCpuAggregation::mix)
            .reduce(0L, (a, b) -> a ^ b);
    }

    static long checksumParallel(int size) {
        return LongStream.range(0, size)
            .parallel()
            .map(PureCpuAggregation::mix)
            .reduce(0L, (a, b) -> a ^ b);
    }

    public static void main(String[] args) {
        long a = checksumSequential(100_000);
        long b = checksumParallel(100_000);
        System.out.println(a == b); // true
    }
}
~~~

Why can we reason confidently about the output?

- `mix` depends only on `input`, writes no files, mutates no shared variables, and reads no clock.
- `LongStream.range` splits cleanly into sub-ranges.
- XOR on `long` has identity `0L` and is both associative and commutative.
- Regardless of branch splits, the same inputs yield the same checksum.

This example is **structurally sound**, not a guarantee parallel beats sequential for `100_000` elements on every machine. Performance still depends on core count, memory bandwidth, splitting overhead, JVM warmup, and concurrent processes.

### "Right Result" and "Worth Parallelizing" Are Two Decisions

Summing a few hundred numbers may compute rightly in parallel, yet task creation and merging cost more than the useful work. `parallelStream` should be a **workload-driven choice**, not a default property of every collection.

## 12. Amdahl's Principle and Coordination Overhead

Even a CPU-bound workload has non-parallelizable parts: input validation, reading sources, initialization, assembling results, serializing responses, or sequential algorithm portions.

With `f` as the parallelizable fraction and `p` as processing units, the ideal ceiling is commonly illustrated via **Amdahl's Law**:

\[
S(p)\leq
\frac{1}{(1-f)+\frac{f}{p}}
\]

If 80% of total time is parallelizable (`f = 0.8`) across 8 processing units:

\[
S(8)\leq\frac{1}{0.2+0.8/8}
=\frac{1}{0.3}\approx3.33
\]

This bound **excludes overhead** from task splitting, memory contention, allocation, cache misses, GC, and synchronization. On real workloads, speedup can be smaller, zero, or negative.

For I/O-bound workloads, increasing in-flight requests can improve throughput up to a threshold, yet CPU Amdahl's Law **cannot predict performance** because other limits govern: connection pools, servers, rate limits, file descriptors, and wait times.

### Assessing Real Gains

Instead of asking "how many cores?", ask:

1. What percentage of time is actual CPU work?
2. How much time is spent waiting on I/O or locks?
3. Is splitting data cheap?
4. Is merging results a bottleneck?
5. Are other workloads sharing the pool/CPU?
6. Does the change improve *system-wide throughput* or just an isolated benchmark?

## 13. Data Sources and `Spliterator` Determine Splittability

Parallel streams rely on the source's `Spliterator` to traverse and split elements across branches. Traits like `SIZED`, `SUBSIZED`, `ORDERED`, and `trySplit()` effectiveness directly impact efficiency.

~~~java
import java.util.List;
import java.util.Spliterator;

List<Integer> values = List.of(10, 20, 30, 40);

Spliterator<Integer> split = values.spliterator();

System.out.println(split.hasCharacteristics(Spliterator.ORDERED));
// true

System.out.println(split.estimateSize()); // 4
~~~

### Two Sources With N Elements Do Not Share the Same Cost

- `IntStream.range(...)` or arrays have known size and clear bounds, favoring range splitting.
- `ArrayList` supports efficient splitting across many workload types.
- A line-by-line I/O source pays read/split costs and is not always effective to branch.
- An unsized `Iterator` or poorly splitting custom spliterator limits parallel speedup.

`parallel()` **does not magically make every source split evenly**. If a spliterator cannot split, actual execution may stay largely sequential despite the parallel flag.

### Size Alone Is Not Sufficient

A million elements running a cheap `n -> n + 1` may still fail to amortize parallel stream overhead. Conversely, a few thousand elements running heavy independent CPU transforms may justify parallelization if CPU capacity is available.

## 14. Order-Preserving Operations Can Become Bottlenecks

A pipeline often contains **stateful** steps or operations requiring encounter-order preservation:

- `sorted()`: sorts by comparator.
- `distinct()`: removes duplicates, requiring state or coordination.
- `skip(n)` / `limit(n)`: slices by position on ordered streams.
- `takeWhile(p)` / `dropWhile(p)`: slices by **prefix** on ordered streams.
- `forEachOrdered(...)`: executes actions in encounter order when ordered.

~~~java
import java.util.List;

List<Integer> result = List.of(8, 3, 7, 1, 6, 2)
    .parallelStream()
    .sorted()
    .limit(3)
    .toList();

System.out.println(result); // [1, 2, 3]
~~~

The output is right, yet `sorted` cannot inspect just the first three input elements and discard the rest to find the three smallest numbers. Parallelizing `sorted` can help on large enough sources, yet still entails substantial work and coordination.

### `limit` and `skip` on Ordered Parallel Streams

~~~java
import java.util.stream.IntStream;

List<Integer> page = IntStream.range(0, 1_000)
    .parallel()
    .skip(500)
    .limit(20)
    .boxed()
    .toList();

System.out.println(page.get(0)); // 500
~~~

To return exact positions 500–519, the implementation must respect encounter order. On some sources/pipelines, this incurs much greater coordination cost than picking any 20 elements.

`unordered()` may allow optimizations **only when order is not part of the business contract**. Never add `unordered()` to speed up pagination and still assume the result page holds elements 500–519.

### `takeWhile` and `dropWhile` Depend Even More on Prefixes

On ordered streams, `takeWhile` stops at the first non-match and `dropWhile` skips the matching prefix. In parallel pipelines, finding the **encounter-order cutoff point** can demand more coordination than independent per-element filtering.

If the goal is "all elements with timestamp below threshold" without guaranteed input order, `filter` expresses intent more accurately than `takeWhile`. Conversely, if input is sorted and an *exact prefix* is required, do not swap to unordered just for speed.

## 15. `forEach`, `forEachOrdered`, and Side-Effect Order

~~~java
import java.util.stream.IntStream;

IntStream.rangeClosed(1, 5)
    .parallel()
    .forEach(System.out::println);

// Line order can differ from 1, 2, 3, 4, 5.
~~~

`forEach` on a parallel stream makes no callback execution-order guarantee. When actions must follow encounter order:

~~~java
import java.util.stream.IntStream;

IntStream.rangeClosed(1, 5)
    .parallel()
    .forEachOrdered(System.out::println);

// Prints in encounter order: 1, 2, 3, 4, 5.
~~~

`forEachOrdered` can add synchronization overhead or reduce parallel gains; it **is not the default way to build a result list**. If you only want immutable values, use `map(...).toList()`, then perform mandatory I/O at an appropriate boundary.

### `findFirst` and `findAny`

~~~java
import java.util.OptionalInt;
import java.util.stream.IntStream;

OptionalInt first = IntStream.range(1, 100)
    .parallel()
    .filter(n -> n % 7 == 0)
    .findFirst();

System.out.println(first.orElse(-1)); // 7
~~~

`findFirst` is bound to the first element when encounter order exists. `findAny` may return any matching element, making it friendlier when order is irrelevant. Yet it **does not promise returning a different element on each run**; never treat nondeterminism as a randomness source.

## 16. Callbacks With Shared State: Correctness Bug Before Performance Bug

The code below is unsafe:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.IntStream;

List<Integer> unsafe = new ArrayList<>();

// DO NOT do this:
IntStream.range(0, 10_000)
    .parallel()
    .forEach(unsafe::add);

// Size/contents can be wrong or throw concurrency errors.
~~~

Standard `ArrayList` does not support unsynchronized concurrent writes from multiple threads. Another error-prone pipeline:

~~~java
int[] counter = {0};

// DO NOT mutate shared state in parallel map:
List<Integer> numbered = IntStream.range(0, 1_000)
    .parallel()
    .map(n -> counter[0]++) // race condition
    .boxed()
    .toList();
~~~

The second snippet not only risks lost updates; it also makes each element's output schedule-dependent. A `IntUnaryOperator` callback is not automatically a **pure function** just because it uses lambda syntax.

### Collecting Results Through Stream Mechanisms

~~~java
import java.util.List;
import java.util.stream.IntStream;

List<Integer> safe = IntStream.range(0, 10_000)
    .parallel()
    .boxed()
    .toList();

System.out.println(safe.size()); // 10000
~~~

Here the pipeline returns a result list. On an ordered source, `toList` preserves encounter order; we do not have to guard a shared `ArrayList` inside callbacks.

### AtomicInteger Alone Does Not Make an Algorithm Right

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger sequence = new AtomicInteger();

List<Integer> values = IntStream.range(0, 1_000)
    .parallel()
    .map(n -> sequence.incrementAndGet())
    .boxed()
    .toList();
~~~

`AtomicInteger` increments **atomically**, yet number assignment per element is **nondeterministic**; it can also create contention and hurt reproducibility. If numbering by source position is desired, use indices from `IntStream.range` or an explicitly ordered step rather than relying on worker scheduling.

**Reasoning with immutable data** generally reduces shared state and makes parallel work easier to get right.

## 17. Combination Must Be Associative: `reduce` vs. Collector Mutation

A `reduce` on a parallel stream must have a suitable **identity** and **combiner**. XOR example:

~~~java
long checksum = java.util.stream.LongStream.range(0, 100)
    .parallel()
    .reduce(0L, (a, b) -> a ^ b);
~~~

`0L` is the identity, and XOR is associative across groupings. With ordinary `long` addition, integer sums wrap per Java rules; with `Math.addExact`, addition can throw if overflowing `long`. With floats, **`double` addition is not strictly associative due to rounding**, so sequential and parallel runs can differ slightly.

### Do Not Mutate `reduce`'s Identity

~~~java
import java.util.ArrayList;
import java.util.List;

// Broken design when running in parallel:
List<Integer> bad = List.of(1, 2, 3, 4)
    .parallelStream()
    .reduce(
        new ArrayList<Integer>(),
        (list, number) -> {
            list.add(number);
            return list;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
~~~

A shared mutable identity mutated like this violates reduction requirements. To build a collection using **Stream-managed internal mutation**, use `collect`:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

List<Integer> good = List.of(1, 2, 3, 4)
    .parallelStream()
    .collect(Collectors.toCollection(ArrayList::new));
~~~

A contract-compliant Collector has a `supplier` creating accumulators, an `accumulator` adding elements, and a `combiner` merging local accumulators. It requires no global list mutated concurrently by workers.

## 18. Parallel Collectors, `groupingBy`, and `groupingByConcurrent`

~~~java
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

record Event(String category, int value) {}

List<Event> events = List.of(
    new Event("A", 1),
    new Event("B", 2),
    new Event("A", 3)
);

Map<String, Long> counts = events.parallelStream()
    .collect(Collectors.groupingBy(
        Event::category,
        Collectors.counting()
    ));

ConcurrentMap<String, Long> concurrentCounts =
    events.parallelStream()
        .collect(Collectors.groupingByConcurrent(
            Event::category,
            Collectors.counting()
        ));
~~~

`groupingBy` is not a concurrent collector, yet it can still be **correct in parallel streams**: the runtime uses local results and merges them per the collector contract.

`groupingByConcurrent` yields a `ConcurrentMap` with matching concurrent/unordered characteristics. That does not mean it is **always faster**; per-key contention and encounter-order requirements may favor another option.

### Collector Characteristics Are a Contract

| Characteristic | Meaning | Warning |
| --- | --- | --- |
| `CONCURRENT` | Accumulator may be called concurrently on the same container | Use only when container/accumulator genuinely support it |
| `UNORDERED` | Output is not bound to encounter order | Unsuitable when result order is required |
| `IDENTITY_FINISH` | Finishing step is identity | Must not be set if finisher transforms accumulator to another type |

**Parallel-safe** does not mean every accumulator is mutated concurrently by multiple threads. A non-concurrent collector can be valid because each branch gets its own accumulator and merges later.

If exact log ordering is required, using an unordered concurrent collector and relying on Map/Set iteration order will break the contract, even if small tests happen to pass.

## 19. Using `ExecutorService` for Controlled Thread Pools in Blocking I/O

When you genuinely need to run **synchronous** I/O calls concurrently, an explicitly owned executor lets you:

1. Set the worker count.
2. Submit `Callable<T>` tasks and receive `Future<T>`.
3. Enforce batch-level or per-result timeouts.
4. Handle individual failures.
5. Specify **who shuts down the executor and when**.

Below is a standalone Java 17 program. `Thread.sleep` only simulates wait time without sending real HTTP requests:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.stream.IntStream;

public class BoundedBlockingBatch {
    static String fetchSimulated(int id)
        throws InterruptedException {
        TimeUnit.MILLISECONDS.sleep(40);
        return "item-" + id;
    }

    public static void main(String[] args)
        throws InterruptedException {

        List<Callable<String>> jobs = IntStream.range(0, 12)
            .mapToObj(id -> (Callable<String>)
                () -> fetchSimulated(id))
            .toList();

        ExecutorService pool = Executors.newFixedThreadPool(4);

        try {
            List<Future<String>> futures =
                pool.invokeAll(jobs, 2, TimeUnit.SECONDS);

            List<String> results = new ArrayList<>();

            for (Future<String> future : futures) {
                if (future.isCancelled()) {
                    results.add("TIMED_OUT");
                    continue;
                }

                try {
                    results.add(future.get());
                } catch (ExecutionException ex) {
                    results.add(
                        "FAILED:" + ex.getCause().getClass()
                            .getSimpleName()
                    );
                } catch (CancellationException ex) {
                    results.add("CANCELLED");
                }
            }

            System.out.println(results);
        } finally {
            pool.shutdown();

            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        }
    }
}
~~~

What this program demonstrates:

- Only **4 workers** are created in the executor; remaining tasks queue up.
- `invokeAll(jobs, 2, TimeUnit.SECONDS)` tries to finish the batch before the deadline, canceling incomplete tasks when time expires.
- Each `Future` tracks an individual result, failure, or cancellation.
- The executor is created **inside `main` and shut down in `finally`**; this lifecycle fits a standalone demo, not creating/closing a shared executor per request.

With `InterruptedException` declared on `main`, the example lets interruption propagate to the caller. In library code, if you **catch** `InterruptedException` without rethrowing, consider restoring the interrupt flag via `Thread.currentThread().interrupt()` per contract.

### Three Limitations of This Example

**First:** `newFixedThreadPool(4)` uses an **unbounded queue**, so 4 workers do not prevent the system from queuing millions of jobs. Preventing overload requires bounding both **submitted tasks** and **queue depth**.

**Second:** `Future` timeouts/cancellations can send interrupts to tasks, yet **do not guarantee underlying blocking I/O stops immediately**. Drivers or clients may need timeouts configured at connection, socket, and query levels.

**Third:** executors do not provide idempotency, retries, external rate limits, or transactions. They simply offer **a more controllable execution boundary** than running arbitrary I/O in the common pool.

## 20. `CompletableFuture` With an Explicit Executor

`CompletableFuture` is useful for **composing asynchronous tasks** while letting you pass an executor where you want to control task execution.

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class AsyncBatchExample {
    static String load(int id) {
        try {
            TimeUnit.MILLISECONDS.sleep(40);
            return "item-" + id;
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "interrupted load", ex
            );
        }
    }

    public static void main(String[] args) {
        ExecutorService ioExecutor = Executors.newFixedThreadPool(4);

        try {
            List<CompletableFuture<String>> futures =
                List.of(1, 2, 3, 4, 5, 6).stream()
                    .map(id -> CompletableFuture.supplyAsync(
                        () -> load(id),
                        ioExecutor
                    ))
                    .toList();

            CompletableFuture<Void> all =
                CompletableFuture.allOf(
                    futures.toArray(
                        new CompletableFuture<?>[0]
                    )
                );

            all.orTimeout(2, TimeUnit.SECONDS).join();

            List<String> results = futures.stream()
                .map(CompletableFuture::join)
                .toList();

            System.out.println(results);
        } finally {
            ioExecutor.shutdownNow();
        }
    }
}
~~~

In this example:

- `supplyAsync(..., ioExecutor)` **specifies the executor** instead of using the default async executor.
- `allOf` creates a future completing when all component futures finish; it does not collect values into `List<String>` automatically.
- `join()` on `all.orTimeout(...).join()` is still a **blocking wait point on the calling thread**. We use it at the demo boundary, never placing `join` inside callbacks running on the same executor creating cross-dependencies.
- `orTimeout` can complete the combined future with a timeout error. **It does not guarantee canceling/interrupting running component tasks**; real programs need explicit cleanup policies.

If a task fails, `join()` throws `CompletionException`; if canceled, it throws `CancellationException`. Production code should translate these into appropriate error types. Calling `shutdownNow()` in `finally` stops an executor **created by `main` itself**; never do this to a shared executor injected into a service.

### Composing Instead of Nested Waiting

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> name =
    CompletableFuture.completedFuture("an");

CompletableFuture<String> upper =
    name.thenApply(String::toUpperCase);

CompletableFuture<Integer> length =
    upper.thenCompose(text ->
        CompletableFuture.completedFuture(text.length())
    );

System.out.println(length.join()); // 2
~~~

`thenApply` transforms a result once available; `thenCompose` flattens steps returning a `CompletionStage`. Callbacks without an `Async` suffix may run on the thread completing the prior stage or on the calling thread in some cases; do not assume they automatically dispatch to a new executor.

When CPU or I/O stages must run on a specific pool, use `...Async(..., executor)` methods and specify dispatch policies explicitly rather than relying on thread names seen in a single run.

## 21. Concurrency Limits and Backpressure: Worker Count Is Not Enough

A system can have an 8-thread executor and still **queue unboundedly** if job arrival rate exceeds completion rate. Latency then climbs, memory balloons, and requests time out en masse.

~~~text
Arrival rate:    500 jobs/s
Processing rate: 200 jobs/s

Every second: queue grows by ~300 jobs.
Worker cap = 8 DOES NOT cap queue depth.
~~~

**Backpressure** prevents producers from submitting work faster than consumers can handle. Strategies include:

- Using a **bounded queue** with a full-queue policy.
- Bounding in-flight requests via semaphores or bulkheads.
- Splitting data into bounded-size batches.
- Failing fast (rejecting early), returning overload status, or throttling upstream.
- Coordinating via reactive streams or dedicated queues when load and pipelines grow complex.

### Bounded Queue Executor and Rejection Policy

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ExecutorService boundedIoPool = new ThreadPoolExecutor(
    4,                               // corePoolSize
    4,                               // maximumPoolSize
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(12),  // max 12 queued jobs
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

This executor runs up to 4 active tasks and queues up to 12 tasks (ignoring other thread-lifecycle details). When full, `AbortPolicy` throws `RejectedExecutionException` on submit/execute.

**This is an API decision, not an ignorable error.** Catch and map rejections into a suitable overload policy rather than swallowing exceptions and hanging requests.

`CallerRunsPolicy` is another option, yet it runs tasks on the **submitting caller thread** in some situations; that can block request-receiving threads and alter latency. If the pool has shut down, policies behave differently as well. Never switch to `CallerRunsPolicy` without evaluating consequences.

### Limiting Outbound Calls With `Semaphore`

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class LimitedRepositoryAccess {
    private final Semaphore permits = new Semaphore(8);

    String load(int id) {
        boolean acquired = false;

        try {
            acquired = permits.tryAcquire(
                500, TimeUnit.MILLISECONDS
            );

            if (!acquired) {
                throw new IllegalStateException(
                    "repository is busy"
                );
            }

            return slowLookup(id);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "interrupted while waiting for permit", ex
            );
        } finally {
            if (acquired) {
                permits.release();
            }
        }
    }
}
~~~

Here **at most eight calls enter the protected region** simultaneously on the same `LimitedRepositoryAccess` instance. `tryAcquire(timeout)` prevents waiting forever for a permit. `finally` releases the permit even if `slowLookup` fails.

However, if thousands of tasks are submitted upfront, they can still **occupy queue slots or workers waiting for permits**. An internal semaphore only limits **concurrent calls entering the resource**, not admitted upstream work. Under high load, combine **admission control before submission** with executor/queue sizing.

### Pool and Connection Sizes Must Be Balanced

If the database pool has eight connections for the entire app, an eight-worker executor dedicated to one query type can consume all capacity, starving other APIs. Do not mechanically mirror connection pool size onto one executor; account for **all work sharing the resource**, per-request consumption, and latency budgets.

## 22. `ForkJoinPool.managedBlock`: A Specialized Tool, Not a Universal Fix

Fork/Join provides:

~~~java
java.util.concurrent.ForkJoinPool.managedBlock(blocker);
~~~

with `ForkJoinPool.ManagedBlocker`. It notifies the Fork/Join framework that a task **may block**, letting the runtime make compensation adjustments in certain situations.

Example waiting on a `BlockingQueue`:

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ForkJoinPool;

final class ManagedQueueTake {
    private ManagedQueueTake() {}

    static <T> T takeManaged(BlockingQueue<T> queue)
        throws InterruptedException {

        final class TakeBlocker
            implements ForkJoinPool.ManagedBlocker {

            private T value;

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
        }

        TakeBlocker blocker = new TakeBlocker();
        ForkJoinPool.managedBlock(blocker);
        return blocker.value;
    }
}
~~~

This illustrates a **specialized API**, not advice to wrap every `repository.load()` in `managedBlock`. Key limitations:

1. Managed blocking **does not make I/O non-blocking**; the thread still blocks.
2. Worker compensation depends on pool state and resource limits, **not guaranteeing unbounded scaling**.
3. It sets no database timeout, cancels no HTTP requests, and enforces no backpressure.
4. `isReleasable`/`block` must obey contracts and handle interruption properly.
5. For typical I/O workloads, a dedicated executor or async API with explicit limits is usually **easier to operate and control**.

Do not use `managedBlock` as an excuse to push unbounded blocking I/O into `parallelStream`.

## 23. Wrapping `parallelStream` in a Custom Pool: Understand API Limits

Code occasionally seen in the wild:

~~~java
import java.util.concurrent.ForkJoinPool;

ForkJoinPool customPool = new ForkJoinPool(4);

try {
    long result = customPool.submit(
        () -> data.parallelStream()
            .mapToLong(Item::value)
            .sum()
    ).join();

    System.out.println(result);
} finally {
    customPool.shutdown();
}
~~~

Here `data` and `Item` illustrate a real source. Certain JDK versions/implementations let parallel stream work participate in the submitting worker's pool; however, **`Stream.parallel()` has no overload accepting an `Executor`**.

Do not build **critical resource isolation contracts** on "wrapping a parallel stream in `customPool.submit` guarantees every callback runs solely in the custom pool." If strict isolation is required in production, check target JDK documentation and implementation behavior, or pick a model allowing **explicit executor assignment** per task.

### Do Not Equate "Custom Pool" With "Proper Limits"

Even when tasks run inside a dedicated pool, they can still:

- Block every worker on I/O.
- Pile huge job backlogs into the queue.
- Share one DB connection pool with the rest of the app.
- Deadlock waiting on each other.
- Fail without proper timeout/cancellation policies.

**Thread** isolation is only one part of resource isolation. Define **request budgets, connections, memory, deadlines, and error policies** together.

## 24. Non-Blocking I/O vs. Blocking I/O on an Executor: How Do They Differ?

Two designs can both return `CompletableFuture<T>` yet use threads differently:

### Wrapping a Blocking Call in `supplyAsync`

~~~java
CompletableFuture<Response> future =
    CompletableFuture.supplyAsync(
        () -> blockingClient.load(id),
        ioExecutor
    );
~~~

This pseudocode uses `Response`, `blockingClient`, and `id` as application components. The callback **still blocks an `ioExecutor` worker** while `load` waits for a response. `supplyAsync` only shifts waiting onto the chosen executor instead of the caller thread.

### Using an Async API Provided by the Client

Java 11+ provides `java.net.http.HttpClient.sendAsync`:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.org/")
    )
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

CompletableFuture<String> bodyFuture =
    client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofString()
    ).thenApply(HttpResponse::body);
~~~

`sendAsync` returns a future without waiting for the entire HTTP response like synchronous `send`; the HTTP library manages asynchronous operation internally. However, that **does not mean zero threads are used**, nor does it eliminate connection caps, in-flight request limits, memory, timeouts, or threads used to process responses.

The example merely demonstrates the API and requires no real network request while studying. `example.org` is an illustrative URL. If a real request fails, the future completes exceptionally and error handling needs its own contract.

### What Should You Choose?

- **CPU-bound:** evaluate sequential or parallel execution on a splittable source.
- **Blocking I/O with sync-only libraries:** dedicated I/O executor with concurrency limits and deadlines.
- **I/O with reliable async APIs:** use async APIs and compose futures, still bounding in-flight work.
- **Mixed CPU + I/O:** assign each stage explicitly to suitable resources, avoiding blocking CPU workers on network waits.

Do not treat `parallelStream` as a "converter from sync I/O to async I/O." It does not change the blocking nature of callbacks.

## 25. Timeout, Cancellation, and Interruption Are Three Different Mechanisms

**Timeout** means the caller decides not to wait past a duration or deadline. **Cancellation** is a request to cancel a task. **Interruption** is a cooperative signal sent to a thread in Java. They relate closely yet **are not identical**.

### Future and Sending Cancellation Requests

~~~java
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

try {
    String value = future.get(1, TimeUnit.SECONDS);
    use(value);
} catch (TimeoutException ex) {
    future.cancel(true); // Request cancellation, may interrupt task.
}
~~~

Here `future` and `use` belong to surrounding program context. `cancel(true)` on a `Future` requests cancellation with potential interruption of the executing thread; **there is no guarantee every blocking library releases immediately**. Tasks waiting on DB drivers, network libraries, or native I/O may need dedicated timeouts and cancellation support.

### CompletableFuture Does Not Turn Cancellation Into Interrupt

`CompletableFuture.cancel(true)` completes the future in a canceled state per `CompletableFuture`'s contract, yet the `mayInterruptIfRunning` flag does not cause `CompletableFuture` to interrupt a running computation the way `FutureTask` can. Never assume:

~~~java
stage.cancel(true);
// Do not assume blockingCall() was definitely interrupted.
~~~

Similarly, `orTimeout(...)` can fail the future with a timeout exception, yet **does not guarantee underlying blocking I/O has stopped**.

### Responding Properly to Interruption

~~~java
import java.util.concurrent.TimeUnit;

static String slowOperation() {
    try {
        TimeUnit.MILLISECONDS.sleep(100);
        return "READY";
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(
            "operation interrupted", ex
        );
    }
}
~~~

When signatures like `Function`/`Supplier` disallow `throws InterruptedException`, one approach is **restoring the interrupt flag** and throwing an appropriate exception. When method signatures allow it, **propagating `InterruptedException`** expresses intent more clearly. Never swallow interruption and continue long work as if nothing happened.

### End-to-End Deadlines

A request may traverse several steps:

~~~text
Request (total deadline 2 seconds)
    │
    ├── wait in executor queue
    ├── wait for semaphore permit
    ├── wait in connection pool
    └── wait for HTTP/DB response
~~~

If each step gets its own **2-second timeout** without subtracting elapsed time, total duration can exceed the request budget. In real systems, compute **remaining time against a shared deadline** and pass it down to supporting layers. `parallelStream` does none of this on its own.

## 26. Managing Executor Lifecycles and Resources

An executor must not be created and abandoned on every API call:

~~~java
// Do not create a new executor per item:
for (int id : ids) {
    var executor = java.util.concurrent.Executors
        .newFixedThreadPool(4);
    executor.submit(() -> slowLookup(id));
    // No shutdown rule and no result collection.
}
~~~

Such designs spawn too many threads/pools, defeat load limits, and can keep processes from exiting because non-daemon workers never shut down.

### Clarity on Ownership

| Object | Typical Owner | Responsibilities |
| --- | --- | --- |
| Application-scoped executor | Composition root / infrastructure layer | Configuration, monitoring, shutdown on app stop |
| Standalone batch task executor | The task creating it | Shutdown in `finally`, await/active cancellation |
| HTTP client or data source | Infrastructure layer | Connection lifecycle, timeouts, metrics |
| Per-request Future | Request coordinator | Tracking outcome, errors, deadlines, cancellation |
| Pure data / records | Business core | Never attach external resource closing to value objects |

In **Java 17**, `ExecutorService` is not used as an `AutoCloseable` contract for `try-with-resources`. Write explicit `shutdown()`/`shutdownNow()` and `awaitTermination(...)`, or use your framework's lifecycle management.

### Never Shut Down an Injected Executor After One Request

~~~java
import java.util.concurrent.ExecutorService;

final class LookupService {
    private final ExecutorService ioExecutor;

    LookupService(ExecutorService ioExecutor) {
        this.ioExecutor = ioExecutor;
    }

    // Service uses the executor, but does not own shutdown rights
    // at the end of each call; the executor's owner closes it.
}
~~~

This ownership policy matters: a single request must never accidentally shut down a pool **serving other requests**. With DI, document whether an executor is **owned** or **borrowed**.

## 27. Do Not Put Mandatory I/O Tasks Inside Stream Callbacks

Consider a pipeline:

~~~java
orders.parallelStream()
    .map(order -> {
        auditService.record("started", order.id());
        return calculate(order);
    })
    .toList();
~~~

This is **illustrative code** with `orders`, `auditService`, and `calculate` provided by the system. It has three problems:

1. `map` mixes calculation and I/O, coupling parallel work to the audit service.
2. If the terminal operation or pipeline is refactored, callback invocation counts/order are no longer safe for **mandatory actions**.
3. If computation fails after recording the audit, there is no automatic rollback; a retried request may write the audit again.

### Separating Pure Decisions From Effectful Actions

~~~java
record AuditCommand(String orderId, String action) {}
record Decision(long amountCents, AuditCommand audit) {}

static Decision decide(Order order) {
    long total = calculatePure(order);
    return new Decision(
        total,
        new AuditCommand(order.id(), "CALCULATED")
    );
}
~~~

`Order` and `calculatePure` are illustrative domain types. Crucially, `decide` **returns data describing what needs doing** instead of firing the audit directly. An orchestrator can compute `Decision` values via a pure pipeline and execute commands under bounded I/O policies.

~~~text
Orders
  │
  ▼
parallelStream().map(decide)    ← CPU-bound, no external writes
  │
  ▼
List<Decision>
  │
  ▼
Imperative shell
  ├── orchestrate persistence/audit
  ├── concurrency limits
  ├── retry/idempotency
  └── deadlines and error control
~~~

This design creates a testable boundary. It does not guarantee "exactly-once delivery" on its own: the orchestration layer itself must supply idempotency, transactions, outbox patterns, or needed consistency mechanisms.

### Not All Side-Effecting Callbacks Are Forbidden

`forEach` is commonly used at boundaries to perform actions per element. The warning is **against turning computational callbacks in parallel pipelines into mandatory business effects lacking contracts for ordering, retries, errors, and concurrency**.

When I/O is the primary work, a sequential loop with timeouts or a dedicated I/O executor is often clearer than a convoluted Stream chain.

## 28. Measuring Performance Under Load: Latency and Throughput Are Not One Number

A single timing measurement:

~~~java
long start = System.nanoTime();
long count = values.parallelStream().filter(predicate).count();
long elapsed = System.nanoTime() - start;
~~~

is insufficient to claim a parallel pipeline fits production. Results can be skewed by:

- Cold JIT, compiler optimizations, and GC.
- Terminal optimizations skipping callbacks the author assumed would run.
- Small datasets or overly warm CPU caches.
- An idle common pool during the microbenchmark vs. contention under concurrent requests.
- Unconsumed/unchecked return values leading to dead-code elimination in microbenchmarks.
- Fake sleep-based I/O failing to represent real connection/database limits.

### Which Metrics Should Be Measured?

| Metric | Why Needed? |
| --- | --- |
| Throughput (requests/s, items/s) | How much work the system finishes per unit time |
| Latency p50, p95, p99 | How long tail users wait |
| CPU utilization | Whether CPU headroom exists or is saturated |
| Executor active threads, queue depth | Whether work is queuing excessively |
| Connection pool wait / DB latency | Whether bottlenecks sit outside the executor |
| Allocation rate and GC pauses | Whether pipelines allocate excess objects/queues |
| Timeouts, rejections, cancellations | Whether gains come at the cost of errors or dropped load |
| In-flight requests | Actual concurrency level |

### Fair Comparisons

Compare the same input set under the same correctness criteria:

1. Sequential `stream()`.
2. `parallelStream()` on **pure CPU-bound** workloads.
3. Dedicated executor with fixed workers and bounded queue on **I/O-bound** workloads.
4. Async client if supported, with bounded maximum in-flight requests.

For CPU operations, use JMH and ensure outputs are properly consumed. For real I/O, run load tests with deadlines, mixed traffic, and realistic test infrastructure; **a JMH microbenchmark on a single network call** may misrepresent production operation.

**Do not optimize based on thread counts printed in logs.** Optimize **the measured data path and bottlenecks**.

## 29. Deterministically Testing Blocking Conditions

Avoid testing multithreaded code with `Thread.sleep(100)` and guessing a task finished. When verifying that a task is genuinely **waiting**, use `CountDownLatch` for controlled coordination.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class BlockingContractCheck {
    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            Future<String> task = pool.submit(() -> {
                started.countDown();
                release.await();
                return "DONE";
            });

            if (!started.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError("task did not start");
            }

            if (task.isDone()) {
                throw new AssertionError("task ended before release");
            }

            release.countDown();

            String result = task.get(2, TimeUnit.SECONDS);
            if (!"DONE".equals(result)) {
                throw new AssertionError("wrong result");
            }
        } finally {
            release.countDown(); // Prevent task hang if test fails.
            pool.shutdownNow();
        }
    }
}
~~~

Instead of relying on sleep milliseconds, the test controls **when the task is allowed to proceed**. Timeouts on `await`/`get` act as **hang guards**, not as the source of expected behavior.

### Scenarios to Test Separately

- **Sequential/parallel correctness:** same inputs and lawful reductions yield identical results.
- **Blocking failure:** tasks respond to interruption per contract.
- **Full queue:** executors with `AbortPolicy` reject extra work; callers catch and handle rejections.
- **Timeouts:** incomplete tasks are never treated as successful outcomes.
- **Partial failure:** one failing task never silently marks the whole batch "succeeded."
- **Cleanup:** executors are shut down by owners even upon exceptions.
- **Max concurrency:** actual concurrent calls to a resource never exceed configured limits.
- **Cancellation:** callers do not assume all I/O stops the instant a future is canceled.
- **Ordering:** do not assert worker names or unguaranteed `forEach` ordering.

### Parallel Testing Is More Than Speed Comparisons

A pipeline might run faster while dropping records due to a race condition. **Verify results and invariants first**, then measure performance; both test kinds are necessary and neither substitutes for the other.

## 30. Java 17 and Options in Newer Releases

This lesson uses stable **Java 17** APIs:

- `Stream.parallel()` and `Collection.parallelStream()`.
- `ForkJoinPool`, `ExecutorService`, `Future`, `CompletableFuture`.
- `HttpClient.sendAsync` and `HttpClient.send` (since Java 11).
- `ThreadPoolExecutor`, `BlockingQueue`, `Semaphore`, `CountDownLatch`.

### Virtual Threads in Java 21

Java 21 made **virtual threads** a standard feature. They support organizing many blocking tasks in a **thread-per-task** style with different cost profiles than platform threads in many cases, suiting certain I/O-bound apps.

However:

- Virtual threads **do not speed up CPU-bound computation** beyond core limits.
- They do not add database connections or make external servers accept infinite requests.
- Resource concurrency must still be bounded via connection pools, semaphores, rate limits, or equivalent mechanisms.
- Code with `synchronized`, native I/O, or incompatible libraries can affect behavior and efficiency; evaluate on target JDK/frameworks.
- Virtual threads **are not automatically used by `parallelStream()`** just by upgrading to Java 21.

Under Java 17, do not write `Executors.newVirtualThreadPerTaskExecutor()` as runnable code: that API is not a standard Java 17 feature. When upgrading versions, evaluate new APIs, lifecycles, and limits separately.

### Structured Concurrency

**Structured concurrency** coordinates subtasks under clear lifetimes and structured cancellation/result collection. However, related API status has evolved across Java versions; do not treat preview/incubator APIs as Java 17 defaults. Primary examples here rely solely on stable `ExecutorService`/`CompletableFuture`.

## 31. Selection Matrix by Workload Type

| Context | Starting Option | Reason |
| --- | --- | --- |
| Large array, CPU-heavy pure `map`/`reduce` | Measure `stream()` vs. `parallelStream()` | Independently splittable and combinable |
| Small list, very cheap callbacks | `stream()` or loop | Avoid task-splitting overhead |
| Many synchronous JDBC queries | I/O executor + in-flight cap + timeout | Control workers and DB load |
| Async-capable HTTP client | `sendAsync`/async API + admission control | Avoid holding caller threads waiting on responses |
| Periodic jobs, mixed sources sharing pools | Dedicated executors per workload class | Reduce unintended resource contention |
| Action order must be preserved | Ordered pipeline + explicit I/O coordination | Do not rely on parallel worker schedules |
| Order-free results, associative combiners | Suitable parallel reduction/collector | Enables independent merging |
| Tasks waiting on other tasks | Review dependency graph; `thenCompose`/`allOf` | Avoid nested waits occupying workers |
| Dataset lives in DB | Sort, filter, paginate in DB when suitable | Avoid loading all records into Java first |
| Retries, idempotency, transactions needed | Orchestrating service + error-contract APIs | Streams do not manage those constraints |
| High-volume blocking I/O on newer Java | Consider Java 21+ virtual threads | Keep resource concurrency caps |

**Do not choose by slogans like "FP means parallel" or "more threads are always better."** Choose by **data characteristics, work type, and resource contracts**.

## 32. Common Mistakes

| Claim or Code Pattern | Why Is It Wrong or Risky? | Better Approach |
| --- | --- | --- |
| "Adding `parallelStream()` runs in background." | Standard terminal ops still block and return synchronously | Use Future/async if an asynchronous API is needed |
| "Each element gets a thread." | Runtime splits tasks by source and scheduler | Never rely on thread count matching element count |
| "Each parallel stream call gets its own pool." | Implementations typically share the common pool | Assess JVM-wide contention and executor boundaries |
| "Common pool only serves Streams." | Many async APIs share similar default resources | Specify executors for workloads needing isolation |
| "Blocking I/O callbacks are fine because there are many threads." | Workers stall waiting; DB/HTTP also have limits | Use bounded I/O executors or async clients |
| "Increasing common parallelism fixes I/O." | Does not fix connection pools, queues, or deadlines | Identify bottlenecks, apply admission control |
| "`managedBlock` makes I/O non-blocking." | Only hints blocking to the runtime | Keep explicit I/O policies; do not abuse |
| "Wrapping parallelStream in a custom pool is standard isolation." | Stream has no executor overload | Use APIs with explicit executor parameters |
| "`newFixedThreadPool(8)` caps all work at 8." | Default queue is unbounded | Cap queues/in-flight work and handle rejections |
| "`supplyAsync` eliminates blocking I/O." | Blocking callbacks still stall executor workers | Consider async clients, enforce limits |
| "`orTimeout` stops all underlying tasks." | Future timeout does not stop underlying I/O | Enforce deadlines and cancellation across layers |
| "`CompletableFuture.cancel(true)` definitely interrupts." | `CompletableFuture` does not use that parameter to interrupt computation | Design cooperative cancellation |
| "Tasks can freely wait on subtasks in the same pool." | Can cause starvation and cyclic dependencies | Use composition; inspect dependency graphs |
| "`parallel().forEach` preserves order." | No encounter-order action guarantee | Collect output values or use `forEachOrdered` when needed |
| "`forEachOrdered` is always as fast as `forEach`." | Preserving order can limit parallel gains | Choose by contract, measure cost |
| "`takeWhile` on unordered stream gives exact prefix." | No defined encounter order | Keep ordered or use `filter` per requirements |
| "Adding `AtomicInteger` makes every parallel algorithm right." | Only atomic updates; item assignment remains nondeterministic | Separate state, use source indices or reductions |
| "`ArrayList.add` in parallel `forEach` is fine." | Unprotected concurrent mutation | Use collectors or immutable results |
| "`reduce` can mutate a shared mutable identity." | Can break identity/associativity laws | Use `collect` for mutable reductions |
| "`groupingByConcurrent` always beats `groupingBy`." | Contention and lost ordering can hurt | Choose per contract and measure |
| "Parallel is always faster on multi-core machines." | Amdahl, overhead, and other bottlenecks apply | Benchmark under realistic load |
| "Test printing 4 thread names proves 4x speedup." | Thread count does not measure throughput/latency | Run full measurements with warmup |
| "Creating an ExecutorService per item is convenient." | Spawns excessive threads/pools, hard to shut down | Manage ownership at orchestration layer |
| "Shut down DI-injected pool after each request." | Can kill work from other requests | Pool owner manages lifecycle |
| "Parallel streams guarantee exactly-once audits." | Callbacks, retries, and side effects lack transactions | Idempotency/transaction/outbox mechanisms |
| "Upgrading to Java 21 switches parallelStream to virtual threads." | Streams do not swap Fork/Join for virtual threads automatically | Pick APIs suited to Java version |

Issues often begin by **equating an isolated transformation's speed with a loaded system's operational behavior**. `parallelStream` is a data transformation/aggregation API with a parallel execution mode; it is not a general I/O orchestration tool.

## 33. Practice Exercises

Exercises use **Java 17**. Never run examples intentionally designed to hang indefinitely in production environments. For each exercise, state the **correctness contract**, **blocking points**, **occupied resources**, and **testing strategy** before choosing a solution.

### Exercise 1 — Concurrency, Parallelism, and Blocking

Classify the following situations:

1. Two computation tasks running on two cores simultaneously.
2. Ten HTTP requests simultaneously waiting on DB responses.
3. A thread calling `Future.get()` while the task is still incomplete.
4. A Stream processing 100,000 pure elements with `parallel().map(...)`.

Explain why "having many active requests" does not equal "using many CPUs for computation."

### Exercise 2 — Pure CPU-Bound Pipeline

Write a `long mix(long value)` function using only deterministic bitwise or integer operations. Compare XOR aggregation results between `LongStream.range(...).map(...).reduce(0L, xor)` and its `parallel()` version.

Explain XOR's **associativity** and **identity**; do not judge performance from a single run.

### Exercise 3 — Blocking I/O in parallelStream

Given:

~~~java
List<User> users = userIds.parallelStream()
    .map(repository::load)
    .toList();
~~~

Assume each `load` call may wait for a DB connection. List **at least four** risks concerning workers, connection pools, timeouts, and contention with other requests. Propose two alternatives: a bounded I/O executor and an async API if the repository supports it.

### Exercise 4 — Common Pool as a Shared Resource

A service has API A using `parallelStream` with I/O callbacks, API B computing checksums via `parallelStream`, and job C using `CompletableFuture.supplyAsync` without an executor. Sketch the resource contention diagram under common JDK implementations. Explain why measuring B alone while A is idle can mislead.

### Exercise 5 — Result Order vs. Callback Order

Run:

~~~java
IntStream.range(0, 20).parallel()
    .map(n -> n * 2)
    .boxed()
    .toList();
~~~

Then replace the terminal with `forEach(System.out::println)` and `forEachOrdered(System.out::println)`. Compare **result value** order, **print action** order, and encounter-order preservation cost. Do not assert specific thread names.

### Exercise 6 — Shared Mutation

Explain why `parallel().forEach(list::add)` on an `ArrayList` is wrong. Try a version using `Collections.synchronizedList` and one using `collect(toList())`. Does the synchronized version guarantee element encounter order? Why does the result type contract still matter?

### Exercise 7 — Atomic Is Not Enough

Given `IntStream.range(0, 1000).parallel().map(n -> counter.incrementAndGet())` with `AtomicInteger`. Why are there no lost updates, yet values assigned to input positions vary across runs? Propose a pipeline relying solely on **source indices** for deterministic IDs.

### Exercise 8 — Parallel Merging and Associativity

Write a `Collector` or `reduce` computing `sum/count` on a sequence of positive integers. Do not merge by taking the **average of two averages**. Verify results across different group splits. Discuss overflow and error if switching to `double`.

### Exercise 9 — Dedicated Executor for Blocking Work

Use `Executors.newFixedThreadPool(4)` and `invokeAll` to process 12 `Callable` tasks with simulated wait times. Set a batch deadline. Collect successful, failed, and canceled outcomes. Ensure `shutdown` happens in `finally`.

Next, explain **why a fixed-pool executor alone is insufficient against overload** if clients can submit millions of tasks into the queue.

### Exercise 10 — Bounded Queue and Rejection

Create a `ThreadPoolExecutor` with 2 workers, queue capacity 3, and `AbortPolicy`. Use a latch to hold workers busy, submit enough jobs to fill the queue, then submit one more. Verify `RejectedExecutionException` deterministically, then release the latch and shut down the pool. Propose API responses on rejection: overload error, bounded retry, or upstream throttling.

### Exercise 11 — Semaphore and Timeout

Write a class guarding a repository with `Semaphore(3)` and `tryAcquire(timeout)`. Ensure `release()` runs in `finally` and never releases when acquisition failed. Test under load that **at most three concurrent calls enter the repository at once**.

Explain why executor queue control is still needed if hundreds of concurrent requests wait on permits.

### Exercise 12 — Future Waiting on Future Trap

A pool has only two threads. Two running tasks each submit a subtask to the **same pool** and call `get()` to wait. Draw the progress diagram and explain starvation risk. Propose avoiding nested waits via completion stages or external coordination.

You do not need to intentionally deadlock a program to prove it; a task dependency diagram and a deadline-guarded test suffice for this lesson.

### Exercise 13 — Timeout and Cancellation

Given a `CompletableFuture` running a blocking callback on a dedicated executor, apply `orTimeout` to the combined future and test that the caller receives a timeout error. Explain why **the blocking callback is not guaranteed to stop immediately**. Propose HTTP/DB client timeouts and resource cleanup on request cancellation.

### Exercise 14 — Functional Core / Imperative Shell

Design a batch order processing flow:

~~~text
List<Order> → pure Decision computation → List<Decision>
                                               ↓
                                     dispatch save/audit commands
~~~

Identify where `parallelStream` is suitable to test and where a bounded executor or I/O coordinator is needed. If an audit command may be re-sent after a retry, which part needs an idempotency key?

### Exercise 15 — Order and Stateful Pipelines

Given a log sequence sorted by timestamp, compare `parallel().takeWhile(...)`, `parallel().filter(...)`, and `unordered().takeWhile(...)`. State **when** the three differ semantically, and why preserving a prefix can incur parallel coordination cost.

### Exercise 16 — Measure and Conclude

Design an experiment comparing three options: sequential, `parallelStream`, and a bounded I/O executor. Measure **throughput, p95 latency, CPU, queue depth, connection count, and timeout rate** under at least two load levels. Predict a scenario where a parallel pipeline lowers single-request latency yet worsens overall system throughput or p95.

Never conclude the best strategy before checking both correctness and measured data.

## 34. Checklist Before Using `parallelStream()`

1. **What kind of work is it?** CPU-bound, memory-bound, I/O-bound, or mixed?
2. **Do callbacks block?** Database, HTTP, files, sleep, locks, semaphores, `Future.get`?
3. **Does the source split efficiently?** How does `Spliterator` support splitting, sizing, and ordering?
4. **Does each element have enough work to offset overhead?** Never parallelize trivial calculations blindly.
5. **Are callbacks stateless and non-interfering?** Avoid mutating the source or shared mutable objects.
6. **Does reduction satisfy associativity?** Are identity/combiner valid across different splits?
7. **Is encounter order required?** Will `sorted`, `limit`, `skip`, `takeWhile`, or `forEachOrdered` add cost?
8. **Do you know actual pools/workers?** Separate common implementation details from Stream API guarantees.
9. **Which workloads share that resource?** Common pool, default CompletableFuture, other requests?
10. **If callbacks block, is there a dedicated I/O executor?** Does it have clear ownership, configuration, shutdown, and metrics?
11. **Does the executor have a bounded queue or admission control?** Fixed worker counts do not bound backlogs.
12. **Are connections and in-flight requests bounded?** Semaphores/rate limits/connection pools must align.
13. **Do steps have timeouts and deadlines?** Future timeouts do not stop underlying I/O automatically.
14. **Are there nested task waits?** Inspect the dependency graph to avoid thread starvation.
15. **Is there a failure/cancellation plan?** Exceptions, interruption, partial success, cleanup?
16. **Does I/O require idempotency or transactions?** Streams do not replace those mechanisms.
17. **Has it been measured end-to-end under mixed load?** Observe throughput and p95/p99, not single-call duration.
18. **What is the target Java version?** Do not confuse Java 21 virtual threads with Java 17 `parallelStream`.

## 35. Key Takeaways

**`parallelStream` executes data transformations/aggregations in parallel, fitting especially well for pure, splittable CPU-bound workloads with lawful combiners.** It is not an isolated per-call I/O executor, does not return a Future by default, and promises no thread-per-element allocation.

In typical JDK implementations, parallel streams use Fork/Join and generally share the **common pool** with other asynchronous work. If callbacks block on databases, HTTP, locks, or other tasks, workers cannot make progress while waiting; requests can impact each other. `managedBlock` is a specialized, limited mechanism—not a substitute for timeouts, backpressure, and resource management.

When handling I/O, prefer **async APIs where appropriate** or **dedicated executors with well-defined sizing, queues, in-flight caps, deadlines, and cancellation policies**. For parallel computation, keep callbacks **free of shared state**, respect encounter order and combination laws, and above all evaluate **correctness, latency, and system-wide throughput** rather than optimizing a lone pipeline in isolation.

That is how **FUNCTIONAL_PROGRAMMING** thinking applies to concurrency: place pure calculations inside an easily reasoned core, push side effects to coordinated boundaries, and select execution models by workload characteristics rather than concise syntax or the assumption that "parallel is always faster."
