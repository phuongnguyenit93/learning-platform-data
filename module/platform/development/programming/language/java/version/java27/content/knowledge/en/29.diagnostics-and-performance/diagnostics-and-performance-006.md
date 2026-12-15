# Designing Benchmarks with JMH and Avoiding Flawed Measurements in Java 27

A **benchmark** is a controlled experiment to measure the performance characteristics of an operation or system. For applications running on the JVM, a seemingly simple measurement can be skewed because the JIT compiler optimizes away the work, inputs are overly predictable, warm-up is missing, or because of garbage collection, thread contention, CPU frequency, caching, or how operations are counted.

**Java Microbenchmark Harness (JMH)** is a toolkit developed by the OpenJDK project for writing and running Java/JVM benchmarks in a structured manner. JMH handles warm-up, measurement, JVM forking, experiment parameters, lifecycle management, and result reporting. However, **JMH cannot turn a poorly designed experiment into valid results**.

This lesson belongs to the **Diagnostics and Performance** chapter of the **Java 27 and Related Knowledge** track. It uses JMH and active Java APIs, explains how to design meaningful experiments, provides hands-on examples, and highlights misconceptions that lead to wrong optimization decisions.

## 1. What Are You Measuring Before Asking "How Much Faster?"

A benchmark is meaningful only when it answers a specific question:

- **Task:** for example, summing an array of 4,096 integers or executing a full HTTP request?
- **Quantity:** time per invocation, throughput, latency distribution, allocation volume, or total CPU?
- **Scope:** only the method body, including data preparation, or the entire pipeline?
- **Conditions:** dataset size, thread count, read/write ratio, input distribution, which CPU and JVM?
- **Correctness criteria:** do both alternatives produce **the same result and satisfy the same business contract**?

Example of a good question:

> On Java 27, given a pre-built `int` array of 4,096 elements, how does summing with a `for` loop differ in time per operation compared to `IntStream.sum` after warm-up on a single thread?

Example of an overly vague question:

> Are streams faster than `for` loops?

Because the second question fixes neither size, data type, operation, thread count, nor input shape, conclusions can invert completely across workloads.

### 1.1. Layers to distinguish

| Test type | Investigates | Suitable tool |
|---|---|---|
| Unit test | Is the function correct? | JUnit or suitable test framework |
| Microbenchmark | How costly is a small piece of processing under defined conditions? | JMH |
| Component benchmark | How does a module, parser, cache, or complete query behave? | JMH when workload fits; complementary profiling/benchmark tools |
| Load test | How does the system respond under client load? | Load generators and service metrics |
| Production profiling | Where do CPU, allocations, or waits go in the live system? | JFR, JDK Mission Control, async-profiler, and similar tools |

**Never use microbenchmark scores to claim a production service will improve by the same percentage.** In real systems, I/O, queues, GC, network, and databases can dwarf the cost of a small function.

## 2. Why `System.nanoTime` and Hand-Rolled Loops Mislead

The following code **is not a reliable benchmark**:

~~~java
long start = System.nanoTime();

for (int i = 0; i < 1_000_000; i++) {
    compute(42);
}

long elapsed = System.nanoTime() - start;
System.out.println(elapsed);
~~~

Even if `compute` is defined and the code runs, there are at least eight open questions:

1. Is the result of `compute(42)` used, or did the JIT eliminate it because it has no observable effect?
2. Does the constant `42` allow **constant folding**?
3. Did the JIT compile optimized machine code, or was it running in the interpreter/C1/C2?
4. Did the compiler hoist computation out of the loop (**loop-invariant code motion**)?
5. Was the run skewed by GC, OS scheduling, or CPU frequency scaling?
6. Did the timing include data initialization, logging, or synchronization?
7. Does repeating an operation a million times match real workloads, or enable optimizations absent on single calls?
8. Does the dataset fit completely in L1/L2 cache while production reads far larger data?

`System.nanoTime()` is a valid API for measuring **elapsed intervals** in applications. The issue is not the clock itself, but **the lack of a controlled measurement harness**.

JMH solves most harness concerns, yet the author must still ensure meaningful workloads and inputs.

## 3. What Is JMH and Its Role in Java 27?

JMH is a **separate library/tool from the OpenJDK project**, not an API inside `java.base`, nor is it bundled with standard JDK installations. A JMH project typically uses:

- `org.openjdk.jmh:jmh-core`: benchmark API and execution runtime.
- `org.openjdk.jmh:jmh-generator-annprocess`: annotation processor that generates harness code.
- Maven archetype `jmh-java-benchmark-archetype`: creates a project configured for code generation and packaging.

For instance, **JMH 1.37** is the version published on Maven Central at the time of writing. In real projects, check the appropriate release and pin the version in your build for reproducibility.

**Do not simply add `jmh-core` alone and expect benchmarks to run**: JMH requires a generated harness from annotation processing or an equivalent bytecode generation step. The official OpenJDK README recommends starting from the Maven archetype.

### 3.1. JMH execution flow

~~~text
                   @Benchmark source code
                            |
                     annotation processor
                            |
                      generated harness
                            |
                       Maven package
                            |
                    target/benchmarks.jar
                            |
                +-----------+-----------+
                |                       |
           Warmup phase            Measurement phase
        (excluded from score)     (collects metric samples)
                |                       |
                +-----------+-----------+
                            |
                   Separate JVM forks
                            |
                     Score + Error
~~~

JMH can run multiple benchmarks, multiple parameter combinations, multiple threads, and multiple forks. Each combination is one **experimental condition**, not general proof for unrelated workloads.

## 4. Creating a Standalone JMH Project with Maven

A reliable setup is a dedicated benchmark project or submodule depending on the JAR containing the code under test. This limits interference from IDEs, extra plugins, or accidental classpath entries.

Ensure compatible JDK 27 and Maven on the measurement machine:

~~~shell
java --version
javac --version
mvn --version
~~~

Generate the project with the **official archetype**:

~~~shell
mvn archetype:generate -DinteractiveMode=false -DarchetypeGroupId=org.openjdk.jmh -DarchetypeArtifactId=jmh-java-benchmark-archetype -DarchetypeVersion=1.37 -DgroupId=dev.example -DartifactId=jmh-lab -Dversion=1.0-SNAPSHOT
~~~

Enter the generated project:

~~~shell
cd jmh-lab
~~~

Typical layout:

~~~text
jmh-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── dev/
                └── example/
                    └── MyBenchmark.java
~~~

Generated paths and sample class names may differ across archetype versions. When adding examples from this lesson, place sources in a dedicated package such as `dev.example.bench` and verify Maven compiles cleanly.

### 4.1. Java release version in the benchmark project

When studying **Java 27**, use the actual JDK 27 for both Maven and the JVM executing the benchmark. If targeting Java 27 bytecode, configure Maven compiler `--release 27` or equivalent:

~~~xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
</properties>
~~~

This snippet goes inside `pom.xml` for a compatible Maven Compiler plugin; it is **not a complete POM file**. In real projects, verify the JDK, compiler plugin version, and generated archetype settings.

**Building with JDK 27 and running on a different JDK can change results.** Record both if they differ.

### 4.2. Building and running

~~~shell
mvn clean verify
java -jar target/benchmarks.jar
~~~

The JAR produced by the archetype bundles the infrastructure needed to execute benchmarks. Before running all benchmarks, inspect the list:

~~~shell
java -jar target/benchmarks.jar -l
java -jar target/benchmarks.jar -h
~~~

These commands are instructions for learners **in their own JMH project**; authoring this lesson does not run Maven or modify external files.

### 4.3. Why not just click Run in an IDE?

An IDE can introduce:

- Debugger or profiler agents.
- Classpaths and JVM options differing from production.
- Build steps that skip or misconfigure annotation processing.
- Background IDE processes competing for CPU/memory.
- Different warm-up conditions.

JMH can be invoked programmatically via `org.openjdk.jmh.runner.Runner`, yet **running the benchmark JAR from the command line** is usually clearer, more reproducible, and easier to document.

## 5. Key JMH Annotations

| Annotation | Function |
|---|---|
| `@Benchmark` | Marks a method invoked by the harness for measurement |
| `@BenchmarkMode` | Selects metric mode: throughput, average time, sample time, single shot |
| `@OutputTimeUnit` | Selects the time unit used to report results |
| `@State` | Declares state objects and thread-sharing scope |
| `@Param` | Defines multiple input parameter sets |
| `@Setup` | Prepares state per trial, iteration, or invocation |
| `@TearDown` | Cleans up or validates after phases |
| `@Warmup` | Number and duration of warm-up iterations |
| `@Measurement` | Number and duration of scored iterations |
| `@Fork` | Number of separate JVM processes run for the benchmark |
| `@Threads` | Number of worker threads executing the benchmark |
| `@Group`, `@GroupThreads` | Models concurrent reader/writer roles in a group |
| `@OperationsPerInvocation` | Declares logical operations per invocation when genuinely appropriate |
| `@AuxCounters` | Reports auxiliary counter metrics per JMH contract |

You do not need every annotation on every benchmark. The more execution parameters and lifecycles you combine, the more carefully you must interpret results.

## 6. Choosing the Right Benchmark Mode

JMH supports multiple `Mode` options; understanding what each measures is part of experimental design.

| Mode | Meaning | Example unit | Best suited for |
|---|---|---|---|
| `Mode.Throughput` | Operations completed per unit time | ops/s | Processing capacity |
| `Mode.AverageTime` | Average time per operation | us/op or ns/op | Per-call cost |
| `Mode.SampleTime` | Distribution of sampled operation times | ns/op and percentiles | Inspecting per-call variance |
| `Mode.SingleShotTime` | Time for a single invocation/batch | ms/op | Cold starts or long operations, carefully configured |
| `Mode.All` | Runs all supported modes | Multiple | Exploration, not a single headline metric |

### 6.1. `Throughput` and `AverageTime` are not always direct reciprocals

With **a single thread executing sequentially**, throughput and average time approximate reciprocals. With N threads, workers run concurrently and may contend on shared resources.

Never compute `1 / throughput` and call it average client request latency in a multi-threaded system. Throughput, service time, and end-to-end latency differ, especially when queuing exists.

### 6.2. `SampleTime` does not describe the entire production system

`SampleTime` shows the distribution of sampled invocations. It does not measure external queue wait, network hops, or end-to-end request tail latency. Never take a small method's percentile and call it **API p99 latency**.

### 6.3. `SingleShotTime` must define what "cold" means

A `SingleShotTime` benchmark is still influenced by JVM startup, class loading, page cache, and state setup depending on configuration. If you truly want to measure **full process startup**, timing a single method inside JMH is not equivalent to OS process launch through application readiness.

## 7. Warmup, Measurement, and Fork

These three concepts are often confused.

### 7.1. Warmup: running before scoring

~~~java
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
~~~

Here, JMH runs 5 warm-up iterations, each targeting 1 second. Warm-up lets the JVM build profiles, load classes, JIT-compile hot paths, and stabilize parts of data/caches.

Warm-up **does not guarantee** all code has reached steady state. Tiered compilation, large datasets, or late profile shifts may require inspecting per-iteration output and adjusting warm-up.

### 7.2. Measurement: the scored interval

~~~java
@Measurement(iterations = 7, time = 2, timeUnit = TimeUnit.SECONDS)
~~~

Seven iterations are measured, each targeting 2 seconds. JMH computes scores per mode and aggregates these results. Do not confuse **7 iterations** with **7 method calls**: in throughput or average-time modes, a method may be called millions of times per iteration.

### 7.3. Fork: independent JVM processes

~~~java
@Fork(3)
~~~

JMH executes the benchmark across three separate JVM processes, reducing sensitivity to JIT profiles, class-loading order, GC history, or random layout artifacts from a single run.

Forks do not replace repeating runs across different machines, times, or controlled environments.

**Avoid `@Fork(0)` in measurements requiring high reliability**, because the benchmark shares the harness JVM and can pick up cross-test profile pollution and non-isolated flags.

### 7.4. Expected benchmark runtime

If a benchmark specifies 5 warm-up iterations × 1 second and 7 measurement iterations × 2 seconds, each fork takes at least ~19 seconds for iterations alone, excluding JVM startup, setup, cleanup, and overhead. Three forks combined with many `@Param` values can multiply total runtime dramatically.

Avoid enabling every parameter combination blindly; start with representative cases.

## 8. Complete Example: Summing an Array with a `for` Loop vs. `IntStream`

**Question:** In Java 27, how does a single invocation summing a fixed-size array with a `for` loop compare to `Arrays.stream(...).asLongStream().sum()`?

The code below feeds identical inputs to both variants, performs no allocation inside the timed methods, and returns the sum so JMH consumes it.

Create `src/main/java/dev/example/bench/ArraySumBenchmark.java` in your JMH project.

~~~java
package dev.example.bench;

import java.util.Arrays;
import java.util.Random;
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

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 7, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(3)
@Threads(1)
public class ArraySumBenchmark {

    @Param({"128", "4096", "65536"})
    public int size;

    private int[] values;

    @Setup(Level.Trial)
    public void setup() {
        Random random = new Random(1234567L);
        values = new int[size];

        for (int i = 0; i < values.length; i++) {
            values[i] = random.nextInt(1000);
        }
    }

    @Benchmark
    public long sumForLoop() {
        long sum = 0;
        for (int value : values) {
            sum += value;
        }
        return sum;
    }

    @Benchmark
    public long sumIntStream() {
        return Arrays.stream(values).asLongStream().sum();
    }
}
~~~

### 8.1. Good properties of this example

1. **Same computation:** both sum all elements and return a `long`.
2. **Inputs prepared outside the timed path:** `@Setup(Level.Trial)` builds the array once per trial.
3. **Not a compile-time constant:** array elements are generated with `Random` during setup and read from a field.
4. **No I/O inside timed methods:** no logging, disk reads, or service calls.
5. **Result is consumed:** returning `long` lets JMH consume the value, guarding against dead-code elimination.
6. **One logical operation is summing a complete array**, not adding a single element.
7. **Sweeping sizes with `@Param`:** shows whether behavior shifts as arrays cross cache boundaries.
8. **`Scope.Thread`:** each worker gets private state, avoiding accidental contention.

This example **does not prove streams are faster or slower than `for` loops in every program**. The JIT may optimize either variant differently depending on input shapes and runtime versions. Measure on your actual environment.

### 8.2. Running a specific benchmark

Build the project created from the archetype:

~~~shell
mvn clean verify
~~~

List compiled benchmarks:

~~~shell
java -jar target/benchmarks.jar -l
~~~

Run:

~~~shell
java -jar target/benchmarks.jar ArraySumBenchmark -wi 5 -i 7 -f 3 -t 1
~~~

`-wi` sets warm-up iterations, `-i` measurement iterations, `-f` forks, and `-t` benchmark threads. Command-line flags override annotation defaults. Always record the full command line for reproducibility.

### 8.3. Same work does not always mean identical "cost"

Two implementations can differ in allocation profiles, inlining, vectorization, and cache access patterns. To evaluate a production workload, match its invocation frequency, array sizes, and input variability.

Switching one variant to `Stream.parallel()` creates **a different experiment**: you must account for core counts, pool contention, and splitting overhead rather than comparing against a single-threaded loop while ignoring extra CPU consumption.

## 9. Reading JMH Output: Score, Error, Units, and Parameters

**Hypothetical numbers for learning how to read output**, not measurements from specific hardware:

~~~text
Benchmark                     (size)  Mode  Cnt   Score    Error   Units
ArraySumBenchmark.sumForLoop      128  avgt   21   0.080 ± 0.010  us/op
ArraySumBenchmark.sumIntStream    128  avgt   21   0.130 ± 0.020  us/op
ArraySumBenchmark.sumForLoop     4096  avgt   21   1.100 ± 0.150  us/op
ArraySumBenchmark.sumIntStream   4096  avgt   21   1.250 ± 0.180  us/op
~~~

Note that the table layout above is illustrative; exact formatting depends on JMH mode and version.

- **Benchmark**: measured method.
- **(size)**: `@Param` value.
- **Mode = avgt**: `AverageTime`.
- **Cnt**: number of iteration results aggregated in the report (configuration-dependent).
- **Score**: estimated metric value per mode.
- **Error**: margin of error computed by JMH per its statistical reporting method.
- **Units = us/op**: microseconds per invocation.

Lower is better for **AverageTime**; higher is better for **Throughput**. Never mix `ops/s` and `us/op` in a direct comparison.

**Do not conclude from these illustrative numbers that `for` is faster than `IntStream` on Java 27.** Measure with your real JDK, data, and environment.

### 9.1. `Error` is not a percentage error of the clock

The `Error` margin reflects variability across aggregated measurements under JMH's statistical model, **not a guarantee that production timings will stay inside that band**.

Overlapping error bounds do not prove two implementations are identical; non-overlapping bounds do not prove a change will matter in production. Inspect per-fork/iteration distributions, input-size scaling, and business significance.

### 9.2. Do not compare measurements taken under different conditions

Measurements on JDK 27 with its default GC should not be plotted as an apples-to-apples chart alongside results from a different JDK, GC, or CPU without clear annotations. Environmental conditions are **part of the experimental data**.

## 10. Dead-Code Elimination (DCE): The JIT Can Remove Unused Work

A classic bug:

~~~java
@Benchmark
public void wrong(StateData state) {
    expensivePureComputation(state.value);
    // Result is unused.
}
~~~

If the compiler proves the call is pure and its result is never observed, it can eliminate part or all of the computation. The benchmark no longer measures the intended cost.

Two standard ways to preserve the result:

~~~java
@Benchmark
public long returnResult(StateData state) {
    return expensivePureComputation(state.value);
}
~~~

Or:

~~~java
@Benchmark
public void consumeResult(StateData state, Blackhole blackhole) {
    blackhole.consume(
            expensivePureComputation(state.value)
    );
}
~~~

These snippets are conceptual examples: `StateData` and `expensivePureComputation` must be defined; `Blackhole` is `org.openjdk.jmh.infra.Blackhole`.

### 10.1. Choosing `return` vs. `Blackhole`

- **`return`** works best when the benchmark produces a single result; JMH consumes it to prevent DCE.
- **`Blackhole.consume(...)`** is useful when one invocation produces multiple outputs or you want explicit consumption.
- Do not sprinkle `Blackhole` calls onto every line of code: consuming values has overhead and can alter the optimization behavior you wanted to measure.

**JMH cannot rescue a computation you accidentally eliminated from the workload.** If a method returns an unrelated value or inputs collapse to constants, measurements remain fundamentally invalid.

## 11. Constant Folding: Overly Predictable Inputs

Dangerous example:

~~~java
@Benchmark
public int suspicious() {
    return 10 * 20;
}
~~~

The JIT can replace the multiplication with the constant `200`. The score looks blazingly fast while measuring zero multiplication work on variable inputs.

A subtler case:

~~~java
private static final int CONSTANT = 42;

@Benchmark
public int suspiciousWithMethod() {
    return transform(CONSTANT);
}
~~~

If `transform` is inlined and pure, the compiler can precompute or heavily simplify it.

### 11.1. How to avoid constant folding

- Keep inputs inside a `@State` object prepared before measurement.
- Choose inputs with realistic variation without distorting the problem.
- Use `@Param` to sweep multiple dataset sizes.
- Ensure the operation actually executes on the timed path.
- Verify logical correctness with separate tests.

Fixed-seed deterministic data aids reproducibility, yet **one input shape does not represent all of production**. For parsers, test common inputs, rare inputs, malformed inputs, and large payloads; for sorting, test random, sorted, reverse-sorted, and duplicate-heavy arrays.

## 12. Do Not Hand-Loop a Micro-Operation Millions of Times

A common mistake is repeating a tiny operation millions of times inside a `@Benchmark` and dividing total time by the count:

~~~java
@Benchmark
public long misleadingLoop() {
    long total = 0;
    for (int i = 0; i < 1_000_000; i++) {
        total += smallOperation(i);
    }
    return total;
}
~~~

This is **valid** only if the entire loop is the actual workload under study. If you want the cost of **a single standalone call**, the JIT can inline, unroll, vectorize, fuse iterations, or transform the loop in ways that never happen on isolated calls.

Preferred pattern for timing individual calls:

~~~java
@Benchmark
public long oneOperation(InputState state) {
    return smallOperation(state.value);
}
~~~

`InputState` and `smallOperation` are placeholders. When measuring tiny operations, let **JMH's harness invoke the method repeatedly** instead of trying to amortize overhead with an uncontrolled loop.

### 12.1. `@OperationsPerInvocation` does not guard against optimization

`@OperationsPerInvocation(N)` tells JMH that one invocation performs N logical operations so JMH scales the reported score. It **does not** force the JIT to execute N iterations literally. If a loop is hoisted or constant-folded, dividing by N just produces a plausible-looking wrong number.

When the real unit of work is "sum an array," timing the whole array per invocation is right. When comparing the cost **per addition**, that is a different question requiring a different design.

## 13. `@State` and Sharing Scopes

`@State` does more than hold inputs—it determines **which threads share data**, directly affecting contention and CPU caches.

| Scope | Meaning | Appropriate when |
|---|---|---|
| `Scope.Thread` | Each JMH worker owns a separate instance | Single-threaded or contention-free benchmarks |
| `Scope.Benchmark` | All workers of the benchmark share one instance | Measuring contended counters, locks, or caches |
| `Scope.Group` | Workers in the same `@Group` share one instance | Asymmetric reader/writer or producer/consumer benchmarks |

Example:

~~~java
@State(Scope.Thread)
public static class PrivateState {
    int value;
}

@State(Scope.Benchmark)
public static class SharedState {
    int value;
}
~~~

With `PrivateState`, each worker gets its own `value`. With `SharedState`, multiple workers access the same field. `@State` **does not** make `state.value++` atomic: mutating `SharedState` concurrently without synchronization is still a data race.

To measure raw algorithmic cost, start with `Scope.Thread`. To measure contention, intentionally share state with proper thread-safe structures.

## 14. `@Param` and Input Distributions

One parameter value cannot prove an algorithm is fast or slow in general.

~~~java
@Param({"64", "1024", "16384"})
public int size;
~~~

Each size becomes a separate experimental case. You can add another dimension:

~~~java
@Param({"RANDOM", "SORTED"})
public String distribution;
~~~

With multiple `@Param` fields, JMH runs their combinations. However, 5 sizes × 4 distributions × 4 thread counts × 3 forks quickly explodes runtime; pick representative combinations first.

### 14.1. Reproducible yet realistic data

~~~java
@Setup(Level.Trial)
public void setup() {
    Random random = new Random(8675309L);
    values = new int[size];
    for (int i = 0; i < size; i++) {
        values[i] = random.nextInt();
    }
}
~~~

A fixed seed makes trials repeatable, yet one seed and distribution may not match production. For sorting, test random, sorted, reverse-sorted, and many duplicates; for parsers, test typical strings and edge cases.

Avoid calling `random.nextInt()` inside the timed method if your goal is only measuring the algorithm, because you would measure RNG cost too.

### 14.2. Large datasets and cold-cache effects

A small array scanned repeatedly stays hot in CPU caches. In production, systems often stream across diverse non-cached data. Test sizes that exceed cache levels, or design working sets matching real memory footprints rather than benchmarking only 128 elements.

## 15. Correctness First, Speed Second

Before comparing A against B, confirm both satisfy **equivalent contracts**:

- Same valid and edge-case inputs.
- Same output semantics (including overflow, `NaN`, and precision).
- Same error handling and validation policies.
- Same scope of work included in timing.
- Equivalent starting state before each iteration/invocation.

If parser B skips validation while parser A enforces the full schema, a lower `ns/op` score does not mean B is a valid replacement.

### 15.1. State mutated across invocations

~~~java
@Benchmark
public int removeFirst(MyState state) {
    return state.list.remove(0);
}
~~~

If the list drains during measurement, subsequent invocations see different sizes and eventually fail. `MyState` must be designed with a proper reset strategy—such as circular indexing, `@Setup(Level.Iteration)`, or `@Setup(Level.Invocation)` when truly needed—keeping in mind how resetting alters cache locality and GC.

**Never call `System.gc()` in per-invocation setup** to "clean up" measurements. That adds massive noise rather than creating a clean baseline.

## 16. `@Setup` and `@TearDown` Levels

| Level | When it runs | Appropriate for |
|---|---|---|
| `Level.Trial` | Before/after the entire trial | Building datasets or long-lived resources |
| `Level.Iteration` | Before/after each iteration | Resetting data between measurement windows |
| `Level.Invocation` | Before/after every timed method call | Resetting non-reusable state; use with extreme caution |

Example sorting benchmark needing an unsorted array before each invocation:

~~~java
@State(Scope.Thread)
public static class SortState {
    @Param({"1000", "10000"})
    public int size;

    private int[] original;
    int[] scratch;

    @Setup(Level.Trial)
    public void prepare() {
        Random random = new Random(12345L);
        original = new int[size];
        for (int i = 0; i < size; i++) {
            original[i] = random.nextInt();
        }
    }

    @Setup(Level.Invocation)
    public void reset() {
        scratch = original.clone();
    }
}
~~~

This snippet is illustrative and needs standard JMH/Java imports. Cloning in setup still **alters cache locality and GC pressure**. If production must copy before sorting, include the copy inside the timed method rather than hiding it in setup.

JMH supports `Level.Invocation`, yet its overhead and interaction with measurement timing can be substantial. Do not pick it casually just to make a benchmark "look fair"; model the real unit of work accurately.

## 17. Multi-Threaded Benchmarks Must Model Contention Intentionally

Single-threaded CPU benchmarks tell you nothing about lock/counter contention under multiple threads.

Complete example comparing **only counter increments** when multiple JMH workers update a shared counter:

~~~java
package dev.example.bench;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Benchmark)
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(3)
public class CounterContentionBenchmark {

    private AtomicLong atomic;
    private LongAdder adder;

    @Setup(Level.Trial)
    public void setup() {
        atomic = new AtomicLong();
        adder = new LongAdder();
    }

    @Benchmark
    public void atomicIncrement() {
        atomic.incrementAndGet();
    }

    @Benchmark
    public void adderIncrement() {
        adder.increment();
    }
}
~~~

Run separately with different thread counts:

~~~shell
java -jar target/benchmarks.jar CounterContentionBenchmark -t 1 -f 3
java -jar target/benchmarks.jar CounterContentionBenchmark -t 4 -f 3
java -jar target/benchmarks.jar CounterContentionBenchmark -t 8 -f 3
~~~

These methods mutate shared state, so no dummy return value is needed. However, **`AtomicLong` and `LongAdder` do not share the same read contract**: `LongAdder.sum()` is not an atomic snapshot under concurrent updates. Higher `ops/s` on increments alone does not prove they are interchangeable for every business requirement.

### 17.1. Use `Scope.Benchmark` instead of `Scope.Thread` for contention

If each worker gets its own counter, you are measuring **uncontended** updates. To measure contention on a shared counter, use `@State(Scope.Benchmark)` or an appropriate `@State(Scope.Group)`.

### 17.2. `@Group` for readers and writers

JMH supports `@Group` and `@GroupThreads` to coordinate asymmetric roles running together, such as three readers and one writer:

~~~java
@Benchmark
@Group("readMostly")
@GroupThreads(3)
public long read(GroupState state) {
    return state.counter.get();
}

@Benchmark
@Group("readMostly")
@GroupThreads(1)
public void write(GroupState state) {
    state.counter.incrementAndGet();
}
~~~

This is an illustrative pattern; `GroupState` must be defined with `@State(Scope.Group)` and an `AtomicLong counter`. Interpret each role's throughput in the context of the combined group rather than simply adding individual scores.

### 17.3. False sharing

Two threads writing to different variables can still slow each other down if those variables sit on the same CPU cache line, causing **false sharing**. This is not a data race. When multi-threaded scores look anomalous, inspect memory layout, worker placement, CPU topology, and contention. OpenJDK JMH includes dedicated samples for this phenomenon.

## 18. How the JIT Transforms the Very Code Being Measured

Important JVM optimizations:

| Optimization | Impact on benchmarks |
|---|---|
| Inlining | Removes call overhead and unlocks further optimizations |
| Escape analysis | An allocation may be eliminated rather than executed as written |
| Scalar replacement | Object fields are broken into scalar variables/registers |
| Loop unrolling/vectorization | Processes multiple elements differently from a standalone call |
| Loop-invariant code motion | Hoists constant computations outside loops |
| Tiered compilation | Machine code changes during warm-up/measurement |
| Deoptimization | JVM discards speculative optimizations when assumptions break |
| Profile pollution | Earlier executions affect how the JIT compiles later ones |

Forking isolates JIT histories and JVM state across trials, yet **does not eliminate OS-level noise**.

### 18.1. Do not disable the JIT as a general fix

`-Xint` or compiler flags can help test specific research hypotheses, but running purely interpreted does not represent JIT-compiled production workloads.

If a benchmark yields suspicious scores, fix inputs and result consumption first rather than disabling the compiler to "prevent optimizations."

### 18.2. Use `@CompilerControl` only for narrow questions

JMH provides `@CompilerControl` to override specific compilation decisions (such as forbidding inlining). Disabling inlining can isolate call-site overhead, yet it **no longer reflects** JIT-optimized production code. Use it deliberately and document the constraint.

## 19. GC, Allocations, and Retained Memory Are Distinct Quantities

Two implementations can show similar `us/op` while having very different allocation profiles. On long-running services, high allocation can raise GC overhead and worsen tail latency.

JMH includes a GC profiler:

~~~shell
java -jar target/benchmarks.jar ArraySumBenchmark -prof gc -f 3
~~~

On supported setups, this profiler reports metrics such as:

- `gc.alloc.rate`: observed allocation rate.
- `gc.alloc.rate.norm`: bytes allocated per operation, typically shown in B/op.
- `gc.count`, `gc.time`: GC activity during measurement.

Available profilers and metrics vary by JMH, JVM, and OS version:

~~~shell
java -jar target/benchmarks.jar -lprof
~~~

### 19.1. `B/op` is not retained memory

An operation can allocate thousands of bytes that die immediately, or allocate nothing inside the timed method while holding a huge cache in `@Setup`.

Distinguish **allocation rate**, **live/retained heap**, **off-heap memory**, and **total process RSS**. Diagnosing memory leaks requires tracking memory over time and checking heap/native usage, not just `gc.alloc.rate.norm`.

### 19.2. Do not force `System.gc()` to "stabilize" measurements

~~~java
System.gc();
long start = System.nanoTime();
operation();
~~~

There is no guarantee `System.gc()` establishes a deterministic state; it may be ignored or heavily perturb caches and heap layout. It is not a standard method for stabilizing benchmarks.

## 20. How the System Environment Introduces Noise

| Factor | Risk |
|---|---|
| JDK vendor/build | Differences in JIT, GC, or class libraries |
| CPU model/architecture | Cache sizes, memory bandwidth, instruction sets |
| Turbo boost/governor | CPU frequency varies between runs |
| Thermal throttling | Hot CPU slows down later runs |
| Hyperthreading/SMT | Workers compete for shared execution units |
| NUMA | Accessing memory on a remote NUMA node is slower |
| Background load | Competing CPU scheduling, I/O, or cache pressure |
| Container quotas/cpuset | "8 threads" may not equal 8 dedicated cores |
| Heap/GC flags | Alters GC behavior and allocation latency |
| Disk page cache | Warm cache vs. cold storage |
| OS/kernel | Scheduling, page faults, timers |
| IDE/debugger/profiler | Adds instrumentation and overhead |

Reliable measurements require **stable, documented conditions**. A laptop running an IDE and browser is fine for exploration, not final proof for server hardware.

### 20.1. Always running A then B can bias results

If A runs on a cool CPU and B runs after the CPU warms up or changes power states, B can look slower purely from environmental drift. Run multiple forks, re-test at different times, and interleave order in long campaigns; record temperature/frequency metadata if tracked.

## 21. Interpreting Score, Error, and Statistical Meaning

Hypothetical example:

~~~text
Method A: 1.01 us/op, Error ± 0.10 us/op
Method B: 0.98 us/op, Error ± 0.11 us/op
~~~

These are **not real Java 27 measurements**. The difference between means is tiny relative to the variability, giving no basis to claim B is superior.

- Always read `Score` alongside **Mode, Unit, `@Param`, and thread count**.
- `Error` is a statistical uncertainty margin across JMH samples, not the absolute clock error of `System.nanoTime`.
- Many invocations within one iteration are **not** completely independent samples.
- Consistency across multiple forks matters more than a single run's score.
- A broken benchmark where the JIT eliminated the work can still report an impressively tiny `Error`.

### 21.1. Practical significance

Even when a difference is statistically consistent, speeding up a minor method may barely affect the overall system. Define a meaningful improvement threshold upfront—for example, saving enough CPU to reduce core count or cutting tail latency in an end-to-end load test.

### 21.2. Amdahl's Law

If `parse()` accounts for 20% of request time and you make it twice as fast, the ideal maximum speedup for the whole request is:

\[
S = \frac{1}{(1-p)+p/s}
  = \frac{1}{0.8+0.2/2}
  \approx 1.11
\]

That is roughly an **11%** total speedup, not 100%. In production, contention, queues, GC, and I/O can alter the outcome further. Use a profiler to verify you are optimizing an actual hot spot.

## 22. Exporting Results and Saving Experiment Metadata

JMH supports JSON output:

~~~shell
java -jar target/benchmarks.jar ArraySumBenchmark -wi 5 -i 7 -f 3 -t 1 -rf json -rff result-array-sum.json
~~~

Alongside the JSON file, record:

| Field | Why it matters |
|---|---|
| Source revision / commit | Identifies exact code measured |
| JMH version | Reproduces harness behavior |
| Java runtime and JVM flags | JIT/GC/heap/runtime settings |
| CPU, core count, SMT, NUMA | Explains contention and cache behavior |
| OS and container quotas | Scheduling and resource limits |
| Benchmark command line | Forks, iterations, mode, threads |
| Input size/distribution/seed | Documents exact dataset |
| Enabled profilers | Overhead and auxiliary metrics |
| Raw result files | Enables distribution inspection later |
| Date/time and host load | Explains run-to-run variance |

Do not assume JMH's JSON file automatically captures all environment metadata. Store experiment logs and environment details alongside it.

## 23. A/B Methodology: Turning Benchmarks into Falsifiable Experiments

Instead of vaguely testing "is the new way faster," structure the experiment:

| Element | Example |
|---|---|
| Hypothesis | Approach B reduces parsing CPU cost for 4 KiB inputs |
| Independent variable | Implementation A vs. B |
| Controlled variables | Same dataset, JDK, JMH, heap, threads, machine |
| Primary metric | Average time per parse |
| Secondary metrics | B/op, GC activity |
| Representative conditions | Distribution matching production traffic |
| Acceptance criteria | Correct results and substantial, consistent gain across forks |
| Validation plan | Run load test on the real service |

Good experiments define **controls**, baselines, and hypotheses before looking at numbers. Do not tweak inputs, GC flags, or heap sizes after seeing unfavorable scores and lump everything into one conclusion.

### 23.1. Measure both baseline and treatment

Suppose two approaches parse the same format:

~~~java
@Benchmark
public ParsedRecord baseline(ParseState state) {
    return parseOriginal(state.input);
}

@Benchmark
public ParsedRecord treatment(ParseState state) {
    return parseOptimized(state.input);
}
~~~

This snippet is illustrative; `ParsedRecord`, `ParseState`, and both parsers must be defined. Verify both parsers produce identical outputs and error handling on test inputs. Returning `ParsedRecord` lets JMH consume the result, yet **never replaces unit tests for correctness**.

### 23.2. Avoid changing multiple variables at once

If option B changes the algorithm, swaps caches, adds threads, and switches GCs simultaneously, even a positive score cannot tell you which change helped. Isolate changes when feasible:

1. Measure the baseline.
2. Change the algorithm while keeping the environment fixed.
3. Change allocation strategy while keeping the algorithm fixed.
4. Test thread configurations separately.
5. Finally evaluate the combined result under a realistic workload.

In complex systems, interaction effects occur. Isolating steps does not guarantee improvements add linearly, so always run a final integrated test.

## 24. Choosing Right Workloads and Units by Problem Type

### 24.1. Parsers and serializers

One operation should parse/serialize a document of defined size and structure. Specify:

- Valid vs. invalid documents.
- Size in bytes vs. characters.
- Nesting depth and field count.
- Whether output objects are materialized.
- Whether validation or caching is active.

Do not benchmark solely short ASCII strings if production parses deeply nested Unicode JSON.

### 24.2. Collections and algorithms

For `HashMap` or `TreeMap`, inputs should include hit/miss cases and realistic key distributions. Repeatedly looking up one fixed key in a tiny map mostly tests L1 CPU cache rather than production behavior.

For sorting, reset input state across invocations. Repeatedly sorting an already-sorted array measures a completely different workload.

### 24.3. I/O and networking

Benchmarking methods with real network or file I/O **is possible in JMH**, though results become dominated by networks, servers, OS file caches, storage synchronization, and shared resources.

To measure end-to-end latency, use dedicated load-testing and service metrics tools controlling arrival rate, concurrency, and queuing. JMH calls methods as fast as possible in most modes, which does not model **open-loop external arrival patterns**.

### 24.4. Virtual threads and executors

Comparing `Executors.newVirtualThreadPerTaskExecutor()` against a fixed platform-thread pool is meaningful only when specifying:

- Concurrent task count and I/O vs. CPU ratio.
- Connection or external resource limits.
- Whether blocking I/O occurs.
- Whether the executor is created per timed invocation or reused.
- Whether executor creation/shutdown is part of the timed scope.
- Whether all tasks are awaited before returning.

Never use `Thread.sleep` to represent CPU work; `sleep` simulates waiting. Microbenchmarking 10,000 sleeping virtual threads does not prove 10,000 CPU-bound tasks will run faster.

## 25. Additional Profilers: Finding Why, Not Just Reading Scores

JMH answers "how much" for a designed workload. When you need "why," attach profilers mindfully of their overhead.

### 25.1. JMH profilers

List available profilers:

~~~shell
java -jar target/benchmarks.jar -lprof
~~~

Common GC profiler:

~~~shell
java -jar target/benchmarks.jar ArraySumBenchmark -prof gc -f 3
~~~

On supported platforms, JMH offers profilers for stacks, compiler activity, or hardware counters. **Availability and behavior depend on OS, JVM, and permissions**, so never assume an unverified profiler name works everywhere.

Profilers can alter CPU load, code layout, and timings. When publishing latency comparisons, run **an unprofiled benchmark pass** as well.

### 25.2. Java Flight Recorder (JFR)

JFR is the current built-in JDK profiling/observability mechanism, supporting inspection of:

- Allocations and GC.
- CPU samples and method activity.
- Thread events, blocking, and synchronization.
- Supported I/O and runtime events.

A standard Java application can launch with a recording enabled:

~~~shell
java -XX:StartFlightRecording=filename=recording.jfr,dumponexit=true -jar app.jar
~~~

This is **an example of diagnosing a regular application**, not a drop-in substitute for running `target/benchmarks.jar` in all cases. When profiling JMH benchmarks, understand fork lifecycles (child JVMs) and configure per-fork profiler options as needed.

### 25.3. Using profilers to test hypotheses

Example:

> B reduced `AverageTime` yet raised `gc.alloc.rate.norm` and triggered more GC.

Investigate:

- Did B introduce new temporary object allocations?
- Did B's code shape defeat escape analysis?
- At which input sizes does B slow down?
- Did B increase live retained heap?
- Do repeated runs with matching GC/heap settings show the same trend?

Benchmarks and profilers should reinforce each other; **never treat a secondary metric as the sole root cause without evidence**.

## 26. Table of Common Benchmark Mistakes

| Mistake | Symptom | Fix |
|---|---|---|
| Not consuming the result | Absurdly low `ns/op` near an empty baseline | Return the value or use `Blackhole` |
| Constant inputs | JIT constant folding | Use `@State` and meaningful inputs |
| Hand-looping millions of times | Score drops sharply as loop count grows | Let JMH manage invocations |
| Running only once | Huge run-to-run variance | Use warm-up, multiple iterations/forks |
| Single fork on noisy host | Sensitive to JIT/OS state | Increase forks and repeat runs |
| Running inside IDE/debugger | Uncontrolled instrumentation and host load | Run JMH JAR from the CLI |
| Unintentionally shared state | Contention slows independent algorithms | Use `Scope.Thread` when appropriate |
| Measuring contention with private state | Zero actual sharing | Use `Scope.Benchmark` or `Scope.Group` |
| State drains or mutates | Later invocations differ from early ones | Design proper reset/lifecycle |
| Uncontrolled input resets | Distorted caches and allocations | Define work scope explicitly |
| Logging or console printing in timed path | I/O masks CPU cost | Move logging outside timed methods |
| Measuring RNG unintentionally | Score mixes RNG with algorithm | Pre-generate inputs in setup |
| Comparing validated vs. unvalidated code | Apples-to-oranges comparison | Unit tests and identical contracts |
| Ignoring GC | Fast timing hides huge allocations | Check `-prof gc` and memory profiles |
| Changing JVM flags between A and B | Invalid control comparison | Hold environment constant |
| CPU heats up before run B | B throttles thermally | Multiple runs, interleave, monitor thermals |
| Running multiple CPU benchmarks in parallel | Shared CPU/cache contention | Isolate benchmark processes |
| Testing only one tiny input size | Wrong conclusions for large data | Use `@Param` across working sets |
| Treating throughput as production latency | Ignores queues and networking | Run end-to-end load tests |
| Treating small `Error` as proof of validity | Consistently wrong benchmark | Review workload, correctness, DCE |
| Saving only `Score` | Non-reproducible | Save raw output and metadata |
| Ignoring core counts/container quotas | Thread count misrepresents concurrency | Record CPU topology and limits |
| Forgetting JMH is an external library | Build fails without generator | Use the official archetype |
| Forcing `System.gc()` | Heavy GC/cache perturbation | Design proper workloads and heap bounds |

No magical JMH setting prevents every mistake. Pitfalls compound each other; review benchmark experiments as rigorously as production code.

## 27. Practical Workflow from Idea to Decision

**Step 1 — Define the problem.** Ground it in production profiling, metrics, or a concrete technical hypothesis—not guesswork.

**Step 2 — Write the contract.** Specify inputs, outputs, correctness checks, latency/throughput goals, thread count, and logical operation boundaries.

**Step 3 — Prepare code.** Isolate benchmarks in a dedicated module using the JMH archetype, unit test correctness, and keep logging out of timed paths.

**Step 4 — Configure state.** Choose `@State`, `@Param`, seeds, `@Setup`, and memory bounds. Prevent unintended state mutation across invocations.

**Step 5 — Smoke test.** Run a small subset of combinations to confirm the harness runs cleanly and computations return meaningful outputs.

**Step 6 — Formal collection.** Set warm-up, measurement, forks, mode, and threads; stabilize the environment and export JSON.

**Step 7 — Validate results.** Check outliers, error logs, GC activity, JIT pitfalls, and cross-fork stability.

**Step 8 — Draw narrow conclusions.** State "Under conditions X, with input Y and metric Z, A scored..." rather than "A is always faster than B."

**Step 9 — Validate on larger workloads.** Run component/load tests, profilers, and assess memory/GC/production risks.

**Step 10 — Archive artifacts.** Commit benchmark sources, raw results, command lines, and metadata so someone else can reproduce them.

## 28. Case Study: Benchmarking Record-Parsing Choices

Suppose a service ingests millions of short CSV lines and you consider replacing parser A with parser B.

### 28.1. Flawed design

- Benchmarking a single hardcoded string `"a,b,c"`.
- Parser B skips escaped-quote handling that parser A supports.
- Printing results to the console on every invocation.
- Running once on a laptop with an IDE open.
- Concluding B is 3× faster from one score.

Every item above invalidates production conclusions.

### 28.2. Better design

1. Categorize inputs: 3, 20, and 100 columns; with/without quoted fields; ASCII/Unicode; valid and malformed rows.
2. Verify A and B satisfy identical schemas and error contracts.
3. Use `@Param` for input categories and column counts.
4. Generate datasets in `@Setup(Level.Trial)` with a deterministic seed.
5. Define one logical operation as parsing one record.
6. Use `@BenchmarkMode(Mode.AverageTime)` for service time, plus `-prof gc` to inspect allocations.
7. Run multiple forks and archive raw results.
8. Inspect how gains scale across input shapes.
9. Re-measure inside the real pipeline with queues, I/O, and GC.

### 28.3. Sample report template without fabricated scores

A report should follow a format like:

~~~text
Hypothesis: Parser B reduces CPU cost on records containing quoted fields.
JDK: [actual Java 27 vendor/build]
JMH: [version]
CPU/OS/heap/GC: [measurement host specs]
Benchmark: [class/method]
Input: [format, sizes, seed, distribution]
Mode: AverageTime
Warmup: [iteration count, duration]
Measurement: [iteration count, duration]
Forks: [fork count]
Raw result: [path to JSON]
Results: [observed score/error for A and B]
Correctness: [tests executed]
Conclusion: [strictly scoped to observed evidence]
Limitations: [untested workloads]
~~~

**Never pre-fill arbitrary numbers as "Java 27 results."** The scores in sections 9 and 21 only illustrate how to read output and must not be cited as empirical measurements.

## 29. CI Benchmarks and Regression Thresholds

Benchmarks can run in CI to catch major regressions, though shared CI runners are noisy:

- CPU shared with neighboring runners.
- Inconsistent caches and clock frequencies.
- JVM startup jitter.
- Variable container quotas.
- Too few samples to keep CI fast.

A sensible pipeline separates:

- **Smoke benchmark:** verifies compilation, execution, and absence of errors; very short runtime.
- **Formal measurement:** dedicated hardware or stable runners, full iterations/forks.
- **Regression investigation:** alerts only when deltas exceed meaningful noise thresholds repeatedly.

Avoid hard build-failing gates like "`ns/op` must stay strictly below X" on unstable shared runners. Pair CI results with metadata and links to raw results.

### 29.1. Store artifacts per run

~~~text
bench-results/
└── run-id/
    ├── jmh-results.json
    ├── environment.txt
    ├── benchmark-command.txt
    ├── source-revision.txt
    └── analysis.md
~~~

This tree merely illustrates output artifacts of **a benchmark workflow**; this lesson does not create or alter those files.

## 30. Frequently Asked Questions

### 30.1. Do I need `@Fork` on every method?

Not required. You can annotate the class for shared defaults and override individual methods only when necessary. What matters is recording the final effective fork count in commands and reports.

### 30.2. Is `@Warmup` of 10 iterations always better than 5?

No. Whether warm-up is sufficient depends on workload and JVM profiling. Inspect per-iteration convergence, allocations, and JIT stabilization; adjust duration if needed rather than relying on a magic number.

### 30.3. Should I always use `Mode.Throughput`?

No. Match the mode to your question: `Throughput` for completion rate, `AverageTime` for service time, `SampleTime` for distribution, and `SingleShotTime` for appropriate non-steady-state cases.

### 30.4. Can a `@Benchmark` use `synchronized`?

Yes. If locking is part of the real workload, benchmark it with shared state and realistic thread counts. Never strip out `synchronized` just to "make the benchmark faster."

### 30.5. Is using virtual threads inside JMH valid?

Yes, when it matches the research question and the benchmark method properly awaits work completion. Keep in mind that JMH worker threads and virtual threads spawned by the benchmark belong to different layers; measure task lifecycles and completion within the right scope.

### 30.6. Why was the new benchmark fast while production didn't speed up?

Amdahl's Law, cache behavior, allocations, queues, I/O, GC, mismatched inputs, or even a benchmark where the JIT eliminated work can explain it. Inspect production profiles and compare workloads.

### 30.7. Why do two runs of the exact same source produce different scores?

JIT compilation choices, GC timing, OS scheduling, CPU frequency, thermals, OS page cache, runtime flags, and host noise all vary. Use multiple forks, record environment state, and investigate large swings.

## 31. Hands-On Exercises

### Exercise 1: Catching dead-code elimination

Write two benchmarks calling a pure computation: one discards the result, the other returns it. Run multiple forks and compare scores.

**Question:** Why does a tiny `ns/op` score fail to prove an algorithm is fast?

### Exercise 2: Sweeping array sizes

Extend `ArraySumBenchmark` with `@Param({"16","256","4096","65536","1048576"})`. Keep inputs and outputs equivalent, and measure both `for` and `Stream`.

**Question:** Which sizes show cache-boundary transitions? Do trends shift across CPUs?

### Exercise 3: Comparing shared state

Run `CounterContentionBenchmark` with 1, 2, 4, and 8 threads. Record CPU quotas and SMT settings.

**Question:** What do throughput changes reveal about contention? Are `LongAdder` and `AtomicLong` interchangeable for all consistent-read requirements?

### Exercise 4: Controlled sort measurement

Create sorting benchmarks using two input policies: copying a fresh array inside the timed method vs. resetting in `@Setup(Level.Invocation)`.

**Question:** How do the two benchmarks measure different work? Why can preparing inputs still perturb caches and GC?

### Exercise 5: Adding a profiler

Run a benchmark with and without `-prof gc`, saving both outputs. Compare latency, `B/op`, and GC activity.

**Question:** Why might an option with lower `B/op` still not retain less RAM?

### Exercise 6: Writing a reproducible report

Archive raw JSON, JDK version, JMH version, CPU/OS, JVM flags, command line, seed, and commit hash. Have someone else rerun it on a different machine and analyze the limits of comparing across hosts.

## 32. Checklist Before Trusting a JMH Score

- [ ] Specific measurement question and clear primary metric?
- [ ] Both implementations satisfy the exact same business contract?
- [ ] Inputs match the workload and use `@Param` where needed?
- [ ] Computation results are returned or consumed?
- [ ] Checked for DCE and constant-folding hazards?
- [ ] Avoided uncontrolled multi-million-iteration inner loops to "amortize overhead"?
- [ ] `@State` uses the right sharing scope?
- [ ] State does not mutate unintentionally across invocations?
- [ ] `@Setup` uses the proper level without hiding real costs?
- [ ] Warm-up is long enough for scores to stabilize?
- [ ] Measurement has enough iterations/duration and multiple forks?
- [ ] Mode and units match the question without confusing throughput and latency?
- [ ] Thread count, group roles, and CPU quotas documented?
- [ ] No logging, debugging, forced GC, or uncontrolled profilers on the timed path?
- [ ] Allocation/GC checked when allocations occur?
- [ ] OS/CPU/JDK/GC/heap controlled or recorded?
- [ ] Checked variance across forks and iterations?
- [ ] Did not treat a small `Error` as proof of benchmark validity?
- [ ] Raw results, benchmark command, and source revision archived?
- [ ] Defined practical significance threshold?
- [ ] Validated with load tests/profilers before claiming production impact?
- [ ] All reported numbers are actual measurements, never illustrative figures?

## 33. Summary

- **JMH** is OpenJDK's benchmarking harness, not a class bundled in every JDK. Use the official archetype to configure code generation and packaging cleanly.
- **Choose workload and metric first**, rather than picking annotations arbitrarily and extrapolating afterward.
- **Warm-up, measurement, and forks** serve distinct purposes; enough samples tame variance without removing every environmental factor.
- **Dead-code elimination, constant folding, and loop optimizations** can make a flawed benchmark appear astonishingly fast.
- **Return results or use `Blackhole`** to ensure observable work while verifying the code measures the true business operation.
- **`@State`, `@Param`, and `@Setup`** govern inputs, sharing, lifecycles, and representativeness.
- **Throughput, AverageTime, SampleTime, and SingleShotTime** answer different questions; never mix units.
- **GC, CPU/caches, OS scheduling, and container quotas** influence results, especially across multiple threads.
- **Low `Error` is not enough** to prove validity; check correctness, inputs, compiler optimizations, and cross-fork stability.
- **Microbenchmarks never replace production profiling or load tests.** Use them for narrow, controlled questions, then validate at the system level.
- **Archive metadata and raw results** so performance claims remain verifiable and reproducible.

## 34. Official References and Source Materials

- [OpenJDK — Java Microbenchmark Harness (JMH)](https://github.com/openjdk/jmh)
- [OpenJDK JMH README — Setup, Build, and Execution Guide](https://github.com/openjdk/jmh/blob/master/README.md)
- [OpenJDK JMH Samples — Official Examples](https://github.com/openjdk/jmh/tree/master/jmh-samples/src/main/java/org/openjdk/jmh/samples)
- [JMHSample_03_States — State Sharing Scopes](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_03_States.java)
- [JMHSample_08_DeadCode — Dead-Code Elimination](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_08_DeadCode.java)
- [JMHSample_09_Blackholes — Consuming Results](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_09_Blackholes.java)
- [JMHSample_11_Loops — Pitfalls with Loops](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_11_Loops.java)
- [JMHSample_22_FalseSharing — Multi-Threaded Performance](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_22_FalseSharing.java)
- [Maven Central — JMH Core](https://central.sonatype.com/artifact/org.openjdk.jmh/jmh-core)
- [Maven Central — JMH Java Archetype](https://central.sonatype.com/artifact/org.openjdk.jmh/jmh-java-benchmark-archetype)
- [Java SE 27 — `System.nanoTime`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html#nanoTime())
- [Java SE 27 — Java Flight Recorder](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.jfr/module-summary.html)
- [Java SE 27 — The `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
