# Investigating High CPU or Slow Requests Using JDK 25 JFR Capabilities

## 1. Scenario and Objectives

A Java reporting service begins showing abnormal behavior after releasing a new version:

- CPU on several replicas rises from around 30% to nearly 90%.
- Request p99 increases from 100 ms to 600 ms.
- Throughput does not rise proportionally with CPU usage.
- Some requests are slow, though not all.

The operations team needs to determine whether time is spent executing code, waiting on locks, waiting on I/O, waiting on GC, or sitting in a work queue. Looking solely at CPU metrics or a single point-in-time thread dump is not enough to distinguish these causes.

This lab uses **Java Flight Recorder (JFR) in JDK 25** to collect evidence while the application is running, analyze recordings, and form testable hypotheses. The content aligns with the **JAVA_VERSION_JAVA25** module's goal: using modern JDK observability tools to investigate performance and evaluate JDK upgrade impact.

After this lesson, you can:

1. Create a time-bounded recording on a running JVM using `jcmd`.
2. Choose `default.jfc` or `profile.jfc` appropriately for the task.
3. Distinguish CPU load, method sampling, CPU-time sampling, and wait time.
4. Use lock, I/O, allocation, and GC events to classify bottlenecks.
5. Use JEP 520 to time or trace a specific identified method.
6. Compare normal and incident recordings, then propose a fix that can be re-measured.

## 2. JFR in JDK 25 and Key Capabilities to Know

JFR is an event collection and profiling framework built into the HotSpot JVM. An event can carry a timestamp, duration, thread, stack trace, and event-specific fields. Recordings are saved as binary `.jfr` files and can be analyzed with the `jfr` CLI or JDK Mission Control (JMC).

JDK 25 introduces three notable JFR improvements:

| JEP | Capability | Use in investigations |
|---|---|---|
| JEP 518 — JFR Cooperative Sampling | Improves stack-sampling stability and reduces safepoint bias | Foundation for more reliable stack sampling |
| JEP 520 — JFR Method Timing & Tracing | Times and traces selected methods via bytecode instrumentation | Investigates a suspected method after general profiling |
| JEP 509 — JFR CPU-Time Profiling | New CPU-time sampling event covering both Java and native code | Optional supplementary branch for CPU investigations on Linux |

**Status distinction:**

- JEP 518 and JEP 520 are finalized improvements shipped in JDK 25.
- JEP 509 is an **experimental** feature, supported only on Linux. Do not treat CPU-time events as a required baseline or a stable cross-platform API.
- Standard JFR recordings and profiling events remain available across Windows, Linux, and macOS as supported by the JDK.

In this lab, the primary workflow begins with standard recordings and events. CPU-time profiling appears only as an optional Linux-specific branch.

## 3. Understanding Concepts Before Reading Recordings

### CPU Load Is Not Request Latency

CPU load indicates how busy the CPU is over an interval. Request latency measures how long a user waits for a request to complete. A service with low CPU can still have very high p99 latency if requests wait on databases, network calls, locks, thread pools, or downstream dependencies.

### Method Samples Are Not Exact CPU-Time Measurements

`jdk.ExecutionSample` samples stacks of threads actively executing Java code. When a method appears frequently in stack samples, it indicates that the method or its callers consumed substantial execution time during the recording.

Sampling has statistical error. Short recordings or low sample counts can mislead conclusions. Threads waiting on I/O, sleeping, or blocked on locks are not sampled as actively executing code; therefore, always inspect stall events as well.

### CPU Time Differs from Wall-Clock Time

- **CPU time:** time a thread is actually executing on a CPU.
- **Wall-clock time:** elapsed time from start to finish, including waiting time.

A method with 400 ms wall-clock time yet low CPU samples may be waiting on I/O or a lock. A method with many CPU samples and high wall-clock time is likely performing heavy computation.

### Event Duration Reflects Only the Instrumented Scope

`jdk.SocketRead` measures time in socket operations observed by the JVM. It does not automatically account for the entire request duration, such as time a request waited in a queue before a thread started handling it. Combine JFR with application-level metrics such as request p95/p99, queue depth, timeouts, and throughput.

## 4. Preparing Two Comparable Observation Windows

To isolate changes introduced by a new release, capture two recordings:

- **Baseline:** when the application is healthy, under representative load, with normal p99.
- **Incident:** while high CPU or slow requests are actively occurring.

Keep conditions as identical as possible:

- Same JDK vendor, version, JVM flags, and container limits.
- Same replica count and thread pool settings.
- Same workload, request mix, data sizes, and dependencies.
- Record start/end timestamps, throughput, request p50/p95/p99, error rate, and CPU.
- Ensure the recording covers the incident window itself, rather than capturing after load has subsided.

Do not compare a recording taken during warm-up against a recording in steady state and conclude that the JDK increased CPU. Control for JIT warm-up, caches, traffic mix, and dependency health.

## 5. Starting a Recording on a Running JVM with `jcmd`

`jcmd` is the primary diagnostic tool for sending diagnostic commands to a running JVM. It must run on the same host under an effective user/group matching the JVM process.

List Java processes:

```powershell
jcmd -l
```

Assume the service's PID is `12345`. Start a two-minute profiling recording:

```powershell
jcmd 12345 JFR.start name=Incident settings=profile duration=120s filename=incident.jfr
```

Check active recordings:

```powershell
jcmd 12345 JFR.check
```

Once the duration elapses, `incident.jfr` is written to the specified path. To manually stop a recording started without a duration, use:

```powershell
jcmd 12345 JFR.stop name=Incident filename=incident.jfr
```

If a recording is still running and you want a snapshot of data so far while continuing to collect, use `JFR.dump`:

```powershell
jcmd 12345 JFR.dump name=Incident filename=incident-snapshot.jfr
```

`JFR.dump` writes data to a file while the recording keeps running. Check the actual recording name with `JFR.check` before dumping or stopping.

### Recording at Application Startup

For a process that can be restarted cleanly:

```powershell
java -XX:StartFlightRecording=settings=profile,duration=120s,filename=incident.jfr -jar application.jar
```

This is useful when an issue occurs immediately at startup. For live production JVMs, prefer attaching with `jcmd` so you do not have to restart the service just to capture a recording.

## 6. Choosing Recording Profiles and Controlling Overhead

The JDK includes two built-in JFR configurations in `JAVA_HOME/lib/jfr`:

| Configuration | Purpose | Characteristics |
|---|---|---|
| `default.jfc` | Continuous recording and long-term monitoring | Less data, low overhead |
| `profile.jfc` | Short profiling when detailed data is needed | Captures more events with higher overhead |

Oracle recommends `default.jfc` for continuous recordings and `profile.jfc` for short-duration profiling. Profiling recordings with default settings incur under 2% overhead in most applications according to Oracle documentation; standard continuous recordings typically produce no measurable impact. However, actual overhead depends on workload, enabled events, stack traces, and event rates. Measure on your own service.

**Do not enable Heap Statistics during normal latency measurements.** That feature can trigger an old GC at the start and end of a recording, increasing pauses and skewing latency numbers. Use it only when investigating live sets or memory leaks and its impact is acceptable.

For most Java Application stall events, the default threshold is around 20 ms. Shorter events may not appear in the recording. If you suspect short locks or I/O waits, lower the threshold for those specific events in a short recording; do not lower thresholds for all events in production over long periods.

## 7. Inspecting a Recording Before Going Deeper

Start with a summary:

```powershell
jfr summary incident.jfr
```

The summary shows event counts, time span, and size. If the file lacks events during the incident window, verify the recording window, event settings, PID, and system clock before analyzing.

List available views in your JDK:

```powershell
jfr view all-views incident.jfr
```

View event types present in the recording:

```powershell
jfr view all-events incident.jfr
```

You can also open `.jfr` files in JMC. JMC is a separate tool not bundled in standard JDK installations. Its Code, Threads, I/O, Memory, and Garbage Collections pages show timelines, hot methods, call trees, and per-thread event breakdowns.

## 8. Branch A: JVM CPU Is Actually High

Start with `jdk.CPULoad`. This event reports JVM CPU usage and overall machine CPU usage over time.

```powershell
jfr print --events jdk.CPULoad incident.jfr
```

Interpretation:

- High JVM CPU and high machine CPU: the JVM is likely a significant CPU consumer.
- Low JVM CPU yet high machine CPU: another process on the host may be consuming CPU; check further with Task Manager or OS tools.
- Both low while p99 spikes: investigate waiting, queueing, or dependencies instead.

Next, inspect `jdk.ThreadCPULoad` to locate threads with high execution activity:

```powershell
jfr print --events jdk.ThreadCPULoad incident.jfr
```

`jdk.ThreadCPULoad` relies on method sampling. Low sample counts do not give an exact CPU ranking; use it to pick which threads' stacks to inspect next.

In JMC, open Code → Hot Methods or Call Tree. Using the CLI, try summary views:

```powershell
jfr view hot-methods incident.jfr
jfr view thread-cpu-load incident.jfr
```

If a view is unavailable in a particular JDK build or recording, use `jfr view all-views` to list supported views or print event types directly.

### Reading Stacks to Find the Real Hotspot

A method appearing in many stacks is not necessarily where you should optimize first. Examples:

- `ReportService.buildReport` has many samples because it runs a large computation loop.
- `HashMap.resize` has many samples because callers repeatedly create or grow maps.
- `StringLatin1.newString` has many samples because upper layers allocate too many intermediate strings.
- A heavily sampled library method may simply be where the caller's cost is executed.

Walk upward from leaf methods to callers, inspect the call tree, and identify why the operation is called so often or processes so much data.

## 9. Branch B: High CPU When You Need Clearer CPU Time on Linux

JDK 25 adds `jdk.CPUTimeSample` under JEP 509. This event uses CPU-time sampling to sample threads executing both Java code and native code. It is **experimental and supported only on Linux**.

Example enabling the event in a recording:

```bash
java -XX:StartFlightRecording:jdk.CPUTimeSample#enabled=true,filename=cpu-time.jfr -jar application.jar
```

Inspect CPU-time-consuming methods:

```bash
jfr view cpu-time-hot-methods cpu-time.jfr
```

This event can help when workloads traverse native code, such as FFM/JNI calls, which Java execution samples may not capture completely. However, do not use `CPUTimeSample` as a baseline for Windows/macOS or non-Linux environments.

Key fields to know when reading the event:

| Field/event | Meaning |
|---|---|
| `samplingPeriod` | CPU time interval configured per sample |
| `biased` | Whether the sample was safepoint-biased |
| `failed` | Failed to capture a stack trace for the sample |
| `jdk.CPUTimeSamplesLost` | Records dropped samples |

If many samples are lost, many fail, or counts are too low, extend the recording window and verify runtime conditions before concluding.

**Do not confuse `jdk.ExecutionSample` with `jdk.CPUTimeSample`.** `ExecutionSample` is standard method sampling used to locate where threads execute Java code. `CPUTimeSample` is an experimental branch for more accurate CPU-time measurement on Linux, including native code.

## 10. Branch C: Requests Are Slow Without High CPU

If p99 increases while JVM CPU stays low, inspect thread-stalling events:

| Event | What to look for |
|---|---|
| `jdk.SocketRead` | Threads waiting for data from remote services/databases/sockets |
| `jdk.SocketWrite` | Threads waiting to write data to sockets |
| `jdk.FileRead` / `jdk.FileWrite` | Threads waiting on file reads/writes |
| `jdk.JavaMonitorEnter` | Threads blocked trying to enter a `synchronized` monitor |
| `jdk.JavaMonitorWait` | Threads waiting on a monitor via `wait`/`notify` |
| `jdk.ThreadPark` | Parked threads, often tied to synchronizers or queues |
| `jdk.ThreadSleep` | Threads explicitly sleeping |
| `jdk.ThreadStart` / `jdk.ThreadEnd` | Abnormal thread creation/termination rates |

Print the primary events:

```powershell
jfr print --events jdk.SocketRead,jdk.SocketWrite,jdk.FileRead,jdk.FileWrite incident.jfr
```

```powershell
jfr print --events jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.ThreadPark,jdk.ThreadSleep incident.jfr
```

Inspect durations, threads, stack traces, and remote addresses or file paths where present. Many prolonged `SocketRead` events can indicate a slow dependency; many `ThreadPark` events can indicate threads waiting on queues or synchronizers.

A request can wait across multiple layers. If `SocketRead` accounts for most wall-clock time, CPU optimization inside the socket-calling method will not fix the root cause. Check connection pools, timeouts, queries, remote services, and networking.

## 11. Investigating Lock Contention

If many slow requests pass through a synchronized code region, inspect `jdk.JavaMonitorEnter` and `jdk.JavaMonitorWait`.

```powershell
jfr print --events jdk.JavaMonitorEnter,jdk.JavaMonitorWait incident.jfr
```

In JMC, open Threads or Synchronization to inspect:

- Which monitor/lock experiences the most contention.
- Which threads wait longest.
- Stack traces of waiting threads.
- Stack traces or call paths associated with the synchronized region.

For instance, a shared cache might lock the entire map during refresh. When traffic spikes, many requests pile up on one monitor; CPU does not necessarily spike because threads sit blocked.

Compare baseline and incident recordings. If the same lock appears dramatically more often during the incident, check whether the critical section performs I/O, serialization, logging, or callbacks inside the `synchronized` block.

If you suspect locks shorter than the default threshold, take a short separate recording with a lower threshold:

```bash
jcmd 12345 JFR.start name=ShortLocks settings=profile duration=30s filename=short-locks.jfr jdk.JavaMonitorEnter#threshold=5ms
```

Lowering thresholds increases event counts and can increase overhead. Apply it only for a short window, then compare results against a normal `profile` recording.

## 12. Investigating I/O and External Dependencies

JFR records wait times on file and socket operations observed by the JVM. Use `jdk.SocketRead`/`jdk.SocketWrite` to examine remote hosts and durations; use `jdk.FileRead`/`jdk.FileWrite` to examine files and operation durations.

Example:

```powershell
jfr print --events jdk.SocketRead,jdk.SocketWrite incident.jfr
jfr print --events jdk.FileRead,jdk.FileWrite incident.jfr
```

Aggregate by:

- Remote address or file path.
- Read/write count.
- Total bytes.
- Total wait time and duration distribution.
- Caller stack trace.
- Thread executing the operation.

If sockets wait long, inspect database query durations, connection pool wait times, DNS, remote services, timeouts, and retries. If `FileRead`/`FileWrite` rises, check storage latency, file sizes, logging, and serialization patterns.

**Limitation:** JFR does not directly tell you how long a request sat in a queue before code executed a socket or file operation. Combine it with queue depth, executor active count, rejected tasks, and dependency metrics.

## 13. Investigating GC Pauses and Allocation Pressure

If request latency spikes coincide with GC pauses, inspect `jdk.GCPhasePause`:

```powershell
jfr print --events jdk.GCPhasePause incident.jfr
```

Focus on total pause time, longest pause, GC frequency, and timestamps relative to request p99. Many collectors perform most work concurrently; total GC cycle duration does not equal application stop-the-world pause time.

If allocation rate is high, inspect these events:

```powershell
jfr print --events jdk.ObjectAllocationInNewTLAB,jdk.ObjectAllocationOutsideTLAB incident.jfr
jfr print --events jdk.ThreadAllocationStatistics incident.jfr
```

Use allocation-by-site or allocation-by-thread in JMC/`jfr view` to find classes, call sites, or threads allocating heavily. Then inspect intermediate objects, boxing, string formatting, collection resizing, and serialization.

Do not conclude a memory leak merely from a high allocation rate. High allocation of short-lived objects is a different workload issue from a steadily growing live set. To analyze live sets or paths to GC roots, take a separate recording aimed at memory leaks; do not enable Heap Statistics in a latency recording.

## 14. Using JEP 520 to Time a Specific Identified Method

Once general profiling highlights a suspect method, JDK 25 allows using **JFR Method Timing & Tracing** (JEP 520).

### Method Timing

Example timing `buildReport`:

```bash
java -XX:StartFlightRecording=method-timing='com.example.ReportService::buildReport',dumponexit=true,filename=method-timing.jfr -jar application.jar
```

View results:

```bash
jfr view method-timing method-timing.jfr
```

The view reports the timed method, invocation count, and minimum, average, and maximum times.

**Method Timing measures approximate execution duration including wait time, not just CPU time.** If a method averages 300 ms yet has low CPU samples, investigate I/O, locks, and dependencies inside that method.

### Method Trace

`jdk.MethodTrace` records invocations of the selected method along with stack traces. Enable it only for specific methods in short windows because per-invocation instrumentation can emit high event volume for frequently called methods.

Example tracing a single method:

```bash
java -XX:StartFlightRecording=jdk.MethodTrace#filter='com.example.ReportService::buildReport',dumponexit=true,filename=method-trace.jfr -jar application.jar
jfr view jdk.MethodTrace method-trace.jfr
```

JEP 520 fits narrow questions such as "how many times and from which call paths is this method called?" or "how is this method's duration distributed?". Do not enable tracing across every method in the application.

## 15. Adding Application-Level Events to Link JFR to Routes

JFR built-in events describe JVM behavior and I/O/lock/GC operations. They do not automatically provide p99 per HTTP route. If you need to see which route templates are slow, add a custom JFR event in a filter/interceptor.

Example event storing only route template and outcome, never full URLs, query strings, tokens, payloads, or personal data:

If the application uses named modules, declare `requires jdk.jfr;` in `module-info.java` so source code can use the JFR API.

```java
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.StackTrace;
import jdk.jfr.Threshold;

@Name("com.example.HttpRequest")
@Label("HTTP Request")
@Category({"Application", "HTTP"})
@Threshold("20 ms")
@StackTrace(false)
final class HttpRequestEvent extends Event {
    @Label("Route")
    String route;

    @Label("Outcome")
    String outcome;
}
```

Usage wrapping a request handler:

```java
static <T> T observe(String route, java.util.concurrent.Callable<T> action)
        throws Exception {
    HttpRequestEvent event = new HttpRequestEvent();

    if (!event.isEnabled()) {
        return action.call();
    }

    event.route = route;
    event.begin();

    try {
        T result = action.call();
        event.outcome = "success";
        return result;
    } catch (Exception ex) {
        event.outcome = "error";
        throw ex;
    } finally {
        event.end();
        if (event.shouldCommit()) {
            event.commit();
        }
    }
}
```

Wrap the event around the exact request scope you want to measure. If placed inside a service method, time spent in filters, queues, or external serialization will not be captured. Choose an appropriate threshold so very short requests are not all recorded.

For reactive or asynchronous handlers, a method may return before the request finishes. In those cases, begin and end the event according to the completion signal's lifecycle rather than ending immediately when returning a publisher or future.

Custom events add allocation and recording overhead. Measure overhead, store only necessary fields, and restrict access to recording files. JFR files can contain stack traces, thread names, socket addresses, file paths, and environment details; handle recordings under your system's data protection policy.

Before sharing a recording, you can strip events containing system properties and environment variables:

```powershell
jfr scrub --exclude-events jdk.InitialSystemProperty,jdk.InitialEnvironmentVariable incident.jfr incident-scrubbed.jfr
```

This command scrubs only the specified events. Always inspect the output recording as well, since stack traces, socket addresses, file paths, or custom events may still carry sensitive data.

## 16. Lab: Analyzing Two Recordings

### Scenario Data

Two recordings were captured from the same service version under matching configuration and equivalent workload:

| Metric | Baseline | Incident |
|---|---:|---:|
| JVM CPU | 32% | 91% |
| Machine CPU | 48% | 94% |
| Request p99 | 95 ms | 620 ms |
| Throughput | 1.000 req/s | 1.030 req/s |
| Total GC pause | 120 ms | 145 ms |
| Total SocketRead duration | 4 s | 4,5 s |
| Thread samples in `ReportService.buildReport` | 8% | 54% |

These numbers are synthetic data for reading practice, not a JDK 25 benchmark.

### Step 1 — Confirm Whether the JVM Is Actually Using CPU

Both JVM CPU and machine CPU increased. This indicates the JVM is consuming most of the added CPU; inspect `ThreadCPULoad` and Hot Methods to identify the thread and method.

### Step 2 — Find the Method Holding Most Samples

`ReportService.buildReport` jumped from 8% to 54% of samples. Open the Call Tree and inspect child methods. Suppose the call tree shows a loop recomputing the same data for every item.

This is an evidence-backed CPU-bound hypothesis. Before changing code, check report sizes, item counts, and the fraction of requests hitting this code path.

### Step 3 — Rule Out GC and I/O as Primary Causes

Total GC pause rose only slightly, insufficient to explain a p99 increase of over half a second. `SocketRead` duration also did not increase significantly. These figures do not prove GC/I/O are completely unrelated, but they make them unlikely primary drivers of the spike.

### Step 4 — Use Method Timing for Narrow Measurement

Enable `method-timing` for `ReportService::buildReport` in a short recording. Compare invocation counts and min/average/max durations between baseline and incident.

If method timing rises alongside CPU samples, prioritize optimizing the algorithm, reducing loop iterations, caching results with an appropriate lifetime, or eliminating redundant computations. If method timing rises while CPU samples stay low, pivot to investigating waits, locks, or I/O inside the method.

### Step 5 — Retest and Verify

After applying the fix:

1. Run the same workload and same report sizes.
2. Capture a fresh profile recording.
3. Compare p99, throughput, JVM CPU, and method samples.
4. Verify business outputs remain unchanged.
5. Archive baseline, incident, and after-fix recordings along with JDK/flag metadata.

Do not treat a single faster run as conclusive proof. Repeat enough times to avoid noise from JIT warm-up, caches, CPU frequency, and traffic mix.

## 17. Bottleneck Classification Matrix

| Symptom | Primary hypothesis | JFR evidence to inspect |
|---|---|---|
| High JVM CPU, high machine CPU, many method samples | CPU-bound inside JVM | `jdk.CPULoad`, `jdk.ThreadCPULoad`, `jdk.ExecutionSample` |
| High machine CPU yet low JVM CPU | Another process on the host | `jdk.CPULoad` combined with OS process metrics |
| High request p99, low CPU, long `SocketRead` | Network or remote dependency | `jdk.SocketRead`, remote address, stack trace |
| High request p99, increased `JavaMonitorEnter` | Lock contention | `jdk.JavaMonitorEnter`, lock object, waiting threads |
| Increased `ThreadPark` and growing executor queue | Workers/threads waiting | `jdk.ThreadPark` and application queue metrics |
| Total GC pause rises, p99 spikes align | GC pauses impacting requests | `jdk.GCPhasePause` and request latency timeline |
| Allocation events increase, more frequent GC | Allocation pressure | TLAB allocations, `jdk.ThreadAllocationStatistics` |
| High Method Timing yet low CPU samples | Method spends time waiting | `jdk.MethodTiming` combined with I/O/lock events |
| `CPUTimeSample` shows native frames dominating CPU on Linux | Native code or FFM/JNI | `jdk.CPUTimeSample`, `jdk.CPUTimeSamplesLost` |

An incident can involve multiple simultaneous bottlenecks. For instance, high allocation can raise both GC frequency and CPU usage; lock contention can drop throughput and lengthen queues.

## 18. Common Mistakes When Using JFR

- **Looking only at Hot Methods:** misses I/O, lock, park, and GC wait times.
- **Treating `ExecutionSample` as exact CPU time:** method sampling is statistical data dependent on sample counts and active execution.
- **Treating Method Timing as CPU time:** Method Timing includes wait time inside the method.
- **Leaving `profile` recordings enabled too long:** `profile` captures more events than `default` and can raise overhead and file size.
- **Lowering thresholds for all events:** increases event volume and overhead; lower thresholds only for targeted events over short windows.
- **Enabling Heap Statistics when measuring p99:** can trigger extra old GCs and distort latency measurements.
- **Using `CPUTimeSample` on Windows/macOS:** JEP 509 in JDK 25 supports Linux only and remains experimental.
- **Deriving request p99 from JFR samples:** p99 must come from request metrics; JFR provides evidence explaining what happened during that interval.
- **Reading recordings without checking event counts:** missing events may stem from thresholds, settings, or recording windows rather than the absence of a bottleneck.
- **Sharing `.jfr` files without inspection:** recordings can include stack traces, socket addresses, file paths, and system properties.

## 19. Evidence-Based Incident Reporting Workflow

A solid report should answer:

1. When did the incident start and end? Does the recording cover that window?
2. How did JVM CPU and machine CPU change?
3. Which threads or methods gained the most samples?
4. Did key threads wait on I/O, locks, parks, or GC?
5. Could events have been filtered out by default thresholds?
6. What is the primary hypothesis, and what evidence supports or refutes it?
7. What code or configuration change is proposed?
8. After the change, did p95/p99, throughput, CPU, and JFR improve under an equivalent workload?

Conclusion template:

```text
Symptom:
  Request p99 increased from 95 ms to 620 ms; JVM CPU rose to 91%.

Evidence:
  ReportService.buildReport accounted for 54% of method samples.
  SocketRead and total GC pause did not increase significantly.
  Method Timing of buildReport increased during the incident window.

Hypothesis:
  Repeated per-item report computation caused CPU-bound saturation.

Action:
  Optimize the loop and eliminate redundant calculations.

Validation:
  Re-run the same workload and compare p99, throughput, CPU, and recordings.
```

State limitations explicitly: this is a hypothesis supported by data within the observation window. If the change fails to improve metrics, return to lock, I/O, queueing, and GC branches instead of guessing further method micro-optimizations.

## 20. JDK 25 JFR Practice Checklist

- [ ] Verify exact JDK 25 runtime, PID, vendor, and JVM flags.
- [ ] Capture baseline and incident recordings under equivalent workloads.
- [ ] Use `jcmd PID JFR.start` with `settings=profile` for short recordings.
- [ ] Use `default.jfc` for long-term continuous recordings.
- [ ] Inspect recordings with `JFR.check` and `jfr summary`.
- [ ] Check `jdk.CPULoad` before concluding the JVM is the CPU source.
- [ ] Check `jdk.ThreadCPULoad` and `jdk.ExecutionSample` to find hot threads/methods.
- [ ] Check `SocketRead/Write`, `FileRead/Write`, `MonitorEnter/Wait`, `ThreadPark/Sleep`.
- [ ] Check `jdk.GCPhasePause` and allocation events when GC pressure is suspected.
- [ ] Use JEP 520 Method Timing/Tracing only on selected methods and short recordings.
- [ ] Try JEP 509 `CPUTimeSample` only on Linux and note its experimental status.
- [ ] Lower individual event thresholds only with justification; monitor overhead.
- [ ] Do not enable Heap Statistics in standard latency recordings.
- [ ] Combine JFR with request p95/p99, throughput, queue depth, and dependency metrics.
- [ ] Treat `.jfr` files as sensitive operational data; scrub before sharing if needed.
- [ ] Re-measure after fixes on the same workload and runtime.

### Official References

1. [Oracle Java SE 25 — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
2. [Oracle Java SE 25 — The jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
3. [Oracle Java SE 25 — The jfr Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html)
4. [Oracle Java SE 25 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html)
5. [Oracle Java SE 25 — JFR Event API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Event.html)
6. [Oracle Java SE 25 — JFR Package Settings and Configuration](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html)
7. [JEP 509 — JFR CPU-Time Profiling (Experimental)](https://openjdk.org/jeps/509)
8. [JEP 518 — JFR Cooperative Sampling](https://openjdk.org/jeps/518)
9. [JEP 520 — JFR Method Timing & Tracing](https://openjdk.org/jeps/520)
10. [Inside.java — What's New in JDK 25: JFR Method Timing, Tracing and CPU-Time Profiling](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/)
11. [Oracle Java SE 25 — JFR API Programmer's Guide: Measuring Time](https://docs.oracle.com/en/java/javase/25/jfapi/measuring-time.html)
