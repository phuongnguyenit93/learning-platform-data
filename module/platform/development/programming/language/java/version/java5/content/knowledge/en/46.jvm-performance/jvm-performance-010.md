# Data-Driven Tuning Instead of Legacy JDK Defaults

## 1. JVM Optimization Starts with Measurable Goals

JVM performance is not a single number. A service may achieve high throughput yet suffer poor p99 latency; a batch job may finish quickly while consuming too much RAM; an application may have good startup yet degrade in throughput over long runs. Before changing JVM flags or code structure, specific operational goals must be defined.

Common goals:

- Latency: request processing time, especially p95 and p99.
- Throughput: number of requests, messages, or jobs completed per unit of time.
- CPU: process CPU utilization and container throttling levels.
- Memory: heap, native memory, RSS, and container limits.
- Garbage collection: frequency, pauses, allocation rate, and concurrent time.
- Startup: time from launch until ready to accept load.
- Stability: variance, errors, queue growth, and ability to sustain performance over time.

An optimization is meaningful only when it improves the chosen goal without violating remaining goals. For instance, lowering p99 by enlarging the heap may push the process past its memory limit; adding threads may increase concurrency while causing context switching and contention.

## 2. Why Shouldn't You Copy Configurations from Legacy JDKs?

Modern JVMs have ergonomics to select heap, collector, compiler, and runtime parameters based on version, hardware, architecture, and deployment environment. Defaults have changed across multiple JDK generations. Configurations that once suited an older Java application do not automatically suit modern runtimes.

An outdated flag set can:

- Override defaults that have already been improved in newer JDKs.
- Select a collector that is no longer appropriate or no longer supported.
- Assume host heap, CPU, and RAM that the current container does not have.
- Create unexpected pauses, allocations, or native memory pressure.
- Tie the application to implementation details of a specific vendor/JDK.

The modern approach is to start with a currently supported JDK, use the runtime's default configuration as a baseline, collect metrics, and change one factor at a time with a clear hypothesis. All flags must be recorded alongside vendor, version, architecture, and resource limits.

## 3. Establishing a Baseline Before Optimizing

A baseline is the set of metrics describing application behavior before changes. Without a baseline, a team cannot determine whether a change caused an improvement or merely coincided with load fluctuations.

A useful baseline should record:

| Category | Metrics to record |
| --- | --- |
| Workload | Request mix, concurrency, payload size, arrival rate |
| Latency | p50, p95, p99, timeout, and error rate |
| Throughput | Requests/second or jobs/second |
| CPU | Process CPU, container CPU usage, and throttling |
| Memory | Heap used/committed/max, RSS, container memory |
| GC | Collector, collection count, pause distribution, allocation rate |
| Threads | Live threads, queue depth, blocked/waiting, and executor saturation |
| Runtime | JDK vendor/version, flags, OS, architecture, and container limit |

The baseline must run long enough to cover warm-up, steady load, and meaningful GC cycles. For periodic workloads, measure across multiple cycles rather than taking a short snapshot.

## 4. Formulating a Hypothesis Before Making Changes

A performance experiment should begin with a testable question. For example:

- p99 increases when allocation rate increases; hypothesis is that object allocations on a processing path are creating GC pressure.
- CPU is low yet latency is high; hypothesis is that requests are waiting on I/O or locks.
- RSS grows while heap stays stable; hypothesis is that native memory, direct buffers, or thread stacks are growing.
- Throughput does not rise when adding workers; hypothesis is that downstream or CPU quota is saturated.

Each experiment should change only a small enough group of variables to explain the outcome. Changing JDK, collector, heap, thread pool, and code simultaneously makes it very hard to pinpoint which factor caused the difference.

Write down expected outcomes, decision metrics, stopping criteria, and rollback steps beforehand. If the data does not support the hypothesis, discard the hypothesis or design a better measurement instead of piling on more flags.

## 5. Creating Workloads Representative of Production

A benchmark is valuable only when the workload closely matches how the application is actually used. A test sending only one kind of small request may miss large payloads, cache misses, slow queries, retries, or high concurrency.

The workload should reflect:

- Distribution of requests by type and size.
- Arrival rate, concurrency, and bursts.
- Cache hit/miss ratios.
- Dependency behavior such as databases, HTTP services, and message brokers.
- Error, retry, and timeout rates.
- Data large enough to represent the real working set.
- Run duration long enough to observe warm-up, GC, and memory retention.

When generating load, distinguish open-loop and closed-loop models. Open-loop issues requests at a defined arrival rate; closed-loop sends the next request after the previous one completes. Closed-loop can mask rising latency when the system saturates because the sending rate itself slows down with processing speed. Choose the model fitting your goal and control coordinated omission in load testing tools.

## 6. Measuring Latency with Percentiles, Not Just Averages

Average latency can hide groups of slow requests. If most requests are fast while a small fraction hit pauses or wait on dependencies, users can still experience high p99.

Track:

- p50 to understand the typical experience.
- p95 and p99 to observe tail latency.
- Maximum as a supplementary signal, not used alone because it is sensitive to outliers.
- Timeout and error rates to detect incomplete requests.
- Histograms by endpoint or workload type with controlled cardinality.

Do not compute aggregate percentiles by taking the average of per-instance percentiles. To aggregate properly, use histogram buckets or raw observations as supported by your backend. Always state the time window and sample count; p99 from a few dozen requests does not carry the same reliability as p99 from millions of requests.

## 7. Distinguishing CPU Time from Wall-Clock Time

Wall-clock time is the actual elapsed time from start to completion. CPU time is the time a CPU actually spends executing the thread or process. These two quantities distinguish compute-bound from wait-bound work.

A request with 500 ms wall time but 20 ms CPU time may be waiting on a database, network, lock, or queue. JIT tuning or adding CPU will have little effect if most time is spent off-CPU.

In simple diagnostic code, use `System.nanoTime()` to measure elapsed time because this method is suited for measuring monotonic intervals:

~~~java
long started = System.nanoTime();

service.executeOneOperation();

long elapsedNanos = System.nanoTime() - started;
System.out.println("Elapsed nanos: " + elapsedNanos);
~~~

This snippet illustrates timing a single operation in a diagnostic/test path. It is not a microbenchmark: JIT warm-up, dead-code elimination, background load, and iteration counts can skew results. For Java benchmarks, use JMH.

## 8. Using JMH for Microbenchmarks

JMH is a benchmark harness for the JVM, developed separately and not a built-in JDK API. It handles warm-up, measurement iterations, forks, results, and common pitfalls when benchmarking Java code.

Example map lookup benchmark:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
public class LookupBenchmark {
    private Map<Integer, String> values;

    @Setup(Level.Trial)
    public void setup() {
        values = new HashMap<Integer, String>();
        values.put(Integer.valueOf(42), "answer");
    }

    @Benchmark
    public String lookup() {
        return values.get(Integer.valueOf(42));
    }
}
~~~

JMH requires dependencies and an annotation processor per the instructions for the JMH version in use. Benchmark methods return values for the harness to consume; for complex results, `Blackhole` can be used.

Do not manually write a million-iteration loop around a method and time it once with `nanoTime()`. That approach is prone to unexpected JIT optimizations, lacks warm-up separation, lacks independent forks, and is affected by surrounding code.

## 9. Benchmark Misconfiguration Can Skew Results

Common mistakes when benchmarking:

- Skipping warm-up, causing JIT compilation time to be included in measurements.
- Running only one fork, leaving results exposed to a specific JVM process state.
- Datasets too small, causing benchmarks to measure cache behavior unlike production.
- Unused results, allowing the JIT to eliminate the work.
- Putting setup inside the benchmark method, measuring initialization as well.
- Using shared mutable state unlike real workloads.
- Running benchmarks concurrently with other tests, causing CPU contention.
- Comparing two builds with different JDKs or flags without recording them.

Use multiple forks and appropriate iterations, separate setup via the `Setup` annotation, choose the proper state scope, and inspect result distributions. Microbenchmarks answer only narrow questions; confirm improvements in integration/load tests before making production decisions.

## 10. Separating Startup Performance from Steady-State Performance

The JVM has a JIT compiler and runtime optimizations. An application may start more slowly yet achieve high throughput after warm-up; an application needing rapid scale-out may prioritize startup time over steady-state throughput.

Two goals require different measurements:

| Startup | Steady state |
| --- | --- |
| Time to first request | Stable throughput |
| Time to readiness | p95/p99 latency |
| Class loading and initialization | CPU and allocation rate |
| Dependency connection setup | GC and memory behavior |
| JIT warm-up cost | Code optimized by JIT |

Measure cold start with fresh processes and a consistent environment. Measure steady state after sufficient warm-up. Do not blend metrics from the two phases into a single average because the conclusion will be hard to interpret.

For serverless, CLI, or rapid autoscaling workloads, startup may be the primary goal. For long-running services, throughput and tail latency are usually more important; decisions must follow real SLOs.

## 11. Understanding JIT Compilation and Warm-Up

HotSpot can compile bytecode into native code after observing execution behavior. Tiered compilation, inlining, profiling, and runtime optimizations help hot code run faster over time.

Performance can shift when:

- A method becomes hot and gets compiled.
- The JIT decides to inline a method.
- Escape analysis allows eliminating allocations or locks in certain cases.
- Compiler assumptions no longer hold and code is deoptimized.
- Workload shifts, altering runtime profiles compared to before.

Do not disable tiered compilation or tweak compiler flags by default to "warm up faster". First use JFR or a profiler to inspect compilation time, deoptimizations, and hotspots. For applications needing fast startup, consider CDS or runtime-appropriate deployment strategies, then re-measure both startup and steady state.

## 12. Starting from the Current Default Collector

The default collector is a reasonable baseline because the JVM selects it for the runtime and environment. On HotSpot server-class VMs, G1 became the default collector starting in JDK 9; defaults may differ by vendor, architecture, or other runtime configurations.

Do not force a collector merely because an old article claims it is the fastest. Choice depends on:

- Heap size and working set.
- Target throughput.
- Pause latency and tail latency.
- Allocation rate and object lifetimes.
- CPU quota and memory limit.
- Tolerance for concurrent CPU usage.
- JDK version and vendor-supported collectors.

G1 is a common balanced choice in HotSpot. ZGC targets low pauses on large heaps; Generational ZGC became the default mode of ZGC in JDK 23. Shenandoah is available on certain JDK distributions. This is runtime/version-specific information, not a claim that every JDK has the same collectors or defaults.

## 13. Choosing GC by Goals Rather Than by Name

A collector evaluation process should hold workload and resource limits constant:

1. Measure a baseline with the default collector.
2. Record throughput, p99, CPU, allocation rate, heap occupancy, and pause distribution.
3. Try another collector only when the baseline exhibits observed issues.
4. Keep the heap budget, workload, and other variables identical.
5. Measure long enough to cover GC cycles and steady load.
6. Compare latency, throughput, and CPU/memory overhead together.
7. Re-run in a production-like environment before deploying.

A collector that reduces pauses may use extra CPU for concurrent work; throughput may change. A throughput-optimized collector may produce longer pauses. No collector wins across every workload.

Do not compare only total GC time. Examine pause distributions, concurrent phases, allocation rates, and application latency at the same timestamps to understand real impact.

## 14. Reading GC Logs with Unified Logging on Modern JDKs

Since JDK 9, unified logging provides a consistent way to configure GC and safepoint logs. Example enabling logging to a file:

~~~text
-Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags
~~~

You can use the same argument in the application launch command:

~~~text
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar service.jar
~~~

This is JDK 9+ unified logging syntax. On other runtimes, check documentation for the exact version rather than copying options from an incompatible JDK.

When reading logs, correlate GC timestamps with latency, throughput, CPU, and allocation. Check collection type, pause duration, heap before/after, and safepoints. Do not conclude an application is slow simply because there are many GC log lines; verify whether GC actually correlates with request latency.

## 15. Using JFR to Find Root Causes at Runtime

Java Flight Recorder (JFR) records events about the JVM and application, such as GC, allocations, thread scheduling, lock contention, I/O, and compilation depending on JDK and recording settings. JFR is built into modern JDKs; available events and control mechanisms depend on the runtime version.

You can start a time-bounded recording using `jcmd`:

~~~text
jcmd <pid> JFR.start name=performance settings=profile duration=120s filename=performance.jfr
jcmd <pid> JFR.check
~~~

When a recording runs without a fixed duration, you can dump or stop it as needed:

~~~text
jcmd <pid> JFR.dump name=performance filename=performance.jfr
jcmd <pid> JFR.stop name=performance
~~~

Profile recordings still carry overhead and produce files containing sensitive runtime information. Use targeted durations, events, and stack traces; protect recording files as internal operational data. Do not leave all high-detail events enabled indefinitely in production.

## 16. Using jcmd to Inspect JVM State

`jcmd` is a diagnostic tool included with the JDK. Useful commands on supported runtimes:

~~~text
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
jcmd <pid> Thread.print -l
~~~

These commands report runtime version, command line, flags, heap information, and thread state. Available commands and output vary by JDK/vendor; consult `jcmd` help on the exact runtime for current commands.

Do not run thread dumps continuously as a routine metric. Thread prints can generate large volumes of data and reflect only a point-in-time snapshot. Use them when bottleneck signals appear, keep timestamps, and correlate multiple data sources.

## 17. Distinguishing Heap from Total Memory Budget

`-Xmx` limits maximum heap, not total process memory. A JVM also uses:

- Metaspace and class metadata.
- Code cache for JIT-compiled native code.
- Thread stacks for each thread.
- Direct buffers and native allocations.
- GC structures, compiler, and internal runtime data.
- Native libraries, agents, and third-party libraries.
- Memory mappings and other native areas.

In containers, total process memory must fit within the memory limit along with adequate headroom. If `-Xmx` is set equal to the container memory limit, the process may be killed even when the heap is not full.

Allocate the memory budget based on actual workload, thread count, direct buffers, metaspace, agents, and native usage. Measure RSS/container current usage alongside heap. Do not apply a fixed ratio to all applications.

## 18. Container Awareness and CPU Quotas

Modern JVMs can recognize container CPU and memory limits, though behavior depends on JDK version, vendor, and container environment. HotSpot gained container support in JDK 10; some JDK 8 updates backported this capability.

In a container, `Runtime.getRuntime().availableProcessors()` can reflect the CPUs the JVM sees under quota/cpuset when container awareness is supported. Do not assume that value always equals the host core count.

Cross-check:

- Allocated CPU quota and cpuset.
- Number of processors recognized by the JVM.
- CPU throttling and scheduler wait time.
- Memory limit and current usage.
- Process CPU, RSS, and heap.

If you need to override the CPU count the JVM uses for ergonomics, `-XX:ActiveProcessorCount` exists on modern runtimes supporting this option; use it only when you have confirmed the JVM misdetects limits or the environment requires explicit control. Document the reason and verify on the target JDK.

## 19. Tracking Native Memory When Heap Does Not Explain RSS

When heap is stable yet RSS rises, inspect native memory. HotSpot Native Memory Tracking (NMT) can categorize certain native regions managed by the JVM.

NMT must be enabled at JVM startup, for example:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Afterward, you can query:

~~~text
jcmd <pid> VM.native_memory summary
~~~

NMT carries overhead and does not track all native allocations performed by external libraries. It does not replace RSS metrics or OS tools. Enable it in test environments first, measure overhead, and use detail level only when investigating.

If native memory grows without NMT explaining it, inspect direct buffers, JNI/native libraries, memory mappings, and third-party agents with appropriate tools.

## 20. Finding CPU Hotspots with Profiling

CPU profilers help identify methods or call paths consuming CPU. Sampling profilers periodically sample stacks over time; they do not record every call, yet can identify hotspots at lower cost than full method instrumentation.

Workflow:

1. Capture a profile during a representative load window.
2. Separate application code, JIT/compiler, GC, and runtime threads.
3. Inspect top methods and call trees.
4. Correlate with request types and latency.
5. Optimize a hotspot with clear impact.
6. Re-run the same workload to verify.

JFR provides several profiling events and stack sampling. External tools outside the JDK such as `async-profiler` can add CPU, allocation, lock, and native profiling depending on OS/permissions. External tools must be checked for JDK compatibility and security before production use.

Do not optimize a method solely because it tops a brief profile if the workload is unrepresentative. Hotspots shift with request mix, warm-up, and load.

## 21. Allocation Rate and Object Lifetime

A high allocation rate can cause GC to run more frequently, though not all allocation is a problem. The JVM can allocate objects very quickly; trouble arises when allocation exceeds collection capacity or long-lived objects increase pressure on heap regions.

Distinguish:

- Allocation rate: amount of object memory allocated per unit of time.
- Live set: objects still reachable at a point in time.
- Promotion: objects surviving long enough to move to another region/generation depending on the collector.
- Retention: objects still held alive by references from the application.
- Native allocation: memory outside the Java heap.

Use JFR or a profiler to locate meaningful allocation call sites, object types, and stack traces. Reduce allocations only when profiles show they impact CPU, GC, or latency. Avoid complex object reuse if it makes code harder to understand or creates worse contention.

## 22. Lock Contention and Thread Pool Saturation

Adding threads does not always increase throughput. If workers contend on the same locks, queues, or dependencies, more threads can increase context switching, memory footprint, and tail latency.

Monitor:

- Active threads and pool size.
- Queue depth and queue wait time.
- Rejected tasks, timeouts, and cancellations.
- Blocked/waiting threads along with lock owners.
- CPU time vs. wall-clock time.
- Downstream connection pool saturation.

`ThreadMXBean`, JFR, and thread dumps help find contention when used carefully. If executor queues grow continuously, look for downstream bottlenecks or cap concurrency instead of simply enlarging the pool size.

Set bounds on queues and concurrency so backpressure occurs early and controllably. Unbounded queues commonly turn overload into memory growth and prolonged latency.

## 23. Virtual Threads in Blocking I/O Workloads

Virtual threads were standardized in Java 21. They help serve many blocking I/O tasks using a thread-per-task model without holding a platform thread for every waiting task. They do not automatically make CPU-bound computations faster.

Consider virtual threads when:

- The workload has many concurrent tasks waiting on network or I/O.
- Sequential per-request code is easier to maintain than complex reactive pipelines.
- Dependencies and connection pools have clear concurrency limits.
- Metrics exist to monitor task counts, queues, and downstream saturation.

Do not create pools to reuse virtual threads like platform threads; the usual model is creating a virtual thread per task and bounding downstream resources with semaphores/connection pools. CPU-bound tasks still require limiting parallelism by CPU.

Pinning behavior when a virtual thread is held by a monitor was improved in JDK 24; if running JDK 21–23, evaluate monitor pinning and use appropriate diagnostic events. This is a version-specific difference, not a universal rule for all runtimes.

## 24. Optimizing I/O and Dependencies Before Tuning GC

A service can be slow because of a database, remote API, disk, or message broker. If requests are waiting on dependencies, changing heap or collector may not improve latency.

Measure stage by stage:

- Queue wait before processing.
- Application CPU time.
- Database pool wait and query duration.
- Remote call duration and retries.
- Serialization/deserialization.
- Disk/network I/O.
- Response write time.

Distributed tracing and per-dependency metrics pinpoint which stage takes most wall-clock time. Optimizing queries, connection reuse, payloads, batching, or timeouts can have far greater impact than a JVM flag.

Do not increase timeouts or allow unbounded retries to mask dependency failures. Retries can amplify load and trigger cascading overload; use budgets, backoff, and concurrency limits.

## 25. Evaluating Heap Changes and Sizing

Heap sizing affects GC, memory footprint, and container survivability. Changes to `-Xms`/`-Xmx` should be based on live set, allocation rate, pauses, native headroom, and deployment limits.

Principles:

- `-Xmx` is the heap limit, not the process memory limit.
- `-Xms` affects initial heap and can influence startup/commit behavior.
- A larger heap can reduce collection frequency while increasing footprint and certain pause/scan costs.
- Too small a heap can increase GC pressure or allocation failures.
- Too large a heap can compete for RAM with native memory and the container.
- Compare under identical workloads and identical memory limits.

Do not set one absolute heap value for every instance. Sizing must account for replica counts, pod/container limits, thread counts, direct buffers, and burst capacity. Also check scale-out so total cluster memory stays within budget.

## 26. Optimizing Code After Profiling Identifies Hotspots

Once a concrete hotspot is identified, consider measurable changes:

- Avoid creating unnecessary intermediate objects on hot paths.
- Choose collections and algorithms matching data sizes.
- Reduce unnecessary copying/serialization.
- Narrow lock scopes and reduce shared mutable state.
- Use batching when it cuts round trips without excessively raising latency.
- Configure bounded caches with eviction policies.
- Avoid blocking I/O on executors reserved for other tasks.
- Reduce synchronous logging on hot paths.

Do not optimize by making code harder to read before profiling proves a benefit. A change saving nanoseconds in a microbenchmark may have zero impact on end-to-end latency if most time is spent in the database or network.

## 27. Monitoring Regressions When Upgrading JDKs

Upgrading a JDK can alter JIT, collectors, TLS, library implementations, container ergonomics, and default flags. Repeat benchmarks and load tests on each target JDK.

Upgrade workflow:

1. Record a baseline on the current JDK.
2. Run the same build and workload on the new JDK.
3. Compare startup, throughput, p99, CPU, heap, RSS, and GC.
4. Check warnings, removed/disabled options, and the default collector.
5. Verify library/agent compatibility.
6. Diagnose regressions via profiling rather than adding flags blindly.
7. Roll out via canary and monitor SLOs.
8. Retain rollback capability per release procedures.

Do not assume a newer JDK is always faster for every workload, nor stay on an old runtime solely because of a single isolated benchmark. Measure on real workloads and evaluate security support, operations, and performance together.

## 28. Setting Alerts on Symptoms and SLOs

Performance alerts should reflect impact on the service. High CPU alone may be normal if throughput is healthy and latency meets SLOs. A single snapshot of high heap is also insufficient to conclude an imminent OOM.

Alerts can combine:

- p95/p99 violating SLO over a sufficiently long window.
- Rising error or timeout rates.
- Continuously growing queue depth.
- CPU throttling or process saturation.
- Post-GC heap rising across multiple cycles.
- RSS approaching the container limit.
- GC pauses impacting request latency.
- Executor rejected tasks or connection pool exhaustion.

Set thresholds based on baselines and capacity tests. Use windows, hysteresis, and appropriate severity levels to avoid flapping. Every alert should link to a dashboard and runbook specifying next investigative steps.

## 29. Common Mistakes When Tuning the JVM

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Copying flag sets from old JDK docs | Overrides ergonomics or uses unsuitable options | Use current runtime defaults as baseline |
| Changing many flags at once | Cannot tell which factor caused the outcome | Change one variable at a time with a hypothesis |
| Watching only average latency | Misses tail latency | Monitor p95/p99 and histograms |
| Benchmarking without warm-up | Measures JIT compilation as well | Use JMH with appropriate warm-up/forks |
| Benchmarking only once | Noisy results | Repeat iterations and examine distributions |
| Watching only heap | Ignores native/RSS/container memory | Combine JVM with OS/container metrics |
| Treating GC time as total pause latency | Misdiagnosis | Use GC events/logs/JFR |
| Adding threads to fix queues | Increases contention and memory | Find the bottleneck, cap concurrency |
| Setting heap equal to container limit | Process may be OOM-killed | Reserve headroom for native memory |
| Optimizing code before profiling | Adds complexity with no benefit | Profile hotspots first |
| Leaving detailed profiling on indefinitely | Creates overhead and sensitive data | Use targeted, time-bounded recordings |
| Running only microbenchmarks | Ignores dependencies and real workloads | Validate with end-to-end load tests |

## 30. Practice Exercise

A Java service running in a container exhibits increased p99 latency after a JDK upgrade. Average CPU is not high and post-GC heap used is relatively stable, yet RSS increases and executor queues grow longer during peak hours. The operations team proposes immediately increasing heap and adding more workers.

**Questions:**

1. Why does low average CPU not prove the system is unblocked?
2. Which segments need additional wall-clock time and CPU time measurements?
3. Why can RSS increase even while heap remains stable?
4. Which native components should be inspected?
5. How do you determine container CPU throttling and memory pressure?
6. Why must p95/p99 be compared instead of just the average?
7. Which events should JFR be used to inspect?
8. When should thread dumps or a profiler be used?
9. Why does a growing queue not mean workers should be increased?
10. How should downstream connection pools and dependency latency be checked?
11. Why must the same workload be run on both the old and new JDK?
12. When is changing the collector justified?
13. Which components does heap sizing need to leave headroom for?
14. Do virtual threads automatically solve CPU-bound bottlenecks?
15. What results are sufficient to accept a production change?

### Guided Answers

1. Requests may be waiting on I/O, locks, queues, or dependencies while CPU is idle.
2. Measure queue wait, application CPU, database/network duration, and response write time.
3. RSS includes resident heap plus native memory, thread stacks, direct buffers, code cache, and runtime structures.
4. Direct/native buffers, JNI/native libraries, thread stacks, metaspace, code cache, and agents.
5. Retrieve CPU quota/throttling and memory current/limit from the container runtime/cgroups and correlate with process metrics.
6. Averages conceal slow request groups and tail behavior.
7. GC, allocations, thread scheduling, lock contention, I/O, and compilation depending on the hypothesis.
8. When metrics indicate thread contention or CPU hotspots requiring stack/call-tree analysis.
9. Queue growth may be caused by saturated downstreams; adding workers can amplify load.
10. Track connection waits, query duration, remote call latency, retries, and timeouts.
11. To isolate the impact of runtime/compiler/collector changes and detect regressions.
12. When GC evidence shows the current collector fails to meet goals and controlled experiments prove improvement.
13. Metaspace, code cache, thread stacks, direct/native memory, GC/runtime structures, and OS headroom.
14. No; CPU-bound tasks remain limited by CPU and require bounded parallelism.
15. A change that improves the stated goal in representative load tests without violating SLOs/memory/security, backed by canary rollout and rollback.

## 31. Checklist for Data-Driven JVM Tuning

Before deploying a performance change, verify:

1. **Goal:** is the goal startup, throughput, p99, CPU, memory, or GC?
2. **Baseline:** have workload, JDK, flags, and resource limits been recorded?
3. **Representative load:** are request mix, concurrency, payload, and dependencies representative?
4. **Latency:** are p50/p95/p99, histograms, timeouts, and error rates captured?
5. **CPU:** are process CPU, thread CPU, wall time, and container throttling distinguished?
6. **Memory:** are heap, native, RSS, and container limits distinguished?
7. **GC:** do you have logs/events and pause distributions rather than just total collection time?
8. **JIT:** have startup/warm-up been separated from steady state?
9. **Benchmark:** do microbenchmarks use JMH and do load tests validate end-to-end?
10. **Hypothesis:** does each change have a hypothesis, decision metric, and rollback?
11. **Collector:** did you start from current defaults and change only with evidence?
12. **Sizing:** does the heap leave headroom for native memory and the OS?
13. **Concurrency:** are queues, locks, workers, and downstream pools bounded?
14. **Profiling:** are JFR/profilers enabled with clear targets and time bounds?
15. **Version:** have flags, collectors, and APIs been verified against the JDK vendor/version?
16. **Security:** are recordings, dumps, and logs protected?
17. **Regression:** are there before/after comparisons and a canary rollout?
18. **SLO:** does the change improve the target without degrading other critical metrics?

Modern JVM optimization is a process of measuring, forming hypotheses, running controlled experiments, and validating on representative workloads. Start with a supported JDK and current ergonomics; measure latency percentiles, throughput, CPU, memory, GC, and queues; use JMH for microbenchmarks together with JFR/profilers for diagnostics. Distinguish heap from process/container memory, startup from steady state, and CPU time from wall-clock time. Keep a change only when data proves it improves operational goals while still meeting SLOs and resource limits.
