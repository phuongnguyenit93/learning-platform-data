# Effects of JVM Warmup, JIT Compilation, and Background Load on Measurements

A Java performance measurement can differ substantially between when the JVM has just started and when the application has reached steady state. Early on, the JVM is still loading classes, running static initializers, collecting execution profiles, and compiling hot code with the JIT. At the same time, the garbage collector, application caches, operating system, and background processes also alter execution time. Therefore, reliable benchmarks must clearly define whether they measure cold start or steady state, standardize the workload, and control environmental noise.

This lesson belongs to the **JVM and Performance** chapter of the `JAVA_VERSION_JAVA5` module. The module systematizes Java 5 foundations that remain practical in modern Java; the content focuses on the startup lifecycle, JIT, warm-up, background load, and measurement methodology. All techniques and tools discussed target modern runtimes; avoid outdated benchmark tricks like hand-writing timing loops and extrapolating production performance from them.

## 1. Two Kinds of Performance to Measure

Before measuring, define the goal:

| Goal | Question to answer | Measurement characteristics |
| --- | --- | --- |
| Cold-start latency | How long does it take from launching the process until it is ready to serve? | Includes JVM startup, class loading, initialization, framework startup, and readiness |
| Steady-state performance | Once the application stabilizes, how long does each operation take or how many requests can be handled? | Requires representative warm-up and measurement across multiple iterations |

You cannot use a steady-state benchmark to draw conclusions about startup time. Conversely, the time from calling `main()` to completing a single operation does not represent a service's long-term throughput.

## 2. What Work Does JVM Startup Include?

Before an application handles workload, the runtime may need to:

- Initialize the VM and internal subsystems.
- Load required classes and resolve symbols.
- Run static initializers and initialize shared objects.
- Initialize frameworks, dependency injection, and configuration.
- Open connection pools, populate caches, or read resources.
- Initialize threads, executors, and background services.
- Complete the application's readiness step.

Startup latency is therefore not just the time it takes the JVM to spawn a process. Measurements must define consistent start and end points, such as from when the supervisor requests spawning the process until the health endpoint reports ready.

## 3. The JIT Compiler Changes Execution Time

Java compiles source code into bytecode. The JVM can interpret bytecode and compile frequently executed code into native machine code to speed it up. The Just-in-time (JIT) compiler relies on runtime profiles such as method call frequency, commonly taken branches, and actual types observed.

This creates two phases that can behave differently:

1. **Early phase:** many methods have not yet been optimally compiled; the JVM is still collecting profiles.
2. **Steady phase:** hot code paths may have been compiled and optimized according to observed behavior.

Not every method gets JIT-compiled. Infrequently invoked code may continue running in the interpreter or at a lower compilation tier.

## 4. Tiered Compilation and Compilation Levels

Modern HotSpot JVMs typically use tiered compilation: code can progress through the interpreter and different compilation levels before reaching high optimization. Lower tiers gather profiles at low cost; the optimizing compiler uses profiles to generate faster machine code when the expected benefit is large enough.

This is a HotSpot implementation behavior, not a guarantee that every JVM uses the exact same number of tiers or thresholds. OpenJ9 and other runtimes have their own JIT strategies. When benchmarking across JVMs, record vendor, runtime version, and compiler settings.

## 5. Hot Code and Runtime Profiles

The JIT can optimize based on profile-backed assumptions, such as:

- A method is called frequently.
- A conditional branch is overwhelmingly taken.
- A call site mostly receives one or a few object types.
- A loop has a stable iteration structure.

If the benchmark workload differs from the production workload, profiles may lead to different optimizations. For example, a benchmark using only one implementation of an interface can produce a monomorphic profile, whereas production uses multiple implementations. Benchmark results then fail to represent real execution paths.

## 6. On-Stack Replacement and Long-Running Loops

The JIT can compile a running loop and transition subsequent execution to machine code without waiting for the method to be called again from the beginning. This mechanism is commonly called on-stack replacement (OSR).

Consequently, a method containing a long loop can change speed mid-invocation. If a benchmark measures a single loop and takes the total time, the result may mix initial interpreted execution with compiled execution.

This is one reason to use a dedicated benchmark harness instead of building a large loop to time with a clock yourself.

## 7. Deoptimization and Profile Changes

A JIT optimization built on an assumption can become invalid when actual runtime behavior changes. The JVM can deoptimize: fall back to a less optimized path, update the profile, and recompile if necessary.

For example, a call site initially sees only one object type and later receives additional types. Code optimized on the original single-type assumption may no longer hold.

Benchmarks that are too short may never observe this phase. Overly simplistic benchmarks can also keep profiles artificially stable, far from real applications.

## 8. Factors That Create Warm-Up

Warm-up is not merely "waiting for the JIT to finish". Initial latency and throughput are also affected by:

| Factor | Possible impact |
| --- | --- |
| Class loading and initialization | First use of a class incurs loading and initializer costs |
| JIT compilation | Code transitions from interpreter or lower tier to more optimized machine code |
| Profile collection | JVM needs to observe actual data types and branches |
| Application caches | Caches, connection pools, and reference data are warmed |
| Garbage collection | Heap may grow rapidly and undergo its first collections |
| CPU caches and memory pages | Data and instructions are not yet resident in cache |
| Runtime/library initialization | Some libraries initialize internal structures on first use |
| Operating system | File caches, page faults, scheduler, and CPU frequency can vary |

Because many factors are involved, do not attribute every improvement after a few seconds of execution solely to JIT.

## 9. Warm-Up Must Represent the Workload

A useful warm-up needs to exercise the same execution paths, data structures, branch ratios, and concurrency level as the measurement. If a benchmark measures JSON processing while warm-up only calls an arithmetic method, it fails to warm the needed classes, allocation paths, and profiles.

Warm-up must also avoid creating application state unlike production. For example, a cache that becomes 100% warm in a benchmark when production continually sees new keys will yield overly optimistic results.

## 10. No Single Warm-Up Iteration Count Fits Every Application

There is no fixed warm-up number suitable for every workload. Observe latency or throughput across iterations:

- If results still drift strongly across iterations, the workload may not yet have stabilized.
- If GC or compilation spikes appear, treat them as part of the behavior to understand.
- If iterations stabilize yet production still differs, the benchmark workload or environment may not be representative.
- If the goal is cold start, do not warm up and omit startup from the report.

Warm-up is part of experimental design, not a step for erasing unfavorable numbers.

## 11. Why Use JMH?

JMH (Java Microbenchmark Harness) is a benchmarking tool for the JVM. It manages warm-up iterations, measurement iterations, process forks, measurement modes, and many details that are easy to get wrong when writing benchmarks manually.

JMH is an external library/tooling outside the JDK, not a Java 5 API. It remains the standard choice for modern Java microbenchmarks. Use a JMH version compatible with the project's JDK and run benchmarks through the provided harness.

JMH is suitable for comparing small code snippets or operations under controlled conditions. It does not automatically turn a microbenchmark into an end-to-end measurement of an entire service.

## 12. JMH Example with Warm-Up, Measurement, and Forking

The example below measures parsing a numeric string. The annotations clearly express the warm-up phase, sampling phase, and number of independent JVM processes:

```java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Warmup;
import org.openjdk.jmh.infra.Blackhole;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 8, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(3)
public class ParseBenchmark {
    @Param({"12345", "987654"})
    public String value;

    @Benchmark
    public int parseInteger() {
        return Integer.parseInt(value);
    }
}
```

The method returns a result for JMH to consume, preventing the compiler from eliminating the entire computation as dead code. This example only illustrates configuration; an actual study needs representative input data, a baseline benchmark, and verification that the measured operation matches the target.

## 13. How Do Warmup, Measurement, and Fork Differ?

| JMH component | Purpose |
| --- | --- |
| `@Warmup` | Iterations run beforehand to stabilize runtime and workload; excluded from primary results |
| `@Measurement` | Iterations recorded as benchmark results |
| `@Fork` | Runs the benchmark in a fresh JVM process to reduce state and profile carryover from previous runs |

Forking isolates JVM state across benchmark runs, but does not automatically eliminate noise from the OS, CPU, container, or other machines sharing resources.

## 14. Avoiding Dead-Code Elimination

If a benchmark result is unused, the JIT can eliminate computations with no observable side effects. Measured time then no longer reflects the intended operation.

JMH mitigates this risk by consuming return values or using `Blackhole`:

```java
@Benchmark
public void computeResult(Blackhole blackhole) {
    int result = calculateValue();
    blackhole.consume(result);
}
```

Do not add heavy side effects just to "keep code alive", because those side effects themselves can dominate the measurement. Use return values or `Blackhole` per JMH guidance.

## 15. Avoiding Constant Folding and Overly Predictable Data

If inputs are compile-time constants or always follow the exact same execution path, the compiler can fold the computation. Benchmarks need representative data supplied in a way that prevents the compiler from replacing the work with a simple constant result.

`@Param` helps run the same benchmark across multiple input configurations. For more complex workloads, build datasets in `@Setup` and access data in a way reflecting production; avoid generating data inside the benchmark method if data creation is not part of the operation being measured.

## 16. Avoid Writing Timing Loops Manually

The following pattern easily yields misleading results:

```java
long start = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    operation();
}
long elapsed = System.nanoTime() - start;
System.out.println(elapsed);
```

A manual loop can be affected by loop optimizations, dead-code elimination, OSR, constant folding, and how costs are amortized across calls. If the operation is very small, timer and loop overhead can even exceed the operation itself.

`System.nanoTime()` remains suitable for measuring intervals in application code and coarse integration tests; the issue is using it in a hand-written harness to draw microbenchmark conclusions. Use JMH for microbenchmarks.

## 17. Measuring Cold Start with Independent Processes

Cold start must be measured from outside the process or via a harness managing process lifecycles:

1. Record a timestamp before requesting process creation.
2. Launch the JVM with a defined command line and environment.
3. The application emits a readiness signal once it meets serving criteria.
4. The harness records a timestamp when readiness is received.
5. Repeat many times with fresh processes and report the distribution.

Define readiness clearly. If a service opens a port before loading a model or connecting to a database, "port opened" may not yet mean "ready for production traffic".

## 18. OS Cold Cache and Warm Cache

A fresh process does not mean the entire environment is cold. OS page caches, file caches, DNS caches, container image layers, and external services may already be warmed by previous runs.

If the goal is startup under normal operating conditions, measure with the cache state typical in production. If the goal is strict cold start, clearly document how cold state is established and the cost of doing so. Do not call a fresh process run a cold boot without controlling relevant caches.

## 19. Class Data Sharing and Startup

Class Data Sharing (CDS) allows the JVM to use a pre-built archive of class metadata to reduce part of class loading and startup cost. Modern runtimes support CDS; how archives are created and used depends on the JDK and application packaging.

When benchmarking startup, record whether CDS is enabled and which archive is used. Do not compare one run with CDS against another without CDS and conclude the difference came solely from application code changes.

## 20. JIT Compilation and Startup Can Trade Off

Steady-state optimization requires profiling and compilation time, whereas a short-lived or serverless application may finish before benefiting from peak JIT optimization. Conversely, disabling or restricting JIT to speed up startup can hurt long-term throughput.

No single compiler configuration is optimal for every goal. Measure separately:

- Time for the process to reach readiness.
- Time to handle the first requests.
- Throughput/latency after warm-up.
- CPU and allocations during the startup phase.

Then choose configuration based on real SLAs, not a single isolated benchmark number.

## 21. Background Load Inside the JVM

Even when a benchmark runs only one operation, the JVM performs background work:

- JIT compiler threads compiling code.
- Garbage collector threads performing collections.
- Reference processing and cleaner threads handling references/resources.
- Application executors, schedulers, and background workers.
- JFR, logging, metrics exporters, and monitoring agents.

These activities can contend for CPU, memory bandwidth, caches, and locks with benchmark threads. A latency spike may come from compilation or GC rather than the operation being measured.

## 22. Background Load from the OS and Execution Environment

Noise does not come only from the JVM:

| Noise source | Impact |
| --- | --- |
| Other processes using CPU | Reduces CPU time available to the benchmark |
| CPU frequency scaling and thermal throttling | CPU frequency shifts with temperature and power policy |
| Container CPU quota/throttling | Threads may be throttled even when the host has spare CPU |
| Memory pressure and swapping | Increases page faults and access latency |
| NUMA placement | Memory access cost varies by node |
| Disk/network activity | I/O and scheduler contention |
| VM/hypervisor contention | Physical resources unstable across runs |

Record environment details and monitor CPU throttling and memory pressure when benchmarking in containers or the cloud.

## 23. GC and Allocation Skew Measurements

Workloads that allocate objects can trigger GC during measurement. An iteration containing a collection pause or concurrent GC activity can have vastly different latency from remaining iterations.

Do not discard every iteration containing GC just to make results look cleaner. First determine whether GC belongs to the workload behavior being measured. For pure operation microbenchmarks, workloads can be designed to control allocations; for service benchmarks, GC is part of end-to-end performance and must be recorded.

Combine latency metrics with allocation rate, GC counts/times, heap usage, and JFR to explain spikes.

## 24. Using Java Flight Recorder to Observe

Java Flight Recorder (JFR) records runtime events such as CPU samples, allocations, GC, thread parking, lock contention, and certain compiler events depending on runtime/settings.

You can start a recording when launching the application:

```text
java -XX:StartFlightRecording=filename=run.jfr,settings=profile -jar app.jar
```

Or use JDK tools such as `jcmd` to control recordings on a running process, if the runtime and permissions allow. JFR helps answer whether a benchmark is impacted by GC, compilation, lock contention, or CPU saturation.

JFR is a diagnostic tool; recording carries overhead and the profile configuration can influence results. For formal measurements, keep profiling configuration consistent or run a separate profiling pass after identifying an issue.

## 25. Observing Class Loading and JIT Compilation

On modern HotSpot, unified logging can help observe class loading and JIT compilation:

```text
java -Xlog:class+load=info -jar app.jar
java -Xlog:jit+compilation=debug -jar app.jar
```

Specific tags and log levels depend on the JVM; the examples above are for HotSpot with unified logging. Detailed logging adds extra I/O and CPU overhead, so use it for investigation rather than leaving it enabled by default in final performance runs.

## 26. Reading Results as Distributions, Not Just Averages

Latency typically has a skewed distribution with outliers. Reports should include:

- Number of forks, warm-up iterations, and measurement iterations.
- Mean or throughput appropriate to the benchmark mode.
- Median and percentiles such as p90, p95, and p99 when sample counts suffice.
- Variance across forks.
- GC/compilation spikes or anomalous runs.
- Confidence intervals or statistical methods from the harness when applicable.

Do not cherry-pick and drop outliers arbitrarily. If samples are excluded, there must be a pre-defined rule and an explanation of the outlier cause.

## 27. Controlling the Benchmark Environment

To make comparisons between two code versions meaningful:

1. Use the same JDK vendor/version and JVM flags, except for the variable under test.
2. Use the same hardware, CPU quota, memory limit, and OS image.
3. Avoid running multiple heavy benchmarks concurrently on the same host.
4. Keep workload, inputs, dataset, and concurrency identical.
5. Record commit, build, dependencies, and configuration.
6. Run multiple independent forks/processes.
7. Record temperature, CPU frequency, or throttling if exposed by the environment.
8. Repeat experiments when large variance appears across forks.

When comparing two configurations, change one factor at a time so causes can be attributed. When testing interactions among multiple factors, use an experiment matrix rather than changing many flags at once and guessing.

## 28. Recommended Benchmark Workflow

```text
Xác định mục tiêu
       |
       v
Chọn cold start hay steady state
       |
       v
Định nghĩa workload và readiness
       |
       v
Kiểm soát JDK, flags, phần cứng và tải nền
       |
       v
Chạy warm-up đại diện (nếu đo steady state)
       |
       v
Chạy nhiều measurement iteration và fork
       |
       v
Ghi latency/throughput + GC/JIT/CPU context
       |
       v
Phân tích phân phối, kiểm tra nhiễu
       |
       v
Lặp lại và báo cáo giới hạn
```

## 29. Common Mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Measuring the very first call to represent steady state | Mixes class loading, initialization, and JIT warm-up | Separate cold-start from steady-state |
| Warming up with a different workload | Profiles and caches are unrepresentative | Use the same execution path as measurement |
| Writing a `nanoTime()` loop for tiny operations | Prone to loop optimization and dead-code elimination | Use JMH |
| Skipping forks | JVM state from prior benchmarks affects later runs | Run multiple independent forks |
| Not consuming results | JIT can eliminate the computation | Return results or use `Blackhole` |
| Reporting only the mean | Hides tail latency and variance | Report medians/percentiles and per-fork results |
| Arbitrarily dropping iterations with GC | Skews the workload | Define handling rules upfront |
| Running uncontrolled parallel benchmarks | Measurements contend for resources | Isolate resources or record concurrency |
| Comparing different JDKs/flags without recording | Cannot identify the cause | Record the full runtime configuration |
| Confusing a fresh process with a cold OS cache | OS caches may still be warm | Document and control cache state |
| Using JMH to measure full service startup | Harness does not represent process lifecycle | Use an external process harness for startup |

## 30. Practice Exercises

### Exercise 1: Choosing measurement type

**Question:** You need to measure the time from when a supervisor spawns a JVM until an HTTP health endpoint reports ready. Should you discard warm-up iterations like in a steady-state benchmark?

**Answer:** No. This is cold-start/readiness latency; each sample must measure process startup up to the readiness criterion. Document cache state and run multiple independent processes.

### Exercise 2: JIT warm-up

**Question:** An operation gets faster over the first few iterations. Can you conclude JIT is the sole cause?

**Answer:** No. JIT is one possibility, but class loading, application caches, CPU frequency, and GC can also contribute. Use JFR/appropriate logs to investigate.

### Exercise 3: Choosing warm-up workload

**Question:** A benchmark tests a JSON parser, but warm-up only runs integer additions. What can happen?

**Answer:** The parser's classes, allocation paths, and profiles remain un-warmed; measurement results may still incur initial startup costs.

### Exercise 4: Dead-code elimination

**Question:** A benchmark calls a method and discards the return value. Why might the result be unreliable?

**Answer:** The JIT can eliminate the computation if it has no observable side effects. Use a return value or JMH `Blackhole`.

### Exercise 5: Background load

**Question:** One fork has a high p99 and JFR shows GC activity coinciding with it. Should that fork be deleted from the report immediately?

**Answer:** No. Determine whether GC belongs to the workload and valid run conditions; report the event, repeat per pre-defined rules, and do not discard samples arbitrarily.

### Exercise 6: Comparing JVM configurations

**Question:** You want to know whether a JVM flag improves throughput. How many variables should you change at once?

**Answer:** Start with one variable, keep the remaining workload and environment stable, run multiple forks, and compare distributions. Only afterward test interactions if needed.

## 31. Rules for Applying in Modern Java

1. Separate cold-start latency from steady-state throughput/latency.
2. Define process start, application ready, and workload completion clearly.
3. Understand JIT, tiered compilation, profiling, OSR, and deoptimization when interpreting results.
4. Warm up with a representative workload; do not use a fixed iteration count for all applications.
5. Use JMH for microbenchmarks and configure warm-up, measurement, and forks explicitly.
6. Use return values or `Blackhole` to avoid dead-code elimination; avoid manual timing loops.
7. Measure startup with independent processes and readiness signals; document OS cache/CDS state.
8. Record JDK, JVM flags, hardware, container quotas, and workload.
9. Treat GC, JIT compiler, background threads, and OS processes as observable sources of noise.
10. Use JFR and diagnostic logging during investigation passes; keep profiling configuration consistent when comparing.
11. Report distributions, percentiles, forks, and limitations; do not drop outliers arbitrarily.
12. Repeat controlled experiments before concluding performance changes.

A reliable JVM measurement begins with identifying the right type of performance to measure. When startup is separated from steady state, JIT and warm-up effects are understood, background load is controlled, and the right harness is used, benchmark results reflect the workload much more clearly and can be repeated to support optimization decisions.

## References

- [OpenJDK JMH — Java Microbenchmark Harness](https://github.com/openjdk/jmh)
- [Java Flight Recorder Runtime Guide](https://docs.oracle.com/en/java/javase/25/jfapi/)
- [Java Launcher — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [jcmd — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
- [HotSpot VM Options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#advanced-runtime-options-for-java)
