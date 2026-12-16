# Comparing Sequential Stream, Parallel Stream, and Loops by Measurement

When processing a dataset in Java, three implementations are commonly compared: **a `for` loop**, **a sequential Stream**, and **a parallel Stream**. Loops allow direct step-by-step control, sequential Streams describe a data transformation pipeline via higher-order operations, and `parallel()`/`parallelStream()` let the runtime partition work across workers.

Which one is faster? There is no single universal ranking across all programs. The result depends on **input size, computation per element, source type, boxing, CPU core count, memory layout, split/combine overhead, JVM state, resource contention, and implementation details**. Looking merely at whether code looks "functional" or "imperative" is insufficient to decide.

In this hands-on practice, we do not search for an absolute winner. We design a **controlled experiment**, verify that all three implementations uphold **the same data contract**, use **JMH** to measure and analyze results without fabricating numbers, and then vary computation load, size, and multithreaded concurrency to understand **when parallelization helps, when it wastes resources, and when it endangers correctness**.

This lesson belongs to the **Hands-On Practice** chapter of the `FUNCTIONAL_PROGRAMMING` module. The guiding principles are **pure functions**, data left unmutated during processing, composable transformations, reducers satisfying proper algebraic laws, and a clear boundary between computation and measurement/logging/I/O. Code uses **Java 17**; JMH is a **benchmarking library that must be added to a project**, not built into the JDK.

## Learning Objectives

Upon completing this lesson, you can:

1. Write three implementations solving **the exact same problem** with `for`, `stream()`, and `parallelStream()`.
2. Define the data contract: **values, ordering, overflow, mutability, errors, and side effects**.
3. Generate deterministic test data and verify the implementations produce **equivalent results** before measuring speed.
4. Understand pipeline setup overhead, task splitting, scheduling, combining partial results, CPU caches, GC, and boxing.
5. Configure a JMH benchmark with `@State`, `@Param`, `@Setup`, `@Benchmark`, warm-up, measurement, and forks.
6. Distinguish **average time**, **throughput**, **allocation B/op**, and **p95/p99 latency**, and know how each metric is interpreted.
7. Avoid flawed measurements caused by JVM warm-up, dead-code elimination, constant folding, overly small inputs, `println`, setup leaking into the measured region, and unintended contention.
8. Analyze the difference between **one request using a parallel Stream** and **many concurrent requests**.
9. Identify reducers/callbacks unsuitable for parallel execution and avoid shared mutable accumulators.
10. Build an honest benchmark report table drawing conclusions strictly from measured and verified results.
11. Choose an approach based on **workload, SLOs, and clarity**, rather than prejudice about "functional being fast/slow".
12. Extend the experiment independently and evaluate options on realistic workloads.

## 1. Experiment Questions and Hypotheses to Verify

Base problem: given a `long[]` of non-negative integers. For each element \(x\), apply a pure integer transformation \(f(x)\), then compute:

\[
S=\sum_{i=0}^{n-1}f(x_i).
\]

All three implementations will use the **exact same transformation `f`**, the same source data, and the same summation rule. They **do not mutate inputs**, do not read clocks or network, do not log mid-pipeline, and do not depend on external mutable state.

We vary two parameters:

- `size`: number of elements in the array, modeling small/medium/large datasets.
- `rounds`: number of computation rounds of `f` per element, modeling light and CPU-heavy per-element work.

Three hypotheses **to verify through measured data, not pre-decided conclusions**:

1. **Small/light workload:** Stream setup and task-splitting overhead may be large relative to computation; loops may compete strongly.
2. **Large/CPU-heavy workload:** parallelism may utilize multiple cores when CPU resources are free and operations are independent.
3. **Concurrent load:** parallel Streams across many simultaneous requests sharing CPU/worker pools can worsen throughput or p99 even when faster in a single-request benchmark.

Do not assume beforehand that "parallel is guaranteed to scale by core count" or "loops are always faster than Streams". Those are the experiment's questions.

### 1.1. Expected Outcomes After Practice

At minimum, produce:

- Code verifying that all three implementations return identical values.
- A runnable JMH benchmark inside a JMH-configured project.
- Results across **multiple dataset sizes and two per-element cost levels**.
- Environment notes (JDK, CPU, memory, JVM/JMH options).
- A metrics table sourced from actual measurements, with no fabricated numbers.
- Conditional conclusions: "Under this configuration and workload, approach A outperforms on metric B", without inflating results into universal truth.

## 2. Define the Contract Before Optimizing

We specify:

| Aspect | Contract |
| --- | --- |
| Source | `long[]` with \(n\ge 0\) elements, unmutated during computation |
| Source values | Each element lies from 0 to 9,999 in the experiment dataset |
| Transformation | `transform(long,int)` is pure: same inputs, same result |
| Rounds | `rounds` is a positive integer; benchmarks use 1 and 32 |
| Result range | `transform` returns values from 0 to \(2^{31}-1\) |
| Combine | Sum values using `long`, with experiment sizes small enough to prevent overflow |
| Output | A single `long`, independent of worker completion order |
| Side effects | No I/O, no logging during measurement, no array mutation |
| Errors | Valid setup inputs; validated prior to benchmarking |

With at most 1,000,000 elements:

\[
0\le S\le 1{,}000{,}000(2^{31}-1)
< 2^{63}-1.
\]

Therefore, within the **chosen measurement domain**, integer addition does not overflow; grouping partial sums in different orders yields **the exact same mathematical value**. If expanding `size` past this limit or changing the function to negative/large values, recheck this assumption.

### 2.1. Why Not Use `double` for the First Benchmark?

Floating-point numbers have **rounding error** and addition may not be strictly associative:

```java
double a = 1.0e16;
double b = -1.0e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
```

Changing element grouping under parallel execution can alter low-order bits. Choosing non-overflowing `long` gives **a simple exact equality oracle**. That does not mean parallelism never works with floats; it simply requires an **error tolerance policy** and appropriate tests for those problems.

### 2.2. Why Use `long[]` Instead of `List<Long>`?

Because the initial goal is measuring **orchestration overhead** on a relatively clean CPU-bound workload, `long[]` avoids introducing `Long` boxing/unboxing and `List` representation differences. A separate experiment will compare `List<Long>` to observe **source-representation differences**, rather than mixing every variable into one measurement.

## 3. All Three Implementations Must Compute the Same Function

The transformation function is kept simple while allowing compute intensity to scale via `rounds`:

```java
static long transform(long value, int rounds) {
    long x = value;
    for (int r = 0; r < rounds; r++) {
        x = (x * 1_664_525L + 1_013_904_223L)
            & 0x7fff_ffffL;
    }
    return x;
}
```

This is a **synthetic mathematical transformation** serving as a controlled CPU load, **not cryptography, a secure RNG, or a business algorithm**. For `rounds > 0`, every result fits in an unsigned 31-bit range; `long` easily holds intermediate multiplications/additions under these bounds. The function reads no global state and mutates no input.

### 3.1. `for` Loop

```java
static long loop(long[] values, int rounds) {
    long total = 0L;
    for (long value : values) {
        total += transform(value, rounds);
    }
    return total;
}
```

A single linear pass. Allocates no Stream objects in source code, though JVM/JIT optimizations or actual costs may vary by compilation and workload.

### 3.2. Sequential Stream

```java
import java.util.Arrays;

static long sequentialStream(long[] values, int rounds) {
    return Arrays.stream(values)
        .map(value -> transform(value, rounds))
        .sum();
}
```

`Arrays.stream(long[])` returns a `LongStream`, so `map` operates on primitive `long`. Callbacks describe data transformations, and `sum` is the terminal reduction.

### 3.3. Parallel Stream

```java
import java.util.Arrays;

static long parallelStream(long[] values, int rounds) {
    return Arrays.stream(values)
        .parallel()
        .map(value -> transform(value, rounds))
        .sum();
}
```

`parallel()` switches the Stream mode to permit the runtime to split data into tasks; it **does not guarantee spawning a separate thread per element**. `sum` combines partial results; array inputs and pure transformations suit range splitting well, though actual effectiveness still depends on size, work per element, and available resources.

### 3.4. Initial Comparison Table

| Criterion | `for` | Sequential Stream | Parallel Stream |
| --- | --- | --- | --- |
| Processing order | Sequential along array | Sequential by encounter order | Multiple slices may run concurrently |
| Workers executing elements | Calling thread | Typically calling thread | Multiple workers when beneficial/available |
| `long` aggregation | Accumulate in local variable | `LongStream.sum()` | Partial sums + combine |
| Correct under above contract | Yes | Yes | Yes |
| Coordination overhead | No Stream pipeline | Stream machinery | Splitting/combining and scheduling |
| CPU scaling | Single-threaded per call | Single-threaded per call | Can utilize multiple cores |
| Readability | Explicit | Concise transformation pipeline | Concise pipeline, more complex runtime behavior |

**There is no "fastest" column yet.** Only benchmarks support timing claims for a specific configuration.

## 4. Java 17 Program to Verify Correctness Before Measuring

Create `StreamLoopCorrectnessDemo.java` below. It is a **standalone Java program**, requiring no JMH. Its purpose is verifying that all three implementations return identical values across `size`/`rounds` combinations, not timing them as a benchmark.

```java
import java.util.Arrays;

public final class StreamLoopCorrectnessDemo {
    private StreamLoopCorrectnessDemo() {}

    static long[] makeData(int size) {
        if (size < 0) {
            throw new IllegalArgumentException("Negative size");
        }
        long[] data = new long[size];
        for (int i = 0; i < size; i++) {
            data[i] = i % 10_000L;
        }
        return data;
    }

    static long transform(long value, int rounds) {
        if (rounds <= 0) {
            throw new IllegalArgumentException("Invalid rounds");
        }
        long x = value;
        for (int r = 0; r < rounds; r++) {
            x = (x * 1_664_525L + 1_013_904_223L)
                & 0x7fff_ffffL;
        }
        return x;
    }

    static long loop(long[] data, int rounds) {
        long total = 0L;
        for (long value : data) {
            total += transform(value, rounds);
        }
        return total;
    }

    static long sequential(long[] data, int rounds) {
        return Arrays.stream(data)
            .map(value -> transform(value, rounds))
            .sum();
    }

    static long parallel(long[] data, int rounds) {
        return Arrays.stream(data)
            .parallel()
            .map(value -> transform(value, rounds))
            .sum();
    }

    static void check(int size, int rounds) {
        long[] data = makeData(size);
        long[] before = data.clone();

        long expected = loop(data, rounds);
        long sequentialValue = sequential(data, rounds);
        long parallelValue = parallel(data, rounds);

        if (expected != sequentialValue ||
            expected != parallelValue) {
            throw new AssertionError(
                "Mismatch: size=" + size
                    + ", rounds=" + rounds
                    + ", loop=" + expected
                    + ", sequential=" + sequentialValue
                    + ", parallel=" + parallelValue
            );
        }
        if (!Arrays.equals(before, data)) {
            throw new AssertionError("Input was mutated");
        }

        System.out.println(
            "PASS size=" + size
                + ", rounds=" + rounds
                + ", total=" + expected
        );
    }

    public static void main(String[] args) {
        int[] sizes = {0, 1, 10, 1_000, 100_000, 1_000_000};
        int[] roundCounts = {1, 32};

        for (int size : sizes) {
            for (int rounds : roundCounts) {
                check(size, rounds);
            }
        }
        System.out.println("ALL CHECKS PASSED");
    }
}
```

### 4.1. Running the Verification Program

With **JDK 17** on PATH, in the directory containing the file, run:

```bash
javac StreamLoopCorrectnessDemo.java
java StreamLoopCorrectnessDemo
```

Expected output is lines starting with `PASS` ending with `ALL CHECKS PASSED`. **Never use millisecond timings from one run of `main` to conclude which is faster**; this program is not a controlled performance benchmark.

### 4.2. Why Must Correctness Tests Run First?

If `parallel` returns a different result from `loop`, timing comparisons are meaningless because the two implementations **are not doing the same work**. Common bugs to catch early:

- Sharing one mutable accumulator across multiple workers.
- Using a non-associative combining operator.
- Switching exact arithmetic to overflowing arithmetic.
- Dropping elements via filter/limit.
- Altering order when output is an ordered `List`.
- Turning source errors into `0` or an empty list.

In this experiment, all three return a `long` and `transform` outputs are always non-negative; proving the sum bound over `size` ensures addition never overflows in the measured domain.

## 5. Fairness in Measurement Means Fairness of Contract

Two snippets can look similar yet perform different work:

```java
// A: square then sum.
long a = Arrays.stream(data).map(x -> x * x).sum();

// B: count elements only.
long b = Arrays.stream(data).count();
```

`count()` on a sized source can compute the result **without running the mapper**, so B is not an equivalent optimization of A. Likewise:

- Comparing a `for` loop over `long[]` against a Stream over `List<Long>` introduces boxing.
- Running sequentially in memory while parallelizing calls to I/O changes both workload and resource contention.
- `parallelStream().forEach(System.out::println)` measures console overhead and output contention as well.
- One version skipping validation/overflow while another keeps them has **two different contracts**.
- Version A computing an unused value while B stores/uses it lets the compiler optimize differently.

### 5.1. The "Change Only One Variable" Rule

In the main benchmark, keep the **same array, same `transform`, same summation, and same result**. Change only the execution strategy:

```text
          deterministic long[] data
                     |
       +-------------+-------------+
       |             |             |
       v             v             v
      for()      stream().map    parallel().map
       |             |             |
       v             v             v
     long sum      long sum      long sum
       |             |             |
       +-------------+-------------+
                     |
              assert equality
                     |
              JMH measurement
```

Only after establishing the baseline should extended experiments swap one variable at a time: **primitive vs boxed**, **ordered vs unordered**, **memory locality**, **light/heavy CPU work**, or **multi-request contention**.

### 5.2. Separate Setup Work from Benchmark Work

Allocating a 1-million-element array has a cost. If your goal is measuring **allocation + processing end-to-end**, measure setup too. Here, however, the goal is comparing **traversal and aggregation over existing data**; hence array creation lives in `@Setup` outside the timed section. If variant A constructs data inside the benchmark while variant B uses prebuilt data, the measurement is unfair.

### 5.3. Results Must Be Consumed

If you write:

```java
// Manual benchmark anti-pattern:
for (int i = 0; i < 100_000; i++) {
    expensivePureFunction(data);
}
```

without using the return value, the JIT can eliminate or hoist the work if it proves no observable effect occurs. JMH handles this by **consuming benchmark return values** or via `Blackhole`. In our main benchmark, every method **returns `long`** for the harness to consume.

## 6. Why Not Use `System.nanoTime()` as the Primary Measurement?

A tempting naive approach:

```java
long begin = System.nanoTime();
long total = sequentialStream(data, rounds);
long elapsed = System.nanoTime() - begin;
System.out.println("elapsed=" + elapsed);
```

This snippet **can be used for coarse observation or diagnostics**, yet it is insufficient as a trustworthy microbenchmark for optimization decisions:

- **JIT warm-up:** the JVM may not have compiled hot methods optimally on early runs; later invocations have different profiles.
- **Class loading and initialization:** class-loading cost can pollute early timings.
- **Dead-code elimination:** unused results may cause the compiler to drop the calculation.
- **Constant folding and hoisting:** fixed data, loop structure, or improper setup can let the compiler optimize unexpectedly.
- **GC and allocation:** a single run may happen to include or miss a GC pause.
- **CPU scheduling:** background processes, power management, thermals, and frequency scaling introduce noise.
- **Timer resolution/overhead:** for very short operations, measurement overhead itself can be significant.
- **Fairness:** one measurement may accidentally include input creation while another does not.

`System.nanoTime()` merely returns a monotonic timestamp suitable for elapsed intervals; **it does not solve JVM benchmarking traps**. A hand-rolled warm-up loop still struggles to reproduce the sampling, forking, statistical reporting, and optimization guards of a dedicated harness.

### 6.1. What Role Does JMH Play?

**Java Microbenchmark Harness (JMH)** is a framework for designing and running JVM microbenchmarks. In this practice, JMH helps by:

1. Running **warm-up iterations** before recording data.
2. Running repeated **measurement iterations**.
3. Launching **separate forked JVMs** to reduce state carry-over within a single process.
4. Running multiple benchmarks under uniform measurement configuration.
5. Consuming return values to curb dead-code elimination.
6. Recording time, throughput, or other metrics per configured mode.
7. Attaching profilers to observe **allocation/GC**.

JMH does not eliminate all noise. CPU/heap/GC details must still be documented, representative data chosen, multiple runs taken as needed, and care exercised when extrapolating local results to production.

## 7. Setting Up a Dedicated JMH Environment for the Experiment

The steps below are **instructions for learners to execute**, not measurements taken while authoring this lesson.

### 7.1. Environment Prerequisites

- **JDK 17** installed; verify `java -version` and `javac -version`.
- **Apache Maven** if using the Maven project template.
- JMH `jmh-core` and annotation processor `jmh-generator-annprocess` configured in a dedicated benchmark project.
- Write permissions to the project directory and ability to run JVM benchmarks on the test machine.
- Avoid running heavy builds or background tasks while capturing comparative numbers.

Keep the benchmark separate from production applications so loggers, database pools, web frameworks, or service configs do not distort the core question.

### 7.2. Creating a Project from the JMH Archetype

Example Maven command using the JMH archetype. `1.37` is an **illustrative released version**, not a claim of "latest version"; in real projects use your team's approved version:

```bash
mvn archetype:generate \
  -DinteractiveMode=false \
  -DarchetypeGroupId=org.openjdk.jmh \
  -DarchetypeArtifactId=jmh-java-benchmark-archetype \
  -DarchetypeVersion=1.37 \
  -DgroupId=example \
  -DartifactId=stream-loop-jmh \
  -Dversion=1.0-SNAPSHOT \
  -Dpackage=example
```

Trailing `\` characters are **Bash** line continuations. In PowerShell or CMD, run as a **single line** or use that shell's valid continuation syntax; do not paste `\` literally into PowerShell.

The generated template contains sample code and build config. Check the Java toolchain, plugin versions, benchmark package, and build setup before running. In offline environments, use internally mirrored JMH artifacts per project policy.

### 7.3. Directory Structure

```text
stream-loop-jmh/
  pom.xml
  src/
    main/
      java/
        example/
          StreamComparisonBenchmark.java
```

`StreamLoopCorrectnessDemo.java` in section 4 runs standalone using the JDK for correctness verification. `StreamComparisonBenchmark.java` in section 8 requires **a project with JMH dependencies and annotation processing**; it cannot be compiled solely via `javac` on the JDK classpath.

### 7.4. Why Not Put Benchmarks Inside Regular JUnit Tests?

JUnit is well suited to **asserting correct behavior**. However, fast unit tests lack proper warm-up, forking, and sampling for microsecond-level conclusions. Keep **two separate verification layers**:

```text
Correctness tests:
  input -> loop/stream/parallel -> assert same result

Performance benchmarks:
  correct implementations -> JMH -> measures with context
```

If benchmark numbers contradict expectations, do not rush to tweak code; check **workload equivalence**, JMH setup, result consumption, element counts, and sources of noise first.

## 8. Complete JMH Benchmark for All Three Approaches

Create `src/main/java/example/StreamComparisonBenchmark.java`. This class is self-contained with data setup, transformation, and all three implementations so it can be copied directly into the JMH project above:

```java
package example;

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
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 3, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(2)
public class StreamComparisonBenchmark {

    @Param({"1000", "100000", "1000000"})
    public int size;

    @Param({"1", "32"})
    public int rounds;

    private long[] data;

    @Setup(Level.Trial)
    public void setup() {
        data = new long[size];
        for (int i = 0; i < size; i++) {
            data[i] = i % 10_000L;
        }

        // Contract: all three implementations must yield identical results.
        long expected = loop(data, rounds);
        long sequential = sequential(data, rounds);
        long parallel = parallel(data, rounds);
        if (expected != sequential || expected != parallel) {
            throw new IllegalStateException(
                "Mismatched results during JMH setup"
            );
        }
    }

    private static long transform(long value, int rounds) {
        if (rounds <= 0) {
            throw new IllegalArgumentException("Invalid rounds");
        }
        long x = value;
        for (int r = 0; r < rounds; r++) {
            x = (x * 1_664_525L + 1_013_904_223L)
                & 0x7fff_ffffL;
        }
        return x;
    }

    private static long loop(long[] values, int rounds) {
        long total = 0L;
        for (long value : values) {
            total += transform(value, rounds);
        }
        return total;
    }

    private static long sequential(long[] values, int rounds) {
        return Arrays.stream(values)
            .map(value -> transform(value, rounds))
            .sum();
    }

    private static long parallel(long[] values, int rounds) {
        return Arrays.stream(values)
            .parallel()
            .map(value -> transform(value, rounds))
            .sum();
    }

    @Benchmark
    public long forLoop() {
        return loop(data, rounds);
    }

    @Benchmark
    public long streamSequential() {
        return sequential(data, rounds);
    }

    @Benchmark
    public long streamParallel() {
        return parallel(data, rounds);
    }
}
```

### 8.1. Explaining Every Annotation

| Annotation | Role in this lesson | Key takeaway |
| --- | --- | --- |
| `@State(Scope.Thread)` | Gives each JMH worker its own benchmark state | Data is not shared **across JMH invocation threads** via `data` |
| `@Param` | Generates `size × rounds` combinations | Separate measurements per combination |
| `@Setup(Level.Trial)` | Builds data and verifies equality prior to measurement iterations | Setup cost is **excluded from `@Benchmark` invocations** |
| `@Benchmark` | Marks a benchmark method | Returns `long` so JMH consumes it |
| `@Warmup` | Number of JVM warm-up iterations | Warm-up numbers are excluded from final score |
| `@Measurement` | Number of timed iterations | JMH aggregates measurement statistics |
| `@Fork(2)` | Runs benchmarks in separate JVM forks | Reduces sensitivity to one process/JIT profile |
| `@BenchmarkMode(Mode.AverageTime)` | Measures average time per operation | Not a direct measure of endpoint p99 |
| `@OutputTimeUnit(MICROSECONDS)` | Displays `us/op` | Never infer without checking units |

`Scope.Thread` gives each JMH worker thread **its own array**. However, it does **not** confine `parallelStream()` to run solely on that thread: parallel tasks can execute on the JVM's shared worker pool. Keep this in mind when experimenting with multiple JMH threads.

### 8.2. Why Verify Equality Again Inside Setup?

A benchmark is meaningful only when all three methods perform **the same task**. `setup()` runs a check once per `size/rounds` trial configuration. It does not replace the correctness demo or property tests, yet reduces the risk of unknowingly benchmarking a broken edit.

### 8.3. Why Treat `long[]` as Immutable During Measurement?

Although `long[]` **is a mutable type**, here `data` is created in `@Setup` and only read afterward, never exposed for mutation. No per-element synchronization is needed because **there are no writers during measurement**. This prevents injecting an unrelated race condition into concurrency measurements.

### 8.4. Do All Three Really Compute Identical `transform` Work?

All three call the exact same `transform(value, rounds)` helper and sum every result. The compiler may inline or optimize loops and Streams differently, which is precisely part of the execution difference we wish to measure. Avoid customizing helpers for only one variant (e.g., removing the `rounds` check in parallel), as that breaks fairness.

### 8.5. Experiment Limitations

This is an **in-memory array CPU benchmark**, not representative of web services, SQL, HTTP, or I/O-bound tasks. We measure only synthetic math work. Once arrays exceed CPU cache capacity, memory bandwidth effects may dominate; when input values are regular/predictable, branch prediction and JIT behavior can differ from production. **Expand data distributions** after establishing the baseline.

## 9. Running JMH and Collecting Comparable Results

In a properly configured Maven JMH project, build and run the benchmark:

```bash
mvn clean verify

java -jar target/benchmarks.jar StreamComparisonBenchmark \
  -bm avgt \
  -tu us \
  -t 1 \
  -prof gc \
  -rf json \
  -rff results-one-thread.json
```

Key flags:

- `StreamComparisonBenchmark`: selects benchmarks in this class.
- `-bm avgt`: **average time** mode.
- `-tu us`: output time unit in **microseconds**.
- `-t 1`: one **JMH invocation thread** (does not prevent parallel Streams from using extra workers).
- `-prof gc`: collects GC/allocation metrics where supported by JVM/profiler.
- `-rf json` and `-rff ...`: exports JSON reports for archiving, analysis, and comparison.

Warm-up, measurement, and fork counts come from annotations and can be overridden for custom experiments. **Do not run in IDE debug mode or alongside heavy builds** and then treat results as production-representative.

If your archetype produces a JAR named something other than `target/benchmarks.jar`, run the **actual executable JMH jar built**, without guessing paths. Depending on your shell, keep commands on one line or use that shell's line continuation; `\` here illustrates Bash syntax.

### 9.1. Benchmark Configuration Table

| Variable | Illustrative value | Rationale |
| --- | --- | --- |
| `size` | 1,000, 100,000, 1,000,000 | Observe overhead-dominated vs compute-heavy regimes |
| `rounds` | 1, 32 | Two per-element CPU intensity levels |
| Invocation threads | 1 | Establish single-caller baseline first |
| Warm-up | 3 iterations × 1s | Allow JIT compilation to stabilize |
| Measurement | 5 iterations × 1s | Gather multiple samples instead of one data point |
| Fork | 2 | Obtain independent JVM trials |
| Mode | `avgt` | Compare average time per operation |
| Profiler | `gc` | Observe allocation and GC behavior |

This is a **practical starter configuration**, not universal optimal parameters for every machine. These numbers describe **how we measure**, not measured runtimes or benchmark outcomes.

### 9.2. Beware Noise on Tiny Benchmarks

At `size=1000` and `rounds=1`, total work is tiny. Pipeline setup and scheduling overhead can dominate; when differences are small, stable runs and ample samples matter even more. Do not round prematurely or declare a winner based on a few fluctuating `us/op`.

### 9.3. Separating Single-Thread from Multi-Request Benchmarks

To test multiple JMH invocation threads:

```bash
java -jar target/benchmarks.jar StreamComparisonBenchmark \
  -bm thrpt \
  -t 4 \
  -prof gc \
  -rf json \
  -rff results-four-threads.json
```

Now the question shifts to: **how many invocations complete per unit time under contention?** With `streamParallel`, each invocation can split tasks into a shared worker pool, causing **oversubscription or contention**. Never divide `-t 4` results by `-t 1` expecting linear scalability without accounting for total workers, cores, and load.

### 9.4. Changing Measurement Mode Without Changing Contracts

`-bm thrpt` and `-bm avgt` report **different metrics**. Never mix units when ranking approaches. An operation achieving high batch throughput can still exhibit poor p99 latency under live contention. Conclusions must stay tied to **metric and environment**.

## 10. Reading JMH Output Without Rushing to Pick a Winner

A JMH report in `avgt` mode typically has columns like:

```text
Benchmark                         (size) (rounds)  Mode  Cnt  Score  Error  Units
example.StreamComparisonBenchmark.forLoop     ...      ...   avgt   ...    ...    ...   us/op
example.StreamComparisonBenchmark.streamSequential ... ... avgt ... ... ... us/op
example.StreamComparisonBenchmark.streamParallel   ... ... avgt ... ... ... us/op
```

The `...` placeholders mark **where real JMH output appears**, **not pre-existing numbers**. Column names and formatting vary by JMH version, mode, and profiler.

### 10.1. Key Columns

| Column | Interpretation | Common misreading |
| --- | --- | --- |
| `Benchmark` | Method being measured | Ignoring names and comparing different algorithms |
| `size`/`rounds` | Parameter combination | Comparing methods across mismatched workloads |
| `Mode` | `avgt` vs `thrpt`, etc. | Comparing scores across different modes directly |
| `Cnt` | Number of aggregated measurement samples | Confusing with element count |
| `Score` | Estimated aggregate statistic | Treating as an absolute speed without context |
| `Error` | Uncertainty margin reported by JMH | Ignoring when differences are tiny |
| `Units` | `us/op`, `ops/s`, etc. | Assuming smaller always means better |

In `Mode.AverageTime`, **lower** typically means less time per invocation on average. In `Mode.Throughput`, **higher** typically means more operations completed per unit time. These are two ways of summarizing measurements, not the sole quality bar of a system.

### 10.2. Comparing Approaches Under Matching Parameters

Fill in a table **only after obtaining real measurements**:

| size | rounds | `forLoop` (us/op) | `streamSequential` (us/op) | `streamParallel` (us/op) | Notes |
| ---: | ---: | --- | --- | --- | --- |
| 1,000 | 1 | *fill from JMH* | *fill from JMH* | *fill from JMH* | Overhead may dominate |
| 100,000 | 1 | *fill from JMH* | *fill from JMH* | *fill from JMH* | Medium dataset |
| 1,000,000 | 1 | *fill from JMH* | *fill from JMH* | *fill from JMH* | May be memory bandwidth/cache bound |
| 1,000 | 32 | *fill from JMH* | *fill from JMH* | *fill from JMH* | Few elements, heavier math |
| 100,000 | 32 | *fill from JMH* | *fill from JMH* | *fill from JMH* | Substantial compute |
| 1,000,000 | 32 | *fill from JMH* | *fill from JMH* | *fill from JMH* | Heavy CPU load |

Never compare a `size=1,000` cell against a `size=1,000,000` cell to generalize about Streams: total work differs.

### 10.3. Computing Speedup in the Right Direction

When measuring **time**:

\[
\mathrm{Speedup}_{A\to B}
=\frac{\mathrm{time}(A)}{\mathrm{time}(B)}.
\]

For instance, comparing loop vs parallel:

\[
\mathrm{Speedup}_{\mathrm{loop}\to\mathrm{parallel}}
=\frac{T_{\mathrm{loop}}}{T_{\mathrm{parallel}}}.
\]

When the ratio is **greater than 1**, B is faster than A in average time/op **under that specific benchmark**. If the ratio hovers near 1 with wide error bars, do not declare a confident winner. Never extrapolate this ratio directly to **lower p99 latency** or **lower power consumption**, which are distinct metrics.

When measuring **throughput** under identical units and load configuration, the corresponding ratio is:

\[
\mathrm{ThroughputRatio}_{A\to B}
=\frac{\mathrm{throughput}(B)}{\mathrm{throughput}(A)}.
\]

### 10.4. Inspecting Spread Across Forks and Iterations

If two methods score close together, or one fork runs fast while another lags, investigate:

- Are other CPU tasks competing?
- Is CPU frequency throttling due to thermal or power policy?
- Do certain parameter combinations increase heap/GC pressure?
- Are JDK, thread count, and fork configuration identical?
- Is the benchmark dropping work or mutating inputs across invocations?
- For parallel, do core counts and task contention align?

Never cherry-pick "the fastest iteration" and present it as an option's true speed. Summarize data **methodically** alongside its variance.

## 11. Understanding the Cost of `parallelStream`

Parallel Streams introduce coordination overhead:

```text
                     long[] input
                          |
                    split ranges
                    /     |     \
                   v      v      v
                worker  worker  worker
                 map+sum map+sum map+sum
                   \      |      /
                    combine sums
                          |
                       long result
```

Suppose per-element compute cost is roughly \(c\), element count is \(n\), and effective parallel execution capacity is \(p\). A very rough mental model:

\[
T_{\mathrm{sequential}}\approx n c,
\]

\[
T_{\mathrm{parallel}}\approx
\frac{nc}{p} + T_{\mathrm{split}}
 + T_{\mathrm{schedule}} + T_{\mathrm{combine}}
 + T_{\mathrm{contention}}.
\]

This model is **not an exact millisecond predictor**: real execution involves memory bandwidth, cache misses, task skew, chunk sizes, JIT, and CPU affinity. It illustrates why when \(nc\) is small, overhead can outweigh parallel speedup.

### 11.1. The "Big Enough for Parallel" Threshold Depends on Work per Element

No universal rule like "always parallelize above 10,000 items" exists. If each element only adds one integer, \(n\) must be quite large to offset split/combine costs. If each item runs 32 compute rounds, the crossover point shifts.

That is why the benchmark varies **both `size` and `rounds`**. Treat each combination as its own workload.

### 11.2. Amdahl's Law: The Sequential Fraction Still Caps Speedup

If the inherently sequential fraction is \(s\) and the rest splits ideally across \(p\) workers, theoretical speedup is bounded by:

\[
\mathrm{Speedup}(p)
\le\frac{1}{s+(1-s)/p}.
\]

This serves as a **conceptual upper bound**, not a forecast for any given `parallelStream`. Due to overhead and contention, actual speedup can be lower—even **less than 1** (slower).

### 11.3. Chunk Sizes and Work Distribution

A `long[]` source splits smoothly into relatively balanced ranges. Yet with workloads varying drastically across items—e.g., one item taking 1 microsecond while another takes hundreds—load becomes imbalanced. If everything waits on one heavy branch, remaining workers sit idle.

Streams/ForkJoin include work-stealing mechanisms, yet **work uniformity and source splittability** still shape performance. Never assume `parallel()` keeps every core 100% utilized.

### 11.4. Core Count Is Not a Promise of Speedup

Having multiple logical cores does not mean a CPU-bound program achieves speedup equal to logical core count. Reasons include:

- Sequential segments and coordination overhead.
- Logical threads (hyperthreading/SMT) sharing physical execution units.
- Limited memory bandwidth and cache capacity.
- Other OS processes consuming CPU.
- GC pauses and runtime scheduling costs.
- Skewed per-item work keeping workers unevenly busy.

Therefore measure under **your target system's actual load**, rather than picking `parallelStream` merely because a machine has many cores.

## 12. A Single-Request Benchmark Differs from Multi-Request Benchmarks

Suppose a service handles hundreds of concurrent requests. Each request has 100,000 items, processed either sequentially by one worker or fanned out via parallel Streams.

In a **single-request** test, parallel execution exploits idle cores. Under **many concurrent requests**, the HTTP worker pool already provides concurrency; if each request fans out further onto a shared pool, the CPU can suffer:

- Too many runnable tasks (**oversubscription**).
- Jittery latency from CPU time-slicing.
- Rising fork/join overhead.
- Memory bandwidth and cache thrashing.
- Degraded p99 even when single-invocation average time looked good.

### 12.1. What Do `-t 1` and `-t 4` Measure in JMH?

`-t 1` tells JMH to run **one benchmark invocation thread**; `streamParallel` may still use multiple workers inside that invocation.

`-t 4` tells JMH to run **four invocation threads** concurrently. If each invocation uses `parallelStream`, total concurrent tasks multiply, and all four invocations contend for the same CPU pool.

Thus:

```text
1 invocation * 1 sequential flow
    DIFFERS FROM
1 invocation * many parallel tasks
    DIFFERS FROM
4 invocations * each sequential
    DIFFERS FROM
4 invocations * each parallel
```

These are **four distinct workloads**, not four ways of measuring the same quantity.

### 12.2. `ForkJoinPool.commonPool` and Control Limits

Parallel Streams rely on Fork/Join machinery, typically associated with the JVM's **common pool**. Across contexts and runtime versions, execution details and interaction with the calling thread's pool can be subtle; do not rely on thread names or assume deterministic pool control solely from calling `parallel()`.

For services with strict **concurrency budgets**, explicit orchestration (dedicated executors, bounded concurrency, backpressure) can be easier to control. To diagnose slowness, use proper profilers, thread dumps, or tracing allowed in your environment; never insert `System.out.println` per element inside a benchmark.

### 12.3. Throughput and Tail Latency Can Pull in Opposite Directions

An approach achieving high batch throughput by saturating all cores for bursts can delay concurrent small requests. For interactive services, acceptance criteria often include **p95/p99 latency, timeout rate, and CPU headroom**, not just one microbenchmark score.

## 13. Measuring Allocation and GC: Faster Time Does Not Mean Fewer Resources

With `-prof gc`, JMH reports metrics such as allocation rate and **normalized allocation per operation**, typically labeled `gc.alloc.rate.norm` where supported by the profiler/JDK.

### 13.1. Practical Questions to Inspect

- Does `forLoop` allocate any large containers per invocation?
- Does the sequential Stream incur auxiliary allocations?
- Does the parallel Stream allocate extra task-splitting objects?
- At large `size`, is latency dominated by CPU math or array read bandwidth?
- Does changing `rounds` cause **transform cost** to dwarf Stream setup overhead?
- Under concurrent invocations, does GC become a bottleneck?

Do not assume "Streams always allocate tons of objects" purely from syntax. The JIT can inline or scalar-replace allocations under favorable conditions. Conversely, allocating intermediate lists or boxing millions of elements creates substantial allocation pressure.

### 13.2. `LongStream` Differs from `Stream<Long>`

Two styles:

```java
import java.util.Arrays;
import java.util.List;

long[] primitive = {1L, 2L, 3L};
List<Long> boxed = List.of(1L, 2L, 3L);

long a = Arrays.stream(primitive)
    .map(x -> x * x)
    .sum();

long b = boxed.stream()
    .mapToLong(Long::longValue)
    .map(x -> x * x)
    .sum();
```

They return the same value here, yet `List<Long>` has different representation and boxing. Benchmarking `long[]` against `List<Long>` mixes **execution strategy with source representation**. Compare storage layouts only in a **dedicated experiment** with matching semantics and setup.

### 13.3. If the Output Must Be a `List`, Do Not Compare Against a Sum

`Arrays.stream(data).map(...).toList()` does not exist directly on `LongStream`; `boxed().toList()` allocates wrappers and collections per contract. Never compare a loop **summing primitive `long`** against a Stream **allocating `List<Long>`** and blame syntax for the entire gap.

### 13.4. Peak Heap and Retained Heap Differ from B/op

A computation can allocate rapidly yet create only short-lived objects; a cache can have low B/op allocation yet **retain long-lived objects**, driving up peak heap. `-prof gc` helps measure allocation churn, whereas studying **live set and retention** typically requires heap metrics and application profiling.

That is why decisions never rely on one score column alone.

## 14. Common Measurement Mistakes and How to Fix Them

A benchmark can print attractive numbers while measuring something entirely unintended. Below are practical anti-patterns.

### 14.1. Including Data Creation in Only One Variant

```java
// Anti-pattern if the goal is measuring traversal only:
// @Benchmark
// public long stream() {
//     long[] data = makeData(1_000_000);
//     return Arrays.stream(data).map(this::work).sum();
// }
//
// @Benchmark
// public long loop() {
//     return loop(prebuiltData);
// }
```

The Stream variant measures **array creation too**; the loop does not. Fix by moving `makeData` into `@Setup` for both, or redefine the goal to benchmark **the full lifecycle** identically for both.

### 14.2. Running Once on a Freshly Started JVM

```java
// Anti-pattern:
// long t0 = System.nanoTime();
// computeWithStream(data);
// long t1 = System.nanoTime();
// computeWithLoop(data);
// long t2 = System.nanoTime();
// System.out.println((t1-t0) + " vs " + (t2-t1));
```

Both measurements experience different JIT, class-loading, and cache states. Never treat "Stream ran first" as a fair comparison. Use JMH with warm-up, measurement iterations, and forks.

### 14.3. Discarding the Result

```java
// Anti-pattern when code produces no observable outcome:
// @Benchmark
// public void measure() {
//     pureTransform(data);
// }
```

The JIT can eliminate pure computations whose results go unused. Fix by **returning the result** or properly feeding a JMH `Blackhole`; do not insert console logging to "defeat the compiler", because logging changes the workload.

### 14.4. Putting `System.out.println` Inside an Inner Loop

```java
// Anti-pattern:
// Arrays.stream(data)
//     .peek(System.out::println)
//     .map(x -> transform(x, rounds))
//     .sum();
```

I/O cost can overwhelm computation, especially with workers contending on stdout. Some terminal operations may even elide intermediate `peek` callbacks. To debug correctness, test outside benchmarks; to measure throughput, **never print per element**.

### 14.5. Benchmarking `parallel` Using `Thread.sleep`

```java
// Anti-pattern for claiming CPU speedup:
// data.parallelStream().forEach(x -> {
//     try { Thread.sleep(5); }
//     catch (InterruptedException e) { ... }
// });
```

`Thread.sleep` simulates **waiting**, not CPU-bound computation. Such a benchmark makes parallel look dramatically beneficial without predicting CPU `transform` behavior. If **I/O latency** is your actual target, design a separate experiment modeling connection limits, timeouts, cancellation, and downstream load.

### 14.6. Mutating Shared Input Across Benchmark Calls

```java
// Anti-pattern:
// @Benchmark
// public long loopMutating() {
//     Arrays.sort(sharedData); // Data changes progressively across calls.
//     return calculate(sharedData);
// }
```

The first call processes unsorted data while subsequent calls see already-sorted data with different cache/branch patterns. When benchmarking an **in-place** transformation, reset data per invocation or batch via proper setup and **account for reset cost consistently**. Never silently reset one variant and not another.

### 14.7. Generating Random Inputs Inside the Benchmark Method

```java
// Mixing random generation into the measured work:
// @Benchmark
// public long loopRandom() {
//     Random random = new Random();
//     ...
// }
```

Generating random numbers has its own cost and varies inputs across invocations, harming reproducibility. For orchestration experiments, create **deterministic data in `@Setup`**. If production genuinely needs randomness, measure it intentionally with fair parity across variants.

### 14.8. Comparing Across Different Boxing Representations

```java
// A: primitive.
// long a = Arrays.stream(longArray).sum();
//
// B: boxed objects.
// long b = listOfLong.stream()
//     .mapToLong(Long::longValue).sum();
```

Both return the same sum yet operate on **different representations**. If measuring boxing overhead, this comparison makes sense; if measuring "for vs Stream", representation is a confounding variable.

### 14.9. Picking Data That Is Too Small or Too Uniform

A `size=10` array mainly measures call/pipeline overhead, while light per-element math makes timings noisy. An input filled with zeros creates unrealistic branch prediction compared to real data. Increase `size`, vary `rounds`, choose deliberate distributions, and **report benchmark inputs explicitly**.

### 14.10. Comparing Scores Across Two Machines as Identical Conditions

CPU, cache, JVM, heap/GC, and background load shift scores. Comparing across machines makes sense when **evaluating deployment hardware**, not as a controlled algorithm-only benchmark.

## 15. Extension Experiment A: Change Source Type Without Changing the Algorithm

After the core `long[]` benchmark, test a `List<Long>` source. The goal of this **new** experiment is measuring **the impact of representation and boxing**, not crowning "the fastest Stream version".

### 15.1. From Primitive Array to Boxed List

```java
import java.util.ArrayList;
import java.util.List;

static List<Long> boxedCopy(long[] data) {
    List<Long> result = new ArrayList<>(data.length);
    for (long x : data) {
        result.add(x);
    }
    return List.copyOf(result);
}
```

For a fair test, build `boxed` **outside the benchmark invocation**, just like `long[]`. Both sources hold identical values, though memory layout and indirection differ. Note that `List.copyOf` returns an unmodifiable List; `Long` elements carry immutable value semantics.

### 15.2. Two Implementations over `List<Long>`

```java
import java.util.List;

static long boxedLoop(List<Long> data, int rounds) {
    long total = 0L;
    for (Long boxed : data) {
        total += transform(boxed.longValue(), rounds);
    }
    return total;
}

static long boxedStream(List<Long> data, int rounds) {
    return data.stream()
        .mapToLong(Long::longValue)
        .map(value -> transform(value, rounds))
        .sum();
}
```

`transform` is the helper from section 3 or 4; place these snippets in the same class or invoke via a utility class. Starting from `List<Long>`, both variants must unbox wrappers. You can also test `boxed.parallelStream()`, keeping in mind it is a separate variant with different splitting overhead and locality.

### 15.3. Questions to Record After Measurement

- On small datasets, how does a **`List` source** change the loop vs Stream gap?
- On large datasets, do allocation/GC or cache locality patterns change?
- At `rounds=32`, does representation overhead shrink relative to CPU `transform` time?
- Does converting `long[]` to `List<Long>` lie on the hot path in real code? If so, an **end-to-end pipeline** benchmark must include conversion cost.

If production already receives a `List<Long>`, comparing against a prebuilt `long[]` constructed outside timing can fabricate a **"phantom" speedup** unattainable end-to-end when each request would have to copy inputs.

## 16. Extension Experiment B: Ordered List Output Instead of a Sum

Summing `long` allows partial sums to be grouped in any order within the non-overflow range. Yet many business flows require an **encounter-ordered `List`**.

### 16.1. Mapping to a List

```java
import java.util.Arrays;
import java.util.List;

long[] data = {3L, 1L, 2L};

List<Long> seq = Arrays.stream(data)
    .map(x -> x * 10L)
    .boxed()
    .toList();

List<Long> par = Arrays.stream(data)
    .parallel()
    .map(x -> x * 10L)
    .boxed()
    .toList();

System.out.println(seq); // [30, 10, 20]
System.out.println(par); // [30, 10, 20]
```

With an ordered array source and an order-preserving pipeline, `toList()` produces a list in encounter order even if workers process elements out of order. This is a **different contract** from a sum reduction; it incurs extra memory to materialize output and box `Long`.

### 16.2. `forEach` Does Not Guarantee Order in Parallel Streams

```java
import java.util.List;

List.of(1, 2, 3, 4)
    .parallelStream()
    .forEach(System.out::println);
```

Do not infer from printed line order that `toList()` loses encounter order. `forEach` is a distinct side-effecting terminal operation that makes no order guarantees in parallel mode. If ordered terminal actions are needed, consider `forEachOrdered` along with its cost and contract.

### 16.3. Fairness When Measuring `List` Output

When comparing three ways to produce `List<Long>`:

- The loop must build a list with matching mutability/order contract, e.g., filling an `ArrayList<Long>` and returning `List.copyOf`.
- Sequential Stream uses `map(...).boxed().toList()`.
- Parallel Stream uses `parallel().map(...).boxed().toList()`.

Do not compare a loop returning a mutable `long[]` against a Stream returning an unmodifiable `List<Long>` without highlighting semantic differences. Changing **output type** immediately changes cost, allocations, and evaluation.

## 17. Extension Experiment C: Variable Per-Element Work and Skewed Distributions

In the base benchmark, every item runs the same `rounds`, keeping per-element compute fairly uniform. Real applications often mix "cheap" and "expensive" items.

### 17.1. Making CPU Load Depend on Input Value

```java
static long variableWork(long value) {
    int rounds = (value % 16L == 0L) ? 64 : 2;
    return transform(value, rounds);
}
```

The function stays pure: identical `value` → identical `rounds` and result. However, total runtime per element varies with value distribution. If running this experiment, **use the exact same `variableWork` across loop, sequential Stream, and parallel Stream**, and verify equality beforehand.

### 17.2. Data Distribution Matters

Create two datasets of identical `size`:

- Dataset A: many multiples of 16, causing many elements to run `64` rounds.
- Dataset B: very few multiples of 16, so most run only `2` rounds.

From A vs B measurements, you see that **input size alone does not capture total work**. Same 100,000 items yet different CPU cost means the parallel break-even point can shift too.

### 17.3. Never Let One Variant "Cheat" Using Dataset Knowledge

If the loop adds a shortcut tailored to dataset A while parallel uses the general helper, you are no longer benchmarking the same algorithm. Similarly, if JMH setup converts inputs into different representations per method, state explicitly that the experiment goal changed.

### 17.4. Uneven Task Splitting

A few extremely heavy items can stall one branch while other workers sit idle. Work-stealing alleviates imbalance in many scenarios, yet does not magically remove every bottleneck. Benchmarks should inspect **per-item cost distributions and source splittability**, not just core count.

## 18. Extension Experiment D: Broken Combiners Break Parallel Correctness

The biggest temptation after seeing `parallel()` speed up summation is slapping it onto any `reduce`. That is **invalid** if the combining operator is non-associative or the identity is wrong.

### 18.1. Subtraction Is Not Associative

```java
import java.util.List;

int sequential = List.of(1, 2, 3, 4).stream()
    .reduce(0, (a, b) -> a - b);

int parallel = List.of(1, 2, 3, 4).parallelStream()
    .reduce(0, (a, b) -> a - b);

System.out.println(sequential); // -10
// Never rely on parallel == -10.
```

Subtraction is not associative:

\[
(a-b)-c\ne a-(b-c)
\]

in general. Parallel reduction can parenthesize differently from sequential left folding and fail to preserve the result.

### 18.2. Identity Must Truly Be an Identity Element

For addition, the identity is 0:

\[
a+0=0+a=a.
\]

```java
// Correct identity for sum (ignoring overflow):
long sum = List.of(1L, 2L, 3L).parallelStream()
    .reduce(0L, Long::sum);

// WRONG if expecting sum of elements:
long wrong = List.of(1L, 2L, 3L).parallelStream()
    .reduce(10L, Long::sum);
```

In parallel execution, the identity may seed multiple accumulators, causing an invalid identity to skew the result depending on partitioning.

### 18.3. Floating Point Is Not Bit-for-Bit Associative

`double` introduces rounding error. Changing evaluation order or grouping in parallel can shift results. If the business permits a **bounded tolerance**, specify and test within that tolerance. If the domain requires **exact cents**, use an exact numeric model rather than switching to `double` for a better JMH score.

### 18.4. Callbacks Must Not Mutate External State

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> shared = new ArrayList<>();

List.of(1, 2, 3, 4).parallelStream()
    .forEach(shared::add);
```

This is an anti-pattern: `ArrayList` does not support unsynchronized concurrent writes. If you need a result list, use pure transformations and a collector/`toList()`. If side effects are genuinely required, design concurrency and ownership explicitly; do not assume adding `synchronized` resolves ordering, error, and contention issues.

### 18.5. Parallel Does Not Mean "Functions Need No Thread Safety"

In the main benchmark, `transform` uses only local variables and reads input immutably, so independent workers can call it safely. If `transform` is replaced with code mutating a static `HashMap` or calling a stateful non-thread-safe library, **the same `long → long` signature does not guarantee safety**.

That is why choosing `parallelStream` ties closely to **functional thinking**: immutable values and effect-free functions make work splitting far easier to prove sound.

## 19. When Work Is I/O Instead of CPU: Do Not Extrapolate the Wrong Experiment

The base benchmark measures **in-memory `long[]` processing**. Real applications often fetch rows from databases, HTTP APIs, or files, spending most of their time **waiting on I/O** rather than running CPU instructions.

### 19.1. Why Does `parallelStream()` with Blocking I/O Cause Trouble?

```java
// Anti-pattern sketch without concurrency limits:
// List<Result> result = ids.parallelStream()
//     .map(id -> blockingHttpClient.fetch(id))
//     .toList();
```

Workers block waiting on network/DB responses, tying up threads and connections. If downstream systems allow only small connection pools, remaining requests queue, time out, or fail. The bottleneck is no longer simply "CPU cores".

Constraints to account for:

- Connection pools and request limits on target systems.
- Rate limits, retries, exponential backoff, and idempotency.
- Timeouts on HTTP/DB clients, not merely outer stage timeouts.
- Connection/stream lifecycle, cancellation, and cleanup.
- Aggregate concurrency across **all live requests**, not one isolated request in a benchmark.

### 19.2. Does `CompletableFuture` Solve Everything?

No. `CompletableFuture.supplyAsync(() -> blockingHttpClient.fetch(id))` gives callers a future immediately, yet **workers can still block inside I/O**. Async wrappers do not convert blocking drivers into non-blocking I/O or expand connection pool capacity.

To evaluate I/O concurrency, build a dedicated experiment using a **controlled adapter/mock server, explicit concurrency caps, realistic latency/error distributions, timeouts, and resource metrics**. Never use `Thread.sleep` fake-I/O benchmarks to predict CPU `transform` behavior.

### 19.3. Data Independence Differs from Effect Independence

Requests fetching items A and B may have no data dependency on one another, yet still **share a database pool or update the same table**. They carry resource/effect dependencies. Analyze the dependency graph and downstream limits before "optimizing" by cranking up parallelism.

## 20. Writing an Experiment Report: Reproducible and Falsifiable Results

A strong report enables someone else to verify:

1. **What question was measured?**
2. **Did all three implementations match on correctness?**
3. **What environment is required to reproduce it?**
4. **Which numbers are actual measurements versus hypotheses?**
5. **Is there sufficient evidence to pick an option for the real application?**

### 20.1. Practice Log Template

```text
Experiment: Loop vs Sequential Stream vs Parallel Stream
Date/time: [fill when executed]
Host/CPU: [model, logical CPU count, power policy]
OS: [version]
JDK: [java -version]
JMH: [version, benchmark configuration]
Heap/GC: [JVM flags]
Background workload: [description]

Input:
  size = 1000 / 100000 / 1000000
  value[i] = i % 10000
  rounds = 1 / 32
  type = long[]
  mutable during measurement = no

Correctness:
  loop == sequential == parallel: [PASS/FAIL]
  input unchanged: [PASS/FAIL]
  overflow bound verified: [YES/NO]

JMH:
  mode = avgt, unit = us/op
  threads = 1
  warmup = 3 x 1s
  measurement = 5 x 1s
  forks = 2
  profiler = gc (if available)

Results:
  [table of size, rounds, score, error, B/op]
  [do not fill before running]

Observations:
  [patterns grounded in actual numbers]
  [variance across forks]
  [single-request vs concurrent-load comparison if measured]

Decision:
  [keep current / try optimization / select variant]
  [constraints bounding this conclusion]
```

Specific dates or CPUs do not belong in a generic textbook template, because those must be **recorded on the real benchmark host**. Never invent placeholder numbers just to fill out a table.

### 20.2. Phrasing Plausible Conclusions Without Fabricating Data

Follow a factual template:

> For `size=[measured value]`, `rounds=[measured value]` on `[environment]`, method `[A]` showed lower average time than `[B]` in JMH with `[score/error]`. This finding applies strictly to this workload. We make no claims about endpoint p99 latency without an end-to-end load test.

When variance is high or gaps fall within noise, record:

> Insufficient reliable evidence to distinguish performance between the two approaches under measured conditions; retain the clearer implementation with explicit contracts, or redesign the measurement.

Honesty about **uncertainty** is part of engineering performance skills.

### 20.3. When Should You Re-Measure?

- Changing JDK, GC, heap settings, or CPU hardware.
- Changing input distributions or batch sizes.
- Deploying code into services under multi-request concurrency.
- Adding callbacks involving I/O or heavier computation.
- Changing output order, container types, or contract semantics.
- Modifying `transform` logic for new business rules.

Past measurements never automatically carry over to a different environment or workload.

## 21. From Microbenchmarks to Application Decisions

Suppose a team has three implementations that are all verified correct. Engineering judgment can rely on three tiers:

### 21.1. Tier 1 — Correct and Clear Implementation

Pick code that is readable, easy to test, and preserves invariants. For straightforward pipelines, sequential Streams express intent cleanly; for algorithms needing local mutation and complex branching, loops may be clearer. **Do not force all code into a single style.**

### 21.2. Tier 2 — Measure Local Bottlenecks

When profilers or JMH show a computation accounts for significant cost, compare loop/Stream/parallel on representative inputs. Require equality/contract tests. Decide based on **time, allocation, GC, and complexity**, not shorter syntax alone.

### 21.3. Tier 3 — System-Level Verification

When targeting API latency or throughput, supplement microbenchmarks with end-to-end load tests and production telemetry. A parallel Stream can shine in an isolated batch yet degrade when hundreds of requests compete for CPU. What matters is the **application's actual goal**, not an isolated score.

### 21.4. Situational Decision Matrix

| Situation | Option to consider | What must be verified |
| --- | --- | --- |
| Small data, light work | Loop or sequential Stream | Overhead, readability |
| Large data, light work | Measure loop vs Stream, including RAM bandwidth | Locality, B/op, overhead |
| Large data, heavy independent work | Try parallel Stream | Core count, split balance, concurrency |
| Many concurrent requests already running | Be cautious of nested parallelism | Pool contention, throughput, p99 |
| Output requires encounter order | Order-preserving Stream/collector or loop | Never infer order from unordered `forEach` |
| Non-associative reducer | Never parallelize arbitrarily | Associativity, identity, exceptions |
| Shared mutable state | Isolate state or use proper Collector | Thread safety, lost updates |
| Blocking I/O | Dedicated concurrency/I/O limiting design | Downstream pools, timeouts, retries, cancellation |
| Immutable output needed | Freeze at boundary, check aliasing | Copying, GC, semantics |
| Inconclusive benchmark numbers | Keep clearer code, re-measure if needed | Variance and real business impact |

### 21.5. A Decision Flowchart

```text
           Measurable bottleneck exists?
                      |
              +-------+-------+
              |               |
             No              Yes
              |               |
      Keep clear code     Contract clear?
                              |
                      +-------+-------+
                      |               |
                     No              Yes
                      |               |
               Clarify semantics  Check equality
                                      |
                                  Local JMH run
                                      |
                              Clear improvement?
                                /          \
                              No           Yes
                               |            |
                        Keep simpler    Check GC +
                          version      system load
                                            |
                                        Decide /
                                      rollback plan
```

Speeding up one calculation is not worth sacrificing stability if that step is **not a system bottleneck**.

## 22. Practice Exercises with Solutions

### Exercise 1 — Write Three Equivalent Implementations

Given `long[] data = {1,2,3,4}`, compute the sum of squares using a loop, a sequential Stream, and a parallel Stream. Use `long` arithmetic.

**Answer:**

```java
import java.util.Arrays;

long[] data = {1, 2, 3, 4};

long loop = 0L;
for (long x : data) {
    loop += x * x;
}

long sequential = Arrays.stream(data)
    .map(x -> x * x)
    .sum();

long parallel = Arrays.stream(data)
    .parallel()
    .map(x -> x * x)
    .sum();

if (loop != 30L ||
    sequential != loop ||
    parallel != loop) {
    throw new AssertionError("Not equivalent");
}
```

On this tiny dataset there is no overflow, and all three return **30**. Yet **4 elements are far too small** to conclude which approach is faster on real workloads.

### Exercise 2 — Pick Meaningful Measurement Parameters

Someone benchmarks only `size=100`, adding 1 to each item, and claims "parallel Streams are always slow". What extra cases should be added?

**Answer:** add **larger sizes** and **heavier per-item work**. Here that is `@Param({"1000","100000","1000000"})` and `@Param({"1","32"})`. Run multiple measurement iterations and forks, inspect score/error and memory, and restrict conclusions to the measured combinations.

### Exercise 3 — Why Check Equality Before Benchmarking?

The loop computes `sum(x*x)` while the Stream calls `count()`. If the Stream runs faster, can we conclude "Streams are optimal"?

**Answer:** no. The two versions **do not perform the same work**; `count()` can inspect size without computing squares. Benchmarks are fair only when results and contracts match. Write equality tests across small and boundary inputs first.

### Exercise 4 — Distinguish Measurement from Correctness Testing

Why is a `main` method wrapping one call in `System.nanoTime()` insufficient to choose an implementation?

**Answer:** a single measurement suffers from JIT warm-up, class loading, GC, scheduling, CPU frequency scaling, cold caches, and timer overhead. It also easily captures setup time or gets eliminated as dead code. JMH provides warm-up/measurement iterations, forks, and result consumption; separate unit tests verify correctness.

### Exercise 5 — Where Does Setup Belong?

```java
// @Benchmark
// public long test() {
//     long[] data = new long[1_000_000];
//     fill(data);
//     return Arrays.stream(data).sum();
// }
```

If the goal is measuring traversal over an **existing array**, where should `new/fill` live?

**Answer:** inside `@Setup(Level.Trial)` (or another setup level matching the contract), reusing the prepared data across benchmarks. If the goal is instead measuring **array creation + processing**, keep it inside the invocation for **every** compared implementation equally.

### Exercise 6 — What Does `@State(Scope.Thread)` Guarantee?

**Question:** when running JMH with `-t 4` and `Scope.Thread`, is `parallelStream()` forced to use only those four JMH threads?

**Answer:** no. `Scope.Thread` defines only the **scope of state allocation** per JMH invocation thread. Parallel Streams can still schedule tasks onto Fork/Join workers; `-t` does not directly cap internal Stream worker threads. Account for CPU contention and measure under concurrent invocations.

### Exercise 7 — Why Return Results from `@Benchmark`?

```java
// @Benchmark
// public void bad() {
//     pureWork(data);
// }
```

**Answer:** if the result goes unused, the JIT may eliminate pure computations. Return `long` from JMH methods or pass results to `Blackhole`. Never add per-item `println` calls just to inhibit compiler optimization, as I/O will dominate the measurement.

### Exercise 8 — Reading `avgt` vs `thrpt` Units

One result is reported in `us/op` and another in `ops/s`. Is a lower `Score` always better?

**Answer:** no. `us/op` measures time per operation so **lower** is generally better; `ops/s` measures throughput so **higher** is generally better. Never rank scores directly across differing modes/units. State clearly whether optimizing for average latency, throughput, or p99.

### Exercise 9 — Compute Speedup Using the Formula

Suppose in an **illustrative arithmetic exercise (not benchmark data)** we have `T_loop = 120` and `T_parallel = 40` in the same time units for the same workload. Compute parallel speedup relative to the loop.

**Answer:**

\[
\mathrm{Speedup}=\frac{120}{40}=3.
\]

Parallel runs 3× faster **in this hypothetical example** on average time. Do not extrapolate 3× to production, and never treat those illustrative numbers as measurements from this lesson's experiment.

### Exercise 10 — Does Shrinking Input Size Change Conclusions?

A 1-million-element benchmark favors parallel execution. If live requests have only 30 items, should parallel be picked automatically?

**Answer:** no. Task splitting and scheduling overhead can dwarf computation on small inputs. Measure workloads matching real requests and account for concurrent request contention.

### Exercise 11 — Effect of `rounds`

What does `@Param({"1","32"})` let us test?

**Answer:** it holds array size and values constant while increasing **CPU work per element**. Where splitting/combining overhead dominates at `rounds=1`, compute time occupies a larger fraction at `rounds=32`, shifting the parallel trade-off. Verify with JMH rather than guessing beforehand.

### Exercise 12 — Overflow in Summation

If a dataset holds one million items and each `transform` could return up to `Long.MAX_VALUE`, could we still treat `LongStream.sum` as exact non-overflowing math?

**Answer:** no. `long` could overflow. In the base setup we proved `transform ≤ 2^{31}-1`, ensuring the 1-million-element sum stays within `Long.MAX_VALUE`. Widening value ranges requires an explicit overflow policy: bounds checks, `BigInteger` where appropriate, or deliberate wraparound—never silently changing the contract.

### Exercise 13 — `reduce` with Subtraction

```java
int a = List.of(1, 2, 3, 4)
    .stream().reduce(0, (x, y) -> x - y);

int b = List.of(1, 2, 3, 4)
    .parallelStream().reduce(0, (x, y) -> x - y);
```

**Question:** why is `a == b` not guaranteed?

**Answer:** subtraction is **non-associative**. Parallel reduction may group elements differently from sequential evaluation, altering results. If ordered subtraction is required, keep it sequential or reformulate into an associative operation.

### Exercise 14 — Wrong Identity

Someone writes `reduce(10L, Long::sum)` on a parallel stream intending to sum elements. What goes wrong?

**Answer:** the additive identity is `0`, not `10`. Using `10` corrupts the sum and interacts unpredictably with parallel accumulation across multiple chunks. Use `reduce(0L, Long::sum)` under an explicit overflow policy.

### Exercise 15 — Distinguishing `long[]` vs `List<Long>` Sources

A loop iterates over `long[]`, while a Stream iterates over `List<Long>` followed by `mapToLong`. Why should the time difference not be blamed solely on "Stream overhead"?

**Answer:** the sources differ in **memory representation, boxing, and locality**. To isolate orchestration, use the **same source**. To measure boxing cost, design a separate experiment using `List<Long>` for both loop and Stream.

### Exercise 16 — Parallel Stream with a Shared Mutable List

```java
List<Integer> output = new ArrayList<>();
List.of(1, 2, 3, 4).parallelStream()
    .forEach(value -> output.add(value * 2));
```

**Answer:** `ArrayList` is unsafe for unsynchronized concurrent updates across workers. To build a result list, use:

```java
List<Integer> output = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(value -> value * 2)
    .toList();
```

This solution snippet is a **replacement version**, not declaring `output` twice in the same scope. With an ordered source and `toList`, output order follows encounter order rather than worker completion order.

### Exercise 17 — Transformations with Side Effects

Suppose `transform` calls an API to increment view counts. Is switching from sequential to parallel Stream merely a performance refactor?

**Answer:** no. Execution order, concurrent request bursts, race conditions, retries, and I/O failures can all change. A `long → long` signature does not enforce purity. Separate a **pure core** from an **imperative shell**; if parallelizing I/O, design concurrency limits and idempotency/transactions explicitly.

### Exercise 18 — Can `Thread.sleep` Simulate CPU Load?

**Answer:** no. `Thread.sleep` models waiting and scheduler wakeups rather than CPU arithmetic. It makes parallel execution appear artificially strong without predicting CPU-bound behavior. For I/O, design an independent experiment with controlled latency, concurrency limits, and failure injection.

### Exercise 19 — Fast for One Request, Slow Under Many

A `-t 1` benchmark favors parallel. At `-t 4`, parallel throughput fails to scale and service p99 degrades. Name several likely causes.

**Answer:** concurrent invocations contend over the **worker pool, CPU cores, caches, and memory bandwidth**. Each parallel invocation multiplies task splits, worsening contention/oversubscription. Profile, review thread/fork configuration, and run end-to-end load tests; sequential per-request processing often delivers better system throughput and p99.

### Exercise 20 — Latency vs Throughput

One variant has better `avgt`, while another sustains higher throughput under concurrent load. Which should you pick?

**Answer:** it depends on the system goal. For an offline single-job batch, average execution time may matter most. For a concurrent service governed by throughput and p99 SLOs, prioritize those system metrics. No winner exists independent of workload.

### Exercise 21 — Why Do Benchmarks Need Forks?

**Answer:** runs within one JVM share JIT state, class loading, profiles, and heap history. `@Fork` launches fresh independent JVMs to surface cross-process variance. Forking **does not eliminate** OS interference, thermals, or scheduling noise, so controlled environments and data remain necessary.

### Exercise 22 — Reading `Score ± Error`

Two implementations have close scores whose error margins overlap significantly relative to the difference. Should one be proclaimed clearly faster?

**Answer:** not enough evidence. Examine iteration/fork spread, refine measurements, check background noise, workload, and profilers. If gains are negligible while complexity increases, keeping the simpler implementation is often better.

### Exercise 23 — Testing Empty Data

For `long[] empty = {}`, what do all three implementations return? Does parallel need a special case?

**Answer:** all three (loop, sequential `LongStream.sum()`, parallel) return `0L`. No special-casing is needed with proper APIs. Remember, however, that **benchmarking empty inputs** measures overhead, not real-dataset scaling.

### Exercise 24 — Verifying Input Non-Mutation

Write a check ensuring all three implementations leave the source array unmodified.

**Answer:**

```java
long[] data = {3, 1, 2};
long[] before = data.clone();

long a = loop(data, 1);
long b = sequential(data, 1);
long c = parallel(data, 1);

if (a != b || a != c ||
    !Arrays.equals(data, before)) {
    throw new AssertionError("Contract violation");
}
```

Here `loop`, `sequential`, and `parallel` are helpers from `StreamLoopCorrectnessDemo` or the benchmark class, placed in that same context. This verifies **array contents**, though it does not prove helpers lack I/O if swapped later; hence keep transformations pure.

### Exercise 25 — Why Are `Collectors.toList` and `Stream.toList` Not Unconditionally Interchangeable?

One benchmark collects via `Stream.toList()`, another via `collect(Collectors.toList())`. Do both outputs share the same mutability contract?

**Answer:** do not assume so. `Stream.toList()` returns an unmodifiable list; `Collectors.toList()` offers no guarantee regarding mutability or backing type. When benchmarking "equivalent work", preserve the **output contract**, including ordering, elements, and mutability.

### Exercise 26 — Choosing Under Real Constraints

A service receives 500 concurrent requests, each processing 200 items with lightweight math, and profiling shows computation takes a tiny fraction of time compared to database queries.

**Answer:** do not introduce `parallelStream()` inside every request. Address the database/connection-pool bottleneck first; a couple hundred lightweight items rarely justify splitting overhead. Keep code clear and safe, optimize true bottlenecks, and if testing parallelism, measure end-to-end p99 and throughput.

### Exercise 27 — When Loops Are Slightly Faster Yet Less Clear

A readable `filter → map → sum` Stream pipeline meets all SLOs. Should it be rewritten as a `for` loop just because a microbenchmark shows the loop is marginally faster?

**Answer:** no. Consider statistical confidence, call frequency, end-to-end impact, and maintenance cost. If gains are tiny or within noise, **keeping the clearer, contract-faithful version** is the sound choice.

### Exercise 28 — Designing an Extended Experiment Without Fabricated Data

Propose how to evaluate the effect of input distribution on parallel Streams.

**Suggested answer:**

1. Define a pure value-based `variableWork` with two round counts (2 and 64).
2. Generate two datasets of equal `size` with different proportions of heavy elements.
3. Pass the **exact same source to all three implementations per dataset**.
4. Verify equality, overflow bounds, and input non-mutation.
5. Run JMH with warm-up/measurement/forks, recording CPU/JDK and data distributions.
6. Compare time/op, B/op, and variance; never populate scores before running.
7. Draw conditional conclusions per dataset rather than sweeping generalizations.

## 23. Common Misconceptions Table: Streams vs Loops

| Misconception | Accurate understanding |
| --- | --- |
| "`parallelStream` is always faster than `stream`." | Parallelism carries overhead and helps only on suitable workloads and resources. |
| "Loops are always fastest because they lack abstraction." | JIT, inlining, vectorization, source layout, and workload govern speed; measure first. |
| "Streams are always faster because they are functional." | Functional thinking aids reasoning; it does not magically dictate CPU cycles. |
| "Seeing `parallel()` proves multi-core execution." | Runtime decides scheduling; tiny loads may not offset overhead. |
| "An 8-logical-core CPU makes parallel 8× faster." | Sequential sections, cache, bandwidth, and contention cap speedup. |
| "`-t 1` in JMH means parallel Stream uses only one worker." | JMH invocation threads differ from tasks spawned by parallel Streams. |
| "`-t 4` guarantees 4× throughput." | CPU, pool, GC, or memory bandwidth contention can limit scaling. |
| "`@State(Scope.Thread)` makes all global state immutable." | It scopes only the benchmark state; callbacks can still touch shared mutable statics. |
| "All three returning the same value once proves correctness." | Must test edges, overflow, ordering, nulls, reducer laws, and immutability. |
| "Subtraction works in parallel `reduce` just like addition." | Subtraction is non-associative; regrouping yields different results. |
| "All `long` additions are exact without overflow." | Enforce domain bounds or an explicit overflow policy. |
| "`double` addition is bit-for-bit associative." | Rounding errors make evaluation order/grouping affect bits. |
| "Any `Function` lambda is automatically pure and thread-safe." | Lambdas can mutate state or do I/O; Java types do not enforce purity. |
| "Using `AtomicInteger` solves every parallel issue." | Atomics protect single updates, not ordering or broader side-effect semantics. |
| "`ArrayList` in `parallelStream().forEach` is fine for small lists." | Race conditions do not vanish just because inputs are small or lucky. |
| "`LongStream` and `Stream<Long>` cost the same." | Boxed wrappers/representations alter allocation and cache locality. |
| "`stream().map(...).toList` should match `sum` speed." | One allocates lists and possibly boxes; the other reduces primitives. |
| "One `System.nanoTime()` check is a scientific benchmark." | Lacks warm-up/forks/repetition and suffers JIT/GC/scheduler noise. |
| "JMH automatically proves algorithm correctness." | JMH measures speed; semantic correctness needs separate tests and reasoning. |
| "`void` benchmarks are fine even if discarding pure outputs." | Compilers can optimize away dead work; return values or use `Blackhole`. |
| "Adding `println` stops the JVM from eliding work." | I/O dominates runtime and alters thread scheduling. |
| "Allocating arrays inside one benchmark is fair if another uses prebuilt." | The two benchmarks measure different work. |
| "Equal `n` with varying per-item work means equal workload." | Total CPU cost and heavy/light distribution matter. |
| "The fastest iteration reflects true speed." | Picking extreme samples misleads; evaluate score, error, forks, and spread. |
| "Faster microbenchmarks guarantee better API p99." | End-to-end latency includes DB, network, queues, GC, and contention. |
| "`Thread.sleep` accurately models CPU tasks." | Sleeping measures waiting, not CPU computation. |
| "Parallel Streams with blocking I/O are non-blocking automatically." | Workers block; design explicit concurrency limits, timeouts, and async I/O adapters. |
| "If one parallel request is fast, making every request parallel helps." | Nested parallelism can saturate pools and CPUs under multi-request load. |
| "Tweaking the common pool is just a local change." | The common pool can be shared across unrelated JVM components. |
| "`Collectors.toList` guarantees the same mutability as `Stream.toList`." | Mutability contracts differ; swapping APIs is not blindly equivalent. |
| "Switching `for` to `parallel` preserves semantics even with I/O." | Effects, ordering, retries, errors, and resource usage can all change. |
| "Only average time matters; GC does not." | Allocation rate and live heap strongly affect real services. |
| "Low B/op guarantees low peak heap." | Retained caches/snapshots can swell live heap despite low per-op churn. |
| "The shortest code is always best for maintenance." | Balance contracts, clarity, testability, and system cost. |
| "My machine's JMH score is universal truth across CPUs." | Conclusions stay bound to environment, parameters, and workload. |

## 24. Practice Checklist: From Correct Code to Trustworthy Reports

### 24.1. Before Running Benchmarks

1. **Is the question clear?** Comparing loop, sequential Stream, and parallel Stream on the exact same CPU-bound transform.
2. **Do all three share the same source?** Use `long[]` identically in the baseline benchmark.
3. **Do they share the exact `transform` helper?** Do not optimize only one implementation.
4. **Is data deterministic?** `data[i]=i%10000` and `@Param` explicitly specified.
5. **Are value bounds verified?** Confirm sums cannot overflow on the dataset.
6. **Is the transformation pure?** No I/O, randomness, clocks, or static mutable state.
7. **Does the reducer obey algebraic laws?** `long` addition without overflow over the chosen domain.
8. **Is input stable during measurement?** Never mutate arrays while workers read them.
9. **Was equality verified prior to measurement?** Test empty, small, and large inputs.
10. **Was non-mutation verified?** Compare `Arrays.equals` before and after.
11. **Is setup separated from measured work?** Allocate arrays in `@Setup`, not unevenly in one method.
12. **Are output types consistent?** All three return `long`, not mixing `List` or `void`.

### 24.2. When Designing JMH Runs

13. **Is the JMH project properly configured?** Includes core and annotation processor/harness.
14. **Are JDK/JMH versions recorded?** Never label an arbitrary version "latest" without checking.
15. **Is warm-up adequate?** Give JIT time to stabilize without counting warm-up in scores.
16. **Are multiple measurement iterations used?** Never rely on one `nanoTime` read.
17. **Are JVM forks enabled?** Reduce sensitivity to a single JVM instance.
18. **Are return values consumed?** Return `long` or use `Blackhole` to avoid dead-code elimination.
19. **Are `@Param` combinations understood?** Analyze each `size`/`rounds` pair individually.
20. **Are JMH threads distinguished from parallel workers?** `-t 1` does not force `parallelStream` sequential.
21. **Are background tasks minimized?** Heavy builds, debuggers, and idle apps inject noise.
22. **Are relevant profilers attached?** `-prof gc` when available to inspect B/op allocation.
23. **No per-element printing during runs?** Logging skews measurements.
24. **No random generation mixed into timed work?** Seed and generate in setup.
25. **Never compare outputs with different contracts?** Respect order, boxing, mutability, and error semantics.

### 24.3. When Analyzing Results

26. **Compare matching `size`, `rounds`, and mode?** Never mix workloads.
27. **Read units properly?** `us/op` vs `ops/s`.
28. **Inspect Score/Error and spread?** Small differences may fall within noise.
29. **Document CPU/JDK/GC/heap?** Never report naked scores without context.
30. **Evaluate allocation and memory alongside speed?** Never decide solely on average time.
31. **Separate single invocation from concurrent invocations?** `-t 1` differs from `-t 4`.
32. **Account for split/schedule/combine overhead?** Especially on small inputs.
33. **Account for memory bandwidth and cache effects?** Large arrays are not purely CPU math.
34. **Avoid generalizing from overly uniform inputs?** Check varied distributions when appropriate.
35. **Acknowledge uncertainty and limits?** Never fabricate unmeasured numbers.

### 24.4. When Applying Results to Production Code

36. **Is the optimized code truly a bottleneck?** Confirm via profilers/tracing.
37. **Are error handling, ordering, and effects preserved?** Never silently shift reducer or output semantics.
38. **Is the service handling concurrent requests?** Per-request parallelism can cause contention.
39. **Are I/O resources bounded?** Blocking I/O requires pools, rate limits, and timeouts.
40. **Are end-to-end p95/p99 measured when required by SLOs?** JMH does not replace load testing.
41. **Does the speedup justify added complexity?** Small gains often do not.
42. **Is rollback straightforward for risky optimizations?** Especially around concurrency or caching.
43. **Are assumptions and datasets documented?** Conclusions can then be revisited as workloads evolve.

## 25. Connection to Functional Thinking: Why Does Measurement Still Depend on Purity?

All three implementations apply `f` to elements and combine results:

\[
\mathrm{sum}(\mathrm{map}(f,xs)).
\]

When `f` is pure, each value `f(x_i)` is independent of execution schedule or neighboring elements. When the reducer supplies a valid **identity and associativity** on the data domain, we gain justification to split work and combine results:

```text
sequential:
  [x1, x2, x3, x4] -> map(f) -> sum

parallel:
  [x1, x2] -> map(f) -> sumA
  [x3, x4] -> map(f) -> sumB
                            -> sum(sumA,sumB)
```

This directly links **higher-order functions**, **composition**, and **combining algebra**. It explains **why a computation can safely be split**, though it **does not prove splitting will be faster**. Speed depends on physical resources, whereas correctness rests on contracts and laws.

### 25.1. Functor-Like `map` and Observable Results

`stream.map(f)` applies a transformation per element. With pure `f`, switching the Stream's execution strategy has a sound basis for preserving **identical values**. Yet Java's `Function<T,R>` type cannot enforce purity: a callback can still mutate state, print logs, or call a database. Always **verify behavior**, rather than trusting operator names.

### 25.2. Fold/Reduce and Monoid Laws

Integer addition with identity 0 forms an associative combine structure on a **non-overflowing** domain. Mathematically, a set with an associative operation and identity forms a **monoid**, enabling runtimes to combine partial results freely.

With subtraction, division, or order-sensitive operations, this law fails. With floating point, bit-for-bit associativity breaks under rounding. That is why verifying data types and domain laws must precede parallelization.

### 25.3. Functional Core, Imperative Shell

In a real application:

```text
Imperative shell
  - load database/file
  - decode/validate
  - capture config/time snapshot
            |
            v
Functional core
  - pure map/filter/reduce
  - immutable input assumptions
  - benchmark loop/stream/parallel
            |
            v
Immutable result
            |
            v
Imperative shell
  - commit/send/publish
  - log outcomes
  - close resources
```

Isolating the core lets benchmarks measure a **deterministic** transformation free of I/O and external-state noise. The shell owns **side effects, timeouts, transactions, and monitoring**. Swapping execution strategies inside a law-abiding core carries far less risk than trying to parallelize an entire effectful flow.

### 25.4. Reasoning Cost Is Also a Cost

A readable loop with a local accumulator can be excellent. A sequential Stream can express `map/filter/sum` even more cleanly. A parallel Stream can yield measurable speedups while introducing pool contention and load-behavior questions.

Choose the implementation that **meets performance and resource targets while remaining readable, tested, and faithful to clear contracts**. Never optimize merely because "functional looks modern" or "imperative looks close to metal".

## 26. Conclusion: Measurement Decides, Yet Correctness Comes First

Loops, sequential Streams, and parallel Streams are all valid tools. **Loops** give direct step-level control and scoped local mutation. **Sequential Streams** express composable higher-order transformations concisely. **Parallel Streams** distribute independent work across workers at the cost of scheduling, split/combine overhead, contention, and operational complexity.

In this hands-on practice, the reliable workflow is:

1. Pick a workload with a **clear contract**, stable inputs, and a pure transformation.
2. Write **all three implementations** over the exact same source and transform function.
3. Verify **equal outputs**, unmutated input, and overflow safety within the measured domain.
4. Run **JMH** across warm-up, measurements, forks, and varied size/cost combinations.
5. Inspect score/error/units alongside allocation/GC—never fabricate numbers or cherry-pick the fastest iteration.
6. Test concurrent load and representative data when real services carry concurrent traffic.
7. Decide based on **SLOs, resources, correctness, and maintainability**, never slogans like "Streams are always faster" or "loops are always faster".

**Core takeaway:** functional programming lets us **prove which transformations preserve meaning under alternative execution strategies**; benchmarking tells us **whether switching execution strategies pays off in our real environment**. Both complement each other. An optimization has value only when it **gets the data right, shows measured gains, respects resource limits, and remains clear enough for others to explain**.
