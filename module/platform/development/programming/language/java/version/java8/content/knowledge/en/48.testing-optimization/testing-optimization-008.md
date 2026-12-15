# Measuring After Warm-up and Preventing JIT Elimination of Results

## 1. Why is measuring Java performance error-prone?

The execution time of a piece of Java code can vary across the JVM lifecycle. The JVM typically starts in an interpreter, gathers profiling data, and then compiles hot code paths into machine code. The JIT compiler can inline methods, optimize branches and loops, precompute constant expressions, and eliminate computations that do not affect observable behavior.

Consequently, a measurement taken immediately after startup may reflect **startup/interpreter cost**, whereas a measurement taken after the JVM optimizes reflects **steady-state cost**. The two numbers answer two different questions.

Beyond the JIT, measurements are also affected by CPU frequency scaling, thermal throttling, the OS scheduler, thread contention, background processes, garbage collection, allocation, CPU caches, memory bandwidth, class loading, I/O, and how the benchmark constructs inputs or consumes results.

The topic **"Measuring After Warm-up and Preventing JIT Elimination of Results"** belongs to **Testing and Optimization**. The goal is to measure the right workload, give the JVM sufficient opportunity to optimize, and keep the measured computation observable.

After this article, you will be able to:

1. Distinguish warm-up, measurement, startup, and steady state.
2. Understand JIT profiling, compilation, inlining, deoptimization, and tiered compilation.
3. Identify dead-code elimination (DCE), constant folding, loop unrolling, loop hoisting, and escape analysis.
4. Use return values or JMH `Blackhole` to preserve results.
5. Supply runtime inputs rather than measuring constant expressions.
6. Avoid hand-written loops that distort per-operation cost.
7. Use JMH, its Maven archetype, forks, warm-up, and measurement iterations.
8. Choose `@State`, `@Param`, `@Setup`, `@Warmup`, `@Measurement`, and `@Fork`.
9. Read throughput, average time, sample time, allocation, and GC metrics.
10. Record environment details and compare reproducible results.

## 2. How the JVM executes and optimizes code

The JVM can execute bytecode via an interpreter, collect runtime information, and then compile hot methods/loops to machine code. On HotSpot, compiler tiers are commonly known as C1 and C2; other JVMs may use different mechanisms.

```text
JVM startup
     |
     v
Class loading / initialization
     |
     v
Interpreter and initial compiler tier
     |
     v
Profile collection: call counts, branches, receiver types
     |
     v
Compile hot code to machine code
     |
     v
Steady-state workload
     |
     +---- assumptions no longer hold ----> deoptimization
```

Several key optimizations:

- **Inlining:** placing the body of a frequently called method into its caller to reduce call overhead and unlock further optimizations.
- **Constant folding:** precomputing expressions whose inputs are constants.
- **Dead-code elimination:** removing computations that do not affect observable outcomes.
- **Loop unrolling:** expanding a loop into multiple copies of its body.
- **Loop hoisting:** moving loop-invariant computations outside the loop.
- **Escape analysis / scalar replacement:** eliminating allocations or replacing objects with individual scalar values when objects do not escape the analyzed scope.
- **Deoptimization:** falling back to less optimized code when compiler assumptions are violated.

These optimizations are normal JVM behavior. Benchmarks should reflect the code the application actually runs once optimized.

## 3. Warm-up and measurement

**Warm-up** is the phase that runs the workload before collecting scores. It gives the JVM time to load classes, initialize libraries, gather profiles, and compile hot code.

Warm-up must closely resemble the measurement workload:

- Same code paths and receiver types.
- Same input and branch distributions.
- Same data types and sizes.
- Same concurrency/state model.
- Same JVM flags and runtime configuration.

If warm-up feeds only one object type into a method while measurement feeds multiple types, the profile may be unrepresentative; the JIT may deoptimize or recompile.

There is no universal "5 iterations are enough" rule for every benchmark. A common starting configuration in JMH:

```java
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(3)
```

This is a starting configuration, not a guarantee that the JVM has reached steady state. Inspect each warm-up and measurement iteration and increase durations if scores continue to drift.

### 3.1. Warm-up differs from cold start

| Goal | Measurement approach |
| --- | --- |
| Steady performance after JIT | Warm-up followed by measurement |
| Process startup time | Measure cold start separately |
| First-invocation cost | Single-shot in a fresh JVM |
| Transition after workload shift | Measure transition and re-warm |
| Service latency under load | Steady-state benchmark, then load/integration test |

Do not warm up first if the actual question is "how long does a new process take to start?". Warm-up removes the very startup cost you want to measure. JMH provides `Mode.SingleShotTime` for single invocations; when studying cold starts, manage fresh forks/processes as well as class loading and cache state.

## 4. Dead-code elimination: unused results can disappear

The compiler only needs to retain computations that affect observable behavior. If a result goes unused and the computation creates no required side effects, the JIT can remove the entire computation.

```java
static int expensive(int value) {
    int result = value;
    for (int i = 0; i < 100; i++) {
        result = result * 31 + i;
    }
    return result;
}

static void benchmarkLikeMethod() {
    expensive(42); // Result is discarded
}
```

*Illustrative snippet, not a reliable benchmark.*

If the compiler inlines the method and proves its result is unused, the computation can be eliminated. The benchmark may then measure only the wrapper overhead.

**Rule:** the computation's result must be used in a way observable to the benchmark harness.

### 4.1. Returning the value is the simplest way

JMH automatically consumes the result of any benchmark method that returns a value:

```java
@Benchmark
public int compute() {
    return expensive(input);
}
```

*Illustrative snippet; `input` and `expensive` belong to the benchmark state/class.*

JMH uses an internal `Blackhole`-based mechanism to preserve the result. There is no need to declare static fields just to retain a single value.

### 4.2. Use Blackhole when there are multiple results

If a benchmark needs to keep multiple distinct results alive, use `org.openjdk.jmh.infra.Blackhole`:

```java
@Benchmark
public void compareTwoValues(Blackhole blackhole) {
    blackhole.consume(computeA());
    blackhole.consume(computeB());
}
```

*Illustrative snippet; `computeA` and `computeB` must be defined.*

When there is only one result, returning it is usually cleaner. Do not mechanically inject `Blackhole` into every method because `consume` itself carries some cost.

### 4.3. Why not use a volatile sink for every benchmark?

```java
static volatile int sink;

@Benchmark
public void measure() {
    sink = expensive(input);
}
```

*Anti-pattern illustrative snippet.*

A `volatile` write is observable behavior, yet it incurs memory-ordering and cache-coherence costs. If the real workload does not perform `volatile` writes, the benchmark adds work outside what is being measured. Measure `volatile` only when the application genuinely requires measuring `volatile` access.

Never use `System.out.println` to keep results alive: console I/O and synchronization usually dwarf the computation's cost.

## 5. Constant folding: constant inputs cause precomputation

Even when a result is returned, the JIT can still inline the method and precompute the result if the input is constant:

```java
@Benchmark
public int wrong() {
    return expensive(42);
}
```

In that case, the benchmark may measure returning a constant rather than the intended algorithm.

Proper design:

- Supply inputs from runtime state, not fixed literals.
- Use `@Param` to run multiple inputs.
- Use non-`final` fields in a `@State` object for runtime data.
- Prepare representative data in `@Setup`.
- Return or consume the result.

Save **`OptimizationPitfallsBenchmark.java`**:

```java
package org.example;

import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(3)
public class OptimizationPitfallsBenchmark {

    @Param({"17", "101"})
    public int input;

    private int work(int value) {
        int result = value;
        for (int i = 0; i < 32; i++) {
            result = result * 31 + i;
        }
        return result;
    }

    @Benchmark
    public void discardedResult() {
        work(input);
    }

    @Benchmark
    public int returnedResult() {
        return work(input);
    }

    @Benchmark
    public int constantInput() {
        return work(42);
    }
}
```

The three methods demonstrate:

- `discardedResult` drops the result; the JIT may eliminate the computation.
- `returnedResult` returns the result from runtime state; JMH consumes it.
- `constantInput` uses literal `42`; the computation may be constant-folded after inlining.

This is an example for recognizing broken benchmarks; do not use scores from `discardedResult` or `constantInput` to draw conclusions about algorithm performance.

## 6. Inputs must resemble the real workload

Inputs must not only be "non-constant"; they must represent production data.

Parser benchmark example:

- Measure short, medium, and long strings if production sees all three.
- Include ASCII and Unicode if real data contains both.
- Include valid and invalid branches matching real distributions.
- Include empty/null inputs if the application handles them.
- Do not test only tiny strings if production processes large requests/files.

Array data can be prepared in `@Setup(Level.Trial)`:

```java
@Setup(Level.Trial)
public void setup() {
    data = new byte[size];
    new Random(12345L).nextBytes(data);
}
```

*Illustrative snippet; `data` and `size` are fields in the benchmark state. `Random` generates test data only, not for cryptography.*

Do not generate new random data on every invocation unless measuring random generation is the goal. If inputs affect branch or cache behavior, test multiple datasets and appropriate distributions.

## 7. Loop optimizations: do not self-loop to amortize overhead

A manual benchmark often writes:

```java
long start = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    compute();
}
long elapsed = System.nanoTime() - start;
System.out.println(elapsed);
```

*Illustrative snippet of a naive measurement, not a reliable harness.*

Dividing `elapsed` by one million does not automatically yield the true cost of one operation. The JIT may unroll the loop, pipeline operations, hoist invariants, fold constant expressions, or eliminate unobserved results.

With JMH, write a method representing **one logical operation**:

```java
@Benchmark
public int sumOnePair() {
    return left + right;
}
```

*Illustrative snippet; `left` and `right` belong to state.*

JMH automatically loops invocations to gather samples; do not add manual loops just to reduce harness overhead.

### 7.1. When a batch loop is the real workload

If production processes a batch of 1,000 records in a single call, benchmarking the batch is reasonable. Measure the real batch size, consume results, and report per batch if that is the business unit.

`@OperationsPerInvocation(1000)` can normalize scores when one invocation executes exactly 1,000 logical operations. The annotation only scales the score; it **does not** prevent the JIT from unrolling, hoisting, or optimizing the loop.

## 8. JMH and Maven projects

**Java Microbenchmark Harness (JMH)** is OpenJDK's framework for writing, running, and analyzing nano/micro/milli/macro benchmarks on the JVM.

JMH provides:

- Benchmark code generation via annotation/bytecode processing.
- Warm-up and measurement iterations.
- Independent JVM forks.
- State injection and setup/teardown.
- Throughput, average time, sample time, and single-shot modes.
- `Blackhole`, parameters, profilers, and output formats.

At the time of writing this lesson, the stable release on Maven Central is **JMH 1.37**. Upstream development branches may hold the next snapshot; use released versions when building stable projects.

### 8.1. Creating a project with the official Maven archetype

JMH recommends creating a standalone Maven project via the archetype to get the required dependencies and annotation processor:

```bash
mvn archetype:generate \
  -DinteractiveMode=false \
  -DarchetypeGroupId=org.openjdk.jmh \
  -DarchetypeArtifactId=jmh-java-benchmark-archetype \
  -DarchetypeVersion=1.37 \
  -DgroupId=org.example \
  -DartifactId=jmh-benchmarks \
  -Dversion=1.0
```

Once Maven creates `jmh-benchmarks`, add benchmark classes to the source tree. Build and run:

```bash
cd jmh-benchmarks
mvn clean verify
java -jar target/benchmarks.jar
```

Adding only the `jmh-core` dependency to a project is usually insufficient: the annotation processor must generate harness code. For large repositories, keep benchmarks in a separate module/project depending on the code under test.

## 9. Complete benchmark class with JMH

Save **`DigestBenchmark.java`** in the JMH project:

```java
package org.example;

import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Random;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.*;
import org.openjdk.jmh.infra.Blackhole;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(3)
public class DigestBenchmark {

    @Param({"64", "4096", "65536"})
    public int size;

    private byte[] input;
    private MessageDigest digest;

    @Setup(Level.Trial)
    public void setup() throws NoSuchAlgorithmException {
        input = new byte[size];
        new Random(12345L).nextBytes(input);
        digest = MessageDigest.getInstance("SHA-256");
    }

    @Benchmark
    public byte[] sha256() {
        return digest.digest(input);
    }

    @Benchmark
    public void sha256WithBlackhole(Blackhole blackhole) {
        byte[] result = digest.digest(input);
        blackhole.consume(result);
        blackhole.consume(result.length);
    }
}
```

**Explanation:**

- `@State(Scope.Thread)` creates separate state per worker thread, avoiding multiple threads sharing one `MessageDigest`.
- `@Param` runs the same benchmark across multiple input sizes.
- `@Setup(Level.Trial)` prepares data and the digest once per trial.
- `@BenchmarkMode(Mode.AverageTime)` measures average time per invocation.
- `@OutputTimeUnit` reports scores in microseconds.
- `@Warmup` and `@Measurement` separate the two phases.
- `@Fork(3)` runs three independent JVM forks.
- `sha256` returns the byte array so JMH consumes the result.
- `sha256WithBlackhole` demonstrates consuming multiple values.

`MessageDigest.digest(byte[])` completes the digest and resets the object for the next call. Per-thread state avoids races on the same instance.

This benchmark measures SHA-256 over an existing array; it does not measure array allocation, random input generation, or `MessageDigest` instantiation. If production creates a new digest per request, write a separate benchmark for the full flow.

## 10. Benchmark annotations and configuration

| Annotation | Meaning |
| --- | --- |
| `@Warmup` | Number of warm-up iterations and duration per iteration |
| `@Measurement` | Number of measurement iterations and duration per iteration |
| `@Fork` | Number of independent JVM processes |
| `@BenchmarkMode` | Throughput, average time, sample time, single shot |
| `@OutputTimeUnit` | Score display time unit |
| `@Threads` | Number of benchmark worker threads |
| `@Param` | List of input parameters |
| `@State` | State lifecycle and sharing scope |
| `@Setup` / `@TearDown` | Fixture setup and teardown |

5 warm-up iterations, 5 measurement iterations, and 3 forks are a starting point, not a universal formula. Very short computations or complex workloads may require different durations.

Run with explicit flags:

```bash
java -jar target/benchmarks.jar \
  '.*DigestBenchmark.*' \
  -f 3 \
  -wi 5 \
  -i 5 \
  -w 1s \
  -r 1s \
  -t 1
```

- `-f 3`: three forks.
- `-wi 5`: five warm-up iterations.
- `-i 5`: five measurement iterations.
- `-w 1s`: one second per warm-up iteration.
- `-r 1s`: one second per measurement iteration.
- `-t 1`: one benchmark thread.

To observe allocation/GC:

```bash
java -jar target/benchmarks.jar '.*DigestBenchmark.*' -prof gc
```

Profilers depend on platform and JDK. `-prof gc` reports allocation/GC-related metrics; system profilers such as `perf` run only on supported environments.

### 10.1. Reading the result table

```text
Benchmark                 (size)  Mode  Cnt   Score   Error  Units
DigestBenchmark.sha256        64  avgt   ...   ...     ...   us/op
DigestBenchmark.sha256      4096  avgt   ...   ...     ...   us/op
DigestBenchmark.sha256     65536  avgt   ...   ...     ...   us/op
```

The `...` entries are placeholders; actual numbers depend on CPU, JDK, OS, JVM flags, and system load.

- `Mode`: benchmark mode.
- `Cnt`: number of samples/iterations used in the result.
- `Score`: primary score.
- `Error`: statistical error estimate for the score.
- `Units`: units such as `us/op` or `ops/s`.

Do not copy measurements from another machine as fixed expectations. Save results along with environment details.

## 11. Benchmark modes

| Mode | Measures | When to use |
| --- | --- | --- |
| `Mode.Throughput` | Operations per unit of time | Throughput |
| `Mode.AverageTime` | Average time per operation | Average cost |
| `Mode.SampleTime` | Samples invocation times and distributions | Viewing distribution/percentiles |
| `Mode.SingleShotTime` | One invocation per iteration | Cold paths if properly designed |
| `Mode.All` | All relevant modes | Exploration; takes longer |

Do not compare `ops/s` directly against `ns/op` without unit conversion and confirming identical workloads. `SampleTime` does not replace load testing for determining service-wide tail latency under production load.

## 12. State scopes and multithreaded benchmarks

| Scope | Lifecycle/sharing | Use case |
| --- | --- | --- |
| `Scope.Thread` | One state instance per worker | Per-thread parsers/digests/buffers |
| `Scope.Benchmark` | One state instance shared across workers | Measuring contention |
| `Scope.Group` | State shared within a thread group | Reader/writer models |

Example:

```java
@State(Scope.Thread)
public class LocalState {
    int counter;
}
```

Each worker has its own counter. With `Scope.Benchmark`, multiple workers can access the same state; the benchmark can measure contention and cache coherence.

When increasing thread count, account for lock/monitor contention, atomic/CAS retries, shared mutable state, false sharing, GC pressure, and CPU oversubscription. Never add threads just to "make the benchmark run faster"; thread count alters the workload.

## 13. Setup and teardown

JMH offers fixture levels:

- `Level.Trial`: once per entire trial.
- `Level.Iteration`: before/after each iteration.
- `Level.Invocation`: before/after each invocation.

```java
@Setup(Level.Trial)
public void prepare() {
    // Create data reused across the trial
}

@TearDown(Level.Trial)
public void cleanup() {
    // Release trial resources
}
```

Do not use `@Setup(Level.Invocation)` to reset state by default. Per-invocation fixtures require timestamping/synchronization and can skew measurements, especially for very short operations. Use it only when the workload truly requires fresh state per call and you understand the overhead.

Array sorting example: if a random array is created once in `@Setup(Level.Trial)` and sorted repeatedly, the first invocation sorts unsorted data while subsequent invocations sort already-sorted data. The benchmark changes its workload mid-trial.

Clarify whether copying/resetting belongs to production work or is purely test setup. If copying is production work, include it in the benchmark. If unmutated input is required each time, design fixtures or batch data carefully.

## 14. Escape analysis and allocation elimination

The JIT can analyze whether an object escapes the method/region under consideration. If it does not escape and conditions hold, the JVM can eliminate the allocation or replace the object with scalar values.

```java
static int calculate() {
    Point point = new Point(10, 20);
    return point.x + point.y;
}
```

*Snippet assumes `Point` has two `int` fields.*

The JIT can optimize away `Point` creation if the object does not escape and only its fields are used. Therefore, seeing `new` in source code does not prove a benchmark actually measures allocation.

If production retains objects in collections, returns them through an API, or passes them to other components, the benchmark must model that escaping behavior. To measure allocations, pair JMH with `-prof gc` and inspect allocation rate. Do not insert arbitrary `volatile`/global sinks to force allocations, as that changes the workload.

## 15. nanoTime and hand-rolled benchmarks

`System.nanoTime()` is suitable for measuring elapsed time; it uses a monotonic clock rather than a wall-clock timestamp. However, a good timer alone does not turn a loop into a valid benchmark.

Hand-rolled harnesses typically lack warm-up/measurement separation, independent forks, result consumption, input/state controls, repeated trials, and variance analysis.

```java
long start = System.nanoTime();
int result = compute(input);
long elapsed = System.nanoTime() - start;
System.out.println(elapsed);
```

*Illustrative snippet, not a reliable microbenchmark.*

If an operation takes only a few nanoseconds, timer overhead and noise can match or exceed the operation itself. If looped many times, the compiler may transform the loop. Using `nanoTime` for in-app timing or smoke checks is fine; use JMH for conclusive microbenchmarks.

Never use `System.currentTimeMillis()` to measure short elapsed times: wall clocks can be adjusted and resolution is unsuitable.

## 16. Profiling and environmental conditions

A slower score alone does not reveal the cause. After benchmarking properly, use a profiler to pinpoint bottlenecks:

- `-prof gc`: allocation rates and GC metrics.
- CPU sampling or Java Flight Recorder: hot methods.
- Compiler activity: JIT compilation/deoptimization when needed.
- Hardware counters: cache misses, branch misses, cycles where supported.
- Lock contention: JFR or an appropriate profiler.

Run the unprofiled baseline first, then profile separately. Heavy profiling can perturb the workload.

Record at least:

| Category | Information |
| --- | --- |
| JDK | Vendor, version, build |
| JVM | Flags, heap size, GC |
| OS | Operating system/kernel |
| Hardware | CPU model, core count, memory |
| Container | CPU/memory limits, quota, affinity |
| Benchmark | JMH version, mode, warm-up, measurement, forks |
| Input | Sizes, distribution, seeds, threads |
| Runtime | GC, JIT compilation, cache, background load |
| Result | Score, error, units, profiler output |

Run from the command line on a built artifact; avoid debuggers, IDE indexing, and competing benchmarks consuming CPU. Keep JDK flags, heap, and power profiles identical across comparisons. JMH controls the harness, not the whole OS, firmware, or container scheduler.

## 17. Reading results and making fair comparisons

When comparing two implementations:

1. Verify they perform identical semantics and amounts of work.
2. Use the same JDK/vendor/build and JVM flags.
3. Use the same input sizes and distributions.
4. Run identical warm-up, measurement, and fork settings.
5. Check variation across forks and score error bounds.
6. Re-run if results are unstable.
7. Profile to find root causes rather than staring only at scores.
8. Verify correctness separately.

Never pick the best single run out of many and publish it as an average. Never compare two differently configured machines while ignoring CPU, memory, OS, JDK, and runtime flags.

**Microbenchmarks do not directly predict system-wide latency.** A method that is 20% faster does not mean production requests become 20% faster if requests are dominated by database, network, lock, or queueing delays.

## 18. Benchmark correctness and performance

JMH does not replace unit tests. A benchmark can run fast because its computation is wrong or skips part of the business logic.

Before benchmarking:

- Write unit tests validating outputs.
- Check edge cases, empty/large inputs, and invalid data.
- Confirm benchmark variants have identical semantics.
- If state is mutated, verify the starting state of each invocation.
- Ensure results are not eliminated by DCE.
- Compare performance only after correctness is established.

## 19. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Measuring first call and claiming steady state | Mixes startup/interpreter/JIT cost | Warm-up before measurement |
| Warm-up inputs differ from measurement | Unrepresentative profile | Match workload distribution |
| Calling computation and dropping result | JIT may delete computation | Return or `Blackhole.consume` |
| Using literal constants for all inputs | Constant folding | `@Param`/runtime state |
| Using a `volatile` sink for every measurement | Measures extra volatile/cache cost | Return or `Blackhole` |
| Looping millions of times inside benchmark | Loop unrolling/hoisting distorts score | One logical operation per invocation |
| Generating random numbers per invocation unnecessarily | Measures random generation overhead | Prepare inputs in `@Setup` |
| Mutating shared state after the first call | Warm-up and measurement see different workloads | Reset/clone state |
| Overly heavy per-invocation setup | Fixture overhead swamps payload | Appropriate fixture level |
| Running inside IDE/debugger | Environmental noise | Standalone JMH |
| Using only one fork | Vulnerable to JVM/profile state bias | Multiple forks |
| One short measurement iteration | Unstable score | Sufficient iterations/duration |
| Calling `System.gc()` before measurement | Alters workload and GC behavior | Use appropriate profilers |
| `System.out.println` on timed path | Measures console I/O and locking | Never log on timed path |
| Drawing conclusions from manual `nanoTime` loops | Lacks harness, easily skewed by JIT | JMH |
| Comparing implementations with different inputs | Unfair comparison | Identical inputs/parameters |
| Ignoring allocations | Misses GC bottlenecks | Pair with profiler |
| Extrapolating one method to whole service | Wrong scope | Integration/load testing |
| Using `Blackhole` for a single simple return | Harder-to-read benchmark code | Return the result |
| Using `@OperationsPerInvocation` to "fix" loops | Does not stop compiler optimizations | Design batching properly |

## 20. Practice exercises

**Exercise 1 — Warm-up:** Create a JMH benchmark with 5 warm-up and 5 measurement iterations. Re-run with 1 warm-up iteration. Observe variance and explain why conclusions cannot be drawn from a single iteration.

**Exercise 2 — DCE:** Create two benchmark methods: one discarding the result and one returning it. Why can the first method show an abnormally low score?

**Exercise 3 — Constant folding:** Compare `compute(42)` against `compute(input)` in benchmark state. Replace `input` with a `@Param` having two values. Explain why runtime inputs avoid measuring precomputed constants.

**Exercise 4 — Blackhole:** Write a benchmark producing two independent results and consume both. Write a second variant returning a combined result.

**Exercise 5 — Loops:** Measure adding two numbers once, then loop 1,000 times inside the same method. Why does dividing the score by 1,000 not automatically give the cost of a single operation?

**Exercise 6 — State:** Run a benchmark with `Scope.Thread` and `Scope.Benchmark` across multiple threads. Observe contention.

**Exercise 7 — Setup:** Benchmark sorting an unsorted array. Ensure each invocation receives the proper input state and separate copying cost from sorting cost.

**Exercise 8 — Profiling:** Run `-prof gc` on an allocation-heavy benchmark. Record the allocation rate.

**Exercise 9 — Cold start:** Design an experiment measuring startup of a new process. Why would warming up destroy the very cost you need to observe?

**Exercise 10 — Reproducibility:** Save JDK, OS, CPU, JVM flags, JMH settings, input sizes, forks, and JSON results. Re-run on another environment and explain why raw scores cannot be directly compared.

## 21. Pre-publication benchmark checklist

- Is the measurement question startup, first-call, steady-state latency, or throughput?
- Does the benchmark method execute exactly one logical operation or defined batch?
- Has the JIT received warm-up matching the workload?
- Do warm-up and measurement share the same input distribution?
- Is the computation result returned or consumed?
- Is there any DCE risk from unused results?
- Is there any constant-folding risk from literals/`final` constants?
- Do inputs come from `@State`/`@Param` and reflect real data?
- Does any internal loop genuinely belong to the production workload?
- Are we accidentally measuring random generation, logging, I/O, or unnecessary setup?
- Does state scope match concurrency?
- Does the fixture level introduce overhead or mutate state across calls?
- Are there multiple forks and enough measurement iterations?
- Are JMH and its annotation processor configured properly?
- Is the benchmark run from an executable JAR on the command line?
- Was correctness verified separately?
- Were allocation/GC or profiles inspected when needed?
- Were error margins and variation examined?
- Are JDK vendor/build, JVM flags, OS, and CPU recorded?
- Have we avoided extrapolating microbenchmarks to whole-service latency without integration/load tests?

## 22. Current official documentation

- OpenJDK JMH project and Maven archetype guide: https://github.com/openjdk/jmh
- JMH Sample 08 — Dead Code Elimination: https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_08_DeadCode.java
- JMH Sample 09 — Blackholes: https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_09_Blackholes.java
- JMH Sample 10 — Constant Folding: https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_10_ConstantFold.java
- JMH Sample 11 — Loops: https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_11_Loops.java
- JMH Sample 12 — Forking: https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_12_Forking.java
- JMH Sample 38 — Per-invocation setup: https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_38_PerInvokeSetup.java
- JMH Core 1.37 on Maven Central: https://central.sonatype.com/artifact/org.openjdk.jmh/jmh-core/1.37
- JMH Java Benchmark Archetype 1.37: https://central.sonatype.com/artifact/org.openjdk.jmh/jmh-java-benchmark-archetype/1.37
- Oracle HotSpot VM FAQ — compiler optimizations and dead-code elimination: https://www.oracle.com/java/technologies/hotspotfaq.html

**Takeaway:** JVM performance measurement must separate warm-up from measurement when targeting steady state. Results must be observed so the JIT does not delete the computation; inputs must come from runtime state to prevent constant folding; manual loops can be unrolled or hoisted, distorting per-operation costs. Use JMH with appropriate forks, warm-up, measurement, state, and profilers. Record environmental details and verify correctness separately before using scores to make decisions.
