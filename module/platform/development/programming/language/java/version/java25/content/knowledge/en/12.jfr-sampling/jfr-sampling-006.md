# Analyzing Execution Samples Alongside GC, Allocation, Lock, and I/O Events

When a Java service runs slowly, inspecting CPU or heap alone is rarely enough to locate the root cause. Threads may be executing CPU-heavy code, waiting on garbage collection, contending on monitors, parked on queues, or waiting on databases, networks, or files. **Java Flight Recorder (JFR)** captures JVM and application events along a shared timeline. Combining **execution stack samples** with GC, allocation, lock, and I/O events within the same window lets you form bottleneck hypotheses and verify them with data.

This lesson belongs to the **JFR Sampling** chapter of the **JAVA_VERSION_JAVA25** module. It uses JDK 25 and currently applicable JFR capabilities—especially **JEP 518 — JFR Cooperative Sampling**—alongside standard events such as `jdk.ExecutionSample`, `jdk.ObjectAllocationSample`, `jdk.GarbageCollection`, `jdk.JavaMonitorEnter`, `jdk.ThreadPark`, `jdk.SocketRead`, and `jdk.FileRead`. It focuses on analyzing execution samples together with GC, allocation, lock, and I/O events; legacy profilers or legacy events are not used as the default workflow.

> **Data reading principle:** samples are statistical observations at chosen instants, not logs of every method invocation or object allocation. Duration events capture the elapsed time of instrumented operations. Both types of data answer different questions; read them together on the same timeline and workload.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain how JFR recordings, events, stack traces, and sampling differ.
2. Describe the role of JEP 518 in HotSpot's cooperative sampling mechanism on JDK 25.
3. Use `jdk.ExecutionSample` to find CPU-consuming methods and call paths.
4. Use `jdk.ObjectAllocationSample` to locate high object allocation sites and correlate with GC events.
5. Read `jdk.GarbageCollection`, `jdk.GCPhasePause`, and `jdk.GCHeapSummary` to analyze GC cycles and pauses.
6. Distinguish monitor contention, `Object.wait`, and park/lock contention via appropriate events.
7. Use `jdk.SocketRead`, `jdk.SocketWrite`, `jdk.FileRead`, and `jdk.FileWrite` to identify I/O wait times.
8. Start, check, dump, and stop recordings with `jcmd`; summarize and filter recordings with `jfr`.
9. Correlate events by timestamp, duration, thread, and stack trace to test hypotheses.
10. Choose profiles, event thresholds, and recording durations aligned with overhead and operational goals.
11. Recognize sampling limits, event loss, sensitive data, and workload-induced skew.
12. Establish a repeatable performance investigation workflow for Java/Spring Boot applications.

## 2. What Does JFR Record?

JFR is an event recording system inside the JVM. Each event can include a timestamp, duration, thread, payload, and stack trace depending on event type and recording configuration. JFR writes data to a binary `.jfr` file, analyzable via Java Mission Control (JMC) or the `jfr` CLI tool.

Events originate from:

- HotSpot/JVM: GC, class loading, safepoints, threads, compilation, and runtime activity.
- Java runtime/libraries: socket, file I/O, monitors, exceptions, and other instrumented operations.
- Application: custom JFR events defined by developers to mark useful business milestones.

JFR is more than a CPU profiler. It puts multiple data categories onto a single timeline so you can link a symptom to JVM behavior.

### 2.1. Distinguishing Samples from Duration Events

| Data Type | How Recorded | Question Answered | Examples |
|---|---|---|---|
| Execution sample | Stack sampled at instants | Which method is the thread typically executing? | `jdk.ExecutionSample` |
| Allocation sample | Sampling of allocation events | Which object types and call paths drive allocations? | `jdk.ObjectAllocationSample` |
| Duration event | Records start/end timestamps or duration | How long did a thread wait for an activity? | `jdk.SocketRead`, `jdk.JavaMonitorEnter` |
| GC event | Records GC cycles and phases | When did GC start, how long did pauses last, how did heap change? | `jdk.GarbageCollection`, `jdk.GCPhasePause` |
| Periodic event | Records values on a recurring interval | How do CPU load or thread statistics evolve? | `jdk.CPULoad`, `jdk.ThreadCPULoad` |

**Samples are not a census.** Having 1,000 execution samples in a method does not mean the method was called exactly 1,000 times. A brief method may run millions of times while rarely hitting a sample instant; a long-running method may appear in many samples.

**Duration events are not CPU time.** A 200 ms `SocketRead` usually indicates the thread was blocked/waiting on a read operation for that span. It does not mean the CPU ran continuously for 200 ms on that operation.

### 2.2. Why Inspect Events Together?

Consider an endpoint experiencing rising latency:

- `jdk.ExecutionSample` shows JSON processing methods appearing in many samples.
- `jdk.ObjectAllocationSample` shows the serializer allocating many intermediate objects.
- `jdk.GCPhasePause` shows GC pauses rising after allocation bursts.
- `jdk.SocketRead` shows some requests also waiting on a database or external service.

Looking at only one event type can mislead. Reading the shared timeline clarifies whether the primary bottleneck is CPU, allocation/GC, locks, or I/O, and whether they overlap with slow requests.

## 3. JEP 518: JFR Cooperative Sampling in Java 25

**JEP 518 — JFR Cooperative Sampling** improves how HotSpot samples thread stacks. Traditional sampling faces difficulties when reading stacks at arbitrary execution points: stacks may not be in a safe state to walk, risking instability and reduced reliability. Sampling only at safepoints can introduce **safepoint bias** because safepoints are not distributed uniformly across execution time.

Cooperative sampling lets the sampler and the sampled thread collaborate to produce a sample representing the execution location. Its design targets two goals:

- Walk stacks only at points the JVM can safely describe and handle.
- Reduce bias from sampling solely at safepoints so data reflects program execution more faithfully.

This is an internal HotSpot mechanism change. When analyzing applications, you still read familiar JFR events like `jdk.ExecutionSample`; no custom sampler or thread-control code is required.

### 3.1. Cooperative Sampling Does Not Make Profiles Exhaustive

JEP 518 improves how samples are collected, yet sampling remains statistical:

- Does not record every method invocation.
- Does not guarantee every instruction or thread is sampled in every interval.
- Does not replace duration events for I/O, monitors, or parking.
- Does not report exact counts of allocated objects from sample counts alone.
- Still depends on sampling period, recording settings, workload, and collection duration.

Therefore, never conclude "a method absent from the profile must take zero time." It may be brief, infrequently called, inactive during the recording window, or its events/stack traces may be disabled.

### 3.2. JFR and Other Profilers

JFR can run in production with appropriate settings and is widely used for continuous recording or incident diagnostics. Still, every recording carries some CPU, memory, and I/O cost. Instrumenting profilers, async-profiler, or tracing agents can answer different questions, but there is no need to bypass JFR as the initial data source if JFR already records the needed events.

## 4. Key Events to Know in This Lesson

| Group | Representative Events | What to Inspect |
|---|---|---|
| CPU / execution | `jdk.ExecutionSample` | Thread stack at sampling instant |
| CPU load | `jdk.CPULoad`, `jdk.ThreadCPULoad` | Periodic machine/JVM/thread CPU utilization |
| Allocation | `jdk.ObjectAllocationSample` | Object type, stack, and allocation sample weight |
| GC | `jdk.GarbageCollection` | GC cycle, collector/cause, and duration |
| GC pause | `jdk.GCPhasePause` | Application pause phases and pause durations |
| Heap | `jdk.GCHeapSummary` | Heap before/after GC per event |
| Monitor contention | `jdk.JavaMonitorEnter` | Wait time to acquire a synchronized monitor |
| Monitor wait | `jdk.JavaMonitorWait` | Time a thread waited via `Object.wait()` |
| Park | `jdk.ThreadPark` | Parked threads, often tied to LockSupport/AQS |
| Socket I/O | `jdk.SocketRead`, `jdk.SocketWrite` | Duration and metadata of socket reads/writes |
| File I/O | `jdk.FileRead`, `jdk.FileWrite` | Duration and metadata of file reads/writes |
| Virtual threads | `jdk.VirtualThreadStart`, `jdk.VirtualThreadEnd`, `jdk.VirtualThreadPinned` | Lifecycle and pinning occurrences |

Available events and default settings depend on the JDK distribution, runtime, and recording template. List your runtime's events and metadata using `jfr metadata` or inspect event types in JMC.

## 5. Starting a JFR Recording

Two common approaches exist: enabling recording at JVM startup or attaching to a running JVM with `jcmd`.

### 5.1. Recording from Startup

Example recording a two-minute profile:

~~~bash
java -XX:StartFlightRecording:filename=app-startup.jfr,settings=profile,duration=2m -jar app.jar
~~~

Important parameters:

- `filename`: output recording file.
- `settings=profile`: uses the profile template, typically collecting richer data than default.
- `duration=2m`: bounds recording duration.

For long-running services, use `settings=default` for lighter long-term collection and run short profile recordings during deep investigations. Verify your JDK's template configurations instead of assuming all templates are identical.

### 5.2. Attaching to a Running JVM

List Java processes:

~~~bash
jcmd -l
~~~

Start a recording for the target PID:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile duration=2m filename=incident.jfr
~~~

Check active recordings:

~~~bash
jcmd <pid> JFR.check
~~~

Dump data while keeping the recording active:

~~~bash
jcmd <pid> JFR.dump name=incident filename=incident-snapshot.jfr
~~~

Stop a recording by name:

~~~bash
jcmd <pid> JFR.stop name=incident
~~~

`JFR.dump` writes collected data to a file without necessarily stopping the recording. `JFR.stop` terminates the recording. If `JFR.start` specified a `duration`, the JVM stops the recording automatically once that time elapses.

### 5.3. Prerequisites for Successful jcmd Attach

`jcmd` normally must run on the same host as the target JVM and under the same user/effective identity that started the process. In containers, execute in the matching namespace/container and ensure the tool can see the JVM. If attach fails, verify PID, permissions, container boundaries, and matching JDK tooling.

## 6. Summarizing and Filtering JFR Files

Once you have `incident.jfr`, do not start by dumping the whole file to the terminal. Check the summary first:

~~~bash
jfr summary incident.jfr
~~~

This command shows recording duration, event counts per type, and overall metadata. Next, filter the specific groups under investigation:

~~~bash
jfr print --events jdk.ExecutionSample,jdk.ObjectAllocationSample incident.jfr
~~~

Filter GC events:

~~~bash
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.GCHeapSummary incident.jfr
~~~

Filter monitor, park, and I/O events:

~~~bash
jfr print --events jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.ThreadPark,jdk.SocketRead,jdk.SocketWrite,jdk.FileRead,jdk.FileWrite incident.jfr
~~~

You can adjust stack trace depth:

~~~bash
jfr print --stack-depth 20 --events jdk.ExecutionSample incident.jfr
~~~

`jfr print` can export JSON or XML for automated processing:

~~~bash
jfr print --json --events jdk.ExecutionSample incident.jfr
~~~

### 6.1. Using Java Mission Control

JMC is a GUI tool for inspecting `.jfr` files. Useful views include:

- **Method Profiling / Hot Methods:** methods appearing frequently in execution samples.
- **Flame Graph:** visualizes call stacks and where execution concentrates.
- **Memory / Allocations:** object types and allocation stacks.
- **Garbage Collections:** cycle counts, pauses, and heap changes.
- **Threads / Locks:** monitor contention, parking, and thread states.
- **I/O:** socket/file operations and durations.
- **Timeline:** places events on one time axis to see whether they coincide with latency spikes.

JMC displays sample percentages; read them as **shares of captured samples**, not exact wall-clock percentages for every activity type.

## 7. Analyzing Execution Samples: Finding Where the CPU Works

`jdk.ExecutionSample` is the starting point when CPU-bound behavior is suspected. Each event typically includes the thread's stack trace at the sample instant. Group samples by top frame or call tree to see which methods appear most often.

### 7.1. Reading an Execution Profile

Suppose a profile shows:

~~~text
com.example.order.PriceCalculator.calculate
com.example.order.OrderService.buildSummary
com.example.order.OrderController.getSummary
~~~

If `PriceCalculator.calculate` appears in many stack samples, it is a candidate worth inspecting. Check further:

1. Is the method actually on the slow request's execution path?
2. Is it using CPU for computation, parsing/serialization, or iterating over large datasets?
3. Are callers repeating the same calculation redundantly?
4. Are there heavy allocations on the same call path?
5. Do GC or I/O events coincide in time?

Do not optimize a method solely because its name appears frequently. A shared utility method might appear often yet execute very quickly each time. Correlate with throughput, latency, and stack context.

### 7.2. High CPU vs. Low CPU Carry Different Meanings

| Observation | Initial Hypothesis |
|---|---|
| High process CPU, execution samples clustered in one call tree | CPU-bound or repetitive computation |
| Low CPU, slow requests, long `SocketRead` events | Waiting on remote service/database |
| Low CPU, long `JavaMonitorEnter`/`ThreadPark` durations | Lock contention or worker queue wait |
| CPU fluctuates alongside GC pauses | Allocation pressure/GC may be contributing |
| High CPU with samples scattered across many methods | Multiple concurrent compute paths or broad bottleneck |

`jdk.ExecutionSample` primarily captures code sampled while threads are actively executing. Threads blocked on I/O do not run application code during the wait, so inspect duration events to understand wall-clock latency.

### 7.3. Sampling Period and Stability

Increasing sampling frequency can provide finer detail but increases data volume and overhead. Do not pick the smallest period just to feel "most accurate." Start with `settings=profile`, record a sufficiently long window, and change period only when required by the investigation.

## 8. Combining Allocation Samples with GC Events

An application can be CPU-bound due to computation, or spend excessive time allocating objects and triggering frequent GC. JFR connects both sides: **allocation sites** and **GC consequences**.

### 8.1. jdk.ObjectAllocationSample

This event samples allocations to reveal object types and associated stacks. It works well for finding:

- Serializers creating many temporary objects.
- Repeated boxing or collection conversions.
- Excessive string or byte array creation.
- Temporary objects allocated inside hot loops.
- A request path with abnormally high allocation.

Allocation samples do not emit an event for every single object. Certain fields represent estimated allocation weights. Check event weights and semantics in JMC/JFR metadata; **do not count samples and treat them as total objects allocated**.

### 8.2. jdk.GarbageCollection, jdk.GCPhasePause, jdk.GCHeapSummary

These three events answer distinct questions:

- `jdk.GarbageCollection`: a GC cycle, collector/cause, and duration.
- `jdk.GCPhasePause`: duration of GC-related application pause phases.
- `jdk.GCHeapSummary`: heap statistics at recorded GC milestones.

When analyzing, check:

1. How many GC cycles occurred in the recording window?
2. What were the total pause time and longest single pause?
3. Did post-GC heap drop significantly or remain elevated?
4. Which object types and call paths dominate allocation samples?
5. Did request latency spike at the same timestamps as GC pauses?

### 8.3. Reading an Allocation Pressure Scenario

Suppose within one 60-second window:

| Signal | Illustrative Observation |
|---|---|
| Allocation samples | Heavy sampling in `JsonMapper.toTree()` |
| GC events | Minor collections become more frequent as load rises |
| GC pauses | Pause durations increase in the same window |
| Heap summary | Post-GC heap drops sharply then climbs rapidly again |
| Execution samples | Mapper and object conversion appear prominently |

A sound hypothesis is that the serializer produces excessive temporary object churn. Next steps include measuring allocation per request, inspecting data structures, checking copies/boxing, and evaluating streaming parsers. Evidence does not yet justify simply enlarging the heap; a larger heap may delay collections without fixing allocation churn.

### 8.4. Do Not Confuse High Allocation with a Memory Leak

High allocation rates can simply be churn: objects allocated and quickly reclaimed. Memory leaks involve reachable objects retained longer than intended.

- Allocation samples locate **where objects are created**.
- Heap dumps / old object analysis reveal **what retains objects alive**.
- GC/heap summaries show **heap usage before and after collections**.

Do not diagnose a memory leak solely from high allocation rates. Inspect retained heap, dominator trees, or old object samples as appropriate.

## 9. Analyzing GC Along the Timeline

GC is not always the root cause. A GC pause spike may simply be a symptom of rising allocation, unsuitable heap sizing, or a workload shift.

### 9.1. Reading GC Events

Filter:

~~~bash
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.GCHeapSummary incident.jfr
~~~

Fields to inspect depending on event/collector:

- Start timestamp and duration.
- GC ID and type/cause.
- Pause times.
- Heap used before and after GC.
- GC phases with significant duration.
- Spacing between cycles.

### 9.2. Correlating GC with Request Latency

If you have per-second latency metrics or trace spans, align timestamps with JFR:

- Slow requests matching stop-the-world pauses: GC may directly contribute to latency.
- Slow requests with no GC pause alongside long `SocketRead`: prioritize investigating remote dependencies.
- Frequent GCs with brief pauses: may affect throughput/CPU, yet may not drive P99 latency.
- Post-GC heap steadily high: inspect retained heap, unbounded caches, or reference-holding graphs.

**Do not call `System.gc()` to force observable GC events** in production benchmarks. It alters system behavior and misrepresents natural workloads.

## 10. Analyzing Locks and Thread Waiting

A service can show low CPU yet high latency when threads wait on a shared resource. JFR offers events to differentiate wait causes.

### 10.1. jdk.JavaMonitorEnter

This event tracks threads waiting to enter an intrinsic monitor, typically from `synchronized` blocks. Inspect:

- Wait duration.
- Blocked thread.
- Associated monitor/class if present.
- Stack trace at contention.

If many request threads contend on one monitor, an overly long critical section or coarse lock can cap throughput.

### 10.2. jdk.JavaMonitorWait

This event reflects threads waiting via `Object.wait()`. This is wait/notify coordination, distinct from monitor acquisition contention in `JavaMonitorEnter`.

### 10.3. jdk.ThreadPark

This event is helpful for synchronization built on `LockSupport.park`, including much of `java.util.concurrent`, locks/conditions, and executors. A parked thread may simply be idle waiting for work or synchronization; not every park indicates a bug.

| Event | Question |
|---|---|
| `jdk.JavaMonitorEnter` | How long did a thread wait to acquire a synchronized monitor? |
| `jdk.JavaMonitorWait` | How long was a thread in a wait state? |
| `jdk.ThreadPark` | In which synchronization primitive or queue was the thread parked? |
| `jdk.ThreadSleep` | How long did a thread sleep explicitly? |

### 10.4. Lock Contention Scenario

Suppose `jdk.JavaMonitorEnter` logs many long-duration events with stacks passing through `CacheRegistry.lookup()`. Investigate:

1. Does the monitor guard a global map?
2. Does the critical section call a database or HTTP endpoint inside the lock?
3. Can the synchronized block be narrowed or replaced with a concurrent data structure?
4. Can sharing be reduced or locks partitioned/striped?
5. Is contention confined to a few threads or the entire worker pool?

Do not swap `synchronized` for `ReentrantLock` merely to use a different API. If the logic still locks the same resource for the same duration, contention may remain unchanged.

### 10.5. Virtual Threads

With virtual threads, also inspect:

- `jdk.VirtualThreadStart` and `jdk.VirtualThreadEnd` for lifecycle behavior.
- `jdk.VirtualThreadPinned` when carrier-thread pinning is suspected.
- `jdk.ThreadPark` and monitor events to observe waiting/synchronization.

Do not treat high `ThreadPark` counts as immediate failures. Virtual threads routinely park while waiting on I/O or synchronization; check durations, stacks, and throughput impact. When pinning occurs, identify the pinning code or native interaction based on your current JDK version and runtime behavior.

## 11. Analyzing I/O: Sockets and Files

When threads spend substantial time waiting on data, execution samples may not capture that wall-clock time. Use duration events:

- `jdk.SocketRead`
- `jdk.SocketWrite`
- `jdk.FileRead`
- `jdk.FileWrite`

These events help examine wait times, byte counts, and I/O operation details.

### 11.1. Socket Read/Write

Questions to ask:

- How long did threads wait for responses from remote hosts?
- Does a specific host/port dominate wait time?
- Are bytes read/written unusually large?
- Do certain requests wait much longer on reads than others?
- Is waiting concentrated on a database, internal service, or external API?

You cannot conclude a database is slow from `SocketRead` alone: identify the remote endpoint and corresponding stack/call path. If event fields lack detail, correlate with application logs, database metrics, and distributed tracing.

### 11.2. File Read/Write

File I/O events help detect:

- Reading/writing configuration or template files on request paths.
- Synchronous logging or file exports.
- Slow underlying storage.
- Reading huge files or repeatedly reading the same file.
- Threads blocked on filesystem operations during request handling.

### 11.3. Default Thresholds and Capturing More Events

The Oracle JDK 25 troubleshooting guide notes that file/socket I/O events typically record only operations exceeding a default duration threshold (20 ms in documented configurations). Lowering the threshold reveals shorter operations at the expense of more events, larger recordings, and higher overhead.

You can set custom thresholds when starting a recording:

~~~bash
jcmd <pid> JFR.start name=io-investigation settings=profile duration=2m filename=io.jfr jdk.SocketRead#threshold=10ms jdk.SocketWrite#threshold=10ms jdk.FileRead#threshold=10ms jdk.FileWrite#threshold=10ms
~~~

This is a targeted investigative setting. Do not lower thresholds across all events for all production recordings. Start with default profiles, verify whether events are filtered out by thresholds, and tune only the relevant group.

## 12. Correlating Execution Samples with GC, Allocation, Locks, and I/O

This is the core skill: **do not read JFR tabs as isolated reports**. Select one time window and join events by timestamp, duration, thread, and stack trace.

~~~mermaid
flowchart TD
    A["Symptom: latency / throughput / CPU"] --> B["Select recording window"]
    B --> C["ExecutionSample<br/>Which code are threads running?"]
    B --> D["Allocation + GC<br/>What objects? When do GC pauses occur?"]
    B --> E["Monitor + Park<br/>Which locks/queues are threads waiting on?"]
    B --> F["Socket + File I/O<br/>Which resources are threads waiting on?"]
    C --> G["Align events on the same timeline"]
    D --> G
    E --> G
    F --> G
    G --> H["Correlate metrics/traces and form hypothesis"]
    H --> I["Apply a controlled change"]
    I --> J["Re-record and compare"]
~~~

### 12.1. Diagnostic Matrix

| Combined Signals | Hypothesis | Next Check |
|---|---|---|
| High CPU load + ExecutionSample clustered in one call tree | CPU-bound | Review algorithms, loops, parsing/serialization |
| Clustered allocation samples + frequent GC + rising pauses | Allocation pressure | Look for object churn, copies, boxing, collections |
| Long JavaMonitorEnter durations + low CPU | Monitor contention | Inspect critical sections and lock scope |
| Long ThreadPark durations + worker queue backlog | Threads waiting on queue/lock | Check executor, pool size, downstream saturation |
| Long SocketRead + low CPU | Slow remote dependency | Correlate DB/API metrics and timeouts |
| Long SocketWrite | Remote peer/network backpressure | Inspect network, client buffers, server receive rate |
| Long FileRead/FileWrite | Filesystem/storage bottleneck | Check paths, sizes, storage latency |
| GC pauses aligning with P99 spikes | GC contributes to tail latency | Inspect pauses, allocations, heap before/after |
| High CPU and long SocketRead in separate intervals | Multiple bottlenecks over time | Split timeline rather than merging into one cause |

### 12.2. Example Investigating a Slow Endpoint

An endpoint `GET /orders/summary` sees P99 latency rise from 150 ms to 900 ms. In one recording window:

- CPU load is modest.
- `jdk.ExecutionSample` shows no dominant CPU-bound method.
- `jdk.SocketRead` to the database lasts 500–700 ms on request-handling threads.
- `jdk.JavaMonitorEnter` durations are brief with no major contention.
- GC pauses are small and do not align with slow requests.

The primary hypothesis is database/network wait time, not JVM CPU or GC. Next steps are inspecting query plans, pool saturation, network latency, DB wait events, and timeouts. Increasing heap or tuning Java loops will unlikely fix the root cause.

### 12.3. Example Where Allocation/GC Drives Latency

Another endpoint exhibits high CPU load, `ObjectAllocationSample` clusters in `OrderMapper.toDto()`, GC events fire frequently, and P99 spikes align with `GCPhasePause`. Here, an allocation churn hypothesis is well-supported.

Check whether the mapper copies lists/strings repeatedly, converts across multiple intermediate DTOs, or re-serializes identical data. Change one factor at a time, then re-record under the same workload to verify allocation rate and GC pauses decrease.

## 13. Configuring Recordings by Goal

Never enable every event with a zero threshold unconditionally. Select templates and event settings to fit the question.

| Goal | Suggested Recording | Focus Events |
|---|---|---|
| Long-term baseline monitoring | `default` | JVM health and low-overhead default events |
| Short-term CPU investigation | `profile` | `jdk.ExecutionSample`, CPU load |
| Allocation/GC | `profile` + check allocation/GC events | `jdk.ObjectAllocationSample`, `jdk.GarbageCollection`, `jdk.GCPhasePause` |
| Lock contention | `profile` + monitor/park settings | `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait`, `jdk.ThreadPark` |
| Slow I/O | `profile` + targeted thresholds | `jdk.SocketRead/Write`, `jdk.FileRead/Write` |
| Multi-area investigation | Short, planned recording | Execution, allocation, GC, locks, I/O |

### 13.1. Event Settings

JFR lets you enable/disable events and configure `period`, `threshold`, and stack traces. Use `jfr configure` to create a custom `.jfc`, or configure directly via `jcmd JFR.start`.

In the Java JFR API, a settings map might contain:

~~~java
Map<String, String> settings = new HashMap<>();
settings.put("jdk.ExecutionSample#period", "10 ms");
settings.put("jdk.SocketRead#threshold", "10 ms");
recording.setSettings(settings);
~~~

Events and settings must be supported by the runtime. Inspect setting descriptors via the JFR API or `jfr metadata`; do not hardcode event names without checking the target JDK.

### 13.2. Shorter Sampling Periods Are Not Always Better

Higher frequencies capture more samples yet also:

- Increase sampler and event-recording overhead.
- Inflate file sizes.
- Complicate analysis with excessive data.
- Increase perturbation on the measured workload.

Choose `period` based on method duration and recording length. If a method executes in microseconds, raising sampling frequency still does not guarantee catching every call.

## 14. JFR in Production Applications: Overhead, Data, and Permissions

JFR is built for low-overhead JVM observability with proper settings, yet **no recording is free**. Cost depends on event counts, stack traces, thresholds, periods, duration, and workload.

### 14.1. Reducing Overhead

- Start with the `default` template for long-term recordings.
- Use `profile` only for short investigation windows.
- Enable extra events only for specific questions.
- Avoid lowering all thresholds to minimum values.
- Bound duration, file size, and storage location.
- Measure overhead in staging/canary before applying heavy settings in production.

### 14.2. Protecting Recording Files

JFR recordings can contain sensitive data or reveal system architecture, such as:

- Class/method/package names and stack traces.
- Hostnames, remote addresses, file paths.
- System properties, environment details, or command-line arguments depending on events/settings.
- Custom event fields emitted by the application.
- Operational details regarding traffic timing and frequency.

Never write passwords, tokens, session cookies, raw request bodies, or secrets into custom JFR events. Treat `.jfr` files as sensitive internal operational data: restrict read permissions, enforce retention limits, secure transfer channels, and scrub before external sharing.

### 14.3. Avoid High-Cardinality Custom Events

When adding custom events to tie business operations into JFR, use fields with diagnostic value like operation type, outcome, or bounded categories. Avoid logging individual user IDs, emails, tokens, or request payloads; very high-cardinality data is both harder to analyze and poses privacy risks.

## 15. Automating Analysis with the JFR API

Beyond JMC and the CLI, Java SE provides `jdk.jfr.consumer` to read recordings programmatically. The following example counts top-frame methods in `jdk.ExecutionSample`.

~~~java
// File: ExecutionSampleSummary.java
import java.io.IOException;
import java.nio.file.Path;
import java.util.Map;
import java.util.stream.Collectors;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class ExecutionSampleSummary {

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            System.err.println("Usage: ExecutionSampleSummary file.jfr");
            return;
        }

        Map<String, Long> counts;

        try (RecordingFile file =
                     new RecordingFile(Path.of(args[0]))) {

            counts = file.readAllEvents().stream()
                    .filter(event -> event.getEventType()
                            .getName().equals("jdk.ExecutionSample"))
                    .map(RecordedEvent::getStackTrace)
                    .filter(stack -> stack != null
                            && !stack.getFrames().isEmpty())
                    .map(stack -> stack.getFrames().getFirst())
                    .filter(frame -> frame.isJavaFrame())
                    .map(frame -> frame.getMethod())
                    .collect(Collectors.groupingBy(
                            method -> method.getType().getName()
                                    + "." + method.getName(),
                            Collectors.counting()));
        }

        counts.entrySet().stream()
                .sorted(Map.Entry.<String, Long>comparingByValue()
                        .reversed())
                .limit(20)
                .forEach(entry -> System.out.println(
                        entry.getValue() + " " + entry.getKey()));
    }
}
~~~

**Note on the example:** this counts samples by top frame, not invocation counts or absolute CPU time. It uses `readAllEvents()`, making it suitable for small/medium recordings; for large files, read sequentially with `RecordingFile.readEvent()` to reduce memory footprint. In JDK 25, `List.getFirst()` is available; for older source releases, use `get(0)` with an emptiness check.

Compile with the JFR module:

~~~bash
javac --release 25 --add-modules jdk.jfr ExecutionSampleSummary.java
java --add-modules jdk.jfr ExecutionSampleSummary incident.jfr
~~~

### 15.1. Do Not Add Different Sample Types into One Time Metric

A sample histogram helps rank methods within a recording. However, estimating CPU time requires understanding sampling period, thread states, event semantics, and how tools construct flame graphs. Never sum duration events, allocation weights, and execution sample counts into a single number.

## 16. Troubleshooting When Data Looks Unexpected

| Symptom | Possible Cause | Resolution |
|---|---|---|
| No `jdk.ExecutionSample` visible | Recording template disabled event or no threads ran Java code | Check settings and recording window |
| Samples cluster on a method yet CPU is low | Method called often without bottlenecking overall process CPU | Cross-check CPU load, sample weight/period, and latency |
| No allocation events visible | Event not enabled or differing template/provider | Inspect `jfr metadata` and JMC event settings |
| Few allocation samples yet heap grows | Samples are not a census; long-lived retained objects may dominate | Check GC/heap and run heap analysis if needed |
| GC pauses do not match latency | GC may not drive P99 latency | Inspect socket/lock events and request traces |
| No monitor contention visible | Locks use AQS/park instead of intrinsic monitors, or threshold too high | Inspect `jdk.ThreadPark` and settings |
| Many `ThreadPark` events | Threads waiting on queues/conditions may be normal | Read durations, stacks, and queue backlogs |
| Short socket/file events missing | Duration fell below threshold | Lower threshold specifically for relevant events |
| JFR file too large | Long recording, many events/stack traces, or low threshold | Choose proper template, cap duration/size |
| `jcmd` cannot attach | Wrong PID, user, container boundary, or another JVM | Run on matching host/container and identity |
| JFR dropped events | Buffer overflow or recorder overloaded | Check `jdk.DataLoss`, cut event volume/stack depth |
| Flame graph misses a method | Method too brief, few samples, or stack trace disabled | Extend recording duration and verify workload |
| Event thread mismatches log thread name | Thread pool reuse, virtual threads, or differing naming | Correlate timestamps, thread IDs/names, and request traces |
| Recording holds sensitive data | Events/custom payloads recorded too much detail | Scrub, lock down permissions, trim fields |

### 16.1. Checking for Data Loss

If a recording contains `jdk.DataLoss` events, check how much data was lost and during which intervals. Recordings with data loss can make sampling/event counts unreliable. Never ignore this warning when comparing two recordings.

### 16.2. Inspect Event Metadata Before Automating

Event lists and fields can change across JDK releases. Run:

~~~bash
jfr metadata incident.jfr
jfr summary incident.jfr
~~~

to verify the actual recording. Analysis scripts should tolerate missing events or fields instead of assuming identical configurations across every JVM.

## 17. Repeatable Performance Investigation Workflow

A practical workflow:

1. **Record symptoms:** which endpoint is slow, when it happens, which latency percentiles spike, and what CPU/GC/DB metrics show.
2. **Choose a recording window:** start before or during symptoms and stop after capturing sufficient evidence.
3. **Select the right profile:** `default` for long-term baseline; `profile` for short investigations; add events/thresholds for specific questions.
4. **Check summary and data loss:** confirm the file covers expected duration, event types, and data integrity.
5. **Read execution samples:** find notable CPU call trees.
6. **Read allocation/GC:** determine whether object churn and pauses coincide with latency.
7. **Read locks/parks:** find threads waiting on monitors, conditions, or queues.
8. **Read socket/file I/O:** measure wait times on remote calls or filesystems.
9. **Correlate metrics/traces/logs:** align by timestamp and request/operation context.
10. **Formulate a concrete hypothesis:** state supporting evidence, limits, and validation plan.
11. **Change one factor:** avoid altering multiple settings at once.
12. **Re-record under identical workload:** compare latency, throughput, CPU, allocation, GC, and wait times.

~~~mermaid
flowchart TD
    A["Symptoms identified"] --> B["Capture controlled JFR"]
    B --> C["Check recording + data loss"]
    C --> D["CPU samples"]
    C --> E["Allocation + GC"]
    C --> F["Locks + parks"]
    C --> G["Socket + file I/O"]
    D --> H["Align timeline with metrics/traces"]
    E --> H
    F --> H
    G --> H
    H --> I["Evidence-backed hypothesis"]
    I --> J["Change one variable"]
    J --> K["Re-record and re-benchmark"]
~~~

## 18. Practice Exercises

**Exercise 1 — Create a recording:** run a Java or Spring Boot application for a few minutes with `settings=profile`. Use `jfr summary` to list event types and duration.

**Exercise 2 — Execution samples:** create a CPU-bound workload. Use JMC or `jfr print --events jdk.ExecutionSample` to locate the method with the most samples. Explain why sample count is not call count.

**Exercise 3 — Allocation pressure:** build a workload generating many temporary objects in a loop. Inspect `jdk.ObjectAllocationSample`, GC events, and heap summaries. Propose one change to reduce allocation churn.

**Exercise 4 — GC correlation:** capture a recording while ramping load. Align `jdk.GCPhasePause` with latency metrics. Identify which pauses coincide with slow requests and which have no visible impact.

**Exercise 5 — Monitor contention:** create a critical section accessed by multiple threads. Use `jdk.JavaMonitorEnter` to inspect stacks and wait durations. Shorten the critical section and re-record.

**Exercise 6 — Park/queue:** build a worker pool with a queue or lock. Use `jdk.ThreadPark` to distinguish threads waiting for work from threads executing on CPU.

**Exercise 7 — Socket I/O:** call a test server with controlled latency. Capture `jdk.SocketRead`/`jdk.SocketWrite`, adjust thresholds, and compare event counts and file sizes.

**Exercise 8 — File I/O:** read a large file or write files synchronously on a request path. Locate `jdk.FileRead`/`jdk.FileWrite` and propose ways to cut wait times.

**Exercise 9 — Multi-signal correlation:** build a workload exhibiting allocation, lock contention, and socket delays in separate phases. Identify which event group pinpoints each phase's bottleneck.

**Exercise 10 — JFR API:** write a program reading `jdk.ExecutionSample` via `jdk.jfr.consumer`, printing the top 10 top-frame methods and explicitly labeling them as sample counts.

**Exercise 11 — Production recording:** design a baseline JFR setup and a short incident profile recording. Specify how to bound duration, file size, access permissions, and data scrubbing.

**Exercise 12 — Evaluate JEP 518:** explain how cooperative sampling addresses stack-walking safety and safepoint bias, while noting remaining limitations of sampling.

## 19. Completion Checklist

- [ ] Understand JFR records events along a timeline with timestamps, durations, payloads, threads, and stack traces.
- [ ] Distinguish execution samples, allocation samples, duration events, and periodic events.
- [ ] Explain JEP 518 Cooperative Sampling's role in JDK 25.
- [ ] Never treat `jdk.ExecutionSample` counts as exact method call counts or CPU time.
- [ ] Use `jdk.ExecutionSample` to find call trees to inspect.
- [ ] Use `jdk.ObjectAllocationSample` to find allocation hot paths.
- [ ] Read `jdk.GarbageCollection`, `jdk.GCPhasePause`, and `jdk.GCHeapSummary`.
- [ ] Distinguish `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait`, and `jdk.ThreadPark`.
- [ ] Use `jdk.SocketRead/Write` and `jdk.FileRead/Write` to analyze I/O durations.
- [ ] Correlate events by timestamp, duration, thread, and stack trace.
- [ ] Know how to start/check/dump/stop recordings with `jcmd`.
- [ ] Know how to use `jfr summary`, `jfr print`, `jfr metadata`, and JMC.
- [ ] Understand how event thresholds and sampling periods impact data volume and overhead.
- [ ] Check `jdk.DataLoss` before drawing conclusions.
- [ ] Protect `.jfr` files and never write secrets into custom events.
- [ ] Re-measure after changes under identical workloads and conditions.
- [ ] Never treat JFR as a distributed tracing system or census profiler.

## Official References

- [JEP 518 — JFR Cooperative Sampling](https://openjdk.org/jeps/518): design of cooperative sampling, safe stack walking, and reducing safepoint bias.
- [Java SE 25 — JFR package](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html): events, settings, periods, thresholds, and configuring Flight Recorder.
- [Java SE 25 — JFR consumer package](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/package-summary.html): reading recording events via the Java API.
- [Oracle JDK 25 — jcmd command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `JFR.start`, `JFR.check`, `JFR.dump`, `JFR.stop`, and event settings.
- [Oracle JDK 25 — jfr command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): `summary`, `print`, `metadata`, filters, and output formats.
- [Oracle JDK 25 — Troubleshoot Performance Issues Using JFR](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html): combining execution, GC, lock, and I/O events to find bottlenecks.
- [JDK Mission Control](https://www.oracle.com/java/technologies/jdk-mission-control.html): analyzing recordings, timelines, and flame graphs.
- [JEP 509 — JFR CPU-Time Profiling](https://openjdk.org/jeps/509): additional context on CPU-time profiling in JDK 25.

## Conclusion

**JFR is most effective when execution samples are analyzed alongside events describing wait times and JVM activity.** `jdk.ExecutionSample` reveals running code; `jdk.ObjectAllocationSample` pinpoints allocation hot paths; GC events show pauses and heap behavior; monitor/park events reveal threads waiting on synchronization; socket/file events measure I/O wait times.

In Java 25, JEP 518 strengthens the sampling foundation with cooperative sampling, yet samples remain statistical data. Capture targeted recordings, check for data loss, align events on a shared timeline, correlate with metrics/traces, and re-benchmark after changes. By clearly separating **CPU execution, allocation/GC, lock waiting, and I/O waiting**, you can locate bottlenecks with evidence instead of guessing from a single metric.
