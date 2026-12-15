# Configuring CPU Sampling and Collecting Recordings for Representative Workloads

**CPU-time profiling** helps identify which Java or native code is consuming CPU processing capacity. With Java 25, **Java Flight Recorder (JFR)** collects JVM/machine CPU load, per-thread CPU load, and stack trace samples while threads execute. By analyzing these samples alongside a representative workload, you can identify hot methods, CPU-intensive call paths, and differences across processing threads.

This lesson belongs to the **JFR Sampling** chapter of the **Java 25** module (JAVA_VERSION_JAVA25), under the topic **"Configuring CPU sampling and collecting recordings for representative workloads"**. It walks through choosing `default.jfc` or `profile.jfc`, starting/stopping recordings, designing a meaningful workload, reading `jdk.CPULoad`, `jdk.ThreadCPULoad`, `jdk.ExecutionSample`, and `jdk.NativeMethodSample` events, and verifying results with JDK Mission Control (JMC) and the `jfr` tool.

The examples use JFR built into JDK 25. Keep in mind that **sampling is a statistical method**: sample counts help estimate where the CPU spends most of its time, not exact CPU milliseconds for each method or each request.

## 1. CPU time, wall-clock time, and CPU load

When a request takes 800 ms, that does not mean the request's code consumed 800 ms of CPU. That span can include time spent waiting on a database, socket, lock, scheduler, GC, or queue.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Wall-clock time** | Elapsed time from the start to the end of an operation | Request takes 800 ms |
| **CPU time** | Time the CPU actually executes code for the thread/process | Thread uses 120 ms CPU during an 800 ms request |
| **CPU load/utilization** | Proportion of CPU capacity used over a measurement interval | JVM averages 75% CPU over 10 seconds |
| **CPU sample** | One stack sample of a running thread at the sampling instant | 240 samples for a call path in the recording |

Hypothetical example:

```text
Wall-clock: 800 ms
  CPU execution:        120 ms
  Waiting for DB:       420 ms
  Waiting for network:  150 ms
  Queue/lock/scheduler:  80 ms
  Other:                 30 ms
```

If a request is slow yet CPU load is low, optimizing loops or algorithms may not solve the primary issue. If CPU load is high and many samples cluster in one call path, investigate that code path first.

**JFR CPU profiling answers the question: "Which code was the thread running when it was sampled?"** I/O, monitor, park, and sleep events provide complementary evidence for time when threads are not running code.

## 2. Useful JFR events when analyzing CPU

Key events in JDK 25:

| Event | Information | Usage |
| --- | --- | --- |
| `jdk.CPULoad` | JVM and whole-machine CPU load over time | Determine whether the JVM is consuming heavy CPU or another process is occupying the machine |
| `jdk.ThreadCPULoad` | Per-thread CPU load, based on method sampling | Find threads executing heavily and likely to be hotspots |
| `jdk.ExecutionSample` | Stack samples of Java execution | Analyze methods, call trees, and hot methods |
| `jdk.NativeMethodSample` | Native method execution samples when enabled/supported | Investigate CPU spent in native code |

Supporting events for diagnosing other causes:

- `jdk.JavaMonitorEnter` and `jdk.JavaMonitorWait`: monitor/lock contention.
- `jdk.ThreadPark` and `jdk.ThreadSleep`: threads parked or sleeping.
- `jdk.SocketRead`, `jdk.SocketWrite`, `jdk.FileRead`, `jdk.FileWrite`: I/O durations.
- GC events: identify CPU and time impacted by garbage collection.

### JVM CPU load vs. whole machine

`jdk.CPULoad` helps distinguish:

| Observation | Interpretation to verify |
| --- | --- |
| High JVM CPU, high machine CPU | The application may be the primary source of CPU load |
| Low JVM CPU, high machine CPU | Other processes or activity outside the JVM may be consuming CPU |
| Low JVM CPU, high wall-clock latency | Inspect I/O, locks, queues, scheduler, and dependencies |
| High JVM CPU without increased throughput | Possible contention, retries, serialization, GC, or repeated work |

Do not draw conclusions from a single data point. Compare over time, across instances, and within the same workload window.

## 3. Choosing a recording template: `default` or `profile`

JDK 25 provides two common JFR templates:

| Template | Purpose | Usage |
| --- | --- | --- |
| `default.jfc` | Collects a predefined dataset with low overhead | Continuous recording and background observation |
| `profile.jfc` | Collects richer data, including events useful for profiling | Short-duration CPU investigation under a clear workload |

For CPU profiling:

- Use `profile.jfc` when you need more method samples and stack traces to find hot methods.
- Use `default.jfc` for continuous recordings or when minimal impact observation is needed.
- Do not enable every event simultaneously just to collect more data. Add events tailored to the question being investigated.
- Do not enable heap statistics just for CPU profiling; that option can trigger old GCs at the start/end of the recording and skew latency measurements.

Oracle notes that standard profiling recordings with default settings typically have under 2% overhead in most applications, though overhead varies by application and configuration. Measure overhead in your own environment rather than treating that figure as a guarantee.

## 4. Defining the question and workload before recording

A recording with many samples but an unrepresentative workload can still lead to misguided optimizations. Before starting, write down the specific questions to answer:

- Why did the p95 of `POST /orders` increase after the latest release?
- Which method consumes the most CPU when processing 1,000 items?
- Is one worker thread monopolizing CPU while the consumer backlog grows?
- Did JVM CPU rise due to JSON serialization, validation, database mapping, or native compression?
- Does increasing load scale CPU linearly, or does one call path become a bottleneck?

### Inventorying paths to cover

| Path | Load type | Profiling objective |
| --- | --- | --- |
| Startup → readiness | Startup | Find CPU work in framework initialization, class loading, and configuration |
| Catalog read | Frequent request | Find mapping, cache lookup, and serialization costs |
| Successful order creation | Core business flow | Find validation, pricing, inventory, and persistence costs |
| Rejected order creation | Error branch | Check if validation/exception mapping consumes unusual CPU |
| Event-processing consumer | Async | Find deserialization, handler, and retry costs |
| Batch/reconciliation | Background | Spot hot methods when processing high volume |

Choose paths based on telemetry, SLOs, frequency, and criticality. Do not hit only a health endpoint or run a single-method microbenchmark and use that recording to draw conclusions about the whole service.

### Keeping the workload reproducible

Record:

- Build/commit and dependency versions.
- JDK vendor/build, OS, CPU architecture, and container CPU quota.
- JVM flags, heap size, GC, classpath/module path, and agents.
- Dataset/seed, feature flags, cache state, and dependency configuration.
- Request mix, concurrency, arrival rate, think time, and duration.
- Number of warm-up iterations before starting the measurement window.

Use synthetic or approved data. There is no need to include payloads containing PII, tokens, or secrets in load scripts just to reproduce request shapes.

## 5. Choosing traffic mix and concurrency for a representative load

The workload should mirror how the application is actually used. For example, if normal traffic is 65% catalog reads, 25% order creations, and 10% status lookups, build a workload close to that mix rather than hitting all three endpoints equally.

| Scenario | Illustrative share | Count out of 1,000 requests |
| --- | ---: | ---: |
| Catalog read | 65% | 650 |
| Successful order creation | 25% | 250 |
| Status lookup | 10% | 100 |

These are illustrative numbers only. Replace them with measured traffic mixes or target test workloads.

Concurrency also shapes how CPU is used:

- **Low concurrency:** makes single-request CPU cost easy to see, but does not represent contention under load.
- **Near-production concurrency:** suitable for finding hotspots when the service handles concurrent requests.
- **Excessive concurrency:** can let queueing, context switching, throttling, and contention dominate results, diverging from real workloads.
- **Stepped load:** helps identify the point where throughput stops rising even as CPU stays high.

Do not simply push request rate until CPU hits 100%. Use multiple load levels meaningful to your SLOs and record which load level was analyzed.

## 6. Warm-up, steady-state, and recording duration

JVM behavior changes after startup: classes are loaded, JIT compiles hot methods, business caches warm up, and connection pools are established. If a recording only covers the first few seconds, the results may reflect startup rather than steady-state.

```mermaid
flowchart LR
    A["Start application"] --> B["Wait for readiness"]
    B --> C["Warm-up workload"]
    C --> D["Start CPU recording"]
    D --> E["Representative steady-state load"]
    E --> F["Stop / dump recording"]
    F --> G["Analyze samples and compare"]
```

| Phase | What to do | Notes |
| --- | --- | --- |
| Startup | Start application and dependencies | Measure separately only if the question is about startup |
| Readiness | Wait until the app is ready to serve load | Record the readiness timestamp |
| Warm-up | Run a representative request/message mix | Exclude this phase from steady-state conclusions unless intended |
| Profiling window | Capture recording under stable load | Long enough to collect samples for critical paths |
| Cool-down | Ramp down or stop load after measurement window | Preserve end timestamp and system state |

No single recording duration fits every application. A 5-minute window may suffice to start an investigation, while rare code paths or fluctuating workloads may require longer. Check sample counts, coverage of required paths, and stability across runs.

## 7. Starting profiling from the command line

For an application launched from a JAR, you can start a 5-minute recording using the `profile` template:

```bash
java \
  -XX:StartFlightRecording:filename=cpu-profile.jfr,duration=5m,settings=profile,dumponexit=true \
  -jar shop-service.jar
```

Meaning:

- `filename`: output path of the recording file.
- `duration=5m`: limits the recording window.
- `settings=profile`: selects the profiling template bundled in `JAVA_HOME/lib/jfr`.
- `dumponexit=true`: writes the recording to file when the JVM exits.

If the application runs continuously and you do not want to restart it, use `jcmd` to attach to the running JVM:

```bash
jcmd -l
jcmd <pid> JFR.start \
  name=cpu-profile \
  settings=profile \
  duration=5m \
  filename=/secure/recordings/cpu-profile.jfr
```

Replace `<pid>` with the actual PID. `jcmd` must run on the same host as the JVM and under the matching effective user/group of that process. Keep the file path in a directory with appropriate permissions because recordings may contain internal details.

Check active recordings:

```bash
jcmd <pid> JFR.check name=cpu-profile verbose=true
```

To dump a snapshot while the recording continues running:

```bash
jcmd <pid> JFR.dump \
  name=cpu-profile \
  filename=/secure/recordings/cpu-profile-snapshot.jfr \
  maxage=5m
```

`JFR.dump` does not stop the recording. To stop and write the final file:

```bash
jcmd <pid> JFR.stop \
  name=cpu-profile \
  filename=/secure/recordings/cpu-profile-final.jfr
```

Do not call `JFR.stop` without `filename` if you want to keep the data; in JDK 25, without a destination file, recording data is discarded.

## 8. Tuning the sample interval only when truly needed

JFR event settings can be adjusted by event name and setting. For instance, `jdk.ExecutionSample#period` sets the sampling interval for execution samples when supported by the event:

```bash
jcmd <pid> JFR.start \
  name=cpu-profile-focused \
  settings=profile \
  duration=3m \
  filename=/secure/recordings/cpu-focused.jfr \
  jdk.ExecutionSample#period=10ms
```

This is a concrete configuration example, not a mandatory recommendation for every application. Before changing the interval:

- Inspect available event settings with `jfr metadata` or `JFR.check verbose=true`.
- Keep template and interval identical when comparing baseline and candidate.
- Reduce the interval only when higher resolution is needed and overhead has been measured.
- Do not assume denser sampling always yields more accurate conclusions; recording cost and data volume also increase.
- If sample counts remain too low, increase recording duration or improve workload coverage before tweaking multiple settings.

If you need a persistent configuration, copy an existing template and create a custom `.jfc`; do not modify `default.jfc` or `profile.jfc` shipped with the JDK directly.

## 9. Reading recordings with `jfr` and JDK Mission Control

Start with a summary:

```bash
jfr summary cpu-profile.jfr
```

Print key CPU events:

```bash
jfr print \
  --events jdk.CPULoad,jdk.ThreadCPULoad,jdk.ExecutionSample,jdk.NativeMethodSample \
  --stack-depth 20 \
  cpu-profile.jfr
```

`jfr print` is useful for inspecting events and stack traces, though output can be very large. For interactive analysis, open the file in **JDK Mission Control (JMC)**:

1. Open the recording in JMC.
2. Review **Automated Analysis Results** and the CPU overview.
3. Open the **Code** group and check **Hot Methods** to identify methods appearing frequently in samples.
4. Use **Call Tree** to see where hot methods are called from and which business flows they belong to.
5. Check **Threads** and **CPU usage** to determine which threads are running heavily.
6. Correlate with GC, monitor, park, socket/file I/O, and exception events.

JMC is a separate tool and is not necessarily bundled with the JDK. Choose a JMC version compatible with the JDK/recording being analyzed.

## 10. Understanding Hot Methods and Call Tree properly

Suppose a recording has 10,000 execution samples. If a method appears at the top frame in 2,000 samples, that indicates the method or related call path represents a major share of the sampled points.

**Do not interpret 2,000 samples as exactly 20% of process CPU time.** Sample distribution is a statistical estimate; results depend on duration, sample interval, active threads, and workload during the recording.

| Signal | How to read it | Next investigation step |
| --- | --- | --- |
| A method tops Hot Methods | May be a direct hotspot or called frequently | Open Call Tree, inspect callers and inputs |
| Several child methods appear together | A larger call path may be consuming CPU | Examine the overall subtree instead of optimizing a single method |
| One thread has high CPU load | That thread is executing heavily | Identify worker/request type and the work it processes |
| Multiple threads have high CPU load | Parallel load or CPU saturation | Compare against available CPUs and throughput |
| Prominent native samples | Part of the time is spent in native code | Inspect JNI, compression, crypto, regex/native libraries, and related settings |
| Low CPU yet slow requests | Not necessarily a CPU bottleneck | Check sockets, file I/O, locks, queues, and dependencies |

### From hot method to root cause

Do not optimize a method merely because it tops the list. Check:

- How many times is it called per request/job?
- Is it repeatedly allocating objects or copying data?
- Is it processing larger inputs than expected?
- Is it inside a loop, serialization, validation, or conversion?
- Is contention or retry causing the same work to run multiple times?
- Can work be reduced at the caller or via a different data structure?

A method with tiny per-call cost invoked millions of times may deserve higher priority than a slow method invoked once at startup.

## 11. CPU sampling does not measure wait time

JFR method sampling gathers data from threads **actively executing code**. Threads waiting on I/O, sleeping, or blocked on locks are generally not sampled as running execution. Therefore, a thread with few execution samples does not mean it has no impact on latency.

| Signal | Events to inspect | Action |
| --- | --- | --- |
| CPU-bound | `jdk.ExecutionSample`, `jdk.ThreadCPULoad`, `jdk.CPULoad` | Optimize algorithm, call frequency, allocations, or parallelization |
| Monitor contention | `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait` | Shrink critical sections, lock scope, or shared mutable state |
| Thread parked | `jdk.ThreadPark` | Inspect queues, executors, synchronization, and backpressure |
| Socket wait | `jdk.SocketRead`, `jdk.SocketWrite` | Inspect network/dependencies/connection pools |
| File I/O | `jdk.FileRead`, `jdk.FileWrite` | Inspect storage, buffering, and I/O sizes |
| GC pause | GC phase/pause events | Inspect allocation rate, heap pressure, and GC behavior |

Oracle notes that many Java Application duration events are recorded by default only when duration exceeds 20 ms. Very short I/O or lock waits may not appear in default recordings. Lower thresholds only when testing a specific hypothesis, limit the recording window, and watch overhead.

## 12. Limitations of CPU sampling

| Limitation | Consequence | How to reduce skew |
| --- | --- | --- |
| Low sample count | Unstable method distribution | Increase duration or controlled run count |
| Unrepresentative workload | Hot methods reflect the test script rather than production | Base request mix and concurrency on telemetry |
| Different sampling intervals | Raw sample counts cannot be compared directly | Keep identical settings/intervals for A/B tests |
| Very short or rare methods | May not show up in samples | Repeat workload appropriately; combine with targeted benchmarks/tests |
| Waiting threads | Do not appear as CPU execution samples | Inspect I/O/lock/park events alongside |
| Native execution | Java execution samples may be insufficient | Inspect native samples if enabled and OS tools as needed |
| JIT and warm-up | Startup profile differs from steady-state | Separate warm-up from measurement window or measure separately |
| CPU throttling/container quota | CPU load and throughput constrained by runtime | Record container limits, CPU quota, and host contention |
| Virtual threads | Number of virtual threads does not equal threads consuming CPU | Combine CPU samples with request traces, scheduler, and virtual-thread events |

Do not compare raw sample counts between two recordings with different durations, sample periods, request counts, or concurrency. To compare, use the same environment and configuration, repeat across multiple runs, and correlate with throughput and latency.

## 13. A/B workflow before and after optimization

A reliable approach:

1. Pick one performance question and one or a few critical paths.
2. Fix the build, JDK, JVM flags, OS/container limits, dataset, and dependency state.
3. Run the same warm-up for baseline and candidate.
4. Capture recordings with the same template, interval, and duration.
5. Run the same workload mix, concurrency, and arrival rate.
6. Collect throughput, p50/p95/p99, error rate, CPU load, GC, and sample distribution.
7. Change one major factor at a time to understand causation.
8. Repeat several runs and compare medians/variance rather than concluding from a single run.
9. Verify whether the change improves SLOs or merely shifts cost elsewhere.

Example results table:

| Metric | Baseline | Candidate | Notes |
| --- | ---: | ---: | --- |
| Throughput | Not measured | Not measured | Same input load |
| JVM CPU load | Not measured | Not measured | Compare under identical container quota |
| Request p95 | Not measured | Not measured | Keep identical data/dependencies |
| Request p99 | Not measured | Not measured | Check tail latency |
| Error rate | Not measured | Not measured | Do not trade off correctness |
| Hot method share | Not measured | Not measured | Compare under identical sample settings |
| GC pause/CPU | Not measured | Not measured | Check for shifted cost |

Do not enter predicted numbers into an experimental report. Keep recording files, workload versions, launch commands, and metadata so results remain reproducible.

## 14. Common mistakes in CPU profiling

**Running only health checks.** Health checks do not exercise critical paths. Run realistic business workloads.

**Recordings too short.** Too few samples cause hot methods to shift wildly across runs. Extend duration or ensure paths are invoked sufficiently.

**Using `profile.jfc` continuously in production without measuring overhead.** The profile template collects more data and can raise overhead. Use default for background observation and profile for short diagnostic windows.

**Treating sample counts as exact CPU milliseconds.** Samples are statistical. Verify against CPU load, throughput, OS metrics, and repeated runs.

**Confusing wall-clock with CPU time.** Slow requests caused by database/locks will not be fixed by optimizing unrelated CPU methods.

**Not separating warm-up from steady-state.** JIT compilation and cache state can make startup profiles differ from steady-state profiles.

**Comparing recordings with different settings.** Sample counts cannot be compared directly if templates, intervals, or durations differ.

**Enabling heap statistics in a CPU benchmark.** Heap statistics can induce extra old GCs and distort latency measurements.

**Failing to record environment details.** Differing JDK builds, CPU quotas, GCs, JVM flags, and workloads can render results incomparable.

## 15. Lab exercise: CPU profiling for `shop-service`

### Scenario

A Java 25 service handles catalog and orders. After an upgrade, JVM CPU rises as order-creation load increases, and p95 latency also climbs. The team needs to determine whether the cost lies in validation, pricing, serialization, persistence, or the background consumer.

### Tasks

1. **Define workload:** extract request mix, concurrency, and latency from authorized telemetry.
2. **Select critical paths:** catalog read, successful order creation, validation failure, and the `OrderCreated` consumer.
3. **Prepare fixtures:** create synthetic data with a fixed seed, keeping database/cache state reproducible.
4. **Choose template:** use `profile` for a short profiling window; do not enable heap statistics.
5. **Warm-up:** run the workload before beginning the steady-state measurement window.
6. **Capture recording:** run `StartFlightRecording` or `jcmd JFR.start` for 5 minutes as an initial trial.
7. **Verify events:** use `jfr summary` and `jfr print` to check CPU events and sample counts.
8. **Analyze:** open JMC and inspect CPU load, thread load, Hot Methods, and Call Tree.
9. **Classify bottleneck:** determine whether it is CPU-bound or I/O/lock/GC-bound using the relevant events.
10. **Propose a change:** select one evidence-backed call path or method, state the hypothesis, and describe expected impact.
11. **A/B test:** run baseline/candidate with identical workload and recording settings.
12. **Hand off:** store access-controlled recordings, commands, workload manifest, and comparison report.

### Report template

| Item | Value | Status |
| --- | --- | --- |
| JDK vendor/build | Not recorded | Not checked |
| Application build/commit | Not recorded | Not checked |
| OS/CPU/container quota | Not recorded | Not checked |
| JVM flags/GC/heap | Not recorded | Not checked |
| Workload mix/concurrency | Not defined | Not checked |
| Warm-up and profiling duration | Not measured | Not checked |
| JFR template/interval | Not recorded | Not checked |
| JVM/machine CPU load | Not measured | Not checked |
| Thread CPU load | Not measured | Not checked |
| Hot methods/call tree | Not analyzed | Not checked |
| I/O/lock/GC evidence | Not analyzed | Not checked |
| Baseline/candidate metrics | Not measured | Not checked |

### Completion criteria

- Can explain how CPU time differs from wall-clock time and CPU load.
- Can select `profile.jfc` or `default.jfc` based on the objective.
- Can capture a recording with a representative workload and sufficient sample count for analysis.
- Can read `jdk.CPULoad`, `jdk.ThreadCPULoad`, and execution samples.
- Can distinguish CPU-bound from I/O/lock/GC-bound behavior.
- Does not treat sample counts as absolute CPU time measurements.
- Runs A/B profiling under identical conditions and bases conclusions on measured data.

## References

- [Oracle JDK 25 — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html): CPU load, thread CPU load, method sampling, Hot Methods, Call Tree, and overhead.
- [Oracle JDK 25 — The jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `JFR.start`, `JFR.check`, `JFR.dump`, `JFR.stop`, and recording options.
- [Oracle JDK 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:StartFlightRecording`, `settings=default/profile`, and recording duration.
- [Oracle JDK 25 — The jfr Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): `jfr summary`, `jfr print`, event filters, and recording inspection.
- [Java SE 25 — jdk.jfr package summary](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html): event settings, `period`, `stackTrace`, and recording configuration.
- [Oracle JDK 25 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html): JFR and JDK Mission Control in profiling/diagnostics workflows.

**Conclusion:** CPU profiling with JFR is effective when **the question is clear, the workload is representative, and the recording configuration is consistent**. Use `profile.jfc` for short investigation windows and `default.jfc` for background observation; combine CPU load, thread load, execution samples, and I/O/lock/GC events to isolate causes. Analyze Hot Methods and Call Tree to locate CPU-expensive call paths, then confirm via A/B testing under identical conditions. Always treat sample counts as statistical evidence rather than absolute CPU time.
