# Checking Error, Variance, and Observation Tool Overhead

## Objectives

After this lesson, you can:

- Distinguish measurement error, random variation, and real performance changes.
- Design repeatable measurements when comparing two JDK versions or two implementations.
- Use JMH for microbenchmarks and avoid common mistakes when timing manually in code.
- Read JFR metrics according to the statistical nature of sampling and duration events.
- Choose the right JFR configuration between continuous recordings and profiling recordings.
- Estimate overhead caused by profilers, instrumentation, heap statistics, and diagnostic commands.
- Use JFR improvements available in JDK 26 within their proper scope and distinguish stable features from experimental ones.
- Draw conclusions from reliable data without attributing every minor fluctuation to an optimization.

## 1. Why Can a Benchmark Result Be Skewed?

A single performance measurement does not always accurately reflect a program's cost. Results can vary due to many factors unrelated to the code change under test:

- The JVM has not finished warm-up or the JIT compiler is still compiling methods.
- Garbage collection occurs during one run but not another.
- CPU changes frequency, hits thermal throttling, or shares time with other processes.
- A container is CPU-throttled or receives uneven scheduling from the host.
- Input data, cache state, connection pools, or background loads differ.
- Observation tools add CPU, allocation, locks, or I/O.
- The benchmark is optimized away because its result is unused.
- Measuring only once or too briefly lets random variation dominate results.

For example, two runs yield:

| Run | Average Processing Time |
|---|---:|
| A | 10.1 ms |
| B | 9.8 ms |

A 0.3 ms difference is insufficient to conclude B is faster. If the workload's natural variance is ±0.5 ms, the difference may simply be measurement noise.

When measuring performance, answer three separate questions:

1. Is the measurement accurate under identical conditions?
2. Are results stable across multiple runs?
3. Did measurement tools alter the workload?

## 2. Distinguish Systematic Error from Random Variation

Two categories of issues must be identified.

**Systematic error** shifts results consistently in one direction. For example:

- Measuring duration with wall-clock time while the system clock is adjusted.
- Measuring only the new version on a faster machine than the old version.
- Benchmark uses fixed data, letting JIT constant-fold or specialize for one case.
- Load generator lacks capacity, making measured throughput lower than true server capacity.
- Profiler is enabled on one side but disabled on the other.

**Random variation** causes results to fluctuate between runs. For example:

- The scheduler allocates CPU differently.
- A GC cycle falls inside one iteration.
- Network latency varies.
- Other threads contend for CPU or locks.
- CPU caches, filesystem page caches, or connection states differ.

Systematic error does not disappear by running a benchmark many times. If you always use two different machine configurations, increasing run counts will not make the comparison fair.

Random variation can be estimated using multiple independent runs. Report the distribution and uncertainty rather than picking only the best-looking number.

## 3. Choose the Right Quantities to Measure

No single metric describes all aspects of performance.

| Quantity | Answers the Question | Common Units |
|---|---|---|
| Latency | How long does one request take? | ms, µs |
| Throughput | How many requests does the system handle in an interval? | requests/s, operations/s |
| CPU time | How much CPU time did a thread/process consume? | ms, s |
| Allocation rate | How much memory does the application allocate per second? | MB/s |
| GC pause | How long is the application stopped due to GC? | ms |
| GC CPU time | How much CPU does GC consume? | ms, s |
| Memory footprint | How much process/heap/native memory is used? | MB, GB |
| Queue depth | How much work is waiting to be processed? | item count |

Latency and throughput cannot substitute for each other. When a system reaches saturation, throughput may plateau while latency rises steeply due to queueing.

CPU time also differs from wall-clock time. A request taking 100 ms while consuming 5 ms of CPU may spend most of its time waiting on I/O or locks. Conversely, a task executing in parallel across multiple cores has total CPU time greater than elapsed time.

Choose metrics by goal:

- Optimizing an API: measure p50, p95, p99 latency alongside throughput and error rate.
- Optimizing batch jobs: measure completion time, records/s, CPU, and allocation.
- Optimizing GC: measure pause distribution, GC CPU, allocation rate, and live set.
- Optimizing CPU: measure process/thread CPU, sampling profile, and runtime.
- Optimizing startup: measure startup-to-ready and warm-up time to target throughput threshold.

## 4. Design Controlled Comparisons

When comparing two JDK versions, two algorithms, or two configurations, keep everything outside the test scope constant:

- Same commit or application artifact.
- Same dependencies and input data.
- Same CPU model, core count, RAM, and operating system.
- Same CPU quota, memory limit, and container runtime.
- Same heap size, GC, JVM flags, and agents, except for the variable being tested.
- Same database, cache, message broker, and dependent service versions.
- Same load level, request distribution, concurrency, and duration.
- Same load generator version and data generation method.

If the goal is testing JDK 26's impact, do not simultaneously change GC, heap, frameworks, and libraries. When multiple variables change together, you cannot isolate which factor produced a difference.

Record metadata for every measurement run:

- JDK vendor, version, build, and JVM arguments.
- OS/kernel, CPU model, core count, and container quota.
- Commit, artifact hash, and dependency lock.
- GC, min/max heap, and runtime options.
- Dataset, request mix, concurrency, and run timestamp.
- Profiler state, JFR template, and diagnostic flags.

If the load generator runs on the same machine as the server, generator CPU can compete with the application. For realistic load tests, prefer placing the load generator on a separate machine or verifying the generator has ample spare CPU.

## 5. Warm-Up and JIT Affect Results

HotSpot is a dynamically optimizing JVM. Code may execute in the interpreter first, then be compiled by JIT once methods become hot enough. Performance during early invocations does not necessarily represent steady state.

A short benchmark can mix together:

- Class loading and linking.
- Static state initialization.
- JIT compilation.
- Deoptimization.
- Cold caches.
- Uninitialized database connections or connection pools.
- GC and allocations during initialization.

Separate two goals:

**Startup benchmark:** measure from launch until readiness or completion of the first task. Do not exclude startup if that is the quantity you are optimizing.

**Steady-state benchmark:** warm up first, then measure once code and system reach a stable state. Do not mix startup time into this measurement.

Do not choose warm-up using only a fixed number. Observe throughput/latency across each iteration; if numbers are still trending noticeably upward or downward, the benchmark may not have stabilized yet.

## 6. Use JMH Instead of Hand-Rolled nanoTime Loops

JMH is a benchmark harness for the JVM. It handles issues such as warm-up, measurement iterations, forks, result consumption, and timing synchronization.

A minimal microbenchmark:

~~~java
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.*;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 10, time = 1)
@Fork(3)
@State(Scope.Thread)
public class SumBenchmark {
    @Param({"100", "1000"})
    int size;

    int[] values;

    @Setup(Level.Trial)
    public void setup() {
        values = new int[size];
        for (int i = 0; i < values.length; i++) {
            values[i] = i + 1;
        }
    }

    @Benchmark
    public long sum() {
        long result = 0;
        for (int value : values) {
            result += value;
        }
        return result;
    }
}
~~~

In the example:

- Warm-up has 5 iterations of 1 second each.
- Measurement has 10 iterations of 1 second each.
- Fork runs the benchmark in 3 independent JVM processes.
- `@Param` tests multiple data sizes.
- The result is returned so the harness consumes it, avoiding dead-code elimination.

When benchmarking multiple algorithms, keep identical inputs and conditions. Do not generate random data inside every invocation if the goal is timing the data-processing algorithm; build data in `@Setup` and benchmark preparation cost separately if that is also part of the real workload.

Run benchmarks using the JMH runner or a properly configured build profile. Do not run a benchmark method directly from an IDE and treat a single invocation's timing as a conclusion.

### Common Microbenchmark Pitfalls

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Wrapping one call in `System.nanoTime()` | Timer, JIT, and scheduler costs can exceed the operation | Use JMH |
| Result goes unused | JIT may eliminate the computation | Return the result or use `Blackhole` |
| Constant inputs | JIT may constant-fold or specialize for fixed data | Use state and `@Param` |
| Running only one fork | Results depend on one JVM/process layout | Use multiple forks |
| Skipping warm-up | Mixes interpreter and JIT compilation | Configure separate warm-up |
| Putting setup inside benchmark method | Measures data creation instead of target logic | Use `@Setup` or benchmark setup separately |
| Running multiple benchmarks simultaneously | Benchmarks contend for CPU and memory | Run sequentially and control background load |
| Reporting only the best score | Hides variance and outliers | Inspect all iterations and distribution |

## 7. Reading Variance and Reliability

A benchmark report should include more than a single average.

For example:

| Run | Average Latency |
|---|---:|
| 1 | 10.2 ms |
| 2 | 10.0 ms |
| 3 | 10.1 ms |
| 4 | 10.4 ms |
| 5 | 9.9 ms |

Report median, mean, standard deviation, min/max, and confidence intervals depending on the tool. Median is less skewed by a single outlier than mean, though it does not replace investigating why the outlier occurred.

Key principles:

- Use multiple independent forks and iterations.
- Inspect the distribution across iterations, not just aggregate values.
- Compare the difference against background variance.
- If two confidence intervals overlap heavily, there is no strong evidence of a real difference.
- Never discard an outlier merely because it makes results look bad; exclude only with a documented external cause and pre-defined exclusion rules.
- Repeat measurements at another time if the environment has fluctuating background load.
- When testing service latency, report p50/p95/p99 instead of only the mean.

Example throughput improvement formula:

~~~text
Improvement (%) =
    ((Throughput_new - Throughput_base) / Throughput_base) * 100
~~~

Example latency change formula:

~~~text
LatencyChange (%) =
    ((Latency_new - Latency_base) / Latency_base) * 100
~~~

If throughput rises 1% while natural variance is 3%, you cannot yet conclude an improvement. If p99 latency rises even as mean drops, the change may worsen the experience for slower requests.

## 8. Observer Effect: Observation Tools Also Consume Resources

Profilers, tracing agents, logging, and diagnostic commands run in the same environment as the application. They can consume CPU, memory, I/O, add allocations, or induce pauses.

Overhead can come from:

- Sampling stack traces.
- Collecting events and writing buffers.
- Serializing events to files.
- Bytecode instrumentation when methods are invoked.
- Capturing allocation stack traces.
- Computing heap statistics.
- Generating heap dumps or class histograms.
- Writing debug/trace-level logs.
- Sending metrics over the network or exporting data too frequently.

A tool can help locate a bottleneck while changing that bottleneck's severity. For instance, method timing instrumentation can inflate the cost of short methods called millions of times. If instrumentation is enabled on only one benchmark version, those results cannot be directly compared to an uninstrumented baseline.

### Estimating Overhead

Measure the same workload under two configurations:

- Baseline: no extra observation tools enabled.
- Observed: observation configuration under evaluation enabled.

For elapsed time:

~~~text
Overhead (%) =
    ((T_observed - T_baseline) / T_baseline) * 100
~~~

For throughput:

~~~text
ThroughputLoss (%) =
    ((Q_baseline - Q_observed) / Q_baseline) * 100
~~~

For example, baseline handles 10,000 requests/s and drops to 9,800 requests/s with the profiler enabled:

~~~text
ThroughputLoss = ((10000 - 9800) / 10000) * 100 = 2%
~~~
This is the observed overhead for the tested workload and environment. Do not treat overhead as a constant you can subtract from any measurement; tool cost depends on event frequency, thread count, stack depth, I/O, and application behavior.

## 9. Choosing the Right JFR Recording Template

JDK 26 ships common JFR configurations in `JDK_HOME/lib/jfr`:

| Template | Goal | Relative Cost |
|---|---|---|
| `default.jfc` | Continuous recording and long-term monitoring | Low |
| `profile.jfc` | Bottleneck investigation with more events | Higher; best used for short intervals |

According to Oracle JDK 26 documentation:

- Continuous recordings with default settings typically produce no measurable performance impact.
- Time-fixed profiling recordings using default settings have under 2% overhead for most applications.
- These figures are not guarantees for every workload; re-measure on your actual application.
- Heap Statistics is disabled by default because it can incur significant overhead.

Heap Statistics triggers an old garbage collection at the start and end of the recording. Those two extra GCs can create pauses not belonging to the workload's natural behavior. When measuring latency or GC pauses, do not enable Heap Statistics unless investigating live set/memory leaks and accepting that impact.

Continuous recordings with the `default` template do not collect heap statistics or full allocation profiling. When that data is needed, take a short profiling recording and clearly distinguish those runs from baseline runs.

## 10. Starting, Checking, and Reading JFR with jcmd

You can start a recording on a running JVM:

~~~bash
jcmd -l
jcmd <pid> JFR.start name=continuous settings=default
jcmd <pid> JFR.check
jcmd <pid> JFR.dump name=continuous filename=continuous.jfr
~~~

For a short profiling recording:

~~~bash
jcmd <pid> JFR.start name=profile settings=profile duration=60s filename=profile.jfr
~~~

Once you have the file:

~~~bash
jfr summary profile.jfr
jfr print --categories GC profile.jfr
jfr print --events jdk.CPULoad,jdk.ThreadCPULoad profile.jfr
~~~

JFR recordings contain timestamped events. Use JDK Mission Control (JMC) to view Code, Memory, GC, Threads, and I/O; use the `jfr` command to filter or export events for automated analysis.

JMC is not part of a standard JDK installation and must be installed separately. JFR is built into the JDK and can be controlled via `jcmd` or APIs.

### Do Not Mistake Missing Events for No Bottleneck

Many Java Application duration events have a default 20 ms threshold. If a lock or I/O operation lasts only 1 ms, no event may be recorded. Seeing no events in a recording does not prove the application has no short waits.

You can lower thresholds for events under investigation, though event volume and recording cost may increase. Lower thresholds only for a targeted group of events over a duration short enough to answer a specific question.

## 11. JFR Sampling Is Statistical Data, Not Per-Instruction Tracing

Method sampling periodically observes the stack of threads executing code. Methods with many samples typically consume more CPU, yet sample counts are neither exact invocation counts nor exact method execution times.

Understand the limitations:

- Threads waiting on I/O, sleeping, or waiting on locks generally do not appear in execution samples because they are not running code.
- Low sample counts make estimates unstable.
- Sampling intervals and stack walking affect visibility into short methods.
- A method can be missed between two sampling ticks.
- Results show CPU trends, not end-to-end latency directly.

To investigate thread stalls, check duration events such as socket/file I/O, monitor waits, thread parks, or sleeps. To investigate CPU-bound code, check execution samples, CPU load, and thread CPU load. Do not use one hot-methods chart to explain overall request latency.

## 12. JFR Improvements Available in JDK 26

JDK 26 includes JFR improvements introduced in recent JDK releases. Distinguish the release where a feature first appeared from its current status:

| Improvement | First Release | Meaning and Status in JDK 26 |
|---|---:|---|
| JEP 509 – JFR CPU-Time Profiling | JDK 25 | More accurate CPU-time profiling on Linux; remains experimental |
| JEP 518 – JFR Cooperative Sampling | JDK 25 | Improves stack sampling stability, walks stacks only at safepoints, and reduces safepoint bias |
| JEP 520 – JFR Method Timing & Tracing | JDK 25 | Uses bytecode instrumentation to time and trace method invocations |
| JFR default/profile templates | Earlier JDKs | Remains the standard way to configure recordings in JDK 26 |

JEP 509 is an experimental feature, not a Java preview feature. Use it only for testing on supported Linux platforms; do not treat its output as a portable metric across all OSes or JVM vendors.

JEP 518 improves JFR's sampling mechanism. It does not turn sampling into full instruction tracing and does not eliminate statistical error.

JEP 520 adds method timing and tracing via bytecode instrumentation. This is useful when specific invocation timings or call traces for a group of methods are needed, though it can create high overhead if instrumented too broadly.

These JFR improvements do not require `--enable-preview`. When using experimental features, read the target JDK documentation and confirm status on the exact vendor/build.

## 13. Using Method Timing and Method Trace Selectively

JFR Method Timing and Method Trace enable tracking method invocations via bytecode instrumentation. JDK 26 supports `jdk.MethodTiming` and `jdk.MethodTrace` events; you can filter by class, method, or annotation.

Example creating a configuration tracking only one method:

~~~bash
jfr configure --input profile.jfc --output methods.jfc jdk.MethodTiming#enabled=true jdk.MethodTiming#filter=com.example.OrderService::calculate
~~~

Then run a short recording:

~~~bash
jcmd <pid> JFR.start name=method-timing settings=methods.jfc duration=30s filename=method-timing.jfr
jfr print --events jdk.MethodTiming method-timing.jfr
~~~

Filter syntax supports classes, class-methods, method names, or annotations. Multiple targets can be separated by semicolons.

Do not enable method timing for entire large packages in production before evaluating overhead. Start with a suspected method, endpoint group, or specific annotation; widen scope only if data is insufficient.

Method Timing/Trace answers different questions than sampling:

- Sampling: which methods take the largest share of CPU across samples?
- Method Timing: how long do instrumented invocations take?
- Method Trace: which methods are called and in what sequence within the instrumented scope?

A method with tiny per-call duration that is invoked millions of times can create substantial instrumentation overhead. Measure profiler cost with an A/B test before using results for performance comparisons.

## 14. JFR CPU-Time Profiling and Experimental Limits

JEP 509 improves CPU-time profiling collection on Linux. Oracle JDK 26 explicitly marks this feature as experimental.

Points to remember:

- Applies only on supported platforms; do not generalize to Windows or macOS.
- Experimental features may change between releases.
- Do not treat experimental data as a portable API contract or SLA.
- Cross-check results with OS CPU metrics and other JFR events.
- Record JDK build, kernel, CPU, and profiler configuration in reports.

CPU-time profiling differs from wall-clock profiling. A thread may take substantial wall-clock time waiting on I/O while consuming little CPU. When finding bottlenecks, clarify whether you are optimizing CPU time or user wait time.

## 15. Diagnostic Commands That Can Skew Measurements

`jcmd` documents the impact level of many commands. Not every command is safe to run repeatedly during latency benchmarks.

| Command | Impact Level Described in JDK 26 Docs | Notes |
|---|---|---|
| `JFR.start` | Low | Choose appropriate template and events |
| `JFR.dump` | Low | Writing files can create I/O |
| `JFR.check` | Low | Checks recording status |
| `Thread.print` | Medium | Depends on thread count |
| `GC.heap_info` | Medium | Reads heap information |
| `GC.class_histogram` | High | Depends on heap size and contents |
| `GC.heap_dump` | High | Can require a full GC unless appropriate options are used |
| `path-to-gc-roots` on JFR dump | Can be time-consuming and cause brief pauses | Enable only when investigating memory leaks |
| `Compiler.memory` | Medium | Pause depends on compiled method count |

When measuring p99 latency, avoid invoking heap dumps, class histograms, or `path-to-gc-roots` during the measurement window unless that operation itself is under investigation. Capturing a heap dump can significantly alter runtime behavior.

JDK 26 documentation recommends `jcmd` over legacy utilities like `jstack`, `jinfo`, and `jmap` in many diagnostic scenarios. This is a preferred direction for diagnostic commands, not a statement that all legacy utilities have disappeared or stopped working everywhere.

## 16. Recording Custom JFR Events Without Unnecessary Cost

Applications can define custom JFR events to measure a business phase:

~~~java
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

@Name("com.example.OrderCalculation")
@Label("Order Calculation")
class OrderCalculationEvent extends Event {
    @Label("Order Type")
    String orderType;

    @Label("Item Count")
    int itemCount;
}
~~~

Using the event in code:

~~~java
OrderCalculationEvent event = new OrderCalculationEvent();

if (event.isEnabled()) {
    event.begin();
    try {
        calculateOrder();
    } finally {
        event.end();

        if (event.shouldCommit()) {
            event.orderType = "standard";
            event.itemCount = 12;
            event.commit();
        }
    }
}
~~~

`isEnabled()` avoids creating and populating payloads when no active recording cares about the event. `shouldCommit()` checks whether the event will actually be recorded per active recording settings and thresholds; if false, expensive payload collection can be skipped.

Custom events should include useful metadata such as operation name, size, or result category. Never record passwords, tokens, PII, sensitive payloads, or customer-identifying data in recordings.

Do not emit events inside tight loops if frequency is excessive. Aggregate statistics in batches, sample at the application layer, or raise thresholds to lower cost.

## 17. Measuring the Cost of Observation Tools Themselves

Before using profiler output as evidence, run a dedicated overhead measurement:

1. Select a fixed workload and dataset.
2. Run a baseline without extra profilers.
3. Run the same workload with JFR `default`.
4. Run the same workload with JFR `profile`.
5. If method tracing is needed, run a separate pass with a narrow filter.
6. Compare throughput, p50/p95/p99, CPU, allocation, GC pauses, and recording size.
7. Repeat enough times to determine variance.
8. Record which configuration was used when collecting investigative data.

Do not simultaneously enable JFR `profile`, heap statistics, package-wide method tracing, debug logging, and heap histograms and then conclude the app is slow for a single specific reason. When multiple tools run together, their costs compound and become hard to separate.

## 18. Escalating Diagnostics from Light to Deep

Follow a progression of increasing observation depth:

~~~text
1. Confirm symptoms with application metrics
                |
                v
2. Check CPU, memory, GC, and container metrics
                |
                v
3. Collect a JFR default/continuous recording
                |
                v
4. Classify bottleneck: CPU, I/O, locks, GC, allocation
                |
                v
5. Take a short JFR profile with targeted events
                |
                v
6. Instrument only suspected methods with MethodTiming/Trace
                |
                v
7. Run controlled JMH benchmarks or load tests
                |
                v
8. Measure tool overhead and re-verify against baseline
~~~

Start with application metrics to learn what users are experiencing. Then use JFR to narrow down suspect areas. Only once a concrete hypothesis exists should you enable deep events or method instrumentation.

If JFR shows threads waiting heavily on sockets, optimizing a CPU loop may not help. Only if CPU is high and execution samples cluster in a method should you benchmark that method with JMH or use Method Timing to inspect invocations.

## 19. Checklist Before Concluding an Optimization Worked

- [ ] Clearly defined the target metric to improve: latency, throughput, CPU, allocation, or GC.
- [ ] Baseline and candidate use identical artifacts, data, JDK settings, and resources.
- [ ] Workload and load generator are not bottlenecks.
- [ ] Appropriate warm-up applied for startup or steady-state goals.
- [ ] Ran multiple independent forks/iterations.
- [ ] Reported mean/median, variance, and required percentiles.
- [ ] Did not discard outliers without identifying root causes.
- [ ] Did not base conclusions on a single run or best score.
- [ ] Recorded JFR template and event settings.
- [ ] Measured JFR/profiler overhead against baseline.
- [ ] Avoided Heap Statistics when measuring latency/GC pauses.
- [ ] Used Method Timing/Trace with narrow filters.
- [ ] Did not treat sample counts as exact CPU time.
- [ ] Distinguished experimental JFR CPU-Time Profiling from stable features.
- [ ] Did not run heap dumps or class histograms during latency benchmark windows.
- [ ] Verified results in a production-like environment.

## 20. Tool and Feature Status in JDK 26

| Component | Status | Usage |
|---|---|---|
| JFR framework and JFR API | Included in JDK | Collect events, control recordings |
| `default.jfc` / `profile.jfc` | JFR configs bundled with JDK | Choose by detail and cost |
| `jcmd` / `jfr` | JDK tools | Control and analyze recordings |
| JEP 509 CPU-Time Profiling | Experimental, Linux | Use only when supported environment is verified |
| JEP 518 Cooperative Sampling | Since JDK 25, continues in JDK 26 | Improves stability and reduces safepoint bias |
| JEP 520 Method Timing & Tracing | Since JDK 25, continues in JDK 26 | Selective method instrumentation |
| JDK Mission Control | Separate tool, not in standard JDK installer | Visual recording analysis |
| JMH | Standalone benchmark project | Microbenchmarks with warm-up, measurement, and forks |

JEPs 518 and 520 are not brand-new features first introduced in JDK 26; they arrived in JDK 25 and continue in use in JDK 26. JEP 509 remains experimental in JDK 26 documentation. No `--enable-preview` is required for standard JFR or Method Timing/Tracing; experimental CPU-Time Profiling has its own status and should not be described as a preview API.

## Conclusion

Reliable performance results require controlling systematic error, estimating random variation, and measuring the cost of observation tools themselves. Use JMH for microbenchmarks, separate startup from steady state, run multiple forks, and report distributions instead of single numbers. JFR is well suited for low-cost runtime observation, yet `default.jfc` and `profile.jfc` differ in overhead; Heap Statistics, heap dumps, class histograms, and method instrumentation can substantially shift measurements. In JDK 26, JFR continues offering cooperative sampling and method timing/tracing from JDK 25, while JEP 509 CPU-Time Profiling remains experimental on Linux. Escalate from light to deep observation, measure each tool's overhead, and draw conclusions only when differences exceed measurement variance.

## References

- [Oracle JDK 26 – Diagnostic Tools](https://docs.oracle.com/en/java/javase/26/troubleshoot/diagnostic-tools.html)
- [Oracle JDK 26 – Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
- [Oracle JDK 26 – The jcmd Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html)
- [Oracle JDK 26 – The jfr Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jfr.html)
- [Java SE 26 API – jdk.jfr Package Summary](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/package-summary.html)
- [Oracle JDK 26 Migration Guide – Significant Changes](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html)
- [JEP 509 – JFR CPU-Time Profiling (Experimental)](https://openjdk.org/jeps/509)
- [JEP 518 – JFR Cooperative Sampling](https://openjdk.org/jeps/518)
- [JEP 520 – JFR Method Timing & Tracing](https://openjdk.org/jeps/520)
- [OpenJDK JMH – Java Microbenchmark Harness](https://github.com/openjdk/jmh)
