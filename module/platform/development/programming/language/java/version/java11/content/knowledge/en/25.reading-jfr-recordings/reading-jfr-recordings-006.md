# Reading JFR Recordings: Analyzing CPU, Locks, I/O, and GC in Java 11+

> **Scope:** Java Flight Recorder (JFR), specifically `jdk.jfr.consumer.RecordingFile`, `RecordedEvent`, `RecordedObject`, and `RecordedStackTrace`. The goal is to read `.jfr` files to find **CPU hotspots**, **monitor contention/parks**, **file/socket I/O latency**, and **GC pauses/heap trends**. The core APIs have existed since Java 11 and remain usable in modern JDKs. The examples compile with `javac --release 11`; actual JFR data depends on the JDK, collector, OS, recording settings, and workload.

## 1. Objectives

Upon completing this lesson, you can:

1. Open a `.jfr` file with `RecordingFile` in a **streaming** manner; do not load the entire file into the heap.
2. Analyze `getEventType().getName()`, `getStartTime()`, `getDuration()`, `getStackTrace()`, and fields using `hasField`.
3. Distinguish **CPU load** from **execution samples**; identify hot methods/call paths without confusing sample counts with method invocation counts.
4. Distinguish **`JavaMonitorEnter`**, **`JavaMonitorWait`**, and **`ThreadPark`**; read wait durations, stacks, and owners when recorded.
5. Aggregate `FileRead`/`FileWrite`/`SocketRead`/`SocketWrite` with recorded counts, durations, and bytes.
6. Distinguish `GarbageCollection` (a collection) from `GCPhasePause` (pause) and `GCHeapSummary` (heap state).
7. Select an incident **time window**, compare against baseline, and avoid summing durations of parallel operations into wall-clock elapsed time.
8. Understand **threshold, period, and stackTrace settings**, sampling blind spots, and why event absence does not prove an operation never occurred.
9. Run a standalone Java 11 example recording and reading JFR across four workload categories, with verified stdout.
10. Use `jfr summary`/`jfr print` and JMC for cross-checking; design auditable, data-safe reports.

## 2. What Does JFR Contain?

JFR stores **timestamped events** emitted by the JVM/JDK and the application. An event can contain:

- Event type name such as `jdk.CPULoad`, `jdk.ExecutionSample`, `jdk.JavaMonitorEnter`, `jdk.SocketRead`, `jdk.GarbageCollection`.
- Start/end timestamps and `Duration` when the event represents a timed operation.
- Metadata/fields: CPU levels, bytes, `gcId`, GC name, monitor class, thread, path/host (when enabled/recorded).
- Stack trace, if the event/recording is configured to capture stacks.
- Application custom events to correlate business context with runtime events.

~~~text
                     JFR (.jfr) + event timeline
                                  |
          +-----------------------+-------------------------+
          |                       |                         |
       CPU events             Lock events                I/O events
          |                       |                         |
 CPULoad, samples     JavaMonitorEnter / Wait       File / Socket Read/Write
          |                       |                         |
 load vs hot code     contention vs normal wait      duration vs bytes
                                  |
                              GC events
                                  |
                 GarbageCollection / GCPhasePause /
                           GCHeapSummary
                                  |
                        correlation over time
                                  |
                    Hypothesis -> re-measure & verify
~~~

**JFR is neither a heap dump nor a thread dump.** A JFR file generally does not contain the full object reference graph needed to trace GC roots; if you need a retained object graph, use a heap dump. Similarly, a stack sample is not equivalent to a complete snapshot of all threads' states at a single instant.

## 3. Matrix: Which Symptom Points to Which Event Group?

| Symptom | Priority JFR Events | Conditions to Cross-Check |
| --- | --- | --- |
| Too high CPU, dropping throughput | `jdk.CPULoad`, `ThreadCPULoad`, `ExecutionSample` | OS/container CPU limits, GC/JIT, load |
| High latency yet low CPU | `JavaMonitorEnter`, `ThreadPark`, `SocketRead`/`FileRead` | Request tracing, downstream metrics |
| Suspected `synchronized` contention | `JavaMonitorEnter` | Stack, `monitorClass`, duration, threshold |
| Suspected queue/`ReentrantLock` wait | `ThreadPark` | Thread role, stack, thread dump |
| Slow socket read | `SocketRead` | Peer/server latency, proxy, pool, tracing |
| Slow file I/O | `FileRead`/`FileWrite` | Disk/device metrics, path group, throughput |
| p99 spike coinciding with GC | `GCPhasePause` and `GarbageCollection` | Request timestamps, actual STW pause |
| Post-GC heap steadily growing | `GCHeapSummary`, GC metrics/allocation samples | Workload baseline, heap dump if roots needed |
| Suspected deadlock | JFR lock events help | **Thread dump/deadlock detector** confirms wait cycle |

Do not say something "takes 80%" without specifying **80% of which metric**: CPU utilization, sampled stack share, cumulative I/O wait, and STW pause are all different.

## 4. Recording Enough Events Before Analyzing

Before querying a file, ask:

- Was the recording enabled on the **right JVM/PID** and at the **right incident time**?
- Was `default.jfc` or `profile.jfc` used? Were the required events enabled?
- Might `threshold` drop overly short operations?
- Did CPU sampling `period` provide enough resolution for the time window?
- Was `stackTrace` enabled to identify call paths?
- Did `maxage`/`maxsize` evict older data?
- Was a different time interval captured due to time zone/clock drift?

### default and profile

- `default.jfc` typically balances overhead and data for longer recordings.
- `profile.jfc` typically captures more samples or events for diagnostics.
- **Do not** treat `profile` as something to leave enabled indefinitely across all production.
- Certain events/heap statistics can incur high overhead; choose according to need and benchmark.
- A file containing an event type yet lacking instances may simply mean the workload never triggered it or the threshold was not reached.

### Java 11 EventSettings

~~~java
recording.enable("jdk.CPULoad")
         .withPeriod(Duration.ofMillis(200));

recording.enable("jdk.ExecutionSample")
         .withPeriod(Duration.ofMillis(20));

recording.enable("jdk.JavaMonitorEnter")
         .withThreshold(Duration.ofMillis(10));

recording.enable("jdk.FileRead")
         .withThreshold(Duration.ofMillis(10));

recording.enable("jdk.GCPhasePause");
~~~

**Illustrative snippet** inside a method with `Recording recording`. The 10 ms, 20 ms, and 200 ms values are **explicitly chosen** by the example, not immutable defaults across all JDKs. Lower thresholds can increase event counts, overhead, and JFR size, so lower them only during bounded investigation sessions.

## 5. JFR Reading APIs in Java 11

| API | Function |
| --- | --- |
| `RecordingFile(Path)` | Opens a `.jfr` file |
| `hasMoreEvents()` | Checks whether unread events remain |
| `readEvent()` | Reads the next `RecordedEvent` |
| `RecordedEvent.getEventType().getName()` | Gets the event type identifier |
| `RecordedEvent.getStartTime()/getEndTime()` | Timestamps as `Instant` |
| `RecordedEvent.getDuration()` | Event `Duration` |
| `RecordedEvent.getStackTrace()` | Stack or `null` |
| `RecordedEvent.getThread()` | Event thread if recorded |
| `RecordedObject.hasField(name)` | Does the field exist? |
| `RecordedObject.getDouble/getLong/getString` | Typed field access |
| `RecordedObject.getValue(name)` | Object or nested field access |
| `RecordedEvent.getFields()` | Field name/type metadata |

### Streaming Pattern

~~~java
Path file = Paths.get("incident.jfr");

try (RecordingFile reader = new RecordingFile(file)) {
    while (reader.hasMoreEvents()) {
        RecordedEvent event = reader.readEvent();
        String type = event.getEventType().getName();

        if ("jdk.CPULoad".equals(type)) {
            // Compute aggregates from existing fields.
        }
    }
}
~~~

**Illustrative snippet**, requiring imports `Path`, `Paths`, `RecordedEvent`, `RecordingFile`, and handling checked exceptions.

### Why Not Read the Entire File into a List?

`RecordingFile.readAllEvents(file)` makes sense for small tests. However, a multi-hour recording can produce millions of events; holding a full `List<RecordedEvent>` drastically increases memory footprint. Reading sequentially, maintaining counters/histograms/top-N aggregates, and dropping event references is a good default for production parsers.

## 6. Schema: Do Not Guess Field Names or Data Types

`RecordedObject` Javadoc recommends checking fields before accessing: field names/types can differ by event type or change across JDK versions.

~~~java
if (event.hasField("jvmUser")
        && event.hasField("jvmSystem")) {
    double load = event.getDouble("jvmUser")
            + event.getDouble("jvmSystem");
}
~~~

**Illustrative snippet**: `hasField` does not prove the field is non-null, and typed getters can still throw `IllegalArgumentException` if types mismatch. For unfamiliar event types, inspect metadata first:

~~~java
for (ValueDescriptor field : event.getFields()) {
    System.out.println(field.getName()
            + " : " + field.getTypeName());
}
~~~

**Illustrative snippet** importing `jdk.jfr.ValueDescriptor`; run on **a few sample events**, without printing an entire file of millions of events or sensitive details.

### Be Careful with Stack Traces

~~~java
RecordedStackTrace trace = event.getStackTrace();

if (trace != null && !trace.getFrames().isEmpty()) {
    RecordedFrame top = trace.getFrames().get(0);
    // Sample stack available for analysis.
}
~~~

The stack can be `null` because the event carries no stack or `stackTrace=false` was set; do not treat that as a corrupted file.

## 7. CPU: `jdk.CPULoad` vs. Execution Samples

### `jdk.CPULoad`

`jdk.CPULoad` is a **periodic** event with common fields:

- `jvmUser`: fraction of CPU time the JVM spent in user mode;
- `jvmSystem`: fraction of CPU time the JVM spent in system/kernel mode;
- `machineTotal`: total CPU load across the machine.

~~~java
if ("jdk.CPULoad".equals(type)
        && event.hasField("jvmUser")
        && event.hasField("jvmSystem")) {
    double jvmFraction = event.getDouble("jvmUser")
            + event.getDouble("jvmSystem");
    double percent = jvmFraction * 100.0;
}
~~~

**Illustrative snippet**. This is a fraction reported by the event, **not** a request's latency percentage, nor automatically "number of CPU cores" inside a container. To interpret properly, check CPU quotas, CPU count, OS telemetry, and how the JDK/provider reports CPU load.

### `jdk.ThreadCPULoad`

`jdk.ThreadCPULoad` measures per-thread CPU activity over an interval. It helps identify threads with notable CPU load, though it is insufficient to pinpoint exact hot methods without stacks/call paths.

**Thread IDs** must be scoped within a recording/process; do not use raw thread IDs to join across different JVMs.

### `jdk.ExecutionSample` / `jdk.NativeMethodSample`

These are **stack samples** of threads observed while executing; commonly used to build flame graphs/call trees.

~~~java
RecordedStackTrace trace = event.getStackTrace();

if (trace != null && !trace.getFrames().isEmpty()) {
    RecordedFrame top = trace.getFrames().get(0);

    if (top.getMethod() != null
            && top.getMethod().getType() != null) {
        String key = top.getMethod().getType().getName()
                + "#" + top.getMethod().getName();
        sampleCounts.merge(key, 1L, Long::sum);
    }
}
~~~

**Illustrative snippet**; `sampleCounts` is a `Map<String,Long>`. It counts **sample count**, not method invocation count.

If the event has `sampledThread`:

~~~java
if (event.hasField("sampledThread")) {
    RecordedThread sampled =
            event.getThread("sampledThread");

    if (sampled != null) {
        String name = sampled.getJavaName();
        // Aggregate by thread role; do not log sensitive names.
    }
}
~~~

`event.getThread()` is the event thread; for execution samples, `sampledThread` may be the relevant field. Do not assume every event uses the same thread field.

### Reading CPU Samples Correctly

- 500 samples involving `Parser.parse` **does not mean** 500 calls to `parse`.
- 40% of samples **does not automatically equal** 40% of request latency.
- Low sample counts carry high statistical error.
- CPU sampling typically misses threads **waiting on sockets/locks/queues**.
- Top frame alone is not always enough to explain a hot path: inspect the **full call tree**.
- JVM GC/JIT/native threads can consume CPU without belonging to business code.

## 8. Locks: `JavaMonitorEnter`, `JavaMonitorWait`, `ThreadPark`

| Event Type | Reflects | Note |
| --- | --- | --- |
| `jdk.JavaMonitorEnter` | Thread waiting to **acquire a monitor** on `synchronized` contention | An uncontended monitor enter may not appear |
| `jdk.JavaMonitorWait` | Thread inside `Object.wait` | Distinct from monitor acquisition contention |
| `jdk.ThreadPark` | Thread parked, e.g., `LockSupport.park` | May be `ReentrantLock` or normal queue waiting |
| `jdk.ThreadSleep` | Explicit sleep | Valid sleeping is not a deadlock |

### Reading Monitor Contention Duration

~~~java
if ("jdk.JavaMonitorEnter".equals(type)) {
    Duration waited = event.getDuration();

    if (waited.compareTo(Duration.ofMillis(100)) > 0) {
        // Candidate lock hotspot to investigate.
    }
}
~~~

**Illustrative snippet**. Metrics to report: **count, max, p95/p99 of recorded waits, top stack/monitor class, event threshold, and time window**.

Fields `monitorClass`, `previousOwner`, or `eventThread` may be useful when present in the schema; check `hasField` before accessing.

~~~java
if (event.hasField("monitorClass")) {
    Object value = event.getValue("monitorClass");

    if (value instanceof RecordedClass) {
        String className = ((RecordedClass) value).getName();
        // Group by monitor type; do not infer single object identity.
    }
}
~~~

**Illustrative snippet**, requiring `RecordedClass` import. One class can have thousands of object monitors, so grouping by class does not identify a unique lock instance.

### Do Not Confuse Contention with Deadlock

- 10,000 waits of 10 μs can degrade throughput yet be **completely filtered out** by a 20 ms threshold.
- A single 4 s wait ruins p99 despite a low count.
- `ThreadPark` on a worker waiting on an empty queue can be completely normal.
- **Deadlock** requires confirming wait cycles/owners via thread dumps, `ThreadMXBean.findDeadlockedThreads()`, or equivalent tooling; an isolated JFR event is insufficient.

## 9. I/O: `FileRead`, `FileWrite`, `SocketRead`, `SocketWrite`

Four common event types:

| Event | Duration | Bytes Field | Possible Context |
| --- | --- | --- | --- |
| `jdk.FileRead` | One file read operation | `bytesRead` | `path` |
| `jdk.FileWrite` | One file write operation | `bytesWritten` | `path` |
| `jdk.SocketRead` | One socket read operation | `bytesRead` | `host`, `port`, stack |
| `jdk.SocketWrite` | One socket write operation | `bytesWritten` | `host`, `port`, stack |

### Total Observed Bytes

~~~java
if (("jdk.FileRead".equals(type)
        || "jdk.SocketRead".equals(type))
        && event.hasField("bytesRead")) {
    observedBytes += Math.max(0L,
            event.getLong("bytesRead"));
}
~~~

**Illustrative snippet**: `observedBytes` **includes only recorded events**, not the process's actual total bytes. Calls faster than the threshold or disabled events may not be written to the file. Negative values may represent sentinels such as EOF; clamp to 0 to report useful byte totals without modifying the original field.

### I/O Duration Is Not Synonymous with Network Speed

A 2 s `SocketRead` can be caused by a slow peer, long-polling, connection pooling, proxies, request scheduling, or the peer application not sending data yet. Do not conclude "the Internet is slow" from duration alone. Cross-check server traces, metrics, timeouts, and traffic.

A long `SocketWrite` can mean backpressure, send buffers, network congestion, or scheduling. A successful write event does not prove the **business transaction at the peer** succeeded.

### Recording Thresholds and Small I/O

Oracle JFR troubleshooting notes that many application events use thresholds around **20 ms** in typical configurations. If a `FileRead` takes 50 μs, thousands of reads can occur without a single event exceeding the threshold.

If many small I/Os are suspected, lower the threshold **temporarily** in staging or during an approved measurement window; monitor overhead and recording size. Do not leave threshold 0 enabled long-term on high-traffic production without evaluation.

### Keeping Paths/Hosts Confidential

JFR `path`, `host`, thread names, and stack traces can contain internal system details. Use normalized resource groups, and avoid printing raw tokens/hostnames/customer IDs into public reports.

## 10. GC: Collection, Pause, Heap Summary

### `jdk.GarbageCollection`

One event for **one GC collection**, potentially containing `gcId`, `name`, `cause`, and `duration`. Depending on the collector, part of GC runs **concurrently** with the application. Therefore:

**`GarbageCollection.duration` does not automatically equal stop-the-world pause duration.**

### `jdk.GCPhasePause`

`GCPhasePause` is a better source for analyzing **pauses affecting application threads**. When summing, avoid double-counting hierarchical subphase event types such as `GCPhasePauseLevel...`, as they can count the same pause multiple times.

~~~java
if ("jdk.GCPhasePause".equals(type)) {
    Duration pause = event.getDuration();

    if (pause.compareTo(Duration.ofMillis(100)) > 0) {
        // Correlate timestamp with p95/p99 request latency.
    }
}
~~~

**Illustrative snippet**. A long collection can contain multiple pause events. Reports should contain **count, max pause, total pause per exact event semantics**, and time window—not just collection duration.

### `jdk.GCHeapSummary`

`jdk.GCHeapSummary` can contain `heapUsed` along with `gcId` and a value indicating **Before GC / After GC**. To examine retention:

1. Pair records by `gcId` when available;
2. Compare **after-GC** heap across multiple collections;
3. Cross-check request volume and cache warm-up;
4. Examine allocation rate and GC frequency;
5. If post-GC heap grows persistently, use a heap dump/GC roots to find what holds references.

**A single high `heapUsed` does not prove a memory leak.** JFR does not replace the full object graph of a heap dump. Native/off-heap memory is also not fully represented by `heapUsed`.

## 11. Time Windows and Correlation

### Filtering the Exact Incident Window

~~~java
Instant from = Instant.parse("2026-11-07T09:00:00Z");
Instant to = Instant.parse("2026-11-07T09:01:00Z");

Instant start = event.getStartTime();
Instant end = event.getEndTime();

boolean overlaps = !end.isBefore(from)
        && !start.isAfter(to);
~~~

**Illustrative snippet** requiring `import java.time.Instant`. Overlap filtering retains events that started earlier yet extended into the window. When computing time **strictly inside the window**, clip intervals to both bounds; overlap filtering alone is not enough.

### Timing Statistics Mistakes

~~~text
SocketRead A: from 10:00:00 to 10:00:02 -> duration 2 seconds
SocketRead B: from 10:00:00 to 10:00:02 -> duration 2 seconds

Cumulative I/O duration = 4 seconds
Wall-clock elapsed      = 2 seconds
~~~

Do not say "the server froze for 4 seconds" when two operations ran concurrently. Summing durations across multiple threads gives **cumulative operation time**, not elapsed end-to-end latency.

### JFR and Request Tracing

JFR does not automatically record the request ID of every HTTP request. If correlation is needed:

- Record metadata on JVM PID, JDK version, deployment, pod ID, time zone, and recording settings;
- Correlate incident timestamps with traces/metrics;
- Use custom JFR events carrying **controlled, PII-free** checkpoint/trace IDs when needed;
- Check clock skew between services before attributing an event as the cause of an error in another service.

## 12. Complete Java 11 Program: Self-Recording and Analyzing Four Pillars

The following example needs no Internet, database, or external server. The program has two modes:

- `capture`: uses a bounded JFR profile recording; generates CPU work, monitor contention, file read/write, and test GC. Emits **4 custom checkpoints** named `lesson.DiagnosticCheckpoint`.
- `analyze`: reads the file using `RecordingFile` in streaming fashion, categorizes `CPU / Lock / I/O / GC`, and counts top frames of execution samples.
- Does not attempt to assert fixed CPU sample counts or lock/I/O/GC event counts: JFR records via sampling/thresholds.

**Note:** `System.gc()` below is strictly to create a test scenario; **it is not advice to call `System.gc` in production applications**. The JVM may disable explicit GC or use a different collector.

Create **`JfrFourPillarsDemo.java`**:

~~~java
import jdk.jfr.Configuration;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedFrame;
import jdk.jfr.consumer.RecordedStackTrace;
import jdk.jfr.consumer.RecordingFile;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class JfrFourPillarsDemo {
    private static final Object MONITOR = new Object();
    private static volatile long cpuResult;

    @Name("lesson.DiagnosticCheckpoint")
    static class Checkpoint extends Event {
        String stage;
    }

    private static void checkpoint(String name) {
        Checkpoint event = new Checkpoint();
        event.stage = name;
        event.commit();
    }

    private static void cpuWork() {
        long until = System.nanoTime()
                + Duration.ofMillis(850).toNanos();
        long value = 1;
        while (System.nanoTime() < until) {
            value = (value * 1103515245L + 12345L)
                    ^ (value >>> 13);
        }
        cpuResult = value;
    }

    private static void lockWork() throws InterruptedException {
        CountDownLatch holding = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        Thread holder = new Thread(() -> {
            synchronized (MONITOR) {
                holding.countDown();
                try {
                    release.await(3, TimeUnit.SECONDS);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                }
            }
        }, "demo-lock-holder");
        Thread waiter = new Thread(() -> {
            synchronized (MONITOR) {
                cpuResult++;
            }
        }, "demo-lock-waiter");
        holder.start();
        holding.await();
        waiter.start();
        Thread.sleep(160);
        release.countDown();
        holder.join();
        waiter.join();
    }

    static void capture(Path output) throws Exception {
        Path temp = Files.createTempFile("jfr-io-", ".txt");
        try (Recording recording = new Recording(
                Configuration.getConfiguration("profile"))) {
            recording.setToDisk(true);
            recording.setMaxSize(32L * 1024 * 1024);
            recording.enable(Checkpoint.class);
            recording.enable("jdk.CPULoad")
                    .withPeriod(Duration.ofMillis(200));
            recording.enable("jdk.ExecutionSample")
                    .withPeriod(Duration.ofMillis(20));
            recording.enable("jdk.JavaMonitorEnter")
                    .withThreshold(Duration.ZERO);
            recording.enable("jdk.ThreadPark")
                    .withThreshold(Duration.ZERO);
            recording.enable("jdk.FileRead")
                    .withThreshold(Duration.ZERO);
            recording.enable("jdk.FileWrite")
                    .withThreshold(Duration.ZERO);
            recording.enable("jdk.SocketRead")
                    .withThreshold(Duration.ZERO);
            recording.enable("jdk.SocketWrite")
                    .withThreshold(Duration.ZERO);
            recording.enable("jdk.GarbageCollection");
            recording.enable("jdk.GCPhasePause");
            recording.enable("jdk.GCHeapSummary");
            recording.start();

            checkpoint("CPU");
            cpuWork();
            checkpoint("LOCK");
            lockWork();
            checkpoint("IO");
            Files.write(temp, "Java JFR sample"
                    .getBytes(StandardCharsets.UTF_8));
            Files.readAllBytes(temp);
            checkpoint("GC");
            System.gc(); // Test only; do not use as a GC tuning strategy.
            Thread.sleep(350);

            recording.stop();
            recording.dump(output);
        } finally {
            Files.deleteIfExists(temp);
        }
        System.out.println("capture.fileExists="
                + Files.isRegularFile(output));
    }

    private static final class Summary {
        long checkpoints, cpuLoads, samples;
        long monitorEvents, parkEvents;
        long ioEvents, ioBytes;
        long gcEvents, gcPauseEvents, gcHeapSummaries;
        double maxJvmCpu = 0;
        long maxMonitorNanos = 0;
        long maxGcPauseNanos = 0;
        Map<String, Long> sampleTopFrames = new HashMap<>();

        void consume(RecordedEvent event) {
            String name = event.getEventType().getName();
            switch (name) {
                case "lesson.DiagnosticCheckpoint":
                    checkpoints++;
                    break;
                case "jdk.CPULoad":
                    cpuLoads++;
                    if (event.hasField("jvmUser")
                            && event.hasField("jvmSystem")) {
                        double v = event.getDouble("jvmUser")
                                + event.getDouble("jvmSystem");
                        maxJvmCpu = Math.max(maxJvmCpu, v);
                    }
                    break;
                case "jdk.ExecutionSample":
                case "jdk.NativeMethodSample":
                    samples++;
                    RecordedStackTrace stack = event.getStackTrace();
                    if (stack != null
                            && !stack.getFrames().isEmpty()) {
                        RecordedFrame top = stack.getFrames().get(0);
                        if (top.getMethod() != null
                                && top.getMethod().getType() != null) {
                            String symbol =
                                    top.getMethod().getType().getName()
                                    + "#" + top.getMethod().getName();
                            sampleTopFrames.merge(
                                    symbol, 1L, Long::sum);
                        }
                    }
                    break;
                case "jdk.JavaMonitorEnter":
                    monitorEvents++;
                    maxMonitorNanos = Math.max(
                            maxMonitorNanos,
                            event.getDuration().toNanos());
                    break;
                case "jdk.ThreadPark":
                    parkEvents++;
                    break;
                case "jdk.FileRead":
                case "jdk.SocketRead":
                    ioEvents++;
                    if (event.hasField("bytesRead")) {
                        ioBytes += Math.max(
                                0L, event.getLong("bytesRead"));
                    }
                    break;
                case "jdk.FileWrite":
                case "jdk.SocketWrite":
                    ioEvents++;
                    if (event.hasField("bytesWritten")) {
                        ioBytes += Math.max(
                                0L, event.getLong("bytesWritten"));
                    }
                    break;
                case "jdk.GarbageCollection":
                    gcEvents++;
                    break;
                case "jdk.GCPhasePause":
                    gcPauseEvents++;
                    maxGcPauseNanos = Math.max(
                            maxGcPauseNanos,
                            event.getDuration().toNanos());
                    break;
                case "jdk.GCHeapSummary":
                    gcHeapSummaries++;
                    break;
                default:
                    // Many other JVM event types may be present.
            }
        }
    }

    static void analyze(Path source) throws Exception {
        Summary summary = new Summary();
        try (RecordingFile reader = new RecordingFile(source)) {
            while (reader.hasMoreEvents()) {
                summary.consume(reader.readEvent());
            }
        }
        System.out.println("checkpoints=" + summary.checkpoints);
        System.out.println("cpu.loadEvents=" + summary.cpuLoads);
        System.out.println("cpu.sampleEvents=" + summary.samples);
        System.out.println("cpu.peakJvmFraction="
                + String.format(java.util.Locale.ROOT,
                        "%.3f", summary.maxJvmCpu));
        System.out.println("lock.monitorEvents=" + summary.monitorEvents);
        System.out.println("lock.parkEvents=" + summary.parkEvents);
        System.out.println("io.eventCount=" + summary.ioEvents);
        System.out.println("io.bytesObserved=" + summary.ioBytes);
        System.out.println("gc.collectionEvents=" + summary.gcEvents);
        System.out.println("gc.pauseEvents=" + summary.gcPauseEvents);
        System.out.println("gc.heapSummaryEvents="
                + summary.gcHeapSummaries);
        System.out.println("cpu.distinctTopFrames="
                + summary.sampleTopFrames.size());
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: capture|analyze <file.jfr>");
        }
        Path file = Paths.get(args[1]).toAbsolutePath();
        if ("capture".equals(args[0])) {
            capture(file);
        } else if ("analyze".equals(args[0])) {
            analyze(file);
        } else {
            throw new IllegalArgumentException("Unknown mode");
        }
    }
}
~~~

### Running the Program

~~~bash
javac --release 11 JfrFourPillarsDemo.java
java JfrFourPillarsDemo capture incident.jfr
java JfrFourPillarsDemo analyze incident.jfr
~~~

On JDK 11 directly, `javac JfrFourPillarsDemo.java` can be used. Create the file in a writable directory; after the lesson, delete test recordings per your environment's policy.

### Verified Stdout on a JVM Run

`capture` mode:

~~~text
capture.fileExists=true
~~~

`analyze` mode — **one actual run**, not fixed output across all JVMs:

~~~text
checkpoints=4
cpu.loadEvents=4
cpu.sampleEvents=40
cpu.peakJvmFraction=0.066
lock.monitorEvents=2
lock.parkEvents=2
io.eventCount=3
io.bytesObserved=30
gc.collectionEvents=1
gc.pauseEvents=1
gc.heapSummaryEvents=2
cpu.distinctTopFrames=2
~~~

### Explaining Results to Avoid Mislearning

1. **`checkpoints=4`** is the nearly deterministic portion from the fixture committing four `lesson.DiagnosticCheckpoint` events: CPU, LOCK, IO, GC.
2. `cpu.loadEvents` is the count of **recorded CPU load events**, depending on periodic sampling and recording duration.
3. `cpu.sampleEvents` counts execution/native samples, **not method invocations**.
4. `cpu.peakJvmFraction` is only the **max of present CPU load samples**, not the full CPU utilization timeline or exact single-core percentage.
5. `lock.monitorEvents` counts recorded contention events, not total `synchronized` statements executed.
6. `lock.parkEvents` can include activity from runtime/other threads. **Do not** deduce deadlock counts.
7. `io.eventCount` and `io.bytesObserved` aggregate only recorded File/Socket events; the fixture creates no socket server, yet the runtime may record other I/O.
8. `gc.collectionEvents` and `gc.pauseEvents` have **different** meanings; explicit GC may be disabled, so counts can vary.
9. `gc.heapSummaryEvents` does not equal the number of GC cycles; a single GC can emit before/after summaries.
10. `cpu.distinctTopFrames` is the number of distinct top-frame symbols in samples, not total application methods.
11. CPU/lock/I/O/GC event counts **can vary** by JDK, OS, CPU cores, JIT, GC collector, thresholds, and scheduling. Do not write tests asserting fixed numbers for every line above.
12. The four custom checkpoints **mark fixture start points**, without automatically measuring workload durations. To measure business durations, use custom duration events with `begin()/end()/commit()` or appropriate tracing.
13. `System.gc()` in the fixture is only to exercise GC events; do not put it in production code to force GC arbitrarily.

## 13. Extending the CPU Report: Top Methods by Window

From `summary.sampleTopFrames`:

~~~java
summary.sampleTopFrames.entrySet().stream()
        .sorted(Map.Entry.<String, Long>comparingByValue()
                .reversed())
        .limit(10)
        .forEach(item -> System.out.println(
                item.getKey() + "=" + item.getValue()));
~~~

**Illustrative snippet** with no fixed stdout. When grouping by top frame:

- Prefer **full stack/call tree** when needing to understand why a method was called.
- Filter the time window during the CPU spike and compare against baseline rather than blending 3 hours of recording.
- Check GC/JIT/native threads, CPU quotas, and shared host load.
- Low sample counts do not justify exact percentage conclusions.
- A CPU hotspot may simply be doing necessary work; an optimization is accepted only after benchmarking/measurement.

### Difference Between CPU and Wall-Clock Time

A request spending 3 seconds in `SocketRead` while using 5 ms of CPU may **not appear** as a hot method in CPU samples. When CPU is low yet latency is high, inspect **I/O durations, parks, locks, and tracing**.

## 14. Extending the Lock Report: Owner, Stack, Percentiles

Information groupable from `JavaMonitorEnter`:

- `duration`: wait duration;
- `monitorClass`: monitor type;
- `previousOwner` or `eventThread` if present;
- `stackTrace` when recorded;
- timestamp and request/trace context if correlated.

Do not group solely by `monitorClass` and assume one class corresponds to a single lock instance. One type can have millions of object monitors.

### When Is a Low Lock Count Still Dangerous?

- A single 5-second contention can degrade p99 even with very few events.
- Millions of few-microsecond contentions can cause overhead yet be missed by a 20 ms threshold.
- A thread in a long `park` may just be a valid worker waiting on a queue.
- A "thread WAITING" state alone is insufficient to prove deadlock; check for wait cycles.

**Good report:** count, max duration, p95/p99 of recorded waits, top stack, thread role, threshold, time window, and lock owner if available.

## 15. Extending the I/O Report: Latency or Throughput?

Example:

~~~text
SocketRead A: 200 bytes, duration 1.5s
SocketRead B: 16 MiB, duration 20ms
~~~

If investigating **latency**, A may deserve attention. If investigating **bandwidth**, B may matter more. Do not rank solely by byte count or duration in isolation.

- Event duration can include Java I/O layer waiting/scheduling.
- A slow `SocketRead` does not automatically identify the peer/server/network as the culprit.
- I/O shorter than the threshold may be omitted, so recorded bytes total does not equal actual total bytes.
- Avoid logging full `path`/`host` into reports outside the analysis team.
- Group by resource/operation and time window; cross-check disk/network metrics and downstream tracing.

### What Additional Information Is Needed?

Low CPU + long `SocketRead` → inspect downstream response times, connection pools, and timeouts. Long `FileRead` → inspect disk IOPS, filesystem latency, page cache, and concurrent load. A JFR event is a **clue**, not proof of root cause.

## 16. Extending the GC Report: Pauses and Heap Retention

### Pauses

`jdk.GCPhasePause` reflects pauses, correlating more directly with latency spikes. **Do not sum together** hierarchical `GCPhasePauseLevel1/2/...` events, as they can describe the same pause at different nesting levels.

### GC Collection

A `jdk.GarbageCollection` can include concurrent activity, so the full collection's duration is not STW duration. Do not use `GarbageCollection.duration` as a metric named `stoppedMilliseconds`.

### Heap Summaries

If the file has `jdk.GCHeapSummary`:

~~~java
if (event.hasField("heapUsed")) {
    long heapUsed = event.getLong("heapUsed");
    // Associate with gcId/when if those fields are present.
}
~~~

**Illustrative snippet**. Compare **post-GC heap** across multiple points under comparable workloads; a single high snapshot does not prove a memory leak.

### When to Use a Heap Dump?

JFR allocation/GC events show **trends**, whereas heap dumps and GC roots show **who is retaining references**. If post-GC heap rises persistently and a leak is suspected, consider a controlled heap dump, knowing it can cause pauses and contain secrets.

## 17. Filtering by Time Window Without Confusing Units

For example, to inspect only events intersecting the minute of a spike:

~~~java
Instant from = Instant.parse("2026-11-07T09:00:00Z");
Instant to = Instant.parse("2026-11-07T09:01:00Z");

boolean intersects =
        !event.getEndTime().isBefore(from)
        && !event.getStartTime().isAfter(to);
~~~

**Illustrative snippet** inside a method requiring `import Instant`. An event spanning past a boundary is only **selected into the window**; the duration of the portion inside the window must be **clipped** if computing time totals.

### Do Not Sum Parallel Durations into Elapsed Time

Two threads concurrently waiting on I/O for 2 seconds from `t=0` to `t=2s` have a **cumulative wait of 4 seconds**, while wall-clock time elapsed is only 2 seconds. Similarly, multiple GC phase events can describe nested sections. When reporting, explicitly state **cumulative operation time**, **per-event latency**, or **elapsed wall-clock**.

### Combining Request Tracing

JFR does not automatically know every HTTP request ID. If correlation is needed, record a custom event with a **controlled trace ID** or integrate with a tracing system; never write raw `Authorization` headers, passwords, or PII into JFR merely for convenient joining.

## 18. Verifying with the `jfr` CLI

The commands below are JDK tools for reading files without writing a custom Java parser:

~~~bash
jfr summary incident.jfr
jfr print --events jdk.CPULoad incident.jfr
jfr print --events jdk.ExecutionSample incident.jfr
jfr print --events jdk.JavaMonitorEnter incident.jfr
jfr print --events jdk.SocketRead incident.jfr
jfr print --events jdk.GCPhasePause incident.jfr
jfr metadata incident.jfr
~~~

- `jfr summary`: inspect recording span, event types, and event counts.
- `jfr print --events`: inspect data for one type over time.
- `jfr metadata`: look up field names/types when a parser reports missing fields.

**Note:** Newer JDK versions may add commands like `jfr view`, but this Java 11 lesson relies only on capabilities verifiable via `jfr help` on the actual runtime. Do not dump full output containing production paths/hostnames/stacks to public places.

### JDK Mission Control

JDK Mission Control (JMC) is a JFR analysis GUI distributed separately, not bundled by default in every JDK installation. Use it to view **CPU/threads/locks/I/O/GC timelines**, hot methods/call trees, and filter by time range. If Java parser results differ from JMC, verify both are looking at the **exact same file, interval, and event filter**.

## 19. Capturing `.jfr` from a Running JVM with `jcmd`

On a HotSpot JVM allowing attach by an authorized operator:

~~~bash
jcmd -l
jcmd <PID> help JFR.start
jcmd <PID> JFR.start name=Incident299 settings=profile duration=60s filename=/secure/incident299.jfr
~~~

These are **reference commands**, not operations run in production. Choose the right PID/namespace, duration, quota, and file permissions.

If a recording is already running:

~~~bash
jcmd <PID> JFR.check
jcmd <PID> JFR.dump name=ExistingRecording filename=/secure/snapshot.jfr
~~~

Taking a snapshot does not necessarily stop the original recording. Do not enable overlapping `profile` recordings unnecessarily; it can increase overhead/disk usage. In Kubernetes, the target JVM's PID and filesystem paths may differ from the host shell.

## 20. Investigation Workflows Across the Four Pillars

### A. High CPU

1. Read `CPULoad` within the CPU spike time window; compare with OS/container CPU.
2. Read `ExecutionSample`/`ThreadCPULoad`, grouped by thread and full call paths.
3. Check GC/JIT/native threads since they also use CPU.
4. Cross-check throughput and request volume.
5. Optimize the hot path with a clear hypothesis; re-measure CPU, throughput, and p95/p99.

**Wrong:** claiming a method accounts for 60% of request latency just because it accounts for 60% of CPU samples.

### B. High p99 Yet Low CPU

1. Look for `SocketRead`, `FileRead`, `ThreadPark`, and `JavaMonitorEnter` overlapping the window.
2. Inspect duration/max, stack, request role, and threshold.
3. Check pools, queues, downstream tracing, and lock ownership.
4. Do not treat a normal `ThreadPark` of an idle worker as a deadlock.
5. Fix timeouts/backpressure/lock granularity or downstream issues and re-measure.

### C. Rising GC Pauses

1. Compare `GCPhasePause` against latency timestamps.
2. Check `GarbageCollection` count/name/cause per schema.
3. Inspect `GCHeapSummary` after-GC heap and allocation pressure.
4. Avoid double-counting nested pause phases.
5. Compare after the fix under the same workload; if a retained leak is suspected, use a heap dump.

### D. High I/O Bytes While Latency Looks Normal

1. Determine whether the target bottleneck is bandwidth or latency.
2. Group `FileWrite`/`SocketWrite` bytes/operation; check thresholds.
3. Compare network/disk metrics and tracing.
4. Do not conclude "optimize I/O" merely because event counts are high; the application may be doing required work.
5. Change only after selecting a user-impacting metric.

## 21. Anti-Patterns and JFR Reading Mistakes

| Wrong | Why It Is Wrong | Right Approach |
| --- | --- | --- |
| Reading `.jfr` with `Files.readString` | It is a binary format | `RecordingFile`/`jfr`/JMC |
| `readAllEvents` on large files | Retains too many objects | Streaming aggregates |
| Reading fields without checking `hasField` | Schema missing/different | Safe typed access, metadata |
| Assuming stack is always present | `StackTrace` can be null | Null check |
| `ExecutionSample` count equals method calls | Sampling is not instrumentation count | Call it sample count |
| CPU samples measure network waits | Sleeping/waiting threads are rarely sampled | I/O/park/tracing |
| Every `ThreadPark` is a deadlock | Parks can be valid | Inspect thread role and ownership |
| Every monitor acquisition emits `JavaMonitorEnter` | Threshold records only qualifying contention | State the threshold |
| Long `SocketRead` proves network failure | Could be peer/app/proxy/long-poll | Downstream metrics/traces |
| Sum of event bytes equals total traffic | Fast events are filtered out | Call it "Bytes observed" |
| `GarbageCollection.duration` equals STW | Concurrent GC phases | `GCPhasePause` |
| Summing nested GC pause events | Double-counting | Select the right event level |
| One high `heapUsed` is a leak | Lacks trend and references | After-GC trend + heap dump |
| 0 events = 0 activity | Missing/disabled/threshold | Report unavailable / state settings |
| Skipping time-window filter | Baseline obscures incident | Interval and correlation |
| Summing parallel durations | Wrong elapsed latency | Distinguish cumulative vs. wall time |
| Enabling threshold=0 indefinitely | High overhead/volume | Measure for bounded intervals |
| Logging raw paths/hosts/tokens | Data exposure | Aggregation/redaction |
| Treating demo output as fixed numbers | Event counts fluctuate | Assert only fixture checkpoints |
| Calling `System.gc()` to fix a leak | Does not free retained references | Use in tests only |

## 22. Security and Storage

JFR can contain class, method, and thread names, stacks, paths, hosts, JVM settings, and custom fields. You should:

- Capture only on approved processes/incidents.
- Use directories with ACLs, encryption, and retention; do not place files under a web root.
- Do not upload raw `.jfr` files to public issue trackers/chats.
- Do not put tokens, credentials, or PII into custom events.
- Bound `duration`/`maxsize`/`maxage` and disk quotas.
- Record JDK build, GC algorithm, PID, time zone, and settings with the report.
- When sharing data, export summaries stripped of sensitive paths/hosts/identifiers.
- Delete recordings per policy after analysis.

## 23. Testing Matrix

| Test | Expectation |
| --- | --- |
| Valid JFR | `RecordingFile` reads cleanly without exception |
| Malformed file | Reports clear error; do not treat as valid 0 events |
| Four checkpoints | Fixture records/counts exactly `4` |
| CPU load event enabled | Access fields when `hasField` holds |
| CPU sample without stack | Parser does not throw NPE |
| CPU sample with top frame | Groups by method symbol |
| Contention test | Monitor events when threshold permits |
| Normal park | Not labeled as deadlock |
| File write/read | Counts recorded I/O events |
| Socket I/O from test server | Separates read/write and bytes |
| GC enabled | Distinguishes collection/pause |
| GC disabled | Test does not assert mandatory count |
| Different `GCHeapSummary` schema | Gracefully handles missing fields |
| Out-of-window events | Filters time overlap accurately |
| Two threads waiting in parallel | Does not treat sum as elapsed |
| Very large JFR | Streaming memory usage stays bounded |
| JDK upgrade | Parser still handles optional fields |
| Recording missing event type | Does not silently default metric to 0 |
| Sensitive metadata | Report does not leak raw paths/hosts |

## 24. Review Checklist

- [ ] Read `RecordingFile` in streaming mode and close the file properly.
- [ ] Classify by event type name; do not rely on file ordering.
- [ ] Check `hasField`, null stacks, and data types.
- [ ] Report CPU load and CPU sample count as two distinct metrics.
- [ ] Compute top methods from samples without inferring method invocations.
- [ ] Distinguish lock events among monitor enter, wait, park, and sleep.
- [ ] Do not conclude deadlock from a single park/monitor event.
- [ ] Label I/O counts/bytes as **recorded events**, not all operations.
- [ ] Do not confuse GC collection duration with STW pause.
- [ ] Do not sum nested GC pause levels multiple times.
- [ ] Include time window, baseline, JDK/version, settings, and threshold.
- [ ] Do not confuse duration sum with elapsed latency.
- [ ] Use tracing/metrics to validate causal hypotheses.
- [ ] Enforce security/redaction and retention for files.
- [ ] Demo code compiles with Java 11 and uses no APIs exclusive to newer JDKs.
- [ ] QA does not hardcode built-in event counts that depend on workload.
- [ ] Re-verify after upgrading JDK/collector.

## 25. Self-Check Questions

**Question 1.** A file has 300 `jdk.ExecutionSample` events; does that mean the method was called 300 times?

**No.** Those are **300 stack samples**. Separate instrumentation is required to count calls.

**Question 2.** How do `jdk.CPULoad` and `jdk.ExecutionSample` differ?

**CPULoad** is CPU utilization over time intervals; **ExecutionSample** is a stack sampled while a thread executes.

**Question 3.** Why doesn't the absence of `FileRead` prove the app never read files?

Because **the event may be disabled, threshold too high, operations too fast, or the recording window did not cover it**.

**Question 4.** Are `JavaMonitorEnter` and `ThreadPark` the same?

**No.** One relates to waiting for monitor acquisition, the other to thread parking; both require analyzing stacks/roles.

**Question 5.** Does a slow `SocketRead` prove the Internet is slow?

**No.** It could be the peer, proxy, application scheduling, or long-polling. Downstream telemetry is needed.

**Question 6.** Two parallel socket reads of 2 seconds each mean 4 seconds of wall-clock time?

**No.** Cumulative operation wait is 4 seconds; elapsed time can be just 2 seconds.

**Question 7.** Is `jdk.GarbageCollection.duration` the time the application was completely paused?

**Not necessarily.** With concurrent collectors, inspect `jdk.GCPhasePause`.

**Question 8.** Is high heap after one GC enough to prove a leak?

**No.** Check the post-GC trend under comparable workloads and inspect object retention with a heap dump when needed.

**Question 9.** Does `getStackTrace() == null` mean the file is corrupted?

**No.** The event may not capture stacks or stack tracing may be disabled.

**Question 10.** Why is `hasField` important when reading files from different JDKs?

**Schemas can differ/change.** Parsers must avoid assuming all events share identical fields.

**Question 11.** Should a metric with no events be reported as 0% CPU?

**No.** "No data" and "CPU measured at 0%" are two different situations.

**Question 12.** Is a 200 ms `JavaMonitorEnter` coinciding with a spike enough to prove it caused the entire p99?

**Not yet.** You must prove the same request/thread and compare other sources.

## 26. Current Official Documentation

1. [Java SE 11 — `RecordingFile`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): `hasMoreEvents/readEvent` and JFR streaming.
2. [Java SE 11 — `RecordedEvent`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): timestamp, duration, stack trace, thread, event type.
3. [Java SE 11 — `RecordedObject`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html): `hasField`, typed getters, schema caveats.
4. [Java SE 11 — `RecordedStackTrace`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedStackTrace.html), [`RecordedFrame`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedFrame.html): reading stack samples.
5. [Java SE 11 — `Recording`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html), [`EventSettings`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): configuring events/thresholds/periods.
6. [Java SE 11 — JFR Package Summary](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/package-summary.html): event settings and APIs.
7. [Oracle JDK 26 — Troubleshoot Performance Issues Using JFR](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshoot-performance-issues-using-jfr.html): CPU, synchronization, I/O, GC, threshold, and sampling caveats.
8. [Oracle JDK 26 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/26/troubleshoot/diagnostic-tools.html): Flight Recorder and JMC.
9. [Oracle JDK 25 — jfr Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): `jfr print`, `summary`, `metadata`; check `jfr help` for Java 11 runtime.
10. [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): JFR integration into OpenJDK.
11. [OpenJDK JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349): `RecordingStream` added after Java 11 (JDK 14); **do not confuse with the `RecordingFile` file-reading API already in Java 11**.
12. [JDK Mission Control](https://openjdk.org/projects/jmc/): JFR analysis GUI, requiring separate installation if absent from the environment.

**Remember:** Properly reading JFR recordings means **analyzing events over time**. `CPULoad`/`ExecutionSample` help find CPU load and hot code; `JavaMonitorEnter`/`ThreadPark` suggest contention/waiting; `FileRead`/`SocketRead` give I/O clues; `GarbageCollection`/`GCPhasePause`/`GCHeapSummary` cover GC and heap. Use `RecordingFile`, check schemas, explicitly state time windows and thresholds, do not turn samples into calls or cumulative durations into wall-clock elapsed time. Conclusions become solid only when cross-checked against metrics/tracing and re-measured after a fix.
