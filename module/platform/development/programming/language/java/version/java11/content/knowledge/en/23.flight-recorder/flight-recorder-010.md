# Java 11+ — Flight Recorder: Reading Recordings with Compatible Analysis Tools

## 1. Objective: From a `.jfr` File to Verifiable Conclusions

**Java Flight Recorder (JFR)** is a mechanism for recording timestamped events from the JVM and Java applications. Output can be saved in a **`.jfr`** file to investigate CPU, GC, allocations, threads, synchronization locks, I/O, and application-defined events. JFR has been integrated into **OpenJDK/JDK 11** and modern JDKs; this knowledge remains directly applicable.

To read a recording properly, distinguish:

- **Creating/capturing recordings:** the JVM or `jdk.jfr.Recording` API collects events per configuration and writes a `.jfr` file.
- **Quick CLI inspection:** the JDK's **`jfr`** tool summarizes, lists metadata, or prints filtered events.
- **Visual analysis:** **JDK Mission Control (JMC)** opens files to inspect timelines, automated analysis, charts, threads/locks, GC, and available data.
- **Programmatic reading:** **`jdk.jfr.consumer.RecordingFile`** and **`RecordedEvent`** on Java 11 allow iterating, filtering, and aggregating events.
- **Compatibility verification:** the reader must understand the **file format, metadata, and event schemas** of the runtime that produced it; do not assume every tool/version handles every newer recording completely.
- **Data protection:** a recording can contain stack traces, class/method/thread names, paths, args, or application-logged fields. Never treat `.jfr` as a harmless file for public sharing.

**A `.jfr` file is binary**, not a text log or standard JSON. Opening it in a text editor or running `grep` on raw bytes is not reliable analysis. When you need JSON or human-readable output, **export from a JFR-capable reader**.

This lesson covers the workflow of **reading with compatible analysis tools** alongside a runnable example that **creates a real `.jfr` recording and analyzes it via the Java 11 API and `jfr`** with deterministic stdout. No external Internet services are needed.

## 2. Distinguishing JFR, JMC, the `jfr` Tool, and `.jfc`

| Component | Role | Included in JDK 11? | When to Use |
| --- | --- | --- | --- |
| **JFR** | In-JVM event recorder and `jdk.jfr` API. | **Yes**, in JDK 11 builds shipping JFR. | When capturing JVM/application activity. |
| **`.jfr`** | Binary recording file holding event data and metadata. | Created by JFR. | Input to readers/analysis tools. |
| **`jfr` CLI** | Reads files, prints events, shows summaries/metadata. | Included in JDKs supporting this tool; check `jfr help` on your install. | Quick checks, event filtering, extraction for investigation. |
| **JDK Mission Control (JMC)** | GUI application for analyzing JFR and monitoring JVMs. | **Not bundled as a built-in GUI in standard JDK 11**; install a matching JMC release separately. | Interactive exploration and timeline correlation. |
| **`jdk.jfr.consumer`** | Java API to read `.jfr` files, e.g., `RecordingFile`/`RecordedEvent`. | **Yes**, inside module `jdk.jfr` of Java 11. | Building automated analyzers, reports, or extractors in Java. |
| **`.jfc`** | Flight Recorder configuration file choosing event types and thresholds. | Ships with JDK JFR configs. | Configuration **during recording**, not recorded data. |

**Do not feed a `.jfc` file to JMC expecting to see recorded events:** `.jfc` only describes settings. The file to open for analysis is **`.jfr`**.

The name `JFR` usually refers to the **recording engine**, while `JMC` is the **analysis/GUI tool**. They work together but have separate release lifecycles and versioning. Do not assume an installed JDK automatically includes a JMC window.

### Why Does "Compatibility" Matter?

A `.jfr` file contains **type metadata**, event lists, and fields. When a newer JVM/runtime adds a new event, field, or encoding, an older analysis tool may:

- Open the file yet **fail to display** some events/fields properly;
- Lack specialized analysis views for newer events;
- Report an unrecognized version/format;
- Refuse to read the entire file if its version exceeds parser support.

Safe handling: **check the JDK that generated the file and the JMC/JDK version of your reader**; prefer a reader version supporting that recording. Even if a tool opens the file, verify that event names, fields, timestamps, and values are complete enough before drawing conclusions.

**You do not always need to upgrade a production JVM** just to inspect a recording: you can run `jfr`/JMC from a newer JDK **on a separate analysis machine**. Verify compatibility in that direction on the specific file as well; there is no blanket rule that "every JFR tool reads every file."

## 3. Quick Workflow for Reading an Existing Recording

Suppose you already have **`sample.jfr`** in your working directory. If not, Section 8 guides you through generating a real one with Java.

### Step 1 — Identify the Runtime and Tools in Use

```bash
java -version
javac -version
jfr help
```

These commands show the runtime/compiler and the subcommands supported by the available `jfr` executable. On systems with multiple JDKs, watch out that `java` and `jfr` might come from **two different JDKs** on `PATH`. If unsure, invoke `jfr` directly from the **selected JDK's `bin` directory** or check the resolved executable path for your OS.

Be careful with reference docs: modern JDKs add **new subcommands** like `jfr view`, `jfr scrub`, or extra flags. Do not put those commands into workflows **required to run on JDK 11** without checking your JDK 11 `help` output first. The core portable operations for this lesson are **`summary`, `print`, and `metadata`**.

### Step 2 — Get an Overview of the Recording

```bash
jfr summary sample.jfr
```

This shows summary details such as chunk count, version, time span, and statistics by **event type / count / size**. Before dumping the whole file, answer:

- Is this truly a `.jfr` file the tool can read?
- Does the recording's time span cover the incident window?
- Does the target event type appear, and is its **count greater than 0**?
- Is the file so large or event-heavy that printing everything would be expensive?
- Could critical events have been disabled by the recording configuration?

With the file generated in Section 8, the summary includes **`demo.WorkStep` with count 3**. Other values like file size, start time, duration, and total events depend on the JDK, machine, and recording config; **do not** treat them as fixed expected output.

### Step 3 — Print Only Events of Interest

```bash
jfr print --events demo.WorkStep sample.jfr
```

The **`--events`** filter avoids thousands of unrelated system event lines. For the example, output shows **three `demo.WorkStep` entries**, carrying:

```text
phase = "parse"
items = 10

phase = "compute"
items = 20

phase = "write"
items = 30
```

These are **field lines extracted from actual output**; `jfr print` also prints timestamps, durations, nested objects, and system fields depending on the event, so do not mistake the block above for the **entire** output.

The filter uses the **event type name**, not necessarily the GUI display label. A Java event annotated `@Name("demo.WorkStep")` has type name `demo.WorkStep`, while JVM events use names like `jdk.CPULoad`, `jdk.GarbageCollection`, `jdk.JavaMonitorEnter`, etc. Verify actual names from the file's metadata/summary rather than assuming an unchanging list across every JDK.

### Step 4 — Export in Machine-Readable Format

```bash
jfr print --json --events demo.WorkStep sample.jfr
```

JSON is **CLI-exported output**, not the native byte layout of `.jfr`. It works well for inspection or feeding controlled parsing pipelines. On large files, dumping everything as JSON to stdout can consume heavy RAM, CPU, and log storage; filter events first and avoid retaining sensitive fields unnecessarily.

Besides JSON, `jfr print` versions supporting `--xml` can export XML; check your JDK's help before depending on a specific flag.

### Step 5 — Inspect Schema/Metadata

```bash
jfr metadata sample.jfr
```

Metadata confirms event type names, categories, field types, annotations like timestamp/timespan/label, and nested value representations. **Do not guess field names** (e.g., `durationMs`, `threadName`) from GUI labels and call `getString(...)`; use actual field names present in the recording and check their types.

Distinguish carefully:

- **Event type IDs** can vary across recordings/runtimes; never hardcode a numeric event ID to parse arbitrary files.
- **Event type names** are useful for filtering, though exact fields may still differ across JDKs/plugins.
- **Display labels** from `@Label` and **technical field names** can differ.
- If a field is missing or its type changes, handle it with an explicit fallback or report version incompatibility rather than substituting `0` and concluding "no activity."

## 4. Analyzing with JDK Mission Control (JMC)

**JMC** is the GUI tool suited for understanding **relationships between events and timeline progression**, rather than reading single text records.

General workflow:

1. Install a **compatible JMC release** from an official source matching your environment and JFR format. JMC runs as a separate application and is not bundled in the JDK by default.
2. Open JMC and use **Open File** in the menu or open the `.jfr` file through the UI. Exact menu names and panel locations vary across JMC releases.
3. Review **Automated Analysis Results** for initial warnings and hints. These are **heuristic/rule-based checks**, not conclusive proof of root cause.
4. Select the **time range** around the incident to filter out noise before and after.
5. Inspect pages and views such as **Event Browser**, **Threads**, **Memory/GC**, **Code/Method Profiling**, **Locks**, and **I/O** according to available file data and installed JMC features.
6. Browse **custom event types** in the Event Browser; for the Section 8 example, look up `demo.WorkStep` or category **Demo / Workflow** to view the `phase` and `items` fields.
7. Cross-check timestamps, durations, thread/stack info, GC events, and application events before concluding. Never glance at a "hot method" column alone and declare the bottleneck found.
8. Record **timestamps, filters, recording source, JDK, and JMC version** when sharing findings so others can reproduce them.

<escape>Note:</escape> recordings captured on older JDKs can often be opened in newer JMC versions, yet that is not an excuse to skip actual compatibility checks. If JMC fails to open a file, distinguish format errors, truncated files, access permission errors, and an outdated JMC version; cross-check with **`jfr summary`** and another reader if needed.

### Which Views Help With Each Question?

| Investigation Question | Data/Views to Check | Caution |
| --- | --- | --- |
| Why did latency rise? | Thread states, lock contention, socket/file I/O, method samples, custom duration events. | Correlation **does not prove** causation. |
| Are GC pauses involved? | GarbageCollection, GC phases, allocation events, heap usage. | The recording might not enable all needed GC events. |
| Where is the program spending CPU? | Execution samples, allocations, method/stack views. | **Sampling** yields statistical estimates, not exact call counts. |
| Which threads are waiting on locks? | Java monitor enter/wait, thread park, stack traces. | Thresholds may filter out short waits. |
| Is network/disk bottlenecked? | Socket read/write, file read/write, durations and thread context. | Wait duration does not automatically imply byte volume or server errors. |
| How long did business steps take? | Custom events with `@Name`, `@Label`, duration, and field metadata. | Events must be enabled and committed properly; never log personal data. |

**JMC is not the recording mechanism itself.** It can open a saved `.jfr` file offline on another machine as long as versions are compatible and security policies allow it.

## 5. Analyzing with the Java 11 API: `jdk.jfr.consumer`

Since Java 11, you can use the **official API** instead of writing a custom binary parser:

```java
try (RecordingFile reader = new RecordingFile(Path.of("sample.jfr"))) {
    while (reader.hasMoreEvents()) {
        RecordedEvent event = reader.readEvent();
        System.out.println(event.getEventType().getName());
    }
}
```

This snippet belongs inside a method handling `IOException` with imports for `Path`, `RecordingFile`, and `RecordedEvent`. Section 8 gives the complete program.

Important classes and methods:

| API | Role | Notes When Reading |
| --- | --- | --- |
| `RecordingFile(Path)` | Opens a JFR file for the consumer API. | Close via `try-with-resources`; API warns to read only from **trusted sources**. |
| `hasMoreEvents()` | Checks whether unread events remain. | Paired with `readEvent()`; avoids holding the full recording in RAM. |
| `readEvent()` | Reads the next `RecordedEvent`. | Can throw `IOException`; do not access non-existent fields. |
| `readEventTypes()` | Lists `EventType` definitions in the recording. | Useful for schema discovery, not event count statistics. |
| `RecordingFile.readAllEvents(path)` | Loads all events into a `List`. | Only for **small files**; Oracle explicitly notes it is not for large recordings. |
| `RecordedEvent.getEventType()` | Retrieves name, category/fields, and type metadata. | Filter by `getName()` rather than JVM event implementation classes. |
| `RecordedEvent.getStartTime()` | Event start timestamp (`Instant`). | A point in time, not duration. |
| `RecordedEvent.getDuration()` | Event `Duration`. | May be zero for instant events; not thread CPU time. |
| `RecordedEvent.hasField(name)` | Checks whether a field exists on that event type. | Essential for handling schema variations across runtimes. |
| `RecordedEvent.getString/getInt/getLong/getValue` | Reads field values with matching types. | Requires exact name/type; throws on mismatch. |
| `RecordedEvent.getThread()` | Thread metadata captured with event, or `null`. | Not every event records a thread. |
| `RecordedEvent.getStackTrace()` | Stack trace at commit time, or `null`. | Depends on event settings and runtime; not guaranteed present. |

**Do not load every event into a `List` just to count a few types:** streaming event-by-event with `RecordingFile` is far safer for large recordings. Remember the parser still needs resources for metadata/chunks; enforce file size limits, trusted sources, and processing timeouts.

### Handling Missing Fields and Type Differences

```java
if (event.hasField("items")) {
    int items = event.getInt("items");
    // Use items after verifying the event type/schema matches.
}
```

This is an illustrative snippet inside a consumer loop. `hasField` checks **existence**, not that the value has the expected type. When supporting files from multiple versions, inspect `EventType.getFields()` or `ValueDescriptor` to check types/metadata. If a schema changed, take an explicit compatibility branch or report unsupported format rather than silently misreading.

**Do not blindly call `event.getValue("thread.name")` on every event**: nested field structures depend on event type and can be null. `RecordedObject` supports nested field paths but can throw if an intermediate segment is missing or null. Validate against files from different JDKs.

## 6. Designing a JFR Reader That Analyzes Correctly

A consumer used in an analysis service must handle:

1. **File sources and limits:** accept `.jfr` files only from trusted locations; bound file size, file count, timeout, CPU/RAM, and read permissions. Never parse untrusted Internet uploads directly inside a high-privilege service.
2. **Version/metadata:** record source JDK, reader tool version; inspect `jfr summary` or metadata before mapping to business schemas.
3. **Streaming iteration:** prefer `hasMoreEvents/readEvent` over `readAllEvents` for large recordings.
4. **Filter by event type:** use `getEventType().getName()`, never hardcode numeric event type IDs.
5. **Schema guards:** use `hasField`, field descriptors, and event type checks; never rely on GUI labels.
6. **Time conversions:** `Instant` is a timestamp, `Duration` is a span; convert to ms/us/nanos when reporting and state units clearly.
7. **Aggregation:** group by type, thread, time window, or phase; interpret totals relative to workload context, not as raw counts alone.
8. **Incompleteness:** events may be disabled, threshold-filtered, sampled, or outside the capture window; absence does not automatically mean no issue.
9. **Secure output:** never leak command lines with secrets, custom event payloads, or sensitive stack traces to unauthorized channels.
10. **Reliability:** test with recordings from real JDKs, truncated/corrupt files, newer formats, and events missing optional fields.

### When Should You Use `event.getDuration()`?

`RecordedEvent.getDuration()` is the span between start/end per event metadata, measuring the event's **wall-clock duration**. It is not "CPU time consumed," not time spent actively executing on a CPU core, and does not replace CPU profiling. A long I/O event typically includes **wait time**, not just execution time.

To locate CPU bottlenecks, combine method samples, thread states, CPU load, and workload context; never sum all `getDuration()` values and call that total CPU. Many events overlap concurrently across different threads.

When a custom event calls `begin()` and `end()` back-to-back, duration can be tiny or zero depending on timer resolution. That does not mean JFR is broken.

## 7. Generating Safe Verification Data: A Custom Event With Clear Schema

To give this lesson a real file without requiring a production service, we define custom event **`demo.WorkStep`**:

- `@Name("demo.WorkStep")` sets the event type name used by `jfr print --events` and consumers for filtering.
- `@Label("Work step")` gives a readable label; `@Category({"Demo","Workflow"})` groups it in analysis tools.
- `String phase` holds the step names `parse`, `compute`, `write`.
- `int items` holds values `10`, `20`, `30`.
- `Recording.enable(WorkStep.class).withThreshold(Duration.ZERO)` preserves even very short duration events. `withoutStackTrace()` trims extra stack data unnecessary for this fixture.
- `recording.start()`, committing three events, `recording.stop()`, and `recording.dump(path)` produce the file.
- Opening via `RecordingFile`, filtering strictly on `getEventType().getName()`, summing `items`, and sorting `phase` before printing ensures deterministic stdout.

**QA note:** the example **creates a real `.jfr` file** via the JFR API, then **reads that real file**. It is not mocking a fake list of Java objects and claiming to have parsed JFR.

However, the demo program **does not measure real performance**: events commit inside a trivial loop without DB queries, GC stress, or production I/O. The numbers `10/20/30` are fixture data, not profiler measurements.

## 8. Complete Java 11 Program: Capture Sample and Analyze Back

Save **`JfrAnalysisDemo.java`**:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public final class JfrAnalysisDemo {
    @Name("demo.WorkStep")
    @Label("Work step")
    @Category({"Demo", "Workflow"})
    static class WorkStep extends Event {
        @Label("Phase")
        String phase;

        @Label("Items")
        int items;
    }

    private static void capture(Path file) throws IOException {
        try (Recording recording = new Recording()) {
            recording.enable(WorkStep.class)
                    .withThreshold(Duration.ZERO)
                    .withoutStackTrace();
            recording.start();
            String[] phases = {"parse", "compute", "write"};
            int[] items = {10, 20, 30};
            for (int i = 0; i < phases.length; i++) {
                WorkStep event = new WorkStep();
                event.phase = phases[i];
                event.items = items[i];
                event.begin();
                event.end();
                event.commit();
            }
            recording.stop();
            recording.dump(file);
        }
        System.out.println("recording-created=" + Files.isRegularFile(file));
    }

    private static void analyze(Path file) throws IOException {
        long count = 0;
        long items = 0;
        boolean durationsOk = true;
        boolean fieldsOk = true;
        List<String> phases = new ArrayList<>();
        try (RecordingFile reader = new RecordingFile(file)) {
            while (reader.hasMoreEvents()) {
                RecordedEvent event = reader.readEvent();
                if (!"demo.WorkStep".equals(event.getEventType().getName())) {
                    continue;
                }
                fieldsOk &= event.hasField("phase") && event.hasField("items");
                count++;
                items += event.getInt("items");
                phases.add(event.getString("phase"));
                durationsOk &= !event.getDuration().isNegative();
            }
        }
        Collections.sort(phases);
        System.out.println("work-step-events=" + count);
        System.out.println("total-items=" + items);
        System.out.println("phases=" + String.join(",", phases));
        System.out.println("expected-fields=" + fieldsOk);
        System.out.println("nonnegative-durations=" + durationsOk);
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Use: capture|analyze <recording.jfr>");
        }
        Path file = Path.of(args[1]);
        if ("capture".equals(args[0])) {
            capture(file);
        } else if ("analyze".equals(args[0])) {
            analyze(file);
        } else {
            throw new IllegalArgumentException("Unknown mode");
        }
    }
}
```

### Compile and Execute

Use a JDK with the `jdk.jfr` module, Java 11 or later; `--release 11` verifies Java 11 syntax and API compatibility:

```bash
javac -encoding UTF-8 --release 11 JfrAnalysisDemo.java
java JfrAnalysisDemo capture sample.jfr
java JfrAnalysisDemo analyze sample.jfr
```

**Exact tested stdout:**

```text
recording-created=true
work-step-events=3
total-items=60
phases=compute,parse,write
expected-fields=true
nonnegative-durations=true
```

Explanation:

1. `recording-created=true` confirms `sample.jfr` is a regular file after dumping the recording.
2. `work-step-events=3` because the producer called `commit()` three times for the enabled event type. The reader still iterates past other event types in the file while counting only `demo.WorkStep`.
3. `total-items=60` because `10+20+30=60`; this is a sum of business fields, not total CPU or JFR byte size.
4. `phases=compute,parse,write` is the result of **sorting the phase names alphabetically** before printing. It does not claim the recording emitted them in that order (the fixture created them in order `parse,compute,write`).
5. `expected-fields=true` confirms the selected events contain both `phase` and `items`. For real recordings, also verify **field types** if JDK/schema sources can differ.
6. `nonnegative-durations=true` confirms the API returned non-negative durations for those events; it does not verify production latency, sampling accuracy, or real step timing.

**`sample.jfr` is a real binary file generated by the JVM**, openable by `jfr` or JMC. The file can contain **other events and metadata** besides `demo.WorkStep` depending on the JDK and runtime. Never hardcode an assertion on `sample.jfr`'s exact byte size or the count of other JVM events.

### Independent Verification with the `jfr` Tool

After running `capture`:

```bash
jfr summary sample.jfr
jfr print --events demo.WorkStep sample.jfr
jfr print --json --events demo.WorkStep sample.jfr
jfr metadata sample.jfr
```

In our verification environment:

- `jfr summary` listed `demo.WorkStep` with **count 3**.
- `jfr print --events demo.WorkStep` printed `phase` fields as `parse`/`compute`/`write` and `items` as `10`/`20`/`30`.
- `jfr print --json --events demo.WorkStep` produced JSON containing event name `demo.WorkStep`.
- Values like file size, chunk count, timestamps, durations, and detailed JSON formatting depend on the runtime/`jfr` version, so the example does not pin fixed values for them.

### Opening the Same File in JMC

In a compatible JMC installation, open `sample.jfr` via the Open File action. Open **Event Browser**, select `demo.WorkStep` / category `Demo / Workflow`, and inspect the three records with `phase` and `items`. Do not look for a dedicated GC chart for `WorkStep`: it is a **custom event** unknown ahead of time to JMC unlike built-in GC/JVM events; presentation depends on how JMC renders custom events.

## 9. Analyzing Real Recordings: Check Whether Enough Data Was Captured

Not every recording holds all the information you wish it had. The JFR configuration dictates what is recorded:

- **`settings=default`** usually suits low-overhead longer capture; detailed event types may be off.
- **`settings=profile`** typically enables extra data for profiling; can raise overhead and data size, so check runtime impact.
- **Thresholds** can filter out very short duration events. Not seeing an event does not mean the action never occurred.
- **Sampling/period** records events statistically or periodically; counts in `.jfr` do not equal exact method invocation counts.
- **Stack traces** may be turned off for cost reasons. `getStackTrace() == null` does not mean an event "had no call stack."
- **Recording window** might miss when the error occurred, or data may be evicted by `maxage`/`maxsize`/chunk retention.
- **Custom events** exist only when application code/instrumentation actually emits them and the recording enables that event type.

**Key example:** if `jdk.JavaMonitorEnter` is missing from `summary`, there may have been no contention **or** the event was disabled/below threshold. You cannot argue "the app never waited on a lock" solely from count 0 without checking settings and capture window.

When comparing two recordings, normalize for:

- Identical or equivalent workload, throughput, and environment;
- Comparable capture time windows/durations;
- Equivalent JDK/GC/OS/CPU and recording settings;
- Consistent duration/count calculations, accounting for sampling and any event loss/dropped data;
- Differences in JFR event metadata across JDKs/providers.

## 10. Timestamps, Durations, Charts, and Metric Semantics

A JFR recording is not simply a table of "CPU usage per method." It is a collection of **event types** with distinct fields and collection mechanics.

| Data | Correct Interpretation | Common Mistake |
| --- | --- | --- |
| `getStartTime()` → `Instant` | Event start timestamp. | Treating it as duration or milliseconds since process start. |
| `getEndTime()` → `Instant` | Event end timestamp. | Ignoring timezones when correlating with external systems. |
| `getDuration()` → `Duration` | Event wall-clock time span. | Treating every duration as thread **CPU time**. |
| `getThread()` | Thread metadata if recorded. | Assuming every event always carries a thread. |
| `getStackTrace()` | Stack trace if recorded. | Treating null as "no stack trace existed in the JVM." |
| Event count | Number of recorded events of that type. | Exact number of method calls, even under sampling/thresholds. |
| Event payload bytes | Fields defined by the event type, if present. | Equating encoded event byte size with object/file/network size. |
| JMC warning/score | Heuristic hint to investigate. | Treating it as proof of causality or urgent severity. |

**Controlled unit conversion:**

```java
long millis = event.getDuration().toMillis();
long nanos = event.getDuration().toNanos();
```

This snippet assumes `RecordedEvent event` in scope. When duration does not divide evenly into milliseconds, `toMillis()` truncates fractional parts; use appropriate precision for sub-millisecond latency stats. When correlating events across multiple hosts, watch system clocks, UTC/timezones, and clock skew.

Never add up durations of **concurrent** events and call the sum total system elapsed time. To trace a critical path, correlate carefully via trace IDs, request IDs, or timestamps/threads/causal context.

## 11. Capturing a Recording From a Running Program to Read

This lesson focuses on **reading**, yet to obtain real input you need a common recording workflow. Java 11 provides `jcmd` and JFR commands to interact with local JVMs when properly authorized.

**Illustrative** example in an authorized test environment:

```bash
jcmd -l
jcmd 12345 JFR.start name=diagnostic settings=profile
jcmd 12345 JFR.dump name=diagnostic filename=diagnostic.jfr
jcmd 12345 JFR.stop name=diagnostic
jfr summary diagnostic.jfr
```

**`12345` is an example PID**; replace it with the PID of a JVM you are authorized to inspect, and never run commands against someone else's process. `JFR.dump` takes a snapshot of the selected recording, whereas `JFR.stop` stops it. Verify output names and paths against the **target JVM's** file permissions and your `jcmd` behavior.

For a standalone Java program, you can also start a recording right from the command line via the `java` launcher's JFR option on supported JDKs:

```bash
java -XX:StartFlightRecording=filename=sample.jfr,duration=30s,settings=profile MyApp
```

`MyApp` is an **example class name for the program to run**, not a class defined in this lesson; substitute your real entry point and valid classpath. In production, never enable `profile`, stack traces, or large recordings without evaluating overhead, CPU, storage, permissions, and retention limits.

Legacy JDK 8 commercial JFR flags are unnecessary in this Java 11 workflow. Specifically, do not copy outdated Java 8 instructions merely because you saw them in an old blog post. From Java 11 onward, rely on official documentation and support for your deployed JDK.

### Checking Files Before Sharing or Moving Across Machines

- Confirm the command finished writing a complete file rather than copying a half-written or truncated file.
- Store in a location with proper access controls, quotas, and retention. Files may contain **sensitive metadata**.
- When transferring over a network, use authenticated/encrypted channels and avoid attaching raw files to public issue trackers.
- Document JDK/vendor/runtime version, capture window, settings, and **sanitized** workload context; this is crucial when recording and analysis happen on different machines.
- Validate the file with `jfr summary` on the analysis machine before feeding it into large processing pipelines.

## 12. Handling Compatibility and Recording Errors

| Symptom | Possible Cause | Verified Resolution |
| --- | --- | --- |
| `jfr` command not recognized | Missing proper JDK or `PATH` points to JRE/incomplete tools. | Check JDK installation, `bin` path, `jfr help`. |
| JMC not inside the JDK | JMC is a separate application, not bundled in the JDK. | Install a supported JMC release from an official source. |
| CLI/JMC cannot open file | Corrupt/truncated file, missing permissions, unsupported file version, or not JFR. | Verify source, size, run `jfr summary` with a matching tool, check versions. |
| `jfr summary` omits expected event | Event disabled, never committed, thresholded, sampling/time window, or different type name. | Check settings, metadata, event name, and capture window. |
| `jfr print --events` returns nothing | Wrong filter name, type absent, or count=0. | Run `jfr summary`/`jfr metadata` to get exact names. |
| `getInt("items")` throws an exception | Wrong event type or missing/mismatched field type. | Check `hasField` then `EventType.getFields()`/schema. |
| `getStackTrace() == null` | Stack traces disabled or event carries no stack. | Check event settings rather than assuming "no stack." |
| `RecordingFile.readAllEvents` uses excessive RAM | Loaded all events into a single list. | Switch to a `RecordingFile` streaming loop. |
| Timestamps in GUI differ from app logs | Timezone, display format, clock skew, or capture time difference. | Normalize timestamps, align UTC and clock sources. |
| Newer reader shows different fields than older reader | Event schema/provider/JDK changed or older UI renders incompletely. | Check actual metadata, update compatible reader/tool, test version pairs. |
| Event lacks a useful duration | Instant events, threshold, or overly brief operation. | Understand event semantics and use suitable resolution. |
| "No bottleneck" reported merely because GUI showed no alert | Automated Analysis lacked triggers or settings missed data. | Investigate timeline, event types, workload, and other counters. |

### Do Not Claim Newer JDK APIs Work on Java 11

Newer JDKs add extra capabilities to `jfr` and `RecordingFile`. For example, `RecordingFile.write(Path, Predicate<RecordedEvent>)` was introduced in **Java 19** and does not exist in Java 11. If code must compile with `javac --release 11`, do not use those added APIs.

Likewise, `jdk.jfr.consumer.RecordingStream` consumes live recordings with JDK-version-dependent availability; this lesson **uses only `RecordingFile` to read saved files** for Java 11 compatibility. Do not confuse "reading an offline file" with "subscribing to a real-time event stream." For newer features, check `@since` in the Javadoc for your exact target JDK.

## 13. Security and Privacy When Analyzing JFR

Per the Java 11 Javadoc, `RecordingFile` **should read recordings only from trusted sources**. This guidance matters: the parser ingests a binary format with complex metadata structures, which can consume substantial CPU/RAM or fail if fed maliciously crafted or corrupted files.

Principles:

1. **Trusted sources:** open only files produced by authorized systems/teams. If external files must be handled, process them in an isolated sandbox with up-to-date JDK/JMC and strict resource caps.
2. **Size bounds:** enforce upload quotas, avoid `readAllEvents` on large files, and verify read permissions and storage paths.
3. **Content protection:** recordings can contain paths, hostnames, thread names, command lines, stack frames, JVM info, and application-defined **custom event fields**. Never post raw files to public issues, chats, or unapproved analysis services.
4. **Controlled sharing:** when sending to support teams, define scope, scrub/remove unneeded data, use secure transfer, and enforce clear retention. Never assume filtering JSON output automatically "anonymizes" all remaining fields.
5. **No secrets in custom events:** keep passwords, access tokens, cookies, PII, and arbitrary object dumps out of event payloads.
6. **Operational authorization:** `jcmd` requires permissions on the target JVM; never run JFR commands against unauthorized processes.
7. **Reproducible investigations:** preserve version/settings/diagnostic-window context while stripping secrets from reports.
8. **Never underestimate overhead:** JFR is typically low-overhead, yet enabling many events, stack traces, or zero-duration thresholds under heavy load still costs resources. Measure in a realistic environment.

## 14. End-to-End Analysis Workflow Suited for Java 11+

```text
Application/JVM (JDK 11 or newer)
               |
               | Recording or jcmd / -XX:StartFlightRecording
               v
        Binary .jfr file
               |
               | Verify trusted source, complete copy, record version/settings
               v
   jfr summary + jfr metadata
               |
         +-----+-------+
         |             |
         v             v
     jfr print      JDK Mission Control
  --events / --json   Timeline, Event Browser,
         |            Automated Analysis, GC/CPU/Threads
         +-------------+
               |
               v
   jdk.jfr.consumer.RecordingFile
   hasMoreEvents/readEvent
               |
               v
     Filter event types/fields
     normalize timestamps/durations
     aggregate and correlate with workload
               |
               v
     Evidence-backed conclusion
     + data/version caveats
```

Before concluding an incident report, verify three questions: **(1) Were the right events actually recorded? (2) Did the reader interpret the file and fields accurately? (3) Do the metrics truly prove the stated conclusion?**

### Practice Checklist

1. Know clearly that you analyze **`.jfr`**, not `.jfc`.
2. Identify the JDK that created the file, the reading JDK/`jfr` tool, and the installed **JMC** version.
3. Run **`jfr summary`** first to check time span, event counts, and file size.
4. Use **`jfr metadata`** to verify event schemas/types; never guess field names.
5. Use **`jfr print --events`** for targeted inspection and **`--json`** for machine-readable export.
6. Open the same recording in **JMC** to inspect timelines, threads, CPU/GC/I/O/locks, and custom events.
7. In Java code, use **`jdk.jfr.consumer.RecordingFile`**, `hasMoreEvents/readEvent`, and `RecordedEvent`; avoid `readAllEvents` on large files.
8. Rely on **`getEventType().getName()`, `hasField`, and metadata** to avoid breaking across schema/version changes.
9. Distinguish timestamps, durations, sampled counts, and CPU time; never conclude from an isolated count lacking context.
10. Inspect event settings and time windows, especially when **expected events are missing**.
11. Control file sizes, retention, and sensitive data; open files only from trusted sources.
12. Run `javac --release 11` and `jfr` commands in an authorized environment; note explicitly if a newer JDK was used to inspect an older file.
13. Never present APIs/subcommands added in newer JDKs as mandatory Java 11 features.
14. When reporting findings, state **event types, time window, filters, settings, metrics, caveats, and tool versions**.

### Official Documentation, Current Today

- [Oracle Java SE 11 — `jdk.jfr.consumer.RecordingFile` and reading recordings](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html)
- [Oracle Java SE 11 — `RecordedEvent`, timestamp, duration, thread, stack trace](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html)
- [Oracle Java SE 11 — `RecordedObject`, `hasField`, `getInt`, `getString`, and type safety](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html)
- [Oracle Java SE 11 — `jdk.jfr.Recording`, enable/start/stop/dump](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html)
- [Oracle Java SE 11 — `jdk.jfr` module](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/module-summary.html)
- [Oracle Java SE 11 — JFR diagnostic tools and `jcmd`](https://docs.oracle.com/en/java/javase/11/troubleshoot/diagnostic-tools.html)
- [OpenJDK JEP 328 — Flight Recorder (JDK 11)](https://openjdk.org/jeps/328)
- [Oracle — JDK Mission Control User Guide, reading and analyzing Flight Recorder](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/using-jdk-flight-recorder.html)
- [Oracle — JDK Mission Control overview and separate installation](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/jdk-mission-control.html)
- [Oracle Java SE 25 — `jfr` command reference for comparing modern subcommands](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html)
