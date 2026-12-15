# Flight Recorder: Event Model and Continuous Recordings with Controlled Overhead (Java 11)

## 1. Lesson Objectives and Scope

**JDK Flight Recorder (JFR)** is a mechanism for collecting structured events from the JVM, Java libraries, and applications. It helps investigate high CPU usage, GC pauses, lock contention, I/O latency, and intermittent issues. Since **Java 11**, JFR has been integrated into OpenJDK under **JEP 328**, and JFR's foundational concepts continue to be used in modern JDKs.

The objectives of **“Event Model and Continuous Recordings with Controlled Overhead”** consist of two parts:

1. Understand the **event model**: event type, event instance, timestamp, duration, thread, stack trace, fields, event settings, and consumer.
2. Design a **continuous recording**: long-running recording with lightweight configuration, rolling retention on disk, `maxage`/`maxsize` limits, dumping snapshots when needed, and analyzing without exceeding CPU, heap, and storage budgets.

After this lesson, you will know how to operate JFR with `jcmd`/`jfr`, create custom events using `jdk.jfr.Event`, record/read `.jfr` files on **Java 11**, analyze the trade-offs between `default` and `profile`, and test overhead, privacy, and retention.

**Compatibility note:** `jdk.jfr.Recording`, `Event`, `EventSettings`, and `jdk.jfr.consumer.RecordingFile` are available in Java 11. `RecordingStream`/JFR Event Streaming was added in **JDK 14 (JEP 349)**; do not copy that code into projects requiring `javac --release 11`. Flags for older JDK versions requiring "unlock commercial features" are not the current implementation approach for JDK 11+.

## 2. Event, Recording, and Dump Are Not the Same Thing

| Term | Meaning | Example |
| --- | --- | --- |
| **Event type** | Schema defining a type of event | `jdk.CPULoad`, `jdk.JavaMonitorEnter`, `example.SyncOperation` |
| **Event instance** | A single recorded occurrence | A GC cycle, a socket read, an application transaction |
| **Event field** | Typed data inside an event | `duration`, `eventThread`, operation code, byte count |
| **Event settings** | Collection rules per event type | `enabled`, `threshold`, `period`, `stackTrace` |
| **Recording** | Event collection session with configuration and retention | `name=service-continuous` |
| **JFR repository** | Buffers/chunks used for collection, optionally stored on disk | Recent chunks in a rolling window |
| **Dump** | Exporting currently retained data into a `.jfr` file | `incident.jfr` |
| **Consumer** | Tool for reading/analyzing events | `jfr print`, JDK Mission Control, `RecordingFile` |

A JFR event is not like a `logger.info` line. It contains structured information and metadata for querying by event type, time, thread, duration, and stack trace. An exported `.jfr` file may contain **many event types**; do not assume every data record was emitted by application code.

### Data Model

```text
JVM / JDK / application
          |
   event instances
  (type + fields + time)
          |
 enabled? threshold? period?
          |
    JFR buffer/chunks
          |
   running recording
  + maxage / maxsize
          |
    JFR.dump snapshot
          |
       .jfr file
          |
  jfr / JMC / RecordingFile
```

**Continuous recording** means a recording can run long-term; it does **not** mean endlessly appending every event into one gigantic file. When using a disk repository and retention, JFR discards older chunks to retain the most recent history window.

## 3. Event Types and How to Read Them

An event can have the following fields:

- **Event type name**, defined by the JDK or declared by the application with `@Name`.
- **Start time** and **duration** if measuring a time interval.
- **Thread** emitting the event and execution/stack trace information if configured to collect.
- **Fields** specific to the event: byte count, GC cause, operation code, I/O component.
- **Metadata** such as `@Label`, `@Description`, `@Category`, and measurement units, for analysis tools.

There are semantic groups:

| Kind | Example | What Not to Infer |
| --- | --- | --- |
| **Instant** | Application event `commit()` at a point in time | Does not necessarily measure a useful duration |
| **Duration** | A monitor enter or custom operation `begin()/end()` | Not every occurrence is recorded when a threshold is set |
| **Periodic** | `jdk.CPULoad` at intervals | Not one event per application operation |
| **Sampled** | `jdk.ExecutionSample` | Sample count **does not equal** actual method call count |
| **JVM state** | GC, JVM information, thread events | Field/event availability depends on runtime and settings |

Examples of commonly useful JDK events:

| Event | Investigation Question | Notes |
| --- | --- | --- |
| `jdk.CPULoad` | Did JVM/machine CPU increase? | Periodic statistics; does not directly identify hot methods |
| `jdk.ExecutionSample` | Which stacks frequently appear during sampling? | Sampling; does not count exact invocations |
| `jdk.GarbageCollection` | Were there many GCs or GC windows overlapping the incident? | Cross-reference with additional heap/GC events |
| `jdk.JavaMonitorEnter` | Did lock contention cause long waits? | Threshold may omit short waits |
| `jdk.ThreadPark` | Where are threads waiting/parked? | Park does not automatically mean deadlock |
| `jdk.SocketRead`, `jdk.SocketWrite` | Was network I/O slow or transferring many bytes? | Endpoints/stacks may contain sensitive metadata |
| `jdk.FileRead`, `jdk.FileWrite` | Where is file I/O bottlenecked? | File paths may be data that needs protection |
| `jdk.ObjectAllocationInNewTLAB` | Allocation activity inside TLAB? | Does not replace counting every object allocation |

The event set, field names, and default settings can vary by **JDK version, vendor, and workload**. Before writing queries or concluding "no issue," verify whether that event was enabled and actually present in the file.

### How to Interpret the Event Timeline

Suppose HTTP requests are slow at 10:02. A JFR file has `jdk.JavaMonitorEnter` events around that time while CPU is not very high. That suggests **lock contention**, but does not prove the root cause of every slow request. You must correlate duration, stacks, threads, related GC/I/O events, and metrics/logs/traces.

**Absence of events ≠ absence of activity**: an event may be disabled, below the threshold, outside the sampling window, evicted from rolling retention, or dropped due to data pressure. JFR supports statistical/performance analysis; it is **not an "exactly once" audit store for every transaction**.

## 4. Continuous Recording and Rolling Retention

When a rare incident occurs, enabling a profiler *after* the incident is often too late. An always-on recording keeps a recent window of history ready to be dumped when an alert fires.

Example of an illustrative policy:

```text
Recording name: service-continuous
Event settings: default
Disk repository: true
Max age:        30 minutes
Max size:       256 MiB
Incident dump:  /var/secure-jfr/incident.jfr
```

These are not mandatory parameters. Choose them based on volume capacity, acceptable overhead, how far back before an alert you need to look, and the event emission rate of the **real application**.

### What Do `maxage` and `maxsize` Control?

- **`maxage=30m`:** data retained for more than 30 minutes in the disk repository is cleaned up according to the retention mechanism.
- **`maxsize=256m`:** limits the size of data retained in the repository; JFR discards older chunks to make room for new chunks.
- If events spike and hit `maxsize` early, history may only cover **a few minutes** even with `maxage=30m`.
- If the event rate is low, chunks that are too old are still purged by `maxage` even if `maxsize` has not been reached.
- Limits depend on **chunk rotation**; do not treat them as an exact byte-level ceiling at every instant.
- `.jfr` files **already dumped elsewhere** have their own retention; `maxsize` does not automatically delete those snapshots.
- `maxage/maxsize` **do not control how many events are generated** and do not set a hard limit on CPU/heap used by instrumentation code.

With `disk=true`, the recording writes data to the JFR disk repository to keep a relatively long history. With `disk=false`, data stays mainly in memory buffers with a finite retention range; do not treat it as an on-disk circular log capable of preserving hours of history. `maxage/maxsize` limits are designed for disk repository data.

### Controlled Overhead ≠ Free

JFR is designed for **low overhead** and is suitable for many production workloads, but overhead varies with settings and load. Event frequency, thresholds, stack traces, field sizes, number of concurrent recordings, and disk speed all have an impact. Do not quote a figure like "JFR always adds 1% CPU" as a guarantee. Measure tail latency and throughput under a representative workload.

## 5. Operating JFR with `jcmd` on Java 11

`jcmd` is a JDK tool for interacting with a running JVM; JDK 11 supports `JFR.start`, `JFR.check`, `JFR.dump`, and `JFR.stop`. They require appropriate OS permissions and attach conditions for the target process; `12345` below is an **illustrative PID** and must be replaced with the actual PID.

### 5.1. Verify the JVM and Command Syntax

```bash
jcmd -l
jcmd 12345 help JFR.start
```

`jcmd -l` displays processes observable by the runner. Do not assume it will see every JVM inside containers. `help JFR.start` retrieves the parameters supported by the **actual runtime**; this is useful when upgrading vendors/JDKs.

### 5.2. Start a Rolling Recording

```bash
jcmd 12345 JFR.start name=service-continuous settings=default disk=true maxage=30m maxsize=256m
```

**Meaning:**

- `name`: assigns a name to distinguish multiple recordings.
- `settings=default`: uses the JDK's `default.jfc` preset.
- `disk=true`: enables the disk repository.
- `maxage=30m`, `maxsize=256m`: retention for recent data.
- Omitting `duration`: the session can run until explicitly stopped or the JVM exits.

If your organization does not allow attaching to production JVMs, use the startup option in Section 6 or an approved operational procedure. Do not escalate privileges arbitrarily.

### 5.3. Check and Dump While the Recording Is Still Running

```bash
jcmd 12345 JFR.check name=service-continuous
jcmd 12345 JFR.dump name=service-continuous filename=/var/secure-jfr/incident.jfr
```

`JFR.dump` **exports a snapshot**; it does not mean stopping the running recording. The recording can continue retaining new chunks so you can inspect post-incident events as well. The dump file is written by the **target JVM** using that process's path/permissions; use an absolute path, a non-public directory, and ensure sufficient storage remains.

### 5.4. Stop When No Longer Needed

```bash
jcmd 12345 JFR.stop name=service-continuous
```

When stopped, the recording stops collecting data. If you want to preserve evidence, dump first or use an on-stop file export policy according to JDK documentation. Do not create multiple recordings with the same name or different settings without checking `JFR.check`; cumulative effects can increase data volume and overhead.

## 6. Enabling JFR at JVM Startup

Java 11 supports `-XX:StartFlightRecording`:

```bash
java -XX:StartFlightRecording=name=always-on,settings=default,disk=true,maxage=30m,maxsize=256m -jar service.jar
```

`service.jar` is your real application JAR and is **not included with this lesson**. The startup approach is suitable when you want to capture events during startup or cannot use `jcmd` attach. Java 11 JFR does not need the "unlock commercial" flags from older JDKs; do not follow those outdated instructions.

For containers/Kubernetes:

1. Ensure `jdk.jfr` is present in the JDK image; custom `jlink` images might omit the module.
2. Verify permissions to create repository files/chunks and dumps.
3. Choose an appropriate disk quota and monitor disk pressure.
4. Have a way to retain/export snapshots when a pod is replaced or restarted.
5. Protect file read permissions and retention; JFR may contain sensitive operational data.
6. Test the impact on CPU/latency under real resource limits, not just on a laptop.

## 7. `default`, `profile`, and Custom `.jfc` Presets

| Preset | When to Use | What to Watch Out For |
| --- | --- | --- |
| `default` | Always-on/continuous, establishing a low-overhead baseline | Each JDK has specific events/settings; do not treat as immutable |
| `profile` | Deep investigation over a short time window | Can increase event rate, stack traces, and overhead |
| Custom `.jfc` | Selecting exact events/thresholds/periods/stack traces for the system | Must review settings after each JDK upgrade |

Example of a 2-minute intensive recording:

```bash
jcmd 12345 JFR.start name=short-profile settings=profile duration=2m filename=/var/secure-jfr/profile.jfr
```

This is an **operational example**, not a command to run without real permissions and paths. Do not leave `profile` running indefinitely in production without measuring its impact. Many JDKs include `default.jfc` and `profile.jfc` in `$JAVA_HOME/lib/jfr`; event settings syntax can vary across JDKs, so inspect the files of the deployed runtime.

## 8. Event-Level Cost Controls

`jdk.jfr.EventSettings` provides the following options:

| Setting | Meaning | Tuning Example |
| --- | --- | --- |
| `enabled` | Enable or disable an event type | Enable when the data has investigative value |
| `threshold` | Minimum duration threshold for an event to be recorded | Record lock waits over 10 ms instead of every occurrence |
| `period` | Interval for periodic events if the type supports it | CPU load every second |
| `stackTrace` | Save stack trace when emitting the event | Enable only if needed to identify the call site |

Example **Java 11 snippet**:

```java
recording.enable("jdk.CPULoad")
        .withPeriod(Duration.ofSeconds(1));

recording.enable("jdk.FileRead")
        .withThreshold(Duration.ofMillis(10))
        .withoutStackTrace();
```

This snippet requires a `Recording recording` instance and `java.time.Duration`; it does not run standalone. Not every event has `period` or `threshold` semantics. A 10 ms threshold is only illustrative, not a universal recommendation for every workload.

### Common Misconceptions About Overhead

- `threshold=0` can record many very short duration events, inflating file size.
- `period` is intended for **periodic events**; it does not automatically turn every `Event.commit()` on a hot path into statistically accurate sampling.
- `stackTrace=false` saves the cost of capturing stacks, but creating and recording the event still incurs overhead.
- `maxsize` only manages **retained data volume**; it does not reduce the cost of writing/serializing events in the first place.
- An event with a large `String` field or building `JSON` every time also incurs CPU/heap cost outside JFR overhead.

**Tuning order:** select necessary event types → set sensible thresholds/periods → enable stack traces selectively → keep metadata fields small → configure rolling retention → benchmark and monitor in practice.

## 9. Standalone Java 11 Program: Custom Event, Bounded Recording, Reading Back `.jfr`

The code below uses `jdk.jfr.Event`/`Recording` to record 3 custom events, set a data retention policy, stop and dump the recording, and then use `jdk.jfr.consumer.RecordingFile` to **read event by event**. The code does not use JDK 14+ `RecordingStream` and requires no server or network.

The program was verified by **compiling with `javac --release 11` and running on OpenJDK 24**, printing the exact values shown below. Create **`JfrContinuousDemo.java`**:

```java
import jdk.jfr.*;
import jdk.jfr.consumer.*;
import java.nio.file.*;
import java.time.Duration;

public class JfrContinuousDemo {

    @Name("lesson.DemoOperation")
    @Label("Demo Operation")
    @Category({"Application", "Operations"})
    public static class OperationEvent extends Event {
        @Label("Operation")
        public String operation;

        @Label("Units")
        public int units;
    }

    public static void main(String[] args) throws Exception {
        if (!FlightRecorder.isAvailable()) {
            System.out.println("jfr_available=false");
            return;
        }

        Path dump = Files.createTempFile("jfr-lesson-", ".jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.setName("demo-bounded");
                recording.setToDisk(true);
                recording.setMaxAge(Duration.ofMinutes(5));
                recording.setMaxSize(32L * 1024 * 1024);

                recording.enable(OperationEvent.class)
                        .withoutThreshold()
                        .withoutStackTrace();

                recording.start();
                for (int i = 1; i <= 3; i++) {
                    OperationEvent event = new OperationEvent();
                    event.operation = "process";
                    event.units = i;
                    event.begin();
                    event.commit();
                }
                recording.stop();
                recording.dump(dump);
            }

            int found = 0;
            int sum = 0;
            try (RecordingFile events = new RecordingFile(dump)) {
                while (events.hasMoreEvents()) {
                    RecordedEvent e = events.readEvent();
                    if ("lesson.DemoOperation".equals(
                            e.getEventType().getName())) {
                        if (!"process".equals(e.getString("operation"))) {
                            throw new AssertionError("Operation mismatch");
                        }
                        found++;
                        sum += e.getInt("units");
                    }
                }
            }

            System.out.println("custom_events=" + found);
            System.out.println("units_sum=" + sum);
            System.out.println("verified=" + (found == 3 && sum == 6));
        } finally {
            Files.deleteIfExists(dump);
        }
    }
}
```

Compile/run commands on a JDK 11+ with the JFR module:

```bash
javac --release 11 -encoding UTF-8 JfrContinuousDemo.java
java JfrContinuousDemo
```

**Expected output when JFR is available:**

```text
custom_events=3
units_sum=6
verified=true
```

**Component-by-component explanation:**

1. `@Name("lesson.DemoOperation")` creates a stable type name; `@Label`/`@Category` provide display metadata.
2. `OperationEvent` has two fields: a fixed operation code `"process"` and the number `units`. Do not record request bodies, bearer tokens, or personal data.
3. `recording.enable(OperationEvent.class)` enables only the test's event type; `withoutThreshold()` intentionally prevents very short events from being filtered out; `withoutStackTrace()` reduces unnecessary data.
4. `setToDisk(true)` and `setMaxAge`/`setMaxSize` limits illustrate rolling retention; the example runs briefly and does not claim to benchmark a multi-day recording.
5. Each `event.begin()/event.commit()` emits one event; the three `units` values are 1, 2, 3 respectively.
6. `recording.stop()` ends collection; `recording.dump(dump)` creates the temporary snapshot file.
7. `RecordingFile` reads sequentially; it counts only events named `lesson.DemoOperation`. A file can contain many other JDK events, so do not use the total count of all events for verification.
8. Sum `1+2+3=6`; the output prints no timestamps or variable paths, making it deterministic.
9. `try-with-resources` closes the Recording/RecordingFile objects; `Files.deleteIfExists` cleans up the lesson's temporary file. Real incident files need safe retention rather than immediate deletion.
10. `FlightRecorder.isAvailable()` checks availability. If a custom runtime lacks the `jdk.jfr` module entirely, the program must be run on an image that includes the module; this guard does not replace proper module packaging.

**Important note:** `withoutThreshold()` in the demo is for verifying that all 3 events are counted; it is **not** a default setting to use for high-frequency events in production. `setMaxSize(32 MiB)` manages the repository, not the exact disk usage of already-dumped snapshots.

## 10. Emitting Custom Events in Business Code

A custom event can be used to record the processing time of an operation with a threshold, such as keeping events only when exceeding 20 ms. Design events to be **small**, with a stable schema, and containing no secret data.

Example snippet for an already-declared `MyOperationEvent extends Event` class:

```java
MyOperationEvent event = new MyOperationEvent();
event.begin();
try {
    processRequest();
} finally {
    event.end();
    if (event.shouldCommit()) {
        event.operationCode = "sync";
        event.commit();
    }
}
```

This is a **snippet** requiring your own definition of `MyOperationEvent`, `operationCode`, and `processRequest()`; it is not a complete program. Calling `shouldCommit()` avoids gathering expensive fields if the event is disabled or did not exceed the threshold. If the custom event is disabled, do not alter `processRequest()` business logic; JFR is purely instrumentation.

### How Does `Event.isEnabled()` Differ from `shouldCommit()`?

- `isEnabled()` answers whether the event type is enabled for collection at the time of the call.
- `shouldCommit()` checks whether the current event satisfies recording conditions (such as the duration threshold).
- An enabled event can still **not** be retained due to the threshold.
- Do not serialize an entire payload to compute fields before checking `shouldCommit()`; when data is expensive to construct, measure time first, collect only permitted metadata if needed, and keep business logic accurate.

## 11. Analyzing Snapshots with `jfr`, `RecordingFile`, and JMC

With an exported snapshot file:

```bash
jfr summary /var/secure-jfr/incident.jfr
jfr print --events jdk.CPULoad /var/secure-jfr/incident.jfr
```

`jfr summary` gives an overview of event types/counts in the file, and `jfr print` displays individual events matching filters. If the file contains the custom event from the example:

```bash
jfr print --events lesson.DemoOperation /var/secure-jfr/incident.jfr
```

**The `JfrContinuousDemo` example deletes its temporary file automatically**, so the read command above must point to a file you retained from another run. Do not expect `lesson.DemoOperation` in a recording where that demo code was never executed.

**JDK Mission Control (JMC)** provides a UI for analyzing CPU/GC/locks/I/O timelines and diagnostic rules. JMC can be installed separately; a container JDK does not necessarily include GUI tools.

Reading with the Java 11 API:

```java
try (RecordingFile file = new RecordingFile(pathToJfr)) {
    while (file.hasMoreEvents()) {
        RecordedEvent event = file.readEvent();
        if ("jdk.CPULoad".equals(event.getEventType().getName())) {
            // Process fields present in the actual runtime schema.
        }
    }
}
```

This is a **snippet** requiring `Path pathToJfr`, imports for `jdk.jfr.consumer.RecordingFile`/`RecordedEvent`, and `IOException` handling. Do not use `RecordingFile.readAllEvents(path)` for large files: the Java 11 Javadoc states this method is for simple cases and is **not** designed to load huge recordings into memory. The Javadoc also recommends reading JFR files only from **trusted sources**.

## 12. Choosing Events by Investigation Need

| Need | Suggested Event/Setting | Avoid |
| --- | --- | --- |
| Find CPU hot paths | `jdk.ExecutionSample`, CPU load | Treating samples as exact method invocation counts |
| Disruptive GC | `jdk.GarbageCollection` and relevant GC events | Concluding from a single pause alone |
| Threads waiting on locks | `jdk.JavaMonitorEnter`, `jdk.ThreadPark` | `threshold=0` for all events in production without measuring |
| Slow file/network I/O | `jdk.FileRead`, `jdk.SocketRead` | Capturing every tiny I/O operation with stack traces |
| Slow business operations | Custom duration event with operation code | Putting JSON bodies, emails, or tokens into events |
| Rare incidents | Always-on `default` with disk rolling | Turning on `profile` only after old data is already lost |
| Deep investigation at a specific time | Short `profile`/custom recording | Enabling indefinitely with unbounded dump files |

**There is no universal preset for every workload.** An I/O-bound backend service and a CPU-bound batch job may need different event types, thresholds, and retention windows.

### Retention Budget Example

Suppose `maxsize=256 MiB`, `maxage=30 minutes`. When event volume reaches 32 MiB/minute during peak load, the repository may retain only about the **most recent 8 minutes** before discarding old chunks, regardless of `maxage` being 30 minutes. This is a conceptual estimate, **not** a JFR-guaranteed metric; actual behavior also depends on chunk sizes, buffers, and runtime.

To actually retain a full 30 minutes, you must measure bytes/minute and choose an appropriate maxsize/volume margin. The `maxage` limit is a **maximum duration**, not a minimum guarantee.

## 13. CPU, Heap, Disk, and Stack Trace Costs

Factors that increase overhead:

- Committing custom events on every hot loop iteration, especially hundreds of thousands to millions of times per second.
- Setting thresholds too low, causing many duration events to be retained.
- Enabling stack traces on every high-frequency event.
- Using `profile` or detailed allocation events for too long.
- Building huge `String`s or serializing JSON/request objects on every write.
- Writing many large dumps continuously while the disk is already overloaded.
- Opening multiple recordings with overlapping/different settings without measuring combined overhead.

**Layered strategy:**

1. **Reduce event count:** enable only needed types and use appropriate thresholds/periods.
2. **Reduce per-event cost:** disable stack traces when only counts/metrics are needed, keep field schemas small, check `isEnabled`/`shouldCommit` to avoid computing expensive fields.
3. **Reduce retained bytes:** set `maxage`/`maxsize` for the disk repository.
4. **Reduce exported bytes:** rate-limit and enforce retention on `.jfr` dumps.
5. **Measure real impact:** benchmark baseline vs default vs profile, paying attention to throughput and **p95/p99 latency**, CPU, memory, disk, and GC.

Do not interpret `disk=true` as synchronous `fsync` writes to a file for **every single event**, and do not use JFR as a replacement for a transactional audit store. Some events may be missing due to configuration, sampling, thresholds, retention, or resource conditions.

## 14. Protecting Sensitive Data in JFR

A `.jfr` file can contain class/method/stack trace names, thread names, file paths, network addresses, and environment info. If an application writes `Authorization` headers, cookies, API keys, emails, phone numbers, or request bodies into custom events, those secrets can be **exported into snapshot files** and copied to analyst machines, tickets, or storage.

Principles:

1. Use an **allowlist of fields**: enum-based operation codes, status codes, elapsed duration, byte counts (if permitted); never serialize raw business objects.
2. Never record tokens, keys, passwords, session IDs, raw URL queries, or payloads containing PII.
3. Never use a bearer token as a correlation ID.
4. Restrict `jcmd`/dump file permissions under a least-privilege policy.
5. Store `.jfr` files in protected directories with encryption and proper retention; never expose file URLs publicly.
6. Protect files during transfer to JMC/analyzers; audit systems storing copies.
7. Before sharing files externally, review which events/fields and stack traces might disclose secrets.
8. Parse recordings only from trusted sources, capping size and CPU usage of the consumer tool.

The fact that JFR is not a text log and secrets may be harder to see at a glance does **not** mean the file is safe to share indiscriminately. Apply security policies equivalent to other sensitive diagnostic artifacts.

## 15. How JFR Differs from Metrics, Logs, and Tracing

| Tool | Strengths | Limitations |
| --- | --- | --- |
| Metrics | SLOs, error rates, latency percentiles, throughput over time | Little call-stack detail |
| Logs | Business events, error codes, selected business operations | Hard to record full JVM performance while staying lightweight |
| Distributed traces | Correlates spans/requests across multiple services | Does not replace JVM CPU/GC/lock sampling |
| **JFR** | Timeline of JVM/JDK and custom events, stack sampling, contention, I/O | Does not guarantee recording every transaction like an audit log |

JFR is often used to **explain** a spike reported by metrics. For example: metrics show latency spiking at 10:02; dump JFR covering before and after that time, then correlate `JavaMonitorEnter`, GC, CPU load, socket events, and custom operation durations. Never draw conclusions from a single isolated event without context.

## 16. Continuous Recording vs. JDK 14+ JFR Event Streaming

Some online examples use:

```java
RecordingStream stream = new RecordingStream();
stream.enable("jdk.CPULoad");
stream.onEvent("jdk.CPULoad", event -> {
    // Handle event in near real-time.
});
stream.startAsync();
```

This is a **JDK 14+ only snippet**, because `RecordingStream` was introduced with **JEP 349 (JFR Event Streaming)**; it does not exist in Java 11 and will not compile with `--release 11`.

**Java 11 can still record continuously** using `Recording`/`JFR.start`, followed by `JFR.dump` and `RecordingFile` to read snapshots. Do not equate a long-running recording with a callback stream consuming events in real time. If an application has upgraded to a newer JDK, Event Streaming is an additional option to evaluate separately for goals and overhead.

## 17. Pre-Production Test Scenarios

A well-grounded test plan needs at least three baselines:

| Configuration | Test | What to Measure |
| --- | --- | --- |
| No recording | Simulated production load | CPU, p50/p95/p99, throughput, heap, disk |
| `default` + rolling limits | Continuous recording | Additional overhead, bytes/minute, retained history |
| `profile`/custom 2–5 minutes | Detailed investigation | Event count, sampling, stack trace volume, tail latency |

Important tests:

- **Retention:** keep the recording running long enough to hit `maxage`/`maxsize`, dump, and inspect the remaining window.
- **Burst:** spike custom event frequency very high; observe CPU, disk, and event volume.
- **Disk pressure:** near-full volume or unprivileged dump path; ensure alerts and clear handling.
- **JVM restart/container replacement:** assess repository loss risk and snapshot export conditions.
- **Concurrently running recordings:** open multiple recordings and verify combined overhead, not just individual sessions.
- **Custom runtime image:** without `jdk.jfr`, classes/modules may fail to load; test the actual image.
- **Privacy:** inject a secret sentinel into a test request and verify it does **not** appear in custom event schemas/dumps.
- **Large files:** the consumer must read sequentially without holding a `List` of millions of events.
- **Error paths:** recording creation, stop, dump, and cleanup behave properly even on exceptions.
- **Version upgrade:** cross-check event availability, settings, JFR file readers, and JDK vendors.

Every test must specify **workload, warm-up time, iteration count, JVM count, JDK version, and platform**—not just a CPU snapshot from a laptop. Do not turn test-environment overhead numbers into an SLA for all applications.

## 18. Common Mistakes and How to Fix Them

| Mistake | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| Calling JFR a text logger | Loses event schema and timeline | Analyze `.jfr` by type/time |
| Believing JFR always costs a fixed % | Overhead depends on settings/workload | Benchmark before and after |
| Thinking `maxsize` is a CPU limit | Maxsize is retention capacity | Tune event frequency/stacks/thresholds |
| Thinking `maxage=30m` guarantees 30m | Maxsize can evict chunks early | Measure actual retained window |
| Thinking `disk=false` keeps hours of history | Memory buffers are bounded | Use disk rolling if history is needed |
| Assuming every event is recorded without loss | Threshold/sampling/retention drop data | Do not use as an exactly-once audit |
| Setting `threshold=0` on a hot path | Huge event volume | Use a goal-appropriate threshold |
| Using `period` for every custom event | Not all events are periodic | Understand event kinds first |
| Thinking disabling stack traces costs nothing | Commit/fields still have overhead | Reduce rate and field cost |
| Thinking no `jdk.FileRead` means no file reads | Could be disabled or filtered by threshold | Inspect recording settings |
| Recording request bodies/tokens in events | JFR files may be shared | Record only non-sensitive metadata |
| Dumping a new file every second | Causes storage/disk I/O pressure | Limit dump frequency and retention |
| Equating `JFR.dump` with `JFR.stop` | Dump is not stop | Manage them separately |
| Reading huge files with `readAllEvents` | Causes memory spikes/OOME | Iterate event-by-event with `RecordingFile` |
| Assuming Java 11 supports `RecordingStream` | API added in JDK 14 | Use `RecordingFile` on Java 11 |
| Missing `jdk.jfr` in custom `jlink` image | Module stripped during packaging | Include the module in runtime if needed |
| Leaving `.jfr` files unprotected | Leaks host/path/field info | Enforce access controls and safe retention |

## 19. Practice Exercises with Answers

**Exercise 1.** `settings=default`, `maxage=30m`, `maxsize=256m`, yet a dump file only holds 6 minutes out of an hour of activity. Is something broken?

**Answer:** Not necessarily. A high event rate can hit `maxsize` before `maxage` expires; older chunks are evicted. Measure bytes/minute and actual volume.

**Exercise 2.** To find CPU-hot methods, should 200 `jdk.ExecutionSample` events be treated as the method running 200 times?

**Answer:** No. That is sampling. Use it to identify relative hotspots alongside other measurements; do not turn samples into exact invocation counters.

**Exercise 3.** Does `JFR.dump` require stopping an always-on recording?

**Answer:** No. Dump snapshots currently retained data; recording can continue. `JFR.stop` is a separate operation.

**Exercise 4.** Why might `jdk.FileRead` be missing even though you know the service reads files?

**Answer:** The event might be disabled, all reads might be below the threshold, the snapshot file might not cover that time range, or the data may have been evicted. Check settings, period/threshold, and retention.

**Exercise 5.** Does increasing `maxsize` from 256m to 1g make `event.commit()` in a hot loop cheaper?

**Answer:** No. Maxsize changes how much data is kept on disk; it does not reduce frequency/field/stacktrace work at the emission site.

**Exercise 6.** Why does the `RecordingFile` sample code iterate event by event instead of calling `readAllEvents()`?

**Answer:** Sequential reading avoids loading all events of a large file onto the heap; this is the right approach for consumers handling large files safely.

**Exercise 7.** Java 11 cannot find the `RecordingStream` class. How should you fix it?

**Answer:** Event Streaming starts in JDK 14. Use `Recording`/`RecordingFile` in Java 11, or plan a JDK upgrade if near-real-time streaming is required.

**Exercise 8.** A custom event wants to log the HTTP body on errors for easier debugging. Should it?

**Answer:** Not by default. Bodies can contain credentials/PII, and JFR files get dumped and shared. Record operation codes, status, latency, and allowlisted data.

**Exercise 9.** In the demo program, three events have `units` = 1, 2, 3. Why is the result `custom_events=3` and `units_sum=6`?

**Answer:** Because only that event type was enabled, threshold was disabled for the test, only that type was filtered, and 1+2+3 were summed; it does not depend on timestamps or file paths.

## 20. Deployment Checklist

1. Have you verified the JDK/vendor and whether the `jdk.jfr` module is present?
2. Does the recording have a clear goal: CPU, GC, monitor contention, I/O, or custom latency?
3. Does always-on use an appropriate event preset (usually starting with `default`)?
4. Does `profile` have a clear deadline/owner and not run indefinitely?
5. Do event settings control threshold, period, enabled, and stackTrace?
6. Do hot paths avoid serializing unnecessary fields and bound event volume?
7. Is `disk=true` set when history is needed, with `maxage` and `maxsize` measured under real load?
8. Do the disk repository and dump directory have separate quotas/permissions/retention?
9. Have `JFR.check`/`JFR.dump` been tested on the target runtime?
10. Do `.jfr` files avoid secrets/PII and receive protection as sensitive artifacts?
11. Does the consumer read sequentially and accept files only from trusted sources?
12. Have p95/p99 latency, CPU, disk, and heap been compared between baseline and recording?
13. Is there a plan to dump before the rolling window evicts incident data?
14. Are container restarts, disk full, JFR unavailability, and cleanup handled?
15. Are JDK 14+ APIs avoided in Java 11 code, along with legacy options?

## 21. Summary and Official Resources

**Key takeaway:** JFR collects **structured events** with timestamps/fields/optional stack traces; a recording selects which events to capture; **continuous rolling** mode with `maxage`/`maxsize` keeps a recent history window ready to dump during incidents. To keep overhead controlled, tune **event count, per-event cost, retention, and snapshot frequency**, while benchmarking and protecting data.

**Oracle/OpenJDK documentation and current guides:**

- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328) — integrates JFR into OpenJDK 11 with a low-overhead collection goal.
- [Oracle Java SE 11 — `Recording`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html) — start/stop/dump, `setToDisk`, `setMaxAge`, `setMaxSize`.
- [Oracle Java SE 11 — `Event`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html) — `begin`, `end`, `commit`, `isEnabled`, `shouldCommit`.
- [Oracle Java SE 11 — `EventSettings`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventSettings.html) — threshold, period, stack traces.
- [Oracle Java SE 11 — `RecordingFile`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html) — sequential JFR file reading and large-file notes.
- [Oracle Java SE 11 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/11/troubleshoot/diagnostic-tools.html) — `jcmd JFR.start/check/dump/stop` commands.
- [Oracle Java SE 11 — Java launcher](https://docs.oracle.com/en/java/javase/11/tools/java.html) — `-XX:StartFlightRecording` and startup parameters.
- [OpenJDK JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349) — Event Streaming API from JDK 14, not part of Java 11.
- [Dev.java — Introduction to JDK Flight Recorder](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/intro/) — event mechanics and always-on capability.
- [Dev.java — Configuring JDK Flight Recorder](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/configure/) — default/profile and choosing settings.
