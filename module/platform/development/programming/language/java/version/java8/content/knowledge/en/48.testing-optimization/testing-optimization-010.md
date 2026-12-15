# Choosing Simple, Clear Approaches Before Increasing Parallelism

Part of **Testing and Optimization**: this content focuses on identifying bottlenecks, choosing appropriate concurrency/parallelism levels, and verifying performance before adding complexity. The article prioritizes APIs actively supported in **current Java SE**; sample programs are Java 8-compatible, while virtual threads are introduced separately for Java 21+.

## 1. Principle: get it right and clear first, increase concurrency with evidence

When a piece of Java code runs slow, the first reflex is often spawning more threads, calling `parallelStream`, or splitting work into many tasks. However, **more threads do not automatically make a program faster**. They also add scheduling overhead, context switching, result coordination, synchronization, memory allocation, and error handling.

A simple, clear approach has very practical advantages:

- Easy to read, review, and modify when requirements change.
- Easy to test due to minimal shared state and fewer nondeterministic execution orders.
- Easy to debug and time individual steps.
- Lower coordination overhead for small workloads.
- Serves as a baseline for comparison when testing parallel alternatives.

**Practical rule:** start with a correct, simple sequential version; measure under realistic conditions; locate the bottleneck; parallelize only independent work likely to benefit; and re-measure both performance and operational complexity.

For example, a loop over 100 elements doing light math rarely needs 100 tasks. Creating, submitting, scheduling, and gathering 100 results can cost more than the computation itself.

**The goal is not to eliminate concurrency.** The goal is using a processing level suited to the workload type, resource limits, and application requirements.

## 2. Distinguishing concurrency, parallelism, and asynchronous execution

These three terms are related but not synonymous:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Concurrency** | Multiple tasks make progress over an overlapping time span; may interleave on one CPU | A server accepts many requests and switches to another while one waits on I/O |
| **Parallelism** | Multiple tasks genuinely execute simultaneously on separate processing units | Splitting CPU calculations into parts running across multiple cores |
| **Asynchronous** | The caller does not block synchronously at the call site; results/errors arrive later | Submitting a task with `CompletableFuture` and handling completion later |

An asynchronous program can use a single thread. A concurrent program can run on one core via interleaving. Parallelism requires hardware resources capable of simultaneous execution.

**Never use thread count as a performance metric.** You need to know whether the application is spending CPU, waiting on network, waiting on database, waiting on locks, or waiting in queues.

## 3. Build a verifiable sequential baseline

Before optimizing, write a version with deterministic results:

~~~java
long total = 0L;
for (int value : values) {
    total += calculate(value);
}
~~~

The baseline should clarify:

- Which inputs are accepted and which outputs are expected.
- Whether any processing order must be preserved.
- Whether there are side effects (database writes, message sends, file updates).
- How errors, nulls, timeouts, and empty inputs are handled.
- Which parts are business logic versus I/O or orchestration.

**Separate computation from side effects** whenever possible. For example, transform a record into a pure result first, then persist results to storage. Pure functions are easy to run sequentially, easy to test, and easy to distribute across workers.

Keep the baseline in the test suite to verify that every parallel variant produces identical results and upholds business invariants.

## 4. Measure before concluding where the program is slow

Do not time a single full run and guess which method is the bottleneck. Identify metrics suited to the system:

- **Latency:** time for one request or task to finish.
- **Throughput:** requests/tasks completed per unit of time.
- **Tail latency:** p95, p99, or p99.9, revealing abnormally slow requests.
- **CPU utilization:** is the CPU actually busy computing?
- **Allocation and GC:** are excessive object allocations or garbage collection taking significant time?
- **Lock contention:** are threads waiting on monitors/locks?
- **Queue depth and rejections:** are tasks waiting long in queues or being rejected?
- **I/O wait:** time spent waiting on databases, network, filesystems, or external services?

**Optimize the metric tied to your goal.** If the requirement is API p99 latency, a benchmark reporting only a method's average time is insufficient. If the requirement is batch total throughput, single-item latency alone is also insufficient.

Compare before and after using identical inputs, JVM settings, data, and load conditions. Record the JDK version, hardware, container limits, heap, and worker count so results are reproducible.

## 5. Locate the bottleneck before changing architecture

A slow application can suffer from very different root causes:

| Symptom | Possible cause | Investigation path |
| --- | --- | --- |
| One or a few cores constantly busy | Heavy CPU math, algorithms, or expensive loops | Profile hot methods, inspect algorithms and allocations |
| Low CPU yet slow requests | Waiting on I/O, locks, queues, or external services | Track per-dependency latency, thread states, and I/O |
| Queues growing continuously | Arrival rate exceeds processing rate | Backpressure, admission limits, verified capacity scaling |
| Frequent GC or long pauses | High allocation, long-lived objects, or heap pressure | JFR, allocation profiling, heap analysis |
| Many threads blocked/waiting | Contention or synchronous dependencies | Lock profiling, thread dumps, shrink critical sections |
| One huge task runs far longer than others | Unbalanced work division | Adjust partitioning, task sizes, and algorithms |

Increasing thread counts will not fix an algorithm with excessive complexity, a missing database index, network timeouts, lock contention, or an unbounded queue.

**Find the largest time sink first.** If a step accounts for only 2% of total time, doubling its speed barely improves overall runtime.

## 6. Amdahl's Law: the sequential fraction limits speedup

Suppose a fraction **s** of a program must run sequentially, while the rest can be split evenly across **p** processors. Ideal speedup is bounded by:

\[
Speedup(p) = \frac{1}{s + \frac{1-s}{p}}
\]

For instance, if 20% of execution time cannot be parallelized, even infinite processors yield at most a 5x speedup under the ideal model.

Real programs incur additional costs:

- Splitting inputs and creating tasks.
- Waiting for tasks to complete.
- Combining results.
- Synchronization and resource contention.
- Context switches and cache misses.
- Garbage collection from intermediate objects.

Hence real speedups are typically lower than the ideal bound. If a workload is too small, overhead can make the parallel version slower than the sequential one.

**Separate parallelizable parts from sequential parts.** For instance, many images can be processed independently while writing them into a single summary file may have to be serialized or routed through a dedicated writer.

## 7. Choose the approach by workload type

### CPU-bound

Work that primarily computes with minimal I/O wait: image encoding, compression, numeric calculations, in-memory parsing, or processing independent data chunks.

Suitable approach:

- Start with a loop or sequential Stream.
- If the workload is large enough, try a parallel stream or an executor with controlled parallelism.
- Split work into sufficiently large chunks to reduce overhead.
- Avoid spawning too many tiny tasks.
- Monitor CPU, allocation, locks, and result-merging time.

For CPU-bound work, starting worker counts usually align with usable CPUs, but must be measured under real machine/container limits and alongside other applications' load.

### I/O-bound

Work that waits on databases, HTTP, files, or other services:

- Many requests can wait on I/O simultaneously, so concurrency can raise throughput.
- Bound concurrent requests according to connection pools, quotas, rate limits, and dependency capacity.
- Use an executor with suitable worker/queue bounds, or virtual threads on Java 21+ for blocking I/O.
- Measure wait times and timeouts, not just CPU.

**Adding threads does not give a database more connections or raise an external API's quota.** If a downstream dependency is already saturated, raising concurrency only creates more queueing, timeouts, and retries.

### Mixed workload

If a task both computes and waits on I/O, identify both phases and bound each resource independently. Never pick a single thread count for every workload type without data.

## 8. When is a sequential loop a good choice?

Keep a sequential approach when:

- Data is small or each element processes very fast.
- Steps depend on previous results.
- Explicit side-effect ordering is required.
- Logic involves substantial shared state.
- External dependencies already have low concurrency limits.
- Performance already meets the SLA and the cost of change is unjustified.
- Coordination complexity adds more risk than benefit.

A clear loop is also usually easier to debug than deeply nested async callbacks. When bottlenecks arise, consider optimizing the algorithm, reducing allocations, batching I/O, or caching before adding parallelism.

**Do not optimize merely because you can.** An understandable implementation that is fast enough is usually a better foundation for future changes.

## 9. Sequential Streams: declarative expression without extra threads yet

Java Streams help describe data-processing pipelines:

~~~java
long total = values.stream()
        .filter(value -> value > 0)
        .mapToLong(this::calculate)
        .sum();
~~~

Streams are **sequential** by default. `filter`, `map`, and `sum` form a pipeline; a terminal operation like `sum` triggers processing.

Use Streams when they clarify data transformations. Use loops when heavy branching, state, `break`/`continue`, or side effects make a pipeline hard to read.

**Streams are not always faster than for-loops.** A Stream's main strength is expressing aggregate operations clearly; performance depends on source, pipeline, JIT, allocation, and workload.

## 10. Parallel streams: use when operations are independent and large enough

You can experiment with replacing:

~~~java
long total = values.stream()
        .mapToLong(this::calculate)
        .sum();
~~~

with:

~~~java
long total = values.parallelStream()
        .mapToLong(this::calculate)
        .sum();
~~~

Or:

~~~java
long total = values.stream()
        .parallel()
        .mapToLong(this::calculate)
        .sum();
~~~

Map/filter/reduce operations must be designed to produce valid results across multiple threads. Processing functions should be **stateless** and **non-interfering**: neither modifying the source while the pipeline reads it nor depending on state that mutates between calls.

**`parallelStream` is not a universal speed-up button for every collection.** Consider input size, per-element cost, `Spliterator` splitting quality, independence, combine/reduce cost, encounter-order requirements, and other tasks sharing the common pool.

A small list with light work can run slower under `parallelStream`.

## 11. Avoid side effects and shared mutable state in parallel streams

The snippet below can break when run in parallel:

~~~java
List<Integer> results = new ArrayList<Integer>();
values.parallelStream()
        .map(this::calculate)
        .forEach(value -> results.add(value));
~~~

**`ArrayList` is not safe for concurrent writes from multiple threads.** Wrapping the list in a synchronized collection can prevent some race conditions, yet the shared lock introduces contention and cancels parallel gains.

Prefer reduction/`collect`:

~~~java
List<Integer> results = values.parallelStream()
        .map(this::calculate)
        .collect(Collectors.toList());
~~~

For addition, use reduction:

~~~java
long total = values.parallelStream()
        .mapToLong(this::calculate)
        .sum();
~~~

Do not update shared counters inside `map`/`filter` via mutable variables. Avoid stateful predicates like "if this element has already been seen, change the result" when processing order is uncontrolled.

**Side effects in behavioral parameters can also be skipped** if the Stream implementation proves a stage cannot affect the terminal operation's result. Never rely on `map`/`peek` as a mandatory place to write logs or update a database.

## 12. Associativity and reduction correctness

Parallel reduction splits input into parts, computes partial results, and combines them. The combine operation needs suitable properties—especially **associativity** over the value domain.

Integer addition without overflow is associative:

\[
(a+b)+c = a+(b+c)
\]

Subtraction, however, is not associative:

\[
(a-b)-c \ne a-(b-c)
\]

Thus, never replace an order-dependent loop with a parallel `reduce` using an arbitrary combine operator.

**Overflow can also break mathematical expectations.** `long` addition in Java wraps around on overflow; if business logic requires an exact sum, check for overflow, use `BigInteger`, or bound inputs before parallelizing.

For mutable reduction, use a `Collector` obeying its contract. Do not write a concurrent collector merely to skip merging; verify whether the container is thread-safe, unordered, and has a semantically valid combiner.

## 13. Encounter order and side-effect ordering

Sources like `List` have an encounter order. Transformation outputs can still preserve that order even under parallel execution, yet **lambda execution order across individual elements is not guaranteed**.

- **`forEach`** makes no promise of encounter order.
- **`forEachOrdered`** preserves observed order of the terminal action, though it can diminish parallel speedups.
- **`findAny`** may return any element; **`findFirst`** must respect encounter order when the source is ordered.
- **`unordered()`** can let certain operations run more efficiently if business logic does not require ordering.

Never send emails, write ordered business logs, update sequence-dependent transactions, or mutate sequential state from a parallel stream lambda.

If side-effect order is required, compute pure results in parallel first, then process/commit results in the required order.

## 14. Common ForkJoinPool and parallel stream limits

Parallel stream operations in the JDK typically use **`ForkJoinPool.commonPool`**. This is a shared pool for fork/join tasks in the JVM; `CompletableFuture` async APIs without an explicit `Executor` often use it too.

Consequences:

- Unrelated parts of the app can contend for the same resources.
- Blocking I/O in workers can reduce capacity for other tasks.
- Load from one library can degrade pipelines in unrelated code.
- Hard to configure per-workload queues, admission, and lifecycles.

**`parallelStream` has no `Executor` parameter in the standard Stream API.** If you need control over pools, queues, rejection, or workload priority, consider submitting tasks to an `ExecutorService` or a dedicated measured orchestration mechanism.

Do not arbitrarily modify common pool system properties to "fix" one service. That is a JVM-wide setting that can affect other components.

## 15. ExecutorService: separating task description from execution

`ExecutorService` lets you submit a `Runnable` or `Callable` and receive a `Future`:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);
try {
    Future<Long> result = executor.submit(() -> calculateBatch());
    long value = result.get();
} finally {
    executor.shutdown();
}
~~~

This snippet requires importing `java.util.concurrent.*` and a defined `calculateBatch` method. **`Future.get()` waits for the result**; if the task fails, `get` throws `ExecutionException` whose cause holds the original error.

`ExecutorService` is useful when you need controllable worker counts, grouping multiple independent tasks, awaiting results via `Future`, managing shutdown/cancellation, and choosing queues, thread factories, and rejection policies at the `ThreadPoolExecutor` level.

**Never create a new pool per element.** Create executors aligned with component/service lifecycles, reuse them within their proper scope, and shut them down when the component stops.

## 16. Choosing pool sizes and queues by resource

For CPU-bound work, begin testing worker counts near usable CPUs. For I/O-bound work, more tasks can wait concurrently, but account for connection limits, file descriptors, remote quotas, and memory.

There is no single thread-count formula for all applications. Measure CPU allocated to the process/container, active/idle workers, queue depth, queue wait time, throughput, p95/p99 latency, rejections, and timeouts.

**`Executors.newFixedThreadPool(n)`** bounds worker count yet uses a shared unbounded queue. If producers submit faster than workers process, the queue can grow indefinitely and retain large object/request graphs in heap.

When backlog limits are needed, use **`ThreadPoolExecutor`** with a bounded queue and explicit rejection policy. Example:

~~~java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        4,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<Runnable>(200),
        new ThreadPoolExecutor.AbortPolicy());
~~~

When both pool and queue are full, `AbortPolicy` throws `RejectedExecutionException` so callers know the system is saturated. Callers can return an overload error, retry with backoff, or enforce admission control per application contract.

**`CallerRunsPolicy`** is a backpressure option because the submitting thread runs the task when the pool is saturated; it can also slow down request threads calling `submit`. Use it only when that behavior fits. Avoid `DiscardPolicy` if callers require confirmation that tasks were processed.

## 17. CompletableFuture: composing asynchronous steps

`CompletableFuture` represents a result that can complete in the future and lets you chain steps:

~~~java
CompletableFuture<String> result =
        CompletableFuture.supplyAsync(this::loadUser, ioExecutor)
                .thenApply(this::formatUser);
~~~

This snippet assumes `ioExecutor` and the referenced methods are defined.

Common operations:

| Method | Role |
| --- | --- |
| **`supplyAsync`** | Runs a `Supplier` and produces a result |
| **`runAsync`** | Runs a `Runnable` without a result |
| **`thenApply`** | Transforms the result when the previous stage completes |
| **`thenCompose`** | Chains another stage, avoiding nested futures |
| **`thenCombine`** | Combines two independent results |
| **`allOf`** | Waits for all `CompletableFuture`s to complete |
| **`exceptionally` / `handle`** | Handles results or errors |

**Do not use `CompletableFuture` just to replace a simple loop.** It fits better when there are multiple async steps or independent dependencies that can run concurrently.

Continuations without the `Async` suffix such as `thenApply` may run on the thread completing the prior stage or the thread calling completion. Async methods without an `Executor` typically use the common pool. When a workload needs its own pool, pass an explicit `Executor` to `supplyAsync`/`thenApplyAsync`.

## 18. Errors, cancellation, and timeouts need policies

Asynchrony makes error paths less obvious:

- **`Future.get()`** can throw `InterruptedException` or `ExecutionException`.
- **`CompletableFuture.join()`** typically wraps errors in `CompletionException`.
- **`cancel(true)`** on a `Future` requests interrupting a running task, though the task must cooperate by checking interrupts or calling interruptible APIs.
- `CompletableFuture.cancel` is not a guaranteed mechanism to stop background threads; it completes the future in a cancelled state.
- A caller-side timeout does not mean underlying database/HTTP work has stopped.
- When multiple stages depend on each other, define which errors fail the entire pipeline and which allow fallbacks.

Java 8 provides **`Future.get(timeout, unit)`** overloads to bound waiting time. APIs such as **`CompletableFuture.orTimeout`** were added after Java 8; use them only when the target runtime supports them.

**Never retry infinitely or immediately** when a dependency is overloaded. Retries need attempt limits, backoff, jitter, idempotency, and an overall time budget.

## 19. Blocking I/O in workers and virtual threads on Java 21+

In Java 8, blocking I/O is typically managed using an executor with bounded workers and queues, paired with timeouts, connection pools, and admission control.

Starting in **Java 21**, virtual threads are a modern option for many blocking I/O workloads. Example:

~~~java
try (ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Response> first = executor.submit(this::callServiceA);
    Future<Response> second = executor.submit(this::callServiceB);

    Response a = first.get();
    Response b = second.get();
}
~~~

This is a Java 21+ snippet requiring `callServiceA`/`callServiceB` and `Response`. The executor spawns a virtual thread per task; try-with-resources closes the executor and awaits completion of submitted tasks.

**Virtual threads do not make CPU computation faster** and should not be pooled like platform threads. They help run many tasks blocked on I/O at lower thread cost, yet they do not increase database connection counts or lift remote service limits.

Even with virtual threads, you must still bound real resources such as connection pools, request quotas, memory, open file handles, and CPU-intensive work. Java 8 lacks virtual threads; use an `ExecutorService` compatible with your target runtime.

## 20. Splitting tasks: large enough, independent, and balanced

When partitioning workloads manually:

- Each task must contain enough work so submit/scheduling overhead does not dominate runtime.
- Parts should have roughly balanced cost.
- Split inputs must avoid mutation while workers read them.
- Results need a valid combine strategy independent of completion order.
- Task count does not have to equal element count; a sensible chunk count usually suffices.
- Never spawn subtasks and block waiting on them inside the same small pool if worker starvation/deadlock can occur.

If one chunk takes many times longer than others, a single worker can become a straggler tail task holding up the whole pipeline. Try partitioning by element count, data size, or estimated cost, then measure timing skew across chunks.

**Task granularity is a trade-off:** too small incurs high overhead; too large hurts load balance and responsiveness/cancellation.

## 21. Complete example: identical results four ways

The following program runs on Java 8 and later. It compares sequential summation, parallel stream, an `ExecutorService` with four chunks, and `CompletableFuture` using the same executor.

The `work` function is deterministic and modifies no shared state. The program **does not print timings**, because runtime depends on hardware, JVM, background load, and environment. The goal of this example is verifying correctness and lifecycle management.

Save **`SimpleBeforeParallelDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class SimpleBeforeParallelDemo {
    private static final int ITEM_COUNT = 10000;
    private static final int PARTS = 4;
    private static final int ROUNDS = 100;

    private static long work(int seed) {
        long value = seed;
        for (int i = 0; i < ROUNDS; i++) {
            value = (value * 1664525L + 1013904223L) & 0x7fffffffL;
        }
        return value;
    }

    private static long sumRange(List<Integer> items, int from, int to) {
        long total = 0L;
        for (int i = from; i < to; i++) {
            total += work(items.get(i));
        }
        return total;
    }

    private static long sumSequential(List<Integer> items) {
        return sumRange(items, 0, items.size());
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        List<Integer> items = IntStream.rangeClosed(1, ITEM_COUNT)
                .boxed()
                .collect(Collectors.toList());

        long sequential = sumSequential(items);
        long parallelStream = items.parallelStream()
                .mapToLong(SimpleBeforeParallelDemo::work)
                .sum();

        ExecutorService executor = Executors.newFixedThreadPool(PARTS);
        boolean terminated = false;
        try {
            List<Future<Long>> submitted = new ArrayList<Future<Long>>();
            for (int part = 0; part < PARTS; part++) {
                final int from = part * items.size() / PARTS;
                final int to = (part + 1) * items.size() / PARTS;
                Callable<Long> task = () -> sumRange(items, from, to);
                submitted.add(executor.submit(task));
            }

            long executorResult = 0L;
            for (Future<Long> future : submitted) {
                executorResult += future.get();
            }

            List<CompletableFuture<Long>> stages =
                    new ArrayList<CompletableFuture<Long>>();
            for (int part = 0; part < PARTS; part++) {
                final int from = part * items.size() / PARTS;
                final int to = (part + 1) * items.size() / PARTS;
                stages.add(CompletableFuture.supplyAsync(
                        () -> sumRange(items, from, to), executor));
            }
            CompletableFuture<?>[] all =
                    stages.toArray(new CompletableFuture<?>[0]);
            CompletableFuture.allOf(all).join();

            long futureResult = 0L;
            for (CompletableFuture<Long> stage : stages) {
                futureResult += stage.join();
            }

            System.out.println("items: " + items.size());
            System.out.println("sequential result: " + sequential);
            System.out.println("parallel stream matches: " +
                    (parallelStream == sequential));
            System.out.println("fixed executor matches: " +
                    (executorResult == sequential));
            System.out.println("completable future matches: " +
                    (futureResult == sequential));
            System.out.println("submitted chunks: " + submitted.size());
            System.out.println("async stages: " + stages.size());
        } finally {
            executor.shutdown();
            try {
                terminated = executor.awaitTermination(10, TimeUnit.SECONDS);
                if (!terminated) {
                    executor.shutdownNow();
                    terminated = executor.awaitTermination(10, TimeUnit.SECONDS);
                }
            } catch (InterruptedException interrupted) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
                throw interrupted;
            }
        }
        System.out.println("executor terminated: " + terminated);
    }
}
~~~

Compile/run on JDK 17+:

~~~bash
javac --release 17 SimpleBeforeParallelDemo.java
java SimpleBeforeParallelDemo
~~~

You can verify the same source targeting Java 8 on a newer JDK:

~~~bash
javac -Xlint:-options --release 8 SimpleBeforeParallelDemo.java
java -cp . SimpleBeforeParallelDemo
~~~

Or use `javac`/`java` directly on JDK 8.

**Stdout verified on both Java 17 and Java 8 targets:**

~~~text
items: 10000
sequential result: 10738027989448
parallel stream matches: true
fixed executor matches: true
completable future matches: true
submitted chunks: 4
async stages: 4
executor terminated: true
~~~

**What the example proves:** all orchestration modes yield the exact same result for pure inputs and functions. It **does not prove parallel is faster**. Only benchmarking in an appropriate environment reveals cost/timing; a correctness check is not a benchmark.

## 22. Microbenchmarks and JMH

Timing a single Java loop with a stopwatch usually misleads due to JVM warmup/JIT compilation, dead-code elimination, inlining, escape analysis, allocation, GC, and background processes.

**JMH (Java Microbenchmark Harness)** is OpenJDK's tool for benchmarking JVM code. The JMH project recommends creating a standalone project via the Maven archetype, building an executable benchmark JAR, and running from the command line; merely adding `jmh-core` to an application or running casually inside an IDE is not enough for reliable benchmarks.

Create the project per JMH instructions:

~~~bash
mvn archetype:generate -DinteractiveMode=false -DarchetypeGroupId=org.openjdk.jmh -DarchetypeArtifactId=jmh-java-benchmark-archetype -DgroupId=org.sample -DartifactId=bench -Dversion=1.0
cd bench
mvn clean verify
java -jar target/benchmarks.jar
~~~

The example benchmark requires imports from **`org.openjdk.jmh.annotations`** and **`java.util.concurrent.TimeUnit`**:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.stream.IntStream;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 5)
@Fork(2)
public class SumBenchmark {
    @Param({"1000", "100000"})
    public int size;

    private int[] values;

    @Setup(Level.Trial)
    public void setup() {
        values = new int[size];
        for (int i = 0; i < size; i++) {
            values[i] = i + 1;
        }
    }

    private static long work(int value) {
        long result = value;
        for (int i = 0; i < 100; i++) {
            result = (result * 1664525L + 1013904223L)
                    & 0x7fffffffL;
        }
        return result;
    }

    @Benchmark
    public long sequential() {
        long total = 0L;
        for (int value : values) {
            total += work(value);
        }
        return total;
    }

    @Benchmark
    public long parallelStream() {
        return IntStream.range(0, values.length)
                .parallel()
                .mapToLong(index -> work(values[index]))
                .sum();
    }
}
~~~

This is a **benchmark class** requiring a JMH project/annotation processor, not a standalone Java file compiled with plain `javac`. Each method returns its result so the harness observes it; data is prepared in setup outside the timed region.

**Read results responsibly:**

- Warmup brings the JVM to a stable state before measuring.
- Measurement runs multiple iterations to observe variation.
- Forking runs in separate JVM processes to reduce JVM state carryover between benchmarks.
- Test multiple input sizes; one method may excel on large data yet lose on small data.
- Hold workload, environment, JDK, and settings constant when comparing.
- Never treat a single score as a production SLA.

JMH fits isolated method/algorithm measurement. Measuring full-service throughput and latency under concurrent load requires **load testing** with realistic request mixes, data, and dependencies.

## 23. Profiling with Java Flight Recorder and JDK Mission Control

When you know a service is slow without knowing which method, lock, or GC causes it, profile to inspect runtime behavior.

**Java Flight Recorder (JFR)** collects JVM and application events. **JDK Mission Control (JMC)** analyzes recordings, including hot methods, threads, locks, I/O, memory, and garbage collection.

On modern JDKs with JFR and `jcmd`/`jfr`, you can start a short recording:

~~~bash
jcmd <pid> JFR.start name=profile settings=profile duration=60s filename=profile.jfr
jfr summary profile.jfr
~~~

Open `profile.jfr` in JMC for analysis. The command targets a running process and requires appropriate attach permissions; replace **`<pid>`** with the real process ID. Depending on JDK distribution and container setup, attach permissions or tool paths may vary.

When inspecting recordings, focus on:

- **Hot methods:** which methods accumulate the most CPU samples?
- **Thread states:** are threads runnable, blocked, waiting, or waiting on I/O?
- **Locks:** is there monitor contention or long lock hold times?
- **Allocation/GC:** which objects allocate heavily, and what are GC pauses/heap growth like?
- **I/O:** are network/file/database wait times prominent?
- **CPU load:** is the JVM busy, or are other host processes starving CPU?

JFR carries overhead, though appropriate profiles are usable for diagnosing live systems. Choose templates and recording durations carefully; do not run heavy profiling indefinitely just to collect data.

## 24. Evaluating performance under production-like load

Microbenchmarks answer narrow questions about code snippets. They do not fully model many concurrent clients, queues/timeouts/retries, database connection pools, HTTP connection limits, serialization/logging, long-running heap/GC behavior, or burst traffic.

A good load test specifies:

1. Workload mix and incoming request rate.
2. Warm-up, measurement, and cool-down durations.
3. Client/concurrent request counts.
4. Input/data sizes and cache state.
5. Throughput, p95/p99, error-rate targets, and resource limits.
6. Ramp-up, steady load, ramp-down, and burst scenarios.
7. Saturation point: where do queues grow and rejections/timeouts begin?

**Do not just crank up clients until the system crashes.** Record the stable operating region, resource ceilings, and overload behavior.

Compare the sequential baseline and parallel version under identical workloads; verify business outputs, not just scores. If throughput rises while p99 latency, error rate, or CPU/memory cost worsens, the change may miss the real goal.

## 25. Common mistakes when increasing parallelism

1. **Parallelizing before measuring.** Risks optimizing something that is not the bottleneck.
2. **Assuming more threads are always faster.** Scheduling, context switches, and contention also cost resources.
3. **Using `parallelStream` on small lists.** Splitting/combining overhead can exceed the computation.
4. **Using parallel streams for uncontrolled blocking I/O.** Shared worker pools can degrade.
5. **Mutating shared `ArrayList`/`HashMap` from lambdas.** Causes data races or incorrect results.
6. **Using synchronized collections as a cure-all for shared state.** Shared locks can wipe out parallelism.
7. **Using side effects in `map`/`filter`/`peek`.** Behavior may be unpredictable or optimized away.
8. **Using non-associative reductions.** Results can vary under different combine groupings.
9. **Assuming `forEach` preserves order.** Parallel streams do not guarantee side-effect order.
10. **Using `forEachOrdered` everywhere.** Can add unnecessary synchronization/ordering cost.
11. **Spawning one task per tiny element.** High task overhead and bloated queues.
12. **Not managing executor lifecycles.** Threads outlive the component.
13. **Using fixed thread pools while forgetting unbounded queues.** Backlogs can consume heap.
14. **Using cached thread pools for unbounded load.** Thread counts can explode.
15. **Failing to define rejection/backpressure.** System accepts more work than it can process.
16. **Using the common pool for all workloads.** Unrelated tasks contend with each other.
17. **Calling `join`/`get` in nested dependencies on the same pool.** Can cause starvation or deadlock.
18. **Swallowing `Future`/`CompletableFuture` exceptions.** Task failures turn into missing or wrong results.
19. **Assuming caller timeout stops the underlying task.** Underlying I/O or work may keep running.
20. **Retrying immediately and infinitely.** Overloads struggling dependencies even further.
21. **Using virtual threads to speed up CPU-bound work.** Virtual threads primarily improve concurrency for blocking tasks.
22. **Benchmarking with a single `System.nanoTime`.** Warmup/JIT/GC and dead-code elimination skew conclusions.
23. **Comparing two versions under different inputs or environments.**
24. **Optimizing throughput while ignoring p99 and error rate.**
25. **Changing multiple factors simultaneously.** Hard to tell which change helped or regressed.
26. **Not keeping a baseline and correctness tests.** Code may get faster by returning wrong answers.
27. **Measuring only on a developer machine.** CPU quotas, containers, JDKs, and production loads can differ drastically.

## 26. Repeatable decision workflow

Follow this sequence:

1. **Write a clear sequential version.** Define inputs, outputs, invariants, and error handling.
2. **Run correctness tests.** Cover empty, boundary, error, and representative data.
3. **Measure the baseline.** Record latency, throughput, p95/p99, CPU, memory, GC, and I/O.
4. **Profile the bottleneck.** Use JFR/JMC or an appropriate profiler to find hot methods, locks, allocations, and I/O waits.
5. **Optimize sequentially first.** Reduce algorithmic complexity, queries, allocations, serialization, or dependency calls.
6. **Classify the workload.** CPU-bound, I/O-bound, or mixed.
7. **Pick the right primitive.** Sequential Stream/loop, parallel stream, `ExecutorService`, `CompletableFuture`, or virtual threads based on runtime and workload.
8. **Bound resources.** Workers, queues, connections, timeouts, retries, admission, and rejection.
9. **Test parallel correctness.** Verify ordering, races, cancellation, exceptions, and state.
10. **Re-benchmark/load test.** Use JMH for code paths, load tests for services.
11. **Compare holistically.** Inspect throughput, tail latency, error rate, CPU/memory, and operations.
12. **Keep the change only if measured gains justify the complexity.** Document configuration, test conditions, and applicability limits.

## 27. Pre-production checklist for parallel code

**Correctness:** are tasks independent or dependent? Is source data modified during processing? Is the reduction valid? Are results ordered as required?

**Thread safety:** is there shared mutable state, locking, or side effects? Are any non-thread-safe objects shared?

**Resources:** are worker counts, queue capacity, DB/HTTP connections, memory, and downstream quotas bounded?

**Orchestration:** does the executor have a clear owner/lifecycle? Are rejection policy, cancellation, timeouts, and shutdown defined?

**Errors:** are task exceptions propagated to callers? Are retries bounded and idempotent? Do timeouts stop or isolate underlying resources?

**Observability:** are queue depth, active workers, completed/rejected tasks, latency, and error metrics available? Can JFR profile it when needed?

**Performance:** do you have a baseline and repeatable benchmarks/load tests? Were p95/p99 and error rates measured, not just averages?

**Maintainability:** can others understand why this runs in parallel, how tasks split, and how results combine?

If you cannot justify the benefits and limits of parallelizing with data, keep the simple version and continue investigating the bottleneck.

## 28. Exercises and answers

**1.** How do concurrency and parallelism differ?  
**Answer:** Concurrency is multiple tasks making progress concurrently; parallelism is truly simultaneous execution on multiple processing units.

**2.** Does a small loop need `parallelStream`?  
**Answer:** Not by default; splitting/combining and coordination overhead can exceed the benefit.

**3.** Do Streams run sequentially or in parallel by default?  
**Answer:** Sequentially, unless `parallel` or `parallelStream` is called.

**4.** What properties should parallel stream lambdas have?  
**Answer:** Generally stateless and non-interfering; avoid shared mutable state and uncontrolled side effects.

**5.** Why not add to an `ArrayList` from parallel `forEach`?  
**Answer:** `ArrayList` does not support concurrent writes from multiple threads; use `collect`/appropriate reduction.

**6.** When can parallel reduction maintain stable results?  
**Answer:** When accumulator/combiner obey the contract, combine is associative over the data domain, and there are no invalid side effects.

**7.** Does `parallelStream` have a standard `Executor` parameter?  
**Answer:** No; when executor control is needed, use an explicit task-submission model.

**8.** Does `newFixedThreadPool(4)` have a bounded queue?  
**Answer:** No, that factory uses a shared unbounded queue; use `ThreadPoolExecutor` with a bounded queue when backlogs must be capped.

**9.** What does `CompletableFuture.supplyAsync` without an executor usually use?  
**Answer:** `ForkJoinPool.commonPool`.

**10.** How do `thenApply` and `thenApplyAsync` differ?  
**Answer:** `thenApply` may run on the thread completing the prior stage; `thenApplyAsync` dispatches asynchronously, defaulting to the common pool if no `Executor` is passed.

**11.** When `Future.get` fails, where is the underlying error?  
**Answer:** `ExecutionException.getCause()`.

**12.** Are virtual threads a solution to speed up CPU-bound work?  
**Answer:** No; they fit high-concurrency blocking I/O workloads.

**13.** Why does JMH have warmup and forks?  
**Answer:** To reduce skew from JIT/warmup and JVM state across measurements.

**14.** Does JMH replace load testing?  
**Answer:** No; JMH measures isolated code/benchmarks, whereas load tests measure services under concurrent traffic.

**15.** When should you keep the sequential version?  
**Answer:** When performance already meets requirements, data is small, logic is order-dependent, or parallel benefits have not been proven.

## 29. Current Java documentation

- **Java Stream package (Java SE 26):** sequential/parallel mode, stateless behavior, non-interference, side effects, ordering, and reduction: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html
- **ExecutorService (Java SE 26):** `submit`, `Future`, `shutdown`, lifecycle, and task management: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html
- **Executors (Java SE 26):** fixed/single/work-stealing/virtual-thread executors and factory behaviors: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Executors.html
- **ThreadPoolExecutor (Java SE 26):** core/max pool, work queues, bounded queues, and rejection policies: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html
- **CompletableFuture (Java SE 26):** completion stages, default executor, `supplyAsync`/`runAsync`, and error handling: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html
- **ForkJoinPool (Java SE 26):** work stealing, common pool, and parallelism: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinPool.html
- **Virtual Threads (Java SE 26):** blocking I/O model, CPU-bound limits, and using virtual-thread executors: https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html
- **OpenJDK JMH project:** guide to creating standalone Maven benchmarks, annotation processor, building, and running benchmarks: https://github.com/openjdk/jmh
- **Java SE 26 troubleshooting guide:** diagnosing performance with Flight Recorder, CPU, GC, synchronization, I/O, and code execution: https://docs.oracle.com/en/java/javase/26/troubleshoot/diagnostic-tools.html
- **JDK Mission Control User Guide:** analyzing flight recordings, method profiling, threads, locks, memory, and I/O: https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/jdk-mission-control.html

**Versions:** Loops, Streams, `ExecutorService`, `ForkJoinPool`, and `CompletableFuture` in the sample programs are Java 8-compatible. Virtual threads are an optional choice starting in Java 21+, not used in Java 8 examples. JMH is a separate benchmark dependency, not a built-in JDK API. JFR/JMC are introduced as diagnostic tools on modern JDKs; verify commands, attach permissions, and configuration for your deployment runtime.

**Conclusion:** start with a clear sequential implementation, measure the true bottleneck, and retain a baseline. When evidence shows independent work is large enough, choose the right primitive, bound resources, and verify both correctness and performance. Parallelization is an architectural decision with costs, not the default step after writing a loop.
