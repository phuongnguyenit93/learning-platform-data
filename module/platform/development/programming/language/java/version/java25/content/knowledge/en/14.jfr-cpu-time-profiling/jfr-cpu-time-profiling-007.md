# Recognizing Resolution Limits, Bias, and Overhead of an Experimental Feature

## 1. Context: what is CPU-time profiling in Java 25?

Java Flight Recorder (JFR) has method sampling mechanisms to locate CPU-intensive code regions. In Java 25, **JEP 509 — JFR CPU-Time Profiling (Experimental)** adds the `jdk.CPUTimeSample` event, using CPU-time sampling on **Linux** to capture thread stacks according to the amount of CPU time each thread has consumed.

This mechanism addresses a limitation of the traditional `jdk.ExecutionSample` event: `ExecutionSample` samples threads executing Java code, so it does not fully reflect intervals when threads execute native code. `CPUTimeSample` can sample threads in either **Java state or native state**, such as when a Java call enters a native method or the Foreign Function & Memory API.

Even so, this remains an **experimental feature**:

- Applies only to HotSpot on Linux supporting the required per-thread CPU timer mechanism; do not assume it works on Windows or macOS.
- The `jdk.CPUTimeSample` event is **disabled by default**. Operators must enable it explicitly in the recording.
- Results are statistical sampling data, not exact per-nanosecond CPU measurements for each method.
- Samples can be lost, fail stack capture, or experience safepoint bias; JFR provides events and fields to detect part of these cases.
- High frequencies increase signal generation, stack-capture request processing, event writing, and recording size.

This lesson focuses on **resolution, bias, and observation overhead** so learners know when results can be trusted, when additional data must be collected, and when to choose another tool.

**Version scope:** examples use JDK 25 JFR CPU-Time Profiling per JEP 509. This is an experimental feature, not a preview language feature; `--enable-preview` is not required. When running on another JDK or vendor build, verify the exact runtime's status and support.

## 2. How does CPU time differ from wall-clock time?

These two concepts answer two different questions.

- **Wall-clock time (elapsed time):** time elapsed from the start to the end of an operation, including waiting on I/O, locks, the scheduler, or thread parking.
- **CPU time:** time the CPU actually spends executing the thread. When a thread waits on a socket or is parked, its CPU time barely advances during that wait.

Example of a request:

```text
Request start
  ├─ Java computation:     8 ms CPU
  ├─ Database wait:       90 ms elapsed, ~0 ms CPU
  ├─ Native codec work:    5 ms CPU
  └─ Response assembly:    2 ms CPU
Request end

Approximate elapsed time: 105 ms
Approximate CPU time:      15 ms
```

These figures only illustrate the difference between the two quantities.

If the goal is to answer "why did the request take 105 ms?", a CPU-time profile only shows where threads consumed CPU; socket, monitor, park events, and business traces are needed to explain wait time. If the goal is "in which method is CPU being spent?", CPU-time sampling is better suited than wall-clock timing.

**Do not sum CPU time across multiple threads and compare it directly with request elapsed time.** Multiple threads can run in parallel across multiple cores; their summed CPU time can exceed actual elapsed time.

## 3. How does JEP 509 differ from `ExecutionSample`?

JFR includes several profiling-related events. Two events must be distinguished:

| Characteristic | `jdk.ExecutionSample` | `jdk.CPUTimeSample` |
|---|---|---|
| Sampling approach | Samples threads executing Java code | Per-thread CPU-time sampling |
| Threads running Java code | Yes | Yes |
| Threads running native code | Not covered by `ExecutionSample` | Can be sampled when thread is in native state |
| Platform | Standard JFR mechanism across supported platforms | Experimental, Linux-only in JDK 25 |
| Default | Configured in standard JFR continuous/profiling templates | `CPUTimeSample` event is disabled by default |
| Goal | Locate Java code appearing frequently in stack samples | Analyze CPU time with broader Java and native coverage |
| Limitations | Skips threads not running Java code | Still subject to bias, sample loss, stack-walk failure, and overhead |

`jdk.ExecutionSample` is not an exact measurement of CPU time; it samples threads running Java code. Oracle notes sampling results can be inaccurate when sample counts are low, and threads waiting on I/O, sleeping, or blocked on locks are not sampled.

`jdk.CPUTimeSample` adds sampling by CPU time and covers threads in native state, but it does not turn sampling into an exact count of every machine instruction. Nor does it replace a dedicated native profiler when detailed symbolization of C/C++ frames inside native libraries is needed.

### When should each type be used?

- Choose **ExecutionSample** when you need a standard Java CPU profile, cross-platform support, and no native-state coverage.
- Choose **CPUTimeSample** when running on Linux and investigating CPU usage spanning Java and native execution.
- Choose **JFR I/O/lock/park events** when elapsed time is high while CPU time is low.
- Choose an **OS profiler or native profiler** when more detailed native stacks/symbols are needed than JFR provides.
- Choose **JMH** for controlled microbenchmarks; do not use production sampling to compare two tiny computations.

## 4. Sampling mechanism and why it is Linux-only

JEP 509 uses the `SIGPROF` signal along with **per-thread CPU timers** on Linux. Timers are bound to each Java thread's CPU time rather than setting a single process-wide wall-clock interval.

When a thread consumes an amount of CPU time matching the sampling period, the system emits a sampling request. JFR handles the request, safely collects the stack via safe stack walking, and records a `jdk.CPUTimeSample` event.

```mermaid
flowchart TD
    A["Thread running on Linux"] --> B["Per-thread CPU timer"]
    B --> C["CPU time reaches sampling period"]
    C --> D["SIGPROF / sampling request"]
    D --> E["Enqueue request for thread"]
    E --> F["Cooperative stack walking"]
    F --> G["jdk.CPUTimeSample"]
    F --> H["failed / biased metadata"]
    E --> I["Dropped request"]
    I --> J["jdk.CPUTimeSamplesLost"]
```

Linux provides the per-thread CPU timer mechanism used by this implementation. Windows and macOS do not offer the same mechanism in the way JEP 509 implements it, so the feature in JDK 25 is restricted to Linux.

**Platform support does not mean every Linux environment behaves identically.** Kernel, container, operational permissions, CPU scheduling, and JVM distribution can all affect enablement and profiling quality. Always test on the exact target production image/host.

## 5. Resolution: `throttle` is not a per-method stopwatch

The `jdk.CPUTimeSample` event has a `throttle` setting. This setting supports two main forms:

- **Rate limit:** e.g., `500/s`, sets an upper bound on event emission rate.
- **CPU-time period:** e.g., `10ms`, requests sampling per interval of CPU time.

For instance, `10ms` is **CPU time**, not every thread emitting an event every 10 ms of wall-clock time. A thread sleeping for 1 second consumes no CPU and does not produce 100 samples merely because 1 second passed.

### 5.1. CPU-time period vs. real time

Suppose a thread runs continuously on CPU with a 10 ms period. In principle, that thread produces a sample after each corresponding CPU-time interval. If the thread runs for 2 ms and then waits 200 ms on a database, it has not consumed 10 ms of CPU to trigger the next sample.

For many threads running in parallel, each thread has its own CPU-time behavior. Therefore, do not translate a `10ms` setting directly into "100 events per second for the whole JVM." Event counts also depend on active thread count, CPU availability, rate caps, and sampler operation.

### 5.2. Rate-based throttle

If `500/s` is used, the sampler caps event emission at the chosen rate. The implementation may compute an effective sampling period based on active processors; consequently, the actual period can vary with load and the CPUs visible to the JVM.

The `samplingPeriod` field in the event records the actual CPU-time interval corresponding to that sample. During analysis, inspect this field rather than assuming all events are spaced by a fixed interval.

### 5.3. Limited resolution

A very short-running method may not appear in samples. This does not prove the method consumes no CPU; it may simply not have been sampled during the recording window.

Conversely, a method appearing many times in stacks does not mean every invocation was long. Sampling captures state at sampling instants rather than recording the duration of every call like a method-tracing event.

**Do not interpret sample counts as exact CPU nanoseconds.** Sample counts and sampling periods support relative estimation, not hardware counters or instruction-level CPU-time measurement.

## 6. Timer overrun and actual sampling period

A timer can experience overrun if the system cannot process signals at the requested cadence. In the Linux implementation, if a timer reports multiple unprocessed expirations, the effective sampling period is adjusted for the overrun count.

This means:

- Requested frequency and actual event frequency can differ.
- The `samplingPeriod` field may be larger than the desired throttle value.
- Increasing sampling rate does not guarantee linear growth in sample count.
- CPU load, thread count, time in native state, and stack-walking activity all affect request-handling capacity.

To compare two recordings, inspect the `samplingPeriod` distribution in both files. Do not compare raw sample counts when actual periods differ.

## 7. Safepoint bias and the `biased` field

JFR uses **cooperative sampling** per JEP 518 so stack walking happens safely at safepoints. This lowers the risk of reading inconsistent stacks, yet can introduce bias in when the stack is captured.

In some cases, the sampler cannot capture the top Java frame at the requested instant. The implementation may fall back to the top Java frame at a safepoint. `jdk.CPUTimeSample` includes the field:

- `biased = true`: the stack is potentially affected by safepoint bias.
- `biased = false`: the sample was not flagged as biased under this condition.

**Biased does not mean the sample is definitely wrong**, but it is a signal for the analyst to isolate or verify further. If a method appears heavily in the biased group, do not immediately conclude it is the primary CPU hotspot.

### How to analyze

1. Inspect total sample count.
2. Compute the percentage of samples with `biased = true`.
3. Compare top methods between the biased and non-biased groups.
4. If conclusions shift substantially when excluding biased samples, document the sensitivity.
5. Repeat recordings with an appropriate workload and throttle to verify stability.

Do not mechanically discard every biased sample. They still carry information, though they warrant lower confidence for pinpoint call-path attribution.

## 8. Stack-walk failure: the `failed` field

`jdk.CPUTimeSample` has a `failed` field indicating the sampler failed to capture a stack trace.

| Value | Meaning | Handling |
|---|---|---|
| `failed = false` | Stack trace was collected | Stack can be analyzed; still check `biased` |
| `failed = true` | Failed to capture stack trace | Do not attribute this sample to a specific method |
| Empty/null `stackTrace` when failed | No call path to classify | Count toward unresolved samples |

Do not ignore `failed` events and claim the profile accounts for all CPU time. If the failure rate is high, the per-method profile may be unrepresentative even if the recording holds many events.

Inspect simultaneously:

- Total `CPUTimeSample` count.
- Events with `failed = true`.
- Events with `biased = true`.
- Lost samples in `CPUTimeSamplesLost`.
- Distribution of `samplingPeriod`.

A profile with many samples yet high failure/loss rates can still yield misleading top-method conclusions.

## 9. Sample loss and `jdk.CPUTimeSamplesLost`

Alongside `jdk.CPUTimeSample`, JFR provides `jdk.CPUTimeSamplesLost` to record dropped samples.

Key information in this event:

- `eventThread`: thread associated with the sample loss.
- `lostSamples`: number of lost samples recorded for that thread.

Samples can be lost when the sampler cannot enqueue requests or drain the queue in time, for example due to a full queue or processing contention. This is a data-quality signal, not a CPU-hotspot event.

### How to read sample loss

Illustrative example:

```text
CPUTimeSample events:        80,000
CPUTimeSample failed:         1,200
CPUTimeSamplesLost total:       450
CPUTimeSample biased:         2,000
```

These numbers are not real benchmark results.

Distinguish:

- **Failed:** event was recorded without a usable stack trace.
- **Lost:** sampling request was not recorded as a normal event.
- **Biased:** stack trace captured, but potentially subject to safepoint bias.

These three states cannot be summed or interpreted as a single error type. They describe distinct issues during data collection.

If lost samples climb when raising throttle, the sampling rate may exceed processing capacity under the current workload. Lower the frequency, narrow the analysis scope if possible, or use a separate recording to verify.

## 10. Overhead: why does increasing sampling rate increase cost?

The CPU-time profiler does much more work than recording a timestamp:

1. Manages per-thread CPU timers and `SIGPROF` signals.
2. Creates a sampling request when a thread hits its CPU-time period.
3. Enqueues the request on a per-thread queue.
4. Performs safe stack walking.
5. Builds the JFR event, stores the stack trace, and writes data to the recording.
6. Tracks failed or lost samples.

When the throttle becomes denser, request and event counts increase. That can raise CPU overhead, lock/queue contention, JFR data volume, and perturbation of the measured workload.

### Factors that change overhead

| Factor | Possible impact |
|---|---|
| Smaller sampling period | Generates requests more frequently |
| Higher rate cap | Permits higher event emission |
| Many CPU-bound threads | More threads concurrently emit sampling requests |
| Deep/complex stack traces | Extra work storing and walking stacks |
| Frequent Java/native transitions | Can complicate stack capture |
| Queue contention or sample loss | Wastes processing work while data remains incomplete |
| Long recordings | Increases file size and storage cost |

No fixed overhead number applies to every application. Default JFR recording overhead cannot be used to assume the cost of enabling the experimental `CPUTimeSample` event with an aggressive throttle.

## 11. Enabling CPU-time profiling in a controlled manner

`CPUTimeSample` is disabled by default. On Linux with HotSpot JDK 25, enable it via command line:

```bash
java '-XX:StartFlightRecording:jdk.CPUTimeSample#enabled=true,filename=cpu-time.jfr,duration=60s' -jar app.jar
```

View top methods by CPU-time samples:

```bash
jfr view cpu-time-hot-methods cpu-time.jfr
```

Print events and sample loss:

```bash
jfr print --events jdk.CPUTimeSample,jdk.CPUTimeSamplesLost cpu-time.jfr
```

### 11.1. Choosing an initial throttle

Example setting a CPU-time sampling period:

```bash
java '-XX:StartFlightRecording:jdk.CPUTimeSample#enabled=true,jdk.CPUTimeSample#throttle=10ms,filename=cpu-time-10ms.jfr,duration=60s' -jar app.jar
```

Or capping the rate:

```bash
java '-XX:StartFlightRecording:jdk.CPUTimeSample#enabled=true,jdk.CPUTimeSample#throttle=500/s,filename=cpu-time-500.jfr,duration=60s' -jar app.jar
```

These values illustrate syntax, not optimal settings for every system. Start with a moderate period/rate, then increase granularity only when an unanswered question warrants it and overhead has been measured.

### 11.2. Checking JFR summary and event fields

```bash
jfr summary cpu-time.jfr
jfr print --events jdk.CPUTimeSample cpu-time.jfr
jfr print --events jdk.CPUTimeSamplesLost cpu-time.jfr
```

Check:

- Did the event actually appear?
- Is `samplingPeriod` close to the configured expectation?
- How many `failed` events occurred?
- What is the `biased` percentage?
- Did `CPUTimeSamplesLost` report any drops?
- Did the recording contain enough CPU-bound workload for analysis?

If events do not appear, confirm you are on Linux, using a supported HotSpot/JDK, the event is enabled, and the recording duration/workload are sufficient.

## 12. Designing experiments for overhead and stability

Do not conclude a feature has low overhead from a single run. Compare variants across identical application build, JDK, OS, CPU, container limits, and workload.

| Run | Configuration | Purpose |
|---|---|---|
| A | JFR baseline, `CPUTimeSample` off | Measure baseline performance |
| B | `CPUTimeSample` with coarse throttle | Measure low-cost profiling |
| C | `CPUTimeSample` with denser throttle | Observe relationship between rate and overhead |
| D | Standard `ExecutionSample` | Compare Java-only profile |
| E | `CPUTimeSample` with native-call workload | Evaluate value of native-state sampling |

Collect at least:

- Throughput.
- p50/p95/p99 latency.
- Process CPU and per-thread CPU.
- Recording size.
- Counts of `CPUTimeSample`, `failed`, `biased`, and `CPUTimeSamplesLost`.
- Distribution of `samplingPeriod`.

### A/B workflow

1. Run baseline with a fixed workload.
2. Rerun identical workload with `CPUTimeSample` at the initial throttle.
3. Compare throughput/latency and CPU overhead.
4. Increase throttle stepwise without altering multiple parameters at once.
5. Stop increasing if overhead or sample loss climbs sharply with little new insight.
6. Repeat each configuration enough times to avoid concluding from random noise.

Do not run baseline and profile on two machines with different CPU quotas, core counts, thermal states, or background loads and treat the difference as profiler overhead.

## 13. Reading results without over-concluding

### 13.1. Top method does not equal sole cause of the bottleneck

A method with many samples may be where CPU executes, yet the root cause can lie in a caller, input data, or repeated algorithm calls. Inspect the call tree and higher layers.

### 13.2. Zero samples does not mean zero CPU

A short, rare, or brief-window method might not get sampled. Extend recording duration or use a suitable repeating workload before drawing conclusions.

### 13.3. Sample count is not invocation count

`CPUTimeSample` is a snapshot upon sampling request. A method called millions of times for tiny durations may receive few samples; another method running one long loop may accumulate many samples despite a low invocation count.

### 13.4. Native-state sampling is not a full native profiler

JEP 509 allows sampling threads in native state, avoiding blind spots for native CPU usage. However, do not assume JFR stack traces provide complete C/C++ native symbols like a specialized native profiler. If C/C++ library symbolization is required, combine an OS/native profiler with matching symbols.

### 13.5. A CPU-time profile does not explain latency

If a request is slow waiting on a database, threads may consume almost no CPU during most of that interval. Correlate with `jdk.SocketRead`, `jdk.SocketWrite`, `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait`, `jdk.ThreadPark`, and business events.

## 14. When should you avoid enabling this experimental feature?

Do not enable `CPUTimeSample` simply to get "more metrics." Consider avoiding it when:

- The application runs on Windows/macOS or an unsupported runtime.
- You only need Java CPU hotspots and `ExecutionSample` already suffices.
- The system has strict latency requirements and profiler overhead has not yet been measured.
- Recordings must stay active for long spans without storage or sensitive-data policies in place.
- Sample loss/failure is so high that profiles are unrepresentative.
- You cannot reproduce workloads or compare against a baseline.
- The goal is measuring exact per-invocation CPU time or microbenchmarking tiny methods.

In production, start in staging or canary, set short durations, use a moderate throttle, verify event/loss fields, and compare with baseline. Expand scope only after understanding the actual cost.

Because this is an experimental feature, accept that settings, event metadata, or implementation details may change in future JDK releases. Do not build operational systems with brittle dependencies on internal event formats without a compatibility layer and JDK-upgrade testing.

## 15. Lab exercise: comparing `ExecutionSample` and `CPUTimeSample`

Build a sample application containing a Java computation block and a native call (if your test environment already has a safe native library). Run on Linux with JDK 25.

### Step 1 — Capture baseline

```bash
java -XX:StartFlightRecording=filename=baseline.jfr,duration=60s,settings=profile -jar app.jar
```

Inspect Java samples:

```bash
jfr view hot-methods baseline.jfr
```

### Step 2 — Enable `CPUTimeSample`

```bash
java '-XX:StartFlightRecording=settings=profile,jdk.CPUTimeSample#enabled=true,jdk.CPUTimeSample#throttle=10ms,filename=cpu-time.jfr,duration=60s' -jar app.jar
```

### Step 3 — Inspect CPU-time profile and sample quality

```bash
jfr view cpu-time-hot-methods cpu-time.jfr
jfr print --events jdk.CPUTimeSample,jdk.CPUTimeSamplesLost cpu-time.jfr
```

### Step 4 — Compare

Record:

| Metric | ExecutionSample | CPUTimeSample |
|---|---:|---:|
| Total samples | ... | ... |
| Samples in Java state | ... | ... |
| Samples in native state | Not covered under this event model | ... |
| Failed | No corresponding field | ... |
| Biased | No corresponding field | ... |
| Lost samples | No corresponding loss event for this mechanism | ... |
| Top methods | ... | ... |
| Recording size | ... | ... |
| Throughput/latency impact | ... | ... |

Do not compare raw sample counts as if both samplers shared the same period, scope, and cost. Compare by the question asked, sampling period, workload, and quality indicators.

### Step 5 — Experiment with changing throttle

Rerun with a lower throttle rate and a higher rate. Observe:

- How does sample count change?
- Is `samplingPeriod` as expected?
- Do `biased`, `failed`, or `lostSamples` rise?
- How do throughput/latency change?
- Do top methods remain stable across multiple runs?

**Completion criteria:** can explain why `CPUTimeSample` is Linux-only in JDK 25, distinguish CPU time from wall-clock time, read `samplingPeriod`, `biased`, `failed`, and `CPUTimeSamplesLost` accurately, and quantify overhead via controlled experiments.

## 16. Operational checklist

- [ ] Verified runtime is HotSpot JDK 25 on Linux with JEP 509 support.
- [ ] Understood `CPUTimeSample` is experimental and disabled by default.
- [ ] Did not confuse an experimental feature with a preview language feature; did not enable `--enable-preview` just for JEP 509.
- [ ] Decided whether a CPU-time profile or standard Java execution sampling is needed.
- [ ] Distinguished CPU time from wall-clock elapsed time.
- [ ] Selected an appropriate `throttle` and understood `10ms` is a CPU-time period, not a wall-clock interval.
- [ ] Checked actual `samplingPeriod` in the events.
- [ ] Checked `biased` without treating all stacks equally.
- [ ] Counted `failed` and `CPUTimeSamplesLost`.
- [ ] Did not convert sample counts into exact CPU nanoseconds or invocation counts.
- [ ] Tested native-state profiling on the exact target workload under investigation.
- [ ] Measured overhead against a baseline with identical workload.
- [ ] Monitored throughput, p95/p99, CPU, recording size, and sample loss.
- [ ] Did not use `CPUTimeSample` in place of distributed tracing, I/O profiling, or JMH.
- [ ] Verified feature behavior and event settings when upgrading JDK/vendor builds.
- [ ] Stored, shared, and protected recordings per system data policies.

### Official references

1. [JEP 509 — JFR CPU-Time Profiling (Experimental)](https://openjdk.org/jeps/509)
2. [JEP 518 — JFR Cooperative Sampling](https://openjdk.org/jeps/518)
3. [Oracle Inside.java — What's New for JFR in JDK 25](https://inside.java/2025/06/03/new-jfr-jdk25/)
4. [Oracle Java SE 25 — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
5. [Oracle Java SE 25 — The `java` Command and StartFlightRecording](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
6. [Oracle Java SE 25 — The `jfr` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html)
7. [OpenJDK JFR Event Reference for JDK 25 — CPUTimeSample and CPUTimeSamplesLost](https://sap.github.io/jfrevents/25.html)
8. [Java 25's New CPU-Time Profiler: The Implementation](https://mostlynerdless.de/blog/2025/07/30/java-25s-new-cpu-time-profiler-the-implementation-2/)
