# Java Flight Recorder and the Runtime Event Recording Model

## 1. What Is Java Flight Recorder?

**Java Flight Recorder (JFR)** is an event recording system built into the JVM. It collects data about runtime and application activity over a period of time and stores it as a recording for analysis using Java Mission Control (JMC), the `jfr` command-line tool, or the JFR API.

JFR helps answer operational questions such as:

- Which methods or threads are consuming CPU?
- When does the allocation rate spike, and which call stacks allocate the most objects?
- How long do GC pauses last, and which phases is the collector executing?
- Where are threads waiting on monitors, parked, or performing socket or file I/O?
- Which methods is the JIT compiler compiling, and is there abnormal compilation activity?
- When do class loading, exceptions, safepoints, or virtual-thread pinning occur?
- How long does a specific business operation take if the application emits its own events?

JFR is not just a CPU profiler. It is a recording model for many types of runtime events, including instant events, duration events, periodic events, and events emitted when a condition occurs.

JFR is designed for low overhead and can be used in production environments when configured appropriately. However, overhead is not zero: enabling many events, capturing deep stack traces, or recording excessive detail can increase CPU usage, buffer memory, and recording size. You should choose settings based on the question to answer and validate them on a representative workload.

## 2. The Event Model: How Is Data Recorded?

A JFR event is a named record with a set of data fields. Depending on the event type, the data may include:

- Timestamp or start/end times.
- Thread executing the event.
- Duration, if the event measures a time interval.
- Associated class, method, object size, or activity type.
- Stack trace, if enabled in the configuration and supported by the event.
- Additional fields provided by the JVM or the application.

JFR has several event categories, for example:

| Category | Example Data |
|---|---|
| Execution/CPU | Stack samples of running threads |
| Allocation | Object allocation samples, sizes, and call stacks |
| Garbage collection | GC cycles, pauses, phases, and heap occupancy |
| Thread/synchronization | Thread parking, monitor contention, thread lifecycle |
| I/O | Socket read/write, file read/write, and wait times |
| Class loading | Loaded classes, class loaders, and timestamps |
| JIT/compiler | Compilation, inlining, and compiler activity |
| Runtime/application | Exceptions, safepoints, custom application events |

Event names and data fields vary across JDKs. When analyzing a recording, inspect the event metadata of the exact runtime instead of assuming every version shares the same list.

## 3. Common Event Types

### 3.1. Instant Event

An instant event records an occurrence at a single point in time without measuring an extended duration. Examples may include certain class loading, exception, or runtime state-change events.

An instant event typically helps answer "what happened and when?". To understand duration, you need a separate duration event or must correlate timestamps with other events.

### 3.2. Duration Event

A duration event records the start and end times of an activity. For example:

- How long a socket read took.
- How long a monitor wait lasted.
- How long a file I/O operation took.
- A runtime or GC phase with a specific duration.

Duration events are useful when investigating latency. An event is only recorded if it is enabled and exceeds configured conditions such as a threshold (if applicable).

### 3.3. Periodic Event

A periodic event is emitted at a configured interval. For example, the JVM can periodically record interval statistics or runtime state.

A period that is too short can increase overhead and file size. A period that is too long can miss brief fluctuations. Choose the period based on the required resolution.

### 3.4. Sampled Event

A sampled event samples state instead of recording every execution. For example, `jdk.ExecutionSample` periodically captures the stack trace of executing threads to estimate where CPU time is consumed.

Sampling reduces cost compared to instrumenting every method invocation, but it is a statistical sampling method:

- Not every method call appears.
- Short methods may be sampled rarely.
- Results reflect the sample distribution during the recording window, not exact call counts.
- Sample frequency and thread state affect resolution.

Do not use sample counts as an absolute invocation counter.

## 4. Event Settings: Choosing What Gets Recorded

A JFR recording uses an event settings configuration. The configuration determines which events are enabled and how they are recorded.

Common key properties include:

- **Enabled:** whether the event is recorded.
- **Threshold:** record duration events only when they exceed the configured threshold.
- **Period:** recording interval for periodic or sampled events.
- **Stack trace:** whether to capture a stack trace for the event.
- **Cutoff/stack depth and related limits:** limit the amount of data per event or recording, depending on configuration/JDK.

JDKs commonly provide two built-in templates:

| Template | Purpose |
|---|---|
| `default` | Records a baseline set of events with overhead and data volume suitable for continuous observation |
| `profile` | Records more detail for performance analysis, typically with additional stack traces and events useful for profiling |

Exact template names and contents depend on the JDK distribution/version. You can inspect available templates on the machine using `jcmd` help or the corresponding JDK documentation.

### 4.1. Why Not Enable All Events at High Detail?

Recording more events can increase:

- CPU used to generate and write events.
- Buffer memory inside the JVM.
- `.jfr` file size.
- Number of stack traces and stack collection cost.
- Processing cost when opening the recording in JMC.

Start from an appropriate template, then increase detail only for events relevant to the hypothesis being tested. For example, to investigate lock contention, enable/inspect monitor events and stack traces rather than enabling all allocation events at high frequency.

## 5. Where and How Does JFR Store Data?

JFR writes events into runtime buffers and organizes the data into chunks within a recording. For disk-backed recordings, chunks are written to a `.jfr` file. Buffering allows the runtime to write data efficiently without opening/closing a file for every event.

A recording can contain:

- Metadata describing event types and data fields.
- Event records with timestamps.
- Stack traces and thread/class/method information if captured.
- Chunks containing time-ordered data.
- Recording configuration and version information.

JFR can use disk-backed or in-memory recordings depending on how it is started. Continuous recordings typically retain the most recent data according to age/size limits; older data can be discarded when configured limits are exceeded.

A `.jfr` file is not a heap dump. It records runtime events over time and does not contain the entire object graph and every field of every live object.

## 6. Starting a Recording with `jcmd`

`jcmd` is a common way to control JFR on a running JVM, provided you can attach and the runtime supports the corresponding commands.

### 6.1. Recording for a Fixed Duration

```bash
jcmd 18420 JFR.start name=latency settings=profile duration=120s filename=/tmp/latency.jfr
```

In this example:

- `18420` is the verified PID of the target JVM.
- `name=latency` sets the recording name.
- `settings=profile` selects the profiling template.
- `duration=120s` sets the recording duration.
- `filename` is where the recording is saved upon completion.

Substitute the PID and path for your actual environment. Ensure the user has attach permissions and write access at the destination.

### 6.2. Checking Active Recordings

```bash
jcmd 18420 JFR.check
```

This command lists recordings and their associated state. If the expected recording is missing, check the name, PID, attach permissions, and any errors at start time.

### 6.3. Dumping a Recording While It Is Still Running

```bash
jcmd 18420 JFR.dump name=latency filename=/tmp/latency-snapshot.jfr
```

`JFR.dump` writes the recording's current data to a file for analysis without necessarily stopping the original recording. This is useful when capturing evidence during an ongoing incident.

### 6.4. Stopping a Recording

```bash
jcmd 18420 JFR.stop name=latency
```

If the recording was configured to write a file on completion, JFR finalizes that file. Diagnostic command syntax and options can vary by JDK; use `jcmd 18420 help JFR.start`, `JFR.dump`, or `JFR.stop` to confirm the syntax supported by the target.

## 7. Continuous Recording from JVM Startup

To have data available before an incident occurs, you can configure JFR at JVM startup:

```bash
java -XX:StartFlightRecording:name=continuous,settings=default,disk=true,maxage=6h,maxsize=1g,dumponexit=true -jar app.jar
```

Illustrated options:

- `name=continuous`: recording name.
- `settings=default`: uses the lighter template for background observation.
- `disk=true`: stores the recording on disk.
- `maxage=6h`: limits the age of retained data.
- `maxsize=1g`: limits the recording size.
- `dumponexit=true`: requests dumping data when the JVM exits normally as configured.

`StartFlightRecording` syntax and supported options depend on the JDK. Check `java -XX:StartFlightRecording:help` or the documentation for the exact version if confirmation is needed before deployment.

Continuous recordings are useful when errors occur intermittently or are hard to reproduce. Choose `maxage`, `maxsize`, and the template to balance retention window, overhead, disk space, and security requirements.

## 8. Analyzing Files with the `jfr` Command-Line Tool

The JDK provides the `jfr` tool to inspect metadata and extract events from a recording.

### 8.1. Summarizing a Recording

```bash
jfr summary /tmp/latency.jfr
```

Summary shows:

- Recording time span.
- Event counts by type.
- Chunk information and overall metadata.
- Which events have data and which do not appear.

If an expected event is missing from the summary, it may not have been enabled, may not have occurred during the recording window, may have been filtered by a threshold, or may not be supported in that version.

### 8.2. Printing Specific Events

```bash
jfr print --events jdk.GarbageCollection,jdk.ExecutionSample /tmp/latency.jfr
```

You can filter events by name to avoid excessively large output. Useful events depending on your goal include:

- `jdk.ExecutionSample`: stack samples of running threads.
- `jdk.GarbageCollection`: GC cycle information.
- `jdk.GCPhasePause`: GC pause phases, if recorded by the runtime.
- `jdk.JavaMonitorEnter`: waiting to enter an intrinsic monitor, depending on configuration and JDK.
- `jdk.ThreadPark`: thread park/wait events.
- `jdk.SocketRead` and `jdk.SocketWrite`: socket activity.
- `jdk.FileRead` and `jdk.FileWrite`: file activity.
- `jdk.ClassLoad`: class loading.
- `jdk.Compilation`: JIT compilation activity.
- `jdk.VirtualThreadPinned`: virtual thread pinning on supported JDKs.

Event names and availability can change. Use `jfr metadata` or JMC to see the event types present in the actual file.

### 8.3. Exporting in Other Formats

`jfr print` can export data in text or JSON format on supported JDKs:

```bash
jfr print --json --events jdk.GarbageCollection /tmp/latency.jfr
```

JSON is useful for automated processing, though files can become very large. Filter events before feeding them to a pipeline or storing logs.

## 9. Analyzing Recordings with Java Mission Control

**Java Mission Control (JMC)** is a graphical analysis tool for JFR. JMC is often installed or distributed separately depending on the environment; do not assume every production container has it preinstalled.

Basic workflow:

1. Open the `.jfr` file in JMC.
2. Check Overview to understand recording duration, JVM, OS, and key metrics.
3. Open Threads/Method Profiling to view CPU samples and stack traces.
4. Open Memory/Allocation to find classes or call stacks allocating many objects.
5. Open Garbage Collections to inspect pauses, phases, and heap behavior.
6. Open Locks/Threads to find monitor contention, parks, and thread states.
7. Open I/O to find slow socket/file operations.
8. Use the event timeline to correlate latency spikes with GC, compilation, safepoints, or I/O.

Tab names and layouts vary across JMC versions. Use the event browser and filters to inspect raw data when an aggregated chart does not explain the root cause.

### 9.1. CPU Profiling and Flame Graphs

Execution samples can be grouped by stack to display a call tree or flame graph. A wider stack generally indicates more samples during the recording window, not an exact call count.

When reading a flame graph:

- Identify wide frames at the application layer rather than looking only at the top method.
- Distinguish application code from framework, runtime, and native frames.
- Check thread types and recording duration to avoid comparing different workloads.
- Verify that there are enough stack samples and that the event was enabled.

A method appearing in many samples may consume significant CPU, but you should verify with a benchmark or repeated profile before optimizing.

### 9.2. Allocation Profiling

Allocation events/samples help locate where objects are created and which object types exhibit high allocation pressure. Distinguish between:

- High allocation rate: many bytes allocated over time.
- High retained heap: objects that remain alive and hold memory after GC.
- High object count: many instances existing or being created.

JFR allocation sampling does not necessarily record every object. A heap dump is better suited when you need to inspect the live object graph; JFR is suited for finding call stacks generating allocations over time.

### 9.3. GC and Pause Analysis

Combine GC events with execution samples and application latency:

- Inspect GC start/end timestamps.
- Inspect pause duration and recorded phases.
- Compare heap occupancy before and after.
- Check CPU activity and thread behavior during the same window.
- Distinguish GC pause time from time threads spent waiting for a safepoint if corresponding data is available.

JFR does not replace detailed GC logs in all situations. When deep collector analysis is needed, enable appropriate unified GC logging and correlate both sources.

## 10. Event Thresholds and Stack Traces: Tuning to the Question

A recording can miss short events if the threshold is set higher than the event duration. For example, if the goal is to find slow socket reads, a 20 ms threshold keeps only events exceeding that threshold; shorter reads do not appear.

Stack traces also carry a cost. Enabling stack traces for every high-frequency event can bloat recordings and increase overhead. Prioritize stack traces on events that help trace the origin:

- Allocation samples.
- Monitor contention.
- Prolonged thread parks.
- I/O durations exceeding threshold.
- Critical custom business events.

When tuning a `.jfc` configuration, document event setting changes so others can reproduce the measurement. Do not compare two recordings if one enabled different events/thresholds without accounting for those differences.

## 11. Recording Custom Business Events

JFR does not only record JVM-emitted events. Applications can define custom events to link runtime activity with business operations, such as order processing time, calling a downstream service, or executing a workflow step.

Example:

```java
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

public class OrderEvents {
    @Name("com.example.OrderProcessing")
    @Label("Order processing")
    @Category({"Application", "Orders"})
    public static class OrderProcessing extends Event {
        @Label("Order type")
        public String orderType;

        @Label("Item count")
        public int itemCount;
    }

    public static void process(String type, int count) {
        OrderProcessing event = new OrderProcessing();
        if (event.isEnabled()) {
            event.orderType = type;
            event.itemCount = count;
            event.begin();
            try {
                processOrder();
            } finally {
                event.end();
                if (event.shouldCommit()) {
                    event.commit();
                }
            }
        } else {
            processOrder();
        }
    }

    private static void processOrder() {
        // Business processing logic.
    }
}
```

The event is recorded when the recording enables the corresponding event. `begin()` and `end()` measure duration; `shouldCommit()` avoids committing events that do not meet configured conditions.

### 11.1. Designing Good Custom Events

- Use a stable event name with an application namespace.
- Use labels/categories so analysts understand the meaning.
- Choose fields with diagnostic value such as operation type, result category, or item count.
- Avoid recording tokens, passwords, session cookies, personal data, or sensitive payloads.
- Avoid excessively high-cardinality fields when unnecessary, such as raw request IDs or full URLs containing query strings.
- Do not emit overly dense events for every ultra-short operation if overhead outweighs the benefit.
- Check `isEnabled()` and `shouldCommit()` when needed to avoid unnecessary payload construction costs.

Custom events should add business context to JFR, not replace aggregate metrics or distributed tracing.

## 12. Programmatic Recording and Event Streaming

Beyond `jcmd`, applications or tools can control JFR using APIs in the `jdk.jfr` module, such as `Recording`, `FlightRecorder`, and `RecordingStream` on supported JDKs.

Common use cases include:

- Creating a recording with specific settings from code.
- Enabling/disabling events or changing settings by workflow.
- Dumping a recording when a business condition occurs.
- Reading a recording file with `RecordingFile`.
- Receiving events near real time with `RecordingStream` on supported JDKs.

Streaming is useful when feeding events into live observability systems, but you must control backpressure, callback cost, consumer errors, and data volume. Slow callbacks must not block application threads or add unnecessary overhead.

For most production investigations, starting with `jcmd` and bounded-duration recordings is simpler than writing a custom recorder.

## 13. JFR and Other Diagnostic Tools

| Tool | Best-Suited Questions | Key Limitations |
|---|---|---|
| JFR | When did runtime events occur, which stacks were involved, what were durations and correlations across CPU/GC/I/O/threads? | Only contains enabled and recorded events; sampling is not an exact counter |
| GC log | What did the collector do, how did the heap change, how long were pauses/phases? | Does not fully describe application call stacks or object graphs |
| Thread dump | Where are threads running, blocked, waiting, or deadlocked at capture time? | Point-in-time snapshot; does not provide history over time on its own |
| Heap dump | Which objects are alive and what reference paths retain them? | Can be large/pause-heavy; does not record full allocation history |
| NMT | Which categories of HotSpot-managed native memory are growing? | Does not cover all third-party native allocations and does not equal RSS |
| OS process metrics | What are RSS, PSS, CPU, mappings, and container accounting? | Does not directly explain Java call stacks/object graphs |
| Distributed tracing | Which services did a request traverse and which spans were slow? | Does not automatically explain JVM internals unless combined with JFR/metrics |

JFR excels at connecting runtime signals along a shared timeline. Use GC logs, heap dumps, thread dumps, NMT, and tracing when questions require specialized data.

## 14. Workflow for Investigating a Latency Spike with JFR

1. **Identify the target JVM:** verify PID, JVM version, vendor, flags, and attach permissions.
2. **Choose the recording window:** cover the period before, during, and after the latency spike.
3. **Select a template:** start with `profile` for short analysis or `default` for background recordings.
4. **Start the recording:** use `jcmd JFR.start` or a continuous recording configured at startup.
5. **Record context:** timestamp, deployment/version, traffic level, PID/container, and command settings.
6. **Collect the file:** use `JFR.dump` while the incident is ongoing or let the recording finish at its duration.
7. **Check summary:** confirm time span and present events.
8. **Analyze the timeline:** correlate execution samples, GC, locks, I/O, compilation, safepoints, and custom events.
9. **Find relevant stacks:** inspect call trees, threads, and durations rather than looking only at total event counts.
10. **Cross-check other sources:** GC logs, metrics, thread dumps, heap dumps, or traces according to the hypothesis.
11. **Reproduce/compare:** capture a baseline and a recording under an equivalent workload.
12. **Save configuration:** include template/settings, JDK version, and timestamps so the measurement is reproducible.

Do not start a recording with heavy settings before defining the goal. A long recording with many events and stack traces can produce large files, contain sensitive data, and increase overhead.

## 15. Security and Recording File Management

A JFR file can contain extensive internal information:

- Stack traces and class/method names.
- File paths and related command lines.
- Hostnames, socket addresses, or endpoints.
- Thread names, class loaders, and application metadata.
- Custom event fields written by the application.

Depending on events and settings, a recording can expose system structure or data that should not be broadly shared. You should:

- Store files in locations with appropriate access permissions.
- Limit retention duration and storage size.
- Do not attach recordings to public tickets or external services without checking policy.
- Mask or omit sensitive fields in custom events.
- Control who is authorized to run diagnostic commands on production JVMs.
- Delete recordings once their required retention period expires.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| JFR is only a CPU profiler | JFR records many runtime events: GC, allocation, threads, I/O, class loading, JIT, and custom events |
| JFR records every method invocation | Execution profiling usually uses sampling; it is not a counter of every call |
| Not seeing an event means the event did not happen | The event may be disabled, filtered by threshold, unsupported, or outside the recording window |
| `profile` always has zero overhead | Profile typically increases detail; overhead depends on events, stack traces, workload, and JDK |
| A JFR file is a heap dump | JFR is a time-series event recording; a heap dump describes the object graph at a snapshot |
| `JFR.dump` always stops the recording | Dump can export a snapshot while the recording continues |
| Duration events are always recorded | Events can be filtered by threshold/cutoff or settings |
| Allocation samples are exact object counts | Sampling estimates allocation; it does not necessarily record every object |
| Flame graphs show exact call counts | Width typically reflects sample weight, not absolute invocation count |
| Custom events can contain any request data | Avoid secrets/PII and control cardinality, payload size, and overhead |
| JFR completely replaces GC logs and heap dumps | Each tool answers different questions; combining them is often necessary |

## 17. Knowledge Self-Check

1. What is JFR, and how does it differ from a simple CPU profiler?
2. Distinguish between instant, duration, periodic, and sampled events.
3. What kind of information does `jdk.ExecutionSample` provide, and what cannot be concluded from sample count?
4. How do event settings such as enabled, threshold, period, and stackTrace affect a recording?
5. Distinguish between the `default` and `profile` templates.
6. How do JFR buffers and chunks organize a recording?
7. How do you use `jcmd` to start, check, dump, and stop a recording?
8. In what scenarios is a continuous recording with `maxage` and `maxsize` appropriate?
9. How do `jfr summary` and `jfr print` help analyze a file?
10. How does JMC support CPU, allocation, GC, lock, and I/O analysis?
11. When should you create a custom JFR event, and what data should be avoided?
12. Why does JFR need to be combined with GC logs, thread dumps, heap dumps, or NMT?

## 18. Key Takeaways

Java Flight Recorder records runtime events over time according to event settings. Events can be instant, duration, periodic, or sampled; each type provides a different perspective, and not every event records every occurrence. Use `jcmd` to start/check/dump/stop recordings, the `jfr` CLI to inspect summaries and filter events, and JMC to analyze timelines, stacks, CPU, allocation, GC, threads, and I/O. Continuous recordings help catch hard-to-reproduce incidents but require time/size limits. Custom events connect runtime behavior with business operations while requiring control over overhead and sensitive data. Select events according to your investigation hypothesis, document settings, and correlate JFR with other diagnostic sources.