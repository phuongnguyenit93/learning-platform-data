# Impact of Sampling Mechanisms on Stack Traces and Hotspot Identification

> **Chapter:** JFR Sampling  
> **Module Scope:** `JAVA_VERSION_JAVA25` — practicing applicable modern Java capabilities, where JDK Flight Recorder (JFR) supports observing performance, CPU, threads, GC, and runtime behavior to evaluate Java 25 applications.  
> **Objective:** Understand stack trace sampling mechanisms, the impact of sampling period and stack depth, how to read call trees and hot methods, limitations when inferring hotspots, and when to use CPU-time profiling or instrumented method tracing.  
> **Update Milestone:** Java 25 (JEPs 518, 509, 520) and JFR-related changes in JDK 27. This lesson uses current JFR tools only; do not follow legacy JFR guides requiring commercial feature flags or obsolete diagnostic options.

When a Java application is slow, a common question is: **which method is consuming time, along which call path, and on which thread?** JFR answers this using multiple data sources. A major source is **execution sampling**: the JVM periodically records stack traces of threads running Java code. By aggregating many samples, we can see which methods appear frequently on stacks and likely consume most CPU time.

Sampling has the advantage of not inserting counters into every method call. However, it is a statistical measurement: each sample is only a snapshot at one instant. Thus, sample count is not invocation count, a stack trace is not a log of every call, and very short methods may never appear in a recording.

Java 25 further improves how JFR captures stacks via **JEP 518 — JFR Cooperative Sampling**, and adds **JEP 509 — JFR CPU-Time Profiling** (experimental, Linux) and **JEP 520 — JFR Method Timing & Tracing**. Understanding the role of each mechanism helps you choose appropriate data rather than treating a flame graph as an absolute measurement.

## 1. What Does Sampling Record?

During an execution sample, JFR captures a stack snapshot of a thread executing Java code. The stack shows the active method and the callers leading to that point.

For example, one sample might show a call path:

```text
com.acme.order.OrderService.calculateTotal()
  com.acme.order.OrderController.create()
    org.springframework.web.servlet.FrameworkServlet.doPost()
      ...
```

If `calculateTotal` appears across many samples from many requests, it is a signal worth investigating. However, a sample records only **methods active at the sampling instant**, not every method invoked before or after that moment.

Key JFR events:

| Event | Data | Used For |
|---|---|---|
| `jdk.ExecutionSample` | Stack snapshot of a thread running Java code | Identifying hot methods, call trees, and flame graphs |
| `jdk.NativeMethodSample` | Snapshot of a thread in native code | Supplementing insight into native execution on supported configurations/runtimes |
| `jdk.CPUTimeSample` | CPU-time sample, potentially covering Java and native code | More accurate CPU-time analysis on Linux; experimental as of JDK 25 |
| `jdk.ThreadCPULoad` | Estimated CPU load per thread | Identifying CPU-consuming threads; combined with method samples |
| `jdk.CPULoad` | JVM and machine CPU load | Distinguishing whether the JVM is CPU-busy or another process is consuming host CPU |

In this lesson, `jdk.ExecutionSample` is the foundation for learning sampling and stack traces. `jdk.CPUTimeSample` and method tracing are used to explain cases where execution sampling alone is insufficient.

### How Does Sampling Differ from Duration Events?

- **Sampling:** captures stacks at discrete instants; suited for finding hot code in longer workloads.
- **Duration events:** record an event with start/end times, such as socket reads, monitor waits, or file I/O; suited for finding wait times.
- **Method tracing:** uses instrumentation to record executions of selected methods; suited for deep inspection of specific methods at the cost of higher overhead than sampling.

Do not use execution samples to conclude that a thread was blocked for a long time. Threads waiting on I/O, sleeping, or waiting on locks are typically not sampled by `jdk.ExecutionSample`.

## 2. JEP 518: How Cooperative Sampling Improves Stack Traces

Previously, asynchronously capturing the stack of a running thread posed two competing demands:

1. The stack must be in a safe state for the JVM to walk frames and read metadata.
2. Samples must represent the actual executing location rather than skewing toward points near safepoints.

A **safepoint** is a location/state where the JVM can safely pause threads to perform runtime work. If stacks are captured only at safepoints, samples can suffer from **safepoint bias**: code points with safepoints are recorded more readily than others. Trying to walk stacks at arbitrary locations risks encountering unsafe frames or incomplete metadata.

**JEP 518 — JFR Cooperative Sampling** improves this by having the sampler and the sampled thread cooperate. JFR performs stack walking at safepoints while reducing safepoint bias so samples better reflect actual execution. The result is more stable sampling and lower risk when reading stacks asynchronously.

This does not mean every code location is sampled with strictly equal probability. Sampling remains statistical; cooperative sampling **reduces bias** rather than turning a recording into a complete trace of every instruction or method call.

### Practical Impact on Stack Traces

| Aspect | Significance of Cooperative Sampling |
|---|---|
| Stack reading safety | Stack walking is restricted to safe JVM states |
| Stability | Reduces risk of errors from walking stacks without valid metadata |
| Safepoint bias | Reduces the tendency for samples to cluster near safepoints |
| Representativeness | Samples better reflect execution points, though still an estimate |
| Hot method identification | Call trees/flame graphs rest on firmer ground across many samples |

JEP 518 is integrated into JDK 25. It is an internal JFR mechanism improvement, not a preview API requiring `--enable-preview`.

## 3. Sampling Period Affects Granularity and Hotspot Visibility

**Sampling period** is the configured interval between samples. For `jdk.ExecutionSample`, JDK 25 commonly configures:

| JFR Configuration | `jdk.ExecutionSample` Period | Goal |
|---|---:|---|
| `default.jfc` | 20 ms | Continuous recording, lower data volume |
| `profile.jfc` | 10 ms | Short-term profiling, finer detail |

Exact values can vary by JDK distribution or custom configuration files. Inspect `JAVA_HOME/lib/jfr/default.jfc` and `profile.jfc` on your target runtime to confirm exact settings.

### Short Periods

For example, 5 ms instead of 20 ms:

- More opportunity to capture short methods or branches that run briefly.
- Call trees can be more detailed due to higher sample counts.
- Recording file size and event count increase.
- Sampling, stack walking, and processing costs may rise; benchmark on real workloads.

### Long Periods

For example, 50 ms:

- Fewer events, smaller files, and generally lower overhead.
- Short-lived methods may not appear in samples at all.
- Hotspots can still be identified if the workload is steady and a method dominates time.
- Harder to analyze brief load bursts or rapidly fluctuating workloads.

### Illustration of Missing Short Methods

Suppose a method runs for only 2 ms, while samples are taken every 20 ms. If that method does not happen to be executing at the sampling instant, the recording may miss it. If the method runs thousands of times and accumulates substantial total time, the probability of appearing in samples increases.

```mermaid
flowchart TD
    A[Choose sampling period] --> B{Workload to observe}
    B -->|Long-running hot methods| C[Moderate period may suffice]
    B -->|Short methods / bursty load| D[Consider shorter period]
    C --> E[Measure overhead and check sample count]
    D --> E
    E --> F[Read call tree and correlate metrics]
    F --> G[Do not treat sample count as call count]
```

**Do not set the shortest possible period just to gather more data.** The goal is collecting enough samples to spot trends at an acceptable overhead. Start with `profile.jfc` for a short duration, then adjust the period only for specific questions.

## 4. Sample Count Is Not Method Call Count

This is the most common misinterpretation when inspecting hot methods.

Suppose a recording has 10,000 execution samples. One method appears in the top frame of 4,000 samples. We can say this method accounts for roughly 40% of samples in the collected dataset, but **we cannot say the method was called exactly 4,000 times**.

A method might:

- Be called 10 times, taking 1 second each, and appear in many samples.
- Be called 1 million times, taking 1 microsecond each, and barely appear.
- Run across multiple threads, each with its own stack samples.
- Be inlined by the JIT compiler, making frame representation differ from the source-level call graph.

Sample counts help estimate relative execution time across sampled threads, not exact invocation counts.

### Interpretation Example

| Method | Sample Count | Share of 10,000 Samples | Reasonable Interpretation |
|---|---:|---:|---|
| `calculateHash` | 4,000 | 40% | Likely a CPU hotspot worth investigating |
| `parsePayload` | 2,500 | 25% | Contributes significantly to sampled execution time |
| `validateRequest` | 1,000 | 10% | Potentially optimizable, but check call paths and business requirements |
| Other methods | 2,500 | 25% | Remaining portion of the workload |

Do not conclude `calculateHash` was called 4,000 times. To obtain actual call counts, use appropriate instrumentation/counters or targeted method timing events.

## 5. How Deep Are Stack Traces? Role of Stack Depth and Frame Metadata

JFR records stack traces as frames. Each frame can provide:

- Method and declaring type.
- Line number if metadata permits.
- Bytecode index (BCI).
- Frame type, such as interpreted, JIT compiled, or inlined.

JFR has a **default stack depth of 64 method calls**. If a stack is deeper, lower frames may be truncated. You can change this at JVM startup:

```bash
java -XX:FlightRecorderOptions:stackdepth=96 \
  -XX:StartFlightRecording:settings=profile,duration=60s,filename=profile.jfr \
  -cp app.jar com.acme.Main
```

Increase stack depth only when recordings show truncated stacks and the deeper frames are genuinely required for diagnosis. Values above 64 can increase overhead and degrade performance; do not raise it arbitrarily in production.

### Inlining and Frames Under JIT

The JIT compiler can inline a method into its caller for optimization. During analysis, some frames may appear as inlined frames. Therefore:

- Stack traces do not always match debugger call stacks at every instant.
- A method not appearing as a standalone frame does not prove it was not called.
- Inspect frame type, BCI, and line number when reading samples.
- If missing frames are suspected due to depth limits, verify the stack depth setting before concluding sampling failed.

### Enabling Stack Traces for Events

Events have a `stackTrace` setting. Standard profiling JFR configurations enable stack traces for relevant events; custom `.jfc` files may disable them to reduce volume. If an event is present but lacks stacks, check that event's settings rather than just raising stack depth.

## 6. Reading Hot Methods, Call Trees, and Flame Graphs

A sample typically contains a chain of methods from the executing point up through callers. When aggregating many samples:

- **Hot methods:** groups samples by method to show which methods appear most often.
- **Call tree:** groups by caller/callee relationships, revealing paths leading into hotspots.
- **Flame graph:** visualizes stack samples with width proportional to sample count; wider bars indicate more samples.

Example hypothetical call tree:

```text
OrderController.createOrder                         100%
  OrderService.create                               100%
    PricingService.calculate                         65%
      TaxCalculator.calculate                        45%
      DiscountEngine.apply                           20%
    InventoryService.reserve                         25%
    AuditService.write                               10%
```

How to read it:

- `PricingService.calculate` appears in 65% of samples in this branch.
- `TaxCalculator.calculate` is part of pricing and accounts for 45% of total tree samples.
- `InventoryService.reserve` accounts for 25% as a separate branch.
- Do not sum percentages across parent and child levels as independent parts: child frames represent time spent inside their callers.

### Why Read the Call Tree Instead of Hot Methods Alone?

A method may appear frequently because many different callers invoke it. Looking only at hot methods tells you *which* method is hot, not *which call path* drives the load. A call tree helps answer:

- Which request path calls this method?
- Is the method hot across all flows or only one branch?
- Is a repeated caller or loop driving excessive execution?
- Is the hotspot in business logic, serialization, framework code, or a library?

Start from high-percentage methods, trace upward to callers, and correlate with specific endpoints/workloads. Never optimize a method solely because it tops a list; verify it lies on a critical path and can be improved without breaking correctness.

## 7. Lab: Recording a JFR Profile and Inspecting Stack Samples

Create a simple CPU-bound workload with an easily identifiable hot method.

File `CpuWorkload.java`:

```java
public class CpuWorkload {

    private static volatile long sink;

    static long calculateHashLikeWork(long seed) {
        long value = seed;

        for (int i = 0; i < 20_000_000; i++) {
            value = Long.rotateLeft(value ^ i, 7);
        }

        return value;
    }

    static void processBatch() {
        long result = calculateHashLikeWork(sink + 1);
        sink = result;
    }

    public static void main(String[] args) {
        long deadline = System.nanoTime() + 90_000_000_000L;

        while (System.nanoTime() < deadline) {
            processBatch();
        }

        System.out.println("sink=" + sink);
    }
}
```

Compile:

```bash
javac --release 25 CpuWorkload.java
```

Run a 30-second recording using the profiling configuration:

```bash
java -XX:StartFlightRecording:settings=profile,duration=30s,filename=cpu-profile.jfr \
  CpuWorkload
```

The application runs for roughly 90 seconds; JFR records the first 30 seconds. During recording, `calculateHashLikeWork` is invoked repeatedly and should appear in execution samples.

View summary:

```bash
jfr summary cpu-profile.jfr
```

Print sample events:

```bash
jfr print --events jdk.ExecutionSample cpu-profile.jfr
```

You can open `cpu-profile.jfr` in JDK Mission Control to view Code, Hot Methods, Call Tree, or Flame Graph tabs. If using CLI views where supported, list them with:

```bash
jfr help view
```

### Experimenting with Period Changes

Re-run with a shorter period:

```bash
java -XX:StartFlightRecording:settings=profile,jdk.ExecutionSample#period=5ms,duration=30s,filename=cpu-profile-5ms.jfr \
  CpuWorkload
```

Compare:

- Count of `jdk.ExecutionSample` events.
- Recording file size.
- Runtime and CPU overhead of the workload.
- Whether hot methods/call tree remain consistent across both runs.

If the 5 ms profile captures more samples, that is expected. However, method rankings need not change; a steady workload often yields the same hotspots. If rankings shift dramatically, examine recording duration, warmup, background load, thread scheduling, and workload representativeness.

## 8. Does Sampling Miss Certain Threads or Types of Work?

Yes. `jdk.ExecutionSample` focuses on threads actively executing Java code. Threads that are:

- Waiting on socket/network I/O.
- Sleeping or parked.
- Waiting on monitors/locks.
- Waiting on another task.
- Executing in native code.

are not fully represented by this event. Therefore, a recording with few execution samples does not mean the application was idle; threads may have been waiting on I/O or synchronization.

To analyze other causes, combine appropriate events:

| Symptom | Events to Inspect |
|---|---|
| Waiting on socket read/write | `jdk.SocketRead`, `jdk.SocketWrite` |
| Waiting on file I/O | `jdk.FileRead`, `jdk.FileWrite` |
| Waiting on monitor/lock | `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait` |
| Thread sleep/park | `jdk.ThreadSleep`, `jdk.ThreadPark` |
| JVM/machine CPU load | `jdk.CPULoad` |
| Per-thread CPU load | `jdk.ThreadCPULoad` |
| CPU-time including native code on Linux | `jdk.CPUTimeSample` (experimental) |

Oracle recommends using waiting events to detect thread stalling. If the main thread spends most of its time waiting on sockets, optimizing Java CPU methods may not speed up requests; the bottleneck lies in the network or downstream dependency.

## 9. JEP 509: CPU-Time Profiling When Java Calls Native Code

In JDK 25, **JEP 509 — JFR CPU-Time Profiling** adds the `jdk.CPUTimeSample` event to collect more accurate CPU-time samples on **Linux**. The event can capture threads running both Java code and native code, such as work inside a native method invoked via the Foreign Function & Memory API.

This feature is **experimental**, disabled by default, and Linux-only in JDK 25. It is not a preview API and does not require `--enable-preview`, but the event must be explicitly enabled.

Example:

```bash
java -XX:StartFlightRecording:settings=profile,jdk.CPUTimeSample#enabled=true,duration=60s,filename=cpu-time.jfr \
  -cp app.jar com.acme.Main
```

After the recording:

```bash
jfr print --events jdk.CPUTimeSample cpu-time.jfr
```

JDK 25 may provide a corresponding view for CPU-time hot methods:

```bash
jfr view cpu-time-hot-methods cpu-time.jfr
```

### When Is CPU-Time Profiling Needed?

- The application runs on Linux and significant CPU time is spent in native code.
- The application uses FFM/JNI or native libraries where regular execution samples do not explain CPU consumption.
- You need to correlate method samples with per-thread CPU time.
- You have verified that the runtime/OS/provider supports the experimental event.

Do not replace all execution sampling with CPU-time sampling. `jdk.ExecutionSample` remains suitable for cross-platform Java code profiling; `jdk.CPUTimeSample` is a complementary option with platform constraints and experimental status.

## 10. JEP 520: How Method Timing & Tracing Differs from Sampling

**JEP 520 — JFR Method Timing & Tracing** introduces method timing and tracing via bytecode instrumentation. JFR includes two main events:

- `jdk.MethodTiming`: aggregates call counts and method durations (approximating min/average/max as configured).
- `jdk.MethodTrace`: records individual invocations configured for tracing, helping trace specific methods.

Key differences:

| Criterion | Execution Sampling | Method Timing/Tracing |
|---|---|---|
| Mechanism | Periodically captures stack snapshots | Instruments bytecode of selected methods |
| Goal | Find hot code regions across a workload | Measure/trace specific methods |
| Exact invocation counts | No | Provides invocation data per configured event semantics |
| Granularity | Statistical by sample | Detailed on instrumented methods |
| Overhead | Usually low with standard configs | Can be significantly higher if instrumented broadly |
| Usage | Broad profiling first | Targeted investigation after narrowing down |

`jdk.MethodTiming` measures approximate execution duration, including delays while the method is active, not pure CPU processing time. Do not interpret this value as pure CPU time. `jdk.MethodTrace` is useful when specific invocations and associated stack traces are needed, but limit instrumented methods/packages to avoid excessive overhead and data volume.

**Sensible workflow:** start with execution sampling to find hotspots; then, if needed, apply method timing/tracing to a few identified methods. Do not enable tracing for all methods from the start.

## 11. Overhead and Recording Configuration Choices

JFR provides two common configurations:

| Configuration | Goal | Characteristics |
|---|---|---|
| `default.jfc` | Continuous recording | Collects fewer events, low impact, suitable for long-term monitoring |
| `profile.jfc` | Short-term profiling | Collects richer data including more detailed method sampling; overhead may be higher |

Oracle notes that standard profiling recordings with default settings often incur under 2% overhead on many applications, though actual numbers depend on workload, added events, sampling period, thread count, and runtime. Do not treat this as an overhead guarantee for all systems.

### Factors That Increase Overhead

- Shorter sampling periods.
- Deeper stack trace limits.
- Enabling many extra events or duration events with low thresholds.
- Instrumenting many methods via JEP 520.
- Long recordings with inadequate buffer/disk limits.
- Workloads with high numbers of concurrently active threads.

### How to Choose Settings

1. Start with `profile.jfc` over a short window to identify hotspots.
2. If sample counts are low or brief methods are missed, consider reducing the period in a controlled way.
3. If stacks are truncated, check stack depth and increase only with evidence.
4. For continuous monitoring, use `default.jfc` and enable only needed extra events.
5. Measure overhead in staging or canary before applying intensive recordings to production.

## 12. Common Mistakes When Interpreting Stack Traces and Hotspots

| Misinterpretation | Why It Is Incorrect | Correct Interpretation |
|---|---|---|
| Many samples on a method means it was called many times | Sample count reflects observation instants, not invocation count | The method appears frequently on execution stacks |
| Method not appearing means it never ran | Short or rare methods can fall between sampling instants | Increase recording duration/detail or use targeted instrumentation |
| Thread with no samples means it is idle | The thread may be waiting on I/O, locks, sleep, or running native code | Inspect duration events, thread states, and CPU-time profiles |
| Stack trace is a complete call trace | JFR takes snapshots at sampling instants | Read as statistical slices of call paths |
| Shorter period is always better | Sample/event volume and overhead increase | Choose period to fit the question and measure overhead |
| JEP 518 eliminates all bias | JEP 518 reduces safepoint bias, not all statistical variance | Evaluate sample counts, workload, and multiple runs |
| Deeper stacks are always helpful | Larger stack depth raises recording cost | Increase only when current stacks are truncated |
| Top hot method is definitely the user-perceived bottleneck | A method can be hot without lying on critical requests | Correlate latency, endpoints, throughput, and call paths |
| ExecutionSample fully measures native CPU | Event focuses on running Java code | Consider `jdk.CPUTimeSample` on Linux or appropriate native events |
| MethodTiming is CPU time | Event records approximate method duration including delays | Distinguish wall-clock method duration from CPU time |

## 13. JFR Recordings and Sensitive Data

`.jfr` files can contain class/method names, stack traces, file paths, runtime details, and application data recorded via events. Control file read permissions, retention periods, upload targets, and how recordings are shared outside operations teams.

Starting in JDK 27, JFR provides **in-process data redaction** for command-line arguments and initial values of environment variables/system properties before data leaves the process. This improves data protection during recording. However, do not assume every custom event, log message, stack frame, or application payload is sanitized.

- Avoid passing passwords, tokens, or secrets in command-line arguments whenever possible.
- Never write sensitive payloads into custom JFR events.
- Share recordings only according to organizational data policies.
- Verify the JDK release and actual runtime redaction behavior; JDK 27 features are not automatically present in JDK 25.

## 14. End-to-End Lab: Finding Hotspots and Verifying Hypotheses

Suppose a report-generation endpoint slows down under large payloads. You suspect three places:

- `ReportService.aggregate` computing totals.
- `JsonMapper.serialize` converting data.
- `DatabaseClient.fetch` waiting on the database.

### Step 1: Capture a Representative Profile

Use `profile.jfc` under representative load:

```bash
java -XX:StartFlightRecording:settings=profile,duration=120s,filename=report-profile.jfr \
  -jar report-service.jar
```

Over those 120 seconds, generate controlled traffic: call the endpoint with varying payload sizes while keeping request ratios similar to production.

### Step 2: Inspect Hot Methods and Call Tree

Open `report-profile.jfr` in JDK Mission Control. Locate methods with high sample percentages, then inspect their caller tree:

- If `ReportService.aggregate` is hot, check loops, data structures, and algorithmic complexity.
- If `JsonMapper.serialize` is hot, check allocations, reflection, schemas, and payload size.
- If `DatabaseClient.fetch` shows no execution samples yet requests are slow, check `jdk.SocketRead` and wait events; the delay may be I/O rather than CPU.

### Step 3: Check Per-Thread CPU Load

Cross-reference `jdk.CPULoad` and `jdk.ThreadCPULoad`:

- High JVM CPU and many samples on request threads: likely a CPU bottleneck.
- Low JVM CPU but high latency: check network/database/locks/waits.
- High host CPU but low JVM CPU: another process may be hogging CPU.

### Step 4: Deep-Dive into the Isolated Method

If `ReportService.aggregate` is indeed the hotspot and you need invocation counts and per-method timing, configure `jdk.MethodTiming`/`jdk.MethodTrace` with a narrow filter for the relevant method/package. Compare results against execution samples and measure overhead.

### Step 5: Re-Measure After Optimization

After changing an algorithm or data structure, re-record with the identical workload, duration, and JDK. Compare:

- Endpoint p50/p95/p99 latency.
- CPU load and throughput.
- Sample share of hot methods.
- Sample counts and recording size.
- GC/allocation/lock/I/O events.

If a method's sample share drops yet endpoint latency does not improve, the bottleneck may have shifted to I/O or another method. Optimization results must be evaluated against user-facing goals, not just a flame graph.

## 15. Checklist When Reviewing a JFR Profile

- [ ] Recording uses the matching JDK version and a representative workload.
- [ ] `default.jfc` or `profile.jfc` chosen appropriately for the goal.
- [ ] Sampling period and stack depth documented.
- [ ] Confirmed `jdk.ExecutionSample` is enabled and has stack traces.
- [ ] Recorded long enough for meaningful sample counts.
- [ ] Read hot methods alongside call trees/flame graphs.
- [ ] Did not interpret sample counts as invocation counts.
- [ ] Checked threads waiting on I/O/locks rather than CPU samples alone.
- [ ] Considered JEP 509 when CPU-time and native stacks are needed on Linux.
- [ ] Used JEP 520 selectively if deep method timing/tracing was needed.
- [ ] Evaluated overhead and recording size.
- [ ] Protected JFR files and checked for sensitive data before sharing.
- [ ] Benchmarked before and after optimization under identical workloads.

## 16. Official References

1. [JDK 25 Release Notes — Monitoring](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html): status of JEP 509, JEP 518, and JEP 520 in JDK 25.
2. [JDK 25 Significant Changes — JFR](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): descriptions of cooperative sampling, CPU-time profiling, and method timing/tracing.
3. [JEP 518 — JFR Cooperative Sampling](https://openjdk.org/jeps/518): changes to safepoint stack walking and safepoint bias reduction.
4. [JEP 509 — JFR CPU-Time Profiling (Experimental)](https://openjdk.org/jeps/509): CPU-time sampling events on Linux.
5. [JEP 520 — JFR Method Timing & Tracing](https://openjdk.org/jeps/520): method instrumentation and timing/tracing events.
6. [Oracle — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html): hot methods, call trees, CPU load, and thread-stalling events.
7. [Oracle — JFR Configuration](https://docs.oracle.com/en/java/javase/25/jfapi/configuration.html): configuring events, period, threshold, and stack traces.
8. [Oracle — Printing Event Stack Trace](https://docs.oracle.com/en/java/javase/25/jfapi/printing-event-stack-trace.html): frames, methods, line numbers, BCI, and default stack depth.
9. [Oracle — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:StartFlightRecording` and command-line event settings.
10. [JDK 27 Release Notes — JFR In-Process Data Redaction](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): redaction of command-line arguments, environment variables, and system properties.
11. [Java SE 25 — jdk.jfr.consumer](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/package-summary.html): reading recording events via the Java API.

**Key takeaway:** JFR sampling provides stack snapshots to statistically identify hot code. JEP 518 makes stack sampling more stable and reduces safepoint bias; sampling period and stack depth determine granularity and cost; sample count is not method call count. When CPU-time including native code on Linux is needed, consider JEP 509 (experimental); when timing/tracing specific methods is needed, apply JEP 520 selectively. Always correlate stack samples with latency, thread states, and I/O events before concluding the bottleneck.
