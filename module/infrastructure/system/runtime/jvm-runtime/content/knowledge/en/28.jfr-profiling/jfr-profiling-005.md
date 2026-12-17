# Analyzing CPU, Allocation, Locks, I/O, and GC Events

## Lesson Objectives

After this lesson, you will be able to:

- Explain the Java Flight Recorder (JFR) model of events, timestamps, durations, stack traces, and recordings.
- Analyze CPU execution samples to identify threads, methods, and call paths consuming CPU.
- Read allocation events/samples to distinguish allocation volume, allocation hot paths, and object retention.
- Identify monitor contention, monitor waits, and thread parks; distinguish lock contention from CPU saturation.
- Analyze socket/file I/O events by time, size, and recorded endpoint/path.
- Read GC events, pause phases, concurrent phases, and heap summaries on the same timeline.
- Use **jcmd** and **jfr** to create, check, dump, stop, and analyze recordings.
- Use Java Mission Control (JMC) to navigate CPU, memory, locks, I/O, threads, and GC views.
- Combine multiple events to form root-cause hypotheses rather than concluding from a single isolated event.
- Choose appropriate settings, durations, and event detail to control overhead and protect production data.

## 1. What Is JFR and Why Is It Useful?

Java Flight Recorder (JFR) is an event recording system for the JVM and Java applications. JFR collects events with timestamps, durations, and corresponding data fields. Some events include stack traces; others record thread, class, object type, byte count, endpoint, or GC details depending on the event.

JFR helps investigate questions that require knowing how things unfold over time:

- Which threads are consuming CPU during a latency spike?
- Which methods allocate many objects or large objects?
- Where are threads waiting on monitors or parked?
- Which socket/file operations are taking a long time?
- When do GC pauses occur, how long do they last, and how does the heap change?
- Did the CPU spike start before or after GC, lock contention, or I/O delays?

JFR suits profiling and production diagnostics because recordings can be bounded by settings, duration, and size. Still, overhead is not zero. Denser event configurations, deeper stack traces, and longer recordings can increase CPU, memory, and disk I/O.

JFR is one part of the JVM observability workflow. It complements MXBeans, GC logs, thread dumps, heap dumps, NMT, and OS/container metrics. JFR provides the timeline; heap dumps provide the object graph and GC roots; thread dumps provide stack/lock snapshots; NMT and OS metrics help analyze native memory.

## 2. The Event and Recording Model

### 2.1. Events

Each JFR event has a name and schema. Events typically contain some of the following fields:

| Field | Meaning |
|---|---|
| Start time | When the event began or was recorded |
| Duration | How long the event lasted; instant events may have no significant duration |
| Event thread | Thread associated with the event if thread-bound |
| Stack trace | Call stack at the time of the event if supported by configuration and event type |
| Event-specific fields | Custom fields such as bytes, object class, GC cause, monitor class, or endpoint |

Event duration helps determine how long an operation took. Event timestamps help correlate with application logs, GC logs, and metric dashboards. Synchronize timezones/clocks and use a consistent time reference when correlating.

### 2.2. Instant Events and Duration Events

- **Instant event:** records an occurrence at a point in time, such as certain compilation or class loading events.
- **Duration event:** has a start time and duration, such as socket read/write, file I/O, monitor enter, or GC phases.

A long duration event alone does not prove it is the bottleneck. Determine the involved threads, timing, repetition count, and impact on request latency.

### 2.3. Stack Traces and Sampling

Stack traces show the call path associated with an event. Sampling records activity periodically or statistically rather than recording every instruction or every operation.

Therefore:

- Samples are statistical estimates of where execution concentrates.
- Sample counts are not exact method invocation counts.
- Sampling can miss very short methods or rare bursts.
- An allocation sample event does not mean every object allocation is recorded.
- Stack trace settings and event thresholds affect detail and overhead.

### 2.4. Recordings

A recording is a collection of events gathered over a time interval under specific settings. Recordings can be saved to a **.jfr** file, run for a bounded duration, or run continuously with age/size limits.

Always record:

- JDK vendor/version and build.
- Settings name (`default`, `profile`, or custom).
- Start/end timestamps.
- PID, hostname/container, and application version.
- JVM flags, collector, and memory/CPU limits.
- Custom events/thresholds, if any.

Without this metadata, comparing two recordings can be difficult because event sets or runtimes may differ.

## 3. Starting and Managing Recordings with `jcmd`

### 3.1. Identifying the JVM

```bash
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
```

Run commands as a user authorized to attach to the JVM within the correct host/container PID namespace. Verify the PID via command line and startup time to avoid targeting the wrong process.

### 3.2. Checking Active Recordings

```bash
jcmd <pid> JFR.check
```

This command reports existing recordings and their status according to JDK capabilities.

### 3.3. Fixed-Duration Recording

```bash
jcmd <pid> JFR.start name=runtime-profile settings=profile duration=3m filename=/secure-dumps/runtime-profile.jfr
```

This example starts a recording named **runtime-profile**, uses the **profile** configuration, stops automatically after three minutes, and writes the file to a protected directory.

`profile` usually enables more events than the lighter default configuration. Event sets and thresholds can change by JDK; check the settings of the exact runtime instead of assuming every version is identical.

### 3.4. Manual Start, Dump, and Stop

```bash
jcmd <pid> JFR.start name=incident settings=profile
jcmd <pid> JFR.dump name=incident filename=/secure-dumps/incident.jfr
jcmd <pid> JFR.stop name=incident
```

- **JFR.start** starts the recording.
- **JFR.dump** writes a snapshot of the current recording to a file.
- **JFR.stop** stops the recording.
- **JFR.check** checks recording status.

If you only dump without stopping, the recording can continue running. Stop it when collection is no longer needed to avoid unnecessary overhead and storage consumption.

### 3.5. Continuous Recording

Continuous recordings suit hard-to-reproduce incidents. Configurations can use a disk repository or bounded buffer with age/size limits per JDK capabilities.

Illustrative example:

```bash
jcmd <pid> JFR.start name=continuous settings=default disk=true maxage=30m maxsize=256m
```

Valid options and values depend on the JDK. Check `JFR.start` help on the process. For continuous recordings, keep in mind that older data may be overwritten per buffer policy; when an incident is detected, dump promptly to preserve the relevant window.

### 3.6. Checking Syntax by JDK

```bash
jcmd <pid> help JFR.start
jcmd <pid> help JFR.dump
jcmd <pid> help JFR.stop
jcmd <pid> JFR.configure
```

Not every JDK/vendor supports the same options. Never copy a command line from another runtime without checking.

## 4. Analyzing CPU: Execution Samples and Thread CPU

### 4.1. `jdk.ExecutionSample`

**jdk.ExecutionSample** is a sampling event that records the stack of a thread executing Java code at the sampling point, depending on configuration and runtime. Aggregating samples reveals methods/call paths representing a large share of execution.

How to interpret:

- Many samples in a method suggest a CPU-intensive code path.
- Many samples in the same call tree may point to a caller triggering heavy work.
- Samples distributed across GC/compiler/runtime threads must be separated from application workers.
- Few samples do not prove a method is cheap; short or infrequent methods may be missed.

Execution samples are not exact method invocation counters and do not measure request wall-clock latency.

### 4.2. `jdk.ThreadCPULoad` and `jdk.CPULoad`

Depending on JDK and settings, JFR can record overall or per-thread CPU load. These events help cross-check execution samples against CPU usage.

Distinguish:

- High CPU load and many execution samples in application methods: likely CPU-bound.
- Low CPU load yet slow requests: inspect lock waits, parks, I/O, queues, or scheduler delays.
- High CPU load mostly on GC/compiler threads: runtime work may be consuming CPU.
- High process CPU yet Java execution samples do not explain enough: native code or non-JVM threads may be involved; use an OS/native profiler.

### 4.3. Analyzing in JMC

In Java Mission Control:

1. Open the recording.
2. Select the time range containing the CPU spike.
3. Open Method Profiling or Java Application views.
4. Sort by sample count/weight.
5. Expand call trees to inspect callers and leaf methods.
6. Filter by thread to separate workers, GC, compiler, and service threads.
7. Cross-check with thread CPU load and GC events.

Do not look solely at top methods across the whole recording. Pick the exact incident window and check whether that method actually relates to slow requests.

### 4.4. CPU-Bound Example

An endpoint experiences increased latency and process CPU nears 100%. JFR shows execution samples concentrated in **PricingEngine.calculate()** and a loop evaluating many rules.

Hypotheses to verify:

- Did the number of rules per request increase?
- Is the same data being recomputed repeatedly?
- Can results be cached or algorithmic complexity reduced?
- Are allocations along the same call path increasing GC pressure?

JFR pinpoints where execution concentrates; profilers/benchmarks and source review confirm the fix.

### 4.5. CPU Samples Are Not a Wall-Clock Profile

A thread can wait 2 seconds in a socket read while consuming virtually no CPU during most of that time. Execution samples may not show socket wait as a top method. Use I/O durations, `ThreadPark`, monitor events, and request tracing to explain wall-clock latency.

## 5. Analyzing Allocation: Object Allocation Events

### 5.1. `jdk.ObjectAllocationSample`

Allocation sampling records allocation samples and associated stack traces. The event can contain the object's class and an allocation weight/estimate depending on the JDK.

It is useful for finding:

- Call paths creating many objects.
- High-volume allocated classes.
- Allocation bursts within a window.
- Creation of large arrays/buffers.
- Allocation hot paths that could cause GC pressure.

Allocation samples are not a complete inventory of every object created. Do not sum event counts and treat them as exact total allocations without understanding sampling weights and JDK semantics.

### 5.2. Allocation Rate and Allocation Pressure

Allocation rate is typically expressed in bytes per second. A workload can exhibit:

- **High allocation rate, low live set:** many short-lived objects; GC may run frequently without necessarily having a leak.
- **Moderate allocation rate, steadily growing live set:** objects are being retained; look for retention.
- **Allocation burst:** an operation creating many objects in a short time, causing young GCs or latency spikes.
- **Large object allocation:** large arrays or buffers can increase pressure and promotion.

Distinguish allocation from retention. JFR allocation samples show where objects are created; heap dumps/dominator trees identify which references keep objects alive.

### 5.3. More Detailed Allocation Events

Depending on JDK/settings, you may see events such as:

- **jdk.ObjectAllocationInNewTLAB**
- **jdk.ObjectAllocationOutsideTLAB**
- **jdk.ObjectAllocationSample**

These events have different semantics and costs. TLAB-related events may be recorded when an allocation triggers TLAB allocation/refill; outside-TLAB events relate to allocations taking the non-TLAB path. Do not interpret them as one event per object across all configurations.

`ObjectAllocationSample` typically suits locating allocation hot paths with more controlled overhead than recording every allocation, though settings must still be evaluated.

### 5.4. Analyzing Allocation in JMC

1. Open the Memory view or Allocation view.
2. Select the time interval to investigate.
3. View allocations by class and stack trace.
4. Identify callers generating many bytes or objects.
5. Filter by thread if the workload has multiple worker types.
6. Cross-check with GC events and heap occupancy.
7. If retention is suspected, capture a heap dump at an appropriate point and trace GC roots.

### 5.5. Allocation Churn Example

JFR shows heavy allocations of byte arrays and `String` from a parser. Young GC frequency rises, yet heap after GC remains stable.

This may be allocation churn rather than a leak. Check whether the parser allocates a new buffer per record, whether buffers can be reused or copies reduced, and re-benchmark throughput/CPU/GC after fixing.

## 6. Analyzing Locks: Monitor Contention and Thread Parks

### 6.1. `jdk.JavaMonitorEnter`

The `JavaMonitorEnter` event records a thread waiting to enter a Java monitor when contention is captured per settings/thresholds. Event duration can indicate how long the thread waited for the monitor.

Distinguish:

- Fast, uncontended monitor enter: typically generates no significant duration event.
- Prolonged monitor contention: multiple threads waiting on the same monitor, reducing concurrency.
- Thread holding a monitor too long: may be doing heavy work inside a `synchronized` block or calling I/O/native methods while still holding the lock.

The event usually includes the monitor class/identity and involved thread depending on JDK. Use stack traces to pinpoint the point of contention.

### 6.2. `jdk.JavaMonitorWait`

The `JavaMonitorWait` event relates to `Object.wait()` and how long a thread waits on a monitor condition. This mechanism differs from waiting to acquire a monitor.

When analyzing, check:

- Which thread called `wait`?
- Which condition requires `signal`/`notify`?
- Is there a timeout or an indefinite wait?
- Are producers/consumers making progress?
- Is a thread holding a monitor unexpectedly long?

`wait()` releases the corresponding monitor while waiting per Java monitor semantics; upon waking, the thread must reacquire the monitor before proceeding.

### 6.3. `jdk.ThreadPark`

The `ThreadPark` event records thread park/unpark activity, typically tied to `LockSupport.park()` and synchronization constructs built on it, such as many synchronizers in `java.util.concurrent`.

Parking is not automatically a bug. Idle thread pool workers, queue consumers, or waiting futures may park normally. Look at duration, frequency, stack, and the ratio of parked workers to workers actively processing tasks.

### 6.4. Monitors and Synchronizers Are Not the Same

- **synchronized** uses Java monitors; monitor contention can appear in `JavaMonitorEnter`.
- **ReentrantLock**, **Semaphore**, **CountDownLatch**, and many AQS-based constructs use park/queue semantics; they may appear under `ThreadPark`.
- **Object.wait()** is a monitor wait; it is distinct from `LockSupport.park()`.

Do not conclude there is no lock contention simply because `JavaMonitorEnter` has few events. The system may be waiting on AQS, conditions, semaphores, or queues.

### 6.5. Workflow for Finding Lock Bottlenecks

1. Select the window where request latency rises.
2. Inspect `JavaMonitorEnter`, `JavaMonitorWait`, and `ThreadPark`.
3. Sort by duration or total time per stack/thread.
4. Identify recurring monitors/synchronizers and call sites.
5. Identify the owner thread or signaling thread.
6. Cross-check thread dumps to see lock ownership at a snapshot.
7. Check whether critical sections contain I/O, logging, remote calls, or long computations.
8. Check whether contention scales with concurrency.
9. Fix lock scope, lock granularity, or queue design.
10. Re-measure throughput, latency, and event durations.

### 6.6. Lock Contention Example

JFR shows many long `JavaMonitorEnter` events on a cache's monitor. Stack traces show every request entering `Cache.refresh()`, which calls an HTTP service inside a `synchronized` block.

A fix could separate the remote fetch from the critical section, use single-flight refresh, or update the cache via snapshot/atomic swap. Ensure consistency and avoid creating a stampede after changing locking.

## 7. Analyzing I/O: Socket and File Events

### 7.1. Socket Events

Common events include:

- **jdk.SocketRead**
- **jdk.SocketWrite**

Events can record duration, bytes, and associated endpoint/address depending on the JDK. They help detect prolonged socket operations or abnormal I/O volumes.

When analyzing socket reads:

- Long duration may indicate a slow remote peer, network delay, the remote server not yet returning data, or a protocol waiting for additional bytes.
- Small byte counts and high frequency may indicate a chatty protocol or suboptimal buffering strategy.
- Threads may sit in native/socket read paths while CPU remains low.

When analyzing socket writes:

- Long duration may stem from full socket buffers, a slow-reading peer, or network congestion.
- Many small writes can increase syscall/round-trip overhead.
- Large byte counts and high durations can reflect payload size or backpressure.

JFR socket events do not replace packet captures or network telemetry. They provide a view at the JVM/JDK I/O call boundary and do not fully explain routing, retransmissions, or kernel network behavior.

### 7.2. File Events

Common events:

- **jdk.FileRead**
- **jdk.FileWrite**

These can record duration, bytes, and path per settings/JDK. Use them to identify prolonged file I/O, excessive logging, or large file reads.

Check:

- Which paths appear frequently?
- Bytes per operation and total bytes?
- Does duration increase as storage load rises?
- Does I/O occur on request threads or background workers?
- Are synchronous operations running on the critical path?

JFR does not necessarily observe every native filesystem operation performed by libraries outside the JDK. Cross-check OS disk metrics, native profilers, and storage telemetry when needed.

### 7.3. Thresholds and Event Volume

I/O events can be configured with thresholds so only sufficiently long operations are recorded. High thresholds shrink recordings but can miss moderately slow I/O; low thresholds capture more events and can raise overhead.

Choose thresholds based on latency objectives. For instance, if the request budget is around 200 ms, a 20–50 ms threshold can help isolate operations consuming a large share; this is merely a starting point to test, not a universal default.

### 7.4. I/O Bottleneck Example

JFR shows long `SocketRead` durations on request workers, low CPU samples, and negligible monitor contention. This indicates requests are waiting on remote responses rather than being CPU-bound.

Correlate endpoints, timeouts, retries, connection pools, downstream latency, and network metrics. Proper timeouts, connection pooling, bulkheads, or asynchronous handling may be needed; do not expand thread pools unboundedly to mask wait time.

## 8. Analyzing GC Events and Heap Behavior

### 8.1. `jdk.GarbageCollection`

The `GarbageCollection` event records a collection, including timing and collector/cause information per the JDK schema. This event places GC onto the timeline alongside request latency, CPU, and allocation.

Questions:

- How many GCs occurred during the incident?
- Did collection duration or pause duration change?
- Was the cause allocation pressure, metadata threshold, explicit request, or something else?
- Which allocation burst preceded the collection?
- Are CPU samples concentrated in GC workers?

### 8.2. Pause Phases and Concurrent Phases

Depending on collector/JDK, JFR provides phase events such as:

- **jdk.GCPhasePause**
- **jdk.GCPhaseConcurrent**
- Hierarchical or finer-grained phase events.

Distinguish:

- **Pause phase:** application threads are stopped during parts of collection requiring stop-the-world.
- **Concurrent phase:** the collector works concurrently with application threads; does not necessarily halt the entire application.

An overall GC event may encompass multiple phases. Do not naively sum durations of all phases and call it total stop-the-world pause time; phases can be nested or concurrent.

### 8.3. `jdk.GCHeapSummary`

GC heap summary events provide before/after collection heap details per configuration/JDK. Use them to see how occupancy shifts around GC.

If heap before GC is high while after GC drops sharply, allocation churn may be part of the cause. If after GC keeps climbing across multiple cycles, the live set may be growing or objects are being retained. Verify with a heap dump when reference paths are needed.

### 8.4. GC and Safepoint Correlation

GC pauses typically coordinate threads at safepoints. JFR can record GC/safepoint-related events depending on JDK/settings. If pauses are long, break down the components:

- Time for threads reaching the safepoint.
- Time for the VM operation/GC pause.
- Time spent in concurrent GC work.
- Time the application is impacted by CPU contention or scheduling.

Correlate with unified logging using `safepoint` and `gc` tags when deeper analysis is needed. JFR provides an integrated timeline; GC/safepoint logs can offer additional detail.

### 8.5. GC Pressure Example

JFR shows allocation samples rising sharply ahead of frequent young GC events; GC pauses are short but dense. Heap after GC is stable.

The initial hypothesis is allocation churn. Locate top allocation stacks, optimize object creation/copying, and re-benchmark. If heap after GC rises steadily rather than staying flat, shift to investigating retention with a heap dump.

## 9. Correlating Multiple Event Groups on the Same Timeline

Event groups reach their full meaning only when viewed side by side.

| Combined Signals | Hypothesis to Test |
|---|---|
| CPU samples concentrated in application methods, high CPU load | CPU-bound computation or expensive algorithm |
| Allocation samples rise before GC frequency | Allocation churn or burst |
| Heap after GC climbs across multiple cycles | Live set growth or retention |
| High `JavaMonitorEnter` duration alongside request latency | Monitor contention on critical path |
| `ThreadPark` rises while CPU is low | Workers waiting on queues, futures, semaphores, or conditions |
| High `SocketRead` duration, low CPU samples | Downstream/network wait |
| High `FileWrite` duration alongside I/O pressure | Storage/logging bottleneck |
| GC pause coincides with latency spike | GC may contribute to tail latency |
| Long GC concurrent phase alongside CPU saturation | Collector and application competing for CPU |
| High native method samples/CPU but low Java samples | Native code or JNI path needing OS/native profiling |

A hypothesis requires at least two independent sources of evidence when multiple explanations compete. For instance, long `SocketRead` with low CPU suggests a network wait, but downstream metrics and request tracing are needed to identify which service is slow.

## 10. Analyzing Recordings with the `jfr` CLI

### 10.1. Summary

```bash
jfr summary /secure-dumps/runtime-profile.jfr
```

Summary reports recording duration, event count, and basic statistics by event type. Start here to see what the recording contains.

### 10.2. Printing an Event Group

```bash
jfr print --events jdk.ExecutionSample,jdk.ObjectAllocationSample /secure-dumps/runtime-profile.jfr
```

Examples filtering I/O and GC events:

```bash
jfr print --events jdk.SocketRead,jdk.SocketWrite,jdk.FileRead,jdk.FileWrite /secure-dumps/runtime-profile.jfr
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.GCPhaseConcurrent,jdk.GCHeapSummary /secure-dumps/runtime-profile.jfr
```

Available event names and fields depend on JDK/settings. If an event is absent from the recording, check metadata and event configuration before concluding the application had no such activity.

### 10.3. Filtering by Time and Formatting

`jfr print` supports filtering/formatting options depending on JDK, such as time range filtering or JSON/XML output. Check:

```bash
jfr help print
jfr help summary
```

For large recordings, filter events and time ranges before printing. Dumping all events to the terminal can create massive output and obscure the signal.

### 10.4. Using JMC

JMC is usually more effective than the CLI when interactively exploring timelines, stack trees, histograms, and the event browser. A typical workflow:

1. Open the `.jfr` file in JMC.
2. Inspect recording overview to confirm duration and event counts.
3. Select the incident window.
4. Open CPU/Method Profiling.
5. Open Memory/Allocation.
6. Open Locks/Threads.
7. Open I/O.
8. Open Garbage Collections.
9. Select specific events to inspect stacks and fields.
10. Document timestamps, threads, stacks, and hypotheses.

Tab/view names may vary across JMC versions.

## 11. Custom Settings and Event Selection

### 11.1. `default` and `profile`

Common settings include `default` and `profile`. `default` targets lighter recordings/background observation; `profile` usually captures more events/stacks for investigation. Exact details vary by JDK.

Do not default to running `profile` continuously on every instance without measuring overhead. Choose based on the question and required duration.

### 11.2. Custom `.jfc`

JFR settings can be customized via `.jfc` files to toggle events and set thresholds, periods, and stack traces. You can start from settings bundled with the JDK and adjust them.

A strategy:

- Enable `ExecutionSample` to find CPU hot paths.
- Enable allocation sampling to find allocation hot paths.
- Enable monitor/park events to investigate contention.
- Enable socket/file I/O events with appropriate thresholds.
- Enable GC/heap summary events to correlate collections and heap.
- Enable stack traces or event detail only where needed.

Do not enable every event at low thresholds just because you can. Event volume and stack traces can inflate recording size and overhead.

### 11.3. Inspecting Event Metadata

The JDK can expose event/setting metadata via JFR tooling or JMC. Use the exact runtime's metadata to verify:

- Does the event exist?
- Is the event enabled?
- Does the event have a threshold/period?
- Are stack traces enabled?
- What fields does the event have?
- Is the event throttled or limited by sampling?

Never take a schema from one JDK version and assume it matches every vendor/version.

## 12. Using the JFR API in Applications

Besides `jcmd`, applications can create recordings using the `jdk.jfr.Recording` API. Example:

```java
import jdk.jfr.Recording;
import java.nio.file.Path;
import java.time.Duration;

public final class RecordingExample {
    public static void capture() throws Exception {
        try (Recording recording = new Recording()) {
            recording.setName("targeted-capture");
            recording.setToDisk(true);
            recording.setMaxSize(64L * 1024 * 1024);
            recording.setMaxAge(Duration.ofMinutes(2));
            recording.start();

            // Perform workload to observe.
            runWorkload();

            recording.stop();
            recording.dump(Path.of("targeted-capture.jfr"));
        }
    }

    private static void runWorkload() {
        // Application operation.
    }
}
```

This example illustrates the lifecycle. In real applications, do not create a new recording per request. Manage recording control permissions, names, durations, disk limits, and shutdown lifecycle in a bounded administrative component.

Applications can also define custom events using the `jdk.jfr.Event` API to record business milestones or correlation identifiers. Never place personal data, tokens, or sensitive payloads into custom events.

## 13. Overhead, Sampling Bias, and Interpretation Limits

### 13.1. Overhead

Overhead depends on:

- Number of enabled events.
- Sampling frequency.
- Stack trace depth and number of events with stacks.
- Thresholds of duration events.
- Recording duration.
- Disk recording, buffer sizes, and write rate.
- Workload, CPU, JDK, and collector.

Start with lightweight settings, reproduce the incident in a short window, and add detail if needed.

### 13.2. Sampling Bias

Sampling does not record every operation. Very short methods may receive few samples despite frequent calls; long methods may appear more often. Allocation sampling is weighted and samples according to runtime mechanisms.

Use samples to pinpoint areas to investigate, then verify with benchmarks, counters, traces, or targeted instrumentation.

### 13.3. Thresholds Can Hide Short Events

If only I/O/lock events exceeding a threshold are recorded, shorter operations will not appear. Too high a threshold can miss hundreds of moderate operations adding up to a bottleneck; too low a threshold can produce excessive events.

Choose thresholds based on latency budgets and duration distributions.

### 13.4. JFR Is Neither a Packet Capture Nor a Full Native Profiler

JFR observes instrumented JVM/JDK events. It does not necessarily capture every syscall, native allocation, kernel scheduling detail, or packet retransmission. When Java samples do not explain CPU, use an OS/native profiler. When socket events do not explain network issues, use network telemetry/packet diagnostics through authorized workflows.

### 13.5. JFR Does Not Prove Causation by Correlation Alone

Two events occurring at the same time do not mean the first caused the second. For example, a GC pause coinciding with a latency spike may be the cause or both may be caused by a load spike. Verify ordering, duration, thread/request correlation, and independent data.

## 14. Symptom-Driven Investigation Workflows

### 14.1. High CPU

1. Start a recording with appropriate settings during the CPU spike window.
2. Inspect `ExecutionSample` by thread and call tree.
3. Cross-check `ThreadCPULoad`/`CPULoad` if present.
4. Separate application threads from GC/compiler/runtime threads.
5. If native CPU is suspected, use an OS/native profiler.
6. Benchmark the hot-path method and re-measure after fixing.

### 14.2. Rising Allocation/GC

1. Select the incident window showing GC/allocation pressure.
2. Inspect allocation samples by class and stack.
3. Inspect `GarbageCollection`, pause phases, and heap summaries.
4. If after-GC heap is stable, prioritize investigating allocation churn.
5. If after-GC heap climbs, capture a histogram and then a heap dump to locate retained objects.
6. Optimize allocation or lifecycle and re-measure GC/latency.

### 14.3. Lock Contention

1. Inspect `JavaMonitorEnter`, `JavaMonitorWait`, and `ThreadPark`.
2. Sort by duration, stack, and thread.
3. Cross-check thread dumps to identify owners/waiters.
4. Check whether critical sections include I/O or lengthy work.
5. Fix lock scope/order or concurrency design.
6. Compare contention duration, throughput, and p95/p99.

### 14.4. Slow I/O

1. Inspect socket/file events by duration and bytes.
2. Filter by thread and endpoint/path.
3. Cross-check request traces and downstream/storage metrics.
4. Check timeouts, retries, connection pools, and backpressure.
5. Verify no I/O happens inside `synchronized` blocks.
6. Re-measure latency and event durations.

### 14.5. GC Pauses or CPU Contention

1. Inspect GC events and phase timelines.
2. Correlate execution samples across GC workers and application threads.
3. Check heap before/after, allocation rate, and live set.
4. Check safepoint logs if time-to-safepoint dominates.
5. Cross-check CPU quotas/throttling and container metrics.
6. Change collector/heap flags only after identifying the dominant factor.

## 15. Protecting Recordings and Production Operations

JFR recordings can contain:

- Internal class, package, method names, and stack traces.
- Thread names, endpoints, hostnames, or file paths.
- Request context if recorded by custom events.
- Runtime details and application structure.

Safe practices:

- Write files to a volume with restricted permissions.
- Do not place recordings in web roots or publicly shared directories.
- Do not put tokens, passwords, request bodies, or personal data into custom events.
- Enforce a retention policy and delete recordings after the investigation window.
- Restrict attach permissions and JFR control access.
- Monitor disk/repository space for continuous recordings.
- Record metadata for PID, JDK, settings, and incident timestamps.
- Share files only via organization-approved channels.

In containers, check writable paths, ephemeral storage quotas, and filesystem permissions. Recordings can fill disk even when heap and RSS remain stable.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Execution samples are exact method call counts | They are statistical samples, not invocation counters |
| Zero samples means a method consumes no CPU | Short/rare methods can be missed |
| Allocation samples record every object | They are allocation samples; understand weights/semantics |
| High allocation automatically means a memory leak | Allocation churn and retention are two distinct issues |
| `JavaMonitorEnter` covers all lock types | AQS/park/synchronizers can appear via `ThreadPark` or other events |
| `ThreadPark` is always a bottleneck | Idle workers or queue waiters can park normally |
| Long `SocketRead` proves the network is broken | It can be caused by the peer, protocol, backpressure, or remote application |
| JFR records every native syscall | JFR records instrumented events; use OS/native profilers for the rest |
| GC event duration equals stop-the-world pause | Overall events may include concurrent phases; distinguish pause phases |
| Summing all GC phase durations gives total pause | Phases can be nested or concurrent |
| `profile` has zero overhead | `profile` settings still carry a cost and vary by JDK |
| Running recording with no events means no activity | Events may be disabled, high-thresholded, or unsupported |
| Correlation equals causation | Additional evidence and ordering/impact checks are required |
| JFR replaces heap dumps | JFR is a timeline; heap dumps give the object graph and GC roots |

## 17. Standard Workflow for a Profiling Session

1. **State the question:** CPU, allocation, locks, I/O, or GC?
2. **Confirm runtime:** PID, JDK, flags, collector, container limits.
3. **Select recording settings:** `default`/`profile`/custom based on events to observe.
4. **Bound scope:** duration, max age, max size, and output path.
5. **Record baseline:** workload, request rate, latency, CPU, heap, and RSS.
6. **Start recording:** use `jcmd` or JFR API per operational permissions.
7. **Reproduce/wait for incident:** record timestamps and safe correlation IDs, avoiding sensitive data.
8. **Dump/stop recording:** preserve the exact window needing analysis.
9. **Check summary:** verify event counts, time span, and recording completeness.
10. **Analyze by group:** CPU, allocation, locks, I/O, and GC.
11. **Correlate:** MXBeans, GC logs, thread dumps, heap dumps, NMT, and OS metrics.
12. **Write hypothesis:** state evidence, alternative explanations, and confidence level.
13. **Test change:** benchmark under an equivalent workload.
14. **Verify:** compare latency, throughput, CPU, allocation, lock duration, I/O, and GC.
15. **Store/delete artifacts:** follow access control and retention policies.

## 18. Post-Lesson Self-Check

1. What data fields can a JFR event contain?
2. Distinguish between instant events and duration events.
3. What does `jdk.ExecutionSample` tell you and what can it not prove?
4. Why are execution samples not a wall-clock latency profile?
5. How does `jdk.ObjectAllocationSample` help find allocation hot paths?
6. How does allocation churn differ from object retention?
7. Distinguish between `JavaMonitorEnter`, `JavaMonitorWait`, and `ThreadPark`.
8. Why is `ThreadPark` not automatically a lock bottleneck?
9. What factors can cause long socket read durations?
10. Distinguish between `GarbageCollection`, `GCPhasePause`, `GCPhaseConcurrent`, and `GCHeapSummary`.
11. Why should you not sum every GC phase duration into stop-the-world pause time?
12. When should you use `default`, `profile`, or custom `.jfc` settings?
13. In what workflow are `JFR.start`, `JFR.dump`, `JFR.stop`, and `JFR.check` used?
14. What kinds of activity can JFR miss that require an OS/native profiler?
15. What sensitive data can appear inside a recording?
16. Which tools should JFR be correlated with to verify hypotheses?

## References

- [JDK Flight Recorder documentation](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html)
- [Java Flight Recorder command jcmd](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html)
- [JFR command-line tool jfr](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html)
- [JDK Flight Recorder API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.jfr/jdk/jfr/package-summary.html)
- [Java Mission Control](https://www.oracle.com/java/technologies/jdk-mission-control.html)

## Key Takeaways

JFR records events with timestamps, durations, and schema-defined fields to reconstruct JVM activity over time. `ExecutionSample` locates CPU hot paths but is sampled; `ObjectAllocationSample` locates allocation hot paths but does not record every object and does not prove retention. `JavaMonitorEnter`, `JavaMonitorWait`, and `ThreadPark` describe distinct wait types; socket/file events reveal I/O durations and bytes; `GarbageCollection`, GC pause/concurrent phases, and heap summaries correlate collections with latency and memory. Use `jcmd`/`jfr` or JMC to manage and analyze recordings, choose settings/thresholds/durations according to the question, and correlate with GC logs, thread/heap dumps, MXBeans, and OS metrics. Sampling, event coverage, and thresholds have limits; correlation is not causation. Protect recordings, bound size, and delete them per retention policy.