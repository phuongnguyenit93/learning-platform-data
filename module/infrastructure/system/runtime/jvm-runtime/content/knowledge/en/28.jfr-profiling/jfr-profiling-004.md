# Java Mission Control and Reading Profiles Along a Timeline

Java Flight Recorder (JFR) collects events about JVM and application activity over a period of time. Java Mission Control (JMC) is the toolset used to open, filter, visualize, and analyze those recordings. When reading a JFR file in JMC, an effective approach is to start from the **timeline**, pinpoint the problematic window, and correlate the groups of events occurring in that same window.

A recording is more than just a list of events. It contains timestamps, durations (for duration events), threads, stack traces, payloads, and metadata depending on the event type. Looking at the timeline helps answer "what happened before, during, and after latency increased?", while event tables and stack traces identify which activities consumed time or resources.

This lesson focuses on using JMC to read a recording along a timeline: opening a recording, understanding the overview and event model, selecting a time range, filtering events, analyzing CPU/threads, GC/heap/allocation, locks, I/O, and the compiler, and then combining signals into a testable hypothesis. Specific tab names, charts, and layouts may vary across JMC versions; rely on data semantics rather than a fixed UI position.

## 1. Roles of JFR and JMC

JFR is the event recording mechanism inside the JVM. JMC is the desktop application and analysis suite for recordings. The two components work together as follows:

~~~mermaid
flowchart LR
    A["Java application + JVM"] --> B["JFR recording"]
    B --> C[".jfr file"]
    C --> D["Java Mission Control"]
    D --> E["Timeline / event filters"]
    D --> F["Tables / stack traces"]
    E --> G["Hypothesis about runtime"]
    F --> G
~~~

JFR can record:

- CPU execution samples and thread activity.
- Garbage collection, heap summaries, and allocations.
- Monitor contention, thread parks, and synchronization.
- File I/O, socket I/O, and certain OS/runtime events.
- Class loading, compilation, deoptimization, and exception events.
- Metadata about the JVM, recording configuration, and recorded event types.

Not every recording contains all event types. The event set depends on the JDK, recording settings, profile, duration, thresholds, custom events, and runtime version.

### 1.1. What Does JMC Do?

JMC helps you:

- Open and inspect metadata of a JFR recording.
- Display an overview of the JVM, heap, GC, threads, and application activity.
- Select a time range on the timeline to scope the analysis.
- Filter, sort, and group events by type, thread, class, stack trace, or field.
- Inspect call stacks of samples/events when the recording includes stack traces.
- Run rules or automated analysis to detect notable patterns.
- Compare recordings or export data depending on version/tooling.

JMC does not automatically infer the business root cause of every issue. It provides runtime evidence; the analyst must combine it with request traces, application logs, metrics, and knowledge of the workload.

## 2. Recording JFR Before Opening JMC

JMC can only analyze what the recording has captured. Therefore, analysis quality depends on how the recording was created.

### 2.1. Starting a Recording with `jcmd`

On a JDK with JFR support, you can start a recording using:

~~~bash
jcmd <pid> JFR.start name=production-profile settings=profile duration=5m filename=production-profile.jfr
~~~

Illustrative parameters:

- `name`: recording name inside the JVM.
- `settings`: event preset configuration, commonly `default` or `profile`.
- `duration`: recording length, e.g., `5m`.
- `filename`: output recording file path upon completion per supported command/version.

Check actual commands:

~~~bash
jcmd <pid> JFR.help
jcmd <pid> help JFR.start
~~~

Command names and parameters can vary by JDK. To control a recording in multiple steps, you can use:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile
jcmd <pid> JFR.check
jcmd <pid> JFR.dump name=incident filename=incident.jfr
jcmd <pid> JFR.stop name=incident
~~~

`JFR.dump` creates a snapshot of a running recording; `JFR.stop` ends the recording. Verify syntax and output file behavior on the exact JDK before putting them into a runbook.

### 2.2. Recording Settings

Common presets:

- **default:** a collection level aimed at continuous observation with low overhead across many workloads.
- **profile:** more detailed collection for performance investigation, usually with more events/samples.

These are general descriptions; exact events, thresholds, and periods depend on the JDK and configuration file. Custom settings can be created to enable needed events or change thresholds/stack traces.

Choosing an overly heavy profile can increase overhead, file size, and the volume of data to analyze. Start with a recording tailored to your diagnostic question; increase detail once you know which events are needed.

### 2.3. Duration and Size

Long recordings provide broad context but produce large files and many events. Short recordings can miss periodic cycles, bursts, or phenomena that appear only under load.

When choosing duration, consider:

- Symptom frequency.
- Length of a GC cycle or batch job.
- Time from request start to completion.
- Volume of events and stack traces.
- Storage capacity and recording processing time.

If using a continuous recording with max age/max size, older data may be discarded per configuration. Verify the recording covers the exact incident window before analyzing.

## 3. Opening a Recording in Java Mission Control

A basic workflow:

1. Launch a version of JMC compatible with the recording format/JDK.
2. Use the file open action to select the `.jfr` file.
3. Wait for JMC to parse metadata and build the analysis pages.
4. Inspect recording metadata: JVM, JDK version, start time, duration, and recording settings.
5. Open Overview first to understand overall health.
6. Select the time range containing symptoms, then switch to detailed event pages.

JMC may be distributed separately from the JDK depending on vendor/version. JMC does not need to be installed in the same directory as the running JVM, though the JMC version should support recordings produced by the target JDK.

### 3.1. Checking Metadata Before Reading Charts

Before drawing conclusions, confirm:

- Does the recording belong to the right process/service?
- Which JDK vendor and version produced the file?
- Do start time and end time match the incident window?
- Is the recording duration long enough to cover the symptoms?
- Are settings `default`, `profile`, or custom?
- Are there warnings about lost events, recording truncation, or unrecorded events?
- Are custom events or plugins required to interpret fields?

If timestamps have timezone offsets or unsynchronized host clocks, correlation with logs and distributed traces can be skewed. Record timezones, clock sources, and offsets when joining multiple data sources.

## 4. Understanding the Timeline

The timeline in JMC represents recording time from start to finish. Depending on the view, it can display activity by event category, thread, or metric.

Common components:

- **Time axis:** position in time within the recording.
- **Range/selection:** selected interval used to filter or analyze.
- **Event marker:** instant event or timestamped event.
- **Duration bar:** event spanning a period of time.
- **Series/track:** sequence of events or metrics by type/thread.
- **Overview chart:** summary chart of a metric over time.

~~~mermaid
gantt
    title Example Timeline of a Recording
    dateFormat HH:mm:ss
    axisFormat %H:%M:%S
    section Application
    Request burst       :a1, 10:00:00, 30s
    CPU-heavy phase     :a2, 10:00:08, 12s
    section JVM
    Young GC            :b1, 10:00:12, 1200ms
    Monitor contention  :b2, 10:00:18, 4s
    section I/O
    Slow file read      :c1, 10:00:22, 5s
~~~

The diagram above only illustrates how activities can overlap. Real timelines use timestamps/durations from the recording; not every event has a duration or appears on the same track.

### 4.1. Instant Events and Duration Events

An event can be:

- **Instant event:** records a point in time, such as certain exceptions or markers.
- **Duration event:** has a start time and end time/duration, such as file reads, socket reads, monitor waits, or GC phases depending on the event model.
- **Sample event:** a sample at a sampling point in time, such as execution samples or allocation samples.

Never read a single sample as if it represents the entire duration a method ran. An execution sample indicates which stack a thread was on at the sampling instant; many samples with the same stack provide stronger evidence that the stack consumes CPU.

### 4.2. Timestamp and Duration

For duration events:

- Start time indicates when the activity began.
- End time or duration indicates when it finished / how long it lasted.
- Events may overlap with GC, lock waits, or other I/O.

For sample events:

- Timestamp is when the sample was recorded.
- It does not mean the method only executed at that exact instant.
- Sampling frequency affects resolution and observation probability.

JFR events can store timestamps relative to the recording and timing metadata. When correlating with logs outside the JVM, use normalized timestamps and watch for timezone/clock drift.

## 5. Selecting the Right Time Range

The time range is the single most important tool when reading JMC. Instead of viewing the entire recording at once, select the interval containing the symptom and analyze events inside that interval.

Workflow:

1. Look at Overview to find spikes or abnormal periods.
2. Mark the start and end times of the symptom.
3. Select a range covering before, during, and after the event.
4. Check event counts and metrics in the range.
5. Narrow the range to inspect details of a single pause, stall, or burst.
6. Widen the range again to check context and earlier triggers.

For example, if request p99 spikes over a 30-second window, do not select only those exact 30 seconds. Look slightly earlier as well for allocation bursts, class loading, lock contention, or GC cycles that may have led up to the issue.

### 5.1. Range Too Narrow

If you select only a few milliseconds around a spike, you may miss:

- Earlier rising allocations.
- A concurrent GC cycle starting earlier.
- Gradual thread pool queue buildup.
- A lock owner acquiring a monitor beforehand.
- Requests already waiting on downstream calls before being paused.

A narrow range is useful for detailed event inspection, not for establishing causality.

### 5.2. Range Too Wide

If you select an entire multi-hour recording, the event table can become huge and summary charts can smooth out brief bursts. Use Overview to locate suspicious regions, then filter by time range.

### 5.3. Keeping Before-and-After Context

A useful pattern is three zones:

~~~text
Before symptom         During symptom           After symptom
------------------|------------------------|-------------------
Potential trigger    Observed phenomenon      Recovery / aftermath
~~~

For example:

- Before: allocation rate climbs and old-gen occupancy rises.
- During: long GC pause, request latency spikes.
- After: heap drops, latency recovers or keeps climbing.

This is a way to organize questions. Conclude a relationship only when events and metrics substantiate it.

## 6. Reading Overview Before Detail Pages

Overview provides a quick look at the recording. Displayed sections vary by JMC version and recording settings, but you can usually find groups for:

- JVM/recording metadata.
- CPU load or execution activity.
- Heap usage and garbage collection.
- Allocation.
- Thread activity and contention.
- I/O or exceptions.
- Class loading and compiler activity.

Use Overview to spot anomalous intervals, not to draw final conclusions from a single chart.

### 6.1. CPU and Load

Distinguish between:

- **Process CPU/load:** CPU consumption of the process or system.
- **Execution samples:** stacks of threads sampled while running.
- **Thread state:** whether threads are `RUNNABLE`, `BLOCKED`, `WAITING`, or other states.

High CPU can stem from application code, GC, JIT compilation, or native code. Inspect stack samples and thread identities to separate these sources.

### 6.2. Heap and GC

Heap charts can show used heap rising, dropping after GC, or climbing steadily across the recording. Cross-check:

- Heap used/committed/max.
- GC pauses and concurrent phases.
- Allocation rate.
- Heap after GC or live data.

Used heap rising while workload is active is normal. A continuously climbing after-GC trend becomes noteworthy when paired with evidence of retention.

### 6.3. Thread Activity

Inspect thread counts, states, and active durations. A thread in `WAITING` is not necessarily a problem; thread pools typically have workers waiting for tasks. Focus on threads with abnormal states, repeated stacks, or contention coinciding with latency spikes.

## 7. Event Browser and Filters

The Event Browser (or equivalent page depending on JMC version) lets you browse recorded events. Each event type has its own fields, such as:

- Start time or timestamp.
- Duration.
- Event/thread name and thread ID.
- Associated class, method, or resource.
- Bytes, count, size, or status.
- Stack trace, if configured to be recorded for the event.

### 7.1. Filtering by Time

Apply the selected time range to view only events within that window. Check event counts after filtering to ensure you did not accidentally exclude all data or pick the wrong interval.

### 7.2. Filtering by Event Type

Enable only event groups relevant to your hypothesis:

- CPU: execution samples, thread CPU load.
- GC: garbage collection, phases, heap summary.
- Allocation: allocation in TLAB/outside TLAB or allocation samples depending on JDK.
- Lock: Java monitor enter/wait, thread parks.
- I/O: file read/write, socket read/write.
- Runtime: class loading, compilation, deoptimization, exceptions.

Not every recording contains every event type. If a table is empty, check settings and event availability before concluding the event did not occur.

### 7.3. Grouping and Sorting

Commonly useful groupings:

- By thread: which thread generates the most events or takes the largest total duration?
- By stack trace: which call path recurs?
- By class: which class creates the most objects?
- By event type: which activity group consumes time?
- By duration/size: which event has the largest value?

When sorting by duration, remember to check both total duration and event count. One very long event may be an outlier; thousands of short events can also add up to significant total overhead.

## 8. Analyzing CPU with Execution Samples

Execution sampling records the stack of an executing thread at sampling points. In JMC, you can view top methods, call trees, or stack traces by recording/range.

Workflow:

1. Select the range with abnormal CPU or latency.
2. Open the appropriate execution/threads view.
3. Filter threads belonging to application workers, GC, compiler, or service threads.
4. Inspect top methods by sample count/weight.
5. Expand call trees and stack traces to trace call paths.
6. Compare with a normal range or baseline recording.

### 8.1. Sample Count Is Not Call Count

If a method appears in 30% of execution samples, that does not mean it was called exactly 30 times in 100 requests. It means stacks containing that method appeared in that proportion of collected samples under the sampling configuration.

Sampling can miss short methods or very brief bursts. A method appearing in few samples can still matter if each invocation has high latency or sits on the critical path.

### 8.2. Inclusive and Self Time

When JMC displays a call tree:

- **Self time/weight:** samples attributed directly to that frame/method.
- **Inclusive time/weight:** includes work performed by methods called beneath it.

A wrapper method with high inclusive weight but low self weight may simply be the path leading to CPU-heavy methods deeper down. Look for frames with significant self weight to find where CPU is actually consumed.

### 8.3. Application CPU vs. GC/JIT CPU

If process CPU rises, classify stacks by thread:

- Application workers: business logic, serialization, parsing, compression.
- GC workers: marking, evacuation, reference processing.
- Compiler threads: JIT compilation.
- VM/service threads: runtime housekeeping.
- Native frames: JNI or native libraries.

Separate these groups before concluding the application has a hot method. If GC consumes CPU, analyze allocation/live set; if compiler threads spike at startup, it may be warm-up/JIT.

## 9. Analyzing Threads and States

JMC can display thread timelines, thread states, or thread-related events. Detail varies depending on event settings.

Key questions:

- Which threads are active in the time range?
- Which threads have many execution samples?
- Which threads wait on monitors or park?
- Which threads are performing I/O?
- Is there a burst of thread creation?
- Are thread pool workers blocked for a long time?

### 9.1. `RUNNABLE` Does Not Mean CPU-Bound

Thread state in the JVM is a runtime view, not a CPU measurement. Use execution samples or OS/JFR CPU metrics to determine CPU consumption. A `RUNNABLE` thread may be inside a native operation.

### 9.2. `WAITING` and `TIMED_WAITING`

Threads waiting on queues, conditions, futures, or timers can be normal behavior. Inspect duration, stack, and the number of threads waiting together. If every worker in a pool waits on a single downstream future, throughput can collapse even though CPU is low.

### 9.3. Thread Lifecycle

Continuously creating and terminating threads incurs scheduling overhead, stack memory, and GC root scanning cost. Cross-check thread counts, thread start/end events (if recorded), and thread pool metrics.

## 10. Analyzing GC on the Timeline

GC events in JFR let you correlate collection timing with application activity. Depending on collector/JDK, a recording can contain:

- Garbage collection events.
- GC phase events.
- Heap summaries.
- Metaspace summaries.
- Allocation events/samples.
- Evacuation, promotion, or concurrent phase metadata.

### 10.1. Finding Pauses Coinciding with Latency

1. Select the time range where request latency rises.
2. Inspect GC events and durations in that same window.
3. Inspect thread execution and thread states.
4. Compare heap before/after and allocation rates.
5. Cross-check request traces to identify which requests were impacted.

A GC pause matching a latency spike's timestamp is correlation evidence. To conclude GC caused the latency, establish whether requests were paused/waiting during the pause or impacted by GC CPU/memory bandwidth.

### 10.2. Pauses and Concurrent Phases

A collector can have both pauses and concurrent work. Concurrent work does not necessarily halt application threads, but it can compete for CPU and memory bandwidth. When reading the timeline, distinguish GC phase duration from stop-the-world pause duration.

### 10.3. Allocation and Live Set

Allocation events/samples help find classes or stacks creating objects. Heap summary/after-GC shows live data at recorded points.

Distinguish between:

- **Allocation churn:** creating many objects that mostly die young.
- **Retention:** objects remaining reachable and occupying heap after GC.
- **Native memory:** does not necessarily appear fully in Java heap events.

JFR allocation sampling does not always record every allocation. Use it to spot trends/call paths, then verify with histograms, heap dumps, or metrics when needed.

## 11. Analyzing Allocations by Class and Stack

When the allocation rate is high:

1. Select the window with the allocation spike.
2. Open the corresponding allocation view/event type.
3. Group by class to find high-volume object types.
4. Group by stack trace to find call paths.
5. Inspect sizes and sample counts.
6. Correlate with GC frequency and CPU.

For example, many `byte[]` allocations could come from serialization, network buffers, compression, or data copying. Class names alone are not enough to pinpoint root cause; stack traces and call sites narrow it down.

### 11.1. Allocation in TLAB and Outside TLAB

HotSpot can record allocation events inside and outside TLABs:

- **TLAB:** thread-local allocation buffer, where most small objects are allocated quickly.
- **Outside TLAB:** allocations bypassing the current TLAB, often noteworthy for large objects or when TLAB is unsuitable.

Not every allocation is recorded as an individual event. Events may be sampled or thresholded per settings. Total bytes in JFR therefore do not necessarily equal every byte the application allocated.

## 12. Analyzing Lock Contention and Thread Parks

Monitor contention occurs when a thread must wait to acquire a monitor held by another thread. JFR can record monitor enter/wait or thread park events depending on settings.

Workflow:

1. Select the window where latency increases.
2. Filter monitor contention/park events.
3. Sort by duration.
4. Group by monitor class/address or stack if available.
5. Identify the waiting thread and stack at the wait point.
6. Find the owner thread in thread dumps or related events.
7. Check whether the lock is held across I/O or lengthy processing.

### 12.1. Wait Time and Hold Time Differ

- **Wait time:** how long a thread waits to acquire a lock or condition.
- **Hold time:** how long a thread owns the lock.

A contention event shows wait time, but does not always provide complete hold duration of the owner. Combine events, stack traces, and thread dumps to see what the owner is doing.

### 12.2. Thread Park Is Not Always a Bug

Thread pool workers parking when idle is normal. Park duration is suspicious only when:

- Critical threads park on the critical path.
- Multiple workers park waiting on the same dependency.
- Parking coincides with queue growth or request timeouts.
- Stacks show waiting on locks/futures/conditions that are never released.

## 13. Analyzing File I/O and Socket I/O

JFR can record file read/write and socket read/write events. Events can include duration, bytes, path/host/port, or stack traces depending on JDK/settings.

When reading:

- Sort by duration to find slow operations.
- Sort by bytes to find large transfers.
- Group by file path or remote endpoint.
- Inspect threads and stack traces.
- Compare with application logs and downstream metrics.

### 13.1. File I/O

A slow file read may stem from the filesystem, storage, page faults, antivirus, network filesystems, or application-layer locking. A JFR event signals activity; it does not on its own prove storage is the ultimate cause.

### 13.2. Socket I/O

Socket read/write events help identify endpoints with long durations or large data volumes. Correlate with network latency, server-side logs, timeouts, and retries. A thread waiting a long time for a response can exhaust a worker pool while CPU remains low.

### 13.3. Missing Events Do Not Mean Zero I/O

Events may be disabled, fall below thresholds, be unsupported on that runtime, or traverse native/library paths not instrumented as expected. Verify recording settings and supplement with OS/network telemetry when needed.

## 14. Class Loading, JIT Compilation, and Deoptimization

JFR can record class loading, compilation, and deoptimization events depending on configuration.

### 14.1. Class Loading

Observe:

- Class load/unload counts.
- Class load duration.
- Associated class loaders.
- Stack traces or initiating threads if present.

A class-loading burst at startup can be normal. If class counts keep rising after every plugin reload, investigate classloader lifecycles and objects retaining classloaders.

### 14.2. JIT Compilation

Compilation events help show:

- Which methods are compiled.
- Compiler/tier if provided by the event.
- Compilation duration.
- Compilation threads.
- Code cache or compiler activity via corresponding events/metrics.

JIT compilation can raise CPU during warm-up. When analyzing production steady state, distinguish startup warm-up from continuous compilation caused by shifting workloads or method churn.

### 14.3. Deoptimization

Deoptimization transitions execution from compiled code back to the interpreter or another execution level when an assumption made by compiled code no longer holds. Deoptimization events can help locate methods/triggers depending on recording capabilities.

A single deoptimization event does not prove a performance regression. Examine frequency, method, subsequent recompilation, and correlation with latency/CPU.

## 15. Exceptions and Other Runtime Events

JFR can record exception statistics or exception events depending on settings. Events may include exception class, message, thread, and stack trace, though not every recording captures every exception in detail.

Use them to:

- Find dense exception bursts in a time range.
- Identify stacks repeatedly throwing exceptions.
- Correlate exception bursts with latency or retries.

Do not treat every exception as a fatal bug. Some frameworks use exceptions for control flow, though excessive exceptions can still create CPU/allocation overhead.

## 16. Reading Stack Traces and Event Payloads

Stack traces in JFR usually describe the call path at the time the event/sample was recorded. When reading:

1. Identify the thread and event type.
2. Check whether the top frame is where the event was emitted or the executing method.
3. Walk down the stack to locate application callers.
4. Distinguish framework/runtime frames from application frames.
5. Open corresponding source or symbols if available.

Stack traces may be depth-limited, lack symbols, or be omitted if settings disable stack traces. Missing stack traces do not make events useless; fields like thread, class, duration, and bytes still enable filtering.

### 16.1. Thread Identity

Thread names can be identical or reused. Where possible, use thread IDs and cross-check with thread dumps from the same process/recording. Do not rely on names like `pool-1-thread-3` if the application has multiple pools with identical naming.

### 16.2. Event Thresholds

Some duration events are only recorded when duration exceeds a threshold to reduce overhead and recording size. Not seeing short events does not prove operations did not happen. Check thresholds in settings before interpreting event counts.

## 17. Correlating Multiple Event Groups

JMC's strength lies in placing multiple signals on the same timeline. For example, when request latency rises:

~~~mermaid
flowchart TD
    A["Latency spike"] --> B{"Coinciding GC pause?"}
    B -- "Yes" --> C["Inspect pause, heap, allocation"]
    B -- "No" --> D{"Concentrated CPU samples?"}
    D -- "Yes" --> E["Inspect hot stacks and threads"]
    D -- "No" --> F{"Monitor/park waits?"}
    F -- "Yes" --> G["Inspect lock owner and wait duration"]
    F -- "No" --> H{"Long I/O durations?"}
    H -- "Yes" --> I["Correlate endpoint/file and downstream"]
    H -- "No" --> J["Inspect queues, scheduler, event coverage"]
~~~

The diagram is a suggested question tree. Multiple causes can occur simultaneously; do not stop at the first branch with a signal.

### 17.1. Example: Latency Rising Alongside GC

Suppose in the range 14:02:10–14:02:25:

- Request p99 rises from 120 ms to 900 ms.
- JFR records a 650 ms GC pause.
- Heap used before GC is high and drops sharply after GC.
- Allocation rate climbed in the preceding 30 seconds.

Initial hypothesis: an allocation burst raised heap pressure, leading to a pause that delayed in-flight requests. Further checks needed:

- Which requests overlapped the pause?
- Which allocation stacks increased?
- Did live set after GC rise or drop?
- Were there Full GCs or evacuation issues?
- Was there CPU throttling or concurrent GC overhead?

Conclude GC is the primary cause only when request timelines overlap and supporting evidence aligns.

### 17.2. Example: High CPU with Low Pauses

The timeline shows:

- Small GC pauses.
- CPU execution samples concentrated in JSON serialization.
- Application worker threads account for most samples.
- Allocation samples show many byte arrays and temporary `String`s.

Hypothesis: serialization consumes CPU while allocating many objects. Next steps are profiling the call path, reducing copies/temporary objects, or optimizing serialization. Changing the GC collector may not address the root cause.

### 17.3. Example: Low CPU but Requests Still Slow

The timeline shows:

- Low CPU samples.
- Many workers parked/waiting.
- Long socket read durations to a specific endpoint.
- Growing request queues.

Hypothesis: downstream/network latency is stalling workers and exhausting the pool. Inspect dependencies, timeouts, connection pools, and retry policies rather than just tuning GC.

## 18. Distinguishing Correlation from Causation

Two events appearing in the same time range do not prove the first caused the second. When analyzing:

- Check which event started first.
- Check whether durations overlap.
- Identify which threads were affected.
- Compare a normal range with the failing range.
- Cross-check application metrics/logs/traces.
- Formulate a hypothesis testable with a workload or another recording.

For instance, a coinciding GC pause and latency spike may be directly related. However, if a request was already waiting on a DB before the pause, most of the latency may come from the DB. Conversely, concurrent GC creates no huge pause yet can increase CPU contention.

## 19. Comparing Healthy and Failing Recordings

Comparing two recordings works well when:

- Same JDK/vendor and equivalent recording configuration.
- Same application build.
- Similar workload/offered load.
- Time ranges correspond to the same processing phase.
- Event settings and sampling periods do not differ significantly.

Metrics to compare:

| Group | Comparison |
|---|---|
| CPU | Execution sample distribution, top stacks, process CPU |
| GC | Pause distribution, collection count, heap after GC |
| Allocation | Bytes/samples by class and stack |
| Threads | Thread count, state distribution, contention |
| I/O | Duration, bytes, and endpoint/file |
| Compiler | Compilation/deoptimization frequency |
| Exceptions | Event count, class, and stack |

Do not compare raw sample counts directly if recording duration or sampling period differs. Normalize by time, request count, or corresponding workload.

## 20. Recording Settings and Event Coverage

If JMC does not show an expected event, check recording settings:

- Was the event type enabled?
- Were stack traces enabled for that event?
- Did a threshold filter out short events?
- Was the sampling period too coarse?
- Was the recording capped by size/age?
- Does the runtime support that event in that version?
- Were any events lost or dropped?

Custom JFR configurations can be created to increase detail for an event group. Enable only needed events, pick sensible thresholds, and test overhead on a representative environment.

### 20.1. Sampling Period

Execution sampling typically samples periodically. A tighter period can improve resolution but increases event volume and overhead. A sparser period reduces data but can miss short methods or bursts.

Do not interpret sample counts as exact invocation counts. Use sampling to locate hot paths, then use benchmarks, instrumentation, or an appropriate profiler to measure precisely.

### 20.2. Lost Events and Recording Truncation

If a recording reports lost events or a truncated file, event counts may not represent full activity. Check recording metadata and warnings before using the data to draw conclusions. If data is insufficient, capture a new recording with appropriate settings/duration.

## 21. Producing an Analysis Report from JMC

A useful report should be concise yet verifiable:

1. **Context:** service, build, JDK, collector, workload, and timestamp.
2. **Symptoms:** latency, CPU, heap, or error metrics.
3. **Recording:** duration, settings, event coverage, and lost-event status.
4. **Time range:** selected window and rationale.
5. **Observations:** specific events, durations, threads, stacks, and metrics.
6. **Hypothesis:** relationship that could explain the phenomenon.
7. **Limitations:** missing events, thresholds, sampling, and unavailable data.
8. **Verification steps:** benchmark, follow-up recording, or controlled change.

Avoid reports like "JFR shows GC is slow" without citing events/phases, durations, ranges, and impact on requests.

## 22. End-to-End Practical Workflow

Suppose a Java API experiences a p99 spike:

### Step 1: Collect Context

Record timestamp, timezone, service instance, build, JDK, collector, traffic, request p99/p99.9, CPU, memory, and error rate.

### Step 2: Create Recording

~~~bash
jcmd <pid> JFR.start name=latency-investigation settings=profile duration=5m filename=latency-investigation.jfr
~~~

If a continuous recording is running, use `JFR.dump` to save an appropriate snapshot. Verify syntax on the specific JDK.

### Step 3: Open in JMC

Open the file, verify metadata, and check Overview. Verify duration, JDK, settings, and lost events.

### Step 4: Select Range

Select a region covering before, during, and after the latency spike. Note timestamps and correlate with request metrics.

### Step 5: Analyze in Order

1. CPU/execution samples.
2. Thread states and contention.
3. GC pauses, heap, and allocation.
4. File/socket I/O.
5. Class loading, JIT, and exception events.

The order can change depending on symptoms. If downstream I/O is already known to be slow, start with I/O rather than always starting with GC.

### Step 6: Inspect Stack/Event Details

For notable events, examine thread, duration, stack, class, bytes, and related fields. Distinguish instant events from samples and duration events.

### Step 7: Formulate a Hypothesis

Write a concrete hypothesis, for example: "During the failing range, worker threads spent most of their time waiting on socket reads to endpoint X; CPU and GC did not rise correspondingly."

### Step 8: Verify

Cross-check endpoint traces/logs, measure timeouts/retries/connection pools, or capture a new recording after a controlled change.

## 23. Limitations of JMC/JFR

- JFR contains only events enabled and collected during the recording.
- Sampling is not per-method-invocation tracing.
- Event thresholds can omit short events.
- Stack traces may be depth-limited or absent.
- Native code and activity outside the JVM may require separate profilers/OS tools.
- Heap dumps and JFR answer different questions; JFR does not replace a full heap graph.
- JMC views and event schemas vary across versions.
- Long recordings or detailed profiles can generate large files and overhead.
- Event correlation does not prove a causal relationship.
- JFR has no built-in awareness of request, transaction, or business operation semantics unless the application emits custom events.

## 24. Protecting Recording Data

JFR files can contain class names, method names, file paths, hosts/ports, stack traces, application arguments, thread names, and payloads/fields depending on events. Treat recordings as internal diagnostic artifacts:

- Store in locations with restricted access permissions.
- Do not send recordings externally without authorization.
- Redact sensitive information when quoting or sharing findings.
- Enforce retention and delete recordings per policy.
- Avoid enabling custom events with sensitive payloads.

Do not assume a `.jfr` file contains no sensitive data simply because it is not a heap dump.

## 25. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| JMC collects data automatically when opening a file | A JFR recording must be captured first; JMC analyzes the recording |
| Every JFR recording has the exact same events | Events depend on JDK, settings, thresholds, and custom configuration |
| The timeline shows every method invocation | Execution samples are samples, not traces of every call |
| Sample count equals the number of times a method was called | It reflects the number of samples whose stack contained the method |
| `RUNNABLE` means a thread is using CPU | CPU samples/OS metrics are needed to confirm |
| GC pause and request latency are the same metric | They are related but differ in measurement and scope |
| Concurrent GC cannot affect latency | It can compete for CPU and memory bandwidth |
| Missing events mean the activity did not happen | Events may be disabled, threshold-filtered, unsupported, or lost |
| One long event is always the root cause | Requires stack, thread, context, and verification |
| The top stack frame is always business code | It may be a runtime/framework/native boundary |
| Heap allocation samples equal all allocations | Sampling/thresholds may not record every allocation |
| JFR replaces heap dumps | JFR shows activity over time; heap dumps analyze object graphs at a snapshot |
| Longer recordings are always better | Longer recordings add context but also increase file size and data volume |
| JMC views look identical across all versions | UI, event schemas, and view names change across versions |

## Key Takeaways

JFR records JVM activity as events; JMC lets you open recordings, inspect overviews, select time ranges, and analyze events along a timeline. Always verify metadata, duration, settings, and lost events before concluding. Use a range wide enough to capture triggers before symptoms and aftermath afterward, then narrow down to inspect events, threads, durations, fields, and stack traces.

Execution samples locate hot paths rather than counting exact method calls. Thread states must be cross-checked with CPU samples; GC pauses must be cross-checked with request timelines; allocation samples must be verified with heap/GC evidence; I/O durations must be compared against downstream telemetry. Correlation on a timeline helps form hypotheses, while logs, traces, metrics, and controlled experiments verify causality. Recordings only reflect configured and collected events, so choose settings wisely, weigh overhead, and protect `.jfr` files as potentially sensitive diagnostic data.