# Warmup, JIT, GC, and Factors That Skew Measurements

Java benchmark results can differ substantially between when an application first starts and when it runs steadily. The JVM needs to load classes, interpret bytecode, collect execution profiles, and compile hot code paths using the JIT; at the same time, the garbage collector (GC) manages objects allocated during execution. If you measure too early, ignore GC, or let environmental factors change between runs, the numbers obtained may not represent real-world performance.

When measuring Java 21 performance, first decide whether the target is **cold start** or **steady state**. Then choose the right measurement method—typically JMH for microbenchmarks and load tests for end-to-end performance. Warmup, JIT, and GC are part of runtime behavior; control and observe them rather than trying to strip all background activity out of measurements.

## 1. Distinguishing Cold Start and Steady State

Two different performance questions require two different methods:

- **Cold start:** how long does the application take from process launch until it is ready to serve? Metrics may include JVM startup, class loading, framework initialization, dependency connections, and time to readiness.
- **Steady state:** after the application has run long enough and the runtime has adapted to the workload, how long does each operation take and how much work does the system complete?

| Goal | What to measure | Approach |
|---|---|---|
| Cold start | Time from process start to readiness, component initialization time | Launch a fresh process for each sample; do not warm up before collecting numbers |
| Steady-state method performance | Duration or throughput of a code snippet after JIT optimization | JMH with warmup, measurement iterations, and multiple forks |
| Service performance | Throughput, latency percentiles, errors, and resources under load | Load test on a long-running service with a separate warmup phase |
| Startup regression after deploy | Startup duration along with initialization steps | Repeat measurements from fresh processes with identical environment and configuration |

Do not use warmup when measuring cold start, because doing so skips the exact interval you need to measure. Conversely, do not conclude steady-state performance from the first few invocations after JVM startup.

## 2. Why Does the JVM Need Warmup?

Java source is compiled into bytecode. At runtime, the HotSpot JVM can interpret bytecode and compile frequently executed code into machine code. The runtime gathers data about actual behavior—such as object types, frequently taken branches, method calls, and execution counts—so the JIT has a basis for optimization.

During the initial phase, performance can fluctuate because:

- Classes and dependencies have not yet been loaded or initialized.
- Bytecode is interpreted before methods become hot.
- The JIT compiler is compiling methods or loops while the application runs.
- Runtime profiles have sparse data, so optimizations have not reached steady state.
- CPU caches, branch predictors, connection pools, and application caches do not yet hold representative state.
- Heap and GC have not entered cycles matching steady-load operation.

Warmup is the phase of running a representative workload before taking primary measurements. The goal is for the JVM and application to approach the target state to measure, not merely to run an arbitrary loop count to fill a quota.

## 3. JIT and Tiered Compilation in HotSpot

HotSpot typically uses **tiered compilation** to balance compilation cost against machine-code performance. Depending on execution frequency and profiles, code can pass through interpretation, fast compilation, and deeper optimization tiers. Exact tiers and compilation decisions are JVM implementation details, not a fixed Java language contract.

A simplified view:

```text
Bytecode executed
        |
        v
   Interpreter
        |
        v
 Profile collection
        |
        v
 Fast compilation (C1)
        |
        v
 Deeper optimization when hot enough (C2)
        |
        v
 Machine code optimized for current profile
```

Not every method passes through every tier or gets compiled by C2. The JVM decides based on profiles, thresholds, and runtime resources. A method may remain interpreted or run code compiled at another tier.

### JIT Factors That Alter Measurements

- **Compilation:** CPU spent compiling can compete with the benchmark during warmup or measurement.
- **On-stack replacement (OSR):** a long-running loop can transition from interpreted execution to compiled code mid-execution; early and later loop iterations may take different times.
- **Inlining:** method calls can be inlined into callers, making measured cost differ from running the method standalone.
- **Escape analysis:** the JVM may eliminate or alter allocations for objects proven not to escape the required scope.
- **Dead-code elimination:** computations with no observable effect may be removed.
- **Speculative optimization:** the JIT can optimize based on the current profile and assumptions about common types or branches.
- **Deoptimization:** when optimization assumptions no longer hold, the JVM can discard optimized code and fall back to a less-optimized tier while collecting a fresh profile.

Therefore, warmup must exercise the same data shapes and code paths as measurement. Warming up with an easy branch while measuring another branch can produce an unrepresentative profile.

## 4. Warmup Does Not Mean JIT Is Completely Stable

There is no fixed warmup iteration count suited to every benchmark. A small method can warm up quickly; a large application needs more time to load frameworks, compile critical paths, and reach representative cache/GC state.

Signs to inspect:

- Are per-iteration warmup times still swinging widely, or have they roughly stabilized?
- Is the JIT still compiling many methods during measurement?
- Does the warmup workload represent real data and branches?
- Do class loading, connection initialization, or lazy initialization appear for the first time during measurement?
- Is GC active during measurement while absent in warmup, or vice versa?

Do not discard an iteration merely because the number looks ugly. If results have not stabilized, extend warmup, investigate the cause, or note clearly that the benchmark captures a transitional phase.

## 5. How Does GC Affect Measurements?

Java allocates objects on the heap. When objects are no longer reachable, GC can reclaim that memory. GC activity can influence timing and throughput through multiple factors:

- **Allocation rate:** bytes allocated per second. Object-heavy tasks can trigger GC more frequently.
- **Live set:** volume of live objects that must be retained. A larger live set increases the data GC must manage.
- **Collection frequency:** frequency of young/old or collector-specific cycles.
- **Pause time:** duration the application stops during stop-the-world phases.
- **Concurrent GC work:** concurrent GC tasks still consume CPU and memory bandwidth.
- **Promotion/retention:** long-lived objects may move to regions managed per the collector's policy.

A benchmark allocating many objects can show very different results when GC runs during measurement. This is not necessarily noise to eliminate: if the production workload allocates at that same rate, GC cost is part of the performance being measured.

### Warmup and Heap State

During warmup, the heap gradually accumulates long-lived objects, caches fill up, and short-lived objects are created and collected. Starting measurement when the heap is nearly empty may not represent a long-running application. However, if warmup creates a different live set than production, the post-warmup heap state can also mislead.

Use data and object lifecycles close to the real workload. Do not force a GC cycle to create a "clean" state and treat that as the standard condition for every benchmark.

### Do Not Use `System.gc()` to Normalize Benchmarks

`System.gc()` is only a hint asking the JVM to consider garbage collection; it does not guarantee a full GC runs immediately or create a production-like heap state. Calling it before each measurement can make the benchmark test an artificial scenario and alter timing, heap layout, and cache state.

To study GC impact, configure collector and heap explicitly, collect GC logs or JFR, and compare under identical workloads. Do not use `System.gc()` as a generic reset button for benchmarks.

## 6. Warmup and Measurement with JMH

JMH (Java Microbenchmark Harness) is a dedicated tool for measuring small code snippets on the JVM. JMH manages warmup iterations, measurement iterations, JVM forks, thread synchronization, and result consumption to mitigate common microbenchmarking biases.

Commonly used concepts:

| Annotation/component | Role |
|---|---|
| `@Benchmark` | Marks a method to measure |
| `@Warmup` | Number and duration of warmup iterations |
| `@Measurement` | Number and duration of measurement iterations |
| `@Fork` | Number of independent JVM processes running the benchmark |
| `@State` | Declares sharing scope of benchmark data |
| `@Setup` / `@TearDown` | Prepares and cleans up state at the appropriate level |
| `@BenchmarkMode` | Selects average time, throughput, sample time, or single-shot |
| `@OutputTimeUnit` | Unit used to display results |
| `Blackhole` | Consumes results to prevent dead-code elimination |

Example:

```java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.infra.Blackhole;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(3)
public class WarmupGcBenchmark {
    @Param({"100", "10000"})
    public int size;

    private int[] values;

    @Setup(Level.Trial)
    public void setup() {
        values = new int[size];
        for (int i = 0; i < values.length; i++) {
            values[i] = i + 1;
        }
    }

    @Benchmark
    public long sumValues() {
        long sum = 0;
        for (int value : values) {
            sum += value;
        }
        return sum;
    }

    @Benchmark
    public void allocateAndConsume(Blackhole blackhole) {
        blackhole.consume(new byte[size]);
    }
}
```

In this example:

- `@Warmup` runs 5 iterations of 1 second each before measuring.
- `@Measurement` collects data over 5 iterations of 1 second each.
- `@Fork(3)` runs the benchmark in three independent JVM processes to reduce profile and JVM state carryover from earlier runs.
- `@Setup(Level.Trial)` generates data before iterations; preparation time is excluded from the benchmark method.
- `sumValues()` returns its result for JMH to consume.
- `allocateAndConsume()` passes the new object into `Blackhole` so allocation work remains observable.

Iteration counts, durations, and fork counts are only starting points. Real benchmarks must be tuned for runtime duration, stability, and workload startup cost.

This snippet is a benchmark class that must be compiled in a project configured with JMH core and the annotation processor; it is not a standalone Java program with a `main` method. When running it, use the JMH runner or the benchmark JAR generated by the build so JMH manages forks and iterations.

## 7. Choosing the Right Benchmark Mode

JMH offers modes serving different goals:

| Mode | What it measures | When appropriate |
|---|---|---|
| `Mode.AverageTime` | Average time per operation | Comparing average cost of small methods |
| `Mode.Throughput` | Operations completed per unit time | Measuring processing rate under repeated execution |
| `Mode.SampleTime` | Sampled operation timing distribution | Observing spread and tail behavior in a benchmark |
| `Mode.SingleShotTime` | Time for a single benchmark execution | Measuring one-shot operations or non-continuous scenarios; requires careful fork/warmup design |

Do not infer end-to-end service latency from a method's average time. JMH primarily measures microbenchmarks inside the JVM; real services also involve networks, queues, connection pools, serialization, scheduling, and other dependencies.

If the goal is API p95/p99 latency, use a load test capable of generating realistic load and measure from the client or defined request boundary. JMH `SampleTime` is useful for studying method timing distributions, but does not replace service-wide percentile measurement.

## 8. Avoiding Dead-Code Elimination and Constant Folding

The JIT optimizes programs based on observable behavior. If a benchmark's result is unused, the computation can be eliminated. If inputs are constants known to the compiler/JIT, results can be precomputed or simplified.

Wrong example:

```java
@Benchmark
public void wrongBenchmark() {
    int result = 40 * 2;
    // result is unused; the computation may be eliminated.
}
```

Better example:

```java
@Benchmark
public int calculate() {
    return computeFromRuntimeState();
}
```

JMH consumes the benchmark return value. If a benchmark has multiple results or cannot return directly, use `Blackhole`:

```java
@Benchmark
public void calculateAndConsume(Blackhole blackhole) {
    blackhole.consume(computeFromRuntimeState());
}
```

Inputs should reflect runtime data and avoid letting the JIT know the entire outcome upfront. However, do not generate random data inside the measured region if the goal is measuring a data-processing algorithm; prepare inputs in `@Setup` and control the seed for repeatability.

## 9. Avoiding Improper Loop Benchmarks

Writing a large loop manually around a method to take the average time can skew results. The JIT may inline, unroll, vectorize, hoist, or optimize the entire loop differently from individual calls. Loop and benchmark harness overhead can also get folded in or optimized away.

Avoid writing by default:

```java
long start = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    operation();
}
long elapsed = System.nanoTime() - start;
```

to infer single-operation cost as `elapsed / 1_000_000`. That code can work for a carefully designed coarse check, but does not replace JMH for microbenchmarking. JMH manages loops, warmup, forks, and results in a far more controlled manner.

`System.nanoTime()` remains the proper API for measuring elapsed intervals within a process because it does not depend on wall-clock time; the issue lies in constructing a manual benchmark harness, not in `nanoTime()` itself. `System.currentTimeMillis()` is a wall clock and is unsuitable for short durations.

In JMH, one invocation of a `@Benchmark` method is normally the unit of operation. If the operation itself is tiny, let JMH drive invocations instead of adding a large manual loop. If the real workload processes a batch, benchmark that batch as a single operation and state the batch size explicitly.

## 10. Setup, State, and Data Sharing Scope

`@Setup` can run at different levels:

- `Level.Trial`: runs once per trial; suitable for creating data used throughout the benchmark.
- `Level.Iteration`: runs before each iteration; useful when state needs resetting between iterations, while setup cost is excluded from the benchmark method.
- `Level.Invocation`: runs before each invocation; use only when per-operation reset is strictly required, because overhead and state transitions can strongly affect the measurement.

Choose `@State` according to sharing scope:

- `Scope.Thread`: each benchmark thread gets its own state, reducing unintended contention.
- `Scope.Benchmark`: threads share one state; suited for measuring shared structures or contention.
- `Scope.Group`: state is shared within a group of benchmark threads.

To measure concurrent access performance, reproduce real production contention. To measure sequential algorithms, per-thread state usually avoids locks or false sharing unrelated to the goal.

## 11. Forking to Avoid State Contamination Across Runs

The JVM retains JIT profiles, code cache, class loading state, and many runtime states throughout a process's lifetime. Running different benchmarks inside the same process can cause later benchmarks to be influenced by compiled code or profiles generated by earlier benchmarks.

JMH uses forks to run benchmarks in fresh JVM processes. Multiple forks help assess variance across independent processes and reduce the risk of results holding only for an accidental JVM state.

Forking does not eliminate every source of bias. The machine can still be affected by background tasks, CPU frequency scaling, thermal throttling, or container limits. Record JDK, JVM flags, hardware, OS, and benchmark configuration when comparing.

## 12. Observing JIT and GC During Benchmarks

Do not look only at the final score. When a benchmark yields unusual numbers, collect runtime evidence.

### GC Logging

Java 21 supports Unified Logging for GC:

```shell
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar app.jar
```

With JMH, you can pass JVM arguments to forks via JMH configuration or the appropriate command-line runner options. Then correlate GC timestamps with measurement iterations and latency/throughput numbers.

### JMH GC Profiler

JMH includes a `gc` profiler to collect metrics such as allocation rate, GC count, and GC duration:

```shell
java -jar target/benchmarks.jar -prof gc
```

Useful metrics typically include:

- `gc.alloc.rate`: estimated allocation rate.
- `gc.alloc.rate.norm`: normalized bytes allocated per operation.
- `gc.count`: number of GCs during measurement.
- `gc.time`: total GC time recorded.

Read these values alongside the benchmark score. Two algorithms with similar execution times may differ significantly in allocation, causing one to create much higher GC pressure at service scale.

### JFR

JFR lets you view compilation, GC, allocation, thread scheduling, and CPU sampling events in one recording:

```shell
java -XX:StartFlightRecording=filename=benchmark.jfr,dumponexit=true -jar app.jar
```

You can use `jcmd` to start a recording on a running process if permissions and runtime allow. JFR helps correlate JIT compilation or GC activity with latency spikes.

Do not enable every detailed log or profiler during the run used to publish final numbers if tool overhead alters the workload. Use a separate diagnostic run, then re-measure with a low-overhead configuration.

## 13. Environmental Factors Causing Skew

Even with identical benchmark code and JVM flags, the environment can alter results:

| Factor | Possible impact | How to control |
|---|---|---|
| CPU frequency scaling/turbo | CPU frequency changes with load and temperature | Record power mode, repeat multiple times, keep stable power conditions |
| Thermal throttling | CPU downclocks when overheating | Monitor temperature, avoid overly long continuous benchmark runs |
| Background processes | Compete for CPU, cache, and I/O | Minimize background tasks, use dedicated machines/runners when needed |
| Container CPU quota | CPU throttled even when host has idle cores | Record CPU limit/quota and benchmark under identical limits |
| Memory/container limit | GC or OS experiences memory pressure | Record heap, RSS, direct memory, and memory limits |
| JDK vendor/update | JIT, GC, and runtime implementations may differ | Specify vendor, version, and build number |
| JVM flags | Heap, collector, compiler, or thread policies change | Record all flags and keep them identical when comparing |
| CPU architecture/OS | JIT emits different machine code and native libraries differ | Compare on the same target platform |
| Cache/data state | Cold cache and warm cache have different latencies | Specify clearly whether measuring cold-cache or warm-cache |
| Background GC/compilation | Runtime tasks compete for CPU | Collect JFR/GC logs in a dedicated diagnostic run |

Do not compare two numbers directly if they were measured on different machines, different container quotas, or different JDK builds without clearly noting those differences.

## 14. Measuring Latency: Average Does Not Tell the Whole Story

Average time can hide a group of very slow operations. For request-serving systems, inspect the latency distribution:

- **p50:** half of requests have latency at or below this value.
- **p95:** 95% of requests have latency at or below this value.
- **p99:** 99% of requests have latency at or below this value.
- **Maximum:** highest value in the sample; sensitive to outliers and sample size.

Example:

| Metric | Latency |
|---|---:|
| p50 | 18 ms |
| p95 | 75 ms |
| p99 | 240 ms |
| Maximum | 680 ms |

These results show most requests are fast, yet significant tail latency exists. GC pauses, JIT compilation, queueing, lock contention, network, or downstreams can all contribute to the tail; use JFR, GC logs, and traces to pinpoint causes rather than guessing from percentiles.

For load tests, watch out for **coordinated omission**: if the load generator sends a new request only after the previous request finishes, when the service slows down the generator slows its sending rate as well and may miss latencies users would experience under a fixed arrival rate. Choose an appropriate load model (closed-loop or open-loop), track offered load and completed throughput, and use histograms/percentiles with clear recording semantics.

## 15. Common Mistakes

| Mistake | Why it skews results | Proper practice |
|---|---|---|
| Measuring the very first call and concluding steady state | JIT, class loading, and initialization are not stabilized | Use separate warmup; measure cold start in a separate scenario |
| Warming up with a different workload than measurement | JIT profiles and caches are unrepresentative | Use identical code paths and input distributions |
| Running the benchmark in only one JVM process | Results may depend on accidental JIT/profile state | Use multiple forks and report variance |
| Ignoring GC to get "clean" results | GC cost may be a real part of the workload | Measure allocation/GC and keep heap conditions consistent |
| Calling `System.gc()` before every measurement | Does not guarantee a standard heap state and alters workload | Use GC logs/JFR; design state to match the target |
| Not consuming results | JIT may eliminate the computation | Return results or use JMH `Blackhole` |
| Using constant inputs | JIT may constant-fold or specialize | Use controllable runtime state/inputs |
| Writing a large manual loop and dividing by iteration count | Loop optimizations and overhead distort per-op cost | Use JMH and benchmark the true operation unit |
| Accidentally placing setup inside the measured region | Initialization dominates the cost being measured | Choose appropriate `@Setup` level and scope |
| Reporting only averages | Tail latency is hidden | Report p50/p95/p99 for services and describe histograms |
| Enabling heavy profilers during final measurement | Observation tools alter performance | Diagnose separately, then re-measure with low overhead |
| Not recording JVM flags/JDK build | Impossible to reproduce or explain differences | Save environment metadata with results |

## 16. A Repeatable Benchmarking Workflow

A practical workflow for Java 21:

1. **Define the goal:** cold start, method latency, throughput, allocation rate, or service p99.
2. **Choose tools:** JMH for microbenchmarks; load tests for services; JFR/GC logs for runtime diagnostics.
3. **Lock down the environment:** JDK vendor/update, OS, CPU, container quotas, heap, GC, and JVM flags.
4. **Prepare inputs:** generate representative data, control seeds, and avoid unrealistic constant inputs.
5. **Warm up:** run the same workload until metrics exhibit stability suited to the goal.
6. **Measure:** collect multiple iterations and multiple forks; do not include setup time unless it belongs to what is measured.
7. **Observe GC/JIT:** use profilers or separate recordings to catch abnormal compilation, allocation, GC, and pauses.
8. **Repeat and compare:** run multiple times, inspect medians/variance across forks, and never pick only the single best run.
9. **Report:** document scores, units, warmup/measurement config, forks, JDK, flags, hardware, workload, and measurement limitations.

If the goal is cold start, every sample must start from a fresh process and measure until readiness. If the goal is steady state, warmup must be separated from measurement while still using a representative workload. Never blend these two goals into a single number.

## 17. Checklist Before Publishing Results

- Clearly specify whether measuring cold start or steady state.
- Use JMH for microbenchmarks instead of simple hand-written timers/loops.
- Configure sufficient warmup, measurement, and forks to observe stability.
- Use identical workloads/input distributions in warmup and measurement.
- Ensure results are consumed to prevent dead-code elimination.
- Avoid constant folding and unrepresentative loop benchmarks.
- Choose `@State` and `@Setup` matching the goal, avoiding unintended contention or setup overhead.
- Monitor allocation rate, GC count/time, and heap occupancy.
- Do not use `System.gc()` as a benchmark reset mechanism.
- Record JDK vendor/update, JVM flags, GC, heap, OS, CPU, and container limits.
- Report throughput and appropriate latency percentiles, not averages alone.
- Check for coordinated omission in load tests and state the load model clearly.
- Use JFR/GC logs in dedicated diagnostic runs, then re-measure after disabling high-overhead tools.
- Repeat benchmarks and report variance across forks/runs.

Warmup lets the JVM gather profiles and lets the JIT optimize frequently used code paths; GC and allocation reflect the workload's object-management cost. Reliable performance measurement requires separating cold start from steady state, using appropriate tools like JMH, controlling the environment, consuming results, and observing the runtime. Only when measurement conditions and result limitations are clearly documented can a development team compare Java 21 changes on a sound basis.
