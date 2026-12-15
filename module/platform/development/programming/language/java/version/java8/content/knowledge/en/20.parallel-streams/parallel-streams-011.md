# Measuring Throughput, Latency, and Correctness Instead of Assuming Parallel Streams Are Faster

`parallelStream()` does not mean "runs faster". It allows Java to split a Stream pipeline to process chunks across multiple threads, yet incurs extra costs for **task splitting, scheduling, result coordination, synchronization, and resource usage**. Sometimes processing time drops, sometimes latency increases or throughput drops, and results can even be wrong if the pipeline has shared mutable state or contract-violating reductions.

In Java 8 and modern JDK practice, deciding between `stream()` and `parallelStream()` should rely on **three independent groups of evidence**:

1. **Correctness**: do both execution modes produce results matching the business contract in all important cases?
2. **Latency**: how long does one task or request take, especially at p95/p99 rather than only the average?
3. **Throughput**: how many tasks/requests does the system complete per unit of time under a defined load and resource limit?

This lesson belongs to the **Parallel Streams** topic and uses only principles and APIs still applicable in modern Java. Complete examples are Java 8-compatible and run on JDK 17+; serious benchmarks use OpenJDK's JMH.

## 1. Understanding the three metrics accurately

### 1.1. Latency: duration of a single operation

**Latency** is the interval from starting to completing a processing operation. For an isolated Stream task, **wall-clock duration** can be measured with `System.nanoTime()`:

~~~java
long start = System.nanoTime();
long answer = data.stream().mapToLong(Item::getValue).sum();
long elapsedNanos = System.nanoTime() - start;
~~~

This is **illustrative code, not a standalone program**; assume `data` and `Item` exist. That time includes pipeline creation/consumption and costs inside the measured block. It **does not automatically represent full HTTP request latency** if the request also queries a DB, serializes JSON, waits in queues, sends over the network, etc.

Do not judge from a single number; collect a distribution across many runs:

- **p50 (median)**: 50% of measurements do not exceed this level.
- **p95**: roughly 95% of measurements do not exceed this level; useful for inspecting the "slow tail".
- **p99**: focuses on rare yet very slow cases.
- **Max**: the slowest run in the sample, sensitive to noise; interpret relative to sample size.

Hypothetical example: both approaches share p50 = 4 ms, yet parallel has p99 = 90 ms instead of 12 ms due to contention. If users need steady responsiveness, parallel may **miss the goal** despite equal p50. Numbers here only illustrate how to analyze, **not actual measured metrics**.

### 1.2. Throughput: amount of work completed

With `N` tasks completed in wall-clock time `T` seconds:

~~~text
throughput = N / T
~~~

Common units are **calls/s**, **records/s**, **requests/s (RPS)**, or **MB/s**. It is vital to state clearly what "one unit of work" means.

- **Single-caller throughput**: one loop invoking the computation continuously, without concurrent clients. Shows completion rate only when a single caller submits work back-to-back.
- **System throughput**: multiple requests may be in-flight simultaneously, sharing CPU, pools, I/O, and memory. Must be measured under a defined load/concurrency level, typically via load testing.
- A parallel task may achieve lower latency yet consume more CPU; under heavy load, multiple parallel tasks competing can cause total throughput to **drop**.

Therefore, do not write "parallel is 2× faster" without stating **whether latency or throughput was measured, input size, concurrency level, and machine configuration**.

### 1.3. Correctness: mandatory prerequisite before optimization

Fast results with wrong data are not an optimization. Given identical sources and requirements, verify:

- **Values**: are sums, counts, min/max, maps, and result objects right?
- **Completeness**: no lost elements, double counts, or fabricated elements.
- **Ordering**: must *encounter order* be preserved? Or is a set/multiset of elements sufficient?
- **Stability**: do repeated runs and varied data distributions produce outputs conforming to the same contract?
- **Exceptions and side effects**: is source data modified unexpectedly, and are errors handled properly?
- **Numeric precision**: `double` can differ due to rounding when merge order changes.

When two approaches are not business-equivalent, **comparing speed as interchangeable alternatives is not yet valid**.

## 2. Why isn't a parallel Stream faster by default?

### 2.1. Gains vs. costs paid

When `LongStream.range(0, n).parallel().sum()` runs, Java has the opportunity to split the source into chunks, compute local sums, and combine them. This is effective when work is sufficiently large, evenly split, and has a valid combining operation. Yet extra costs exist:

1. **Splitting**: `Spliterator` must split the source. `ArrayList`, arrays, and numeric ranges typically split well; hard-to-split or sequential-access sources may not.
2. **Scheduling**: creating/coordinating tasks and context switching cost time.
3. **Combining**: partial results must be merged; collectors using maps or lists can cost memory and merge work.
4. **Synchronization/contention**: using concurrent structures or shared resources can create bottlenecks.
5. **Memory bandwidth/cache/GC**: multiple threads reading/writing, boxing, and allocating extra objects can raise memory pressure.
6. **Ordering constraints**: some operations must keep order, losing parallel optimization opportunities.
7. **Pool contention**: other parallel requests may share processing resources.

Hence total time is not simply "sequential cost divided by core count". Part of the work still runs sequentially, and added overhead can exceed the gain.

### 2.2. Amdahl and the break-even point

If the parallelizable fraction of work is `p` and at most `k` effective processing units are available, a simple model for speedup limit is:

~~~text
ideal speedup ≈ 1 / ((1 - p) + p / k)
~~~

For example, when `p = 0.8` and `k = 4`, the ideal maximum speedup is `1 / (0.2 + 0.2) = 2.5×`, **ignoring overhead**. The formula is only a model; real CPUs, memory bandwidth, GC, scheduling, and task balance change actual outcomes.

The **break-even point** is the dataset size/work intensity where parallel gains begin to exceed overhead. This point **has no fixed universal number** for all pipelines; it depends on source, per-element operation, hardware, JDK, and load state.

### 2.3. Sources and operations have major impact

| Condition | Typical impact | How to verify |
| --- | --- | --- |
| Evenly split array/`ArrayList`/`IntStream.range` | Better potential | Measure with small, medium, large n |
| Hard-to-split source or very small data | Overhead can dominate | Compare time and allocations |
| CPU-heavy and stateless mapper | Opportunity to use multiple cores | Confirm CPU and speedup under appropriate load |
| `sorted()`, `distinct()`, `limit()`, `skip()` with ordered requirement | May add coordination/buffering | Measure actual pipeline directly, keeping semantics |
| `forEachOrdered()` | Preserves action order, can reduce parallel benefit | Compare against solutions meeting the ordering requirement |
| Collector building large map/list | Combine and allocation cost | Measure heap/GC, throughput, latency |
| Many "hot" keys, synchronized updates | Contention increases | Test skewed and uniform key distributions |
| Blocking I/O in mapper/accumulator | Can exhaust thread resources | Consider async/bounded executor design |
| Many concurrent requests using parallel | Contend for CPU and shared resources | Load test with increasing concurrency |

Do not arbitrarily drop `ORDERED`, change `findFirst()` to `findAny()`, or change `forEachOrdered()` to `forEach()` merely because a run measured faster; those changes **can alter the result contract**.

## 3. Parallel Stream correctness: minimum rules

### 3.1. Do not interfere with the source and minimize side effects

A lambda in a pipeline should be **stateless** and **non-interfering**: not relying on shared mutable state and not mutating the source being processed. Wrong example:

~~~java
// COUNTER-EXAMPLE — ArrayList is unsafe when multiple threads call add().
List<Integer> results = new ArrayList<>();
numbers.parallelStream().forEach(results::add);
~~~

The snippet above is not standalone: `numbers` is an assumed list and `List`/`ArrayList` imports are needed. Results can drop elements, have wrong order, or corrupt data structures.

Right way if a list preserving encounter order is needed:

~~~java
List<Integer> results = numbers.parallelStream()
    .map(x -> x * 2)
    .collect(Collectors.toList());
~~~

`Collectors.toList()` is coordinated properly by the Stream framework for parallel reduction; **it does not require `ArrayList` itself to be thread-safe**. With an encounter-ordered source like `List`, result element order is maintained per collector semantics, though concrete List class and mutability are not guaranteed by `Collectors.toList()`.

If the goal is counting/summing, prefer `count()`/`sum()`/`reduce()` instead of writing to an external variable with `forEach`.

### 3.2. Reductions need valid identity and associativity

~~~java
// Right: 0 is addition's identity, long addition is associative
long sum = numbers.parallelStream()
    .mapToLong(Integer::longValue)
    .sum();
~~~

Do not use:

~~~java
// Wrong: 10 is not the identity for addition; parallel may add 10 multiple times.
int bad = numbers.parallelStream().reduce(10, Integer::sum);
~~~

`reduce(identity, accumulator)` requires a truly neutral identity; accumulator must be associative, stateless, and non-interfering. Subtraction is usually not associative; merge order in parallel is not fixed.

### 3.3. Ordering: equal values do not mean identical order

~~~java
List<Integer> ordered = numbers.parallelStream()
    .map(x -> x * 2)
    .collect(Collectors.toList());
~~~

With an ordered `List`, the collector builds the list in encounter order. However:

~~~java
numbers.parallelStream().forEach(System.out::println);
~~~

does not guarantee print order of elements. If business logic only needs the value set, compare as sets/multisets instead of comparing printed strings; if order is required, use operations with ordering contracts and include that cost in benchmarks.

`findAny()` is allowed to pick any matching element, so do not mark a run failed merely because the chosen element differs from `findFirst()` when the requirement is only "any matching element". Likewise, a concurrent/unordered collector does not mean it is allowed to drop elements.

### 3.4. Floating point: mathematically exact or bitwise exact?

With `double`, `(a+b)+c` can differ from `a+(b+c)` due to rounding. A parallel Stream may group differently from the sequential version; sums/averages can differ in low bits even when the algorithm is valid.

When comparing real results, determine **tolerance** from the domain (value magnitude, desired precision, element count); check `NaN`/Infinity too. Do not use an arbitrary fixed epsilon for every problem. If exact decimal values are required, consider `BigDecimal` and an explicit rounding strategy.

### 3.5. Correctness under load and repeated runs

Concurrency bugs may not surface on the first run. Test:

- Empty stream, single element, very many elements; negative, duplicate, extreme values.
- Ordered and unordered sources; both sequential and parallel.
- Repeated runs at large sizes, varied core counts, and varied concurrency levels.
- Collectors with combiners: no lost elements when merging partial results.
- Race detection via tests and appropriate tools; **one passing run does not prove thread-safety**.

## 4. Meaningful measurement process: from correctness to latency and throughput

### Step 1 — Lock down workload and define the right result

Keep **the same input and same computation** for both versions. For instance, compare sequential `Arrays.stream(values).filter(...).map(...).sum()` with the exact same pipeline adding `parallel()`. Do not alter the algorithm, remove filters, or relax ordering conditions and treat it as a fair comparison.

Verify against an independent reference result (mathematical formula, small sample cross-check, assertions, or business spec). When results are not equivalent, stop benchmarking and fix logic first.

### Step 2 — Define both measurement targets

**Single-call latency:** each execution of one pipeline; measure many samples and report p50/p95/p99, median, max.

**Throughput:** determine tasks completed per second, input size per task, and concurrent caller count. If **one sequential caller invokes** 100 times, the result is only single-caller throughput, not server performance with 100 concurrent requests.

For HTTP services, also measure RPS, error rate, and end-to-end latency under steady and peak load; distinguish **offered load** (submitted requests) from **completed throughput** (requests actually finished).

### Step 3 — Warm-up, forks, and environment

The JIT compiler optimizes after code runs for a while; cold-start and steady-state metrics differ. To measure steady state, warm up first; benchmarks need multiple iterations and multiple JVM forks to reduce bias from JVM state.

Record clearly:

- JDK version, JVM flags, CPU cores/container quota, RAM, and GC.
- Source size, data distribution, key count, mapper weight, ordered vs. unordered.
- Benchmark caller threads, CPU/GC state, thermal/power throttling, background load.
- Ratio of sequential vs. parallel runs, plus warm-up/measurement iteration counts.
- Whether the benchmark measures **computation alone** or also DB reads, source allocation, and result serialization.

Do not change most factors at once. A good benchmark is reproducible and has a clear measurement target.

### Step 4 — Measure latency properly

In an ordinary Java snippet, `System.nanoTime()` measures **elapsed duration**; do not use `currentTimeMillis()` to deduce short time details. Collect many samples, sort, and extract percentiles. Do not print logs inside the measured region, as console I/O will dominate computation.

**Note:** a manual `nanoTime()` loop is only suitable for illustration/preliminary checks. JIT, dead-code elimination, GC, allocation, scheduling, and CPU sharing can skew results. When serious benchmarking is needed, use **JMH**.

### Step 5 — Measure throughput under matching load

With a batch of 100 calls finishing in 2 seconds, throughput for that exact batch and caller style is **50 calls/s**. Yet if a server handles 50 concurrent requests, each calling `parallelStream()`, total CPU can saturate and tail latency rise.

For server applications, test multiple concurrency/RPS levels and collect **latency distribution, completed throughput, errors, CPU, GC, heap, thread activity**. Watch for the saturation point: when increasing load no longer raises throughput while p95/p99 and queues grow, optimizing a single isolated request may not help the whole system.

### Step 6 — Decide against business constraints

Example criteria could be:

~~~text
Mandatory condition: correct result, no races/lost updates.
Latency SLO: p95 below committed threshold at target load.
Throughput: completed RPS not lower than baseline.
Resources: CPU, heap, GC, and thread count within budget.
~~~

Set thresholds from the real system rather than taking document examples as defaults. Keep parallel only when it improves **the important goals** without breaking remaining constraints.

## 5. Complete Java example: verifying correctness, preliminary p50/p95 and calls/s

The program below runs on JDK 17+ and uses only APIs available since Java 8. It intentionally separates **deterministic results** from **machine-dependent timings**. This is a small experiment tool to understand how measurements work, **not a replacement for JMH**.

Save as **`ParallelStreamMetricsDemo.java`**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.stream.Collectors;
import java.util.stream.LongStream;

public class ParallelStreamMetricsDemo {
    private static final int SIZE = 200_000;
    private static final int WARMUP = 10;
    private static final int REPETITIONS = 40;
    private static final long[] DATA =
            LongStream.range(0, SIZE).toArray();

    private static volatile long sink;

    static long calculate(boolean parallel) {
        LongStream stream = Arrays.stream(DATA);
        if (parallel) {
            stream = stream.parallel();
        }
        return stream
                .filter(x -> x % 3L == 0L)
                .map(x -> x + 1L)
                .sum();
    }

    static final class Metrics {
        final double p50Ms;
        final double p95Ms;
        final double callsPerSecond;

        Metrics(double p50Ms, double p95Ms,
                double callsPerSecond) {
            this.p50Ms = p50Ms;
            this.p95Ms = p95Ms;
            this.callsPerSecond = callsPerSecond;
        }
    }

    static Metrics sample(boolean parallel) {
        long[] latencies = new long[REPETITIONS];
        long batchStart = System.nanoTime();

        for (int i = 0; i < REPETITIONS; i++) {
            long begin = System.nanoTime();
            sink = calculate(parallel);
            latencies[i] = System.nanoTime() - begin;
        }

        long batchNanos = System.nanoTime() - batchStart;
        Arrays.sort(latencies);

        int p50Index = (int) Math.ceil(
                0.50 * latencies.length) - 1;
        int p95Index = (int) Math.ceil(
                0.95 * latencies.length) - 1;

        return new Metrics(
                latencies[p50Index] / 1_000_000.0,
                latencies[p95Index] / 1_000_000.0,
                REPETITIONS * 1_000_000_000.0 / batchNanos
        );
    }

    static void show(String name, Metrics m) {
        System.out.printf(Locale.ROOT,
                "%s: throughput=%.1f calls/s p50=%.3f ms p95=%.3f ms%n",
                name, m.callsPerSecond, m.p50Ms, m.p95Ms);
    }

    public static void main(String[] args) {
        // There are 66_667 numbers divisible by 3 in [0, 200_000).
        // Each number x contributes (x + 1) to the sum.
        long count = (SIZE + 2L) / 3L;
        long expected = 3L * count * (count - 1L) / 2L + count;

        long sequential = calculate(false);
        long parallel = calculate(true);

        List<Long> seqList = LongStream.range(0, 10)
                .boxed().collect(Collectors.toList());
        List<Long> parList = LongStream.range(0, 10)
                .parallel().boxed().collect(Collectors.toList());

        System.out.println("expectedSum=" + expected);
        System.out.println("sequentialSum=" + sequential);
        System.out.println("parallelSum=" + parallel);
        System.out.println("correct=" +
                (expected == sequential && expected == parallel));
        System.out.println("orderedEquivalent=" +
                seqList.equals(parList));
        System.out.println("emptyParallelSum=" +
                LongStream.empty().parallel().sum());

        if (sequential != expected || parallel != expected) {
            throw new AssertionError("Incorrect result");
        }

        // Warm up both modes before sampling.
        for (int i = 0; i < WARMUP; i++) {
            sink = calculate(false);
            sink = calculate(true);
        }

        // Order of the two measurement rounds can still introduce bias:
        // use JMH with multiple forks for real conclusions.
        Metrics seqMetrics = sample(false);
        Metrics parMetrics = sample(true);

        show("sequential", seqMetrics);
        show("parallel", parMetrics);
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 ParallelStreamMetricsDemo.java
java ParallelStreamMetricsDemo
~~~

**The first six lines of stdout will be:**

~~~text
expectedSum=6666700000
sequentialSum=6666700000
parallelSum=6666700000
correct=true
orderedEquivalent=true
emptyParallelSum=0
~~~

Then the program prints **two lines** labeled `sequential` and `parallel` with actual measured throughput, p50, and p95. Measurements **depend on current machine/JVM/load**, so there is no single timing stdout valid for all environments; do not invent fake numbers as run output.

### Explaining the design and limitations

- Same `DATA` array, same `filter`, `map`, and `sum`; only `parallel()` changes.
- Expected result `6_666_700_000` is computed by a **series formula** independent of the pipeline; both modes must match.
- `LongStream` reduces boxing, and `long` summation avoids `int` overflow here.
- `sink` is `volatile` so the result is consumed and harder to eliminate; that **does not replace JMH's blackhole/JIT controls**.
- `sample` uses `System.nanoTime()` for 40 runs and computes percentiles via *nearest-rank*; throughput is computed from completions over the whole batch's wall-clock time.
- `REPETITIONS = 40` is a small sample size: p95 is noisy. If p99 is needed, collect adequate samples and use dedicated benchmarking tools; do not infer reliable p99 from a few dozen calls.
- Both measurement loops run back-to-back and are sensitive to JIT/GC/cache/thermal effects. This code **only helps understand formulas and check correctness**, not justify claims that parallel is faster.
- `Collectors.toList()` on an ordered source keeps encounter order even though the pipeline uses `parallel()`. Do not infer that `forEach` actions also keep order.

### Why doesn't the code print a fixed "parallel speedup = 3.2x"?

Because speedup is a **measured result**, not an API property. With a 200,000-element array and cheap filter/map, parallel may be slower; multi-core machines, idle CPUs, or other loads can yield different results. Scientific reporting must take numbers from runs in the target environment, not from an arbitrary example.

## 6. Standard benchmarking with OpenJDK JMH

**JMH (Java Microbenchmark Harness)** is an OpenJDK project for measuring JVM performance more reliably than a hand-written `nanoTime()` loop. JMH supports warm-up, measurement iterations, multiple JVM forks, throughput/average/sample-time modes, and distribution reporting. It does not replace system-wide load testing, yet fits comparing two computational implementations in the JVM.

### 6.1. JMH benchmark template

This is **code for a JMH project**, not a program runnable solely with plain `javac`: it needs the `org.openjdk.jmh` dependency and annotation processing per official instructions. Generate a project from the OpenJDK JMH archetype and place the code in the project's benchmark sources:

~~~java
import java.util.Arrays;
import java.util.concurrent.TimeUnit;
import java.util.stream.LongStream;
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
@Fork(3)
@Warmup(iterations = 5)
@Measurement(iterations = 5)
@Threads(1)
@BenchmarkMode({Mode.Throughput, Mode.SampleTime})
@OutputTimeUnit(TimeUnit.MILLISECONDS)
public class ParallelStreamBenchmark {
    @Param({"1000", "100000", "1000000"})
    public int size;

    private long[] data;

    @Setup(Level.Trial)
    public void prepare() {
        data = LongStream.range(0, size).toArray();
    }

    @Benchmark
    public long sequential() {
        return Arrays.stream(data)
                .filter(x -> x % 3L == 0L)
                .map(x -> x + 1L)
                .sum();
    }

    @Benchmark
    public long parallel() {
        return Arrays.stream(data)
                .parallel()
                .filter(x -> x % 3L == 0L)
                .map(x -> x + 1L)
                .sum();
    }
}
~~~

JMH sets up data inside `@Setup(Level.Trial)` so the benchmark **does not accidentally measure array creation**. `@Param` tests multiple sizes to locate the break-even point. `@Threads(1)` measures a single JMH caller; the parallel pipeline can still use internal workers. To test multi-caller load, run a separate test suite with appropriate thread/concurrency settings while distinguishing result modes.

In JMH outputs, **`Mode.Throughput`** and **`Mode.SampleTime`** measure two different meanings. With `@OutputTimeUnit(TimeUnit.MILLISECONDS)`, throughput is expressed in operations per millisecond; convert units when comparing to calls/s if needed. `SampleTime` provides sample time distributions and percentiles. Do not mix a throughput column with latency time and compare larger/smaller directly.

You can generate a project from the [official JMH guide](https://github.com/openjdk/jmh), then use the archetype-configured Maven workflow:

~~~bash
mvn -DskipTests package
java -jar target/benchmarks.jar ParallelStreamBenchmark -f 3 -wi 5 -i 5
~~~

The commands above **apply inside a properly configured JMH project**; they are not plain Java build commands for a lone `ParallelStreamBenchmark.java` file. The flags represent forks/warm-up/measurement; depending on your project and current JMH version, adjustments may be needed to select the right benchmark. Do not pin a specific JMH version in the lesson unnecessarily.

### 6.2. Reading JMH results responsibly

- For throughput mode, **higher numbers** are better given the same unit and workload.
- For latency/average time, **lower numbers** are generally better, while also checking p95/p99 and resource cost.
- Compare **across multiple forks/iterations**, error margins, and spread; do not declare a winner from one run.
- Verify the benchmark actually computes the same result; avoid unwanted optimizations or elided computations.
- Separate **small/medium/large size** comparisons instead of testing only one size favorable to parallel.
- If benchmarking on a machine with background processes, small CPU quotas, or throttling, report those limitations.

## 7. Throughput and latency in multi-request applications

Single-caller JMH results do not fully reflect production. For instance, one request processing 1 million elements:

~~~text
Sequential: one request typically occupies roughly one CPU worker.
Parallel: one request may use multiple CPU workers simultaneously.
~~~

With 30 concurrent requests, the parallel version can increase contention with other requests or tasks using `ForkJoinPool.commonPool()` (this is common JDK implementation behavior, **not a fixed thread/pool guarantee for every context**). Single-request latency on an idle machine may drop, while p95 and overall server throughput under load degrade.

A useful load test needs:

- **Concurrency / arrival rate**: e.g., stepping from low to high per real load.
- **Completed RPS**, not just submitted requests.
- **p50/p95/p99 end-to-end latency** and timeout/error rates.
- **CPU utilization, core quota, heap, allocation, GC pauses, thread pools**, and wait times.
- **Result correctness** at every load level; detect timeouts, lost updates, and missing elements.
- **SLO thresholds**, e.g., p95 below requirement at target RPS, and CPU usage limits.

With DB or I/O workloads, remember waiting time does not automatically shrink via parallel Streams; increasing concurrent blocking tasks can also exhaust connection pools or worker threads. For I/O fan-out, consider async APIs or bounded executors, along with backpressure and timeouts.

## 8. Very common benchmark mistakes

### 8.1. Measuring once and concluding

~~~java
long begin = System.nanoTime();
input.parallelStream().map(...).count();
System.out.println(System.nanoTime() - begin);
~~~

This is **illustrative, non-standalone code**; calling `count()` in certain pipelines can even be optimized by Stream using source size info without traversing every mapper. So do not use `count()` to measure "map cost" assuming map actually ran. Choose a terminal operation that forces the desired work to execute and verifies the right result.

### 8.2. Skipping warm-up or running two versions under different conditions

First runs can include class loading and JIT warm-up. Always measuring parallel after sequential can introduce cache/JIT/GC bias. Use JMH, multiple forks, and balanced measurement plans; state input conditions and resources clearly.

### 8.3. "Optimizing" by sacrificing correctness

Dropping `forEachOrdered`, dropping `sorted`, or changing `findFirst` to `findAny` might run faster yet **measures a different problem**. Changing contracts requires an explicit business decision and new tests, not treating it as an equivalent optimization.

### 8.4. Using `ArrayList` or a shared accumulator variable in `forEach`

~~~java
// WRONG — shared mutable state, non-atomic:
long[] total = {0L};
LongStream.range(0, 1_000_000).parallel()
    .forEach(x -> total[0] += x);
~~~

Running a few times may happen to produce the right answer, yet `total[0] += x` is not atomic. Use `sum()` or a reduction with valid identity/associativity. Do not just replace with synchronized and assume a speedup: locking can wipe out parallel gains.

### 8.5. Comparing floating-point results unconditionally with `==`

Parallel execution can change `double` addition order and alter low bits, even though every element was processed. Choose comparison criteria based on real precision requirements, checking NaN, Infinity, and rounding losses.

### 8.6. Confusing single-caller throughput with server throughput

A single-thread benchmark loop running 100 pipelines sequentially may yield high `calls/s`, yet has not measured multiple requests sharing the same CPU. Do not publish it as system-wide RPS. Test concurrent load and measure completed throughput and tail latency.

### 8.7. Ignoring CPU and resource comparison

Parallel may shave off a little p50 while consuming much more CPU, increasing GC, or slowing other services. Optimize within **resource budgets and SLOs**, not a lone metric from a single isolated benchmark.

### 8.8. Missing statistics and reproducibility conditions

Reporting "parallel is 1.7× faster" without recording JDK, cores, input, iterations, load level, p95, and confidence/spread is insufficient for deployment. Keep raw results and repeat on production-like hardware.

## 9. Recommended benchmark report template

Reports need not be complex, yet must specify context. Example template:

| Field | Information to record |
| --- | --- |
| Problem and correctness | Pipeline, input, oracle/reference result, and pass/fail |
| Environment | JDK/JVM, CPU cores/quota, RAM, GC, load state |
| Data | Element count, distribution, source type, and mapper cost |
| Run mode | Sequential vs parallel, concurrency level, ordering |
| Methodology | JMH mode, forks, warmup, measurement; or load test |
| Latency | p50/p95/p99, units, sample size, spread |
| Throughput | calls/s or RPS, caller count condition, completed requests |
| Resources | CPU, heap, allocation, GC, and pool contention |
| Conclusion | Meets correctness/SLO, whether improvement is large and stable enough |

When varying dataset sizes or concurrency, record results across **multiple rows for multiple configurations**; do not cherry-pick only the prettiest configuration. In CI environments, benchmarks should run on low-noise or dedicated machines; otherwise, treat them as directional signals rather than strict pass/fail gates.

## 10. Checklist for deciding whether to use `parallelStream()`

1. **Check correctness first:** independent reference result, empty stream, large data, duplicates, boundaries, repeated runs, ordering, and side effects.
2. **Check Stream contracts:** stateless/non-interfering lambdas, associative reduction with valid identity, collector supporting parallel by contract.
3. **Keep workloads equivalent:** same data, same business algorithm, and same output.
4. **Measure latency:** p50/p95/p99 with an adequate sample size, not a single `nanoTime()`.
5. **Measure throughput:** completed calls/s or RPS, recording caller/concurrency count and load conditions.
6. **Measure resources:** CPU, memory bandwidth, allocation, GC, pool contention, and blocking.
7. **Check the break-even point:** test small/medium/large n; easily splittable sources and CPU-bound mappers stand a better chance.
8. **Test multi-request applications:** avoid lowering whole-server throughput in exchange for slightly lower idle latency.
9. **Use JMH for microbenchmarks, load tests for servers:** two tools answer two different kinds of questions.
10. **Apply only after clearing correctness and SLOs:** never trade away ordering/semantics for a nicer number.

**Takeaway:** There is no rule that "Parallel Streams are always faster". The right decision is to measure **correctness**, **latency**, and **throughput** under matching workloads/loads, while watching CPU/GC costs and reproducibility. When data is small or operations are cheap, `stream()` can be better. When sources split cleanly, work is heavy enough, combining is valid, and CPU headroom exists, `parallelStream()` can help — yet only real measurements confirm it.

## Current standard documentation

- [Oracle Java SE 26 — java.util.stream: parallelism, associativity, stateful operations, ordering](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html)
- [Oracle Java SE 26 — LongStream: parallel, sum, reduce, limit, and terminal operation behavior](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/LongStream.html)
- [Oracle Java SE 26 — Stream: non-interference, reduce, collectors](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [OpenJDK JMH — official documentation and Maven archetype](https://github.com/openjdk/jmh)
- [OpenJDK JMH sample — Benchmark modes (Throughput, AverageTime, SampleTime)](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_02_BenchmarkModes.java)
