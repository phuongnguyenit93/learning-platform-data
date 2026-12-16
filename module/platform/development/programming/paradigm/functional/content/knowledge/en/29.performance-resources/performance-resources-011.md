# Benchmarking with JMH, JVM Warmup, and Avoiding Skewed Benchmark Results

The two Java versions below carry out the same idea: traverse a list of numbers, skip odd ones, and sum the squares of even numbers:

~~~java
long total = numbers.stream()
    .filter(n -> n % 2 == 0)
    .mapToLong(n -> (long) n * n)
    .sum();
~~~

~~~java
long total = 0L;
for (int n : numbers) {
    if (n % 2 == 0) {
        total += (long) n * n;
    }
}
~~~

Which version is faster? The answer **cannot be inferred merely from using Stream or a loop**. Data size, collection type, boxing level, JIT optimizations, CPU cache state, thread count, and measurement methodology can all shift the outcome. Timing a loop with `System.nanoTime()` and concluding "Streams are 4x slower" usually lacks sufficient grounding.

**JMH (Java Microbenchmark Harness)** is the dedicated OpenJDK-ecosystem tool for measuring small Java snippets under harness control. It manages JVM warmup, multiple iterations, separate JVM processes, avoids several common measurement traps, and reports statistics. Yet JMH **cannot rescue** a benchmark with the wrong workload, unrepresentative inputs, or assertions that fail to prove two algorithms share the same semantics.

This lesson belongs to the **Performance and Resources** chapter of the **FUNCTIONAL_PROGRAMMING** module, aiming to master pure functions, immutable data, higher-order functions, composition, lazy evaluation, and trade-offs in Java. We use **Java 17** to focus on data-driven verification: functional abstractions make programs easier to reason about, while performance must be **measured properly, explained accurately, and placed in the right context**.

JMH examples use the `org.openjdk.jmh` API. You must set up a benchmark project with compatible JMH dependencies/annotation processors for your chosen version. This lesson does not assert any specific JMH version as the latest; pin versions in your project build to keep results reproducible.

## 1. Learning Objectives

After this lesson, you should be able to:

- Distinguish **microbenchmarking**, **macrobenchmarking**, load testing, profiling, and correctness testing.
- Configure benchmarks using `@Benchmark`, `@State`, `@Param`, `@Setup`, and `@TearDown`.
- Explain **JVM warmup**, tiered compilation, JIT, class loading, and why early calls differ from steady state.
- Understand that a **fork** is a separate JVM process, distinct from iterations or benchmark threads.
- Choose **Throughput, AverageTime, SampleTime, SingleShotTime** and units appropriate to the question.
- Spot **dead-code elimination**, constant folding, escape analysis, overly predictable benchmark inputs, cache/branch prediction, and unintended side effects.
- Use **return values or `Blackhole`** so results are observed.
- Verify semantic equivalence across `Stream`, primitive streams, loops, and parallel streams before measuring.
- Read reports of **score, error, confidence intervals, allocation/op, GC, and dispersion**, avoiding conclusions from a single number.
- Distinguish single-call latency from throughput under load, and know when JMH **is insufficient to evaluate a whole system**.

## 2. Before Measuring: What Question Are We Trying to Answer?

Do not start with `@Benchmark`. Write a falsifiable question first:

> "Given 8,192 integers already in memory, how much does the average cost of the `IntStream` version differ from the loop version on Java 17, with identical data and identical results?"

Or:

> "When a source has one million elements and per-element computation is heavy enough, does `parallelStream()` improve throughput over sequential processing when spare CPU capacity is available?"

Too vague:

- "Is functional programming slow?"
- "Is `map` better than `for`?"
- "Is Java faster than language X?"

Those questions conflate many uncontrolled variables.

### Distinguishing Measurement Types

| Measurement Type | Goal | Typically Suitable Tool/Method |
| --- | --- | --- |
| **Microbenchmark** | Cost of a small, relatively isolated piece of logic | JMH |
| **Macrobenchmark** | Performance of a large task or full workflow | Dedicated harness, realistic data |
| **Load test** | Throughput, latency, saturation, errors under concurrent load | Load generators, isolated test environment |
| **Profiling** | Where CPU, allocation, locks, or I/O are actually spent | JFR, async-profiler, or suitable profiler |
| **Correctness test** | Whether inputs/outputs and invariants hold | JUnit/unit/property tests |

JMH answers only the questions its workload and harness actually simulate. It **does not automatically prove** a choice will lower p99 latency of a multi-tier HTTP service.

## 3. Latency, Throughput, Allocation, and Footprint Are Distinct Quantities

**Latency** is how long one task takes to finish. **Throughput** is tasks completed per unit time. **Allocation rate** is memory allocated over an interval or per operation; **memory footprint** describes memory retained.

Compare two implementations:

- A processes 1,000,000 elements in 100 ms with few object allocations.
- B processes them in 90 ms while allocating a huge volume of temporary objects.

You cannot declare B "better" if the app faces GC pressure or tight heap bounds. Nor can you infer B boosts server throughput by 11% if the server is database-bound.

### Quantities to Distinguish

| Quantity | Meaning | Common Trap |
| --- | --- | --- |
| `ns/op` or `µs/op` | Time per operation as defined by the benchmark | Not necessarily end-to-end request latency |
| `ops/s` | Operations per second | "Operation" must mean the same thing across benchmarks |
| `B/op` | Bytes allocated per operation | Not retained heap footprint after GC |
| `alloc.rate` | Allocation speed during measurement | Not total RAM used |
| `gc.count` / `gc.time` | GC events and time during run | Zero events does not prove zero allocations |
| p95/p99 latency | Tail of response-time distribution | Requires right samples, workload, and sampling method |

A benchmark can **allocate less yet run slower**, or vice versa. State clearly which metric is being optimized and which metrics must not regress excessively.

## 4. Why Is Ad-Hoc `System.nanoTime()` Error-Prone?

A commonly seen snippet:

~~~java
long start = System.nanoTime();

for (int i = 0; i < 1_000_000; i++) {
    calculate(i);
}

long elapsed = System.nanoTime() - start;
System.out.println(elapsed);
~~~

This fails to reliably measure `calculate` because:

1. The JVM may still be **loading classes, initializing data, and JIT-compiling**.
2. `calculate(i)` returns a value that is discarded, so the compiler may eliminate the work.
3. Sequential `i` values and uniform loops may behave differently from real data.
4. Optimizations can **merge, transform, or simplify** the loop.
5. A single run suffers noise from GC, OS scheduling, CPU frequency, and background processes.
6. There is no clean separation between **warmup** and **measurement**.
7. A single sum hides variance across iterations/JVM processes.
8. Printing results/building fixtures can accidentally enter the timed region.

`System.nanoTime()` is useful for general timing tasks, yet a **trustworthy microbenchmark** requires a proper harness and experimental design beyond subtracting two timestamps.

### Worst Mistake: Timing an Algorithm That No Longer Runs

~~~java
// Example never to use as performance evidence:
for (int i = 0; i < 10_000_000; i++) {
    int value = i * 2;
}
~~~

Because `value` is never used, the compiler is allowed to eliminate work producing no observable effect. A benchmark looking "super fast" may actually be timing **a loop optimized nearly out of existence**.

## 5. How Does JMH Manage Experiments?

JMH structures a measurement into components:

~~~text
Select benchmarks and parameters
           │
           ▼
       JVM fork 1
           │
       @Setup(Level.Trial)
           │
       warmup iterations
           │
       measurement iterations
           │
       @TearDown(Level.Trial)
           │
           ▼
       JVM fork 2
           │
      (similar flow)
           │
           ▼
   Statistical summary and report
~~~

Depending on configuration, each JVM fork runs benchmark threads and multiple iterations. JMH keeps **warmup and measurement separate**, orchestrates `@Benchmark` calls, gathers data, and runs across independent processes to reduce bias from a single JVM state.

It does not "disable all optimizations" — JIT optimizations are part of what we want to measure. JMH simply helps measure **real, properly designed work** in a more reproducible environment.

### Five Terms to Remember

- **Benchmark method:** the operation or batch executed by JMH for measurement.
- **Iteration:** a timed execution window for warmup or measurement.
- **Fork:** a **separate JVM process**, with its own JIT profile, heap, and runtime state.
- **Benchmark thread:** a thread calling benchmark methods within a fork.
- **State/fixture:** data or resources managed according to a scope and lifecycle.

Do not equate "5 warmup iterations" with "5 method calls": each iteration usually invokes the benchmark **many times** within its configured duration.

## 6. Setting Up a JMH Project with Java 17

A convenient setup is generating a **separate JMH project** via OpenJDK JMH's Maven archetype `jmh-java-benchmark-archetype`. The template project typically sets up annotation processing, build plugins, and the executable benchmark jar:

~~~text
jmh-study/
  pom.xml
  src/main/java/
    example/
      LoopVsStreamBenchmark.java
  target/
    benchmarks.jar          ← after building with matching archetype config
~~~

Essential components in the Maven build:

- `org.openjdk.jmh:jmh-core` — API/harness.
- `org.openjdk.jmh:jmh-generator-annprocess` — annotation processor generating benchmark metadata.
- Compiler configuration for **Java 17** and packaging setup to execute the harness.
- Dependency versions **pinned in `pom.xml`**, avoiding silent version shifts between measurements.

**Do not merely add the JMH dependency and run a `main` method calling the benchmark directly**: that bypasses the harness lifecycle. Use the archetype, a fully configured build, or configure annotation processing/packaging per your chosen JMH version's docs.

With the template built successfully, typical commands are:

~~~bash
mvn clean verify
java -jar target/benchmarks.jar -l
java -jar target/benchmarks.jar LoopVsStreamBenchmark -f 2 -wi 5 -i 5 -w 1s -r 1s -t 1
~~~

Flag meanings:

| Flag | Meaning |
| --- | --- |
| `-l` | List benchmarks visible to the harness |
| `-f 2` | Run 2 JVM forks per configuration |
| `-wi 5` | 5 warmup iterations |
| `-i 5` | 5 measurement iterations |
| `-w 1s` | Warmup iteration duration |
| `-r 1s` | Measurement iteration duration |
| `-t 1` | One benchmark thread |

Command-line flags can **override annotations**; include the exact flags used in your result report. Exact build/jar paths depend on the project: `target/benchmarks.jar` applies to standard archetype setups, not automatically every Maven project.

### Inputs and Results Must Be Reproducible

In a dedicated benchmark repository, record clearly:

~~~text
JDK: Java 17 (specific distribution and update version)
JMH: version pinned in build
Command line: full flags
CPU/OS/container: runtime environment
Input: seed, sizes, data distribution
Output: score/error, B/op, GC if collected
~~~

That lets others understand the exact **conditions behind conclusions** instead of just seeing a table of numbers.

## 7. Minimal Benchmark: Returning Results to the Harness

~~~java
package example;

import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Warmup;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(2)
public class MinimalJmhBenchmark {

    @Benchmark
    public long arithmetic() {
        long a = System.nanoTime();
        long x = a ^ (a << 7);
        return x + 42L;
    }
}
~~~

This is a **JMH syntax example**, not a meaningful algorithm comparison: `System.nanoTime()` itself is a clock-reading call with platform costs, so the benchmark includes reading the clock. We use it here to show annotations and **returning a value to the harness**; real benchmarks below use controlled fixture data.

`@Benchmark` marks the measured method. `@Warmup`, `@Measurement`, `@Fork`, and `@BenchmarkMode` instruct how the harness runs. `@OutputTimeUnit` sets the reported time unit, not forcing the operation to execute in nanoseconds.

## 8. `@State`: Which Scope Owns Fixture Data?

Benchmarks usually need data prepared **outside the timed section**:

~~~java
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Level;

@State(Scope.Thread)
public static class InputState {
    @Param({"128", "8192", "262144"})
    public int size;

    public int[] values;

    @Setup(Level.Trial)
    public void prepare() {
        java.util.Random random = new java.util.Random(12345L);
        values = new int[size];

        for (int i = 0; i < size; i++) {
            values[i] = random.nextInt(1000);
        }
    }
}
~~~

This is a **`static` nested class inside a benchmark class** (or a public top-level class). `@Param` instructs JMH to run across different sizes. `@Setup(Level.Trial)` builds the array and pseudo-random values with a fixed seed **before measurement**.

### Important Scopes

| Scope | General Meaning | Use Case |
| --- | --- | --- |
| `Scope.Thread` | Each benchmark thread gets its own state | Avoid unintended mutable-state contention |
| `Scope.Benchmark` | State shared across a benchmark configuration in a fork | Measuring a read-only dataset or intentional contention |
| `Scope.Group` | State shared across threads in a group | Testing producer–consumer interaction or group contention |

**Scope does not make mutable objects thread-safe.** Using `Scope.Benchmark` while multiple threads mutate an `ArrayList` introduces a race condition by design. Match state scope to the behavior you want to measure.

### Keep Data Generation Out of the Benchmark Method If Measuring Processing Only

If comparing processing speeds on an existing array, do not let one method allocate `Random`/arrays inside `@Benchmark` while the other uses a pre-built array. Fixture creation must be identical or split into a separate measurement question.

## 9. `@Setup` and `@TearDown`: Choosing the Right Lifecycle Level

JMH provides lifecycle levels:

| Level | When Invoked? | Warning |
| --- | --- | --- |
| `Level.Trial` | Start/end of a configuration trial | Good for fixed data, long-lived resources |
| `Level.Iteration` | Before/after each iteration | Resetting data between measurement windows |
| `Level.Invocation` | Before/after every `@Benchmark` call | Lifecycle and timing overhead can distort tiny operations |

Example mutable state needing resets:

~~~java
@State(Scope.Thread)
public static class MutableState {
    int counter;

    @Setup(Level.Iteration)
    public void reset() {
        counter = 0;
    }
}

@Benchmark
public int increment(MutableState state) {
    return ++state.counter;
}
~~~

This benchmark measures incrementing **state changing across calls within an iteration**, not always starting from 0. If you want to measure "create new counter and increment once", design a different workload; do not just slap `@Setup(Level.Invocation)` on and assume setup overhead vanishes from micro-effects.

### Avoid `Level.Invocation` for Very Tiny Operations

`Level.Invocation` can help tests requiring exact resets, yet per-call setup/teardown carries overhead and alters how CPU/JIT observe the workload. If a benchmark takes only a few nanoseconds, such lifecycle hooks demand extreme care.

### Close Resources in the Right Owner

~~~java
@State(Scope.Thread)
public static class ResourceState {
    java.util.concurrent.ExecutorService executor;

    @Setup(Level.Trial)
    public void open() {
        executor = java.util.concurrent.Executors
            .newSingleThreadExecutor();
    }

    @TearDown(Level.Trial)
    public void close() {
        executor.shutdownNow();
    }
}
~~~

This illustrates lifecycle management (requiring matching annotation imports). It does **not** mean creating one executor per thread if the real app shares one pool. Fixtures must model **actual system ownership and concurrency**.

## 10. Warmup: The JVM Does Not Execute identically from Call One

When starting Java code, the JVM may need to:

- Load, link, and initialize classes.
- Initialize runtime subsystems.
- Interpret bytecode initially.
- Collect frequency and type profiles for hot paths.
- JIT-compile and optimize hot code.
- Recompile or deoptimize machine code when profiles or assumptions shift.
- Trigger GC, allocate memory regions, and warm CPU caches.

On common HotSpot JVMs, **tiered compilation** uses multiple compilation tiers, with C1 and C2 playing distinct roles. Details and thresholds depend on JVM settings; no fixed invocation count guarantees "JIT is completely done optimizing".

~~~text
JVM startup
  │
  ├── class loading / initialization
  ├── interpreter / initial compilation tier
  ├── hot-path profiling
  ├── optimized machine code
  └── recompile/deoptimization (if profile shifts)
                             │
                             ▼
                  more stable measurement
~~~

Hence JMH separates **warmup iterations** from **measurement iterations**. The goal is usually measuring steady state without mixing startup cost into microbenchmark numbers.

### Warmup Does Not Guarantee Absolute Stability

- Workloads with many paths may leave rare branches unwarmed.
- Inputs may spill out of CPU cache in some configs and fit in others.
- GC may skip warmup yet trigger during measurement.
- Compiler may optimize/deoptimize after measurement starts.
- CPU frequency, thermals, and OS scheduler still fluctuate.

**Inspect per-iteration numbers** and logs/profilers when needed; never treat "5 warmups" as an infallible law.

## 11. Fork: New JVM, Not New Thread

`@Fork(2)` typically launches **two separate JVM processes**, each with an independent JIT profile, heap, and runtime state.

~~~java
@Fork(3)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
public class ForkExample {
    @Benchmark
    public int work() {
        return 3 * 7;
    }
}
~~~

This remains a **purely syntactic annotation example**: `3 * 7` can constant-fold to `21`, not a real multiplication benchmark. It shows three distinct concepts:

| Component | Illustrative Value | Meaning |
| --- | --- | --- |
| Fork | 3 | Number of JVM processes per config |
| Warmup iteration | 5 per fork | Warming intervals excluded from primary score |
| Measurement iteration | 8 per fork | Intervals collecting score samples |

### Why Can a Single JVM Process Mislead?

- JIT already carries profiles from earlier runs.
- Benchmarks sharing one process can affect heap, caches, or loaded classes.
- One fork may hit random GC/OS noise.
- Benchmark execution order may accidentally favor one variant.

Running multiple forks **does not remove all noise**, yet helps expose variance across independent JVM states.

JMH also supports separate **warmup forks** or configurable JVM arguments; when used, report them explicitly since each option alters the experiment. For serious measurements, avoid habitually passing `-f 0` and treating results as independent.

## 12. Choosing `@BenchmarkMode` to Fit the Question

~~~java
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Mode;

@BenchmarkMode(Mode.Throughput)
public class ThroughputExample {
    // @Benchmark methods defined here.
}
~~~

JMH offers several modes:

| Mode | Typical Report | Fitting Question |
| --- | --- | --- |
| `Mode.Throughput` | `ops/s` (or ops/time unit) | How many operations complete in the window? |
| `Mode.AverageTime` | `ns/op`, `µs/op`, ... | What is the average time per operation? |
| `Mode.SampleTime` | Sampled time distribution, percentiles when exported | What do variance and timing tails look like? |
| `Mode.SingleShotTime` | Time for a single execution/batch | Exploring long operations or cold starts when designed right |
| `Mode.All` | Multiple modes | Expensive; do not use indiscriminately |

### Throughput Is Not Always the Reciprocal of End-to-End Latency

With one thread running non-overlapping sequential operations under a uniform operation definition, average time and throughput correspond closely. However, with **multiple benchmark threads**, async tasks, queues, or I/O, you cannot take `1 / throughput` and call it complete request latency.

For instance, a benchmark measuring only task submission:

~~~java
@Benchmark
public java.util.concurrent.CompletableFuture<String> submit() {
    return client.loadAsync("item");
}
~~~

If the call only **submits a task and returns a future**, JMH may measure mostly **submission cost**, not when network results finish. This benchmark also risks queuing unbounded unfinished tasks, shifting workload and memory usage.

To measure async query latency, measure from submission to completion, cap in-flight work, consume results, and coordinate explicitly. JMH does not automatically await a returned `Future`.

## 13. JMH Threads vs. Threads Inside the Algorithm

JMH configures benchmark thread count (e.g., `-t 4` or `@Threads`). That runs multiple threads **calling the benchmark method concurrently** per harness design. If the benchmark method itself calls `parallelStream()`, there are **two levels of concurrency**:

~~~text
JMH benchmark threads
     ├── Thread A ──► parallelStream() ──► Fork/Join workers
     ├── Thread B ──► parallelStream() ──► Fork/Join workers
     └── Thread C ──► parallelStream() ──► Fork/Join workers
~~~

Do not read `-t 4` as "the stream uses only four workers", nor assume raising JMH threads speeds up per-operation work. It can increase **common-pool contention, cache traffic, memory-bandwidth saturation, and lock contention**.

To compare **processing time of one dataset** between `stream` and `parallelStream`, starting with `-t 1` is reasonable. To measure **throughput across concurrent requests**, multiple benchmark threads can help, provided the workload matches real system behavior.

### `@State` Must Match Concurrency Level

`Scope.Thread` isolates state per benchmark thread. `Scope.Benchmark` shares state across threads. For read-only arrays, sharing can be valid; for mutable counters, it creates contention or races without proper synchronization.

Do not accidentally swap `Scope.Thread` for `Scope.Benchmark` and blame "functional programming is slow" when throughput drops; the benchmark may have injected a bottleneck **absent from the original algorithm**.

## 14. Dead-Code Elimination: Timing a Computation That Got Dropped

Compilers may legally eliminate code that does not affect observable behavior. Specifically, if a result is computed and **never used**, the timed code can be drastically simplified away.

~~~java
@Benchmark
public void wrongIgnoredResult() {
    long total = 0L;
    for (int i = 0; i < 1_000; i++) {
        total += i * 7L;
    }
    // total unused: work can be eliminated.
}
~~~

Never treat measurements from this benchmark as summation speed. The simplest fix is **returning the result**:

~~~java
@Benchmark
public long returnResult() {
    long total = 0L;
    for (int i = 0; i < 1_000; i++) {
        total += i * 7L;
    }
    return total;
}
~~~

JMH consumes returned values to prevent certain eliminations, yet the snippet above can still be **constant-folded** because the loop is completely deterministic. Returning a value is often **necessary**, **not a shield against every compiler optimization**.

### Do Not Fix by Printing Inside Loops

~~~java
@Benchmark
public void wrongWithPrint() {
    System.out.println(expensiveCalculation());
}
~~~

That measures **`System.out` synchronization and I/O**; differences between algorithms can be completely drowned out by console cost. Logging, DB writes, and file opens inside benchmarks distort the workload too.

## 15. Constant Folding and Overly Predictable Inputs

A benchmark:

~~~java
@Benchmark
public int fixedArithmetic() {
    return (10 + 20) * 30;
}
~~~

can simplify to **constant `900`** after optimization. It does not prove Java multiplication anywhere in an application costs near zero.

Similarly:

~~~java
@Benchmark
public int fixedStringLength() {
    return "FUNCTIONAL".length();
}
~~~

uses a constant string literal, allowing `String.length()` to optimize aggressively. If the real app handles request or file strings, this benchmark is **unrepresentative**.

### Using `@Param` and Realistic Fixture Data

~~~java
@State(Scope.Thread)
public static class LengthState {
    @Param({"alpha", "functional-programming", "benchmark"})
    public String input;
}

@Benchmark
public int measuredLength(LengthState state) {
    return state.input.length();
}
~~~

Note: `@Param` does not mean the compiler **cannot optimize anything**. The JVM can still inline, hoist, or optimize when valid; that is exactly the behavior to observe if real workloads behave similarly. The aim is **representative inputs and consumed outputs**, not forcing Java to run artificially slowly to look "real".

### Do Not Make Data Purely Random If Real Apps Have Structure

If a production parser sees 95% valid inputs, a benchmark feeding 100% invalid random strings measures **exception paths** instead of the common path. If real data is mostly cached, creating brand-new objects every call measures a different workload.

Input distributions, hit/miss ratios, string lengths, collection sizes, and branch ratios should reflect **the stated question**.

## 16. `Blackhole`: Consuming Results Without Mixing I/O into Measurements

When a benchmark generates multiple distinct values, JMH provides `org.openjdk.jmh.infra.Blackhole`:

~~~java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.infra.Blackhole;

@Benchmark
public void consumeItems(Blackhole blackhole) {
    for (int i = 0; i < 100; i++) {
        long candidate = ((long) i + 17L) * 31L;
        blackhole.consume(candidate);
    }
}
~~~

`Blackhole.consume(...)` gives JMH a way to **consume results**, preventing the compiler from treating them as unobservable. It carries its own cost and implementation mechanics, so `Blackhole` is not automatically better than **returning a final result**.

### When Prefer Returning?

If the benchmark actually computes "a checksum over an array", write:

~~~java
@Benchmark
public long checksum(InputState state) {
    long hash = 0L;
    for (int value : state.values) {
        hash = hash * 31L + value;
    }
    return hash;
}
~~~

This is clear and lets JMH observe the output. `InputState` here refers to the state defined in a benchmark class like Section 8; the snippet is standalone illustration.

### Do Not Overuse `Blackhole.consumeCPU`

JMH offers synthetic CPU burning for controlled scenarios, yet **never replace real algorithms with busy-waiting** to infer parser, mapper, or database speeds. Synthetic work suits testing harnesses or modeling CPU ratios, not replacing real workloads in design evaluations.

## 17. Complete Example: Loop vs. `IntStream`

This JMH class can be placed in:

~~~text
src/main/java/example/LoopVsStreamBenchmark.java
~~~

It measures the same computation over a **pre-built integer array**. All methods traverse all elements, select even numbers, square them, and sum into `long`.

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
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(2)
public class LoopVsStreamBenchmark {

    @Param({"128", "8192", "262144"})
    public int size;

    private int[] values;

    @Setup(Level.Trial)
    public void prepare() {
        Random random = new Random(2026L);
        values = new int[size];

        for (int i = 0; i < values.length; i++) {
            values[i] = random.nextInt(1000);
        }
    }

    @Benchmark
    public long loop() {
        long sum = 0L;

        for (int n : values) {
            if ((n & 1) == 0) {
                sum += (long) n * n;
            }
        }

        return sum;
    }

    @Benchmark
    public long intStream() {
        return Arrays.stream(values)
            .filter(n -> (n & 1) == 0)
            .mapToLong(n -> (long) n * n)
            .sum();
    }

    @Benchmark
    public long parallelStream() {
        return Arrays.stream(values)
            .parallel()
            .filter(n -> (n & 1) == 0)
            .mapToLong(n -> (long) n * n)
            .sum();
    }
}
~~~

### Why Is This Design Meaningful?

1. Same `values` and identical even-number selection logic.
2. Seeded `Random` runs only inside `@Setup(Level.Trial)`.
3. `int[]` avoids boxing differences while focusing on **loop vs. primitive Stream**.
4. All three methods return a meaningful `long`.
5. No logging, network, database, or mutexes enter the timed region.
6. `@Param` tests three data sizes to see when stream/parallel overhead is or isn't amortized.
7. The maximum possible sum on generated inputs stays far below `long` limits, so no overflow occurs in the fixture.

### Why Can We Not Conclude Just by Reading the Code?

JIT may optimize loops and streams differently; parallel streams split and merge data; CPU caches behave differently across sizes. "How much faster" can only be answered by measurements in a documented environment and configuration.

### Suggested Commands for the Built JMH Project

~~~bash
mvn clean verify
java -jar target/benchmarks.jar LoopVsStreamBenchmark -f 2 -wi 5 -i 5 -w 1s -r 1s -t 1
java -jar target/benchmarks.jar LoopVsStreamBenchmark -f 2 -wi 5 -i 5 -prof gc
~~~

The second command enables JMH's allocation/GC profiler, subject to JVM support/conditions. Do not skip running and invent benchmark numbers; the next section illustrates **how to read hypothetical numbers**, not real measured results.

## 18. Test Correctness Before Reading Benchmark Results

A benchmark is not a correctness test. Before comparing speeds, verify identical inputs yield identical outputs.

For Section 17's class, you can write a separate verification program:

~~~java
package example;

public final class VerifyBenchmarkSemantics {
    public static void main(String[] args) {
        LoopVsStreamBenchmark benchmark =
            new LoopVsStreamBenchmark();

        benchmark.size = 8192;
        benchmark.prepare();

        long expected = benchmark.loop();
        long sequential = benchmark.intStream();
        long parallel = benchmark.parallelStream();

        if (expected != sequential || expected != parallel) {
            throw new AssertionError(
                "implementations differ in result"
            );
        }

        System.out.println("Same result: " + expected);
    }
}
~~~

This is **a correctness check reusing the logic**; never use this `main` for performance timing. In real projects, turn this into JUnit tests calling algorithm functions decoupled from JMH classes, reducing drift between benchmarks and production code.

Additional edge cases to test: empty arrays, single element, all even, all odd, large thresholds, multiple sizes, and different distributions. When comparing variants with side effects or order sensitivity, check **effect count/order** per contract too.

## 19. Boxing: `Stream<Integer>` Is Not Like `IntStream`

Another variant uses `Integer` objects:

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> boxed = values.stream()
    .map(n -> n * 2)
    .collect(Collectors.toList());
~~~

Here `values` is assumed to be `List<Integer>`, not `int[]` from the earlier example. `Stream<Integer>` passes wrapper object references. `IntStream` passes primitive `int`s in its API; the two designs can differ in **allocation, memory access, and boxing/unboxing overhead**.

### Measure the Right Question

To know "how much does switching primitive data to boxed cost?", design targeted benchmarks comparing:

~~~java
// Primitive traversal:
Arrays.stream(intArray).map(n -> n * 2).sum();

// Creating Stream<Integer> via boxing:
Arrays.stream(intArray).boxed()
    .map(n -> n * 2)
    .mapToInt(Integer::intValue)
    .sum();
~~~

Do not assume every element allocates exactly one wrapper object on every run: `Integer` caching, escape analysis, JIT optimization, and result consumption can make actual allocations differ from syntax intuition. If allocation matters, **measure with `-prof gc`** and interpret against the workload.

### Avoid Benchmarking "Two Different Algorithms"

If variant A uses `IntStream` and B uses `Stream<Integer>`, yet one also parses, sorts, or builds a list, results **do not reflect boxing overhead alone**. To isolate a cause, change **one variable at a time** or split into separate experiments.

## 20. Choose Meaningful Input Sizes and Distributions

A benchmark testing only `size = 10` can yield opposite conclusions from `size = 1,000,000`. Running on all-even numbers has different branch behavior from 50% even / 50% odd data.

### Four Important Data Dimensions

| Dimension | Examples | Impact |
| --- | --- | --- |
| **Size** | 16, 1,024, 1,000,000 | Fixed overhead vs. per-element cost |
| **Distribution** | 0%, 50%, 100% pass filter | Branch prediction, downstream work |
| **Shape** | Array, ArrayList, LinkedList, map, tree | Cache locality, traversal cost |
| **Lifetime** | Pre-existing vs. newly allocated objects | Allocation, cache, GC, escape analysis |

When testing `filter` on production data where 90% pass, a 50/50 fixture is just **a different scenario**, not "random so representative of everything".

### Do Not Put `Random` Inside Every Invocation If Measuring the Pipeline

~~~java
@Benchmark
public long wrongRandomInside() {
    java.util.Random random = new java.util.Random();
    int[] input = random.ints(10_000).toArray();
    return java.util.Arrays.stream(input).sum();
}
~~~

This measures **RNG initialization, array allocation, value generation, and summing**. That is fine if **that whole sequence is the problem under study**, yet wrong if presented purely as `Arrays.stream(input).sum()`.

**Good design defines the workload first, then deliberately decides whether setup/allocation belongs inside the operation.**

## 21. Measuring Allocation and GC with Profilers

A common concern with functional style in Java is **intermediate object** count. Yet `map`, `filter`, or lambda syntax alone cannot determine **how many bytes are actually allocated** after JIT optimization.

JMH has a GC profiler typically run via:

~~~bash
java -jar target/benchmarks.jar LoopVsStreamBenchmark -prof gc -f 2 -wi 5 -i 5
~~~

Depending on JMH/JVM, reports can include metrics like:

~~~text
gc.alloc.rate
gc.alloc.rate.norm
gc.count
gc.time
~~~

`gc.alloc.rate.norm` is commonly read for **allocation normalized per operation**, e.g., `B/op`. `gc.count` and `gc.time` reflect GC events during the run. Exact names/units/availability vary by environment, so read actual output headers.

### Allocation Does Not Equal Memory Leak

Suppose:

~~~text
Option A: 100 B/op, returns in 4 µs/op
Option B: 800 B/op, returns in 3 µs/op
~~~

These are **hypothetical illustrative numbers**, not executed benchmark results. Option B allocates more yet has lower average time. That might work fine for low-rate workloads, while creating GC pressure as throughput scales.

A **memory leak** occurs when unneeded objects stay referenced, causing retained memory to grow unintentionally. **High allocation rate** can involve short-lived objects collected cleanly; the two phenomena are not identical.

### Why Does `gc.count = 0` Not Prove Zero Allocation?

In a short measurement window, the heap may have plenty of free space without triggering GC. The program may still be allocating heavily. Combine **`B/op`, allocation rate, GC time, and real data** rather than inferring from one counter.

### Profilers Also Affect the System

Some profilers add overhead or require specific JVM flags/permissions. Therefore:

1. Use profilers to **find causes**.
2. Re-measure baselines under identical settings when comparing scores.
3. Explicitly note which profiler was active in each run.

Never mix profiled scores with unprofiled scores without stating the difference.

## 22. Escape Analysis, Scalar Replacement, and Objects "Visible in Code"

Java can optimize away allocations when proving an object **need not exist as a distinct object with observable identity** in a given context.

~~~java
record Pair(int a, int b) {}

static int addPair(int left, int right) {
    Pair pair = new Pair(left, right);
    return pair.a() + pair.b();
}
~~~

In source code, `new Pair(...)` appears. Yet because `Pair` neither escapes the method nor needs real identity, the JIT may apply **escape analysis/scalar replacement** to reduce or eliminate heap allocation in machine code.

There is no promise that **every record** avoids allocation; it depends on usage, JIT, inlining, and runtime context.

### Why Can Benchmarks Mismeasure Object Allocation?

If you construct an object and prevent it from escaping:

~~~java
@Benchmark
public int constructAndRead() {
    Pair pair = new Pair(10, 20);
    return pair.a() + pair.b();
}
~~~

the compiler may aggressively optimize away both object creation and addition. This benchmark measures **the expression in that JIT context**, not necessarily "the cost of allocating every `Pair` in production".

If the real app stores `Pair`s in collections, caches, or passes them across APIs, escape behavior changes and real allocations occur. Measuring "build and retain 100,000 records" requires ensuring data is actually **retained as output**, not optimized away.

### Trade-Offs of Purity

Functional style favors creating new values over mutating shared data, usually improving reasoning and concurrency safety. Allocation cost must be measured on **real data shapes and lifetimes**. Never assume "immutability is slow because it always copies everything" — persistent structures, sharing, and JIT optimizations can change costs substantially; nor assume "JIT deletes all allocations".

## 23. CPU Cache, Locality, and Memory Can Overshadow Lambda Overhead

Much of modern performance hinges on how data moves through memory hierarchy:

~~~text
CPU register
     │
   L1 cache
     │
   L2 cache
     │
   L3 cache
     │
     RAM
~~~

Contiguous data in `int[]` generally has better **locality** than a network of reference-linked objects. Yet for tiny array benchmarks, everything fits in cache; for large arrays, RAM latency and memory bandwidth can dominate.

### Example of Two Structures That Differ

~~~java
int[] primitive = new int[100_000];
java.util.List<Integer> objects =
    new java.util.ArrayList<>(100_000);
~~~

`int[]` stores primitives contiguously. `ArrayList<Integer>` stores a reference array plus wrapper objects; memory footprint depends on wrapper reuse and implementation. Comparing an algorithm on `int[]` against one on `List<Integer>` mixes **data structure differences** with **pipeline style**.

### Do Not Shrink Data Below Cache Size Just for Pretty Numbers

If real workloads touch 50 MB per request, benchmarking 64 cache-resident elements tests a different regime. Conversely, if the real service processes 20 elements, a 50 MB benchmark exaggerates memory-bandwidth effects.

### False Sharing in Concurrent Benchmarks

When multiple threads update distinct fields sitting on the same cache line, **false sharing** can arise: cores must coordinate cache lines even though logic shares no variable.

It is a real source of discrepancies in multi-threaded/counter benchmarks. Yet never immediately add manual padding or internal JVM annotations to fix an unprofiled result; the true bottleneck could be locks, heap allocation, or I/O.

## 24. Branch Prediction and Choosing Representative Input Distributions

Two `filter` runs with the same element count can have different speeds because value order creates different **branch patterns**.

~~~java
int[] predictable = {0, 2, 4, 6, 8, 10, 12, 14};
int[] mixed = {0, 7, 4, 3, 12, 1, 8, 9};
~~~

When checking `(n & 1) == 0`, the first array hits only the true branch, whereas the second alternates branches. JIT/CPUs can optimize/predict branches better on patterned data. That does not prove `if` syntax is good or bad; it proves **data distribution is part of the workload**.

### Designing Distinct Scenarios

- All valid elements.
- All invalid elements.
- 50/50 randomly shuffled inputs.
- 50/50 grouped contiguous blocks.
- Production-like distribution generated with a fixed seed.

If optimizing a parser seeing 95% valid requests, report results **on the 95/5 distribution** alongside boundary scenarios. Never collapse scenarios with disparate costs into one vague "parser speed score".

## 25. Benchmarks with Internal Loops: How Much Work Is One Invocation?

In a method:

~~~java
@Benchmark
public long batch1000(InputState state) {
    long total = 0L;
    for (int i = 0; i < 1_000; i++) {
        total += state.values[i % state.values.length];
    }
    return total;
}
~~~

JMH treats **one call to `batch1000` as one invocation**. If reported as `µs/op`, "op" defaults to **one batch of 1,000 additions**, not one individual addition.

### Pitfall to Avoid

~~~text
Benchmark A: one invocation = read 1 element
Benchmark B: one invocation = read 1,000 elements
~~~

Directly comparing `ops/s` of A and B and claiming A is 1,000x faster **compares different units of work**.

JMH offers `@OperationsPerInvocation` to declare logical operations per call when appropriate, yet the author must verify division/normalization truly matches the workload. Never blindly attach 1,000 if loop iterations perform unequal work or exit early.

### Do Not Use Loop Batching to Hide State Mutation

If `state.values` mutates each iteration, later iterations see different inputs than earlier ones. The benchmark may measure a system warming up, filling caches, or mutating data rather than a uniform operation.

When batching, verify:

1. What defines **one logical operation**?
2. How many logical operations are inside one invocation?
3. Are operations independent or sharing state?
4. Are results observed and verified correct?
5. Do reported `B/op`/`ns/op` match the intended unit?

## 26. `parallelStream`, JMH, and Common Pool Contention

In standard JDK implementations, ordinary parallel streams use Fork/Join and typically share the common thread pool. A benchmark measuring `parallelStream()` must note:

- **One method invocation** can run across multiple workers.
- Workers are a JVM-wide shared resource; other benchmarks or async tasks can contend.
- JMH `-t N` spawns multiple benchmark threads, each potentially launching its own parallel pipeline.
- `sorted`, `distinct`, `limit`, `forEachOrdered` may coordinate around encounter order.
- Source `Spliterator` dictates data splitting quality.
- Callbacks with shared mutable state can produce **wrong** results before performance even matters.

### Meaningful Comparisons

Run `-t 1` for `loop`, `intStream`, and `parallelStream` in Section 17 to inspect **single-batch latency** with minimal contention. Then, if production serves concurrent requests, run a separate experiment with **appropriate thread counts, mixed load, and CPU limits**.

Do not publish one combined conclusion from two experiments answering different questions.

### Never Put Blocking I/O into a CPU Benchmark

~~~java
@Benchmark
public java.util.List<Customer> wrongMixedWorkload() {
    return ids.parallelStream()
        .map(repository::load) // Potentially blocking I/O.
        .toList();
}
~~~

This is **illustrative code** with application-provided `ids`, `Customer`, and `repository`. It measures many things at once: I/O, connection pools, thread blocking, external servers, and Stream overhead. To evaluate a pure FP algorithm, separate data fetching from transformation. To evaluate **I/O concurrency**, use load tests or dedicated harnesses with controlled queues, timeouts, and real resources.

## 27. Reading JMH Output: What Does `Score ± Error` Mean?

A **hypothetical** report, solely for practicing interpretation:

~~~text
Benchmark                         (size)   Mode  Cnt   Score   Error   Units
LoopVsStreamBenchmark.loop            128   avgt   10   0.08 ± 0.01  us/op
LoopVsStreamBenchmark.intStream       128   avgt   10   0.22 ± 0.02  us/op
LoopVsStreamBenchmark.loop           8192   avgt   10   4.10 ± 0.40  us/op
LoopVsStreamBenchmark.intStream      8192   avgt   10   4.80 ± 0.50  us/op
~~~

These numbers **are fabricated to illustrate format**, not empirical results, and must never be used to claim Java speed ratios. In real runs, JMH formats columns and ± margins according to the JMH version used.

| Field | Interpretation |
| --- | --- |
| Benchmark | Measured method/configuration |
| Parameters | `@Param` values, e.g., `size` |
| Mode | `avgt`, `thrpt`, `sample`... |
| Cnt | Number of aggregated measurement iterations/samples in the report |
| Score | Central estimate according to mode |
| Error | Error margin/confidence info reported by JMH |
| Units | Units, e.g., `us/op` or `ops/s` |

### "Error" Is Not a JVM Speed Bound

JMH reports statistical confidence intervals for the score (typically at a high confidence level), yet statistical assumptions and sample counts have limits. `Score ± Error` **does not** mean "every production call falls within this range", nor does it equal min/max.

If two results have large errors or inter-fork variance, do not declare "3% faster". Inspect per-iteration/fork data, remove uncontrolled noise, increase samples appropriately, and confirm identical conditions.

### Be Careful with Units When Comparing Ratios

If A takes 10 µs/op and B takes 5 µs/op for **the same operation**, B takes half the time per op, roughly a 2x time speedup. When measuring throughput, **higher scores are better**, whereas for average time, **lower scores are better**.

Never directly compare `100 ops/s` against `10 ms/op` without converting units and checking the concurrency model.

## 28. Distinguishing Noise, Regressions, and Meaningful Improvements

A JMH run can show variance due to:

- OS thread scheduling switches.
- CPU frequency changes from thermal/power limits.
- GC or JIT activity during measurement.
- Background services, antivirus, or CI agents competing for CPU.
- VM/container **CPU throttling**.
- Fixture data inadvertently distributed differently across code versions.
- Changes in JDK, GC, or JVM flags.

### A Sounder Comparison

1. Record baseline before changing code.
2. Keep JDK, machine, flags, inputs, and thread/fork/iteration counts identical.
3. Measure the new version in the same environment.
4. Compare the difference **against the variance of both**.
5. Verify correctness/contract remain unbroken.
6. Confirm the change improves an **important application metric**.

If old is `10.0 ± 1.5 µs/op` and new is `9.8 ± 1.7 µs/op` in a hypothetical output, there is no strong basis to claim a sustainable 2% win. Conversely, cleanly separated distributions across multiple forks and representative workloads provide stronger evidence.

### Reliability Is Not Just Statistical Significance

A "statistically significant" improvement on an operation taking 0.01% of request time may have **zero product significance**. In the spirit of Amdahl's law, identify what fraction of total load that code actually represents.

The value of performance work lies in **fixing true bottlenecks**, not polishing isolated microbenchmark numbers.

## 29. Diagnosing Anomalous Results: Verify What Work Actually Ran

Suppose a benchmark of an apparently CPU-heavy calculation reports near-zero time. Before celebrating a "successful optimization", investigate:

1. **Was the result used?** Returned or passed to `Blackhole.consume`?
2. **Did inputs actually vary during measurement?** Or get constant-folded/hoisted?
3. **Did you accidentally measure something else?** E.g. cache hits, Future submission, or empty arrays?
4. **Is data the right size?** Check fixtures and `@Param`.
5. **Was a path left unwarmed?** E.g. exception paths or rare branches.
6. **Is there high variance across iterations/forks?**
7. **Did JIT compilation/deoptimization or GC happen during measurement?**

### Inspecting JVM Behavior

Java 17 supports unified JVM logging. For example, when investigating GC:

~~~bash
java -Xlog:gc* -jar target/benchmarks.jar LoopVsStreamBenchmark -f 2
~~~

This command is just **one way to enable logs**, not a recommended final benchmark configuration for every run. Heavy logging adds overhead and alters measurements, especially when streaming to console.

A solid workflow:

~~~text
Anomalous result
       │
       ▼
Verify correctness + workload
       │
       ▼
Verify input/fixture and output consumption
       │
       ▼
Inspect per-iteration/fork data
       │
       ▼
Run targeted profiler / JVM logs
       │
       ▼
Re-measure with minimal, controlled config
~~~

### Profiling and Benchmarking Are Different Measurements

Profilers reveal **hot CPU call paths or allocation hotspots**. JMH measures **operation cost** in a constructed scenario. Use profilers to form hypotheses, then valid benchmarks to test them — do not treat profiler samples as exact cost counts of a Java operation.

## 30. Cold-Start vs. Warm-State Benchmarks: Do Not Mix Two Goals

Warmup fits when measuring **steady-state throughput/latency** of code invoked repeatedly in a long-running service. Yet some programs care about:

- A CLI running once and exiting.
- Serverless functions with cold starts.
- Build/compile tools launching a fresh JVM per invocation.
- Dynamically loaded parsers running only a few times.

There, **startup overhead**, class loading, or unoptimized JIT execution can dominate user-visible latency. Publishing only post-warmup JMH numbers **ignores the exact cost users pay**.

### Two Questions Need Two Measurements

| Question | Starting Method |
| --- | --- |
| Once the JVM reaches steady state, how long does `map`/`reduce` take? | JMH warmup + measurement, multiple forks |
| From process launch to first response, how long does it take? | End-to-end cold-start benchmark, fresh processes, repeated runs |

`Mode.SingleShotTime` can support some cold-operation tests in JMH with proper design and lifecycles. Still, **JMH launching and coordinating the JVM** is not automatically equivalent to production end-to-end startup. Measuring true startup usually needs a harness **spawning fresh processes and recording readiness/response**.

### Do Not Crank Up Warmup to "Fix" Every Result

If the goal is cold start, raising warmup measures the wrong thing. If the goal is steady state yet data stays noisy, find the cause in workload, GC, JIT, or the system — do not just keep adding iterations until pretty numbers appear.

## 31. Benchmarking Effects and I/O: Model Boundaries Clearly

A good microbenchmark can measure a pure mapping step:

~~~java
static InvoiceView toView(Invoice invoice) {
    return new InvoiceView(
        invoice.id(),
        invoice.totalCents()
    );
}
~~~

Yet if a benchmark bundles:

~~~java
Invoice invoice = repository.loadInvoice(id);
InvoiceView view = toView(invoice);
httpClient.send(view);
~~~

then timings reflect **database, network, connection pools, serialization, retries, and external limits**. If the question is "is `toView` fast?", isolate I/O adapters and benchmark the pure function on prepared fixtures.

If the question is "is the invoice API fast?", do not rely solely on JMH for `toView`; run **integration/load testing** on appropriate infrastructure.

### Can JMH Call I/O?

It is not technically forbidden: JMH can invoke I/O operations. However, measurements will be heavily shaped by external services, wait times, throttling, contention, and fixture resets. Microbenchmark precision issues can be **completely drowned by I/O bottlenecks**.

Therefore:

- JMH can be used to measure a **tightly controlled I/O abstraction** (e.g., internal buffers or in-memory serialization).
- For **real HTTP/JDBC**, supplement with load tests and isolated test systems having deadlines and resource cleanup.
- Never fake I/O with `sleep(10)` and conclude the algorithm yields matching production throughput.
- Never benchmark operations performing **writes/requests** against production systems.

### Blocking Costs Can Mask Allocation Effects

If each DB query takes 20 ms, a few nanoseconds difference in a transform lambda is rarely an optimization priority. Conversely, if a pure pipeline runs hundreds of millions of times per second, allocations/copying can matter greatly.

The goal is **matching measurement level to bottleneck scale**.

## 32. Fair A/B Experiment: From Hypothesis to Decision

Consider a reporting app with two designs:

**A.** Use `Stream` with `filter`, `map`, `collect` to produce immutable output.

**B.** Use a loop with a local mutable `ArrayList`, then `List.copyOf` to return a snapshot.

We want to know not just "which is faster", but also:

1. On identical inputs, do both produce **identical elements, ordering, and error rules**?
2. Does B truly avoid leaking the mutable list outside?
3. Does A accidentally box or allocate extra intermediate objects?
4. What are production source sizes and filter selectivities?
5. What are requests/second and CPU/GC budgets?

### Step-by-Step Measurement Plan

~~~text
Step 1: Define result contract
            │
            ▼
Step 2: Correctness tests for A/B
            │
            ▼
Step 3: Classify workload (CPU/GC/I/O)
            │
            ▼
Step 4: JMH on representative fixtures
            │
            ├── small / medium / large sizes
            ├── varied filter selectivities
            └── score + B/op + GC
            │
            ▼
Step 5: Profile to confirm hotspots
            │
            ▼
Step 6: Load test on real app flow
            │
            ▼
Step 7: Decision + record measurements
~~~

If JMH shows the loop saves 10% of one function's cost yet that function represents 1% of total latency, expected end-to-end gain may be tiny. If the change also makes code harder to test or risks state mutation bugs, weigh **performance, clarity, and maintenance cost**.

### Do Not Optimize One Case While Breaking Another

An optimization for 100,000-element arrays might allocate more on 10-element arrays, while most production requests carry 10 elements. Use a **scenario matrix weighted by workload frequency** to assess total value.

## 33. Functional Laws Help Benchmark Semantically Equivalent Variants

Functional programming provides reasoning tools to **derive implementation variants preserving semantics**.

Composition example:

\[
\operatorname{map}(g,\operatorname{map}(f,xs))
=
\operatorname{map}(g\circ f,xs)
\]

In a domain of pure functions and collections sharing ordering rules, two forms typically produce **equivalent values**:

~~~java
import java.util.List;

List<Integer> first = numbers.stream()
    .map(n -> n + 1)
    .map(n -> n * 2)
    .toList();

List<Integer> second = numbers.stream()
    .map(n -> (n + 1) * 2)
    .toList();
~~~

If `numbers` is a non-null `List<Integer>` not mutated during traversal, both pipelines express the same data transformation. Benchmarking them explores JIT/fusion/overhead, yet **do not assume fusion happens in every situation**.

### When Laws No Longer Hold Observationally

~~~java
AtomicInteger calls = new AtomicInteger();

List<Integer> values = numbers.stream()
    .map(n -> {
        calls.incrementAndGet(); // Side effect.
        return n + 1;
    })
    .map(n -> n * 2)
    .toList();
~~~

If callbacks are skipped or merged, call counts or effect ordering can change depending on transformation. Pure functional laws **do not protect side effects**, especially with Stream short-circuiting, laziness, or parallelism.

### Essentials to Keep Constant When Comparing Composition Benchmarks

- Same element count and identical data.
- Same return type and output order when contracted.
- Same overflow, null, and exception policies.
- No callbacks mutating external state when comparing pure transformations.
- Never add logging/metrics to one variant and omit them from the other.
- Same definition of "what is one operation" and equal work.

In **FUNCTIONAL_PROGRAMMING**, laws like associativity, identity, map fusion, and composition help identify **semantically equivalent transformations**. JMH is the tool verifying **their real runtime cost on the JVM**, not a substitute for math or tests to define correctness.

## 34. Common Mistakes and How to Spot Them

| Mistake | Why Results Skew | Improvement |
| --- | --- | --- |
| Running `main` once with `nanoTime()` | JIT, GC, scheduler, and class loading are unstable | Use JMH, warmups/measurements, and forks |
| Leaving computation results unused | Compiler can eliminate work | Return result or `Blackhole.consume` |
| Measuring on fixed literals | Constant folding/inlining can erase work | Use state/param data reflecting workload |
| Creating `Random` and arrays inside timed code unintentionally | Measures setup/allocation too | Use `@Setup(Level.Trial)` when appropriate |
| Different benchmark methods using different data | No longer comparing same workload | Identical fixtures, seeds, and distributions |
| One variant on `int[]`, another on `List<Integer>` | Mixes boxing/cache effects with Stream | Separate data-structure experiments |
| Skipping correctness tests before measuring | Faster variant may be wrong | Test contract on identical inputs |
| Overusing `@Setup(Level.Invocation)` | Lifecycle overhead distorts tiny ops | Pick proper level and account for cost |
| Forgetting `@Benchmark` runs repeatedly | State accumulates unintentionally | Reset or design fixtures intentionally |
| Thinking warmup means a few sample calls | Each iteration runs many invocations | Understand warmup duration and iterations |
| Believing warmup guarantees permanent JIT stability | Rare branches, GC, deopts still happen | Inspect per-iteration outputs and profile |
| Using one fork to announce a small speedup | Results depend on random JVM state | Multiple forks, report variance |
| Setting `-f 0` for speed and claiming independent results | Fails to isolate JVM processes | Separate forks for solid conclusions |
| Confusing `-t 4` with four stream workers | Two distinct concurrency layers | Separate benchmark threads and parallel workers |
| Using `parallelStream` on tiny sets | Split/merge overhead outweighs gain | Measure across sizes and workloads |
| Measuring `CompletableFuture` only at submit | Excludes actual task completion time | Define completion point and cap in-flight |
| Running parallel benchmarks on a busy machine | Uncontrolled contention | Controlled environment or disclose load |
| Printing to console inside `@Benchmark` | I/O/locks overwhelm algorithm | Observe results via return/`Blackhole` |
| Reading `0 GC` as `0 allocation` | Heap may just not need collection yet | Check `B/op` and allocation rate |
| Treating `new` in source as guaranteed heap allocation | Escape analysis/JIT may optimize away | Measure allocations in matching scenario |
| Comparing `ns/op` vs `ops/s` as unrelated | Different units/optimization directions | Convert and check concurrency model |
| Confusing `Score ± Error` with production min/max | Statistical interval does not bound every call | State scope/method/uncertainty |
| Declaring speed winners with overlapping errors | Noise may exceed difference | Improve precision, inspect raw/fork data |
| Trusting microbenchmarks to predict API p99 | Ignores DB, queues, threads/GC under load | Add end-to-end load tests |
| Measuring only large sizes when prod uses small ones | Optimizes the wrong regime | Measure size matrix weighted by frequency |
| Testing parsers only on valid inputs when prod sees errors | Misses exception paths and branch distributions | Include realistic error distributions |
| Benchmarking side-effecting mappers in parallel | Outputs and timings suffer races | Separate functional core and effects |
| Comparing profiled scores against unprofiled baselines | Profiler adds overhead | Separate diagnostic runs from comparison runs |
| Omitting JDK, JMH, flags, and data | Others cannot reproduce | Save experiment manifest |
| Measuring cold start with long warmup | Measures wrong target | Separate cold-start and steady-state |
| Picking a "fast" variant that breaks invariants | Speed never compensates for wrongness | Lock contract first, measure second |

**Any benchmark must answer three questions:** "What is the workload?", "How are results observed?", and "Which variables were controlled?". Without answers, numbers—no matter how many decimal places—remain untrustworthy.

## 35. Practice Exercises

Exercises target **Java 17**. To practice JMH, use a separate benchmark project with the harness properly configured. You do not need to run every exercise on one machine; each should include **hypothesis, correctness checks, input design, metrics, measured results, and inference limits**.

### Exercise 1 — Classifying Performance Questions

Classify these four questions as microbenchmark, macrobenchmark, load test, or profiling:

1. How long does `IntStream.sum()` take on an array of 8,192 numbers?
2. What is the p95 latency of a report-generation endpoint at 200 requests/s?
3. Why are so many `InvoiceDto` objects being allocated?
4. How long does a batch reading DB, processing, and exporting a file take?

Explain why using JMH for all four questions can yield wrong conclusions.

### Exercise 2 — Catching `nanoTime()` Measurement Flaws

Given:

~~~java
long start = System.nanoTime();
for (int i = 0; i < 10_000_000; i++) {
    int x = i * 2;
}
System.out.println(System.nanoTime() - start);
~~~

State at least five reasons this measurement does not meaningfully represent "the cost of one multiplication". Rewrite as a JMH benchmark with input state and consumed output.

### Exercise 3 — Benchmarks That Can Vanish After JIT

Create two `@Benchmark` methods: one summing then discarding the result, the other returning the sum. Use a prepared `int[]` fixture. Explain dead-code elimination and why even a returning calculation can still be constant-folded if inputs are overly fixed.

### Exercise 4 — Distinguishing Warmup and Measurement

Configuration:

~~~java
@Warmup(iterations = 3, time = 2)
@Measurement(iterations = 5, time = 2)
@Fork(2)
~~~

Explain how many forks and iterations exist in each phase, and why **the number of `@Benchmark` calls does not equal `3 + 5`**. Predict what changes if using one fork or skipping warmup.

### Exercise 5 — State Scope

Compare `@State(Scope.Thread)` and `@State(Scope.Benchmark)` when benchmarking four threads updating a counter. Why can changing scope create contention or races? For a read-only array, which scope fits and what needs re-measuring?

### Exercise 6 — Practicing `@Param`

Write a benchmark for `String.trim()` or pure string normalization parameterized on input lengths 8, 128, 8,192. Generate data with a fixed seed in `@Setup(Level.Trial)`. Design intentional whitespace and Unicode distributions. Never generate fresh inputs per invocation if measuring normalization alone.

### Exercise 7 — Comparing Loops and Primitive Streams

Using the lesson's `LoopVsStreamBenchmark` class, run:

- `loop`.
- `intStream`.
- `parallelStream`.

For each size, verify sums match first. Then measure `avgt`, recording **score, error, threads, forks, warmup, iterations, and JDK**. Do not declare a winner if variance remains high.

### Exercise 8 — Boxing and Allocation

Write two variants using `int[]`:

~~~java
Arrays.stream(values).map(n -> n + 1).sum();

Arrays.stream(values).boxed()
    .map(n -> n + 1)
    .mapToInt(Integer::intValue)
    .sum();
~~~

Run with identical data/seed and `-prof gc`. Compare `B/op` and `avgt`. Explain why **object allocations cannot be deduced mechanically per lambda**, and why primitive/boxed belong to distinct variable sets.

### Exercise 9 — Reading Hypothetical Numbers

Given the same workload:

~~~text
Method A: 10.0 ± 1.5 us/op
Method B:  9.8 ± 1.7 us/op
~~~

Explain why there is no strong evidence to choose B as "2% faster". Design follow-up measurements to separate real difference from noise.

### Exercise 10 — Zero GC During Iterations

A benchmark reports `gc.count = 0` yet `gc.alloc.rate.norm = 256 B/op`. Is that contradictory? Distinguish **allocation rate**, **GC events**, and **memory footprint**. Describe how rising throughput causes allocations to accumulate into GC pressure.

### Exercise 11 — Escape Analysis

Write one benchmark creating a `Pair` record and only using the sum of its two fields, and another creating 1,000 `Pair`s stored in a returned list. Why does the JIT have different optimization opportunities in the two cases? Use an allocation profiler to check rather than assuming every `new` allocates on the heap.

### Exercise 12 — Branch Prediction

Create three arrays of equal size: all-even, alternating even/odd, and 50/50 shuffled with a fixed seed. Run the same `filter` and sum. Explain why ordering affects speed even at identical pass ratios, and determine which distribution best represents production.

### Exercise 13 — Benchmark Operations and Batching

One benchmark returns the sum of 1,000 additions per invocation, another returns a single addition. Is comparing raw `ops/s` valid? Redesign so one operation shares the same meaning, or explain when `@OperationsPerInvocation` fits.

### Exercise 14 — Concurrency Inside and Outside JMH

Benchmark `parallelStream()` with `-t 1` and `-t 4`. Why do four JMH threads **not** mean the stream uses only four workers? Sketch the resource diagram; check throughput, CPU, and contention if any. Never assert observed thread names.

### Exercise 15 — Cold Start Differs from Steady State

Design two experiments for a CLI tool:

1. From process launch to command completion.
2. Pure algorithm time after JIT warmup.

Specify tools, start/end markers, repetition counts, and runtime settings. Why do conclusions from Experiment 2 not replace Experiment 1?

### Exercise 16 — Side Effects in Pipelines

Put a logging callback inside `Stream.map` and measure with JMH. Remove logging and observe completely different timings. Explain what the first benchmark actually measured. Redesign around **functional core / imperative shell** to isolate pure computation measurement while measuring logging at the integration level.

### Exercise 17 — Benchmarking Async APIs

A benchmark immediately returns a `CompletableFuture` from `supplyAsync` without awaiting completion. Does it measure task latency? Describe unbounded backlog risk and propose a harness with **in-flight caps, deadlines, and completion recording**.

### Exercise 18 — Choosing a Production Option

Two designs transforming an `Order` list produce identical results:

- A: readable `Stream.filter.map.collect`.
- B: loop with local mutable `ArrayList`, then `List.copyOf`.

Design a benchmark matrix across sizes 16/1,024/100,000 and filter rates 10%/90%, measuring time + B/op and verifying immutable output. Then state what additional **profiling and load-test data** are required before adopting a more complex refactor.

### Exercise 19 — Changing JDK and JVM Flags

Run the same benchmark on two JDK 17 updates or two different GC configs (if suitable environments exist). Which variables must be recorded in the report? Why can observed differences not be attributed to "the algorithm" if both JDK and source code changed simultaneously?

### Exercise 20 — Reviewing a Performance Report

A colleague sends:

~~~text
Streams are 6x faster than loops!
Personal laptop, System.nanoTime, single run, 100 numbers input.
No source code, no checksums, no JVM version.
~~~

Write a constructive technical review: list missing evidence, propose a JMH benchmark with correctness tests and representative workloads, and state prerequisites before drawing conclusions.

## 36. Checklist Before Publishing JMH Results

1. **Is the measurement question clear?** Measuring one computation, operation throughput, or end-to-end latency?
2. **Do both variants share semantics?** Checked inputs/outputs, ordering, exceptions, and side effects?
3. **Is "operation" defined identically?** How much work corresponds to one invocation?
4. **Are inputs representative?** Sizes, distributions, cache hits/misses, branch ratios, collection types?
5. **Is data prepared in the right lifecycle?** Do setup and allocation sit where intended?
6. **Are results consumed?** Return value or `Blackhole`, avoiding dead-code elimination?
7. **Is there excessive constant folding risk?** Literals, fixed inputs, unreachable branches?
8. **Did the JIT get suitable warmup?** Warmup iterations/duration tuned to workload?
9. **Did you inspect per-iteration and per-fork data?** Any unusual compilation/GC/noise?
10. **Are multiple forks used when needed?** Did you distinguish forks from iterations/threads?
11. **Does the mode fit the question?** `avgt`, `thrpt`, `sample`, or `ss`?
12. **Are units right?** `ns/op`, `µs/op`, `ops/s`, `B/op`, and meaning of "op"?
13. **Is benchmark thread count appropriate?** Are you creating unintended concurrent load?
14. **Do parallel pipelines have private or shared resources?** Accounted for common pool/CPU contention?
15. **Are there blocking or effectful callbacks?** If so, is JMH still the right tool?
16. **Were allocation/GC measured when important?** Never infer from counts of `new` or `lambda`.
17. **Were locality/boxing/branch predictability checked?** Are you comparing two different data structures?
18. **Are JVM/JDK/JMH and flags fully recorded?** Build, version, OS, CPU, GC, heap, container limits?
19. **Was the environment controlled?** Background load, thermal throttling, CPU governor, VM?
20. **Are measurements/forks sufficient to show variance?** Not relying on one single score?
21. **Is `Score ± Error` explained accurately?** Not treated as a production latency guarantee.
22. **Did you investigate anomalous results?** Check DCE, constant folding, profilers, JIT/GC.
23. **Are cold-start and steady-state separated?** Do not use warmup for cold-start goals.
24. **Is production workload data guiding priorities?** Nanosecond gains are pointless in a DB-blocked API.
25. **Were maintainability and correctness weighed?** Never sacrifice contracts for fragile numbers.
26. **Are results reproducible?** Commands, fixtures, seeds, numbers, and scope limits documented?

## 37. Summary

**JMH is a tool for orchestrating Java microbenchmarks, not an automatic generator of valid performance conclusions.** It helps control warmups, measurement iterations, forks, benchmark threads, state, and score/error reporting, yet the author must still ensure **real work runs, results are observed, inputs are representative, and compared variants share semantics**.

**Warmup** avoids mixing startup/JIT costs into steady-state measurements; **forks** provide evidence across independent JVM processes. `@State` and `@Setup` place fixtures in the right lifecycle. Return values or `Blackhole` mitigate dead-code elimination, though they do not prevent all constant folding/inlining. JVM optimizations are what we want to study in **meaningful workloads**, not something to disable at all costs.

When reading results, distinguish **latency, throughput, allocation, and GC**, watch variance, record JDK/JMH/flags, and never equate microbenchmark gains with end-to-end gains. Streams, primitive Streams, loops, lambdas, and immutable data have trade-offs shaped by **size, distribution, memory, and the JVM**; no universal speed ranking holds everywhere.

In **FUNCTIONAL_PROGRAMMING**, purity, immutable data, and composition laws yield implementations that are **semantically sound and easy to compare**. After verifying correctness, use JMH to inspect JVM costs, profilers to locate bottlenecks, and load tests to verify system-wide impact. **Proper optimization chooses contract-preserving transformations, measures with reproducible experiments, and accepts trade-offs only when results genuinely pay off.**
