# The Impact of Warm-Up on Performance Measurements Under Tiered JIT

## 1. Practical Question: Why Does the Same Piece of Java Code Run Slower the First Time?

You run a Java function many times, time it with `System.nanoTime()`, and notice that early iterations can be slower than later ones. Sometimes execution time spikes mid-run, or a later iteration is even slower than an earlier one. That alone **is insufficient to conclude the function is fully optimized or has a regression**: the HotSpot JVM changes its execution strategy while the program runs.

In modern JDKs, **tiered compilation** combines an interpreter, the C1 compiler, and the optimizing C2 compiler to balance fast startup with long-running performance. The JVM can collect execution *profiles*, compile hot methods, recompile at another tier, replace compiled code, or **deoptimize** back to a safe execution path when an optimization assumption no longer holds. At the same time, class loading, caches, garbage collection (GC), JIT background threads, CPU scheduling, and I/O also affect measured timings.

**Warm-up** is the phase of running a workload before collecting metrics in order to reduce the impact of initial setup, profile gathering, and early compilation. There is no universal “standard warm-up iteration count” valid for every method, JVM, device, or workload.

This article helps you:
- Explain how warm-up affects measured **execution time, throughput, and stability**.
- Recognize HotSpot compilation tiers and why performance does not improve linearly with invocation count.
- Write a Java 17+ experiment to observe dynamic timings while **not mistaking a demo for a reliable benchmark**.
- Design steady-state measurements with **JMH**, separating warm-up/measurement/forks and preventing dead-code elimination.
- Distinguish **cold-start latency** requirements from **steady-state throughput/latency** when making real performance decisions.

**Scope:** this knowledge applies to modern HotSpot/JDK releases rather than measurement rules tied to an older Java version. Tiered compilation appeared in Java 7 and continues to evolve; the HotSpot levels and options discussed here are implementation details, not a mandatory contract across every Java Virtual Machine.

## 2. How Does HotSpot Tiered JIT Change Execution State?

HotSpot has commonly used optimization levels:

| Level | Mechanism | Measurement Implication |
| --- | --- | --- |
| 0 | Interpreter | Bytecode executes with basic profiling info; early calls may carry unoptimized overhead. |
| 1 | C1, little or no profile collection | Fast native code generated early for some methods, such as small ones. |
| 2 | C1 with limited profiling | Balances profiling cost and speed; **not every method passes through this level**. |
| 3 | C1 with full profiling | Collects type, branch, and frequency info for use by the optimizing compiler. |
| 4 | Deeply optimizing C2 | Can inline, optimize loops, remove unnecessary work, and exploit profiles; generally targets long-term throughput. |

This is a **general model** of HotSpot: a method can go directly from the interpreter to an appropriate tier, remain in C1, be compiled via *on-stack replacement* (OSR) for a hot loop, or never need level 4. You cannot use a fixed invocation count `N` to infer the current tier with certainty.

Common timeline:

~~~text
JVM starts
   |
   v
Class loading / initialization -> Interpreter (L0)
   |                               |
   |                     Collect invocation/branch/type profiles
   |                               |
   +------------------> C1 native code (L1/L2/L3)
                                   |
                            Hot code + profile
                                   |
                                   v
                             C2 native code (L4)
                                   |
                    Profile assumption invalidated?
                         /                     \
                       Yes                      No
                       |                        |
             Deoptimization/recompile      Keep running
                       |
                 Temporary latency spike or shift
~~~

A measurement taken during the L0/C1 phase can differ markedly from one taken after C2. If the initial profile sees only one data type, the JVM may inline a specific call path; when later workload introduces a new type, the assumption becomes invalid and the JVM must deoptimize. Therefore **warming up with unrepresentative data can skew results**, even after tens of thousands of warm-up iterations.

### Components Commonly Mistaken as “Purely JIT”

- **Class loading, verification, linking, static initialization:** first access to a class or endpoint can trigger loading and initialization; this time is not JIT compilation cost.
- **Framework initialization:** dependency injection, ORM mappings, serializers, proxies/lazy initialization, DNS, or TLS handshakes can make early calls slow.
- **CPU instruction/data caches and branch predictors:** repeated runs over the same data can run faster because caches are warm. A “hot cache” benchmark differs from business flows reading changing data.
- **GC and allocation:** objects allocated during warm-up alter heap occupancy and GC timing during measurement.
- **OS scheduling/CPU frequency/thermal throttling/container quotas:** identical bytecode still varies in execution speed.
- **Code cache and compiler threads:** background compilation consumes CPU; a full code cache or busy compiler also affects tier promotion.

Hence **warm-up is multiple overlapping effects**, not a switch reading “JIT finished compiling so everything is stable.”

## 3. How Does Warm-Up Distort Measurements?

### 3.1. Mixing Cold and Hot Makes Averages Meaningless

Suppose a workload has the following processing times (for illustration only):

| Iteration | Time |
| --- | ---: |
| 1 | 12 ms |
| 2 | 8 ms |
| 3 | 5 ms |
| 4 | 2 ms |
| 5 | 2 ms |

The average of all five iterations is **5.8 ms**, while the average of the last two is **2 ms**. Which conclusion is valid depends on **what you need to measure**:

- If evaluating **first-call latency**, you must not discard iteration 1; use a dedicated cold-start metric.
- If evaluating a **steady-state service**, early iterations can be treated as warm-up and measured after the system reaches a representative state.
- If real workload frequently scales to zero, restarts, or has many rarely hit endpoints, treating everything as steady state yields overly optimistic estimates.

Neither 5.8 ms nor 2 ms in this example reveals variance, p95/p99, GC pauses, or throughput under concurrent requests.

### 3.2. Too Little Warm-Up

JIT compilation has not finished, class loading is still happening, and caches are still cold. Measurement data often trends downward over time. Two compared versions may be sampled in **two different JVM states**: version A has reached C2 while version B is still in C1. The measured difference then fails to represent algorithmic difference.

### 3.3. Too Much or Unrepresentative Warm-Up

If warm-up repeatedly scans the same small array, data may stay entirely in CPU cache, branch/type profiles diverge from reality, and GC behavior differs from production. If warm-up counts toward overall resource budgets or retains many objects, subsequent measurements may experience higher CPU or GC overhead.

**Do not choose iteration counts by gut feel.** Inspect how successive measurements evolve alongside JIT/GC events, and compare stability across **multiple independent JVM processes**.

### 3.4. A Plateau Is Not Guaranteed to Be the Final Optimum

A brief stable stretch may still be C1 code; late C2 compilation can shift results again. The JIT can also deoptimize when data diverges from profiles or heap/CPU conditions change. Seeing “the last three iterations look similar” is not enough to assert the benchmark has reached steady state for all inputs.

## 4. Java 17+ Demo: Observing Consecutive Timed Rounds

This example is designed to **observe warm-up effects**, not to claim approach A outperforms B in production. Each round runs the same workload over an array initialized in code; the result is stored via a `volatile` variable to prevent complete dead-code elimination. Per-round timings remain subject to JIT, OS, cache, and GC effects.

**File `JitWarmupDemo.java`:**

~~~java
import java.util.Locale;

public final class JitWarmupDemo {
    private static final int[] DATA = new int[4096];
    private static volatile long sink;

    static {
        for (int i = 0; i < DATA.length; i++) {
            DATA[i] = (i * 31 + 7) & 1023;
        }
    }

    private static long compute(int salt) {
        long total = 0;
        for (int value : DATA) {
            total += Integer.rotateLeft(value ^ salt, salt & 15);
        }
        return total;
    }

    private static long runBatch() {
        long total = 0;
        for (int i = 0; i < 4_000; i++) {
            total += compute(i & 31);
        }
        return total;
    }

    public static void main(String[] args) {
        long previous = Long.MIN_VALUE;
        boolean consistent = true;

        for (int round = 1; round <= 8; round++) {
            long start = System.nanoTime();
            long result = runBatch();
            long elapsed = System.nanoTime() - start;

            sink = result;
            if (round > 1 && result != previous) {
                consistent = false;
            }
            previous = result;

            System.out.printf(Locale.ROOT, "Round %d: %.3f ms%n",
                    round, elapsed / 1_000_000.0);
        }

        System.out.println("Results equal: " + consistent);
        System.out.println("Checksum: " + sink);
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac -encoding UTF-8 JitWarmupDemo.java
java JitWarmupDemo
~~~

Typical output format (the timings below are **illustrative only**; always measure on your own machine):

~~~text
Round 1: 50.000 ms
Round 2: 20.000 ms
Round 3: 13.000 ms
Round 4: 12.000 ms
Round 5: 12.000 ms
Round 6: 13.000 ms
Round 7: 12.000 ms
Round 8: 12.000 ms
Results equal: true
Checksum: <fixed numeric value computed by the program>
~~~

`Results equal: true` is expected to stay consistent if inputs are unchanged; **timings are not guaranteed to improve monotonically**. The checksum line depends on the example's calculation and is printed at runtime—do not treat this placeholder as exact expected program stdout in automated reports.

Why should this not be treated as a formal benchmark?

- Each round is a single measurement over the whole batch, with no multiple JVM forks or confidence intervals.
- The JIT can continue compiling between rounds. Round 1 may include initialization of relevant classes and compilation cost.
- The input array never changes, so caching, branch profiles, and memory access patterns differ from real workloads.
- `System.nanoTime()` reads a monotonic clock for interval timing; subtracting readings measures **elapsed wall time**, not exact CPU time of the function alone.
- Writing to `volatile sink` keeps the result observable, yet does not guard against all dead-code elimination, constant folding, or compiler optimizations. JMH provides a proper harness.

**To observe JIT compilation while running the demo:**

~~~bash
java -XX:+PrintCompilation JitWarmupDemo
~~~

You will see lines with method names, levels, and compilation statuses interleaved with program stdout. Log contents depend on JDK, hardware, and timing; do not hard-code compilation counts as test expectations. You can redirect stdout to a file for inspection:

~~~bash
java -XX:+PrintCompilation JitWarmupDemo > jit-compilation.log
~~~

HotSpot logs commonly show levels 3/4, `%` markers for OSR, or `made not entrant` when compiled versions are replaced/invalidated. Do not treat an isolated “not entrant” marker as an application error or conclude that every code replacement is a deoptimization; interpret it in context of compilation and workload.

## 5. Using JMH to Measure Steady State Properly

OpenJDK's **JMH (Java Microbenchmark Harness)** is designed for JVM microbenchmarks. It provides warm-up iterations, measurement iterations, multiple process forks, result consumption by the harness, and state/setup lifecycles to avoid common measurement pitfalls. JMH does not make a poorly designed workload or dataset automatically valid; you still must measure the right thing.

Key concepts:

| JMH Mechanism | Purpose | Mistake if Ignored |
| --- | --- | --- |
| `@Warmup` | Runs the benchmark before measurement in the same fork; excluded from score by default. | Accidentally mixing startup/initial JIT cost into steady-state numbers. |
| `@Measurement` | Specifies iteration count and duration per iteration for collecting metrics. | Taking a single noisy sample. |
| `@Fork` | Runs in independent JVM processes; each fork gets separate warm-up and measurement. | Prior benchmark runs pollute profile/JIT/heap state of later benchmarks. |
| `@State` | Manages benchmark data, separating setup from the measured section. | Including unwanted input-preparation time in timings. |
| `@Setup(Level.Trial/Iteration)` | Prepares data at the appropriate lifecycle scope. | Mutated state changes across rounds, altering the workload. |
| `@Benchmark` return value / `Blackhole` | Makes results observable so the compiler cannot eliminate all work. | Timing code that the JIT optimized away. |
| `@Param` | Intentionally tests multiple input sizes/shapes. | Optimizing only for one tiny array sitting in cache. |
| `@BenchmarkMode` | Selects AverageTime, Throughput, SampleTime, etc., matching the question. | Interpreting nanoseconds/op as service requests/s or tail latency. |

### Standard JMH Example for a Warmed-Up Measurement

**File `JitWarmupBenchmark.java`**, placed inside a **JMH project configured with dependencies and annotation processor** per official OpenJDK instructions. This is **not a standalone program** that compiles with `javac` without JMH libraries:

~~~java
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
@Fork(3)
public class JitWarmupBenchmark {
    @Param({"256", "4096"})
    public int size;

    private int[] data;

    @Setup(Level.Trial)
    public void setUp() {
        data = new int[size];
        for (int i = 0; i < data.length; i++) {
            data[i] = (i * 31 + 7) & 1023;
        }
    }

    @Benchmark
    public long sumSquares() {
        long total = 0;
        for (int value : data) {
            total += (long) value * value;
        }
        return total;
    }
}
~~~

How to run once the JMH project builds `target/benchmarks.jar` per official instructions:

~~~bash
java -jar target/benchmarks.jar JitWarmupBenchmark
~~~

Or pass explicit parameters:

~~~bash
java -jar target/benchmarks.jar JitWarmupBenchmark -wi 5 -w 1s -i 5 -r 1s -f 3
~~~

- `-wi 5 -w 1s`: five warm-up iterations, about one second each.
- `-i 5 -r 1s`: five measurement iterations, about one second each.
- `-f 3`: three independent JVM forks.
- `Mode.AverageTime`: reports average cost per operation, here in microseconds/op—**not p99 request latency**.
- `@Param` runs across different data sizes. `@Setup(Level.Trial)` builds input before measurement; the benchmark computes only the sum-of-squares loop. The return value is consumed by JMH.

**The numbers 5 iterations, 1 second, 3 forks are learning defaults**, not a rule right for every workload. Increase duration, forks, or data variety if results still fluctuate; examine per-iteration scores and variance. If the real program suffers from cold start, design a separate startup test instead of adding warm-up to hide that cost.

### Notes on Setup and State

If a benchmark repeatedly calls `sort` on the same array, the first call sorts unsorted data while subsequent calls sort already-sorted arrays, measuring **two different workloads**. If the goal is “sorting an unsorted array,” recreate/copy/reset inputs at the appropriate `@Setup` level and clarify whether copy overhead is part of what is measured. Avoid `@Setup(Level.Invocation)` mechanically, because per-invocation setup carries its own overhead and can disrupt optimizations realistic in production. For stateful benchmarks, describing the workload is the most critical part of the experiment.

## 6. Distinguishing Measurement Goals: Startup, Ramp-Up, Steady-State, and Tail Latency

| Goal | How Should Warm-Up Be Handled? | Metrics to Report |
| --- | --- | --- |
| **Cold startup** — fresh process launch until ready | **Do not exclude** startup time or required lazy initialization. Launch multiple fresh processes. | Time-to-ready, startup CPU/RSS, first-request latency. |
| **Ramp-up** — performance improving as the system warms up | Keep the full timeline; do not report only post-warm-up averages. | Throughput and latency over time, seconds to reach stable SLO. |
| **Steady-state microbenchmark** — performance of a warmed-up Java kernel | Use JMH warm-up + measurement + forks; verify actual stability. | Mean score or throughput, variance, and experiment config. |
| **Long-lived service handling traffic** | Pre-warm only if production does the same; run representative workloads under realistic load. | Throughput, p95/p99 request latency, error rate, CPU, heap/RSS, GC. |
| **Batch job / serverless / scale-to-zero** | Do not arbitrarily discard startup if lifetimes are short. | End-to-end elapsed time on fresh processes, warm-up/initialization cost. |

An endpoint scoring 20 µs/op on average in JMH does not mean the application can serve 50,000 HTTP requests/s: network, serialization, thread scheduling, locks, DB, queues, and contention are absent in a small function benchmark. Likewise, warm-up can reduce post-startup latency yet **cannot replace** capacity planning for throughput and tail latency.

## 7. How to Prove the JIT Caused the Observed Change

If results improve across rounds, corroborate the hypothesis with multiple data sources:

1. **Print timed rounds sequentially** and check whether stability shifts. Do not just compare first vs. last averages, since a GC pause can create outliers.
2. **Observe compilation** with `-XX:+PrintCompilation` in a diagnostic run. See which tier compiled your method and when, keeping in mind diagnostic output has overhead and can shift timing.
3. **Collect JFR** in a separate run if you need to analyze hot methods, compilation, allocation/GC, and CPU; JFR events depend on recording settings, so check which events are actually recorded.
4. **Compare GC/CPU:** enable Unified JVM Logging `-Xlog:gc` or JFR to spot GC coinciding with latency spikes. Class-loading logs `-Xlog:class+load=info` help when lazy initialization is suspected (output can be very large).
5. **Repeat in fresh JVMs:** does the “first round slow, later rounds fast” pattern repeat across multiple processes? If only one process slowed down, OS background activity may be the cause.
6. **Test representative workloads:** vary input types, sizes, polymorphism, branch skew, or cache residency; if the effect reverses, profile differences and data locality may be the reason.

Example diagnostic commands on Java 17+:

~~~bash
java -XX:+PrintCompilation JitWarmupDemo > jit-compilation.log
java -Xlog:gc=info JitWarmupDemo
java -Xlog:class+load=info JitWarmupDemo > class-loading.log
java -XX:StartFlightRecording=filename=warmup.jfr,settings=profile,dumponexit=true JitWarmupDemo
~~~

Run **each command in a fresh process** rather than treating them as the same measurement run. Data from `jit-compilation.log` is not clean benchmark timing because it includes diagnostic output. `warmup.jfr` can be opened with Java Mission Control or JFR CLI tools. Because the demo exits quickly, useful events may be sparse; choose an appropriate experiment duration.

### Signs of Hot Compilation and Deoptimization

- A method appearing at C1 tier 3 and then C2 tier 4 usually shows it grew “hot” enough in that run, yet **does not prove** the entire program has reached steady state.
- Recompilation or `made not entrant` can reflect compiled code replacement; confirming deoptimization tied to inputs/assumptions requires deeper diagnostics.
- A method staying in C1 is not automatically an “error”: short methods, hotness, compiler load, policy, and other conditions affect tiers.
- Warm-up is not settled while timings shift alongside GC/JIT events, yet stable timings alone do not prove all compiler activity has stopped.

**Do not disable tiered compilation to make a benchmark “fair”** if production runs with it enabled. `-XX:-TieredCompilation` alters compiler strategy and can change both startup and steady state; use it solely as an intentional diagnostic experiment, never as representative of production.

## 8. Experimental Methodology for Comparing Two Implementations

Suppose you want to compare two ways to process a `List` or two data structures:

1. **Define the workload:** size, input distribution, read/write ratio, data-type diversity, max memory, and concurrency must match real scenarios.
2. **Verify correctness:** both implementations must return identical results. Never compare a function doing less work against one fulfilling all requirements.
3. **Separate startup:** if measuring cold start, launch fresh JVM processes and measure separately; if measuring steady state, use JMH or a warmed-up harness.
4. **Avoid sharing state across variants in one process:** use multiple JMH forks; alternate variant order or run controlled trials to avoid cache, thermal, and compiler-profile bias.
5. **Hold the baseline constant:** identical JDK vendor/build/version, JVM flags, heap/GC, CPU quota, machine architecture, isolation, inputs, and load level.
6. **Measure repeatedly:** record per-iteration, per-fork, and variance metrics; investigate outliers instead of deleting them arbitrarily.
7. **Analyze trade-offs:** inspect allocation/GC, CPU, and RSS if a faster implementation uses far more memory; service-level latency metrics decide the SLO.
8. **Record full reproducibility details:** OS, CPU, JVM, benchmark version, command, dataset, warm-up/measurement durations, fork count, and raw output.

Experiment table template (fill in values **after** running, do not guess):

| Variant | Workload | Warm-up / forks | Steady-state score | Variance | Peak RSS / GC | SLO conclusion |
| --- | --- | --- | --- | --- | --- | --- |
| A | [description] | [duration / forks] | [measurement] | [measurement] | [measurement] | [assessment] |
| B | [description] | [duration / forks] | [measurement] | [measurement] | [measurement] | [assessment] |

For the question “how long until the application speeds up?”, also plot *time since startup → throughput/latency*. Steady-state benchmarks cannot substitute for a ramp-up curve.

## 9. Mistakes That Lead to Wrong Conclusions

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Calling a method once and timing with `nanoTime()` | Mixes class loading, interpreter, JIT, caches, and OS scheduling | Measure cold start separately, or warm up + run multiple iterations/forks. |
| Running 10,000 loops before measuring and assuming “JIT is done” | Tiers depend on workload, profile, policy, and CPU; no fixed threshold | Observe stability and JIT events; use JMH for microbenchmarks. |
| Warming up with non-production data | JIT may profile different branches/types; cache state is unrepresentative | Warm up and measure using realistic workload distributions. |
| Benchmarking two methods sequentially in one `main` | Creates ordering effects and shared JIT/cache/GC state | Separate forks; randomize or balance run order when appropriate. |
| Discarding computed results | JIT may eliminate code with no observable side effects | Return results or use JMH `Blackhole`; verify correctness. |
| Including data initialization inside the function timing | Unintentionally measures setup + operation | Use `@State`/`@Setup` and clearly define measurement scope. |
| Reusing mutated inputs | Later iterations measure a different workload than the first | Reset/copy inputs with proper semantics and document overhead. |
| Reporting only the post-warm-up average | Hides tail latency, GC pauses, and cross-fork variance | Report variance, relevant percentiles, raw runs, and service metrics. |
| Using JMH scores to claim HTTP throughput | Ignores network, DB, thread contention, and framework overhead | Run end-to-end tests under realistic load for system SLOs. |
| Disabling JIT or changing JVM flags to remove noise, then comparing to production | Measures a runtime different from real execution | Keep production flags; use controlled flag changes only for diagnosis. |
| Using `Thread.sleep` as warm-up | Sleeping does not execute hot methods or build profiles | Run real workload to warm up and monitor state. |
| Cherry-picking only the fastest run | Arbitrary outlier removal introduces bias | Use multiple iterations/forks and report the full distribution. |

## 10. Pre-Publication Checklist for Performance Numbers

- [ ] I know whether the goal is **cold startup**, **ramp-up**, **steady-state microbenchmark**, or **end-to-end service**.
- [ ] Warm-up executes a representative workload and is excluded from measurement if the target is steady state.
- [ ] JMH is used for microbenchmarks; state is properly scoped and results are not optimized away.
- [ ] Multiple independent JVM forks are run; iteration count/duration is sufficient to check stability.
- [ ] JIT compilation, deoptimization, GC, class loading, CPU caches, and OS scheduling have been accounted for.
- [ ] Compared datasets share identical JDK/flags, hardware, memory/CPU quotas, concurrency, and inputs.
- [ ] Scores, variance, and raw data are preserved; not just the fastest number is presented.
- [ ] Steady-state numbers are not used to deny real-application cold-start costs.
- [ ] If a decision affects production systems, it is verified via application-level throughput, p95/p99, and memory/GC.

## Reference Materials (Currently Valid)

- [Oracle JDK 25 — Java HotSpot Virtual Machine Performance Enhancements, Tiered Compilation](https://docs.oracle.com/en/java/javase/25/vm/java-hotspot-virtual-machine-performance-enhancements.html): goals and mechanics of tiered compilers.
- [Oracle JDK 25 — The java Command, Advanced JIT Compiler Options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:+PrintCompilation`, `-XX:-TieredCompilation`, code cache, and JVM flags.
- [OpenJDK — Java Microbenchmark Harness (JMH)](https://github.com/openjdk/jmh): benchmark structure, annotation processing, and samples.
- [OpenJDK — JMH Warmup annotation](https://github.com/openjdk/jmh/blob/master/jmh-core/src/main/java/org/openjdk/jmh/annotations/Warmup.java): warm-up iteration count/duration and override behavior.
- [Microsoft Java Engineering — How Tiered Compilation works in OpenJDK](https://devblogs.microsoft.com/java/how-tiered-compilation-works-in-openjdk/): explanation of HotSpot C1/C2, profiles, and compilation policy.

**Remember:** simply running the JVM many times does not prove a measurement is trustworthy. To measure warmed-up performance, you need a valid workload, verified warm-up, multiple JVM forks, and appropriate metrics; to measure startup, you must **preserve** initialization/JIT costs rather than excluding them.
