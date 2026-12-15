# Choosing the Right JFR Event Types for the Question Being Measured (Java 17+)

## 1. Principle: Start from the Question, Not from the Event List

Java Flight Recorder (**JFR**) is an event-recording tool built into the JVM for analyzing performance, resources, and runtime behavior. A recording can contain many kinds of information: execution samples, CPU load, garbage collection, memory allocation, lock contention, I/O, exceptions, custom application-defined events, and more.

A common pitfall: **enabling as many events as possible**, opening the `.jfr` file, and looking for any chart that seems unusual. This approach easily generates excess data, increases recording overhead, makes causality harder to determine, and misses the events actually needed for the question under investigation.

A better workflow:

1. Ask a **measurable question**: "Which code is driving CPU up?", "Why does response time spike occasionally?", "Is GC causing pauses?", "Which threads are waiting on locks?".
2. Identify the **quantities to observe**: CPU load, stack samples, pause duration, I/O bytes/latency, monitor contention time, allocation volume, etc.
3. Select **event types that directly measure** those quantities, then add only supporting events that help explain the cause.
4. Choose an appropriate **recording window**, `threshold`, `period`, stack traces, and detail level.
5. Collect during the **period when the issue actually occurs**, analyze, correlate with other metrics/logs/traces, and expand event selection only when untested hypotheses remain.

**Version context:** Java 14 brought several observability and JFR enhancements, while JFR remains a current tool on modern JDKs. This lesson uses **stable events and APIs suitable for Java 17/21+**, requiring no preview flags or legacy knowledge. Specific event sets and defaults can differ across JVM versions, vendors, and recording configurations; verify in your actual environment.

## 2. What Is a JFR Event, and What Properties Does It Have?

An **event** is a record of a runtime activity or state. It has an **event type** (for example, `jdk.CPULoad` or `jdk.GarbageCollection`), a timestamp, and fields defined by that type. Some events carry **duration**, **thread**, **stack trace**, or metric fields such as CPU load, heap data, or bytes read/written.

Not all event types behave the same way:

| Group | Meaning | Example |
| --- | --- | --- |
| **Sample** | Samples activity periodically rather than recording every call | `jdk.ExecutionSample` |
| **Periodic/statistical** | Records metric snapshots on a periodic cadence | `jdk.CPULoad`, `jdk.ThreadCPULoad` |
| **Duration event** | Records an activity with start/end timestamps; typically has a threshold | `jdk.SocketRead`, `jdk.JavaMonitorEnter` |
| **Lifecycle/count** | Records that an event occurred, or aggregates periodically | `jdk.GarbageCollection`, `jdk.ExceptionStatistics` |
| **Custom application event** | Ties business activity to timestamps and runtime context | Application-defined `demo.WorkStep` |

**An enabled event is not guaranteed to appear in a recording.** There may have been no matching activity, durations may have stayed below threshold, the sampling period may have been too short, or the recording window may not have overlapped with the issue.

Conversely, **a frequently occurring event does not prove it is the root cause**. You must examine timestamps, durations, stack traces, accompanying events, and a baseline comparison.

## 3. Event Selection Table by Practical Question

| Question to measure | Starting events to inspect | Additional events if needed | Interpretation notes |
| --- | --- | --- | --- |
| **When does JVM CPU increase?** | `jdk.CPULoad` | `jdk.ThreadCPULoad`, `jdk.ExecutionSample` | CPU load shows usage level; it does not identify the responsible method |
| **Which functions/call stacks are busiest?** | `jdk.ExecutionSample` | `jdk.NativeMethodSample`, `jdk.CPULoad` | Stack samples indicate hotspot trends, not exact invocation counts |
| **Is the service slow during GC?** | `jdk.GarbageCollection`, `jdk.GCPhasePause` | `jdk.GCHeapSummary`, allocation events | Compare pause intervals against latency spike timestamps |
| **Where is memory being allocated?** | `jdk.ObjectAllocationSample` | `jdk.ThreadAllocationStatistics` | Sample events help locate allocation sites; not a census of every object |
| **Are threads waiting on `synchronized`?** | `jdk.JavaMonitorEnter` | `jdk.ThreadPark`, stack traces | Monitor contention differs from thread parking and other wait mechanisms |
| **Are network reads slow?** | `jdk.SocketRead` | `jdk.SocketWrite`, custom request events | Socket I/O duration alone does not prove the remote server is slow |
| **Is file read/write slow?** | `jdk.FileRead`, `jdk.FileWrite` | Task-level custom events | Use duration, bytes, file path, and thread to identify the cause |
| **Are exceptions occurring abnormally?** | `jdk.ExceptionStatistics` | `jdk.JavaExceptionThrow` with bounded time/scope | Per-throw events can be very numerous and expensive |
| **Why is startup/task execution slow?** | `jdk.ExecutionSample`, `jdk.ClassLoad` | Custom duration events | Task start/end markers are needed to distinguish phases |

These are **starting suggestions**, not a default list to enable all at once. A CPU investigation might only need CPU load and execution samples; a network latency investigation might need socket events and request markers. Choose based on the **hypothesis under test**.

### Checking event names on your JVM

Names like `jdk.GarbageCollection` or `jdk.ObjectAllocationSample` are event type names, not arbitrary Java class names. When switching to a different JDK or vendor, confirm the event is present and supported.

You can use the JFR API:

```java
import jdk.jfr.FlightRecorder;
import jdk.jfr.EventType;

for (EventType type : FlightRecorder.getFlightRecorder().getEventTypes()) {
    if (type.getName().startsWith("jdk.")) {
        System.out.println(type.getName());
    }
}
```

This is a **snippet placed inside a method** of a program with the JFR module, not a standalone Java class. It lists the event types known to the current JFR runtime. The exact list depends on the runtime. To inspect metadata from a recording file, you can use the JDK's `jfr metadata` tool when supported by your tool version.

## 4. Example 1: High CPU — Pairing CPU Metrics with Execution Samples

**Question:** "From 14:00 to 14:02, process CPU spiked sharply. Which methods were busiest during that period?"

Start with:

- `jdk.CPULoad`: JVM/machine CPU load over time.
- `jdk.ExecutionSample`: stack samples of active Java threads, used to identify frequently occurring code paths.
- `jdk.ThreadCPULoad`: helps distinguish threads with notable CPU usage when supported by the runtime/config.

**How to analyze:** Locate the high-CPU window, filter execution samples within that interval, group by stack/frame or thread, and compare against a normal window. Do not conclude a method uses exactly "40% CPU" merely because it accounts for 40% of events in an unnormalized set: sample counts, thread types, sampling mechanics, and window length all affect interpretation.

Do not turn on all allocation events just because CPU is high; first gather evidence on whether CPU is spent on heavy allocation/GC or business logic. If many GC events appear concurrently, adding GC and allocation events is justified.

## 5. Example 2: Application Latency Spikes — Needing Both Infrastructure Events and Business Markers

**Question:** "Why does an API occasionally take several seconds even though its median is fast?"

You can break down hypotheses:

- **Network wait:** inspect `jdk.SocketRead` and `jdk.SocketWrite`.
- **File wait:** inspect `jdk.FileRead` / `jdk.FileWrite`.
- **Monitor contention:** inspect `jdk.JavaMonitorEnter`.
- **Thread park/waiting on scheduler or synchronization:** inspect `jdk.ThreadPark`.
- **GC pauses:** correlate `jdk.GarbageCollection` and `jdk.GCPhasePause`.
- **CPU-bound:** correlate `jdk.ExecutionSample` and CPU load.

However, JVM-level JFR events do not inherently know **request IDs** or the boundaries of each HTTP request. To answer *which request was slow*, supplement with:

1. A custom JFR duration event for a business phase, e.g., `demo.WorkStep`.
2. External request tracing/logs/metrics to link the user-visible latency interval to runtime phases.
3. Synchronized time intervals and necessary identifiers, avoiding unnecessary sensitive data.

**Do not equate a long `jdk.SocketRead` duration with "slow network bandwidth."** That duration describes the time spent in the read operation; examine load patterns, byte counts, timestamps, and application logic. Similarly, `jdk.ThreadPark` describes parking, whose cause might be normal synchronization rather than a bug.

## 6. Example 3: GC and Allocation Pressure — Two Different Questions

**Question A:** "Is GC causing pauses that spike latency?"

Prioritize:

- `jdk.GarbageCollection` to track GC cycles.
- `jdk.GCPhasePause` to inspect pause phases relevant to the collector/runtime.
- `jdk.GCHeapSummary` to view heap state changes around recorded events.

Compare **pause timestamps** against **latency spikes**. Seeing many GC events in a JVM does not mean all of them cause long pauses; examine the collector, pause durations, and application context.

**Question B:** "Which methods are creating many objects and driving a high allocation rate?"

Prioritize `jdk.ObjectAllocationSample` (if available on your JVM) to capture **allocation source samples**, or `jdk.ThreadAllocationStatistics` for per-thread totals. For finer detail, look at specialized allocation events such as `jdk.ObjectAllocationInNewTLAB` and `jdk.ObjectAllocationOutsideTLAB` when supported and after evaluating overhead.

**Distinctions:**

- Allocation samples **do not** report every single object ever created.
- A high allocation rate **does not** prove a memory leak by itself.
- A memory leak requires evidence of retained live objects, post-GC heap growth trends, and appropriate retention analysis; JFR allocation samples primarily pinpoint where allocations occur.

## 7. Example 4: Locks and Thread Contention

**Question:** "Are requests waiting on each other when multiple threads mutate shared resources?"

The primary event is typically `jdk.JavaMonitorEnter`, which reports monitor entry attempts causing **contention** that satisfy recording conditions. Choosing a threshold such as `20 ms` focuses on waits long enough to affect latency.

You can add:

- `jdk.ThreadPark` when threads commonly park via `LockSupport` or synchronizers built on it.
- Stack traces to identify the code paths leading to the wait.
- Custom events for request phases, tying a long wait to the executing task.

**Trap:** Not every entry into a `synchronized` block produces a `jdk.JavaMonitorEnter` event; this event targets configured **monitor contention**, not every uncontended monitor entry. A thread in `WAITING` state does not automatically prove a deadlock. If suspecting a deadlock, also collect thread dumps and dedicated diagnostics rather than inferring from a single event type.

## 8. Three Key Tuning Knobs: `enabled`, `threshold`, `period`

An event type typically has **settings**. Common settings include:

| Setting | Meaning | When adjusting |
| --- | --- | --- |
| `enabled` | Whether to record this type | Disable unrelated groups; enable those testing the hypothesis |
| `threshold` | Minimum duration for a **duration event** to be recorded | Choose based on meaningful latency; high thresholds miss frequent short operations |
| `period` | Interval between emissions/samples for applicable events | Shorter periods yield finer detail but can increase volume |
| `stackTrace` | Whether to capture a stack trace if supported by the event | Enable when attributing to code paths; adds overhead and data |
| `cutoff` | Duration-related setting on certain events/configs | Not present on all events; check metadata for the specific type |

**Not every event supports or needs every setting.** For instance, `jdk.CPULoad` pairs with `period`, while `jdk.JavaMonitorEnter` pairs with `threshold`. Do not apply the same setting blindly across all types and expect identical effects.

JFR API usage example:

```java
recording.enable("jdk.CPULoad")
         .withPeriod(java.time.Duration.ofSeconds(1));

recording.enable("jdk.JavaMonitorEnter")
         .withThreshold(java.time.Duration.ofMillis(20))
         .withStackTrace();
```

This snippet belongs inside a method with a `recording` variable of type `jdk.jfr.Recording`, not a standalone program. It illustrates **choosing distinct collection settings** for two event types.

### Choose thresholds to answer the question, not to make numbers look clean

If the issue is occasional `1 s` requests, a `20 ms` socket event threshold helps isolate slow reads. But if the issue is `1000` operations of `1 ms` each adding up, a `20 ms` threshold drops all of them. Determine **whether the slowdown comes from a few expensive calls or many tiny ones** before setting thresholds.

Sampling is similar: coarse periods miss short bursts; dense periods can raise overhead and recording size. No single setting fits every environment.

## 9. Targeted Recording Configuration with the JFR API

The following Java 17+ example creates a recording enabling only the event types needed for hypotheses about **CPU, GC, and monitor contention**, plus a **custom event** describing a business processing step. The program then reads back the recording to verify the custom event was stored.

**File `Main.java`:**

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class Main {
    @Name("demo.WorkStep")
    @Label("Work Step")
    static class WorkStep extends Event {
        @Label("Operation")
        String operation;
        @Label("Items")
        int items;
    }

    public static void main(String[] args) throws Exception {
        Path output = Path.of("targeted.jfr");
        try (Recording recording = new Recording()) {
            recording.enable(WorkStep.class)
                    .withThreshold(Duration.ZERO)
                    .withStackTrace();
            recording.enable("jdk.CPULoad")
                    .withPeriod(Duration.ofSeconds(1));
            recording.enable("jdk.GarbageCollection");
            recording.enable("jdk.JavaMonitorEnter")
                    .withThreshold(Duration.ofMillis(20))
                    .withStackTrace();

            recording.start();

            WorkStep event = new WorkStep();
            event.operation = "validate";
            event.items = 3;
            event.begin();

            long sum = 0;
            for (int i = 0; i < 100_000; i++) {
                sum += i;
            }
            if (sum < 0) {
                throw new IllegalStateException();
            }

            event.end();
            event.commit();
            recording.stop();
            recording.dump(output);
        }

        List<RecordedEvent> all = RecordingFile.readAllEvents(output);
        long count = all.stream()
                .filter(e -> e.getEventType().getName().equals("demo.WorkStep"))
                .count();
        RecordedEvent step = all.stream()
                .filter(e -> e.getEventType().getName().equals("demo.WorkStep"))
                .findFirst().orElseThrow();

        System.out.println("CUSTOM_COUNT=" + count);
        System.out.println("OPERATION=" + step.getString("operation"));
        System.out.println("ITEMS=" + step.getInt("items"));
        System.out.println("DURATION_VALID=" + !step.getDuration().isNegative());
        System.out.println("FILE_EXISTS=" + (Files.size(output) > 0));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 -encoding UTF-8 Main.java
java Main
```

**Verified stdout:**

```text
CUSTOM_COUNT=1
OPERATION=validate
ITEMS=3
DURATION_VALID=true
FILE_EXISTS=true
```

The program creates `targeted.jfr` in the current working directory. This is diagnostic data: manage its lifecycle and access permissions when running on real systems.

**Mechanism breakdown:**

1. `recording.enable(WorkStep.class)` selects the custom application event `demo.WorkStep`. `begin()`/`end()` measure the step duration and `commit()` writes the event to JFR.
2. `recording.enable("jdk.CPULoad").withPeriod(...)` enables CPU data during the recording **if an event is emitted**. Because the program runs in under one second, there may be no actual `jdk.CPULoad` event in the file; this is **not an error**.
3. `jdk.GarbageCollection` and `jdk.JavaMonitorEnter` are enabled but may not occur in this example run. Avoid writing tests asserting that every enabled event type must have at least one record.
4. `RecordingFile.readAllEvents` reads the file and filters by **event type name** to retrieve the custom event. For very large recordings, loading all events into memory can be resource-heavy; when analyzing large recordings, consider sequential reading APIs or JFR analysis tools.
5. `DURATION_VALID=true` only confirms the duration is non-negative; it does **not** prove the business step was slow enough to constitute a performance issue. Baselines, comparisons, and realistic hypotheses are needed.

The `@Name` and `@Label` annotations and `jdk.jfr` APIs are the current mechanism for custom events. Instead of recording all business details, record only fields needed for measurement; avoid placing passwords, tokens, or unnecessary personal data in events.

## 10. Collecting on a Running JVM with `jcmd` and `jfr`

You do not have to modify code to start a measurement. With the JDK's `jcmd` tool, first identify the PID of the Java process:

```bash
jcmd -l
```

Suppose the target Java process in this example has PID `4242`. To record for 60 seconds using the standard profiling configuration:

```bash
jcmd 4242 JFR.start name=investigate settings=profile duration=60s filename=investigate.jfr
```

For production targets, **evaluate overhead** and operational policies before choosing `settings=profile`; do not treat it as a safe default for every workload. The JDK ships built-in configurations like `default` and `profile`, and actual event sets and settings can differ across versions.

While the recording is running, you can inspect its status:

```bash
jcmd 4242 JFR.check
```

If you need a snapshot while the recording is still active, use `JFR.dump` with the recording name and an appropriate file path:

```bash
jcmd 4242 JFR.dump name=investigate filename=investigate-now.jfr
```

The syntax above illustrates the workflow; PID `4242` is only an example and must be replaced by the actual PID from `jcmd -l`. Attach ability also depends on OS permissions, tool versions, and process configuration.

Once you have the file, inspect the **event count summary** and filter the types relevant to your question:

```bash
jfr summary investigate.jfr
jfr print --events jdk.CPULoad,jdk.ExecutionSample investigate.jfr
```

`jfr summary` shows event types, counts, and sizes in the recording. `jfr print --events ...` selects specific event types for detailed viewing. JFR tools can provide additional views, so there is no need to dump the entire JFR file at the start.

### Note on output

There is no fixed stdout for `jcmd JFR.start` or `jfr summary` across all machines. PIDs, recording times, CPU, thread activity, file size, event counts, and order depend on the **actual application**. Do not copy sample output and expect identical results on every measurement run.

## 11. How to Determine Which Events Actually Need to Be Enabled

To reduce the risk of recording useless data, sketch a small measurement table before starting a recording:

| Decision component | Question to answer |
| --- | --- |
| **Goal** | Are users seeing slowness, high CPU, rising memory, or deadlocks? |
| **Observed metric** | Latency, CPU%, GC pause duration, I/O bytes, contention time? |
| **Primary event** | Which type directly measures that metric? |
| **Explanatory events** | Which stack traces, allocation samples, custom events, or timestamp correlations are needed? |
| **Scope** | A single request, one peak minute, a few GC cycles, or startup? |
| **Resolution** | What sampling `period` and duration `threshold` suffice to detect the phenomenon? |
| **Cost** | Disk size, overhead, sensitive data, storage/collection feasibility? |
| **Decision criterion** | What observation will confirm or refute the initial hypothesis? |

Example of an intentional measurement:

- **Hypothesis:** API is slow due to monitor contention.
- **Primary event:** `jdk.JavaMonitorEnter` with a threshold suited to the latency under investigation.
- **Secondary events:** a custom event recording the API phase duration, plus `jdk.ThreadPark` if park-based waiting is suspected.
- **Analysis:** find long waits coinciding with slow API windows, inspect blocked thread stack traces; if no evidence appears, shift to investigating network, GC, or CPU.
- **Do not start by:** enabling exception throws, all allocation events, class loading, and file I/O simultaneously without a supporting hypothesis.

## 12. Analyzing Results and Avoiding False Conclusions

### 12.1. Look at proportions, timing, and correlation

A single long event duration does not necessarily explain an entire slow request; a request may experience network wait, CPU work, and GC together. Therefore:

1. Select the **problematic time window**.
2. Align events occurring during the same period.
3. Inspect stack traces, threads, or related custom markers.
4. Compare with a **normal baseline window** under similar load.
5. Re-measure after system changes.

### 12.2. Do not treat sample counts as execution counts

`jdk.ExecutionSample` does not record every method invocation. Many samples on a frame indicate that the frame appeared frequently at sampling instants, not "the method was called exactly N times." The same applies to allocation samples: sample count does not equal total objects allocated.

### 12.3. Do not treat missing events as absence of a problem

`jdk.SocketRead` may omit a fast read due to threshold; `jdk.CPULoad` may not appear if the recording is shorter than its period; missing GC events may simply mean no GC occurred during that window. Before concluding "it did not happen," check **whether the type was enabled, supported on the runtime, its threshold/period, and the recording window**.

### 12.4. Overhead and reliability

JFR is designed for low-overhead event collection in common configurations, but **not every type or setting is free**. Recording very frequent events, deep stack traces, or exception throws under heavy load can raise overhead and data volume. Test with a representative workload.

A single recording is also not self-sufficient proof of root cause. High CPU may involve GC, JIT compilation, application logic, or native code; latency may involve systems outside the JVM. Use JFR as one part of your observability stack, not as a replacement for metrics, logs, distributed traces, and benchmarks.

## 13. Common Mistakes When Selecting Events

| Mistake | Why it leads to wrong conclusions | How to fix |
| --- | --- | --- |
| Enabling all events before asking a question | Huge data, high noise, hard-to-control overhead | Pick one hypothesis and 2–4 key events first |
| Looking for hotspots using only `jdk.CPULoad` | Shows CPU metric only, no stacks | Add `jdk.ExecutionSample` and filter by time |
| Looking for allocation sources using only heap size | Overall heap does not pinpoint where objects are created | Add `jdk.ObjectAllocationSample` as appropriate |
| Treating every `jdk.GarbageCollection` as a long pause | Fails to distinguish collector, phases, and duration | Check `jdk.GCPhasePause` and correlate with latency |
| Treating `jdk.JavaMonitorEnter` as counting every `synchronized` | It targets recorded contention | Check threshold and specific wait mechanisms |
| Seeing no `jdk.SocketRead` and concluding no I/O occurred | Event may be disabled, threshold too high, or outside window | Check settings, period, I/O type, and workload |
| Treating `jdk.ExecutionSample` count as call count | It is sampling, not per-invocation tracing | Use sample ratios and supplementary measurements |
| Enabling `jdk.JavaExceptionThrow` on uncontrolled workloads | Event volume can be massive | Start from statistics or a short recording |
| Assuming an event type exists on every JDK | JVM/vendor/versions differ | Verify via API/metadata on the target environment |
| Recording only when idle | Peak-load issues do not appear | Choose a recording window matching load |
| Creating a huge JFR file and loading it all into heap | Wastes memory and increases processing time | Use filtering tools or streaming for large data |
| Writing user IDs/tokens into events | Risks exposing sensitive data in analysis files | Restrict fields and secure diagnostic file permissions |

## 14. Self-Check

**Question 1.** JVM CPU increases—should you start with `jdk.SocketRead`, or `jdk.CPULoad` and `jdk.ExecutionSample`?

**Answer:** Start with CPU load to learn *when/how much*, and execution samples to find *which code paths* are busiest. Add socket events only if there is an I/O hypothesis.

**Question 2.** Why can't `jdk.GCHeapSummary` alone prove an object is leaking?

**Answer:** Heap summary reflects overall heap state, not which exact objects remain alive or why. Retention/dominator analysis and additional evidence are required.

**Question 3.** `jdk.JavaMonitorEnter` does not appear after 10 seconds of recording. Can we say the program never has lock contention?

**Answer:** No. Verify whether the event was enabled, what threshold was set, whether recording overlapped with contention, and whether the lock/wait type is actually reflected by this event type.

**Question 4.** Does each `jdk.ObjectAllocationSample` represent exactly one object in the entire program?

**Answer:** No. It is a sampling mechanism, not an exhaustive log of every allocation.

**Question 5.** If you care about the duration of a specific business phase unknown to JVM events, what should you do?

**Answer:** Create a custom JFR duration event (or add suitable markers), record the phase name and minimal necessary fields, and correlate it with JVM events over the same time range.

**Remember:** Choose JFR events **by the measurement question first**, and only then set `enabled`, `period`, `threshold`, and stack traces. Combine a few **primary events** with **explanatory events** and **business markers**, analyze within the exact problematic window, verify actual metadata/settings, and confirm hypotheses. JFR is strong evidence, not a substitute for disciplined measurement and correlation.

### Official References

- [JDK Flight Recorder API — Package `jdk.jfr`](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/package-summary.html).
- [JDK Flight Recorder consumer API — `RecordingFile`](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html).
- [Java SE — `jdk.jfr.Recording`](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/Recording.html).
- [Java `jcmd` command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html).
- [Java `jfr` command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jfr.html).