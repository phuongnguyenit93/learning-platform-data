# JFR for Correlating GC, Allocation, and Application Latency (Java 15+)

## 1. Lesson Objectives

**Java Flight Recorder (JFR)** is the built-in performance event recording system in JDK/HotSpot. Instead of looking only at a single "long GC pause" metric, JFR puts multiple events onto the **same timeline** to investigate:

- **GC:** when a GC starts, when the application pauses at `jdk.GCPhasePause`, and which cycles run long.
- **Allocation:** which threads/stacks create memory allocation pressure; sample detail and granularity depend on the event and JDK version.
- **Application latency:** which requests, jobs, or transactions take a long time; these can be recorded using **custom JFR events** with start/end times, route, and non-sensitive request IDs.
- **Other causes:** CPU, safepoints, locks, thread parking, I/O, thread scheduling; never assume "slow request = GC".

The focus is **correlation**, without equating it to **causation**. If a request and a GC pause overlap, the pause **may** have contributed to the latency. However, you must check how long the pause was, whether the request was blocked by GC, and competing causes such as database, network, queues, or locks.

### Investigation Example

A service has an SLO of **p99 request latency < 50 ms**, yet at one point p99 jumps to 200 ms. The recording shows:

~~~text
12:00:00.100   request /checkout starts
12:00:00.105   allocation burst on application threads
12:00:00.110   GC pause starts
12:00:00.118   GC pause ends                 (8 ms)
12:00:00.300   request /checkout ends        (200 ms)
~~~

This example shows the request **overlapped** an 8 ms GC pause, but leaves the remaining 192 ms unexplained. Using JFR solely to say "the 200 ms slow request was caused by GC" **draws a conclusion beyond the data**.

This lesson guides you through recording, inspecting, and analyzing event types, building a Java example compilable with **`--release 15`**, and distinguishing current capabilities from differences across JDK generations.

## 2. What Is JFR, and Which Tool Does What?

JFR writes data to a **`.jfr` recording**, containing JVM events and application **custom events**. Each event type has metadata and fields such as `startTime`, `duration`, `eventThread`, GC ID, allocated class, or route.

| Component | Function | When to use |
| --- | --- | --- |
| **JFR runtime** (`jdk.jfr` module) | Collects enabled events and produces recordings. | Runs inside the application's JVM. |
| **`-XX:StartFlightRecording`** | Starts a recording when the JVM launches. | Starting a service with explicit recording config. |
| **`jcmd ... JFR.start/JFR.dump`** | Controls recordings on a running JVM, when attach is permitted. | Diagnosing an existing live process. |
| **`jfr summary`** | Lists event types, counts, and sizes in a file. | Verifying what data was actually recorded. |
| **`jfr print`** | Prints event details by event type name. | Inspecting timestamps, durations, and specific fields. |
| **`jdk.jfr.consumer.RecordingFile`** | Reads/analyzes events programmatically in Java. | Building custom analysis tools/sanity checks. |
| **JDK Mission Control (JMC)** | GUI for timelines, GC, allocations, hot methods, and threads. | Visual investigation and finding correlation patterns. |

JFR has been supported since before Java 15 and **remains a current tool**. Do not use obsolete commercial flags such as `-XX:+UnlockCommercialFeatures` from outdated JDK 8 guides. JMC is a **separate analysis application**, not a standard Java class bundled in every JDK.

### 2.1. `default.jfc` and `profile.jfc`

JFR provides configuration profiles:

- **`default`**: aimed at continuous collection with low overhead.
- **`profile`**: captures more data, useful for root-cause investigation but can increase overhead.

Do not assume every event type is enabled in every profile/JDK. **Your first step after recording must be `jfr summary`** to check whether the recording actually contains GC pause, allocation, and custom request events.

**Overhead must be measured:** JFR is relatively lightweight when used properly, yet high event volume, stack traces, detailed allocation events, or profile-mode recording can alter the very latency you want to observe. Evaluate overhead under the actual workload rather than assuming it is zero.

## 3. Three Core Event Groups for Investigation

### 3.1. `jdk.GCPhasePause`: Measuring Application Pause Time

This is the key event type for answering **"How long did GC pause the application?"**.

An event typically carries:

- `startTime`: start timestamp of the pause phase.
- `duration`: length of the pause phase.
- `gcId`: ID linking events within the same collection.
- `name`: phase label, depending on collector/runtime.

To print:

~~~bash
jfr print --events jdk.GCPhasePause run.jfr
~~~

**Do not use `jdk.GarbageCollection.getDuration()` as pause time.** A G1, ZGC, or Shenandoah cycle can perform most of its work **concurrently**, meaning the application continues running during that period. Use `GCPhasePause` events or the corresponding pause events to compute p50/p95/p99/max histograms.

There can be multiple phase pauses within one GC cycle. To sum pause time per GC, group by `gcId` and sum **only the appropriate pause intervals**, avoiding adding concurrent durations or double-counting hierarchical phase events.

### 3.2. Allocation: Where Objects Are Allocated, Not Which Objects Remain Live

Allocation is the creation of new objects. A high allocation rate can increase GC pressure, but **bytes allocated does not equal live heap**, and finding heavy allocation sites does not by itself prove a memory leak.

Key event changes across JDK releases:

| Event | Java scope | Characteristics |
| --- | --- | --- |
| `jdk.ObjectAllocationSample` | **JDK 16+** | Object allocation sample with `objectClass`, stack trace/thread depending on settings, and **`weight`** estimating allocation pressure. Designed for lower-overhead allocation profiling than the two detailed TLAB events. |
| `jdk.ObjectAllocationInNewTLAB` | **Available in Java 15** and corresponding JDKs | Records allocations that trigger a new TLAB; requires understanding sampling/event semantics. Can generate high volume and overhead. |
| `jdk.ObjectAllocationOutsideTLAB` | **Available in Java 15** and corresponding JDKs | Records allocations outside TLABs; used as a complement under an appropriate profile. |
| `jdk.ThreadAllocationStatistics` | Available in JFR on corresponding JDKs | Reports cumulative allocation totals per thread at sample points, useful for orientation. Does not replace object-level stack samples. |

**Special version note:** Java 15 **does not have** `jdk.ObjectAllocationSample`; this event was introduced in **JDK 16**, which enabled it in `default`/`profile` with rate limiting. Therefore, a Java 15 lesson must not instruct "always use `jdk.ObjectAllocationSample`" while ignoring version differences.

On JDK 16+:

~~~bash
jfr print --events jdk.ObjectAllocationSample run.jfr
~~~

On JDK 15, inspect `jdk.ObjectAllocationInNewTLAB` and `jdk.ObjectAllocationOutsideTLAB` if enabled in the recording configuration.

**Do not count events to obtain actual object counts.** For `jdk.ObjectAllocationSample`, events are **samples**, not one event per allocated object. Analyzing allocations by class/stack should account for `weight` and sample rate; small sample counts carry high uncertainty. Comparing two recordings requires consistent settings and environments.

### 3.3. Custom Application Events: Observing Request Latency

JFR does not automatically know "when an application HTTP request starts/ends" according to your business semantics. You can define an event:

~~~java
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Label;
import jdk.jfr.Category;

@Name("lesson.Request")
@Label("Application request")
@Category({"Lesson", "Application"})
class RequestEvent extends Event {
    @Label("Route")
    public String route;

    @Label("Request id")
    public int requestId;
}
~~~

A request is measured by:

~~~java
RequestEvent event = new RequestEvent();
event.route = "/api/items";
event.requestId = 42;
event.begin();
try {
    // Execute request.
} finally {
    event.commit(); // Records duration from begin to commit.
}
~~~

The two snippets above are **illustrative**; the complete Java program in Section 7 includes all imports and fields. Use `finally` so the event is recorded even when work throws an error; in production, consider adding a `success/error` status (do not log sensitive raw payloads).

**Important:** a JFR `Event` measures **the duration of the operation at the exact boundary where you place begin/commit**. If a request goes through a queue or asynchronous processing, an event wrapping only a local method may **exclude queue wait time** or the full lifecycle. Define start/end points aligned with the user's SLO.

## 4. Correlating on a Timeline: Responsible Interpretation

Once you have all three event groups, place them on the **same recording timeline**:

~~~text
Time ---+--------------------+-------------------+---->
Request A  [--------------------------------]
GC pause             [====]
Allocation             ^ ^ ^ ^ ^ ^ ^ 
DB call                     [----------------]
Request B                         [----]
~~~

Where:

- `[====]` indicates a GC pause.
- `^` indicates allocation samples, not every allocation.
- Request durations span the interval wrapped by the custom event.
- DB calls must be captured via tracing or an appropriate JFR event if you want to inspect them directly.

### 4.1. Computing Overlap of Two Intervals

Let a request span `[reqStart, reqEnd]` and a GC pause span `[pauseStart, pauseEnd]`. The two intervals **overlap** when:

~~~text
reqEnd > pauseStart  AND  pauseEnd > reqStart
~~~

This is the **temporal overlap** condition. It helps build a list of requests to investigate, yet does not prove most of the request latency was caused by GC.

If a GC pause lasts only 2 ms, a 200 ms request can overlap that pause by 2 ms. To estimate impact, compute the **overlap duration** and inspect other activity; even then, actual impact on the request depends on thread state and scheduling, and does not necessarily equal the exact overlap length.

### 4.2. Use a Common Clock and Understand Timestamps

Within a single recording, `RecordedEvent.getStartTime()`, `getEndTime()`, and `getDuration()` are appropriate for aligning events.

When correlating data across **multiple JVMs/servers** or with external dashboards:

- Identify timezone/timestamp formats.
- Check clock synchronization and clock skew.
- Use stable trace/span IDs or request IDs across components.
- Do not assert exact simultaneity if clocks differ by tens of milliseconds.

JFR events do not automatically carry distributed trace IDs from every framework. You must connect telemetry data, custom fields, or context propagation according to your application design.

### 4.3. Correlating with Allocation Stacks and Threads

A sound investigation workflow:

1. Select a window where request p99 spikes abnormally.
2. Find custom `lesson.Request` events in that window and inspect route, ID, and duration.
3. Filter `jdk.GCPhasePause` in the same interval; analyze count, total pause time, and max pause.
4. Filter allocation samples just before/during the spike; group by `objectClass`, stack trace, and thread when available.
5. Identify hot allocation paths: JSON parsing, buffer copying, temporary collections, serialization...
6. Cross-check CPU, contention, I/O, and database spans.
7. Formulate a testable hypothesis, such as reducing allocations in parsing, adjusting heap, or comparing collectors.
8. Re-measure under the same workload and check whether the end-to-end SLO improves.

**Do not treat "a stack with many samples" as conclusive proof of a memory leak.** Allocation hotspots often create short-lived objects; a memory leak is unjustified growth in **retained heap/liveness**, which requires different data and investigation.

## 5. Capturing JFR from a Running Java Process

### 5.1. At JVM Startup

Example:

~~~bash
java -Xms512m -Xmx512m -XX:+UseG1GC \
  -XX:StartFlightRecording=filename=service.jfr,settings=profile,dumponexit=true \
  -jar service.jar
~~~

This is an **illustrative** command requiring an actual `service.jar` application. `\` is Bash line continuation; PowerShell uses different syntax, or write on one line.

- `settings=profile` captures more detail than `default`.
- `filename` specifies the file written on dump/stop.
- `dumponexit=true` writes the recording when the JVM terminates cleanly via supported paths.
- `-Xms/-Xmx` are example heap sizes, not a recommendation to set them equal for every application.

A long-lived service does not need to exit before analysis. You can capture snapshots/dumps while running using `jcmd` (when attach is permitted), saving files of appropriate duration.

### 5.2. Attaching a Recording to an Existing Process

Find the PID using an appropriate tool in your environment, then run:

~~~bash
jcmd 12345 JFR.start name=latency settings=profile duration=60s filename=latency.jfr
~~~

Here `12345` is an **example PID**; replace it with your JVM's PID. `duration=60s` is a demo duration, not necessarily long enough for rare events. To dump before/mid-recording:

~~~bash
jcmd 12345 JFR.dump name=latency filename=latency-snapshot.jfr
~~~

Prerequisites: `jcmd` must have permission to attach to the process, the JDK/JVM must support JFR, and the filesystem must have sufficient space. In containers or hardened servers, attach may be restricted; do not bypass security controls.

### 5.3. Confirming Events Actually Exist

~~~bash
jfr summary latency.jfr
jfr print --events jdk.GCPhasePause latency.jfr
jfr print --events jdk.ObjectAllocationSample latency.jfr
~~~

On JDK 15, **substitute the enabled allocation events**: `jdk.ObjectAllocationInNewTLAB` / `jdk.ObjectAllocationOutsideTLAB`. If `summary` reports 0 events, do not conclude there is no issue: events might not be enabled, duration might be too short, no GC occurred, sampling/thresholds filtered them out, or the recording missed the incident window.

### 5.4. Are Custom Events Recorded Automatically?

JFR must enable the **exact event name** and not filter it out by threshold. For a request event:

- `event.begin()` starts duration measurement.
- `event.commit()` finishes and records if the event is enabled and meets conditions.
- `@Threshold("20 ms")` causes events faster than the threshold to be omitted.
- `recording.enable(MyEvent.class).withThreshold(Duration.ZERO)` requests recording even short events in a test recording.
- `Event.shouldCommit()` helps avoid computing expensive fields when the event will not be saved.

**In production, do not record a custom event for every request at very high QPS without accounting for overhead and volume.** Use sampling, thresholds that record only slow requests, or trimmed fields as needed.

## 6. Version-Dependent Allocation Events: Writing Resilient Code

In Java 15, `jdk.ObjectAllocationSample` **had not yet been introduced**. If your application must compile/run on both Java 15 **and** newer JDKs, check available event types instead of hardcoding a JDK 16+ event name.

Example:

~~~java
boolean hasObjectAllocationSample =
    FlightRecorder.getFlightRecorder().getEventTypes().stream()
        .anyMatch(type ->
                type.getName().equals("jdk.ObjectAllocationSample"));

if (hasObjectAllocationSample) {
    recording.enable("jdk.ObjectAllocationSample");
} else {
    recording.enable("jdk.ObjectAllocationInNewTLAB");
    recording.enable("jdk.ObjectAllocationOutsideTLAB");
}
~~~

This snippet is **in a context with `recording` and JFR imports**; the complete program in the next section includes everything.

Do not enable the two legacy TLAB events in production profiles just to "get more data", as the overhead can be high. JDK 16 added `jdk.ObjectAllocationSample` to default/profile configurations for low-overhead allocation profiling. Conversely, **detailed TLAB events** are suited for short-term targeted investigations when that specific data is needed.

### 6.1. Sample Weight Is Not an Exact Object Byte Count

`jdk.ObjectAllocationSample` typically includes `weight`, a **sample weight** used to estimate allocation pressure distribution across many samples. Do not:

- Interpret "60 events" as only 60 objects created.
- Treat per-class event counts as exact allocated bytes.
- Use a 1-second sample to rank p99 or diagnose a memory leak.
- Sum fields from two event types with different semantics without normalization.
- Treat allocation samples as retained-heap analysis results.

JFR provides **observational/statistical** data, not a replacement for end-to-end measurement and live-heap analysis.

## 7. Complete Java Program: Recording Requests, GC Pauses, and Allocations in One JFR File

The following example compiles using **Java 15 APIs** and runs on any JDK supporting JFR. It:

1. Defines a **custom event `lesson.Request`** with ID, route, intentional sleep flag, and **demo-estimated** byte count.
2. Opens a `Recording` with the `profile` configuration.
3. Enables `jdk.GCPhasePause`, the custom event, and the allocation event matching the JDK version.
4. Runs **160 simulated requests**, each allocating byte arrays; 4 requests intentionally sleep 12 ms to demonstrate **non-GC latency**.
5. Dumps `gc-latency-demo.jfr`.
6. Reads the file via `RecordingFile.readAllEvents`, counts events, checks **temporal overlap** between requests and GC pauses, and prints metrics.
7. Avoids attributing every slow request to GC, and logs no sensitive payloads.

### 7.1. `JfrGcLatencyDemo.java` Code

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

import jdk.jfr.Category;
import jdk.jfr.Configuration;
import jdk.jfr.Event;
import jdk.jfr.FlightRecorder;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.StackTrace;
import jdk.jfr.Threshold;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public final class JfrGcLatencyDemo {
    @Name("lesson.Request")
    @Label("Simulated application request")
    @Category({"Lesson", "Application"})
    @StackTrace(false)
    @Threshold("0 ms")
    static final class RequestEvent extends Event {
        @Label("Request id")
        public int requestId;
        @Label("Route")
        public String route;
        @Label("Intentional delay")
        public boolean intentionalDelay;
        @Label("Bytes created by demonstration")
        public long allocatedBytes;
    }

    private static volatile int sink;

    private static void runRequests() throws InterruptedException {
        byte[][] retained = new byte[128][];
        for (int id = 0; id < 160; id++) {
            RequestEvent event = new RequestEvent();
            event.requestId = id;
            event.route = "/api/items";
            event.intentionalDelay = (id % 40 == 0);
            long allocated = 0;
            event.begin();
            try {
                for (int chunk = 0; chunk < 256; chunk++) {
                    byte[] data = new byte[8192 + ((id + chunk) % 4) * 1024];
                    data[0] = (byte) id;
                    data[data.length - 1] = (byte) chunk;
                    sink += data[0] + data[data.length - 1];
                    if ((chunk & 31) == 0) {
                        retained[(id + chunk) % retained.length] = data;
                    }
                    allocated += data.length;
                }
                if (event.intentionalDelay) {
                    Thread.sleep(12);
                }
            } finally {
                event.allocatedBytes = allocated;
                event.commit();
            }
        }
    }

    private static boolean overlaps(RecordedEvent request, RecordedEvent pause) {
        Instant startA = request.getStartTime();
        Instant endA = request.getEndTime();
        Instant startB = pause.getStartTime();
        Instant endB = pause.getEndTime();
        return endA.isAfter(startB) && endB.isAfter(startA);
    }

    private static void inspect(Path file) throws Exception {
        List<RecordedEvent> requests = new ArrayList<>();
        List<RecordedEvent> pauses = new ArrayList<>();
        long allocationSamples = 0;
        int intentionalDelays = 0;

        for (RecordedEvent event : RecordingFile.readAllEvents(file)) {
            String type = event.getEventType().getName();
            if (type.equals("lesson.Request")) {
                requests.add(event);
                if (event.getBoolean("intentionalDelay")) {
                    intentionalDelays++;
                }
            } else if (type.equals("jdk.GCPhasePause")) {
                pauses.add(event);
            } else if (type.equals("jdk.ObjectAllocationSample")
                    || type.equals("jdk.ObjectAllocationInNewTLAB")
                    || type.equals("jdk.ObjectAllocationOutsideTLAB")) {
                allocationSamples++;
            }
        }

        int requestsOverlappingPauses = 0;
        long slowestRequestMs = 0;
        for (RecordedEvent request : requests) {
            slowestRequestMs = Math.max(slowestRequestMs,
                    request.getDuration().toMillis());
            for (RecordedEvent pause : pauses) {
                if (overlaps(request, pause)) {
                    requestsOverlappingPauses++;
                    break;
                }
            }
        }

        System.out.println("recordingPresent=" + (Files.size(file) > 0));
        System.out.println("requestEvents=" + requests.size());
        System.out.println("intentionalDelays=" + intentionalDelays);
        System.out.println("gcPauseEvents=" + pauses.size());
        System.out.println("allocationSampleEvents=" + allocationSamples);
        System.out.println("requestsOverlappingGcPause=" + requestsOverlappingPauses);
        System.out.println("slowestRequestMs=" + slowestRequestMs);
        System.out.println("correlationInvariant=" +
                (requestsOverlappingPauses <= requests.size()));
    }

    public static void main(String[] args) throws Exception {
        Path output = Path.of(args.length > 0 ? args[0] : "gc-latency-demo.jfr");

        boolean modernAllocationEvent = FlightRecorder.getFlightRecorder()
                .getEventTypes().stream()
                .anyMatch(type ->
                        type.getName().equals("jdk.ObjectAllocationSample"));

        try (Recording recording =
                     new Recording(Configuration.getConfiguration("profile"))) {
            recording.enable(RequestEvent.class)
                    .withThreshold(Duration.ZERO).withoutStackTrace();
            recording.enable("jdk.GCPhasePause")
                    .withThreshold(Duration.ZERO);
            if (modernAllocationEvent) {
                recording.enable("jdk.ObjectAllocationSample");
            } else {
                recording.enable("jdk.ObjectAllocationInNewTLAB");
                recording.enable("jdk.ObjectAllocationOutsideTLAB");
            }

            recording.start();
            runRequests();
            recording.stop();
            recording.dump(output);
        }

        System.out.println("allocationMode=" +
                (modernAllocationEvent ? "sample" : "tlab"));
        inspect(output);
    }
}
~~~

### 7.2. Compile and Run

From the directory containing the source file:

~~~bash
javac --release 15 -encoding UTF-8 JfrGcLatencyDemo.java
java -Xms64m -Xmx64m -XX:+UseG1GC JfrGcLatencyDemo gc-latency-demo.jfr
~~~

**`--release 15`** verifies the code uses only APIs and language features supported in Java 15. JFR belongs to the standard `jdk.jfr` module in the JDK; no Maven dependency is required.

The 64 MiB heap is chosen **specifically for the demo** to generate allocation/GC pressure in a short time; it has no production tuning meaning. If a specific runtime lacks JFR or file write support, enable the appropriate module/configuration and filesystem write permissions.

### 7.3. Tested Actual Output

Run on **JDK 24 Azul Zulu**, `--release 15` compiler, with G1 and 64 MiB heap:

~~~text
allocationMode=sample
recordingPresent=true
requestEvents=160
intentionalDelays=4
gcPauseEvents=11
allocationSampleEvents=60
requestsOverlappingGcPause=11
slowestRequestMs=13
correlationInvariant=true
~~~

The numbers `gcPauseEvents`, `allocationSampleEvents`, `requestsOverlappingGcPause`, and `slowestRequestMs` are **not fixed**; they depend on JDK, CPU, JIT, GC, OS, sampling, and machine state. They are stdout from one real test run, not an invariant "expected output".

In that run, executing:

~~~bash
jfr summary gc-latency-demo.jfr
~~~

confirmed the recording contained:

~~~text
lesson.Request                     160 events
jdk.ObjectAllocationSample          60 events
jdk.GCPhasePause                    11 events
jdk.GarbageCollection               11 events
~~~

This is an **abbreviated summary omitting size columns**, not the full `jfr summary` command output. On JDK 15, `allocationMode=tlab` and the allocation event names will differ; sample counts will also differ.

### 7.4. Explaining the Output

- `requestEvents=160`: 160 custom events were committed, proving request instrumentation produced data.
- `intentionalDelays=4`: request IDs 0, 40, 80, 120 called `Thread.sleep(12)`; thus **non-GC slowness** exists in the demo.
- `gcPauseEvents=11`: the recording contains 11 `jdk.GCPhasePause` events, which does not mean all 11 pauses caused slow requests.
- `allocationSampleEvents=60`: 60 **allocation samples** were captured, not that the app allocated only 60 objects.
- `requestsOverlappingGcPause=11`: 11 request intervals overlapped at least one GC pause. **Overlap does not mean GC dominated the entire duration**.
- `slowestRequestMs=13`: floor-rounded millisecond duration of the slowest request in one run.
- `correlationInvariant=true`: overlapping request count does not exceed total requests—simply a sanity check.

The `allocatedBytes` field in the custom event sums array lengths **explicitly created by the demo**; it is not an exact JFR memory measurement, omits headers and other objects, and does not replace `jdk.ObjectAllocationSample.weight`.

### 7.5. Avoid `readAllEvents` for Very Large Recordings

`RecordingFile.readAllEvents(file)` loads **all events into memory**, which works for small demo files. For large production recordings, stream events sequentially using `RecordingFile` or dedicated analysis tools, restrict the time range, and avoid OOM in the analysis tool.

In real applications, do not loop over every request × every GC pause when event counts are large (the demo's algorithm can approach `O(R×G)`). Sort events by time and use a sweep-line or interval index to compute overlaps efficiently.

## 8. Analysis via JDK Mission Control (JMC)

JMC makes it easy to investigate **on a unified timeline**, rather than manually reading thousands of lines of `jfr print`.

A workflow:

1. Open the `.jfr` file in a JMC version supporting the recorded JDK's events.
2. Inspect **GC pauses/GC activity** over time; mark windows with long pauses.
3. Inspect **Memory/Allocations**: object types and call stacks with high allocation samples (and weights if available).
4. Inspect **Threads/CPU/Locking/I/O** to spot contention or long CPU work.
5. Find **custom `lesson.Request` events** by route/ID/duration.
6. Restrict to the same **time range** and cross-reference events; form a hypothesis.
7. Verify with application traces, metrics, and a controlled optimization test.

Older JMC versions do not understand `jdk.ObjectAllocationSample` because the event was added in JDK 16. **Use a JMC version compatible with modern JDKs**, rather than forcing systems to record heavy TLAB events just to match an outdated JMC.

## 9. A Sound Analysis Case vs. a Flawed Conclusion Case

### 9.1. Flawed Conclusion

> "JFR reports 20 GC pauses while request p99 spiked, so all 200 ms are GC's fault."

Why it is wrong:

- Pause durations are unknown.
- Whether those specific slow requests overlapped pauses is unknown.
- The database or queueing could be the primary cause.
- An allocation burst can be a **symptom** of increased load, not the sole root cause.
- JFR allocation samples are samples, not all allocations.

### 9.2. Better-Supported Conclusion

> "In the 13:00–13:05 window, request p99 rose from 40 ms to 75 ms. Custom request events show slow requests overlapped multiple `GCPhasePause` events of 10–25 ms. Allocation samples in the same window concentrated in JSON serialization code. After reducing allocations and re-running the same load, total pause time and request p99 both dropped, with no increase in CPU/RSS/errors."

This conclusion still requires repeat testing and distinguishing correlation from causation, yet at least it has an **evidence chain and before–after verification**.

The numbers in the example above are **hypothetical for learning report writing**, not measured from the program in Section 7.

## 10. Risks When Capturing JFR in Production

### 10.1. Recordings May Contain Sensitive Information

Stack traces, process arguments, class names, thread names, socket endpoints, and custom fields may hold protected data. Do not record raw tokens, passwords, sensitive request/response payloads, or personally identifiable IDs in custom events unless strictly necessary.

Enforce access control and retention policies on `.jfr` files; do not share production recordings publicly without review.

### 10.2. Sampling, Thresholds, and Missing Events

A recording lacking `jdk.GCPhasePause` may happen because:

- No GC pause occurred during the window.
- The event was disabled or filtered by threshold.
- The recording started/ended outside the incident.
- The collector and JDK produce events at unexpected rates.
- The file was truncated/corrupted or the analysis tool does not recognize the event.

Too few allocation samples does not necessarily mean the application allocates nothing. Check event configuration, recording duration, and `jfr summary`.

### 10.3. Do Not Accidentally Trigger a GC to "Measure GC"

Certain heap statistics/old-object analyses or `System.gc()` can **trigger extra GCs**. When recording natural application behavior, do not enable features that force heap collections without explicitly noting it.

Similarly, avoid enabling overly detailed allocation tracing long-term without evaluating overhead. Prefer modern sampling on JDK 16+; on Java 15, use TLAB events **selectively** and monitor overhead.

### 10.4. Representativeness of the Recording Window

A few-second recording suffices to test demo code, **not** to establish production tail-latency SLOs. You need:

- Warm-up, steady state, and burst load.
- Sufficient p99/p99.9 samples; request and pause counts alongside measurement duration.
- Identical JDK/hardware/container and workload in before–after comparisons.
- Multiple runs; avoid picking the best run.
- Correlation with CPU, RSS, GC logs, and traces.
- Checking clock skew when combining multiple machines.

## 11. Checklist for Investigating GC, Allocation, and Application Latency

1. **Define SLOs**: how many ms for request p99/p99.9, at what throughput, with what error budget?
2. **Record the true request lifecycle**: custom JFR event or traces with clear start/end and non-sensitive route/trace IDs.
3. **Check JDK version and JFR event types**: JDK 15 TLAB events, JDK 16+ `jdk.ObjectAllocationSample`.
4. **Capture a recording covering the incident**: `default` or `profile` per goal and overhead budget.
5. **`jfr summary` first**: verify whether target event groups appear.
6. **Read GC pause events**: histogram, p99, max, and sum of pauses; do not equate with concurrent cycles.
7. **Find request events overlapping pauses**: on the same timeline, compute overlap duration rather than just counting GC cycles.
8. **Analyze allocation samples**: class, thread, stack, and `weight`; do not treat samples as retained heap.
9. **Check competing causes**: CPU, queues, contention, I/O, database/network.
10. **Propose and test one change**: reduce allocation hotspots, adjust cache/lifetime, or tune heap/collector when justified.
11. **Re-benchmark**: latency, throughput, errors, CPU/RSS, and GC pauses must all meet targets.
12. **Protect recordings**: limit sensitive fields, enforce access controls, retention, and recording/reading cost.

## 12. Common Mistakes and Fixes

| Mistake | Why it is wrong | Correct practice |
| --- | --- | --- |
| Treating `jdk.GarbageCollection.duration` as STW pause. | Cycles include concurrent phases. | Use `jdk.GCPhasePause` and analyze GC-specific pauses. |
| Treating `ObjectAllocationSample` as all allocations. | These are samples with weights and sampling bias. | Analyze distribution/pressure by weight; state sampling policy. |
| Enabling `jdk.ObjectAllocationSample` on Java 15 expecting data. | Event was introduced in JDK 16. | Use TLAB events on JDK 15 if needed, monitoring overhead. |
| Treating allocation sample counts as live heap or a memory leak. | Allocation rate differs from object retention. | Investigate live heap/retained data separately. |
| Not recording custom events for requests. | JFR does not know custom business boundaries. | Create an `Event` measuring operations at the exact SLO boundary. |
| Assuming overlapping timestamps mean GC caused the entire request delay. | Overlap is not causation. | Compute overlap, inspect other activity, test hypotheses. |
| Recording an event on every request at high QPS without checking overhead. | High event volume causes overhead and huge files. | Use thresholds, sampling, and minimal fields. |
| Measuring internal operation p99 instead of HTTP p99. | Path excludes part of the request. | Instrument at the end-to-end boundary. |
| Not enabling events before starting JFR. | No events to analyze. | Start JFR before workload/incident; inspect summary. |
| Calling `readAllEvents` on multi-GB files. | Exhausts analysis tool heap. | Stream sequentially or use JMC. |
| Enabling heap dump/forced GC during a benchmark. | Alters the very GC behavior being measured. | Record naturally; avoid artificial GC triggers. |
| Ignoring clock sync across multiple JVMs. | Misaligned timelines yield false correlations. | Synchronize clocks and use trace IDs/context. |
| Logging raw tokens/passwords in events. | `.jfr` files can leak secrets. | Minimize fields, scrub data, secure files. |
| Choosing a GC based solely on low pauses. | CPU, RSS, throughput, or app p99 may worsen. | Compare all SLOs and resource budgets. |

## 13. Self-Check Questions

**Question 1.** A `jdk.GarbageCollection` event has `duration=100 ms`. Can we conclude the application paused for 100 ms?

**Answer:** No. The cycle may run largely concurrently. Inspect actual `jdk.GCPhasePause` events to measure STW pauses.

**Question 2.** Does JDK 15 have `jdk.ObjectAllocationSample`?

**Answer:** No. This event was introduced in **JDK 16**. Java 15 has TLAB events (`jdk.ObjectAllocationInNewTLAB` / `jdk.ObjectAllocationOutsideTLAB`), which require enabling with awareness of overhead.

**Question 3.** Why is a custom `lesson.Request` event needed?

**Answer:** Because the JVM does not automatically know which operation corresponds to an application request/transaction. A custom event supplies start/end boundaries and metadata to correlate with the GC timeline.

**Question 4.** A 200 ms request overlaps a 3 ms GC pause. Can we claim GC caused the entire 200 ms?

**Answer:** No. Overlap exists, yet the pause accounts for only a small fraction; inspect thread states, I/O, locks, queues, and other factors.

**Question 5.** There are 100 `ObjectAllocationSample` events—does that mean the application created exactly 100 objects?

**Answer:** No. These are samples. Estimating allocation pressure requires accounting for weight, sampling, and sufficient measurement duration.

**Question 6.** Does JFR's `Event.commit()` ensure the request is committed in the database?

**Answer:** No. It only finishes and records a **JFR measurement event**, unrelated to business transactions.

**Question 7.** Can a short 2-second JFR recording be used to select a production GC?

**Answer:** No. Short demos only verify code/tooling. You need realistic workloads, sufficient samples, multiple runs, GC pause/latency/throughput/CPU/RSS, and SLO evaluation.

**Question 8.** If `jfr summary` shows no allocation events, does that mean the application definitely created no objects?

**Answer:** No. Events may be disabled, filtered by threshold/sampling, differ by JDK version, or fall outside the recording window. Check configuration and other telemetry.

## 14. Key Takeaways

- **JFR puts GC, allocation, and custom application events on the same timeline.**
- **GC pauses differ from concurrent GC cycles**, and **request latency differs from GC pauses**; measure each properly.
- **JDK 16+ uses `jdk.ObjectAllocationSample`** for modern allocation profiling; **Java 15** uses TLAB events when configured, with overhead considerations.
- **Custom `jdk.jfr.Event`** for requests defines start/end boundaries and correlation metadata; never store secrets in events.
- **Temporal overlap does not prove causation**; inspect duration, stacks, threads, I/O, and test hypotheses.
- **`jfr summary`, `jfr print`, the JFR API, and JMC** are current tools for verification and analysis.
- **A short recording does not replace production benchmarking**; measure end-to-end SLOs, throughput, errors, CPU, RSS, and GC pauses under controlled conditions.
- **JFR recordings are sensitive operational data** that must be protected.

### Applicable References

- [Oracle Java 15 – JFR package `jdk.jfr`](https://docs.oracle.com/en/java/javase/15/docs/api/jdk.jfr/jdk/jfr/package-summary.html): custom events, annotations, settings, lifecycle.
- [Oracle Java 15 – `Recording`](https://docs.oracle.com/en/java/javase/15/docs/api/jdk.jfr/jdk/jfr/Recording.html): configuring, starting, stopping, and dumping recordings.
- [Oracle Java 15 – `RecordingFile`](https://docs.oracle.com/en/java/javase/15/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading events from JFR files.
- [Oracle JDK 26 – Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshoot-performance-issues-using-jfr.html): GC pauses, allocations, and JFR analysis.
- [Oracle JDK 16 Release Notes – ObjectAllocationSample](https://www.oracle.com/java/technologies/javase/16-relnote-issues.html): `jdk.ObjectAllocationSample` event introduced in JDK 16.
- [dev.java – Configure JFR](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/configure/): `default.jfc`, `profile.jfc`, settings, and current JFR options.
- [OpenJDK Java Flight Recorder](https://openjdk.org/jeps/328): JFR foundation in OpenJDK.
- [Eclipse JDK Mission Control](https://projects.eclipse.org/projects/adoptium.jmc): JMC for timeline analysis of JFR recordings.
