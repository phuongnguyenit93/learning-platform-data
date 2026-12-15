# Comparing Loops with Sequential and Parallel Streams in Java

> **Module:** Java 8 — **Testing and Optimization**. This lesson compares three ways to process the same dataset: **for loops**, **sequential Streams (`stream()`)**, and **parallel Streams (`parallelStream()` or `parallel()`)**. The focus is on preserving identical results and semantics before measuring performance; understanding pipeline costs, boxing, data splitting, result combining, ordering, and contention; choosing the approach suited to the real workload; and benchmarking properly with **JMH**. Stream APIs from Java 8 remain in use in current Java versions.

## 1. Why compare the three approaches?

The same requirement—filtering even numbers and summing a transformation—can be written in three styles:

~~~java
// 1. Loop
long sum = 0L;
for (int value : values) {
    if ((value & 1) == 0) {
        sum += score(value);
    }
}
~~~

~~~java
// 2. Sequential Stream
long sum = values.stream()
        .filter(value -> (value & 1) == 0)
        .mapToLong(MyClass::score)
        .sum();
~~~

~~~java
// 3. Parallel Stream
long sum = values.parallelStream()
        .filter(value -> (value & 1) == 0)
        .mapToLong(MyClass::score)
        .sum();
~~~

All three can be correct. However, they differ in expressiveness, control flow, runtime overhead, and CPU utilization:

- **Loop:** the program directly controls traversal order and updates local variables.
- **Sequential Stream:** describes a filter–map–reduce pipeline; elements are processed sequentially.
- **Parallel Stream:** the runtime splits the source into chunks, processes portions concurrently, and combines the results.

There is no universal rule that loops are always fastest, Streams always optimize better, or parallel streams are always faster. The outcome depends on data type, element count, per-element cost, source splittability, ordering requirements, CPU core count, and application load.

**The right optimization goal:** first ensure all three approaches perform the exact same work and return the right result under the same contract; only then measure performance under conditions representative of the target environment.

## 2. Distinguishing sequential and parallel Streams

### 2.1. A Stream is a processing pipeline, not a new collection

A Stream does not store elements like a `List` or `Set`. It conveys data from a source through operations:

~~~text
Source
  |
  v
Intermediate operations
  filter -> map -> distinct -> ...
  |
  v
Terminal operation
  sum / reduce / collect / count
  |
  v
Result
~~~

Intermediate operations such as **filter**, **map**, and **distinct** return a new Stream. They are typically lazy: the pipeline does not traverse data until a terminal operation is invoked. A terminal operation such as **sum**, **count**, **collect**, or **forEach** triggers execution.

Once a Stream has executed a terminal operation, it is considered consumed; to process the same source again, create a new Stream from that source. Do not reuse the same Stream instance across multiple measurements.

### 2.2. Sequential Stream

~~~java
long total = values.stream()
        .filter(value -> value > 0)
        .mapToLong(Integer::longValue)
        .sum();
~~~

**`Collection.stream()`** creates a sequential Stream. Elements are processed sequentially; the Stream does not automatically split work across multiple worker threads.

A sequential Stream still provides pipeline abstraction, laziness, primitive streams, and terminal operations. It is not synonymous with parallelism.

### 2.3. Parallel Stream

~~~java
long total = values.parallelStream()
        .filter(value -> value > 0)
        .mapToLong(Integer::longValue)
        .sum();
~~~

**`Collection.parallelStream()`** creates a Stream in parallel mode. Another way is:

~~~java
long total = values.stream()
        .parallel()
        .filter(value -> value > 0)
        .mapToLong(Integer::longValue)
        .sum();
~~~

**`BaseStream.parallel()`** switches the pipeline mode to parallel. **`sequential()`** can switch it back to sequential. The most recently set mode applies to the entire pipeline when the terminal operation runs; do not think of each stage as having its own independent pool or mode.

You can check the mode:

~~~java
boolean parallel = values.parallelStream().isParallel();
~~~

### 2.4. Parallel does not mean one thread per element

The runtime divides the source into smaller parts, schedules tasks, and distributes work. Many elements may be processed on the same worker thread; an element is not guaranteed to be bound to a fixed thread.

Do not write code assuming:

- Each element runs on a new thread.
- Elements are processed in input order.
- A lambda always runs on the same thread.
- `parallelStream()` always uses all CPU cores.
- The number of tasks always equals the element count or core count.

Those are not guarantees of the Stream API.

## 3. High-level comparison

| Criterion | for loop | Sequential Stream | Parallel Stream |
| --- | --- | --- | --- |
| Expressiveness | Imperative, step-by-step control | Declarative pipeline | Declarative pipeline with parallel execution |
| Traversal order | Directly controlled by code | Follows source/operation semantics | Can process concurrently; encounter order still depends on operation |
| Coordination cost | Usually low, no task splitting | Has pipeline machinery | Adds splitting, scheduling, merging |
| break/continue control | Direct | Uses short-circuit operations or different structures | Short-circuiting may require coordinating tasks |
| Shared mutable state | Can use simple local state | Can use local state in loops/pipelines | Must avoid races and contention |
| Multi-core utilization | Not automatic | No | Possible |
| Fit for independent CPU work | Yes | Yes | Potentially beneficial if workload is large enough |
| Fit for blocking I/O | Can be managed with an appropriate executor | Sequential, easy to control | Usually not the default choice |
| Clarity | Good for multi-branch logic | Good for data transformations | Good if pipeline is stateless and reduction is valid |
| Performance outcome | Depends on workload/JIT | Depends on workload/JIT | Also depends on splitting, scheduling, and contention |

### 3.1. When is a loop a good choice?

Loops are often appropriate when:

- Logic involves multiple branches, `break`, `continue`, `return`, or complex local state.
- You need to stop immediately on a special condition.
- You want explicit control over indices, buffers, or updating multiple variables.
- You are processing primitive arrays with simple operations.
- A Stream pipeline makes the code harder to read.
- Measurements show a loop performs better on a hot path.

Do not choose a loop solely out of a blanket belief that loops are always faster than Streams.

### 3.2. When is a sequential Stream suitable?

Sequential Streams are suitable when:

- The problem naturally fits filter–map–reduce.
- The pipeline is short, stateless, and readable.
- You want to leverage `Optional`, primitive streams, collectors, or short-circuit operations.
- Utilizing multiple CPU cores is unnecessary.
- The workload is small or parallel execution overhead is not worth the trade-off.

### 3.3. When is a Parallel Stream worth trying?

A Parallel Stream is worth trying when:

- There is enough data to offset splitting and combining overhead.
- Each element performs substantial CPU work.
- Work across elements is independent.
- The source splits into balanced chunks.
- The aggregation operation combines properly.
- There is no shared mutable state causing races or contention.
- The application has spare CPU capacity and shared execution resources are not overloaded.

Even when these conditions hold, you still must benchmark and verify against real workloads.

## 4. Keeping identical semantics when comparing

Performance comparisons are meaningless if the three approaches do different work.

Unfair example:

~~~java
// Loop only sums positive numbers.
long loopSum = 0L;
for (int value : values) {
    if (value > 0) {
        loopSum += value;
    }
}

// Stream sums all numbers.
long streamSum = values.stream()
        .mapToLong(Integer::longValue)
        .sum();
~~~

The two results cannot be compared because the filter conditions differ.

A fair comparison must unify:

1. Same source and same data.
2. Same filter condition.
3. Same per-element transformation.
4. Same numeric types and overflow policy.
5. Same handling of null/invalid values.
6. Same ordering requirements.
7. Same aggregation and observable output.

### 4.1. Using the same element-processing function

~~~java
private static long score(int value) {
    long result = value;
    for (int i = 0; i < 24; i++) {
        result = (result * 1664525L + 1013904223L)
                ^ (result >>> 13);
    }
    return result & 0xFFFFL;
}
~~~

This is a deterministic function that reads/writes no shared state and produces identical outputs for identical inputs. It serves purely as a CPU workload for the example, not as a cryptographic algorithm or secure hash function.

### 4.2. Loop over a List

~~~java
long sum = 0L;
for (Integer value : values) {
    if ((value & 1) == 0) {
        sum += score(value);
    }
}
~~~

### 4.3. Sequential Stream over the same List

~~~java
long sum = values.stream()
        .filter(value -> (value & 1) == 0)
        .mapToLong(MyClass::score)
        .sum();
~~~

### 4.4. Parallel Stream over the same List

~~~java
long sum = values.parallelStream()
        .filter(value -> (value & 1) == 0)
        .mapToLong(MyClass::score)
        .sum();
~~~

All three versions use the same `List<Integer>`, even-number filter, and `score`. Because the source is an `ArrayList`, splitting is generally more favorable than with poorly splitting sources.

### 4.5. Primitive arrays and boxing

If the actual data is `int[]`, use a primitive stream:

~~~java
long sum = Arrays.stream(numbers)
        .parallel()
        .filter(value -> (value & 1) == 0)
        .mapToLong(MyClass::score)
        .sum();
~~~

`IntStream` processes primitive `int` values, avoiding boxing each element into `Integer` as `Stream<Integer>` does. When benchmarking, do not compare a loop over `int[]` against a Stream over `List<Integer>` and conclude the difference comes solely from loop vs. Stream; the source types and boxing already differ.

## 5. How does Parallel Stream work?

### 5.1. Splitting via Spliterator

A Stream source provides a `Spliterator`, an abstraction capable of:

- Traversing elements one by one.
- Traversing remaining elements in bulk.
- Estimating the remaining element count.
- Splitting a portion of data into another `Spliterator` via `trySplit()`.
- Declaring characteristics such as `ORDERED`, `SIZED`, `SUBSIZED`, `IMMUTABLE`, or `CONCURRENT` when applicable.

Conceptual model:

~~~text
             Original source
                    |
                    v
                Spliterator
                    |
             trySplit / split
               /         \
              v           v
          Partition A  Partition B
             |             |
             v             v
           Worker        Worker
             |             |
             v             v
        Partial result  Partial result
               \         /
                \       /
                 combine
                    |
                    v
               Final result
~~~

The runtime can keep splitting each partition into smaller parts. After processing, partial results are combined to produce the final result.

### 5.2. Spliterator quality affects parallelizability

A good source for parallelization generally has:

- A known or well-estimated size.
- Balanced splits.
- Low `trySplit()` cost.
- Independent data segments without excessive copying.
- Accurate characteristics.

Arrays and certain collections can provide efficient splitting. Custom sources backed by an unknown-size iterator or a `Spliterator` that splits unevenly can leave one worker doing far more work than others.

If one partition takes too long, other workers may sit idle waiting on the last task. Splitting into more tasks does not automatically guarantee better performance; creating too many tasks also incurs overhead.

### 5.3. Fork/Join and work stealing

In OpenJDK/Oracle JDK, parallel streams are typically executed via the fork/join mechanism. `ForkJoinPool` uses work stealing: an idle worker can pull pending tasks from another worker's queue to balance load.

Parallel Streams typically share the common pool in this implementation. The common pool may also serve other `ForkJoinTask`s in the application. **This is an implementation behavior to understand for operations, not a guarantee that each Stream gets its own pool or each element gets its own thread.**

### 5.4. Parallelism does not equate to core count

Having many cores does not guarantee a pipeline can utilize all of them. Other factors include:

- Element count and per-element work size.
- Source splitting quality.
- Whether tasks are balanced.
- Combine cost.
- Memory bandwidth and cache behavior.
- Contention with other work.
- Runtime/JIT/GC and container configuration.

## 6. Overhead of the three approaches

### 6.1. Loops

Loops can be very direct:

~~~java
long sum = 0L;
for (int value : numbers) {
    sum += value;
}
~~~

No pipeline construction or task splitting is needed. Still, the compiler/JIT can optimize the loop; actual performance depends on the code, data types, branches, memory access, and runtime.

### 6.2. Sequential Streams

Sequential Streams add abstraction and pipeline traversal. However, the pipeline can be optimized, intermediate operations are lazy, and they can be fused into a single pass with minimal intermediate state.

Having multiple stages does not mean a new collection is created for every stage. `filter`/`map` typically do not materialize intermediate `List`s.

### 6.3. Parallel Streams

Parallel Streams incur additional costs:

- Creating/splitting tasks.
- Scheduling tasks.
- Worker coordination.
- Combining partial results.
- Buffering or preserving encounter order when required.
- Competing for CPU/cache/memory with other activities.

For small workloads or very cheap per-element operations, overhead can outweigh benefits. For sufficiently large, independent CPU-bound workloads, this cost can be offset by concurrent execution.

### 6.4. Boxing and unboxing

~~~java
List<Integer> values = ...;

long sum = values.stream()
        .mapToLong(Integer::longValue)
        .sum();
~~~

`List<Integer>` stores references to `Integer` objects. The pipeline may need to unbox them for arithmetic. If data is primitive, `IntStream`, `LongStream`, or `DoubleStream` avoids boxing within that part of the pipeline.

### 6.5. Memory allocation and garbage collection

CPU time is not the only thing that matters. Pipelines can allocate helper objects, lambda objects, buffers, or collector containers depending on the implementation and operations. Parallel processing can create multiple partial result containers before combining them.

Do not count allocations merely by counting `->` occurrences in source code. Measure allocation/GC on the target runtime and workload using an appropriate profiler or benchmark.

## 7. Which workloads fit Parallel Streams?

| Workload | Assessment | Reason |
| --- | --- | --- |
| Independent CPU work on large arrays | Worth trying | Easy to split data, sufficient work per element |
| Stateless filter/map/reduce | Worth trying | Partitions can be processed and then combined |
| Numeric aggregation with valid operator | Worth trying | Reduction has proper identity/combiner |
| Small array, very cheap operations | Usually not worthwhile | Splitting overhead can exceed the work |
| Large ArrayList, stable source | Worth trying | Favorable sizing and splitting |
| Unknown-size iterator source | Measure carefully | May split poorly |
| HTTP/database/file call per element | Usually not the default choice | Blocking can occupy common pool workers |
| Updating a shared variable or collection | Do not do directly | Races or contention |
| Requires side effects in exact order | Reconsider | Parallel execution does not guarantee lambda order |
| `sorted`, `distinct`, ordered `limit` | Measure carefully | Stateful/order constraints can require buffering/coordination |
| Competing for common pool | Measure under real load | Parallel stream can increase contention |
| Complex break/continue needs | Loop is usually clearer | Direct control flow is easier to understand |

### 7.1. CPU-bound vs. I/O-bound

**CPU-bound:** each element performs computation, image processing, data transformation, or independent checks. Parallel execution has an opportunity to leverage multiple cores.

**I/O-bound:** each element waits on network, database, files, or external services. Workers can block while waiting on I/O. Parallel Streams are not a general framework for orchestrating thousands of I/O tasks; choose a concurrency model and executor designed for blocking workloads, with concurrency limits, timeouts, and backpressure.

Do not convert a sequential loop calling a database into `parallelStream()` just to "speed it up". That can overload the connection pool, downstream services, and the common pool.

### 7.2. Data size is not the only factor

A million trivial additions might not be worth parallelizing. A smaller set where each element requires heavy CPU computation might benefit. Consider all of:

- `N` (element count).
- `C` (cost per element).
- `S` (split/schedule/combine cost).
- `P` (available parallelism).
- `M` (memory and cache behavior).

There is no fixed threshold `N` that works across all applications and machines.

## 8. Reductions need proper identity and associativity

### 8.1. Why is parallel sum straightforward to express?

~~~java
long sum = numbers.parallelStream()
        .mapToLong(Integer::longValue)
        .sum();
~~~

The runtime can compute partial sums and add them together. Addition is associative in Java integer arithmetic (`long` addition wraps modulo 64-bit on overflow), so partial sums can be combined without a single shared mutable variable.

However, overflow can still make the result invalid for the domain. If sums must not exceed `long` range, check bounds or use an appropriate numeric type.

### 8.2. reduce must use an associative operator

~~~java
int sum = numbers.parallelStream()
        .reduce(0, Integer::sum);
~~~

A reduction with a valid identity and combiner can be split across partitions. For addition, the identity is `0`.

The operator must satisfy associativity:

~~~text
(a op b) op c == a op (b op c)
~~~

If the operator is not associative, changing how elements are grouped can alter the result.

### 8.3. Unsuitable example: subtraction

~~~java
int result = numbers.parallelStream()
        .reduce(0, (left, right) -> left - right);
~~~

Subtraction is not associative. The result can depend on how data is split and grouped. Do not plug an arbitrary operation into `reduce` and assume parallel execution will always match a loop.

### 8.4. Floating-point can differ in the last bits

Floating-point numbers involve rounding. `double` addition is not associative in the exact mathematical sense; different groupings can produce differences in the last few bits.

If business logic requires comparing floating-point values, define an appropriate tolerance. If exact decimal results like money are required, choose `BigDecimal` with an explicit scale and rounding policy. Do not assume a parallel floating-point sum will always produce the exact same bit pattern as a sequential loop.

### 8.5. Collectors must obey their contract

~~~java
List<String> names = people.parallelStream()
        .map(Person::getName)
        .collect(Collectors.toList());
~~~

`collect` with a proper `Collector` is designed to support reduction. The runtime can create partial containers and merge them according to the `Collector` contract.

Do not replace it with an external shared `ArrayList` populated from multiple workers.

## 9. Avoid side effects and shared mutable state

### 9.1. Race bug when updating a shared variable

~~~java
long[] total = {0L};

numbers.parallelStream().forEach(value -> {
    total[0] += value;
});
~~~

This code is broken: multiple threads can read and write `total[0]` concurrently. Some additions can be lost.

### 9.2. Use reduction instead of a shared accumulator

~~~java
long total = numbers.parallelStream()
        .mapToLong(Integer::longValue)
        .sum();
~~~

This expresses the intent properly: the runtime manages partial results and combining.

### 9.3. Do not mutate the source collection during the pipeline

~~~java
// Do not modify the source collection while the stream is traversing it.
numbers.parallelStream()
        .filter(value -> {
            // numbers.remove(value); // Wrong: interference.
            return value > 0;
        })
        .count();
~~~

For ordinary sources like `ArrayList`, do not modify the collection while the pipeline is executing. Interference can cause exceptions, wrong results, or behavior violating the contract.

### 9.4. Do not use synchronized to fix every shared-state pipeline

You can lock a shared accumulator, but lock contention can wipe out the benefits of parallelism. It is better to use an appropriate reduction/collector so each partition has its own accumulator and merges results.

### 9.5. Lambdas should be stateless and non-interfering

A stateless lambda does not depend on state that changes between invocations. Non-interfering means it does not modify the source in a way that affects traversal.

These conditions help the pipeline produce consistent results and safely support parallel execution.

### 9.6. Do not use peek for business side effects

`peek` is primarily meant for observing/debugging in a pipeline. Intermediate operations are lazy; implementations may optimize away or elide certain stages if they do not affect the terminal result. Therefore, do not use `peek` to persist required data, send messages, or update business state.

## 10. Encounter order and the cost of preserving order

### 10.1. Ordered sources

Lists and arrays have encounter order. An order-preserving pipeline must return results matching that order when required by the operation.

However, in parallel execution, mappers/filters may run on different threads and at different times. **Result encounter order does not mean lambda invocation order.**

### 10.2. forEach vs. forEachOrdered

~~~java
numbers.parallelStream()
        .forEach(System.out::println);
~~~

`forEach` does not guarantee printing in encounter order in a parallel stream.

~~~java
numbers.parallelStream()
        .forEachOrdered(System.out::println);
~~~

`forEachOrdered` ensures the action executes in encounter order, though coordination to maintain order can reduce parallel speedups.

### 10.3. unordered only when order is not needed

~~~java
long count = numbers.parallelStream()
        .unordered()
        .distinct()
        .count();
~~~

`unordered()` allows dropping the encounter-order constraint if the problem semantics do not require ordering. This can help certain stateful/terminal operations run more efficiently.

Do not add `unordered()` merely because you saw it in an optimization example; if ordering is a business requirement, dropping order changes semantics.

### 10.4. Stateful operations

Operations such as `sorted()` and `distinct()` may require state/buffering. Ordered `limit()` may also need coordination to ensure taking the first elements in encounter order.

If a pipeline consists mostly of stateless `filter`/`map`, parallel execution is usually easier to split. If a pipeline has many stateful operations, measure memory, buffering, and combine time.

## 11. Data sources: ArrayList, LinkedList, arrays, and custom sources

### 11.1. Arrays and ArrayList

Arrays and `ArrayList` generally provide size information and relatively favorable splitting. They are reasonable sources for starting benchmarks of CPU-bound parallel operations.

### 11.2. LinkedList

Do not assume every collection splits as well as an array. A source that must walk many nodes to find partition boundaries or splits unevenly can diminish parallel benefits.

Inspect `spliterator()` and measure the actual source instead of choosing parallel mode based solely on element count.

### 11.3. Iterator-based / custom Streams

If creating a Stream from an `Iterator` via `Spliterators.spliteratorUnknownSize`, the runtime may lack size information and be limited to simple splits. Parallel performance can be poor.

If implementing a custom `Spliterator`, design `trySplit`, `estimateSize`, and characteristics carefully. Only declare `SIZED`, `SUBSIZED`, `ORDERED`, or `CONCURRENT` when semantics actually satisfy those properties.

### 11.4. Sources must remain stable during processing

A source modified concurrently creates interference risks. If the source is a concurrent collection and its `Spliterator` reports `CONCURRENT`, its semantics differ from an ordinary `ArrayList`. Do not assume every collection permits concurrent mutation.

## 12. Common ForkJoinPool and contention

### 12.1. The common pool is a shared resource

In OpenJDK, parallel streams typically rely on the Fork/Join common pool. This pool may be shared with other `ForkJoinTask`s in the same JVM.

If an application has multiple components running parallel tasks simultaneously, they can contend for:

- CPU cores.
- Worker threads.
- Queue/task scheduling.
- Memory bandwidth and caches.
- Downstream resources if tasks have side effects/I/O.

### 12.2. Blocking I/O can starve workers

Fork/Join is designed for tasks that can split and join. If workers block for long periods on HTTP, database, or file I/O, the pool may run out of available workers for other CPU tasks.

`ForkJoinPool` documentation warns that maintaining sufficient parallelism is not guaranteed when tasks block on unmanaged I/O or synchronization.

### 12.3. Do not tweak the common pool as a first resort

The common pool has system properties configuring parallelism and thread factories on supported runtimes. Changing them affects other work using the common pool, so evaluate application-wide impact.

If a workload needs concurrency isolation, deadlines, cancellation, or blocking I/O, use an executor/concurrency model built for that need rather than using parallel streams as a general thread pool.

### 12.4. Nested parallelism can become unpredictable

If a parallel stream invokes another parallel stream inside each element, multiple layers of task decomposition can contend for the same resources. Do not assume nested parallel streams multiply cores or increase throughput.

Measure the entire workload and prefer a single clear level of work decomposition.

## 13. Benchmarking properly: why not just use System.nanoTime?

A simple measurement:

~~~java
long start = System.nanoTime();
long result = calculate();
long elapsed = System.nanoTime() - start;
~~~

can be useful for measuring the latency of a controlled application segment, but it is **insufficient to draw microbenchmark conclusions comparing loops vs. Streams** from a single run.

The JVM is an adaptive optimizing runtime. Factors affecting measurements include:

- Class loading and JIT compilation.
- Warmup and code profiles.
- Dead-code elimination.
- Constant folding.
- Garbage collection.
- CPU frequency/power state.
- Thread scheduling and background load.
- Input size, data distribution, and cache state.
- Runtime version and JVM flags.

### 13.1. Use JMH for JVM microbenchmarks

JMH (Java Microbenchmark Harness) is OpenJDK's tool for building and running JVM benchmarks. It provides warmup, measurement, forks, and result handling to mitigate common measurement pitfalls.

JMH does not automatically make a methodologically flawed benchmark valid; the author must still ensure fair workloads and consumed results.

### 13.2. Keep input preparation outside the timed region

If the production application receives a pre-existing array, the benchmark should not recreate the array on every invocation if the goal is to measure traversal. Use `@Setup(Level.Trial)` to prepare data before the benchmark.

If data creation cost is part of the real code path, create a separate benchmark that includes that step. Do not mix two questions into one measurement.

### 13.3. Keep the computation identical

Each benchmark method must:

- Use the same input.
- Use the same filter condition.
- Use the same calculation function.
- Use the same result type.
- Use the same overflow/rounding semantics.
- Avoid adding logging or I/O.
- Avoid creating extra work outside what is meant to be measured.

### 13.4. Warmup, measurement, and forks

- **Warmup:** gives the JVM time to run and optimize code before measuring.
- **Measurement:** collects measurements after warmup.
- **Fork:** runs benchmarks in separate JVM processes to reduce state carryover from other benchmarks.
- **Threads:** sets the number of concurrent callers; a single-caller benchmark differs from multi-request load.

### 13.5. Do not discard the computed result

If a benchmark ignores the result, the JIT may eliminate computation that produces no observable effect. Returning the result from a benchmark method is usually enough for JMH to consume it. If a benchmark method must return `void` or produces multiple results, use `Blackhole` as documented by JMH.

### 13.6. Measure multiple dimensions

Beyond average time, consider:

- Throughput.
- Latency distribution.
- Allocation rate.
- GC activity.
- CPU utilization.
- Contention.
- Memory footprint.
- Impact on other requests.

A faster variant in a microbenchmark does not necessarily make the entire application faster if it overloads the common pool or downstream services.

## 14. JMH example: comparing loop, sequential Stream, and parallel Stream

This is a standalone benchmark requiring JMH dependencies and its annotation processor. It is not a standalone JDK-only Java file.

Create a project using the official JMH Maven archetype:

~~~bash
mvn archetype:generate \
  -DinteractiveMode=false \
  -DarchetypeGroupId=org.openjdk.jmh \
  -DarchetypeArtifactId=jmh-java-benchmark-archetype \
  -DgroupId=example \
  -DartifactId=loop-stream-bench \
  -Dversion=1.0
~~~

Add **`LoopVsStreamBenchmark.java`** to the generated project's source folder:

~~~java
import java.util.Arrays;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Threads;
import org.openjdk.jmh.annotations.Warmup;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 3, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(2)
@Threads(1)
public class LoopVsStreamBenchmark {
    @State(Scope.Thread)
    public static class Input {
        @Param({"1000", "100000", "1000000"})
        public int size;

        int[] values;

        @Setup(Level.Trial)
        public void setup() {
            values = new int[size];
            for (int i = 0; i < size; i++) {
                values[i] = i - size / 2;
            }
        }
    }

    private static long score(int value) {
        long result = value;
        for (int i = 0; i < 24; i++) {
            result = (result * 1664525L + 1013904223L)
                    ^ (result >>> 13);
        }
        return result & 0xFFFFL;
    }

    @Benchmark
    public long forLoop(Input input) {
        long sum = 0L;
        for (int value : input.values) {
            if ((value & 1) == 0) {
                sum += score(value);
            }
        }
        return sum;
    }

    @Benchmark
    public long sequentialStream(Input input) {
        return Arrays.stream(input.values)
                .filter(value -> (value & 1) == 0)
                .mapToLong(LoopVsStreamBenchmark::score)
                .sum();
    }

    @Benchmark
    public long parallelStream(Input input) {
        return Arrays.stream(input.values)
                .parallel()
                .filter(value -> (value & 1) == 0)
                .mapToLong(LoopVsStreamBenchmark::score)
                .sum();
    }
}
~~~

In this benchmark:

- All three methods use the same `int[]` and the same `score`.
- Data is generated in `@Setup(Level.Trial)`, outside the timed region.
- `@Param` allows measuring multiple data sizes.
- `@Threads(1)` starts with a single benchmark caller scenario; the parallel stream can still split work internally.
- Methods return `long` so results are observed by the harness.
- The workload is intentionally CPU-bound, not an example for network/database I/O.

Build and run:

~~~bash
mvn clean verify
java -jar target/benchmarks.jar
~~~

This is the command to run the JMH benchmark. There is no single fixed timing stdout across all machines; JMH reports results based on CPU, JVM, runtime flags, input size, and execution environment.

### 14.1. Why not declare a single winning number in the article?

A machine with few cores, a machine with many cores, or a CPU-throttled container can yield different results. Changing JDK, GC, heap, data size, or concurrent requests can also change the ranking.

Record benchmark results together with metadata: CPU, core count/CPU quota, OS, JDK vendor/version, JVM flags, JMH version, input size, benchmark mode, and thread count.

### 14.2. Comparing under concurrent load

A `@Threads(1)` benchmark answers: "How does each option perform for one caller when the parallel stream is allowed to use parallel workers?"

It does not fully answer: "What happens under 100 concurrent requests in production?" To answer the second question, run benchmarks/load tests at matching concurrency and monitor the common pool, CPU, latency, queueing, and downstream services.

### 14.3. Do not make architectural decisions from a single microbenchmark

JMH is well-suited for isolating hot paths. Load testing and production profiling evaluate the overall system. Use both when optimizing a critical service.

## 15. Interpreting benchmark results

### 15.1. Lower average time

In `Mode.AverageTime`, the score typically represents the average time per invocation in the chosen unit. Lower values mean faster in that benchmark.

### 15.2. Higher throughput

In `Mode.Throughput`, the score represents operations per unit of time. Higher values mean more operations in that benchmark.

Do not compare scores directly if modes or units differ.

### 15.3. Error and confidence intervals matter

If the difference between two options is smaller than measurement variance, do not conclude one is definitively faster. Run enough forks/iterations and repeat under stable conditions.

### 15.4. Inspect results by input size

One option might lose at 1,000 elements yet win at 1,000,000 elements. Read results per `@Param` rather than taking one size and generalizing to all sizes.

### 15.5. Watch allocation and GC

Parallel Streams can raise throughput while also increasing allocation or memory pressure in some pipelines. If higher GC worsens p99 latency, an average-time improvement might not fit production.

## 16. Common mistakes and fixes

### Mistake 1 — Assuming parallelStream is always faster than stream

Parallel execution has split/schedule/combine overhead. **Fix:** measure on real inputs and workloads.

### Mistake 2 — Assuming loops are always faster than Streams

JIT can optimize both loops and pipelines; results depend on workload. **Fix:** compare identical semantics with a benchmark.

### Mistake 3 — Comparing the three approaches on three different datasets

The comparison is no longer apples-to-apples. **Fix:** use the same source/input and calculation.

### Mistake 4 — Including data generation time in only one option

Adds cost outside what is meant to be measured. **Fix:** prepare inputs outside the timed region or benchmark end-to-end separately.

### Mistake 5 — Drawing conclusions from a single System.nanoTime run

JIT/warmup/GC/scheduler effects can dominate. **Fix:** use JMH for microbenchmarks.

### Mistake 6 — Not consuming the benchmark result

JIT can eliminate computation with no observable effect. **Fix:** return the result or use `Blackhole`.

### Mistake 7 — Putting System.out.println inside the benchmark loop

Console I/O swamps the cost being measured. **Fix:** remove logging from timed methods.

### Mistake 8 — Using inputs that are too small

Split/schedule cost exceeds the work. **Fix:** measure multiple sizes.

### Mistake 9 — Measuring only huge inputs

Can miss typical small/medium production workloads. **Fix:** use a size distribution close to production.

### Mistake 10 — Comparing List<Integer> against int[]

Boxing/unboxing and data layouts differ. **Fix:** use the same source type or benchmark both representations separately.

### Mistake 11 — Using LinkedList and concluding all parallel Streams are slow

Source splitting differs. **Fix:** evaluate the `Spliterator` and actual source.

### Mistake 12 — Creating a shared accumulator in parallel forEach

Causes data races or lost updates. **Fix:** use `sum`, `reduce`, or an appropriate `Collector`.

### Mistake 13 — Synchronizing every update and expecting speedups

Lock contention can cancel out parallelism. **Fix:** use reduction/partition-local accumulation.

### Mistake 14 — Using stateful lambdas in map/filter

Results can depend on scheduling and execution order. **Fix:** keep behavioral parameters stateless.

### Mistake 15 — Mutating the source collection while a Stream runs

Can cause exceptions or incorrect results. **Fix:** do not interfere with the source during traversal.

### Mistake 16 — Thinking parallel mappers run in encounter order

Lambda execution order is not guaranteed. **Fix:** rely on result encounter order only where guaranteed by the API operation.

### Mistake 17 — Using forEach to print parallel results in order

`forEach` does not guarantee encounter order. **Fix:** use `forEachOrdered` if order is mandatory, and measure ordering overhead.

### Mistake 18 — Calling unordered when the business needs order

Results may change semantics. **Fix:** drop order only when there is no ordering requirement.

### Mistake 19 — Forgetting the cost of sorted/distinct/limit

Stateful/order-sensitive operations may require more buffering and coordination. **Fix:** benchmark the full pipeline.

### Mistake 20 — Using a non-associative operator in reduce

Results depend on grouping. **Fix:** choose an appropriate identity, accumulator, and combiner.

### Mistake 21 — Assuming double sum always matches a loop bit-for-bit

Floating-point rounding depends on addition order. **Fix:** define a tolerance/reproducibility policy.

### Mistake 22 — Using parallel streams for blocking I/O

Workers can be held waiting on I/O, affecting the common pool. **Fix:** choose an executor/concurrency model built for blocking tasks.

### Mistake 23 — Thinking each parallel stream has its own pool

In OpenJDK, the common pool is typically used. **Fix:** evaluate JVM-wide contention and do not rely on a private pool.

### Mistake 24 — Creating unmeasured nested parallel streams

Layers of parallel tasks can contend with one another. **Fix:** design a single clear level of work decomposition.

### Mistake 25 — Looking only at average time

Tail latency, allocation, GC, and throughput can degrade. **Fix:** track metrics aligned with your SLA.

### Mistake 26 — Choosing parallel solely because the server has many cores

CPU quota, memory bandwidth, contention, and workload can limit gains. **Fix:** benchmark in the deployment environment.

### Mistake 27 — Benchmarking on a different JDK than production

JIT, GC, and library implementations can differ. **Fix:** use the same runtime or validate on the target runtime.

### Mistake 28 — Tuning the JVM-wide common pool to fix one benchmark

Can impact other components. **Fix:** profile and assess the whole application before changing global settings.

### Mistake 29 — Treating parallel streams as a replacement for a managed task executor

Streams are suited for aggregate data processing; they do not provide full queues, per-task timeouts, retries, cancellation, and service-level isolation. **Fix:** use an appropriate concurrency API when task orchestration is needed.

### Mistake 30 — Optimizing before knowing the bottleneck

The real hot path might be I/O, database, locks, or serialization. **Fix:** profile the application, find the bottleneck, then benchmark the relevant code.

## 17. Checklist before choosing loop, sequential, or parallel

| Question | What to verify |
| --- | --- |
| Do all three options do the same work? | Same input, filter, mapping, reduction |
| Are the data types the same? | Primitive array/List and boxing made explicit |
| Is the result correct? | Unit tests/correctness checks before benchmarking |
| Are there side effects in lambdas? | Remove or manage explicitly |
| Is there shared mutable state? | Use appropriate reduction/collector |
| Is the operation associative? | Valid identity/accumulator/combiner |
| Is encounter order required? | `forEachOrdered`/order constraints when needed |
| Does the source split well? | `Spliterator` size and characteristics |
| Is the workload CPU-bound or I/O-bound? | Choose the matching execution model |
| Is data large enough and work heavy enough? | Measure multiple input sizes |
| Is there common pool contention? | Check other workloads in the JVM |
| Is there memory/GC pressure? | Measure allocation and GC |
| Are there JMH warmups/forks? | Proper benchmark methodology |
| Is input setup inside the timed region? | Separate or benchmark independently |
| Is the result consumed? | Return value/`Blackhole` |
| Was production-like concurrency tested? | Load test with realistic caller counts |
| Were the same JDK/CPU flags used? | Record environment metadata |
| Does the difference exceed measurement noise? | Check error/variance |
| Is the faster option maintainable? | Balance performance and readability |

## 18. Standalone Java 8 program: three ways producing the same result

The program **`LoopVsStreamDemo.java`** below uses the same `ArrayList<Integer>`, the same even-number filter, and the same `score` computation across all three approaches:

1. For-each loop.
2. Sequential Stream.
3. Parallel Stream.

It verifies all three results are equal and prints deterministic output. The program **does not measure time**, so do not use this output to claim which approach is faster.

~~~java
import java.util.ArrayList;
import java.util.List;

public final class LoopVsStreamDemo {
    private static long score(int value) {
        long result = value;
        for (int i = 0; i < 24; i++) {
            result = (result * 1664525L + 1013904223L)
                    ^ (result >>> 13);
        }
        return result & 0xFFFFL;
    }

    private static long loopSum(List<Integer> values) {
        long sum = 0L;
        for (Integer value : values) {
            if ((value & 1) == 0) {
                sum += score(value);
            }
        }
        return sum;
    }

    private static long sequentialStreamSum(List<Integer> values) {
        return values.stream()
                .filter(value -> (value & 1) == 0)
                .mapToLong(LoopVsStreamDemo::score)
                .sum();
    }

    private static long parallelStreamSum(List<Integer> values) {
        return values.parallelStream()
                .filter(value -> (value & 1) == 0)
                .mapToLong(LoopVsStreamDemo::score)
                .sum();
    }

    public static void main(String[] args) {
        List<Integer> values = new ArrayList<Integer>(10000);
        for (int i = 0; i < 10000; i++) {
            values.add(i - 5000);
        }

        long loop = loopSum(values);
        long sequential = sequentialStreamSum(values);
        long parallel = parallelStreamSum(values);

        if (loop != sequential || loop != parallel) {
            throw new AssertionError("Results differ");
        }

        long evenCount = values.stream()
                .filter(value -> (value & 1) == 0)
                .count();

        System.out.println("input count = " + values.size());
        System.out.println("even count = " + evenCount);
        System.out.println("for-loop sum = " + loop);
        System.out.println("sequential stream sum = " + sequential);
        System.out.println("parallel stream sum = " + parallel);
        System.out.println("all results equal = true");
    }
}
~~~

Compile with a newer JDK supporting the Java 8 target:

~~~bash
javac --release 8 LoopVsStreamDemo.java
java LoopVsStreamDemo
~~~

Directly on JDK 8:

~~~bash
javac LoopVsStreamDemo.java
java LoopVsStreamDemo
~~~

**Compiled and run-verified stdout:**

~~~text
input count = 10000
even count = 5000
for-loop sum = 162296697
sequential stream sum = 162296697
parallel stream sum = 162296697
all results equal = true
~~~

### 18.1. Why are all three results equal?

- Same List of 10,000 numbers.
- Filter condition is even numbers in all three approaches.
- Identical `score` function.
- Sum uses `long`.
- Reduction is associative addition.
- No shared mutable accumulator in the parallel pipeline.

### 18.2. Why does the program not print timing?

A single run on one machine does not represent real-workload performance. To compare speed, use JMH with multiple input sizes, warmups, measurements, forks, and identical environments.

### 18.3. What if switching to int[]?

You can switch the source to a primitive array and use `Arrays.stream(values)`/`IntStream`. That is a different benchmark representation, so compare it separately from `List` to clearly see the effects of boxing and data layout.

## 19. Self-check Q&A

**Question 1.** What is the main difference between a for loop, a sequential Stream, and a parallel Stream?

**Answer:** A loop directly controls traversal; a sequential Stream uses a sequential pipeline; a parallel Stream lets the runtime split and process data chunks concurrently and then combine them.

**Question 2.** Does `Collection.stream()` run in parallel automatically?

**Answer:** No. It creates a sequential Stream; for parallel execution, use `parallelStream()` or `parallel()`.

**Question 3.** Does a Parallel Stream create one thread per element?

**Answer:** No. The runtime splits the source into tasks/partitions and distributes them across worker threads.

**Question 4.** Why does a parallel stream have overhead?

**Answer:** Splitting, scheduling, coordination, buffering, and combining partial results.

**Question 5.** Which workloads are usually worth trying in parallel?

**Answer:** CPU-bound, sufficiently large, independent elements, well-splitting source, and a valid associative reduction.

**Question 6.** Should an I/O-bound workload be switched directly to `parallelStream`?

**Answer:** Not by default. Blocking can occupy workers/the common pool; choose an executor/concurrency model built for I/O.

**Question 7.** What is the role of `Spliterator`?

**Answer:** Provides traversal and the ability to split a source into chunks for parallel processing.

**Question 8.** Why are good source size/splitting important?

**Answer:** The runtime can create balanced partitions at lower cost.

**Question 9.** Does `parallelStream().forEach(...)` preserve `List` order?

**Answer:** Encounter order is not guaranteed. Use `forEachOrdered` if ordering is mandatory.

**Question 10.** Why can `forEachOrdered` slow down a parallel pipeline?

**Answer:** It must coordinate to execute the action in encounter order.

**Question 11.** Should `unordered()` be added to every parallel stream?

**Answer:** No. Use it only when the problem does not need encounter order.

**Question 12.** Why does `reduce` need an associative operation?

**Answer:** The runtime can group elements and combine partial results in various ways; non-associative operations can yield different results.

**Question 13.** Should a shared `long[]` be updated inside parallel `forEach`?

**Answer:** No. That causes races/lost updates. Use a primitive reduction or appropriate `Collector`.

**Question 14.** What is the benefit of an effectively stateless lambda?

**Answer:** Each element can be processed independently, avoiding races and scheduling-dependent results.

**Question 15.** Why do `ArrayList<Integer>` and `int[]` yield different benchmarks?

**Answer:** `List` uses `Integer` references/boxing; `int[]` uses contiguous primitive data, and `IntStream` can avoid boxing.

**Question 16.** Does a parallel `double` sum always match a sequential loop bit-for-bit?

**Answer:** It is not guaranteed because floating-point rounding and addition grouping order can differ.

**Question 17.** How can `sorted()` and `distinct()` affect parallel performance?

**Answer:** They are stateful operations that may require buffering or cross-partition coordination.

**Question 18.** Why avoid `peek` for required side effects?

**Answer:** Intermediate operations are lazy and implementations may elide stages if they do not affect the terminal result.

**Question 19.** Is the common `ForkJoinPool` a dedicated pool per stream?

**Answer:** No. In OpenJDK, parallel streams typically use the shared common pool; this is an implementation detail to account for in operations.

**Question 20.** What problem does JMH solve?

**Answer:** Provides a harness with warmup, measurement, forks, and more controlled JVM benchmarking mechanisms.

**Question 21.** Why must benchmark results be returned or consumed?

**Answer:** So computation has an observable outcome, reducing the risk of the JIT eliminating unused work.

**Question 22.** Should inputs be created inside every benchmark invocation?

**Answer:** Only if the goal is to measure input creation cost too; if measuring traversal, prepare inputs in setup outside the timed region.

**Question 23.** Does a single-threaded benchmark represent a service handling 100 concurrent requests?

**Answer:** No. Benchmarks/load tests with production-like concurrency and contention are needed.

**Question 24.** If a parallel stream is faster in a small benchmark, should the whole application be converted?

**Answer:** No. Assess the workload, bottlenecks, common pool usage, and system-wide latency/throughput first.

## 20. Summary

- **Loops, sequential Streams, and parallel Streams are three different ways to express and execute the same problem.** Before measuring, ensure identical inputs, filters, transforms, reductions, and semantics.
- **Sequential Streams** fit readable declarative pipelines that do not need parallelism. **Loops** fit complex control flow and explicit local state.
- **Parallel Streams** can speed up sufficiently large, independent CPU-bound workloads with well-splitting `Spliterator` sources; they incur extra split, schedule, and combine overhead.
- Parallel execution does not guarantee lambda invocation order, does not spawn a thread per element, and does not automatically make shared mutable state safe.
- Reductions must have a valid identity/combiner and an associative operator. Floating-point results can differ in the last bits under different addition groupings.
- Data source, boxing, ordering, stateful operations, common pool contention, memory, and GC can all change benchmark outcomes.
- **JMH** is the appropriate tool for JVM microbenchmarks; it needs warmup, measurement, forks, representative inputs, and consumed results. Load tests remain necessary to evaluate multi-request applications.
- There is no universal element-count threshold or speedup percentage across all machines. Choose the execution style through correctness tests, benchmarks, and profiling on the deployment environment.
- The Java 8 demo program compiled and ran; all three approaches produced the same sum **162296697** over 10,000 elements.

### Official reference documentation

- [Java SE 8 — Stream package summary](https://docs.oracle.com/javase/8/docs/api/java/util/stream/package-summary.html)
- [Java SE 8 — Stream API](https://docs.oracle.com/javase/8/docs/api/java/util/stream/Stream.html)
- [Java SE 8 — BaseStream](https://docs.oracle.com/javase/8/docs/api/java/util/stream/BaseStream.html)
- [Java SE 8 — Spliterator](https://docs.oracle.com/javase/8/docs/api/java/util/Spliterator.html)
- [Java SE 8 — ForkJoinPool](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ForkJoinPool.html)
- [Java SE 26 — Stream package summary and parallelism contract](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html)
- [Java SE 26 — ForkJoinPool](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinPool.html)
- [Dev.java — Parallelizing Streams](https://dev.java/learn/parallelizing-streams/)
- [OpenJDK — Java Microbenchmark Harness (JMH)](https://openjdk.org/projects/code-tools/jmh)
- [OpenJDK JMH — README and recommended Maven workflow](https://github.com/openjdk/jmh)
