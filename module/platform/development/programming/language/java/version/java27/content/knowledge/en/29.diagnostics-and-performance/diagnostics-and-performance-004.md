# JDK Flight Recorder and Java Mission Control

## 1. Goal: Observing Performance Through Evidence, Not Guesswork

When a Java 27 service exhibits rising latency, high CPU, long garbage collection pauses, or many threads waiting on one another, reading a few log lines is usually not enough to answer **where time is being spent**. The JVM and application run many activities concurrently: executing Java methods, allocating objects, GC, I/O, lock contention, JIT compilation, and background tasks.

**JDK Flight Recorder (JFR)** is the diagnostic and profiling event-recording mechanism built into the JVM. **Java Mission Control (JMC)** is the graphical toolset for opening, visualizing, and analyzing recordings, along with JVM management and monitoring capabilities.

Lesson objectives:

1. Understand what data JFR records and what **cannot be concluded** from a recording alone.
2. Know how to start, inspect, dump, and stop recordings using **jcmd**, launch the JVM with JFR flags, and read files with **jfr**.
3. Use JMC in a verifiable workflow to investigate CPU, allocations, GC, thread contention, and I/O.
4. Write **custom JFR events** using the **jdk.jfr** API to measure a business operation.
5. Manage recording overhead, disk usage, retention, access permissions, and sensitive data.
6. Distinguish **event/sample-based profiling** from benchmarks, long-term metrics, and per-request distributed tracing.

This lesson belongs to the **Diagnostics and Performance** chapter of **Java 27 and Related Knowledge**. Examples rely on official APIs and features still used in Java 27; legacy activation flags from older commercial releases are not used.

## 2. Tool Map: JFR, JMC, jcmd, and jfr

~~~mermaid
flowchart LR
    A["Application running on JVM"] --> B["JFR: records events / samples"]
    C["jcmd JFR.start, JFR.dump, JFR.stop"] --> B
    D["-XX:StartFlightRecording"] --> B
    E["Application jdk.jfr API"] --> B
    B --> F[".jfr file"]
    F --> G["jfr CLI: summary / view / print"]
    F --> H["JMC: timeline, flame/stack views, analysis rules"]
    G --> I["Hypothesis → test → change → re-measure"]
    H --> I
~~~

| Component | Location | Primary purpose |
|---|---|---|
| **JFR runtime** | Inside JVMs supporting Flight Recorder | Collects JVM and application events |
| **jdk.jfr** | JDK module | Define custom events, control a recording |
| **jdk.jfr.consumer** | JDK module | Read and process recorded events or stream events |
| **jcmd** | CLI tool in the JDK | Send diagnostic commands to a running JVM |
| **jfr** | CLI tool in the JDK | Analyze, filter, summarize, and manipulate `.jfr` files |
| **JMC** | Standalone tool application | Inspect timelines, events, stacks, and automated analysis rules |
| **Metrics/tracing** | Depends on application monitoring stack | Long-term trend observation and cross-system transactions |
| **Benchmark** | Controlled measurement process | Compare latency/throughput before and after changes |

**JMC is not bundled by default in a typical JDK installation.** Download a compatible JMC build from a trusted distributor (such as OpenJDK JMC or Oracle JMC). Do not confuse the **jfr** CLI bundled with the JDK with the separately installed **JMC** application.

## 3. What Data Does JFR Collect?

JFR models activity as **events**: an event can carry a start time, duration, thread, stack trace, and specialized fields.

Common categories include:

- **Execution samples:** stack samples of threads executing code.
- **Object allocation samples:** traces of object allocation activity.
- **Garbage collection:** counts, durations, and certain GC phases.
- **Java monitors / locks:** recorded lock waits or contention.
- **Threads:** thread-related states/activities per enabled events.
- **File/socket I/O:** wait durations, byte counts, and details of I/O operations.
- **Class loading/JIT:** class loading and compiler activity.
- **System/JVM settings:** environment, runtime configuration, and system characteristics.
- **Custom events:** business operations such as order processing, pricing calculations, or dependency calls.

**Not every event type is enabled in every recording.** Data availability depends on the **.jfc** configuration, thresholds, sampling, runtime version, and the workload that actually ran during capture.

An event type can have **count = 0** because the feature was never exercised, the event was disabled, durations fell below the threshold, or the collection mode was not detailed enough. Never conclude "there is no problem" solely from the absence of an event.

## 4. Event Duration, Sampling, and Thresholds

Two mechanisms must be distinguished:

**Duration-based events:** An operation starts at time A and ends at B; an event may be recorded if the duration meets a threshold. Examples include lock waits or slow I/O events.

**Sampled events:** The JVM captures stacks or allocations via sampling. Samples reflect an observed distribution, **not an exhaustive log of every method call or every allocation**.

~~~text
Timeline →
  |-- request A --|----- request B -----|-- C --|

Sample execution:  ^      ^      ^
Recorded duration: [          B           ]
~~~

| Indicator | What it can tell you | What it does NOT prove by itself |
|---|---|---|
| Execution sample count for method X | X appears frequently in recorded samples | X consumes exactly n% of total system CPU time |
| Allocation sample at line Y | A notable allocation path | Every object allocated at Y was recorded |
| Monitor enter duration | Measured monitor wait duration occurred | Every wait was captured if threshold > 0 |
| GC pause event | Stop-time associated with GC | All request latency is caused by GC |
| File/socket read event | An I/O operation per event configuration | Sufficient to explain every network timeout |

**JFR usually has low overhead**, yet it is not zero: enabling many stack traces, high event rates, or very low thresholds can substantially increase CPU cost and recording size.

## 5. Define Your Goal Before Recording

A recording is valuable when tied to a concrete question and reproducible conditions.

Example incident:

> The search API's p99 latency climbed from normal levels to an SLA-violating level. JVM CPU is around 80% and heap is stable, but the cause is unknown.

Collect at least:

1. **Symptom window:** start/end times, timezone, and duration.
2. **JDK version and JVM options** currently active.
3. **Workload:** traffic volume, request mix, result sizes, background load.
4. **Baseline** or a symptom-free period for comparison.
5. **Recording configuration:** default/profile, event settings, and thresholds.
6. **Related metrics:** actual CPU, container CPU quota, heap, GC, p95/p99 latency, throughput.
7. **Operational impact budget:** permitted recording duration, disk quota, data sensitivity.

**The investigation question dictates recording configuration.** To find slow I/O, verify I/O events are enabled with suitable thresholds. To identify hot methods, ensure enough execution samples under load.

## 6. Checking the JDK and Target Process

Use a JDK compatible with the target JVM and its bundled **jcmd** tool.

~~~bash
java -version
jcmd -l
~~~

**jcmd -l** lists Java processes visible to the tool in the corresponding environment. Typically it must run on the same host/attach context under a compatible user account.

The PID **12345** used below is only a placeholder; substitute the real PID of an authorized process:

~~~bash
jcmd 12345 help
jcmd 12345 help JFR.start
jcmd 12345 help JFR.dump
~~~

Running **help** against the target process is the best way to check which options the active runtime supports. Never assume every JDK/vendor/container exposes the exact same diagnostic commands.

Note: accessing production JVMs requires operational authorization and can expose configuration details. Never attach to unauthorized processes.

## 7. Starting a Recording on a Running Process with `jcmd`

A short investigative recording:

~~~bash
jcmd 12345 JFR.start name=investigation settings=profile duration=120s filename=investigation.jfr
~~~

Meanings:

- **name=investigation**: identifier used to reference the recording.
- **settings=profile**: profiling configuration, capturing more detail than **default**.
- **duration=120s**: stops automatically after the requested duration.
- **filename=investigation.jfr**: destination file when the recording stops.

Relative paths are typically resolved in the working directory of the **target JVM process**, not necessarily the terminal where `jcmd` runs. In real environments, use an absolute writable path with sufficient disk space.

~~~bash
jcmd 12345 JFR.check
jcmd 12345 JFR.check name=investigation verbose=true
~~~

**JFR.check** shows active recordings and can display options/event settings. **JFR.start** also returns a recording ID; when multiple recordings run concurrently, use unique names or IDs.

**`profile` is not "best for every situation."** For long-running continuous recordings, start with `default` or a configuration verified for acceptable overhead.

## 8. `default` vs. `profile`: Choosing the Level of Detail

The JDK typically provides named configurations:

| Configuration | Purpose | Guidance |
|---|---|---|
| **default** | General collection with low overhead, better suited for long-term recording | Baselines and continuous recording |
| **profile** | Increases visibility into detailed data for deeper analysis | Time-bounded investigations with overhead monitoring |
| **Custom `.jfc`** | Defines policies for specific events/settings | Workloads with clear diagnostic questions |

Configurations are defined in **JFR configuration (.jfc)** files, typically supplied in **JAVA_HOME/lib/jfr**.

~~~bash
jfr configure --help
~~~

Use **jfr configure** to create or customize configurations per your JDK's documentation; avoid editing the JDK's default files in place inside the installation directory.

Recording options also include **disk**, **maxage**, **maxsize**, **dumponexit**, **delay**, and **duration**. These manage lifecycle and retention, not per-event thresholds.

**Configuration determines what you can conclude.** If sampling was turned off, opening JMC cannot "recover" execution samples that were never recorded.

## 9. `JFR.check`, `JFR.dump`, and `JFR.stop`

Three distinct operations:

| Command | Action | Recording still running? |
|---|---|---|
| **JFR.check** | Inspects recording status | Unchanged |
| **JFR.dump** | Writes data collected so far to a file | **Yes**, keeps running |
| **JFR.stop** | Stops recording; can optionally write a file | **No** |

~~~bash
# List active recordings.
jcmd 12345 JFR.check

# Export a snapshot while keeping the recording running.
jcmd 12345 JFR.dump name=investigation filename=partial.jfr

# Stop the recording named investigation.
jcmd 12345 JFR.stop name=investigation
~~~

To stop and write to a file at the same time:

~~~bash
jcmd 12345 JFR.stop name=investigation filename=final.jfr
~~~

If a recording had a **duration**, it may finish automatically before you run stop; always check actual status.

**JFR.dump can dump data from multiple recordings if you omit the name.** When multiple recordings exist, specify **name** or ID to avoid mixing targets and control output file sizes.

## 10. Continuous Recording with `maxage` and `maxsize`

For rare incidents, starting a recording **after the incident occurs** often misses the root cause. One approach is continuous JFR recording with bounded retention:

~~~bash
jcmd 12345 JFR.start name=rolling settings=default disk=true maxage=1h maxsize=256m
~~~

This is an illustrative configuration, **not a universal recommendation**. Size it according to event volume, file creation rate, disk capacity, and data requirements.

After detecting an incident, dump the most recent window:

~~~bash
jcmd 12345 JFR.dump name=rolling maxage=15m filename=incident.jfr
~~~

Concepts:

- **maxage**: retains data for a rolling time window.
- **maxsize**: retains data up to a size limit.
- **disk=true**: uses the JFR disk repository per policy.
- **dump**: writes a file for analysis without stopping the recording.

A circular recording does not guarantee retaining infinite history: old data is evicted at limits, and high event density can shorten the actual retained time span.

**JFR retention limits do not replace storage policies for dumped `.jfr` files.** Dumped files are separate artifacts needing access control, quotas, deletion schedules, and secure storage.

## 11. Starting a Recording at Startup

To observe bootstrap or issues occurring before you can attach to the JVM, enable JFR on startup:

~~~bash
java -XX:StartFlightRecording=name=startup,settings=default,duration=60s,filename=startup.jfr -jar app.jar
~~~

In **-XX:StartFlightRecording**, options are separated by **commas**. In **jcmd JFR.start**, options are separated by **spaces**.

A 60-second recording will not contain events occurring afterward. If an issue happens only after the application warms up or under live load, capture the recording during that phase.

**Do not use legacy flags like `-XX:+UnlockCommercialFeatures` or `-XX:+FlightRecorder`** as standard guidance for Java 27. JFR is an official built-in component in modern JDKs.

## 12. Inspecting `.jfr` Files from the Command Line

Once you have a recording file:

~~~bash
jfr summary investigation.jfr
jfr metadata investigation.jfr
jfr print --events jdk.CPULoad investigation.jfr
jfr view hot-methods investigation.jfr
jfr view gc-pauses investigation.jfr
~~~

Subcommands:

- **summary**: summarizes event types, counts, and sizes in the file.
- **metadata**: inspects event schemas and field structures.
- **print**: prints individual events; filterable by name or category.
- **view**: aggregates events into built-in tabular views such as **hot-methods** or **gc-pauses**.

**Available view names can change across JDKs and captured events.** Run **jfr --help view** to list supported views. If a recording lacks required events, the corresponding view may be empty or incomplete.

Running **summary first** confirms the file covers the expected time span and event types before deeper analysis.

## 13. Filtering Events and Exporting Structured Data

A multi-minute recording can hold thousands to millions of events. Filter before printing text:

~~~bash
# Filter by event type name:
jfr print --events jdk.GarbageCollection investigation.jfr

# Filter multiple event types:
jfr print --events jdk.CPULoad,jdk.GarbageCollection investigation.jfr

# Print as JSON for downstream analysis pipelines:
jfr print --json --events jdk.CPULoad investigation.jfr

# Limit printed stack depth:
jfr print --stack-depth 20 --events jdk.ExecutionSample investigation.jfr
~~~

**`jfr print --json` does not sanitize a recording into harmless data.** Fields may contain class names, method names, file paths, environment properties, and application values. Export or ship to external pipelines only when authorized and compliant with data policy.

For very large files, **do not print the entire recording** to the terminal or log system. Use **jfr view** to aggregate, **print --events** to filter, or the Consumer API to stream events.

## 14. Opening Recordings in Java Mission Control

Workflow with **JMC**:

1. Install JMC from a trusted distributor and ensure the version supports your target JDK/recording format.
2. Launch JMC as a standalone application.
3. Choose **File → Open File...** or the equivalent open command in your JMC version.
4. Select the captured **.jfr** file and wait for JMC to load and index the data.
5. Review **Automated Analysis Results** (if shown), then inspect pages for **Java Application**, **Threads**, **Memory**, **I/O**, and **Garbage Collections**; exact tab names may vary by JMC release.
6. Use **time range selection**, filters, and stack-trace views to zoom into the symptom window.

JMC opens files for **offline** analysis without connecting directly to live servers, making it well suited when JVMs run in sensitive production networks.

**JMC is not part of the JDK 27 launcher.** Never assume a `jmc` binary exists in `JAVA_HOME/bin`.

## 15. Automated Analysis Is a Hint, Not a Final Verdict

JMC runs automated rules and heuristics to flag potential anomalies, such as:

- Notable GC pause durations.
- High allocation or contention patterns.
- Methods/stacks appearing frequently in samples.
- Unusual thread scheduling or I/O activity.
- Noteworthy JVM configuration settings.

Automated results are **signals for deeper investigation**, not sufficient proof to change JVM configuration immediately.

Recommended flow:

~~~text
Observe rising p99 latency
       ↓
Select the symptom time window in JMC
       ↓
Inspect CPU / GC / allocations / I/O / locks
       ↓
Correlate request logs, traces, and metrics
       ↓
Form a specific hypothesis
       ↓
Apply controlled change and re-measure
~~~

A warning about high allocations does not automatically mean a memory leak. Nor does a hot method in a profile prove optimizing that method will improve production p99 latency.

## 16. Choosing Comparable Time Ranges and Workloads

When comparing two recordings, ensure comparable conditions:

| Condition | What to verify |
|---|---|
| Application version | Same commit/build or known changes |
| JVM/JDK | Identical or exact differences documented |
| JFR settings | Equivalent events, thresholds, sampling |
| Request mix | Endpoint ratios, payloads, query shapes |
| Throughput | Requests/s, batches/s, scheduled jobs |
| Resources | CPU cores/quota, heap, container memory, disk |
| Warm-up | Whether JIT compiled hot paths and caches are warm |
| Timing | Symptom window vs. baseline window |
| Dependencies | Database, network, downstream latencies |

A recording taken while the system is idle **does not represent** behavior at 5,000 requests/second. At 100% CPU, sample ratios are most meaningful when paired with CPU/quota and throughput metrics.

**For microbenchmarks**, use a dedicated methodology such as JMH when appropriate; JFR provides internal evidence during a workload, not statistical error control, warm-up management, or formal benchmarking.

## 17. Investigating CPU Hotspots with Execution Samples

When metrics show high Java CPU usage, inspect **hot-methods**, execution samples, and stack traces.

~~~bash
jfr view hot-methods investigation.jfr
jfr print --events jdk.ExecutionSample investigation.jfr
~~~

How to read them:

1. Filter to the time window where **CPU was actually high**.
2. Inspect the call tree and frequently appearing methods/frames.
3. Distinguish **self time** from **inclusive time** in the tool's view: a wrapper method can appear in many stacks without consuming CPU itself.
4. Inspect the corresponding code, data structures, and call frequency.
5. Cross-check against end-to-end execution duration and container CPU quota.

**Sample count is the number of samples**, not the invocation count. A method called 10 million times that completes very quickly may appear rarely; a method in a long loop may appear heavily.

If CPU usage is low while latency is high, the primary cause is likely **waiting on I/O, monitors, downstream dependencies, or queues**, not a CPU hotspot. Do not look only at the hot methods table.

## 18. Analyzing Allocation Pressure

The JVM can allocate huge volumes of short-lived objects **without having a memory leak**; GC reclaims unreachable objects. Performance problems stem from **allocation rate**, object retention patterns, and GC cost.

Useful views:

~~~bash
jfr view allocation-by-class investigation.jfr
jfr view allocation-by-site investigation.jfr
~~~

Events like **jdk.ObjectAllocationSample** reflect sampled allocations. Do not treat sample counts as exact totals of every object allocated.

When investigating:

- Identify which classes and code paths allocate heavily.
- Distinguish **high short-lived allocation** from **long-lived object retention**.
- Compare allocation rate to throughput: double the allocation under double the workload is not necessarily a regression.
- Inspect string/boxing churn, temporary collections, JSON serialization, buffering, and data structures.
- Re-test after optimizing under the same workload to verify you did not trade lower allocation for higher CPU or latency.

JFR **points** to allocation sites; proving a retention leak and reference chains often requires a **heap dump**, heap analysis, and GC root inspection with appropriate tools.

## 19. GC: Separating Allocation, Heap Occupancy, and Pause Time

GC must be evaluated alongside **heap sizing**, **allocation rate**, **live set**, **collection behavior**, and **latency**.

~~~bash
jfr view gc investigation.jfr
jfr view gc-pauses investigation.jfr
jfr print --events jdk.GarbageCollection investigation.jfr
~~~

Key questions:

1. Is GC running frequently?
2. Do pause intervals align with p99 latency spikes?
3. Does post-GC heap occupancy return to a stable baseline or climb steadily?
4. Did allocation rate rise proportionally with throughput or spike abnormally?
5. Is promotion or object retention growing the live set?
6. Is CPU consumed by application threads, GC threads, or other activity?

~~~text
Allocation ↑
   ↓
GC frequency may ↑
   ↓
Pause/CPU pressure may ↑
   ↓
Latency impacted depending on GC and workload
~~~

**Do not conclude a memory leak from a single heap usage increase** or a single long GC. The JVM can expand heap regions per ergonomics and normal allocation patterns. You need trends over multiple GC cycles, retained-object info, and heap evidence if suspecting a leak.

Across different collectors, pause/phase interpretations differ; do not compare raw numbers directly without accounting for collector, heap, and workload.

## 20. Thread Contention, Monitors, and Blocked Time

JFR records events for thread synchronization and blocking. For example, **jdk.JavaMonitorEnter** captures monitor contention delays.

~~~bash
jfr print --events jdk.JavaMonitorEnter investigation.jfr
jfr view contention-by-class investigation.jfr
jfr view contention-by-thread investigation.jfr
~~~

When seeing notable contention:

- Identify which monitor/class is contended.
- Identify which threads are waiting and which thread may hold the lock.
- Inspect stack traces at the wait site.
- Check for I/O or lengthy processing **inside `synchronized` blocks**.
- Review lock scope and shared mutable state.

**A contention event does not equal deadlock.** Detecting deadlocks may require thread dumps or multi-thread wait-graph analysis:

~~~bash
jcmd 12345 Thread.print
~~~

Use only when operationally authorized and necessary; thread dumps also contain class/method names and sensitive data.

With virtual threads, JVM handling of blocking/pinning evolved in recent JDK releases. **Do not mechanically repeat old advice that every `synchronized` block pins a virtual thread**; check the specific JDK version and observed events/metrics.

## 21. File I/O and Socket I/O

I/O waits can elevate latency even when CPU is low.

Helpful views:

~~~bash
jfr view file-reads-by-path investigation.jfr
jfr view socket-reads-by-host investigation.jfr
~~~

What to look for:

- Where slow or prolonged reads/writes occur.
- Byte counts and operation frequencies.
- Stack traces of calling code.
- Correlation with connection pool limits, network latency, database timeouts, and downstream metrics.
- Application-managed waits vs. OS/network waits.

A **prolonged socket read** does not prove the network itself is broken: the server may be waiting because the remote peer has not sent data yet, a query is slow, timeouts are huge, or multiple proxy hops sit in between. JFR provides **JVM-side symptoms**, which must be paired with dependency telemetry.

When filtering events by host/path, avoid exposing sensitive file paths or internal endpoints to unauthorized viewers.

## 22. Asynchronous Tasks and Virtual Threads

In applications using **ExecutorService**, **CompletableFuture**, or **virtual threads**, a single request can span multiple threads and stages.

JFR shows individual threads and events, but does not automatically provide a complete **distributed trace** for the entire request. To tie work to business context:

- Emit **custom events** with an operation name or **non-sensitive** correlation ID.
- Record per-stage latencies such as parsing, DB, mapping, and external calls.
- Correlate with tracing/metrics to identify the critical path.
- Avoid putting full request bodies, tokens, or personal user identifiers in event fields.

A high virtual-thread count is not inherently a problem. Look at the genuinely bounded resources: CPU, DB connections, sockets, downstream rate limits, memory/stack usage, and wait times.

**Do not equate CPU samples with async task latency**: a task spending most of its time waiting on the network may barely show up in CPU samples yet still delay request completion.

## 23. Startup, Class Loading, and JIT Compilation

When an application is slow on initial runs or right after redeployment, a startup recording helps inspect:

- Class loading and initialization.
- JIT compilation activity.
- GC during heavy object creation.
- Thread setup and background tasks.
- Startup-related I/O durations.

~~~bash
java -XX:StartFlightRecording=name=startup,settings=profile,duration=90s,filename=startup.jfr -jar app.jar
~~~

Then:

~~~bash
jfr summary startup.jfr
jfr view longest-class-loading startup.jfr
~~~

**Note:** A method running slowly on first execution may be paying for class initialization, JIT warm-up, config loading, or cache misses rather than poor algorithmic complexity. Benchmarks must include warm-up and compare steady-state conditions.

Compilation and class-loading views depend on event settings, so not every recording contains the data needed for them.

## 24. Creating Custom JFR Events for Business Logic

The JDK allows applications to define events by **extending `jdk.jfr.Event`**:

~~~java
import jdk.jfr.Category;
import jdk.jfr.Description;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Threshold;

@Name("demo.OrderProcessing")
@Label("Order Processing")
@Description("Timing of an order processing step")
@Category({"Application", "Orders"})
@Threshold("1 ms")
class OrderProcessingEvent extends Event {
    @Label("Operation")
    String operation;

    @Label("Item Count")
    int itemCount;

    @Label("Succeeded")
    boolean succeeded;
}
~~~

Annotation meanings:

| Annotation | Purpose |
|---|---|
| **@Name** | Stable event type name for filtering in CLI/JMC |
| **@Label** | Human-readable display label |
| **@Description** | Explains the event's meaning |
| **@Category** | Groups events inside analysis tools |
| **@Threshold** | Default duration threshold for recording the event |
| **@StackTrace** | Controls default stack-trace capture |
| **@Enabled** | Default enabled/disabled state of the event |

**`@Threshold("1 ms")`** means events shorter than the threshold may not be recorded. A recording configuration can override this setting for targeted diagnostics.

Supported JFR event field types include primitives, **String**, **Thread**, and **Class**; `static`/`transient` fields or unsupported reference types do not become event fields as expected. Do not attach an arbitrary object graph or `List` expecting JFR to serialize it automatically.

## 25. `Event.begin`, `end`, `shouldCommit`, and `commit`

Lifecycle for a timed event:

~~~java
OrderProcessingEvent event = new OrderProcessingEvent();
event.operation = "calculate-total";
event.begin();

try {
    performOperation();
    event.succeeded = true;
} finally {
    event.end();

    if (event.shouldCommit()) {
        event.itemCount = knownItemCount;
        event.commit();
    }
}
~~~

In this illustration, `performOperation` and `knownItemCount` belong to the application, not the JDK API.

- **begin()**: marks the start of duration timing.
- **end()**: marks the end.
- **isEnabled()**: indicates whether any active recording enables this event.
- **shouldCommit()**: checks whether the event qualifies to be recorded given enabled status and current threshold.
- **commit()**: records the event when appropriate.

**Compute expensive metadata after `shouldCommit()` when possible**: if the event is disabled or below threshold, this avoids building large strings or running extra queries unnecessarily.

**Never throw JFR errors in place of business errors**; if an event is purely diagnostic, ensure failures gathering metadata cannot mask the operation's main exception. In production, avoid populating event payloads with sensitive data.

## 26. Custom Events Are Not Distributed Tracing

A custom event may record:

~~~text
OrderProcessing[operation=calculate-total, duration=15ms]
~~~

This is very helpful alongside CPU, GC, and I/O events in the same recording. However:

- It does not automatically propagate context across services.
- It does not guarantee span hierarchies, sampling policies, or distributed trace IDs.
- It is not a durable business audit log.
- Event delivery is not guaranteed when recordings or event types are disabled.
- Events can be dropped under JFR retention limits or configuration changes.

**JFR is a diagnostic tool**, not a system of record for confirming payment completion or performing mandatory financial accounting.

If correlating with tracing, record only a **privacy- and cardinality-reviewed correlation ID**, never auth tokens or personal data.

## 27. The `Recording` API Inside Java Applications

Aside from `jcmd`, an application can control JFR via **`jdk.jfr.Recording`**:

~~~java
import java.nio.file.Path;
import java.time.Duration;
import jdk.jfr.Configuration;
import jdk.jfr.Recording;

Path output = Path.of("application.jfr");

try (Recording recording = new Recording(
        Configuration.getConfiguration("default"))) {

    recording.setName("application-diagnostics");
    recording.setToDisk(true);
    recording.setMaxAge(Duration.ofMinutes(10));
    recording.setMaxSize(64L * 1024 * 1024);

    recording.start();

    // Execute the workload to observe.

    recording.stop();
    recording.dump(output);
}
~~~

**Recording** implements `AutoCloseable`: use **try-with-resources** to release resources associated with the `Recording` instance. If `setDestination` is not used, **`dump(Path)`** writes the file on demand.

Do not create a new `Recording` **per request** in a production service. Data collection should follow clear lifecycle, permission, and quota policies; custom events are the right mechanism for timing individual steps within an active recording.

Depending on runtime conditions, some methods may throw exceptions if the file cannot be written or JFR is unavailable. Handle errors so diagnostic failures never break the business flow.

## 28. Standalone Demo: Recording and Reading Custom Events

`JfrDiagnosticsDemo.java` below creates a recording, runs a workload, records five custom events, writes `demo-recording.jfr`, and reads back the events generated by the program.

~~~java
import java.nio.file.Path;
import java.time.Duration;

import jdk.jfr.Category;
import jdk.jfr.Configuration;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.Threshold;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrDiagnosticsDemo {
    @Name("demo.OrderWork")
    @Label("Order Work")
    @Category({"Application", "Orders"})
    @Threshold("0 ms")
    static class OrderWorkEvent extends Event {
        @Label("Operation")
        String operation;

        @Label("Item Count")
        int itemCount;

        @Label("Succeeded")
        boolean succeeded;
    }

    static int compute(int count) {
        int checksum = 0;

        for (int i = 0; i < count; i++) {
            checksum += i % 7;
        }

        return checksum;
    }

    public static void main(String[] args) throws Exception {
        Path output = Path.of("demo-recording.jfr");

        try (Recording recording =
                new Recording(Configuration.getConfiguration("default"))) {

            recording.setName("jfr-demo");
            recording.setToDisk(true);
            recording.enable(OrderWorkEvent.class)
                .withThreshold(Duration.ZERO);

            recording.start();

            for (int i = 1; i <= 5; i++) {
                OrderWorkEvent event = new OrderWorkEvent();
                event.operation = "simulate-order";
                event.itemCount = i * 100;
                event.begin();

                try {
                    int checksum = compute(800_000);
                    event.succeeded = (checksum != Integer.MIN_VALUE);

                } finally {
                    event.end();

                    if (event.shouldCommit()) {
                        event.commit();
                    }
                }
            }

            recording.stop();
            recording.dump(output);
        }

        int customCount = 0;

        try (RecordingFile recordingFile = new RecordingFile(output)) {
            while (recordingFile.hasMoreEvents()) {
                RecordedEvent event = recordingFile.readEvent();

                if (!event.getEventType().getName()
                        .equals("demo.OrderWork")) {
                    continue;
                }

                customCount++;

                System.out.println(
                    event.getString("operation")
                        + " items=" + event.getInt("itemCount")
                        + " duration=" + event.getDuration()
                );
            }
        }

        System.out.println("Custom events: " + customCount);
        System.out.println("Recording: " + output.toAbsolutePath());
    }
}
~~~

Compile and run with a JDK 27 supporting JFR:

~~~bash
javac -encoding UTF-8 JfrDiagnosticsDemo.java
java JfrDiagnosticsDemo
~~~

Expected output: five lines containing **simulate-order**, item counts **100, 200, 300, 400, 500**, and actual durations, followed by:

~~~text
Custom events: 5
Recording: .../demo-recording.jfr
~~~

Event durations depend on hardware, JIT, load, and scheduling, so they are **not fixed**. The final path depends on the directory where the program is run.

The demo uses **`Duration.ZERO`** to ensure custom events are not filtered out by duration thresholds in the example; **this is not a default recommendation for high-frequency events in production**.

## 29. Analyzing the Demo File with `jfr`

After running the demo program:

~~~bash
jfr summary demo-recording.jfr
jfr print --events demo.OrderWork demo-recording.jfr
jfr metadata --events demo.OrderWork demo-recording.jfr
~~~

In **summary**, look for event type **demo.OrderWork**. In **print**, inspect each event's **operation**, **itemCount**, **succeeded**, **startTime**, and **duration**.

If using JMC:

1. Open **demo-recording.jfr**.
2. Open the Event Browser or list of event types.
3. Locate **Application → Orders** or **demo.OrderWork**.
4. Inspect durations and item-count fields.
5. Correlate custom event timestamps with other JVM events in the recording.

**Do not infer CPU time from an event's duration**: the event measures *wall-clock elapsed time* between `begin` and `end`, which can include time the thread was not running due to scheduling, locks, or I/O. Separating CPU from waiting requires complementary events or metrics.

## 30. Streaming File Reads with `RecordingFile`

If you only need to process specific event types, **`RecordingFile`** provides a sequential API:

~~~java
import java.nio.file.Path;
import jdk.jfr.consumer.RecordingFile;

Path path = Path.of("demo-recording.jfr");

try (RecordingFile file = new RecordingFile(path)) {
    while (file.hasMoreEvents()) {
        var event = file.readEvent();

        if ("demo.OrderWork".equals(event.getEventType().getName())) {
            System.out.println(event.getDuration());
        }
    }
}
~~~

**`RecordingFile.readAllEvents(Path)`** is also supported, but it returns a **`List`** containing all events; for large recordings, prefer sequential iteration to avoid holding excessive objects in RAM.

**Open recordings only from trusted sources.** The `RecordingFile` Javadoc warns about processing recording files supplied by untrusted parties; for untrusted files, apply isolation, resource limits, and proper operational controls.

When processing `.jfr` files for reports, avoid storing full event payloads into databases or dashboards without checking for sensitive data.

## 31. JFR Event Streaming for Early Reaction

Java provides **`jdk.jfr.consumer.RecordingStream`** when you need live events from a running application without waiting to dump and analyze a file.

~~~java
import java.time.Duration;
import jdk.jfr.consumer.RecordingStream;

try (RecordingStream stream = new RecordingStream()) {
    stream.enable("jdk.CPULoad")
        .withPeriod(Duration.ofSeconds(1));

    stream.onEvent("jdk.CPULoad", event -> {
        float fraction = event.getFloat("jvmUser");
        System.out.println("JVM user CPU fraction: " + fraction);
    });

    stream.startAsync();

    Thread.sleep(3_000);
}
~~~

In this example, **`stream.startAsync()`** begins asynchronous event processing; leaving `try-with-resources` closes the stream. Events may fire fewer times during short runs or under varying runtime conditions.

**Do not log every event at an unbounded rate in production.** When using event streaming for metrics or alerts, bound queues, rates, callback error handling, and shutdown behavior.

A JFR event stream is an observability channel, **not a transactional message queue with persistence and business retry guarantees**.

## 32. Overhead, Event Volume, and Data Loss

JFR is designed for low-overhead profiling in many scenarios, yet costs still exist:

| Cost source | When it grows |
|---|---|
| Capturing stack traces | High event frequency, deep stacks |
| Low-threshold events | Very large numbers of short events recorded |
| Custom events with `String` | Creating/writing many values or sensitive metadata |
| Disk repository writes | High event volume, slow disks, or tight quotas |
| Frequent dumps | Extra I/O and multiple files |
| Reading data in-process | `RecordingFile` holding/parsing many events |
| JMC analyzing large files | RAM and CPU on the analysis machine |
| Streaming callbacks | Heavy callback work or falling behind the event rate |

To keep overhead under control:

1. Start with **default** for long recordings and increase detail only with a hypothesis.
2. Set sensible **maxage/maxsize** limits for continuous recording.
3. Enable only needed event types with meaningful **thresholds/periods**.
4. Never embed personal data or secrets into custom event fields.
5. Monitor disk/repository usage, latency, CPU, and recording sizes.
6. Compare workloads with and without heavy profiling enabled when measuring overhead.
7. Plan for missing diagnostic data or dropped events.

**Do not treat `.jfr` files as complete, zero-loss logs.** Events can be omitted due to configuration, sampling, buffer/disk limits, and runtime state.

## 33. Data Security and Access Control for Recordings

A **.jfr** file can contain:

- Package, class, and method names plus stack traces.
- Thread names, file paths, and addresses/hostnames depending on events.
- Certain system properties and JVM configuration details.
- Custom event fields, which an application might inadvertently populate with user data.
- Technical strings or metadata exposing internal architecture.

Minimum policy:

- **Only authorized personnel** may attach `jcmd` or read `.jfr` files.
- Store files in OS-protected directories; never place them under a web root.
- Limit retention duration, file count, and total size.
- Encrypt at rest and in transit per organizational policy.
- Inspect and **remove/redact sensitive data** before sharing externally.
- Keep authorization headers, passwords, tokens, and full query/request bodies out of custom events.
- Audit who created recordings, for what purpose, and when they are deleted.

**`jfr scrub`** helps strip selected data/events from recordings, but does not guarantee automatic removal of all sensitive data across every event field. Never use it as a substitute for content review and data-sharing approval.

## 34. Recording GC Roots and Leak Analysis Have Specific Costs

Diagnostic JFR options can capture **paths to GC roots** on dump/stop:

~~~bash
# Use only in authorized environments when investigating a memory leak.
jcmd 12345 JFR.dump name=rolling path-to-gc-roots=true filename=leak-investigation.jfr
~~~

This option can **cause pauses and extra execution time**, because the JVM must trace reference paths to the relevant objects. Do not enable it on every long-running recording just to "have more data."

To investigate a leak:

1. Check post-GC memory trends over time.
2. Find notable allocating types and stacks.
3. Enable deeper diagnostic options within a controlled window.
4. Combine with heap dumps and retained-reference analysis if needed.
5. Check class loader/thread/cache/listener lifecycles if suspecting a redeploy leak.

JFR helps identify **when and where** a problem happens; full object retention chains often still require dedicated heap analysis tools.

## 35. When to Use JFR vs. Other Tools

| Need | Preferred tool |
|---|---|
| Investigate CPU/GC/allocations/locks inside the JVM | **JFR + JMC** or **`jfr` CLI** |
| Quickly query event totals | **`jfr summary/view`** |
| Capture a short profile on a running JVM | **`jcmd JFR.start/dump/stop`** |
| Continuous recording for post-incident analysis | **JFR rolling recording** with retention |
| Measure business steps inside the same JVM | **Custom JFR events** |
| Trace requests across multiple microservices | **Distributed tracing** |
| Track long-term SLOs and alerts | **Metrics/monitoring** |
| Microbenchmark a method or data structure | **JMH** following benchmark methodology |
| Inspect detailed object retention/GC roots | **Heap dump + heap analyzer** when needed |
| Investigate stuck threads or immediate deadlocks | **Thread dumps/`jcmd`** paired with JFR |
| Analyze native memory outside the Java heap | **Native Memory Tracking** and OS monitoring |

No single tool replaces all others. For instance, an application with high p99 latency caused by a slow database may have no Java CPU hotspot at all; in that case tracing and DB metrics may be more decisive than JFR.

## 36. Repeatable Production Investigation Workflow

~~~mermaid
flowchart TD
    A["1. Confirm symptoms + impact scope"] --> B["2. Collect baseline/metrics"]
    B --> C["3. Choose default/profile + duration"]
    C --> D["4. Create JFR recording with retention"]
    D --> E["5. Inspect summary / JMC timeline"]
    E --> F{"Primary signal?"}
    F -->|"CPU"| G["Execution samples + hot methods"]
    F -->|"Memory / GC"| H["Allocations, heap trend, GC pauses"]
    F -->|"Latency / waiting"| I["Threads, monitors, I/O, dependencies"]
    G --> J["6. Root-cause hypothesis"]
    H --> J
    I --> J
    J --> K["7. Controlled change"]
    K --> L["8. Compare recording + SLOs"]
~~~

Example runbook for a slow service:

1. Record when p99 latency rose and how it correlates with traffic.
2. Verify JVM, PID, container, and file write permissions.
3. Start a short `profile` recording during a loaded window (if authorized).
4. Verify the recording exports cleanly without exceeding quotas.
5. Run **`jfr summary`** to confirm recorded event types.
6. Open JMC and select the exact time range showing symptoms.
7. Investigate CPU/allocations/GC/locks/I/O following the strongest signal.
8. Verify hypotheses against logs, traces, metrics, and code.
9. Change one factor at a time where possible.
10. Re-measure under equivalent workload, checking p99, throughput, CPU, and memory.
11. Clean up old files/recordings according to retention policy.

**Do not tune JVM flags based on a single JMC screenshot** without a baseline and workload verification.

## 37. Common Mistakes

| Mistake | Harm | Better approach |
|---|---|---|
| Starting JFR only after the incident ends | Misses root-cause data | Rolling recording with bounded retention |
| Running high-detail `profile` indefinitely | High overhead and disk usage | `default` long-term, `profile` in controlled windows |
| Assuming JMC ships with every JDK | Cannot locate the app | Install JMC separately matching target version |
| Not verifying PID and attach permissions | Targets wrong JVM or fails attach | `jcmd -l`, check user/runtime |
| Writing relative filenames without knowing cwd | Confuses target process cwd | Use authorized absolute paths |
| Printing all events as JSON to debug | Floods logs and storage | Filter events/views first |
| Treating sample counts as call counts | Misidentifies hotspots | Understand sampling |
| Treating high allocations as a memory leak | Optimizes the wrong target | Compare live set/retained objects |
| Assuming frequent GC is the sole cause of p99 | Ignores DB/I/O/locks | Correlate timeline and dependencies |
| Treating custom event duration as CPU time | Confuses waiting with CPU | Pair with execution samples/metrics |
| Seeing missing periodic samples and assuming no activity | Event disabled or threshold too high | Inspect `.jfc` / `JFR.check verbose` |
| Putting request bodies/tokens into custom events | Leaks secrets | Restrict fields and redact data |
| Enabling `path-to-gc-roots` on every dump | Can cause significant pauses | Enable only during leak investigations |
| Comparing recordings with different traffic/JDK/JFR settings | Draws wrong regression conclusions | Standardize measurement conditions |
| Calling `System.gc()` to trigger events | Alters workload and GC | Let the collector run under real load |
| Treating JFR as full tracing/audit | Lacks causal spans and durability | Combine with dedicated observability |
| Acting solely on an automated rule | Heuristics lack full context | Inspect raw events, stacks, and baseline |

## 38. Hands-On Exercises

**Exercise 1 — Short recording.** Run a sample Java application in an authorized environment, use **`jcmd -l`**, then **`JFR.start settings=default duration=60s`**. Verify the recording with **`JFR.check`** and inspect it with **`jfr summary`**.

**Exercise 2 — Continuous recording.** Start a recording with **`disk=true maxage=30m maxsize=128m`**, dump a 10-minute window for investigation, and verify the recording keeps running. Explain the difference between **`JFR.dump`** and **`JFR.stop`**.

**Exercise 3 — Default vs. profile.** Run the exact same workload twice: once with **`default`**, once with **`profile`**. Compare event type counts, file size, CPU/latency, and ease of spotting a hotspot. Do not draw conclusions if the workloads differed significantly.

**Exercise 4 — CPU.** Create a CPU-bound workload with repeated computation. Inspect **`hot-methods`** and stack samples. Explain why sample counts do not equal method invocation counts.

**Exercise 5 — GC and allocation.** Create a workload allocating many short-lived objects in a lab environment. Compare **`allocation-by-class`**, GC pauses, and post-GC heap usage. Explain the difference between allocation pressure and a memory leak.

**Exercise 6 — Contention.** Create a `synchronized` operation with a noticeable lock hold time and invoke it concurrently from multiple threads. Observe **`JavaMonitorEnter`** and waiting stack traces; test how thresholds change recorded event counts.

**Exercise 7 — Custom JFR event.** Modify the demo to record **`operation`**, **`itemCount`**, and **`success`** for two work types. Set a business-relevant threshold, use **`shouldCommit()`**, and compare files with and without very short operations.

**Exercise 8 — Offline JMC.** Open a `.jfr` file in JMC, select the right time range, inspect automated analysis and a CPU/GC page. Record your hypothesis and how to verify it with metrics or code.

**Exercise 9 — Privacy.** Design a retention, file-permission, and redaction policy for production recordings. Explain why raw `.jfr` files must never be attached directly to public tickets.

**Exercise 10 — Investigation plan.** An API shows rising p99 latency while CPU is low and heap is stable. Choose appropriate JFR events/views and additional data needed to distinguish socket I/O, DB pool waits, and thread contention.

## 39. JFR/JMC Practice Checklist in Java 27

- [ ] Have a specific performance question before enabling a recording.
- [ ] Understand JFR is built into the JVM, while JMC is a separately installed analysis app.
- [ ] Identify exact JVM/PID, JDK version, and attach permissions.
- [ ] Distinguish **`jcmd`** for controlling recordings from **`jfr`** for reading `.jfr` files.
- [ ] Know how to use **`JFR.start`**, **`JFR.check`**, **`JFR.dump`**, and **`JFR.stop`**.
- [ ] Know **`dump` does not stop a recording**; `stop` ends it.
- [ ] Choose **`default`** or **`profile`** according to required detail and overhead.
- [ ] Bound **`maxage`**, **`maxsize`**, duration, and output paths.
- [ ] Avoid legacy commercial JFR activation flags in Java 27 setups.
- [ ] Use **`jfr summary`** to verify which event types were recorded.
- [ ] Use **`jfr view/print`** with filters instead of dumping every event.
- [ ] In JMC, select the symptom time range and compare against a baseline.
- [ ] Remember execution/allocation samples do not record every call or allocation.
- [ ] Never treat GC frequency or allocation rate as proof of a memory leak.
- [ ] Combine CPU, GC, locks, I/O, and dependency metrics when locating causes.
- [ ] Create custom events with **`jdk.jfr.Event`** when business context is needed.
- [ ] Use **`begin/end/shouldCommit/commit`** properly.
- [ ] Never record tokens, passwords, personal data, or request bodies in JFR.
- [ ] Use **`Recording`/`RecordingFile`** with try-with-resources in diagnostic code.
- [ ] Use **`RecordingStream`** for live monitoring while bounding callback workload.
- [ ] Never treat `.jfr` files as audit logs or complete distributed traces.
- [ ] Capture GC roots or heavier stack traces only after accounting for overhead.
- [ ] Protect `.jfr` files with access control, retention limits, and safe sharing rules.
- [ ] Verify the effect of changes with the same workload and SLO metrics.
- [ ] Never deploy an "optimization" solely because an automated rule suggested it.
- [ ] Check JMC compatibility and event settings if a recording does not display as expected.

**Conclusion:** JFR captures evidence of **what the JVM and application were doing during a time window**, while JMC turns those events into views for forming hypotheses and investigating. Tool effectiveness comes not from enabling every event, but from **defining the symptom, choosing the right settings, capturing the right window, reading the right data, and re-measuring after changes**. In Java 27, using JFR/JMC well means combining profiling, metrics, tracing, and strong operational data protection.

## References

- [Java SE 27 — Troubleshooting Guide: Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): JFR, JMC, `jcmd`, and related diagnostic tools.
- [JDK 27 — `jcmd` command reference](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): `JFR.start/check/dump/stop`, parameters, and access permissions.
- [JDK 27 — `jfr` command reference](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html): `summary`, `view`, `print`, `metadata`, `configure`, `scrub`.
- [Java SE 27 — `jdk.jfr.Event`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.jfr/jdk/jfr/Event.html): custom events, `begin`/`end`/`commit`/`shouldCommit`.
- [Java SE 27 — `jdk.jfr.Recording`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.jfr/jdk/jfr/Recording.html): configuring and controlling recordings in Java.
- [Java SE 27 — `jdk.jfr.Configuration`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.jfr/jdk/jfr/Configuration.html): `default`/`profile` and settings.
- [Java SE 27 — `RecordingFile`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading `.jfr` files event by event.
- [Java SE 27 — `RecordingStream`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): consuming event streams inside the JVM.
- [OpenJDK — JDK Mission Control](https://github.com/openjdk/jmc): open-source project for JMC.
- [Oracle — JDK Mission Control](https://www.oracle.com/java/technologies/jdk-mission-control.html): downloads, documentation, and usage guides.
- [dev.java — Configuring JFR](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/configure/): recording options, `.jfc`, and event settings.
- [dev.java — JFR command line tool](https://dev.java/learn/jvm/jfr/tools/): `jfr` commands and filtering recordings.
