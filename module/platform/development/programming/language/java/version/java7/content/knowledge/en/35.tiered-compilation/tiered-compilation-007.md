# Designing JIT Comparisons with Consumed Results and Representative Data

## 1. Goal and Importance Under Tiered JIT

In current HotSpot JVMs, **tiered JIT (tiered compilation)** combines interpreted execution, fast compilation to gather runtime profiles (typically associated with C1), and deeper optimizing compilation (typically associated with C2). As code executes longer, the branches taken and data types observed can lead the JVM to **swap machine code mid-experiment**.

This creates a common trap: two Java snippets appear to perform the same computation, yet the way the benchmark is written lets the JVM eliminate the work, constant-fold results ahead of time, or specialize for artificial inputs. Measured timings look blazingly fast while **failing to reflect real application work**.

This article explains how to design a more trustworthy comparison:

1. **Work must have its result consumed** so the JIT cannot legally eliminate the entire computation.
2. **Input data must be representative** of the real problem's sizes, branch ratios, structure, and access patterns.
3. **Both alternatives must be verified for identical semantics** and run under equivalent JVM, resource, warm-up, and measurement conditions.
4. **Conclusions must be grounded in repeated measurements**, accounting for tiered compilation, GC, and system variance.

Examples use **Java 17+** and the **OpenJDK Java Microbenchmark Harness (JMH)**, the current JVM benchmarking tool. No deprecated internal JIT flags or utilities are used.

## 2. Why Are Java Benchmarks Easy to Get Wrong?

### 2.1. Dead-Code Elimination (DCE): Unused Results Let Work Vanish

Look at the *flawed illustration* below:

```java
long start = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    int result = (i * 31) ^ (i >>> 3);
    // result never escapes the loop and affects no observable state.
}
long elapsed = System.nanoTime() - start;
System.out.println(elapsed);
```

This snippet is an **illustration inside a method**, not a standalone program. Even though source code shows one million loop iterations, the Java/JIT compiler can detect that `result` is unused; the computation can be simplified or removed completely. The clock still times an interval, yet that interval **no longer necessarily contains the work being compared**.

Even when code uses `return`, consider the context: if every input is a known constant, the JVM can **constant-fold**, optimize away the loop, or specialize for a trivially easy case instead of processing real data. A run reporting “0 ns/op” or a tiny duration is a signal to investigate, not automatic proof of an extraordinarily fast algorithm.

**Core principle:** the computation must produce an **observable value** derived from appropriate inputs. At the same time, avoid adding expensive side effects merely to block DCE, as that turns the benchmark into a measurement of those side effects.

### 2.2. Constant Folding, Inlining, and Skewed Profiles

For instance, `Math.max(10, 20)` is not a useful test to infer branching performance on production data; the JVM can resolve the result as `20` during optimization. The JIT can also inline method calls, prune untaken branches, or use profiles to optimize common paths.

**Inlining is normal behavior and should be allowed** if the real application runs under the same conditions. What to avoid is a benchmark feeding **an abnormally constant dataset** that skews profiles away from reality. Do not turn off JIT optimizations wholesale to make things “fair”: unless analyzing a specific compiler effect, you would be measuring a different JVM than production.

### 2.3. Warm-Up and Tiered Compilation

Method execution times can shift because:

- Initial executions go through the interpreter, class initialization, method linking, and data loading.
- The JVM collects branch/type info and compiles across optimization tiers.
- Code gets recompiled, **deoptimized** when profile assumptions fail, and potentially re-optimized.
- JIT compiler threads compete with the workload for CPU; GC, thread scheduling, and thermal throttling also play a role.

Consequently, a single `System.nanoTime()` timing mixes startup, warm-up, and steady state. JMH solves much of the boilerplate for loop execution, warm-up, measurement, JVM forking, and result consumption. It **does not automatically fix a poorly designed benchmark problem**.

## 3. Consuming Results Properly

JMH provides two standard ways to prevent results from becoming dead code.

### 3.1. Returning Results From a `@Benchmark` Method

```java
@Benchmark
public long countMatches() {
    return count(data);
}
```

This is an **illustrative JMH snippet**, assuming the class defines field `data` and method `count(...)`; a complete example is in section 5. JMH generates a harness around the method and **consumes the return value** so the result has observable effect. When a benchmark produces a single value, `return` is usually the cleanest option.

### 3.2. Using `Blackhole` for Multiple Results

```java
@Benchmark
public void evaluateBoth(Blackhole blackhole) {
    blackhole.consume(firstOperation(input));
    blackhole.consume(secondOperation(input));
}
```

This is an **illustrative snippet** using `Blackhole` from `org.openjdk.jmh.infra.Blackhole` and undefined helper methods. `Blackhole.consume(...)` creates a consumption sink so the JIT cannot treat results as unused. However, if you want to **compare `firstOperation` against `secondOperation`**, do not use `evaluateBoth` to measure the two algorithms individually: write **two separate `@Benchmark` methods**, each consuming its own algorithm's result.

**Do not substitute casually with:**

- `System.out.println(result)` on the timed path: I/O cost will dominate results.
- Writing to a `volatile` field on every iteration purely to prevent DCE: memory-ordering/write cost can be significant; use it only if that is the actual behavior being benchmarked.
- Spawning threads, opening DB connections, creating random generators, or calling `Thread.sleep(...)` **inside** the timed method unless those are part of what is being measured.
- `Blackhole` is not magic guaranteeing realism; it only addresses one class of dead-code elimination issues.

## 4. Representative Data: Independent Variables Matter More Than Loop Count

A search, filter, parsing, or branching benchmark depends heavily on **data characteristics**. For counting integers `value >= 50`, consider:

| Data Dimension | Cases to Test | What Affects JIT and Results? |
| --- | --- | --- |
| **Size** | 1,024 elements vs. 65,536 elements or realistic sizes | Cache locality, traversal cost, sensitivity to method/Stream overhead. |
| **Branch ratio** | ~50% true, 90% true, 10% true | CPU branch predictor, HotSpot profiles, and compiled code layout. |
| **Value distribution** | Uniform/random, clustered, already sorted | Branch predictability, memory access, algorithmic preconditions. |
| **Edge-case frequency** | Empty arrays, boundary values, null/Unicode if applicable | Special handling paths and conditional checks. |
| **Change over time** | Static dataset vs. shifting batches | Risk of overly specialized profiles; cold/hot cache effects. |
| **Thread count** | 1 thread, realistic concurrency, with contention | Scheduler, contention, false sharing, GC, and shared data structures. |

**Representative data does not mean completely uniform random data.** If production normally sees 90% of records pass a predicate, testing only a 50/50 split can rank two implementations differently than reality. If production scans sorted arrays, purely random data is likewise unrepresentative. Clearly specify the modeled ratios, sizes, ordering, and read/write patterns.

### 4.1. Generating Data Outside Timed Measurement

In JMH, use `@State` and `@Setup(Level.Trial)` to build data **before measurement**, provided data generation is not the business operation under comparison. Using the same `@Param` and a fixed seed ensures both algorithms receive equivalent data. Instantiating `new Random()` or calling `SplittableRandom.nextInt()` inside `@Benchmark` inadvertently measures the random generator as well.

**A fixed seed aids reproducibility**, yet does not by itself make data representative; test multiple ratios and sizes, or use anonymized samples from permitted real datasets. Avoid letting the benchmark use data that the JIT can trivially treat as compile-time constants.

### 4.2. Reading the Same Data Also Has Limits

If every invocation scans the same small array, the data may reside entirely in CPU cache. That is a valid measurement for a **small, repeatedly accessed working set**, yet it cannot predict costs when production reads datasets larger than cache, traverses object graphs, or hits I/O. Include dataset sizes reflecting real working sets and define scope clearly: are you measuring pure in-memory processing, or also data loading/generation?

## 5. Complete Java 17+ JMH Example: Comparing Loop vs. Stream

This example compares a **`for` loop** against **`IntStream`** when counting elements matching `value >= 50`. These are two implementations of the same computation; the JIT may optimize them differently. Results are returned so JMH consumes them; inputs are created outside measurement and checked for identical semantics.

### 5.1. Creating the Benchmark Project

Requires JDK 17+ and Maven. Inside an empty directory **not inside an existing Maven project**, use the current JMH archetype `1.37` (available on Maven Central):

```bash
mvn archetype:generate -DinteractiveMode=false -DarchetypeGroupId=org.openjdk.jmh -DarchetypeArtifactId=jmh-java-benchmark-archetype -DarchetypeVersion=1.37 -DgroupId=example.bench -DartifactId=jit-compare -Dversion=1.0
```

The new project is `jit-compare/`. The archetype preconfigures the **JMH annotation processor**, harness code generation, and `target/benchmarks.jar` packaging. Merely adding `jmh-core` to an arbitrary project without running the annotation processor is **insufficient** for JMH to work properly.

Create `jit-compare/src/main/java/example/bench/RepresentativeBench.java` below. If the archetype generated another sample benchmark, you can exclude it from runs so results include only the two variants under study.

### 5.2. Source Code

```java
package example.bench;

import java.util.Arrays;
import java.util.SplittableRandom;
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
@Warmup(iterations = 4, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 6, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(3)
@Threads(1)
public class RepresentativeBench {
    @Param({"1024", "65536"})
    public int size;

    @Param({"balanced", "mostlyPass", "mostlyFail"})
    public String distribution;

    private int[] data;

    @Setup(Level.Trial)
    public void prepare() {
        SplittableRandom random = new SplittableRandom(2026L + size);
        data = new int[size];

        for (int i = 0; i < size; i++) {
            int bucket = random.nextInt(100);
            if ("mostlyPass".equals(distribution)) {
                data[i] = bucket < 90
                        ? 50 + random.nextInt(50)
                        : random.nextInt(50);
            } else if ("mostlyFail".equals(distribution)) {
                data[i] = bucket < 10
                        ? 50 + random.nextInt(50)
                        : random.nextInt(50);
            } else {
                data[i] = bucket;
            }
        }

        // Verify semantic equivalence before JMH starts measuring.
        if ((long) countLoop(data) != countStream(data)) {
            throw new IllegalStateException("Both algorithms returned different results");
        }
    }

    private static int countLoop(int[] values) {
        int count = 0;
        for (int value : values) {
            if (value >= 50) {
                count++;
            }
        }
        return count;
    }

    private static long countStream(int[] values) {
        return Arrays.stream(values)
                .filter(value -> value >= 50)
                .count();
    }

    @Benchmark
    public int loop() {
        return countLoop(data);
    }

    @Benchmark
    public long stream() {
        return countStream(data);
    }
}
```

### 5.3. Why This Example Has Instructional Value

1. `@State(Scope.Thread)` gives each benchmark thread its own data, avoiding accidental measurement of cross-worker synchronization. When contention is the target, that is a **different experiment** using shared state and matching thread counts.
2. `@Param` generates **6 datasets** from two sizes × three distributions. JMH runs both variants across each configuration; all inputs are generated with a reproducible seed.
3. `@Setup(Level.Trial)` executes outside timed measurement. Array allocation, random generation, and correctness checks are not charged to `loop` or `stream`.
4. `countLoop` and `countStream` are checked for identical **numerical results**. An algorithm producing a different result cannot be compared on speed to claim “faster.”
5. `@Benchmark` **returns** the result. JMH's generated harness consumes the value; the JIT cannot legally discard the entire scan as it might when a benchmark returns `void` and discards the result.
6. `@Warmup` gives the JVM time to execute, gather profiles, and compile across tiers. `@Measurement` collects post-warm-up metrics for reporting. `@Fork(3)` uses separate JVM processes, exposing JIT/GC state variance and reducing dependence on a single run.
7. `@BenchmarkMode(Mode.AverageTime)` measures **average time per invocation**. `MICROSECONDS` means microseconds per `@Benchmark` call (each call here scans the entire array), **not per element**.

**Intentional limitation of the example:** each invocation scans the same read-only array; data may stay in cache and branches have stable profiles. This is an **in-memory scan** workload; results cannot directly predict a pipeline involving DBs, network, object allocation, continuously shifting data, or file I/O.

### 5.4. Running in Practice

```bash
cd jit-compare
mvn clean verify
java -jar target/benchmarks.jar RepresentativeBench -wi 4 -i 6 -f 3 -prof gc -rf json -rff jmh-results.json
```

Per the archetype, `target/benchmarks.jar` is a self-contained JMH JAR. The command runs warm-up/measurement phases across independent forks and adds `-prof gc` to inspect allocation/GC; `-rf json -rff ...` saves metrics as JSON for later comparison.

A light smoke-test command to **verify setup/code compiles and runs** (insufficient for performance conclusions):

```bash
java -jar target/benchmarks.jar RepresentativeBench -wi 1 -i 1 -f 1 -w 1s -r 1s
```

**There is no fixed numeric stdout.** JMH prints a table with benchmark names, `size`/`distribution` values, iteration counts, `Score`, `Error`, and units such as `us/op`; real values depend on CPU, JVM, OS, and machine load. The example below **only illustrates column layout**, not actual measured numbers:

```text
Benchmark                     (distribution)  (size)  Mode  Cnt  Score  Error  Units
RepresentativeBench.loop      balanced         1024   avgt   ...    ...    ...  us/op
RepresentativeBench.stream    balanced         1024   avgt   ...    ...    ...  us/op
```

Do not fill in a “standard” speed for these lines. When comparing, match rows sharing **the same distribution, size, unit, JDK, and run conditions**, then examine error margins and repeatability across runs.

### 5.5. Interpreting Results Carefully

Suppose under one configuration `loop` is slightly faster than `stream`. That result **only supports** stating “for this counting task, this dataset, and this measurement environment, the `for` loop had a lower mean time in the experiment.” It does not prove `Stream` is always slower in Java applications, nor is the difference necessarily meaningful if error margins overlap heavily.

`size = 1,024` can be heavily influenced by pipeline setup overhead; at `size = 65,536`, array traversal and memory costs take a larger share. `balanced`/`mostlyPass`/`mostlyFail` distributions can alter rankings. **If rankings change with data characteristics**, that is a valuable finding to compare against production data, not an excuse to cherry-pick the most favorable run.

## 6. Experimenting With Discarded Results

To see the benchmark bug firsthand, consider a flawed `@Benchmark` (**illustrative** snippet—do not add to the main benchmark):

```java
@Benchmark
public void discardedResult() {
    countLoop(data); // No return, no Blackhole, no side effects.
}
```

Here the JIT can elide the counting loop. Method duration can shrink toward harness invocation overhead or a tiny cost no longer reflecting the algorithm.

Two fixes when measuring **one** counting operation:

```java
@Benchmark
public int returnedResult() {
    return countLoop(data);
}

@Benchmark
public void consumedResult(Blackhole blackhole) {
    blackhole.consume(countLoop(data));
}
```

These are **illustrative snippets inside the existing benchmark class**; import `org.openjdk.jmh.infra.Blackhole` when using `Blackhole`. For a single value, prefer `return`. When measuring each algorithm's individual cost, keep benchmarks separate; never bundle two algorithms' costs into one timing.

**Note:** do not expect `discardedResult` to always report exactly `0.000 us/op` on every JVM; the JIT might not eliminate everything due to environment conditions or current compilation tier. The core issue is that **what is measured lacks any guarantee of executing the intended computation**.

## 7. Controlled Comparisons Under Tiered JIT

### 7.1. Formulate the Measurement Question First

A good measurement hypothesis:

> For an `int[]` array of 65,536 elements with roughly 90% matching `value >= 50`, once warmed up on JDK 21/HotSpot, is there a difference in mean execution time between counting with a `for` loop versus `IntStream.filter().count()`?

A poorly defined hypothesis: “Are Streams faster than in Java 7?” because it specifies neither the JVM, algorithm, input size, metric, nor execution conditions.

### 7.2. Lock Down Comparison Factors

Keep both variants equivalent:

- Identical JDK **distribution/vendor, version, architecture, heap, GC, and JVM flags**; record `java -version`.
- Identical machine/CPU, logical core count, and CPU/cgroup policies; minimize noise from background load, thermals, power management, battery-saving laptops, or hypervisors.
- Identical input data, correctness verification, thread count, measurement unit, and invocation count.
- Identical warm-up/measurement/fork strategy, unless **that very factor** is the variable under test.
- If one variant allocates objects and the other does not, that can be a legitimate algorithmic cost difference, yet allocation/GC must be observed to interpret it.

Do not change multiple variables at once and attribute results solely to JIT tiering. If testing `-XX:TieredStopAtLevel=1` or `-XX:-TieredCompilation` in a dedicated HotSpot research experiment, label it clearly as **a different JVM configuration**, not a default production recommendation. Compiler tiers, heuristics, and flag effects vary across versions and implementations.

### 7.3. Adequate, Evidence-Based Warm-Up

Choose enough warm-up iterations and inspect stability across iterations. Having tiered compilation enabled by default on HotSpot server JVMs does not mean a method definitely reaches C2 optimization after a fixed number of iterations. A cold method, tiny invocation work, code cache pressure, or CPU load can all yield different compilation states.

If **startup/cold performance** is what matters, design a dedicated startup benchmark or measure real workflows including startup: never extrapolate cold-start latency from a warmed-up benchmark. Conversely, if peak steady-state throughput is the goal, do not mix interpreter startup timings with post-JIT optimized timings.

### 7.4. Forks, Iterations, and Statistics

- **Iterations** aggregate many calls over a measurement window; JMH uses them to estimate score and variance.
- **Forks** run the workload in separate JVM processes, avoiding contamination from profile/GC/JIT state left by previous runs in the same process.
- Run multiple forks/trials to verify stability across independent JVMs. A score with a small error bar does not prove the environment is representative.
- Read `AverageTime` as mean time per invocation, `Throughput` as operations per unit time. Compare only matching modes and units.
- If **tail latency** matters, `Mode.SampleTime` in JMH can sample invocation time distributions, yet real-request p99 latency still requires production tracing/metrics because microbenchmarks do not model queues or networks.

For tiny differences, do not rush to declare an improvement: test across more runs, check noise, weigh implementation/maintenance cost, and re-measure in an integrated workload.

## 8. Observing JIT, Allocation, and Sources of Noise

### 8.1. JMH Profilers and JVM Diagnostics

JMH's `-prof gc` helps observe metrics such as allocation rate and GC counts/times exposed to the profiler. If one variant allocates more objects, GC overhead can influence results or introduce unexpected variance.

To observe compilation activity on **HotSpot**, run a **separate diagnostic experiment** passing `-XX:+PrintCompilation` to the JVM fork:

```bash
java -jar target/benchmarks.jar RepresentativeBench -wi 4 -i 4 -f 1 -jvmArgs "-XX:+PrintCompilation"
```

Compilation logs reveal JIT activity during that run; they do not prove a benchmark is semantically sound or representative. Logging and diagnostics can affect timing, so use them for investigation and rerun clean measurements **without heavy logging**. Tools such as Java Flight Recorder (JFR), `jcmd`, and CPU profilers provide additional evidence when needed.

### 8.2. Tiered C1/C2 and Deoptimization

In HotSpot, tiered compilation can transition from the interpreter to various compiled forms; profile data lets the JIT inline, specialize hot paths, and optimize branches. If after warm-up the workload suddenly flips from **mostlyPass** to **mostlyFail** within the same process, code optimized for the old profile can behave differently, or even deoptimize and recompile.

So clarify the measurement question:

- If production stays **stable on one distribution**, splitting scenarios via `@Param` and measuring steady state per distribution is sound.
- If production **frequently shifts phases**, you must design a different benchmark that intentionally shifts data/profiles across phases and measures transition cost; the current benchmark does not model that.
- If production is a multi-service, highly concurrent application, a single-threaded microbenchmark **does not** replace full-system stress/load testing.

### 8.3. Work That Must Not Slip Into the Benchmark Unintentionally

| What Gets Measured by Mistake | Symptom | How to Control It |
| --- | --- | --- |
| Data construction | `new int[...]`, `Random.nextInt` inside `@Benchmark` when only filtering is targeted | Move to `@Setup`; keep inside only when creation is part of the requirement. |
| Logging/console | `println` on every invocation | Verify outside the timed path; use return/`Blackhole` to consume results. |
| Correctness assertions | Asserts or running multiple algorithms every invocation | Compare outside the timed path, e.g., in `@Setup` or separate unit tests. |
| Class/JVM startup | `nanoTime` measuring only the first run | Use JMH warm-up; cold start is a separate test. |
| Semantic differences | One algorithm returns a count while the other checks existence | Verify identical input/output contracts before measuring. |
| Overly tiny input | Harness/invocation overhead dominates | Increase work size or use appropriate batching, clearly stating units. |
| Contention, GC, or CPU throttling | Scores fluctuate with host load, threads, or forks | Monitor profilers/host, reduce noise, test under representative load. |
| JIT eliminating computation | `@Benchmark void` with no side effects or consumed return value | `return` the result or call `Blackhole.consume(...)`. |

## 9. Workflow and Reporting Results

A repeatable workflow:

1. **Write a hypothesis** grounded in real workload: variants A/B, data, JVM, metric, and expectation.
2. **Prove functional equivalence:** unit tests for edge cases, compare outputs, verify exceptions and side effects.
3. **Ensure results are consumed:** `return` or `Blackhole`, avoiding indiscriminate `println` or `volatile` writes.
4. **Design data:** pick representative sizes, branch ratios, and distributions; define seeds/corpora and generate outside timed sections when appropriate.
5. **Measure with JMH:** properly scoped state, sufficient warm-up, independent measurement/forks; run a smoke test before serious runs.
6. **Inspect noise:** JIT, GC, allocations, CPU, scheduling; record JVM version and settings.
7. **Interpret conditionally:** compare identical parameters, scores/errors/distributions, and run counts; do not extrapolate microbenchmarks directly to production claims.
8. **Validate in the real application:** p95/p99 latency, throughput, CPU, memory/GC, and user experience before adopting optimizations.

Report template fields to record:

| Field | Information to Publish |
| --- | --- |
| Comparison targets | Method names, semantics, and code version |
| Data | Source, seed, size, distribution, branch ratio, preparation method |
| Environment | JDK vendor/version, CPU, OS, vCPU/quotas, memory, JVM flags |
| Methodology | JMH version, mode, time unit, thread count, warm-up, measurement, forks |
| Results | Score and error per `@Param`, run counts, raw data/JSON |
| Context | Allocation/GC, compiler warm-up, variance, outliers, limitations |
| Conclusion | Which **specific** workload each option fits, and where further validation is needed |

## 10. Self-Check Exercises

1. Remove `return` from the `loop` benchmark (making it a `void` benchmark calling `countLoop(data)`) and run it. Explain why an unusually fast result does not prove the algorithm got faster.
2. Add a benchmark consuming the result via `Blackhole.consume(countLoop(data))`, then compare against the `return` version. The two forms can have different overhead; identical numbers are not required.
3. Run all three distributions (`balanced`, `mostlyPass`, `mostlyFail`) and check whether the ranking of `loop`/`stream` shifts with distribution. Explain why representative data impacts decisions.
4. Increase `size` to `1,048,576` and run in an environment with sufficient RAM. Why can CPU cache behavior and memory bandwidth change the outcome?
5. Rerun with different fork and warm-up counts and observe score variability. Distinguish insufficient warm-up from genuinely shifting workload behavior.
6. Write a hypothesis for an application with 90% “hit” requests and 10% “miss” requests; define a dataset modeling both cases plus a separate cold-start test.
7. Name at least three reasons why a 20% speedup in JMH might fail to improve a service's p99 latency.

## 11. Current Reference Documentation

- [OpenJDK JMH — project and Maven archetype guide](https://github.com/openjdk/jmh): workflow for building JMH and running `target/benchmarks.jar`.
- [OpenJDK JMH — Blackholes](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_09_Blackholes.java): when to use `return` vs. `Blackhole.consume`.
- [OpenJDK JMH — State, Params, and Setup](https://github.com/openjdk/jmh/tree/master/jmh-samples/src/main/java/org/openjdk/jmh/samples): official examples of state scope, lifecycle, multiple parameters, and warm-up.
- [Oracle Java SE 21 — HotSpot Tiered Compilation](https://docs.oracle.com/en/java/javase/21/vm/java-hotspot-virtual-machine-performance-enhancements.html): roles of compilation tiers and profiles.
- [Oracle Java SE 21 — java command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): `-XX:+TieredCompilation`, `-XX:TieredStopAtLevel`, `-XX:+PrintCompilation`, and related HotSpot flags.

**Remember:** under tiered JIT, a sound benchmark must **measure real work, return/consume real results, and use data matching the target scenario**. Warm-up, forks, statistics, and JMH help make measurements systematic, yet cannot rescue semantically mismatched comparisons or unrepresentative data.
