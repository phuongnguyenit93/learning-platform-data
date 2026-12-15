# Event, Recording, Chunk, and Repository in Java Flight Recorder (Java 11+)

## 1. Why Does JFR Need All Four Concepts?

**Java Flight Recorder (JFR)** is a monitoring and diagnostic tool integrated into the JVM. With **Java 11**, OpenJDK introduced JFR as an official feature under **JEP 328**. The `jdk.jfr` API lets applications create events, configure recording sessions, and export data. The `jcmd`, `jfr`, and JDK Mission Control tools support operations and analysis.

A JFR data flow can be visualized as follows:

```text
JVM (GC, threads, I/O, CPU samples...)     Application (Event.commit())
             |                                      |
             +------------ EVENT ------------------+
                               |
                     Event settings / filters
                               |
                     JFR buffers / recorder
                               |
             +-----------------+------------------+
             |                                    |
       disk=false                           disk=true
   data stays in buffers          write/rotate CHUNKS in REPOSITORY
             |                                    |
             +-----------------+------------------+
                               |
                   RECORDING: selects events,
                  duration, and retention
                               |
                 dump / setDestination / jcmd
                               |
                         output.jfr
                               |
                      jfr / RecordingFile
```

The four concepts operate at different levels:

| Concept | Definition | Role |
| --- | --- | --- |
| **Event** | A record with a type, timestamp, data fields, and optional duration/stack trace | Observes a phenomenon that occurred |
| **Recording** | A **logical** collection session with an ID, settings, lifecycle, and retention | Decides which events to collect, how long to keep them, and when to export |
| **Chunk** | A **binary JFR** unit of data containing events and auxiliary metadata needed for decoding | Enables storage/rotation, reading, and data assembly |
| **Repository** | A **temporary** store managed by the JVM, holding JFR chunks when writing to disk | Retains history prior to exporting a `.jfr` file |

**Do not confuse them:** `Event.commit()` does not create a separate file; a chunk contains many events; a recording can span multiple chunks; the repository is not the `.jfr` file an operator takes away for analysis. A JVM can run multiple recordings concurrently without needing a completely separate repository per recording.

JFR is an **observability/profiling** system, not a durable audit log. Events can be filtered, dropped under buffer pressure, evicted by time/storage limits, or lost on a crash. Critical business data that must be persisted durably requires an appropriate logging/transactional system.

## 2. Event: Type, Instance, Metadata, and Commit Timing

Java 11 includes `jdk.jfr.Event`, a base class for writing **custom events**; the JDK also provides many built-in event types (GC, threads, I/O, sampling...) depending on version and configuration.

Example declaration:

```java
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

@Name("demo.Step")
@Label("Business Step")
class StepEvent extends Event {
    @Label("Operation")
    String operation;
    @Label("Item Count")
    int items;
}
```

This is an **illustrative class**, without a `main` method. An event instance only becomes a candidate for recording when the application calls `commit()`:

```java
StepEvent e = new StepEvent();
e.operation = "validate";
e.items = 3;
e.begin();
try {
    // Work whose duration is being measured.
} finally {
    e.end();
    e.commit();
}
```

**Mechanics:**

- `new StepEvent()` only creates a Java object; **no record exists in the repository yet**.
- `begin()` marks the start timestamp; `end()` ends the duration. An instant event can call `commit()` without `begin/end`.
- `commit()` asks JFR to write the event into the pipeline, **without guaranteeing** the event is stored if the event type is disabled, the duration does not meet the `threshold`, or buffers lack retention capacity.
- `@Name`, `@Label`, `@Description`, `@Category`, `@Timespan`, etc., are **metadata** that describe and present the event type. They are not a recorded event occurrence.
- Event fields support Java primitives and JFR-supported reference types such as `String`, `Thread`, and `Class`. Fields of array, enum, or arbitrary object types **are not automatically serialized as JFR fields**; design payloads with supported types.

**`isEnabled()`** indicates whether at least one recording has enabled the event type. **`shouldCommit()`** also evaluates threshold/duration, which is useful to avoid gathering expensive fields for an event that will definitely not be recorded:

```java
StepEvent e = new StepEvent();
e.begin();
// ... business operation ...
e.end();
if (e.shouldCommit()) {
    e.operation = "validate"; // Can attach more expensive metadata here.
    e.items = 3;
    e.commit();
}
```

These two snippets are illustrations requiring a context with `StepEvent`; the full runnable program in Section 6 includes the file and run commands. **Do not use JFR to store passwords, access tokens, or plaintext sensitive information**; a recording file can be extracted by diagnostic tools.

### Event Settings: Filtering Before Writing

| Setting | Example | Effect |
| --- | --- | --- |
| `enabled` | `true` / `false` | Enables or disables an event type in a recording |
| `threshold` | `0` / `10 ms` | Retains only events whose duration meets the threshold |
| `stackTrace` | `true` / `false` | Whether to capture a stack trace; affects size/overhead |
| `period` | `20 ms` / `everyChunk` | Emission interval for certain periodic event types |

Java 11 API example:

```java
recording.enable(StepEvent.class)
         .withThreshold(Duration.ofMillis(5))
         .withoutStackTrace();
```

This is an **illustrative snippet** with a `recording` variable of type `Recording` and `Duration` imported. If an event has a 1 ms duration while the threshold is 5 ms, it may not appear in that recording even though `commit()` was called.

An **event type** is not the same as an **event instance**: the `demo.Step` metadata describes the data schema, whereas each `commit()` call can contribute a separate instance if settings allow.

## 3. Recording: Logical Capture Session, Not a File or a Chunk

`jdk.jfr.Recording` implements `AutoCloseable`. When creating a recording, the application can configure **event settings**, name, disk/memory mode, retention age/size, and export behavior. For example:

```java
try (Recording recording = new Recording()) {
    recording.setName("app-diagnostics");
    recording.setToDisk(true);
    recording.enable(StepEvent.class).withThreshold(Duration.ZERO);
    recording.start();
    // Application emits events here.
    recording.stop();
    recording.dump(Path.of("diagnostics.jfr"));
}
```

This snippet illustrates the API (requiring `StepEvent`, imports for `Recording`, `Duration`, `Path`, and checked exception handling). `try-with-resources` ensures resources attached to the recording are released.

**Common lifecycle:**

| State | Meaning |
| --- | --- |
| `NEW` | Newly created recording, not yet started |
| `DELAYED` | `scheduleStart(delay)` called, waiting for the start time |
| `RUNNING` | Actively collecting enabled events |
| `STOPPED` | Collection ended; data may still remain available to dump |
| `CLOSED` | Associated data/resources released |

`start()` begins the recording session; `stop()` stops collection and **the same recording cannot be restarted**. `close()` cleans up resources and makes unexported data unavailable; therefore, dump **before** closing if you want to save it.

**Distinguish key operations:**

- `recording.dump(path)` **exports recording data to a `.jfr` file**. It can be called after the recording has started, **without needing to stop first**; this lets you take snapshots of long-running sessions.
- `recording.setDestination(path)` sets the file to write when the recording **stops**. This is not the repository. Once data is copied successfully, the recording automatically closes per its lifecycle rules.
- `recording.getState()` returns the state; `getId()` and `getName()` help distinguish recordings.
- `recording.setDumpOnExit(true)` enables dumping when the JVM exits under supported conditions; **it does not guarantee complete data on power loss/hard crash**.
- `Recording.getSize()` measures the recording's data in the **disk repository**, not the byte count of all JVM events since startup; for a non-disk recording, the value is 0.

**Multiple recordings can run simultaneously:** for example, a long-running recording using `default.jfc` and a short diagnostic recording using `profile.jfc`. JFR shares an underlying event collection engine, while each recording maintains its own settings and retention logic. Do not assume the JVM must spawn a dedicated thread or separate file containing every event for each recording.

### Event Settings vs. Recording Options

**Event settings** (`enabled`, `threshold`, `stackTrace`, `period`) decide **what data to collect**. **Recording options** (`disk`, `duration`, `maxage`, `maxsize`, `filename`) decide **how to retain, bound, and export** data.

The JDK ships `Configuration.getConfiguration("default")` and `"profile"`: `default` targets low-overhead long-term observation; `profile` is usually more detailed with higher overhead. Do not choose `profile` continuously on every workload without measuring overhead and disk usage.

## 4. Chunk: Unit of Writing/Rotation, Distinct from Recording Boundaries

A **chunk** is a binary JFR unit containing **events, metadata, and the constant pools/auxiliary information** needed for analysis tools to decode it. The JVM transfers data from buffers into chunks and rotates chunks during extended recording.

```text
In disk repository (illustrative):
    chunk A: completed
    chunk B: completed
    chunk C: currently writing
               |
         Recording.dump(...)
               |
               v
       output.jfr may contain
         chunk A + chunk B + ...
```

**Things to remember:**

1. **There is no 1:1 relationship** between an event and a chunk: one chunk holds many events, and multiple recordings can span related periods/chunks.
2. **A `.jfr` file can contain multiple chunks** in chronological order; users do not manually merge each chunk into a file.
3. **Retention usually operates at chunk granularity**: when age or size exceeds limits, the JVM may discard old chunks. Do not infer that `maxage=30m` trims individual events at nanosecond precision.
4. **Chunk size and rotation timing** depend on event volume, JFR options, and implementation; do not write an assertion like "every 12 MB guarantees a chunk of exactly 12 MB."
5. **Unflushed data or unfinished chunks can be lost on crash.** The `jfr assemble` tool can stitch together intact completed chunks; incomplete `.part` files may be skipped. The repository is not a substitute for backups.

In HotSpot, `-XX:FlightRecorderOptions=maxchunksize=...` tunes **chunk size**, whereas `Recording.setMaxSize(...)` tunes **total retained data for a recording**. Those are two different limits. Setting `maxsize` too small relative to `maxchunksize` may trigger configuration errors or prevent retention from behaving as expected. Choose compatible values and measure with real data.

## 5. Repository: The JVM's Temporary Store, Not `incident.jfr`

When `disk=true`, JFR uses a **temporary repository** to store chunks. On HotSpot JVMs, the default location typically derives from the system temporary directory and can be configured via a JVM startup option:

```bash
java -XX:FlightRecorderOptions=repository=/var/tmp/jfr-repository MyApplication
```

**This is an illustrative command** for Unix systems. `MyApplication` is a hypothetical application class; you must create/choose an appropriate directory with write permissions, sufficient space, and security policies. Do not assume every JVM/provider supports the exact same HotSpot flags.

| Repository | Exported `.jfr` File |
| --- | --- |
| **Temporary** store managed by JFR/JVM | File created by `dump`/`setDestination`/`jcmd` |
| May contain multiple chunks, including an actively written file | Contains one or more packaged chunks |
| Chunks may be rotated/deleted per JFR policy | File persists per application/ops retention policy |
| No standard API for apps to arbitrarily edit individual chunks | Read with `jfr`, `RecordingFile`, or analysis tools |
| Used while the JVM is still recording/retaining data | Attached to incident reports or standalone analysis storage |

**Do not manually delete files inside a repository currently in use by a JVM.** Doing so can corrupt the recording or cause dumps to fail. To limit disk usage, use `maxage`/`maxsize` and system policies rather than manually touching active chunk files.

### Disk Mode vs. Memory Mode

- `Recording.setToDisk(true)`: JFR flushes data to the disk repository during recording, suited for **longer history** with adequate storage.
- `Recording.setToDisk(false)`: data is bounded by available **memory buffers** and may not retain enough history under high load. This mode does not turn `maxage`/`maxsize` into durable storage.
- `isToDisk()` reports the mode. In Java 11 `Recording`, `isToDisk()` defaults to `true` if unset; the demo still sets it explicitly for clarity.
- **JFR does not guarantee lossless events:** in any mode, events may be dropped due to buffer pressure or filtering configuration. If business requirements demand lossless auditing, use a dedicated durable pipeline.

### Retention: `maxage` and `maxsize`

```java
recording.setToDisk(true);
recording.setMaxAge(Duration.ofMinutes(30));
recording.setMaxSize(128L * 1024 * 1024);
```

This is an **illustrative snippet**, not a standalone runnable class. `setMaxAge` caps **history age** in the disk repository, and `setMaxSize` caps **retained bytes**. To make room for new data, the JVM drops old chunks.

- `setMaxAge(null)` means **no age limit**.
- `setMaxSize(0)` means **no size limit**.
- If neither is set, disk data can **grow unbounded** until the filesystem or another constraint intervenes.
- Choose a history window and size matching SLO/production needs; chunk eviction may leave only the most recent portion when dumping.
- In containers with small ephemeral filesystems, running out of disk can impact both JFR and the application. Clean up exported `.jfr` files separately by policy, because repository retention does not delete exported files.

## 6. Runnable Java 11 Example: Custom Event → Recording → Dump → `RecordingFile`

This program runs **offline without a network**. It creates three custom events, records a disk recording with retention, stops, dumps to a `.jfr` file in a temporary directory, reads back only `demo.BatchStep` events, and cleans up resources.

Save as **`JfrEventRecordingDemo.java`**:

```java
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Map;
import java.util.TreeMap;

public class JfrEventRecordingDemo {
    @Name("demo.BatchStep")
    static class BatchStep extends Event {
        String task;
        int step;
    }

    public static void main(String[] args) throws Exception {
        Path temporary = Files.createTempDirectory("jfr-learning-");
        Path output = temporary.resolve("example.jfr");

        try {
            try (Recording recording = new Recording()) {
                recording.setName("chapter-demo");
                recording.setToDisk(true);
                recording.setMaxAge(Duration.ofMinutes(5));
                recording.setMaxSize(32L * 1024 * 1024);
                recording.enable(BatchStep.class).withThreshold(Duration.ZERO)
                        .withoutStackTrace();
                recording.start();

                for (int i = 1; i <= 3; i++) {
                    BatchStep e = new BatchStep();
                    e.task = "part-" + i;
                    e.step = i;
                    e.begin();
                    e.end();
                    e.commit();
                }

                recording.stop();
                System.out.println("stateAfterStop=" + recording.getState());
                System.out.println("diskMode=" + recording.isToDisk());
                recording.dump(output);
            }

            Map<Integer, String> steps = new TreeMap<>();
            try (RecordingFile file = new RecordingFile(output)) {
                while (file.hasMoreEvents()) {
                    RecordedEvent event = file.readEvent();
                    if (event.getEventType().getName().equals("demo.BatchStep")) {
                        steps.put(event.getInt("step"), event.getString("task"));
                    }
                }
            }

            System.out.println("jfrFileExists=" + Files.isRegularFile(output));
            System.out.println("customEventCount=" + steps.size());
            for (Map.Entry<Integer, String> item : steps.entrySet()) {
                System.out.println(item.getKey() + "=" + item.getValue());
            }
        } finally {
            Files.deleteIfExists(output);
            Files.deleteIfExists(temporary);
        }
    }
}
```

**Compile and run** on JDK 11 or later (JDK 17+ also works). `--release 11` verifies the code uses no post-Java 11 APIs:

```bash
javac --release 11 JfrEventRecordingDemo.java
java JfrEventRecordingDemo
```

**Exact stdout on a JVM with JFR available and temporary directory write permission:**

```text
stateAfterStop=STOPPED
diskMode=true
jfrFileExists=true
customEventCount=3
1=part-1
2=part-2
3=part-3
```

**Actually tested:** compiled with `javac --release 11` and run on OpenJDK 24, producing the exact 7 lines of stdout above. In an environment without JFR support, missing the `jdk.jfr` module, or blocking temporary file writes, the program requires an appropriate runtime environment; you can check `FlightRecorder.isAvailable()` since Java 11.

**Why is the output deterministic?**

1. `new Recording()` creates a session, without recording events yet. `enable(BatchStep.class)` turns on the type the program cares about.
2. `withThreshold(Duration.ZERO)` allows very short duration events. `withoutStackTrace()` drops stack traces for demo custom events to cut unnecessary data.
3. `setToDisk(true)` enables repository disk writes; `setMaxAge(5m)` and `setMaxSize(32 MiB)` configure **retention**, not the output filename.
4. `start()` begins recording; the loop creates **three Event instances** and calls `commit()`. They do not become three separate files.
5. `stop()` ends collection; `getState()` is `STOPPED`. `dump(output)` writes `example.jfr` for analyzers.
6. After dumping, `try (Recording...)` invokes `close()`, releasing internal data; the already-dumped output file remains intact.
7. `RecordingFile` reads all event types in the file but **filters only `demo.BatchStep`**; it does not assume JFR stores only a single event type.
8. `TreeMap` sorts by `step` so stdout does not depend on thread names or other event ordering. The example omits chunk counts and temporary paths because they vary by environment.
9. `finally` deletes the file and directory it created, leaving no JFR artifacts behind. To keep the output for `jfr` inspection, remove the cleanup intentionally and manage the path safely.

**Why not assert the chunk count?** A very short recording may produce one chunk or different boundaries depending on the VM; there is no contract saying "3 events = 3 chunks." Assert the **count and content of custom events** as shown, not physical JFR repository layout.

## 7. The `jcmd` Tool: Recording and Dumping a Running JVM

For a running Java process with appropriate operational permissions:

```bash
jcmd <PID> JFR.start name=AppHistory settings=default disk=true maxage=30m maxsize=256m
jcmd <PID> JFR.check
jcmd <PID> JFR.dump name=AppHistory filename=incident.jfr
jcmd <PID> JFR.stop name=AppHistory
```

These lines are **command templates; replace `<PID>` with the actual PID**; they are not standalone Java scripts. `JFR.start` creates a recording with settings/retention; `JFR.check` inspects status; `JFR.dump` exports an analysis file; `JFR.stop` ends the recording. A mid-session `dump` takes a snapshot **without stopping collection**; do not treat "dump" and "stop" as the same action.

Check the exact options of your running JVM with `jcmd <PID> help JFR.start`/`JFR.dump`. In production, ensure matching user permissions and a plan for disk space, duration, and file read access.

To auto-stop after a period, set `duration`; to dump on JVM shutdown where supported, use `dumponexit`. Dump-on-exit is **not guaranteed** to preserve full data on a hard crash or power loss.

## 8. The `jfr` Tool and Java API for Reading Recording Files

Once you have `incident.jfr`:

```bash
jfr summary incident.jfr
jfr print --events demo.BatchStep incident.jfr
jfr metadata incident.jfr
```

- `jfr summary` displays an overview of event types, counts, and sizes.
- `jfr print` supports filtering by event name; output includes timestamps, threads/fields, and diagnostic details.
- `jfr metadata` prints event types and field descriptors.
- `jfr assemble <repository> <file>` stitches intact completed chunks when recovering from a repository.
- `jfr disassemble --output <directory> <file>` splits a recording file into chunk files. **Verify options with `jfr help` before using**, as some subcommands/options vary across JDKs.

**Reading from Java 11 via `RecordingFile`:**

```java
try (RecordingFile file = new RecordingFile(path)) {
    while (file.hasMoreEvents()) {
        RecordedEvent event = file.readEvent();
        if (event.getEventType().getName().equals("demo.BatchStep")) {
            System.out.println(event.getString("task"));
        }
    }
}
```

This is an **illustrative snippet** requiring a `Path path` variable and `RecordingFile`/`RecordedEvent` imports. `RecordingFile` takes a **path to a recording file**, **not a repository directory**. Use sequential iteration for large files to avoid building an in-memory list of all events; `RecordingFile.readAllEvents(path)` is convenient for small files but unsuitable for loading multi-GB files into RAM.

Parse `.jfr` files only from trusted sources, as they serve as binary/metadata input to the parser. Never post raw `jfr print` output publicly if events contain customer IDs, file paths, or sensitive application data.

## 9. Real-World Scenario: Continuous History for Incident Investigation

Suppose a backend application needs latency and GC visibility:

1. Start a background recording with `settings=default` in disk mode. Choose `maxage=30m`/`maxsize` based on event generation rate and disk capacity.
2. When an incident is detected, run `JFR.check` then `JFR.dump` to `incident-...jfr`. Enforce access permissions and file retention deadlines.
3. Analyze with `jfr summary`, `jfr print`, or **JDK Mission Control**; correlate GC timestamps, thread activity, and business events.
4. If finer detail is needed, start a second short `profile` recording; measure overhead rather than leaving heavy sampling on indefinitely.
5. Pay attention to where the repository resides on the filesystem/container. Temporary directories can be small, purged, or lost when a container restarts.
6. After analysis, delete dump files per policy; recording retention **does not automatically delete** exported `incident.jfr` files.
7. For data requiring exact per-transaction guarantees (auditing, finance), use a separate durable log. JFR can sample, filter, or lose events under overload and crashes.

**A running recording does not have to be stopped to extract data.** `dump` can create a snapshot. Keep in mind it only reflects data **recorded and still retained within the retention window** at dump time, not a guarantee that every event since service startup was preserved.

## 10. Common Mistakes and How to Avoid Them

| Misconception | Accurate Understanding |
| --- | --- |
| `Event.commit()` creates a `.jfr` file | Commit sends the event to the pipeline; files are created by recording/dump |
| If an event type exists, every event is always saved | Depends on enabled state, threshold, active recording, and buffers |
| One event equals one chunk | One chunk holds many events + metadata |
| One recording equals one chunk file | A recording can span many chunks; an output `.jfr` can hold multiple chunks |
| Repository is the `incident.jfr` file | Repository is temporary storage; the incident file is the exported output |
| `setToDisk(false)` still retains infinite history | Memory buffers are bounded |
| `setMaxSize(0)` means zero bytes allowed | In the Recording API, 0 means no maxsize limit |
| `setMaxAge(null)` means delete immediately | `null` means no age limit |
| `maxage=30m` trims every event at an exact nanosecond boundary | Retention operates by chunks/flushes, with granularity and lag |
| `setMaxSize` and `maxchunksize` are the same option | One limits retained data, the other limits chunk size |
| `stop()` guarantees my desired file was written | Must set `setDestination` or dump to a specific path |
| `close()` exports the recording | Close releases resources; dump beforehand |
| Editing/deleting chunk files in an active repository | Can corrupt the recording; use JFR configuration instead |
| JFR is a lossless durable audit trail | JFR is for diagnostics; use a dedicated audit pipeline if zero loss is required |
| Using newer JFR features on a Java 11 target without checking | Check the target version's Javadoc and compile with `--release 11` |

## 11. Self-Check Questions

**Question 1:** 1,000 custom events are recorded in one recording. Will there be 1,000 chunks?

**Answer:** No. A chunk holds many events; chunk count is not derived from event instance count.

**Question 2:** Do recording and repository mean the same thing?

**Answer:** No. A recording is a **logical collection session** (settings, lifecycle, retention), whereas a repository is **temporary storage** for chunks managed by JFR in disk mode.

**Question 3:** If you call `recording.stop()` without `setDestination` or `dump`, are you guaranteed to get `report.jfr`?

**Answer:** No. To get a specific output file, configure a destination or explicitly dump and verify the file.

**Question 4:** Why can a JFR file containing multiple chunks still be read by `RecordingFile`?

**Answer:** The JFR file format consists of one or more chunks; `RecordingFile` is the reader API for recording files and handles that structure.

**Question 5:** Does `setMaxAge(30m)` guarantee keeping every event since program startup?

**Answer:** No. It only manages retained history over the most recent window; older chunks may be evicted and some events may not be captured due to settings or buffers.

**Question 6:** If the JVM crashes while a chunk is being written, can every event be recovered?

**Answer:** No. Intact completed chunks can sometimes be stitched using `jfr assemble`; unflushed data or incomplete chunks may be lost.

**Question 7:** Why does the `RecordingFile` demo filter for `demo.BatchStep`?

**Answer:** A `.jfr` file can contain built-in events and metadata; the demo targets its own application events without assuming they are the only event type.

**Question 8:** When every transaction must be stored completely for auditing, is JFR alone sufficient?

**Answer:** No. JFR does not guarantee every event is persisted permanently without loss; you need a durable audit/event log with dedicated persistence.

**Key takeaway:** **Event** is what happened, **Recording** is the collection session and configuration, **Chunk** is the JFR data unit, and **Repository** is where JFR temporarily stores chunks. Data flows from `Event.commit()` through settings/buffers into repository chunks in disk mode, and is **dumped** to a `.jfr` file for analysis via `jfr` or `RecordingFile`. Use `maxage/maxsize` for bounded history, do not confuse the temporary repository with the output file, and never treat JFR as a lossless audit log.

**Official sources:** [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328); [Java SE 11 — Event](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html); [Java SE 11 — Recording](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html); [Java SE 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html); [Java SE 11 — FlightRecorder](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/FlightRecorder.html); [Dev.java — Configuring JFR](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/configure/); [Dev.java — The jfr Tool](https://dev.java/learn/jvm/monitoring-troubleshooting/monitoring/jfr/).
