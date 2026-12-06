# Using JMH for Microbenchmarks in the JVM

## 1. Asking the right performance question

In the **DATA_PROCESSING** module, learners build data pipelines using **normalization, filtering, transformation, grouping, joining, and aggregation**, combining Java Collections with the Stream API. Pipelines may run as **batch**, **streaming**, or **distributed** jobs, with state, time windows, backpressure, error handling, and result verification.

When a pipeline slows down, common questions arise: "Is a `for` loop or a `Stream` faster for filtering and summing?", "Which string normalization function uses less CPU?", or "Does a small transformation allocate too many objects?". These are questions about **the cost of a small processing unit inside the JVM**. **JMH (Java Microbenchmark Harness)** is the right tool to measure them under controlled conditions.

This lesson in the **Performance** chapter aims to teach when JMH is appropriate, how to structure benchmarks so compiler optimizations do not skew results, and how to read measurements to make sound decisions for real pipeline performance.

After this lesson, learners will be able to:

- Explain why wrapping `System.nanoTime()` around a block run a few times is insufficient for comparing small JVM computations.
- Write JMH benchmarks for two data-processing implementations with **equivalent business outputs**.
- Use warm-up, measurement iterations, forks, input state, size parameters, and return values/`Blackhole` properly.
- Read `Score`, `Error`, `Mode`, `Units`, and allocation bytes; spot unfair benchmark comparisons.
- Distinguish **microbenchmark** conclusions from end-to-end pipeline throughput, latency, and resource usage.

## 2. What does JMH measure, and what does it NOT measure?

JMH is a benchmarking harness for JVM code. It structures measurement loops, executes **warm-up**, runs multiple **measurement iterations**, supports separate **JVM forks**, and collects timing or throughput statistics.

A JMH measurement typically answers: **Given a specific input and JVM environment, how much time or resource does one invocation of this computation consume?**

| What you want to learn | Suitable measurement | Why |
| --- | --- | --- |
| Cost of filtering + summing a 128-element array via `for` vs. `IntStream` | JMH microbenchmark | Isolates two small computations |
| Whether a string parse/normalize function allocates extra objects | JMH with GC profiler | Measures duration and allocations inside JVM scope |
| How many records/second an entire batch pipeline handles | Integration or end-to-end benchmark | Must include source reads, sink writes, serialization, GC, and I/O |
| Whether a streaming consumer hits backpressure and rising p99 latency | System load test and live observability | Depends on brokers, queues, state stores, windows, and throttling |
| Whether a distributed join suffers network shuffle or skew | Distributed benchmark and profiler | Main costs sit outside small JVM methods |
| Whether results stay accurate after retry/replay | Unit, integration, and property-based tests | Performance benchmarks never replace correctness checks |

For example, JMH can confirm a computation's cost drops from level A to level B on a test machine. Yet that alone cannot prove the whole system speeds up proportionally: a pipeline may be bound by disk, network, queues, checkpoints, database writes, or GC. **JMH results are meaningful only within the scope of the measured method and inputs.**

## 3. Why can manual timing mislead you?

A seemingly reasonable approach:

~~~java
long start = System.nanoTime();
long result = data.stream().filter(x -> x % 2 == 0).count();
long elapsed = System.nanoTime() - start;
System.out.println(result + " took " + elapsed + " ns");
~~~

Timing a single execution like this mixes in factors outside the computation:

| Cause | Common consequence | How JMH helps control it |
| --- | --- | --- |
| JIT compilation and optimizations not yet stabilized | Initial runs are significantly slower | Separates warm-up iterations from measurement iterations |
| JVM multi-tier compilation; deoptimization can occur | Timings shift over time | Repeats iterations and supports multiple JVM forks |
| Computed result goes unused | JIT may eliminate part or all of the computation | JMH consumes return values or provides `Blackhole` |
| Input is a simple constant | Compiler can simplify via constant folding | Generates runtime inputs inside benchmark state |
| Benchmark allocates or builds data inside the measured loop | Measures setup overhead outside the target | Uses `@Setup` for data excluded from measurement |
| GC, other threads, CPU turbo, thermals, background load | Noise and variance across runs | Aggregates repeated iterations; documents run conditions |
| Two variants produce different outputs | "Faster" may simply mean doing less work | Verify correctness before benchmarking |
| Mixing small compute with logging or I/O | Measured time dominated by external operations | Isolates the pure computation under comparison |

JMH does not eliminate OS noise, scheduler jitter, CPU frequency scaling, or unrepresentative inputs. It enables **better measurement hygiene**, while the benchmark author must still pick valid inputs, state, and fair comparisons.

## 4. Designing a fair experiment

Suppose a pipeline must compute the **sum of even values** in an `int[]` array. Two implementations share the same contract:

~~~java
// Approach 1: loop.
long sum = 0;
for (int value : values) {
    if ((value & 1) == 0) {
        sum += value;
    }
}

// Approach 2: primitive Stream API.
long streamSum = Arrays.stream(values)
        .filter(value -> (value & 1) == 0)
        .asLongStream()
        .sum();
~~~

Both scan the input, filter even numbers, and sum into a `long` to reduce overflow risk on large totals. Verify both return identical outputs before comparing durations. Avoid accidentally pitting a boxed `Stream<Integer>` against a primitive `int[]` loop and generalizing to **all** Stream API usage; if you want to measure boxing, treat that as a separate experiment.

For this comparison, hold these factors fixed:

1. **Data size:** test at least one small array and one large array; stream setup overhead weighs differently across element counts.
2. **Input distribution:** identical data across variants, with even/odd ratios matching business data.
3. **Data types and return values:** both consume `int[]` and return `long`, sharing overflow and null contracts.
4. **Measured scope:** only filtering and summing; prepare data before measurement.
5. **Environment:** identical JDK, JVM flags, hardware, and clean load conditions.
6. **Execution mode:** measure single-threaded first; if production uses concurrency, design a separate contention experiment.

Small arrays may sit in CPU cache, whereas large arrays stress memory bandwidth. Report results **per size** rather than claiming one option is universally faster from a single number.

## 5. Creating a JMH project

A convenient setup uses JMH's Maven archetype. The example below pins JMH **1.37** for reproducibility; the environment requires a JDK (e.g., Java 17) and Maven.

~~~bash
mvn archetype:generate \
  -DinteractiveMode=false \
  -DarchetypeGroupId=org.openjdk.jmh \
  -DarchetypeArtifactId=jmh-java-benchmark-archetype \
  -DarchetypeVersion=1.37 \
  -DgroupId=example \
  -DartifactId=jmh-data-processing \
  -Dversion=1.0-SNAPSHOT
cd jmh-data-processing
~~~

Place the class below at `src/main/java/example/SumEvenBenchmark.java`. JMH uses an annotation processor to generate benchmark harnesses; with the Maven archetype, packaging produces `target/benchmarks.jar` to execute benchmarks in a clean JVM process.

### Complete example: filtering and summing with `for` and `Stream`

~~~java
package example;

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
@Measurement(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(2)
@Threads(1)
public class SumEvenBenchmark {

    @Param({"128", "100000"})
    public int size;

    private int[] values;

    @Setup(Level.Trial)
    public void prepareData() {
        // Fixed seed ensures trials run on reproducible inputs.
        Random random = new Random(42);
        values = new int[size];

        for (int i = 0; i < size; i++) {
            values[i] = random.nextInt(10_000);
        }
    }

    @Benchmark
    public long loopFilterAndSum() {
        long sum = 0L;
        for (int value : values) {
            if ((value & 1) == 0) {
                sum += value;
            }
        }
        return sum;
    }

    @Benchmark
    public long streamFilterAndSum() {
        return Arrays.stream(values)
                .filter(value -> (value & 1) == 0)
                .asLongStream()
                .sum();
    }
}
~~~

JMH invokes each benchmark method repeatedly per configuration. `@State(Scope.Thread)` gives each worker thread dedicated state; `@Param` sweeps sizes `128` and `100000`. `@Setup(Level.Trial)` builds the array once per trial, keeping array allocation out of processing timings.

Data is generated at runtime rather than declared as constant expressions the compiler could fold away. Even with a fixed seed, each benchmark pass must read and process the array. Both methods return `long` so JMH consumes the output; calling `Blackhole.consume()` inside the loop is unnecessary.

**Note:** because the array is reused, this measures processing on pre-existing data. If production must allocate, parse, or decompress data **on every invocation**, write a separate benchmark including those costs or run end-to-end tests. Never casually add the two numbers together.

### Building and running

~~~bash
mvn clean verify
java -jar target/benchmarks.jar SumEvenBenchmark
~~~

Filter by `SumEvenBenchmark` so sample benchmarks generated by the archetype are skipped. When you need allocation data and machine-readable reports:

~~~bash
java -jar target/benchmarks.jar SumEvenBenchmark \
  -prof gc \
  -rf json \
  -rff jmh-results.json
~~~

Annotations used in this example:

| Annotation | Meaning |
| --- | --- |
| `@Benchmark` | Marks a method to benchmark |
| `@State(Scope.Thread)` | Dedicated state per benchmark thread |
| `@Param({"128", "100000"})` | Runs benchmarks for each array size |
| `@Setup(Level.Trial)` | Prepares input once before a trial's measurements |
| `@Warmup(iterations = 5, time = 1, …)` | Runs warm-up rounds excluded from final scores |
| `@Measurement(iterations = 5, time = 1, …)` | Runs 5 measurement iterations, targeting 1 second each |
| `@Fork(2)` | Repeats across 2 fresh JVM forks to reduce single-JVM bias |
| `@Threads(1)` | Measures single-threaded execution |
| `@BenchmarkMode(Mode.AverageTime)` | Measures average time per benchmark invocation |
| `@OutputTimeUnit(MICROSECONDS)` | Formats output in microseconds per operation |

The values `5`, `1 second`, and `2 forks` are **illustrative defaults**, not universal mandates. Very short operations may need adjustments for stability; heavy operations may need different durations. JMH CLI flags such as `-f`, `-wi`, and `-i` override forks, warm-up, and measurement iterations at runtime.

## 6. Why return results or use Blackhole?

The JIT compiler may eliminate computations whose outcomes have no observable effect. The benchmark below is invalid:

~~~java
@Benchmark
public void ignoredCalculation() {
    long sum = 0L;
    for (int value : values) {
        sum += value;
    }
    // Unused result: compiler may optimize the work away.
}
~~~

When a result can be returned naturally, prefer:

~~~java
@Benchmark
public long visibleCalculation() {
    long sum = 0L;
    for (int value : values) {
        sum += value;
    }
    return sum;
}
~~~

When multiple values must be consumed or returning directly is awkward, JMH provides `org.openjdk.jmh.infra.Blackhole`:

~~~java
@Benchmark
public void consumeResult(org.openjdk.jmh.infra.Blackhole bh) {
    long sum = 0L;
    for (int value : values) {
        sum += value;
    }
    bh.consume(sum);
}
~~~

`Blackhole` creates an observable sink for values, preventing dead-code elimination. However, **do not call `Blackhole` on every element** when the real computation emits a single aggregate: doing so injects per-iteration overhead and measures something different from the target work.

Similarly, if inputs are compile-time constants, the JIT may fold the benchmark into something unintended. Keep inputs and execution paths realistic to measure runtime cost.

## 7. Reading JMH output accurately

Under `Mode.AverageTime`, the output table typically includes these columns:

~~~text
Benchmark                            (size)  Mode  Cnt  Score   Error  Units
SumEvenBenchmark.loopFilterAndSum       128  avgt   ...   ...     ...  us/op
SumEvenBenchmark.streamFilterAndSum     128  avgt   ...   ...     ...  us/op
SumEvenBenchmark.loopFilterAndSum    100000  avgt   ...   ...     ...  us/op
SumEvenBenchmark.streamFilterAndSum  100000  avgt   ...   ...     ...  us/op
~~~

`...` indicates **placeholders filled at runtime**, not executed numbers. Column meanings:

- **Benchmark:** variant name; **(size):** data-size parameter. Only compare variants at the **same `size`**.
- **Mode = avgt:** average time per benchmark method call; **lower is faster** under identical conditions.
- **Score:** estimated mean across measurements; **Error:** statistical margin of error reported by JMH under its settings.
- **Cnt:** number of statistical samples/iterations reported (interpretation varies by mode).
- **Units = us/op:** microseconds per **method call**, which here processes **the entire array**. `op` does not automatically mean "one record."

To inspect per-element cost, you can divide `Score / size` as a rough normalization, while remembering fixed per-call overhead and avoiding linear extrapolation across different array sizes.

**Read differences alongside error margins and stability.** A smaller `Score` once is not conclusive: inspect variance across iterations, forks, environments, and input sizes. Overlapping error intervals also do not prove equivalence; when decisions hinge on small margins, strengthen experiment rigor or collect more runs.

### Measuring allocations with `-prof gc`

JMH's GC profiler reports metrics like `gc.alloc.rate.norm` (estimated allocated bytes per benchmark operation) and collection activity. For a computation over `int[]` returning `long`, this verifies whether constructing a Stream pipeline allocates extra objects compared to a loop or gets scalar-replaced by JIT.

Interpret carefully:

- `B/op` is bytes allocated per *benchmark invocation*, not bytes per record if the method processes an entire array.
- "Zero allocation" in one setup does not guarantee zero allocation everywhere; JIT escape analysis depends on specific conditions.
- Allocation benchmarks matter only when data models and code paths mirror production.
- GC figures depend on collector, JVM flags, heap size, allocation frequency, and competing processes.

Record at least JDK/JMH versions, CPU model, OS, thread count, heap size, and relevant JVM flags when saving results so teammates can reproduce them.

## 8. Common pitfalls when microbenchmarking JVM data processing

### 8.1. Confusing "built a Stream" with "executed a computation"

Streams are **lazy** until a terminal operation runs. This code only constructs a pipeline:

~~~java
Arrays.stream(values).filter(v -> (v & 1) == 0);
~~~

Without `sum()`, `count()`, `toArray()`, or an equivalent terminal operation, no filtering actually traverses the array. Comparing this against an eager array loop is invalid.

### 8.2. Quietly changing the algorithm or data types

Comparing a boxing/allocating `HashMap` against a primitive array and concluding "Streams are slower than loops" swaps the subject of measurement. Separate the questions: **algorithm** cost, **data structure** cost, **boxing** cost, and **API expression** cost. For grouping/joining/aggregating tasks, both implementations must enforce identical rules for keys, duplicates, nulls, overflows, and sorting.

### 8.3. State mutating across invocations

A benchmark that mutates state on every invocation:

~~~java
@Benchmark
public int mutatingBenchmark() {
    counter++; // Each call sees a different input/state.
    return counter;
}
~~~

When benchmarking stateful operations, decide whether you want a **steady-state workload** or an isolated update needing reset. `@Setup(Level.Invocation)` resets before each call, yet invocation-level setup overhead and framework dispatch can skew ultra-short operations; prefer immutable inputs during timing or specialized batched benchmark designs.

### 8.4. Overly convenient input data

An all-even array produces completely different CPU branch prediction than random inputs. A 128-element array fits in cache, while huge arrays hit main memory. When production receives skewed distributions, nulls, long strings, or duplicate keys, benchmark those distributions explicitly.

### 8.5. Microbenchmarks spawning many threads

`parallelStream()` or `@Threads` changes concurrency, CPU burn, and contention; that is a different experiment from sequential loop/stream comparisons. Compare only when total CPU, thread counts, throughput, latency, and resource contention context match production.

### 8.6. Running benchmarks on a busy machine

OS updates, IDE indexing, containers, and concurrent benchmarks add noise. Run on a quiet host, keep conditions uniform, and record environment parameters. For high-confidence decisions, validate on hardware close to production.

## 9. From JMH numbers to pipeline improvement decisions

A pragmatic workflow:

1. **Locate bottlenecks from real observations.** Use CPU profiles, allocation profiles, GC logs, throughput, latency, or job metrics; never tune rarely called methods on a whim.
2. **Define the computation and oracle.** Identical inputs must yield identical business outputs; separate correctness tests from benchmarks.
3. **Design parameterized JMH benchmarks.** Cover realistic sizes, filter selectivity, key distributions, and data types; hold comparison conditions equal.
4. **Measure and log results with context.** Inspect scores, error bounds, forks, allocations, JDK, heap, and hardware; re-run if conclusions hinge on tiny gaps.
5. **Weigh change cost.** Code that saves a few nanoseconds yet hurts readability, risks semantic bugs, or allocates more at other sizes is rarely worth changing.
6. **Verify on the full pipeline.** Run realistic batch/streaming benchmarks monitoring records/s, p95/p99 latency, memory, GC, backpressure, retry/replay correctness, and upstream/downstream impact.

For instance, if JMH shows **filter + sum** speeds up on small arrays, check how much CPU it consumes on real application data. If that computation represents only 2% of pipeline time, even doubling its speed yields limited system-wide gain. Assuming remaining time stays fixed, Amdahl's Law gives overall pipeline speedup as:

\[
S = \frac{1}{(1-f) + \frac{f}{s}}
\]

Where `f` is the fraction of runtime occupied by the optimized part beforehand, and `s` is its speedup factor. For `f = 0.02` and `s = 2`:

\[
S = \frac{1}{0.98 + 0.01} \approx 1.0101
\]

Meaning the overall pipeline speeds up by roughly 1%. This calculation is an **idealized estimate**, not a guaranteed gain; real changes can shift bottlenecks, batch sizes, scheduling, or GC behavior.

## 10. Practice exercises and completion criteria

**Exercise 1 – Reproducible benchmark.** Create a JMH project and run `loopFilterAndSum` vs. `streamFilterAndSum` at `size=128` and `size=100000`. Save the JSON output and document JDK, CPU, mode, score, error, and GC metrics. Compare both variants at matching sizes.

**Exercise 2 – Correctness checks.** Write a standalone Java test confirming both filter/sum implementations return identical answers on empty arrays, single elements, multiple elements, negative numbers, and values near `int` limits. Consistently use `long`. If negative inputs are valid, ensure benchmark data reflects that requirement too.

**Exercise 3 – Spotting broken benchmarks.** Write one benchmark that ignores its computed result, one that builds a stream without a terminal operation, and one that allocates a new array inside each invocation. Explain how each mismeasures the target; fix all three before comparing.

**Exercise 4 – Connecting to real pipelines.** Pick a real compute kernel from a normalize/filter/join/aggregate pipeline, measure it with JMH, then test on a representative batch or streaming dataset. Write an assessment: did the microbenchmark predict end-to-end throughput and GC changes? If not, what were the primary reasons?

**Completion criteria:** Learners build JMH benchmarks with proper warm-up, forks, state, and result consumption; ensure both variants share identical semantics; interpret `us/op` and size effects accurately; report conclusions with error bounds, configs, and scope limits; and verify improvements on real pipelines before committing code changes.
