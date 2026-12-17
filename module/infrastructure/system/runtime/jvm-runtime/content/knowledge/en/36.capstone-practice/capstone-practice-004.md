# Observing Warm-Up, JIT Compilation, and Performance Changes Over Time

A Java service typically does not reach steady-state performance on its very first request. When the JVM starts up, code may execute through the interpreter; frequently called methods are progressively compiled by the JIT compiler; profiles collected at runtime help the compiler select appropriate optimizations. At the same time, the application loads classes, warms caches, opens connection pools, and goes through garbage collection cycles. These activities cause throughput and latency to fluctuate over time.

This lab guides you through observing a Java workload from startup to steady state, collecting JFR and JIT compilation logs, reading signs of interpreter/C1/C2, OSR, and deoptimization, and distinguishing JIT effects from GC, class loading, and external factors outside the JVM.

The goal is not merely chasing a single peak benchmark number. You will build an evidence chain to answer:

- At what point after startup does performance change?
- Which methods are compiled, at which tier, and when?
- Does warm-up end because metrics stabilize, or merely because the workload changed?
- Do compilation/deoptimization events coincide with latency spikes?
- Do GC, class loading, caches, or downstream I/O explain the variance?
- How do you compare two JVM configurations in a controlled manner?

## 1. Context: Why Does Performance Change Over Time?

The JVM optimizes incrementally based on actual behavior. A first request may pay the cost of class initialization, symbol resolution, library loading, framework initialization, and connection establishment. Afterward, frequently invoked methods become candidates for JIT compilation. The compiler uses profiles of data types, branches, and call sites to generate machine code tailored to the observed workload.

A conceptual timeline:

~~~mermaid
flowchart LR
    A["Startup"] --> B["Class loading / initialization"]
    B --> C["Interpreter + profiling"]
    C --> D["C1 compilation"]
    D --> E["C2 optimized code"]
    E --> F["Steady-state candidate"]
    F --> G["Profile changes / deoptimization"]
    G --> H["Recompile or new steady state"]
~~~

This is a conceptual model. A method does not necessarily pass through every tier in the exact same sequence; tiering, thresholds, OSR, and compiler policies depend on the JDK, flags, workload, and VM state.

### 1.1. Sources of Variance Other Than JIT

| Source | Behavior Over Time | Evidence to Check |
|---|---|---|
| Class loading/initialization | Slow first requests, high startup CPU | Class load events/logs, JFR |
| JIT warm-up | Throughput rises or CPU/method latency drops after a period | Compilation events/logs, execution samples |
| GC | Periodic latency spikes or CPU increases | GC logs, JFR GC events |
| Cache warm-up | Latency drops once data has been accessed initially | Cache hit/miss, application metrics |
| Connection pool | First requests slow due to establishing connections | Pool metrics, downstream logs |
| JIT deoptimization | Compiled code is invalidated; recompilation may follow | Deoptimization events/logs, compiler events |
| CPU throttling/noisy neighbor | Throughput fluctuates with host/container load | OS/container CPU metrics |
| JIT code cache pressure | Compilation becomes constrained or code cache nears full | Code cache/compiler logs, VM flags |

Never attribute all post-startup performance changes solely to the JIT. Cross-reference multiple data sources within the same time window.

## 2. Execution Model and Tiered Compilation

HotSpot includes an interpreter and JIT compilers. With tiered compilation enabled (typically the default on many modern server configurations), the JVM can use C1 for fast compilation and profiling, then C2 to generate more heavily optimized code for sufficiently hot methods.

### 2.1. Common Execution Levels

| Level | Common Name | General Role |
|---:|---|---|
| 0 | Interpreter | Executes bytecode and collects profiling info per policy |
| 1 | Simple C1 | Fast compilation, minimal profiling |
| 2 | Limited-profile C1 | C1 with limited profiling |
| 3 | Full-profile C1 | C1 collecting fuller profiling data |
| 4 | C2 | Optimizing compilation based on profiles and deeper analysis |

Level names and usage are HotSpot implementation details. Do not generalize this table into a contract across all JVM implementations.

### 2.2. Why Not Compile Every Method Immediately at Startup?

Compilation costs CPU and memory. Compiling every method at startup would mean:

- Startup takes longer.
- Rarely executed methods still consume compiler time and code cache.
- The compiler may lack profile data to select suitable optimizations.
- Code optimized under wrong assumptions may need to be deoptimized later.

The JVM prioritizes methods and call sites that become sufficiently hot under its policy. Infrequently called methods can continue running in the interpreter or simple C1.

### 2.3. Profile-Guided Optimization

At runtime, the JVM can collect:

- Method invocation frequency.
- Receiver types observed at virtual/interface call sites.
- Which branches are taken most often.
- Loop and back-edge activity.
- Certain exception and type profile information.

The compiler uses this data to inline methods, eliminate cold branches, optimize type checks, or emit specialized code. This is why identical bytecode can execute faster after warm-up.

### 2.4. Inlining

Inlining replaces a method call with the callee's body at the call site when the compiler judges it beneficial and valid. It can reduce call overhead and unlock interprocedural optimizations.

Inlining is not always beneficial:

- Large methods can inflate code size.
- Excessive inlining can increase code cache pressure.
- Changing type profiles can invalidate assumptions.
- A polymorphic call site can be harder to optimize than a monomorphic call site.

When reading compilation logs, treat inlining decisions as evidence explaining compiler choices rather than standalone performance KPIs.

## 3. OSR and Long-Running Loops

On-Stack Replacement (OSR) allows the JVM to transition an active execution—typically inside a loop—from the interpreter or a lower tier into compiled code without waiting for the method to return and be called again.

Example:

~~~java
long total = 0;
for (int i = 0; i < 1_000_000_000; i++) {
    total += transform(i);
}
~~~

If the loop becomes hot enough within a single long invocation, the JVM can compile the loop entry via OSR. Compilation logs may mark the OSR entry or associated BCI (bytecode index).

OSR explains why an invocation that starts slow can speed up mid-loop. It also means not every method compilation applies to fresh invocations starting from the top of the method.

## 4. Deoptimization and Recompilation

Compilers often rely on assumptions inferred from profiles or the class hierarchy. When an assumption no longer holds, the JVM can deoptimize compiled code, falling back to the interpreter or another tier to continue executing safely.

Examples:

- A call site previously saw only one implementation, then a new subtype appears.
- The class hierarchy changes due to class loading.
- A speculative type assumption becomes invalid.
- A previously rare branch becomes common.

Deoptimization does not automatically mean the application has a bug. It is the mechanism that preserves correctness when optimized-code assumptions change. However, repeated deoptimization and recompilation can cause CPU overhead or latency variance.

### 4.1. Distinguishing Deoptimization from Compilation Failure

- **Deoptimization:** compiled code exits optimized execution because an assumption or condition is no longer valid.
- **Compilation failure:** the compiler fails to produce code for a specific reason; the method may continue at another tier or in the interpreter.
- **Recompilation:** the JVM recompiles the method/call site using updated profiles or conditions.

Read the logs for your exact JDK to distinguish these cases; a single "made not entrant" line is not always enough to establish the full root cause.

## 5. Preparing the Lab Environment

You need:

- A JDK with HotSpot and JFR.
- `jcmd` and `java` tools from the same JDK or compatible with the target JVM.
- Java Mission Control (JMC) to inspect recordings.
- A machine or container with stable CPU/memory limits.
- A repeatable workload running long enough to observe warm-up and steady state.

Check:

~~~bash
java -version
jcmd -h
jcmd <pid> help
~~~

JFR and JMC packaging may vary by vendor and JDK. Verify available commands on the actual runtime.

### 5.1. Recording the Baseline Configuration

Before running the workload, record:

- JDK vendor, version, and build.
- OS/architecture.
- Available CPUs and container CPU quota.
- Heap min/max and collector.
- JVM flags.
- Application build and dependency versions.
- Workload inputs, concurrency, and duration.
- Host/container identity and timestamp.

If two runs differ in JDK, CPU quota, or workload, you cannot attribute the difference to a single JIT flag.

## 6. Creating an Observable Workload

To observe warm-up, the workload must repeat the same group of operations long enough. Avoid benchmarks that run once and exit before the JIT has a chance to gather profiles.

Simple workload example:

~~~java
import java.util.concurrent.ThreadLocalRandom;

public final class WarmupWorkload {
    private static volatile long sink;

    private static long transform(long value) {
        long x = value;
        x ^= (x << 13);
        x ^= (x >>> 7);
        x ^= (x << 17);
        return x * 31 + 17;
    }

    private static long runBatch(int operations) {
        long result = 0;
        ThreadLocalRandom random = ThreadLocalRandom.current();
        for (int i = 0; i < operations; i++) {
            result += transform(random.nextLong());
        }
        return result;
    }

    public static void main(String[] args) throws Exception {
        int operations = args.length > 0
                ? Integer.parseInt(args[0]) : 2_000_000;
        int batches = args.length > 1
                ? Integer.parseInt(args[1]) : 120;

        for (int batch = 1; batch <= batches; batch++) {
            long start = System.nanoTime();
            long result = runBatch(operations);
            long elapsed = System.nanoTime() - start;
            sink = result;

            double seconds = elapsed / 1_000_000_000.0;
            double opsPerSecond = operations / seconds;
            System.out.printf(
                    "batch=%d elapsed_ms=%.3f ops_per_sec=%.0f checksum=%d%n",
                    batch, elapsed / 1_000_000.0, opsPerSecond, sink);
            Thread.sleep(250);
        }
    }
}
~~~

This is an educational workload to generate repeated activity. It is not a benchmark replacement for JMH:

- `ThreadLocalRandom` and `System.out` introduce their own overhead.
- A single thread does not represent every service.
- Batch size and sleep affect profiling.
- A synthetic method may be optimized differently from real workloads.

Use it to practice observing compilation timelines. When serious microbenchmarking is needed, use JMH.

### 6.1. Compile and Run

~~~bash
javac WarmupWorkload.java
java WarmupWorkload 2000000 120
~~~

On newer JDKs, you can use source-file mode:

~~~bash
java WarmupWorkload.java 2000000 120
~~~

Keep the same binary, inputs, and parameters across trials.

## 7. Measuring Performance Across Time Intervals

A single total duration for the entire process hides the warm-up progression. Split the workload into batches or time windows and record:

- Timestamp or batch index.
- Operation count.
- Elapsed time.
- Throughput.
- p50/p95/p99 latency if the workload has requests.
- CPU utilization.
- Heap usage and GC activity.

For real services, measure per-request latency with a high enough resolution histogram; do not rely solely on averages. Averages can conceal a subset of requests suffering long pauses or queue waits.

### 7.1. Identifying the Warm-Up Interval

A common pattern:

- Early batches show lower throughput.
- Throughput rises gradually as methods are compiled and inlined.
- After some time, measurements fluctuate around a relatively stable level.

Do not apply a blanket "batches 1–10 are warm-up" rule to every workload. Determine the interval from data under matching workload conditions.

### 7.2. Warm-Up May Not Be Finished Yet

A workload can continue shifting due to:

- Changing request mix.
- Caches not yet warm.
- Late class loading.
- Ongoing compilation/deoptimization.
- Changing GC cycles or heap occupancy.
- Changing downstream dependency latency.

Call it steady state only when key metrics remain stable across a sufficiently long window under equivalent workload, with no meaningful trend.

## 8. Collecting JIT Compilation Logs

Compilation logs help observe which methods are compiled and their compilation status. How you enable them depends on the JDK.

### 8.1. HotSpot on JDK 8

Common flags:

~~~bash
java -XX:+PrintCompilation -XX:+UnlockDiagnosticVMOptions -XX:+PrintInlining WarmupWorkload
~~~

`PrintCompilation` logs compilation events; `PrintInlining` additionally prints inlining decisions when the diagnostic option is enabled. Output can be very large.

### 8.2. HotSpot on JDK 9+

Unified logging can enable JIT compilation logs:

~~~bash
java -Xlog:jit+compilation=debug WarmupWorkload
~~~

To check supported tags and levels on the exact runtime:

~~~bash
java -Xlog:help
~~~

You can add output files and decorators using unified logging syntax. Keeping debug/trace enabled for long periods can increase I/O and overhead; use short controlled recordings.

### 8.3. Reading Compilation Output

HotSpot compilation output may include:

- Compile ID.
- Tier/level.
- Method name and signature.
- Bytecode size.
- OSR marker/BCI.
- Code state such as entrant/not entrant.
- Inlining information when the corresponding log is enabled.

Exact formatting changes across JDKs. Treat a log line as evidence of a compilation event, not a direct measurement of method latency.

### 8.4. Monitoring the Code Cache

JIT-compiled code resides in the code cache. If the code cache comes under pressure, the JVM may struggle to retain or create compiled methods. Check:

~~~bash
jcmd <pid> Compiler.codecache
~~~

The command may vary by JDK. List available commands with:

~~~bash
jcmd <pid> help
~~~

Code cache usage should be interpreted alongside compilation activity and warnings. Do not increase code cache size merely because you see many compilations; look for signs of code cache fullness or segmentation pressure first.

## 9. Collecting JFR

JFR places compilation, execution samples, GC, and thread activity on a single timeline. It is a useful data source for correlating performance changes with runtime behavior.

### 9.1. Capturing a Recording While Running

~~~bash
jcmd <pid> JFR.start name=warmup settings=profile duration=5m filename=warmup.jfr
~~~

If you want step-by-step control:

~~~bash
jcmd <pid> JFR.start name=warmup settings=profile
jcmd <pid> JFR.check
jcmd <pid> JFR.dump name=warmup filename=warmup-snapshot.jfr
jcmd <pid> JFR.stop name=warmup
~~~

Check syntax with:

~~~bash
jcmd <pid> JFR.help
jcmd <pid> help JFR.start
~~~

The `profile` recording settings generally capture more detail than `default`, though event sets and thresholds depend on the JDK. Check recording metadata and lost events after opening in JMC.

### 9.2. Events to Observe

Event names and availability depend on the JDK; useful categories include:

| Category | Data to Look For |
|---|---|
| Compilation | Method compilation, compiler, duration, level if provided by event |
| Execution sampling | Stacks of running threads |
| Thread | CPU load, thread start/end, park, or state-related activity |
| GC | Collections, phases, pauses, and heap summaries |
| Allocation | Allocation samples/events, class, and stack |
| Class loading | Class load/unload and duration |
| Deoptimization | Method/trigger if the runtime records corresponding events |
| Code cache | Usage/statistics if matching events or VM metrics exist |

The absence of an event in a recording does not prove that activity did not happen. The event may be disabled, thresholded, unsupported, or omitted from the profile preset.

## 10. Reading JFR by Timeline in JMC

Open `warmup.jfr` in Java Mission Control:

1. Verify JDK vendor/version and recording duration.
2. Check recording settings and lost events.
3. Open the overview to inspect CPU, heap, GC, and thread activity.
4. Select a range spanning startup through warm-up to the steady-state candidate.
5. Open the compiler/compilation view to examine compilations over time.
6. Correlate execution samples and GC events within the same range.
7. Narrow the range around any throughput/latency transition or spike.

### 10.1. Signs of Warm-Up

A timeline may show:

- Compilation events concentrated in the initial phase.
- Early execution samples containing more interpreter/C1 or unoptimized methods.
- After compilation, throughput rising and CPU per operation dropping.
- Compilation activity tapering off as the workload stabilizes.

Not every recording displays interpreter execution samples directly. You may need to combine compilation logs and profile data.

### 10.2. Signs of Compilation Spikes

Compilation consumes CPU on compiler threads. If a compilation burst coincides with increased request latency, inspect:

- Compiler thread CPU.
- Compilation duration and number of methods.
- Application CPU/throughput in the same range.
- GC and CPU throttling.
- Startup class loading and cache warm-up.

Compilation activity alone does not prove it caused latency. Short compilation events may have negligible impact on requests; assess CPU contention and measurable effect.

### 10.3. Signs of Deoptimization

If recordings or logs show deoptimization or methods marked not entrant:

- Identify the method and call site.
- Check the timing of class loading or profile changes.
- See whether the method is recompiled.
- Compare execution samples before and after.
- Check latency and CPU in the same window.

A single deoptimization can be completely normal. Treat it as an issue only when it repeats, causes compilation churn, or coincides with a measurable regression.

## 11. Distinguishing JIT Warm-Up from GC and Class Loading

This is a core part of the capstone. Many activities occur concurrently right after startup.

### 11.1. Comparing the Signals

| Observation | JIT Warm-Up | GC Pressure | Class Loading |
|---|---|---|---|
| Throughput | May climb gradually | May drop/spike around pauses | May start low or dip during load bursts |
| CPU | Compiler and app thread CPU shift | GC worker/concurrent GC CPU rises | Class loader/verification/init may consume CPU |
| JFR | Compilation events, execution samples | GC events, allocation | Class load/unload events |
| Heap | Does not necessarily grow due to compilation | Occupancy/after-GC changes | Metaspace/class metadata may grow |
| Recurrence | Driven by method hotness/profiles | Driven by allocation/live set and GC cycles | Driven by startup, plugins, or lazy loading |

### 11.2. GC Pauses and Latency

If a latency spike overlaps a GC pause:

1. Identify which requests overlapped the pause.
2. Check pause duration and GC phase.
3. Check the allocation rate before the pause.
4. Check after-GC heap and live set.
5. Compare against compilation activity in the same range.

GC can explain latency even while throughput was climbing due to JIT. Do not force a single cause when multiple factors contribute.

### 11.3. Class Loading and Initialization

Frameworks may load classes lazily on the first request. This produces a latency spike only on one endpoint or code path. Correlate class loading events and stacks with request traces.

If class loading continues during steady state, investigate dynamic proxies, generated classes, plugin reloads, or classloader lifecycles.

### 11.4. Cache and Connection Warm-Up

Cache misses, DNS lookups, TLS handshakes, database connection creation, and JIT can all happen simultaneously on the first request. Record separate metrics for cache hits, pool waits, downstream latency, and JVM compilation to avoid misattribution.

## 12. Measuring Steady State in a Controlled Way

To compare two runs, hold constant:

- JDK vendor/version/build.
- JVM flags and heap.
- CPU/memory quotas.
- Machine type and background load.
- Application build and dependencies.
- Input dataset and request mix.
- Concurrency and offered load.
- Recording/logging settings.

### 12.1. Multiple Process Forks

A long-running process may accumulate profiles and state different from a fresh process. Benchmarks should use multiple independent forks/processes to assess run-to-run variance.

### 12.2. Warm-Up and Measurement Phases

Clearly separate:

- Startup phase.
- Warm-up phase.
- Measurement phase.
- Cooldown/cleanup if needed.

Do not fold warm-up batches into steady-state measurements when the goal is measuring steady performance. Conversely, if the goal is startup performance, measure startup/warm-up as its own separate result.

### 12.3. JMH for Microbenchmarks

When the question is the performance of a method or small code snippet, use JMH instead of writing your own timing loop. JMH provides:

- Warm-up iterations.
- Measurement iterations.
- Independent forks.
- State setup and teardown.
- Blackhole to prevent dead-code elimination.
- Configurable modes and statistical output.

Skeleton example:

~~~java
import org.openjdk.jmh.annotations.*;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5, time = 2)
@Measurement(iterations = 5, time = 2)
@Fork(3)
public class TransformBenchmark {
    private long input;

    @Setup
    public void setup() {
        input = System.nanoTime();
    }

    @Benchmark
    public long transform() {
        long x = input++;
        x ^= (x << 13);
        x ^= (x >>> 7);
        x ^= (x << 17);
        return x * 31 + 17;
    }
}
~~~

This skeleton must be integrated into a project with JMH dependencies and annotation processors. For benchmarks with side effects or unconsumed return values, use `Blackhole` or proper JMH benchmark design per JMH guidelines.

JMH does not replace profiling a production service. It measures an isolated code path under benchmark conditions; a real service involves thread contention, request mixes, I/O, GC, and scheduling.

## 13. A Complete Capstone Scenario

Suppose a service processes the same request type continuously. During the first few minutes, p99 drops noticeably and throughput rises. Later there is a latency spike, followed by performance stabilizing lower than expected.

### Step 1: Write Initial Hypotheses

For example:

- H1: JIT warm-up increases throughput after startup.
- H2: A compilation burst causes CPU contention and a latency spike.
- H3: A GC pause due to rising allocation causes the spike.
- H4: Class loading/cache/connection warm-up explains the early improvement.
- H5: After warm-up, the request mix or downstream load changed.

Do not pick H1 simply because the behavior happened after startup. Gather evidence to distinguish among the hypotheses.

### Step 2: Define the Workload

Record:

- Request rate and concurrency.
- Payload size and distribution.
- Cache hit/miss ratio.
- Downstream dependencies.
- Thread pool and connection pool sizes.
- Batch size and duration.

### Step 3: Enable Telemetry

Launch the service with appropriate GC unified logging:

~~~bash
java \
  -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags \
  -jar service.jar
~~~

Capture JFR spanning startup and the workload:

~~~bash
jcmd <pid> JFR.start name=capstone settings=profile duration=10m filename=capstone.jfr
~~~

Capture JIT compilation logs in a separate run if finer detail is needed. Enabling multiple diagnostic logs simultaneously can alter overhead; record the exact configuration.

### Step 4: Measure Service Metrics

Per 1–5 second time window or appropriate granularity:

- Throughput/request rate.
- p50/p95/p99 latency.
- Error/timeout rate.
- Process/container CPU.
- Heap used/after-GC.
- GC pause count/duration.
- Thread pool queue/active count.
- Connection pool wait.
- Cache hit/miss.

Use proper histograms and synchronize timestamps across metrics, logs, and JFR.

### Step 5: Identify the Warm-Up Interval

Plot throughput and p99 over time. Look for the window where:

- Throughput shows an upward trend.
- Compilation events are dense.
- Class loading/cache initialization tapers off.
- Metrics then fluctuate around a stable baseline.

State explicit steady-state criteria—for example, throughput and p99 no longer showing a significant upward/downward trend over multiple consecutive windows under steady offered load. Do not apply a universal threshold across all systems.

### Step 6: Analyze JIT

In JMC and compilation logs:

- Identify heavily compiled methods.
- Check tiers/levels and OSR if present.
- Look for long compilation durations.
- Inspect inlining decisions if needed.
- Look for not-entrant/deoptimization and recompilation events.
- Compare execution samples before and after compilation.

If compilation occurred at startup while the latency spike happened much later, more evidence is needed before linking the two events.

### Step 7: Analyze GC / Class Loading

- Overlay GC pauses onto the p99 timeline.
- Inspect after-GC heap and allocation rate.
- Check class loading/unloading in the range.
- Check cache hit rate and connection pool wait.
- Separate CPU across application, compiler, and GC threads.

### Step 8: Write a Scoped Conclusion

A strong conclusion looks like:

"During the first 90 seconds, throughput increased as hot methods were compiled from lower tiers to C2. During the latency spike window, no matching GC pause occurred; JFR shows compiler thread CPU rising in that same window. The data suggests compilation CPU contention was a contributing factor, though controlled runs with matching workload and logging are needed to confirm the effect size."

This conclusion states the evidence, timestamps, and limitations. Avoid claiming causation when you only have correlation.

## 14. Sample Observation Table

The table below uses simulated data to practice reading a timeline, not measurements from a real JVM.

| Time Since Startup | Throughput (req/s) | p99 (ms) | JIT/GC Observation |
|---:|---:|---:|---|
| 0–30 s | 1,200 | 180 | Heavy class loading, compilation begins |
| 30–60 s | 2,100 | 120 | Many C1/C2 compilations, caches warming |
| 60–90 s | 2,600 | 95 | Compilation activity decreases |
| 90–120 s | 2,550 | 100 | Candidate steady state |
| 120–150 s | 1,900 | 420 | Both GC pauses and compiler CPU rise |
| 150–180 s | 2,500 | 105 | Metrics recover |

From this table alone, you cannot conclude JIT caused the spike at 120–150 seconds because GC also increased. Check durations/overlap, request traces, compiler thread CPU, and GC phases.

## 15. Comparing JIT Configurations

You can design a comparison experiment:

- Baseline with default tiered compilation.
- A diagnostic configuration with compilation logs.
- A run with altered tiered compilation purely to understand behavior in a test environment.

Examples of flags commonly used in experiments:

~~~bash
-XX:+TieredCompilation
-XX:-TieredCompilation
-Xint
~~~

- `-XX:+TieredCompilation`: enables tiered compilation when supported by the runtime.
- `-XX:-TieredCompilation`: disables tiered compilation; remaining behavior depends on the compiler and runtime.
- `-Xint`: runs interpreter-only on HotSpot, typically yielding substantially lower performance.

Do not use `-Xint` or disable tiered compilation as a default production tuning. They are useful as controls to understand JIT's contribution, but they alter the execution model and throughput.

### 15.1. One Variable at a Time Principle

If you change heap, GC, compiler flags, CPU quota, and application code simultaneously, you cannot tell which change caused the outcome. Change one factor per experiment while keeping workload and environment equivalent.

### 15.2. Multiple Forks and Variance

Run multiple independent processes per configuration. Compare medians and distributions across forks; document outliers and any exclusion criteria. Do not cherry-pick a single best run as representative.

## 16. Signals Warranting Deep Investigation

| Signal | Follow-Up Question |
|---|---|
| Compilation keeps climbing in steady state | Is the workload/method set changing? Is there dynamic class generation? |
| A method repeatedly compiles/deoptimizes | Are profile assumptions shifting? Is the class hierarchy/call-site changing? |
| Code cache nears full | Are there many generated methods or instrumentation? |
| Compiler thread CPU spikes suddenly | Startup burst, profile churn, or recompilation? |
| Throughput drops after warm-up | Did request mix, GC, CPU throttling, or downstream change? |
| p99 rises while average stays stable | Are there pauses, queueing, or an outlier subset? |
| Continuous class loading | Proxy generation, plugin reload, or classloader leak? |
| Both GC and JIT CPU rise together | Is there CPU contention among application, compiler, and GC workers? |

### 16.1. Code Cache

If the code cache approaches capacity, compilation can be affected. Inspect VM flags, compiler/code cache output, and JFR/GC timelines. Do not increase `ReservedCodeCacheSize` before establishing that code cache is the bottleneck; agent instrumentation can increase compiled method count, though it is not the only cause.

### 16.2. Deoptimization Churn

If the same method is repeatedly deoptimized and recompiled:

- Inspect the method and call site.
- Check how the profile/type distribution is changing.
- Identify class loading or plugin activity.
- Inspect inlining and uncommon trap info if available.
- Measure compiler CPU and application latency.

A few deoptimizations after new class loading can be normal. Treat it as churn only when frequency and cost are significant.

## 17. Mistakes When Measuring Warm-Up

- Measuring a single process and treating the result as universal.
- Failing to separate startup latency from steady-state latency.
- Changing inputs or request mix during warm-up.
- Using averages instead of latency distributions.
- Timing very short operations with `System.currentTimeMillis()`.
- Failing to consume results and letting the compiler eliminate unobserved code.
- Adding logging overhead to one configuration without a baseline.
- Comparing two runs with different CPU quotas or background load.
- Stopping the workload before profiles and compilation stabilize.
- Attributing every latency spike to JIT or GC without checking downstream.
- Using a single microbenchmark to represent an entire service.

## 18. Capstone Result Report Template

When completing the practice, record a report following this template:

### Context

- Application/build:
- JDK vendor/version/build:
- OS/container/CPU quota:
- JVM flags:
- Collector and heap:
- Workload/input/concurrency:
- Recording settings:

### Observations Over Time

| Interval | Throughput | p95/p99 | CPU | GC | Compilation/class loading |
|---|---|---|---|---|---|
| Startup | | | | | |
| Warm-up | | | | | |
| Steady-state candidate | | | | | |
| Regression/spike | | | | | |
| Recovery | | | | | |

### Evidence

- Notable compiled methods/tiers:
- OSR or deoptimization:
- Execution sample hot paths:
- GC events/pauses:
- Class loading:
- Cache/downstream/thread pool:
- Code cache:

### Conclusion

- Estimated warm-up interval:
- Steady-state criteria:
- Factors explaining improvement:
- Factors explaining regression:
- Missing evidence:
- Next experiment:

Do not fill in guesses as numbers. If a recording lacks a needed event, state "not present in recording" and propose follow-up recording/settings.

## 19. Practice Checklist

- [ ] Recorded JDK vendor/version and JVM flags.
- [ ] Defined CPU/memory quotas and workload.
- [ ] Ran the repeated workload long enough.
- [ ] Recorded throughput and latency per time window.
- [ ] Captured JFR covering startup, warm-up, and steady-state candidate.
- [ ] Checked recording metadata and lost events.
- [ ] Collected compilation logs if needed.
- [ ] Identified compiled methods/tiers and OSR if present.
- [ ] Checked for deoptimization/recompilation.
- [ ] Correlated GC and class loading.
- [ ] Inspected CPU across compiler, GC, and application threads.
- [ ] Checked cache/downstream metrics.
- [ ] Distinguished correlation from causation.
- [ ] Ran multiple forks or equivalent repetitions.
- [ ] Recorded conclusions with limitations and next verification steps.

## 20. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| The JVM always runs the interpreter until a method finishes before JIT compiling | OSR can transition an active loop into compiled code |
| Every method gets compiled to C2 | Only methods/call sites hot enough under policy are compiled at suitable tiers |
| C1 is always slow and C2 is always fast in every case | C1 has lower compilation cost; C2 optimizes deeper at higher compile cost |
| A compilation event means the method is immediately faster | Check tier, code paths, execution samples, and post-compile metrics |
| Deoptimization is a JVM bug | It is a valid mechanism when assumptions no longer hold |
| A single deoptimization proves a performance regression | Check frequency, cost, and metric correlation |
| Warm-up ends after a fixed number of seconds | It depends on workload, code paths, JDK, and environment |
| Rising throughput proves JIT is the cause | Caches, connections, class loading, and system load also change |
| No compilation log means no JIT | Logging may be disabled or lack the selected event/tag |
| JFR profile records every method invocation | Execution samples are sampled; event coverage depends on settings |
| A single GC pause explains every latency spike | Requests may wait on downstream or queue before/after pauses |
| `-Xint` is a safe production setting to stabilize latency | It disables JIT and typically reduces throughput sharply |
| One benchmark run is reliable enough | Multiple forks, stable workload, and distribution analysis are required |
| Microbenchmarks represent real services | Services involve I/O, concurrency, caches, queues, and dependencies |

## Takeaways

JVM performance changes over time because multiple activities happen concurrently: class loading, initialization, interpreter profiling, C1/C2 compilation, OSR, deoptimization, GC, caching, and connection warm-up. The JIT uses profiles to generate code tailored to the workload; deoptimization lets the JVM exit compiled code when assumptions break.

To observe warm-up, measure throughput and latency per time window, capture JFR from startup through the steady-state candidate, and use compilation logs when you need method/tier/OSR details. Place compilation, execution samples, GC, class loading, and thread activity on the same timeline. Identify steady state from stable metrics under an equivalent workload rather than a fixed duration.

When explaining performance shifts, separate JIT from GC, class loading, caches, I/O, queueing, and CPU throttling. Use multiple forks, vary one parameter at a time, hold workload/environment constant, and state recording limitations. JFR and compilation logs provide evidence; controlled benchmarks and application metrics validate real-world impact.
