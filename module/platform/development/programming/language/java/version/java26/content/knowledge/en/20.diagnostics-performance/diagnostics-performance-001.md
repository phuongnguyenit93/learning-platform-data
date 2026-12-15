# Setting Up Measurement Load, Baselines, and Reproducibility Conditions

To know whether a Java change improves performance, you must first establish a repeatable measurement. Results are meaningful only when the workload, data, runtime environment, JVM configuration, and metric collection method are clearly recorded. A single faster run on a developer machine is not enough to conclude that the application will be faster in production.

This lesson presents the process for building a representative workload, establishing a baseline, measuring cold start and steady state separately, controlling noise, collecting data with JFR/GC logs/JMH, and reproducing a production issue. JDK 26 performance improvements such as G1 reduced synchronization and AOT object caching are used as examples of how to compare JDK versions without confusing default changes with code benefits.

## Learning Objectives

After this lesson, you can:

- Define the hypothesis, success metrics, and representative workload before measuring.
- Distinguish microbenchmarks, whole-application benchmarks, and load tests.
- Create a repeatable baseline on the same hardware, runtime, data, and traffic profile.
- Measure throughput, latency percentiles, error rate, CPU, memory, allocation, and GC over the same time window.
- Separate cold startup, JIT warm-up, and steady-state performance.
- Use JMH for microbenchmarks and avoid dead-code elimination, constant folding, missing warm-up, or measuring inside an IDE.
- Use JFR, `jcmd`, and unified GC logging to find root causes when metrics show a regression.
- Reproduce a production issue using anonymized/redacted data and controlled load.
- Compare JDK 25/26 while accounting for JDK 26 default changes.

## 1. Start with a Question and Measurement Hypothesis

Do not start by adding JVM flags or running a random benchmark. Describe an observable problem first:

- The search endpoint has a higher p99 than target when concurrent load increases.
- After upgrading the JDK, container startup takes longer even though steady-state throughput is unchanged.
- CPU increases while request rate stays nearly constant.
- GC count or total pause increases after changing object structure.
- A processing path waits longer on a lock or I/O when running large data.

Turn the question into a testable hypothesis. For example:

> With the same container, data, and request rate, JDK 26 will maintain the endpoint's throughput at the current level, reduce p99, and not increase error rate or CPU throttling.

Define upfront:

1. **Scope:** a single method, a service, an endpoint, or the entire system.
2. **Workload:** which operations, what data size distribution, how many requests/second, and what concurrency level.
3. **Primary metric:** for example, p99 latency or throughput at a maximum error rate.
4. **Guardrail metrics:** CPU, memory, GC, error rate, queue depth, timeouts, and infrastructure cost.
5. **Pass criteria:** minimum improvement and maximum acceptable regression.

Without pre-defined criteria before running, a team can easily pick favorable metrics after seeing the results.

## 2. Choose the Right Type of Measurement

Three measurement levels answer different questions:

| Measurement Type | Observation Unit | Used to Answer | Suitable Tool |
|---|---|---|---|
| Microbenchmark | Method or small code snippet | Is approach A cheaper than B in isolation? | JMH |
| Component/integration benchmark | A component with representative dependencies | How does the cost of serialization, database client, cache, or HTTP client change? | Integration harness, JMH if the measurement boundary is appropriate |
| Load test / system benchmark | End-to-end request or task | How much load can the system handle, and what are tail latency and error rate? | Gatling, k6, Locust, or an internal harness |

Do not use a microbenchmark to directly predict whole-system throughput. A faster method may not improve request latency if the bottleneck lies in the database, network, lock, or queue. Conversely, a change that adds a few nanoseconds to a method may reduce allocation or contention and improve the whole system.

JMH is OpenJDK's Java Microbenchmark Harness, designed for nano/micro/milli/macro benchmarks on the JVM. JMH documentation recommends creating a standalone benchmark project using the Maven archetype and enabling annotation/bytecode processing to generate the harness code. Running benchmarks inside an IDE or an existing project can complicate setup and reduce reliability.

## 3. Build a Representative Workload

A workload needs to reflect how the real application is used, not just generate many method calls.

### Describe the Request Mix

Record the proportions of each operation type. For example, a retail API might have:

| Operation Group | Illustrative Share | Data to Describe |
|---|---:|---|
| Read product info | 55% | Cache hit/miss, field count, response size |
| Search | 20% | Keyword length, result count, popular/rare distribution |
| Create order | 15% | Item count, validation, transaction, and database writes |
| Update status | 10% | Retry count, locks, and contention on the same order |

These percentages are only examples. Use logs/traces or anonymized production metrics to determine the real request mix. If you only benchmark cache-hit reads, the results will not reflect a system with database misses and data writes.

### Preserve Data Distribution

Do not record only the total record count. Describe payload size distribution, collection element counts, string lengths, cache hit ratio, null ratio, live object count, and data skew. A workload with 90% small requests and 10% very large requests can produce completely different tail latency than a workload where every request has the same average size.

If using production traces, remove tokens, personal information, secrets, and identifiers that could trace back to users. Retain technical characteristics such as size, frequency, ordering, and request correlation if needed for reproduction.

### Load Models: Closed-Loop vs. Open-Loop

- **Closed-loop:** the client sends the next request after the previous request completes. When the server slows down, the request generation rate automatically drops. This is useful for testing load by number of concurrent clients, but it can mask queueing and tail latency when the system is overloaded.
- **Open-loop:** the client issues requests at a preset arrival rate without waiting for the previous request to complete. This is suitable for testing the ability to handle a fixed arrival rate and detecting queue growth. You must monitor queued requests, drops, and timeouts.

When evaluating overload, consider coordinated omission: a client that measures only from when a request is actually sent may omit the time the request should have been sent while the client was delayed. Use a load generator that supports an arrival-rate model or record the intended send time so tail latency is not underestimated.

### Define Load Levels

A test plan may include:

1. **Smoke:** small load to confirm the test and data are valid.
2. **Normal:** typical traffic level.
3. **Peak:** commonly encountered peak load.
4. **Stress:** increase load beyond peak to find the saturation point.
5. **Soak:** sustain steady load over a long period to find memory leaks, queue accumulation, or degradation over time.

Do not ramp load straight to maximum from the start. Verify system stability at each step and clearly record start time, end time, and warm-up state.

## 4. Establish a Baseline

A baseline is the measurement result of the version considered the reference standard for comparison. A baseline must preserve configuration and environment details, not just a single throughput number.

At minimum, a baseline should record:

| Category | Information to Save |
|---|---|
| Source | Git commit, build ID, dependency lock/version, application configuration |
| Java runtime | Vendor, `java -version`, build/update, architecture, JVM flags |
| OS/container | OS/kernel, image digest, CPU model, allocated CPUs, memory limit, quota/throttling |
| JVM | Collector, `-Xms`, `-Xmx`, classpath/module path, agents, AOT cache state |
| Workload | Request mix, arrival rate, concurrency, dataset ID/checksum, payload distribution |
| Dependency | Database version/config, cache, broker, mock service, or remote dependency |
| Measurement | Warm-up duration, measurement duration, repetitions, load generator version |
| Results | Throughput, p50/p95/p99/max latency, error rate, CPU, RSS, heap, GC, queue depth |

Example of capturing the runtime and flags of a running JVM:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.uptime
```

`jcmd` must run on the same machine as the JVM and typically must use the same effective user/group that started the process. Available commands can vary across runtimes; check with `jcmd <pid> help`.

Do not just record `java -version` from the terminal of the person running the benchmark. The JVM inside a container, service manager, or build agent may be a different executable. Collect information from the exact process being measured.

## 5. Control the Environment to Reduce Noise

The following factors can make a run faster or slower unrelated to code changes:

- CPU being used by other processes, CPU frequency scaling, thermal throttling, or host oversubscription.
- A container with a CPU quota lower than the core count reported by the host; CPU throttling will not be visible if you only look at host utilization.
- Memory limits, swap, page faults, NUMA placement, Transparent Huge Pages, and machine memory pressure.
- Shared database/cache/network loaded by other workloads.
- Log level, metrics exporter, tracing agent, JFR profile, debugger, or antivirus.
- JIT compilation, class loading, cache warming, connection pool, and DNS lookup not yet stabilized.
- Different dataset, different cache state, different random seed, or changed request ordering.

Before each measurement run, verify the machine is not running heavy background tasks, containers have the same quota, dependencies are in an equivalent state, and no other rollouts are occurring concurrently. For important measurements, use dedicated machines or nodes and run versions in an interleaved/randomized order to reduce the impact of temperature, background load, and drift over time.

If production uses containers, benchmarks must also run in containers with equivalent CPU/memory limits. A measurement on a 32-core machine does not represent a pod limited to 2 CPUs.

## 6. Separate Cold Start, Warm-Up, and Steady State

The JVM needs time to start up, load classes, run the interpreter, JIT compile, create connection pools, and warm caches. Do not lump all phases into a single throughput number.

| Phase | Characteristics | How to Measure |
|---|---|---|
| Cold start | Fresh process, classes unloaded, caches/connections not created | Launch a fresh process; measure from a defined milestone to readiness or first completed request |
| Warm-up | JIT, profiles, and caches gradually stabilize | Send representative workload; record throughput/latency over time |
| Steady state | Metrics no longer show a significant trend of change | Measure in a fixed window after warm-up meets criteria |
| Shutdown | Close connections, flush, and stop process | Measure separately if shutdown time is a product requirement |

Do not pick warm-up based solely on a default number like “wait 30 seconds”. Track throughput, latency, and compilation/CPU until pre-defined stability criteria are met. Some applications have long-running workloads or growing caches without a clear steady state; in those cases, measure across realistic operational phases.

For cold start, each sample should start from a fresh process. Record whether page cache is warm or cold, whether the container image is already pulled, whether an AOT cache is created/read, and whether dependencies are ready. Do not compare a cold start with a warm cache against one freshly created.

For steady state, do not include startup time in throughput if the question is request performance after the system is ready. If the question is scale-out time, startup and readiness are the primary metrics.

## 7. Choose Metrics and Read Results

There is no single performance metric. At minimum, examine results across these groups:

| Metric | Meaning | Question to Answer |
|---|---|---|
| Throughput | Completed requests/operations per unit time | How much work can the system process? |
| p50 latency | Median response time | What is the experience of a typical request? |
| p95/p99 latency | Tail latency | How slow is a small fraction of requests? |
| Maximum latency | Slowest request in the measurement window | Are there severe outliers? |
| Error/timeout rate | Rate of unsuccessful requests | Is higher throughput being traded for errors? |
| CPU time/utilization | CPU resources consumed | Did processing cost decrease or hit throttling? |
| RSS/heap/live set | Process memory and live objects | Did footprint increase or are objects retained longer? |
| Allocation rate | Amount of objects allocated over time | Could GC pressure increase due to allocation? |
| GC count/pause/CPU | Number of GCs, stop times, and CPU spent on GC | How does GC affect latency and throughput? |
| Queue depth | Work waiting to be processed | Is the system accumulating a backlog? |

Do not report only average latency. Average can look good even when p99 is very bad. For user-facing systems, tail latency often determines timeouts and user experience. Record percentiles, the time window, and the sample count, because p99 calculated from a few dozen requests is not as reliable as p99 calculated from millions of requests.

When comparing throughput, keep error rate and latency within bounds. A system can increase completed requests by failing fast or dropping requests; that is not a useful improvement.

### Calculating Change

For higher-is-better metrics such as throughput:

\[
\text{Improvement (\%)} = \frac{B-A}{A} \times 100
\]

For lower-is-better metrics such as latency or CPU time:

\[
\text{Reduction (\%)} = \frac{A-B}{A} \times 100
\]

Where `A` is the baseline and `B` is the post-change result. Always record absolute values alongside percentages. Reducing p99 from 2 seconds to 1 second has a different operational meaning than reducing from 2 ms to 1 ms, even though both are 50%.

## 8. Repeat and Assess Reliability

A single run can be affected by JIT, GC, CPU scheduling, or dependencies. For comparative benchmarks:

1. Run warm-up and measurement using the same procedure.
2. Repeat across multiple independent forks/processes; with JMH, use `@Fork` to create a new JVM per fork.
3. Interleave or randomize baseline/candidate execution order to reduce drift effects.
4. Keep the same dataset, request mix, and measurement duration.
5. Report the distribution of results across runs, not just the best run.
6. Explicitly note outliers and reasons if discarding a run; never delete bad results simply because they do not fit the hypothesis.

For measurements with variance, use the median and confidence intervals or appropriate statistical methods. If two results overlap within the noise floor, do not conclude that one version is faster. A change smaller than measurement variance requires more samples or a lower-noise setup.

Do not run the baseline in the morning and the candidate in the evening on two different machines and compare them as a controlled experiment. If using the same machine is impossible, document hardware differences and run a control suite to estimate environmental impact.

## 9. Use JMH for Microbenchmarks

JMH handles several difficult aspects of JVM benchmarking: warm-up, forks, measurement iterations, result consumption, and harness generation. Do not write your own `System.nanoTime()` loop to time a small method if JMH can accurately model that workload.

Example NFC normalization benchmark:

```java
import java.text.Normalizer;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class NormalizerBenchmark {
    @Param({"Tiếng Việt", "a\u0306\u0301", "A full width: ＡＢＣ"})
    public String input;

    @Benchmark
    public String normalizeNfc() {
        return Normalizer.normalize(input, Normalizer.Form.NFC);
    }
}
```

The warm-up, measurement, and fork values in the example are illustrative starting points, not the right configuration for every benchmark. Increase durations when the workload has long compilation or GC phases, and check whether scores stabilize across iterations.

Several important rules:

- Return the benchmark result or use `Blackhole.consume()` so the result is not eliminated as dead code.
- Avoid constant inputs that JIT can constant-fold if real production uses varied data.
- Put test data in `@State`/`@Param` for deliberate control and reuse.
- Do not write a large loop inside the benchmark method to “increase measurement time”; that can change JIT behavior and skew result units.
- Use `@Fork` to isolate JIT profiles across runs; avoid benchmarking A and B consecutively in the same JVM where A's profile affects B.
- Run JMH from a standalone benchmark project with properly configured annotation processing; do not treat numbers from a debugger or IDE as official results.
- Read JMH output with error bars, score, unit, mode, and fork count; do not copy only a single number.

JMH supports throughput, average time, sample time, and single-shot time. Choose the mode matching your question. `SingleShotTime` can fit one-off/cold paths, yet still requires controlling forks and process state; it is not automatically equivalent to starting a complete application.

## 10. Create an End-to-End Application Baseline

A service load test needs the same client version, same workload, and same dependencies. Reference procedure:

1. Build the artifact from the baseline commit and save the checksum.
2. Launch on a container/VM with fixed CPU, memory, and runtime.
3. Wait for readiness and perform warm-up with the representative workload.
4. Run the load test at normal, peak, and stress levels.
5. Collect metrics in the same time window: throughput, p50/p95/p99, error rate, CPU, RSS, heap, GC, and queue depth.
6. Save JFR/GC logs if diagnostics are needed; record whether profiling was enabled during the run.
7. Stop the application, start a fresh process, and repeat under the same conditions.
8. Run the candidate with the same scenario; if possible, interleave baseline/candidate order.

Do not run a single load generator on the same small machine as the server if client CPU competes with server CPU. Monitor load generator resources and place it on a separate node when accurate measurement is required.

If a database or remote service is part of the measurement target, use the real dependency or an equivalent environment. Mocks can be useful to isolate service CPU, but they cannot replace end-to-end measurement when the real bottleneck is in I/O.

## 11. Collect Diagnostics with JFR and jcmd

JDK Flight Recorder (JFR) records timestamped events about the JVM, threads, CPU, allocation, GC, locks, and I/O. It is the right tool for finding root causes after a baseline reveals an abnormal metric.

### Record at Application Startup

```bash
java \
  -XX:StartFlightRecording=filename=baseline.jfr,settings=profile,dumponexit=true \
  -jar app.jar
```

`profile.jfc` collects more data than `default.jfc` and can have higher overhead. Oracle notes that fixed-time profiling recordings with default settings have under 2% overhead for most applications, but you should measure overhead on your own workload. Continuous recordings using default settings typically have very low impact and are suitable for retaining recent data to investigate incidents.

### Start a Recording on a Running JVM

```bash
jcmd <pid> JFR.start name=Performance settings=profile duration=5m filename=performance.jfr
jcmd <pid> JFR.check
```

After the recording completes:

```bash
jfr summary performance.jfr
jfr print --events jdk.ExecutionSample,jdk.CPULoad,jdk.ThreadCPULoad performance.jfr
```

You can open `.jfr` files with JDK Mission Control (JMC) to inspect hot methods, allocation, lock contention, GC, threads, and I/O. JMC is distributed separately and is not necessarily included in the JDK installer.

### Useful Events by Symptom

| Symptom | Events/Metrics to Inspect |
|---|---|
| High CPU | `jdk.CPULoad`, `jdk.ThreadCPULoad`, execution samples |
| Lock contention | `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait`, thread stack |
| Thread waiting or parked | `jdk.ThreadPark`, `jdk.ThreadSleep`, thread state |
| Slow network | `jdk.SocketRead`, `jdk.SocketWrite` |
| Slow file I/O | `jdk.FileRead`, `jdk.FileWrite` |
| GC affecting latency | `jdk.GCPhasePause`, allocation events, GC configuration |
| Virtual thread pinning | `jdk.VirtualThreadPinned` and associated stack trace |
| Increasing exceptions | `jdk.JavaExceptionThrow`, `jdk.JavaErrorThrow` |

Many Java Application duration events by default only record events longer than a threshold, typically 20 ms. Seeing no events does not prove there are no waits shorter than the threshold. You can lower the threshold when investigating a specific issue, but recording more events can increase overhead and recording size.

Do not enable Heap Statistics in JFR during normal latency measurements. This feature can trigger an old GC at the start and end of the recording, altering the measured pause times. Heap statistics is better suited for investigating live set or memory leaks.

## 12. GC Logs and JVM Environment

Unified Logging lets you inspect GC and safepoints in the same run:

```bash
java \
  -Xlog:gc*=info,gc+phases=debug,safepoint=info:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

When analyzing, inspect heap before/after GC, collection type, pause time, time-consuming phases, allocation pressure, and Full GCs. Distinguish GC cycle duration from stop-the-world pause duration; G1 performs significant concurrent work without stopping the application.

Do not conclude “GC is slow” solely from collection count. If pauses are low but GC CPU is high, concurrent work may be competing for CPU with application threads. If pauses are long but CPU time is low, check CPU throttling, safepoints, and the OS environment.

Do not change collectors or a batch of tuning flags right after seeing one pause. First identify which phase consumes time and whether the issue comes from live set, allocation rate, remembered sets, reference processing, heap limits, or the environment.

## 13. Reproduce Production Incidents

A production incident can only be reproduced when the conditions causing it are preserved. Build a controlled reproduction package:

- Exact application version and JDK/build.
- Runtime flags, container image, CPU/memory quota, and OS limits.
- Request mix, arrival rate, concurrency, payload sizes, and anonymized dataset.
- Required cache state, connection pool, thread count, and dependencies.
- Time window before, during, and after the incident appeared.
- Timestamp-synchronized metrics, logs, and JFR recordings.

Reproduce step by step:

1. Run the normal workload and confirm the baseline.
2. Increase a single suspected factor, such as concurrency or cache miss ratio.
3. Observe which metric changes first: queue depth, CPU, lock wait, I/O, allocation, or GC.
4. Repeat the scenario to confirm the phenomenon is reproducible.
5. Change one technical factor at a time and re-measure.

If real data is needed to reproduce, use a copy stripped of tokens, credentials, personal data, and customer data. Never place production secrets in benchmark files, command lines, logs, or repositories.

An issue that occurs only during peak hours may be caused by resource contention or request distribution, not a single method. Do not oversimplify the workload to the point of removing the root cause you need to find.

## 14. Performance Changes to Consider When Measuring on JDK 26

When comparing JDK 25 with JDK 26, note runtime changes that can affect results even when application code is unchanged:

### G1 Reduced Synchronization — JEP 522

JDK 26 improves G1 by reducing synchronization between application threads and GC refinement threads. The goal is to improve throughput and reduce write-barrier overhead, especially for workloads updating many object references. This is a finalized change, not preview, and requires no separate enabling flag.

When benchmarking:

- Verify both JDKs actually use G1 if the goal is measuring G1.
- Keep heap and workload equivalent in the controlled test.
- Record throughput, GC CPU, total pause, and request p99; do not look only at pauses.
- Choose data with reference mutation representative of the application; primitive-only workloads may not show benefits.

### G1 Default `GCTimeRatio` — 12 to 24

JDK 26 sets the default `-XX:GCTimeRatio=24` for G1. By the formula `1 / (1 + GCTimeRatio)`, this targets roughly 4% of time spent in GC for heap sizing heuristics. This is a heuristic target, not a hard limit guaranteeing GC always consumes at most 4% CPU.

Earlier JDKs typically used `12`, corresponding to roughly 7.7%. To isolate the impact of JEP 522, you can run a controlled pass with the same `GCTimeRatio` on both JDKs; then run another pass with defaults to reflect real upgrade behavior.

### AOT Object Caching — JEP 516

JDK 26 extends AOT object caching to work with any garbage collector, including ZGC. This improvement targets startup and warm-up by loading cached Java objects in a GC-agnostic manner. When measuring startup, clearly record whether an AOT cache was created and used. Do not compare a cached run against an uncached run and attribute the entire difference to JIT or GC.

### Initial Heap and Legacy Flags

JDK 26 removes the previous default value of `InitialRAMPercentage`; if initial heap is not specified, the JVM starts at the minimum possible heap. Therefore, cold startup and heap expansion behavior may differ from older JDKs if the application relied on defaults. Explicitly record `-Xms`, `-Xmx`, and actual flag values in the baseline.

`AggressiveHeap` and `MaxRAM` are marked deprecated in JDK 26. Do not use them as new tuning shortcuts. When heap control is needed, prefer explicit `-Xms`/`-Xmx` configuration and measure within actual container memory limits.

These changes are JDK 26 runtime behaviors. You do not need `--enable-preview` to use JEP 522 or JEP 516.

## 15. Baseline Record Template

Use the following template for each measurement. It can be stored in an internal benchmark system alongside artifacts and recordings:

| Field | Value to Record |
|---|---|
| Benchmark name / goal | Scenario name and hypothesis |
| Baseline commit / candidate commit | Git SHA and build ID |
| JDK vendor/build | E.g., vendor, `java -version`, update/build number |
| Runtime flags | `-Xms`, `-Xmx`, GC, agents, AOT cache, and other flags |
| Machine/OS/container | CPU model, OS/kernel, image digest, CPU quota, memory limit |
| Dependency | DB/cache/broker version, configuration, and dataset |
| Workload | Request mix, arrival rate, concurrency, payload distribution |
| Warm-up | How stability was determined and actual duration |
| Measurement | Repetition count, duration, execution order |
| Throughput | Value and unit |
| Latency | p50, p95, p99, max, and sample count |
| Errors | Error rate, timeouts, retries, and dropped requests |
| Resource | CPU, throttling, RSS, heap, allocation, queue depth |
| GC | Collector, count, pause, CPU, and GC logs |
| Diagnostics | JFR filename, GC log, timestamps, tool versions |
| Conclusion | Pass/fail, magnitude of change, and confounding factors |

Illustrative example results:

| Metric | Baseline | Candidate | Change |
|---|---:|---:|---:|
| Throughput | 8,000 req/s | 8,600 req/s | +7.5% |
| p50 | 18 ms | 17 ms | -5.6% |
| p95 | 65 ms | 61 ms | -6.2% |
| p99 | 180 ms | 205 ms | +13.9% |
| Error rate | 0.02% | 0.03% | Increased |
| CPU | 72% | 79% | Increased |

This example shows throughput increased while p99 and CPU worsened. You cannot claim the candidate is better if the service objective requires low tail latency and sufficient CPU headroom. Determine whether the trade-off fits the SLO and operational cost.

## 16. Common Mistakes When Setting Up Measurements

| Mistake | Consequence | Fix |
|---|---|---|
| Measure once and conclude | Result skewed by JIT, GC, or host noise | Repeat, use forks, and report the distribution |
| Compare two different machines | Hardware impact cannot be separated | Use the same machine or a hardware control suite |
| Skip warm-up | Mixes interpreter/JIT compilation with steady state | Separate startup, warm-up, and steady state |
| Measure only average latency | Hides tail latency | Record p50/p95/p99/max and sample count |
| Load generator slows down when server slows | Masks queueing and coordinated omission | Use open-loop/arrival-rate when testing fixed load |
| Benchmark a method with `System.nanoTime()` | Vulnerable to JIT optimizations, timer, and loop overhead | Use JMH with fork/warm-up/measurement |
| Measure only CPU without error rate | Throughput may rise due to drops or fast errors | Track success, error, timeout, and retry |
| Enable different profilers between versions | Inconsistent measurement overhead | Use identical instrumentation or measure overhead separately |
| Enable JFR Heap Statistics during latency runs | Can trigger old GCs at recording start/end | Disable Heap Statistics in latency benchmarks |
| Change multiple JVM flags at once | Cannot tell which flag caused the difference | Change one hypothesis-driven group and measure separately |
| Compare JDK 25/26 ignoring new defaults | Misattributes configuration change as regression | Record actual flags; run a control pass with identical flags |
| Fail to save commit and dataset | Results cannot be reproduced | Save SHA, checksum, configuration, and artifacts |

## 17. Hands-On Exercise

A Java service handles search requests and order writes. The team wants to upgrade the runtime from JDK 25 to JDK 26 and verify whether throughput increases without worsening tail latency.

**Requirements:**

1. Write the hypothesis, primary metric, and pass criteria before running.
2. Describe the request mix, payload distribution, dataset, and normal/peak/stress load levels.
3. Establish a baseline with the same commit, container image, CPU/memory quota, dependencies, and specific JDK 25 build.
4. Separate cold startup, warm-up, and steady state; explicitly note AOT cache state.
5. Collect throughput, p50/p95/p99, max, error rate, CPU, RSS, heap, allocation, GC, and queue depth.
6. Use JFR to inspect CPU hot methods, lock waits, socket/file I/O, or allocation pressure.
7. Use JMH to benchmark a string processing or data conversion method; use forks, warm-up, and measurement iterations.
8. Run the candidate on JDK 26 under the same conditions and save `VM.version`, `VM.command_line`, and `VM.flags`.
9. Create a control run with the same `GCTimeRatio` and heap if you want to separate JEP 522 impact from new defaults.
10. Analyze the case where throughput increases while p99 or error rate worsens; reach a conclusion against the SLO.

**Expected Outcomes:**

- A complete baseline that others can re-run.
- A workload representing realistic request mix and data distribution.
- Cold start, warm-up, and steady state reported separately.
- Results include multiple repetitions and show variance.
- Microbenchmarks use JMH; load tests use a harness matching the traffic model.
- JFR and GC logs are used to find root causes instead of guessing JVM flags.
- JDK 26 default differences are documented in comparisons.
- Conclusions are based simultaneously on throughput, tail latency, error rate, and resource cost.

## References

- [JDK 26 Troubleshooting Guide — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshoot-performance-issues-using-jfr.html): JFR, overhead, bottlenecks, GC, locks, and I/O diagnostics.
- [JDK 26 Diagnostic Tools](https://docs.oracle.com/en/java/javase/26/troubleshoot/diagnostic-tools.html): JFR/JMC, `jcmd`, runtime flags, thread dumps, and JVM diagnostics.
- [OpenJDK JMH — Java Microbenchmark Harness](https://github.com/openjdk/jmh): standalone benchmark setup guide, Maven archetype, and caveats when writing benchmarks.
- [JMH Samples](https://github.com/openjdk/jmh/tree/master/jmh-samples): examples of benchmark state, dead-code elimination, constant folding, forks, and warm-up.
- [JEP 522: G1 GC: Improve Throughput by Reducing Synchronization](https://openjdk.org/jeps/522): G1 changes in JDK 26.
- [JEP 516: Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516): AOT object caching and startup/warm-up impact across GCs.
- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): runtime changes, heap sizing, JEP 522, JEP 516, and deprecated flags.
- [Garbage-First Garbage Collector Tuning — Java SE 26](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-garbage-collector-tuning.html): G1 ergonomics, `GCTimeRatio`, and GC analysis.
- [JDK Flight Recorder Runtime Guide](https://docs.oracle.com/en/java/javase/26/troubleshoot/diagnostic-tools.html): continuous recordings, profile recordings, and managing recordings with `jcmd`.
