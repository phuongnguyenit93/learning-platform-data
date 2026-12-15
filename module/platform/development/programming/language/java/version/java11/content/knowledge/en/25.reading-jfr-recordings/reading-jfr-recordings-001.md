# Java 11+ — Reading JFR Recordings: `RecordingFile` and Event-by-Event Iteration

## 1. Goal: Reading JFR Data Structurally, Not Just Printing Logs

**Java Flight Recorder (JFR)** stores events from the JVM and the application into a binary **`.jfr`** file. In Java 11, the **`jdk.jfr`** module provides a public API in the **`jdk.jfr.consumer`** package to read saved recordings. The central object of this lesson is **`RecordingFile`**; it allows reading each **`RecordedEvent`** sequentially without having to manually decode the JFR binary structure.

A typical problem: an application has just finished a JFR recording session. You need to know how many events of type `lesson.StageStep` occurred during that period, which events have a `stage` field, the total `units` per stage, event durations, and whether other types appeared. Instead of reading the entire file as a text string:

1. Open the correct `.jfr` file from a trusted source.
2. Use `RecordingFile.readEventTypes()` to inspect the **event type schema** when needed.
3. Loop `while (file.hasMoreEvents()) { RecordedEvent e = file.readEvent(); ... }`.
4. Identify the **event type name** via `e.getEventType().getName()`.
5. Retrieve only the fields you need with `hasField` and typed getters.
6. Filter and aggregate data by type, time, phase, thread, or business requirements.
7. Close the file using **try-with-resources**; report results along with recording context and data limitations.

**Core point:** `RecordingFile` is an API for reading **already-recorded events**, not an API for modifying data in a running JVM. It differs from `jdk.jfr.Recording` (used to **create/control a recording session**) and is not a direct interface for subscribing to all events in a live process.

The `RecordingFile`, `RecordedEvent`, and `RecordedObject` APIs presented below exist in **Java 11** and remain the right foundation on modern JDKs. This lesson does not use deprecated legacy APIs or methods added only after Java 11 while claiming they are available since Java 11.

## 2. Related Objects and Single-Pass Lifecycle

| Object | Role | Usage Example |
| --- | --- | --- |
| `Path` | Path to the binary `.jfr` file on the filesystem. | `Path.of("sample.jfr")` |
| `RecordingFile` | Consumer that reads events and metadata sequentially from the file. | `new RecordingFile(path)` |
| `EventType` | Describes the name, category, fields, and metadata of an event **type**. | `event.getEventType()` |
| `RecordedEvent` | A **recorded event instance**: type, timing, and field values. | `file.readEvent()` |
| `RecordedObject` | Superclass supporting field retrieval (including nested paths in some cases). | `event.hasField("units")` |
| `ValueDescriptor` | Describes a field: name, data type, annotations. | `event.getEventType().getFields()` |
| `Instant` | Start/end timestamp of an event on the timeline. | `event.getStartTime()` |
| `Duration` | Duration of **one event**. | `event.getDuration()` |

Processing flow:

```text
                 sample.jfr
                     |
                     v
           RecordingFile(Path)
                     |
           +---------+----------+
           |                    |
           v                    v
    readEventTypes()       hasMoreEvents()
      (schema)                  |
                                v
                             readEvent()
                                |
                                v
                     RecordedEvent.getEventType()
                                |
                                v
                      Filter event type name
                                |
                          +-----+------+
                          |            |
                     matching type  other type
                          |            |
                          v            v
                   hasField/getX   skip / count
                          |
                          v
                Compute, group, aggregate stats
                          |
                   Loop to next event
                          |
                          v
                       close()
```

**An event type can appear multiple times.** `EventType` is the schema description; `RecordedEvent` is an occurrence with a timestamp/payload. If `readEventTypes()` contains the name `lesson.StageStep`, that does **not** tell you how many occurrences that type had: to count them, iterate through the events or use an appropriate statistics tool.

## 3. Java 11 `RecordingFile` API — Exact Contract

The following minimal snippet is the standard Java 11 pattern:

```java
Path path = Path.of("sample.jfr");
try (RecordingFile file = new RecordingFile(path)) {
    while (file.hasMoreEvents()) {
        RecordedEvent event = file.readEvent();
        System.out.println(event.getEventType().getName());
    }
}
```

This is a **snippet**; it requires importing `java.nio.file.Path`, `jdk.jfr.consumer.RecordingFile`, and `RecordedEvent`, as well as handling `IOException`. A complete program that generates a sample file and reads it back is in section 8.

| Method | Purpose | Things to Remember |
| --- | --- | --- |
| `new RecordingFile(Path file)` | Opens a recording from a path. | May throw `IOException`, including when the file is malformed/unreadable. **Only open recordings from trusted sources** per Oracle Javadoc. |
| `hasMoreEvents()` | `true` if there are unread events remaining. | Used together with `readEvent()`; does not carry an event payload itself. |
| `readEvent()` | Returns the **next event** as a `RecordedEvent`. | If called when no events remain, may throw **`EOFException`**; may throw `IOException` on read error. |
| `readEventTypes()` | List of `EventType` defined in the recording. | Used to inspect metadata; **not** a list of occurrences. |
| `close()` | Releases resources associated with the file. | Use try-with-resources instead of forgetting to close on error paths. |
| `RecordingFile.readAllEvents(Path)` | Static helper returning a list of **all** events. | Javadoc states it is for simple cases, **not suitable for large files** because it loads all events into a list. |

Why use `hasMoreEvents()` before `readEvent()`? Because it properly expresses the iteration lifecycle and avoids using an **exception as a normal termination condition**. If code needs to read exactly one event from a potentially empty file, check `hasMoreEvents()` first before calling `readEvent()`.

### Reading Event-by-Event Is Not Like Reading Byte-by-Byte

There is no reason to use `InputStream.read(...)` and try to guess JFR event boundaries manually. An event can contain nested fields, referenced metadata, timestamps, stack traces, and other JFR structures. `RecordingFile` returns a **`RecordedEvent` with standard type/fields**, without requiring the application to understand JFR's internal chunk/constant pool layout.

**Do not assume a file has only one event type** just because the application explicitly wrote one custom event. The runtime may include metadata or other JDK events. Always filter by the specific event name.

### Not Equivalent to "Streaming Live from the JVM"

`RecordingFile` is a **reader for an existing file**. Code can iterate sequentially from disk instead of building a list of the entire file, but that does **not** mean streaming live events with a subscribe protocol. If you need to consume JFR from a running JVM, you need to check the dedicated streaming capabilities supported on your target JDK and operational scenario. The Java 11 focus here is **offline file consumption**.

## 4. Discovering the Schema Before Reading Values

A recording can contain event types defined by the **JDK**, libraries, or the application itself. For example:

- `jdk.GarbageCollection`: GC event defined by the runtime.
- `jdk.JavaMonitorEnter`: information related to entering a Java monitor (depends on configuration/threshold).
- `jdk.SocketRead` and `jdk.SocketWrite`: I/O events according to recording settings.
- `lesson.StageStep`: custom event of the example program.

The names, fields, and presence of built-in events can change across JDK versions, settings, and workloads. **Do not write `event.getInt("bytes")` for every event type** without verifying that the field exists, has the right type, and uses the right unit.

With Java 11:

```java
try (RecordingFile file = new RecordingFile(Path.of("sample.jfr"))) {
    for (EventType type : file.readEventTypes()) {
        System.out.println(type.getName());
    }
}
```

The snippet above requires importing `jdk.jfr.EventType`, `java.nio.file.Path`, and `RecordingFile`, plus handling `IOException`. It is used to view the **schema list**, not to print event occurrences.

To inspect the fields of a type:

```java
for (ValueDescriptor field : event.getEventType().getFields()) {
    String name = field.getName();
    String javaType = field.getTypeName();
    // Store name and type to check compatibility.
}
```

This snippet goes where a `RecordedEvent event` is already available; it requires importing `jdk.jfr.ValueDescriptor`. Metadata can indicate fields of type `int`, `long`, `java.lang.String`, timestamp, timespan, thread object, or another object structure.

A robust reading mechanism should follow this order:

1. Verify `event.getEventType().getName()` matches the type you support.
2. Check the list of required field names and types.
3. Only then call `event.getString("stage")`, `event.getInt("units")`, or the corresponding getter.
4. When the version/schema is unexpected, report an actionable error or handle it via a compatibility adapter; **do not silently treat a missing field as 0**.

**`hasField(name)` only verifies that the field exists.** It does not prove the field is always non-`null`, has the exact type you expect, or has a value that satisfies business logic. `getInt("units")` can throw `IllegalArgumentException` if the field does not exist or cannot be validly converted to `int`. For nested object fields, any `null` part can cause nested path access to fail; you must check.

## 5. Reading `RecordedEvent` Properly: Type, Timestamp, Duration, Thread, and Stack

| `RecordedEvent` API | Returns | Usage |
| --- | --- | --- |
| `getEventType()` | `EventType` | Categorize and inspect schema. |
| `getStartTime()` | `Instant` | Place the event on a timeline. |
| `getEndTime()` | `Instant` | End time; for instant events, usually equal to start. |
| `getDuration()` | `Duration` | Event duration according to the type's semantics. |
| `getThread()` | `RecordedThread` or `null` | Inspect the thread that committed the event, if recorded. |
| `getStackTrace()` | `RecordedStackTrace` or `null` | Analyze the call stack if the recording enabled/captured stacks. |
| `hasField(String)` | `boolean` | Check field existence before reading. |
| `getInt/getLong/getString/getBoolean` | Typed value | Read fields matching name/type. |
| `getValue(String)` | General field value | When an object/nested field is needed and schema has been verified. |

Be careful to understand correctly:

- `getStartTime()` and `getEndTime()` are **`Instant` points in time**, not millisecond counts used directly for summation.
- `getDuration()` is **elapsed event duration**, **not automatically equal to CPU time**. An event waiting on a file/socket/lock can have a long duration but very little CPU time.
- Instant events can have `duration = Duration.ZERO`; that does not mean "error event".
- `getThread() == null` or `getStackTrace() == null` is a valid result if the recording did not store that information. Do not treat null as proof that no thread/call stack existed during runtime execution.
- Events may be sampled, threshold-filtered, disabled by recording settings, or fall outside the capture window. **Recorded count ≠ actual number of business method executions** in all scenarios.
- JFR data also carries annotations like `@Timestamp`, `@Timespan`, and `@Unsigned`; choose the right typed getter and avoid blindly casting an `Object` on unchecked assumptions.

### Be Careful with Units

`Duration` can be converted across units:

```java
long millis = event.getDuration().toMillis();
long nanos = event.getDuration().toNanos();
```

This illustrates a context where `RecordedEvent event` is already available. `toMillis()` truncates sub-millisecond fractions; if analyzing short events, keep nanoseconds or statistics at an appropriate resolution. Do not convert every duration to `int` and cause overflow.

When reporting:

- Clearly state the `Instant` time window (UTC or presentation timezone).
- Distinguish **count**, **total duration**, **elapsed wall time of the session**, **CPU samples**, and **bytes read/written**.
- Avoid summing durations of multiple threads running in parallel and concluding that total is actual elapsed wall time.
- If critical-path analysis is required, you need correlation context such as a request ID/trace ID recorded in the events or safely correlated.

## 6. Filtering by Event Type and Time

### 6.1. Type Name Is a More Reliable Filter Key Than Hardcoded IDs

In a file with multiple event types:

```java
while (file.hasMoreEvents()) {
    RecordedEvent event = file.readEvent();
    if (!"lesson.StageStep".equals(event.getEventType().getName())) {
        continue;
    }

    // Only read StageStep-specific fields here.
    String stage = event.getString("stage");
    int units = event.getInt("units");
    // Aggregate data.
}
```

This snippet is inside a scope with `RecordingFile file`; ensure `stage`/`units` exist and have the expected types. An `EventType` object may have a numeric ID in metadata, but **do not hardcode an event ID** from one recording to parse another recording: event type IDs and internal metadata can differ by JDK, file, or configuration. The **type name** is a much more verifiable filter basis when a custom event protocol defines a stable name.

### 6.2. Filtering Time with `Instant`

If you need to analyze a specific time range:

```java
Instant from = Instant.parse("2026-11-07T10:00:00Z");
Instant until = Instant.parse("2026-11-07T10:05:00Z");

while (file.hasMoreEvents()) {
    RecordedEvent event = file.readEvent();
    Instant start = event.getStartTime();
    if (start.isBefore(from) || !start.isBefore(until)) {
        continue;
    }
    // Event has start within [from, until).
}
```

This snippet **only illustrates filtering**, not standalone execution; it requires importing `Instant`, having an open `RecordingFile file`, and replacing the time window with actual recording timestamps. The example filters **by start time**; for events spanning across boundaries, if the goal is to detect **overlap**, use a condition based on both start and end: `event.getEndTime().isAfter(from) && event.getStartTime().isBefore(until)`, and explicitly decide how to handle instant events lying exactly on the boundary.

**Do not assume the file is globally ordered in ascending start-time order** and `break` as soon as an event outside the window is encountered, unless the API/format/tool guarantees that ordering in your scenario. Iterating over all events in the file and filtering each one is the safe choice, especially when comparing across multiple threads/chunks.

## 7. Aggregating While Iterating, Avoiding Retaining All Events

For large files, a good approach is to maintain **cumulative statistics**:

```java
Map<String, Long> countByType = new TreeMap<>();

try (RecordingFile file = new RecordingFile(path)) {
    while (file.hasMoreEvents()) {
        RecordedEvent event = file.readEvent();
        String type = event.getEventType().getName();
        countByType.merge(type, 1L, Long::sum);
    }
}
```

This is a snippet inside a method with `Path path` and imports for `Map`/`TreeMap`/`RecordingFile`/`RecordedEvent`; `IOException` must be handled. Memory grows only with the **number of groups** (event types), not with the **total number of occurrences**. When dynamically grouping by high-cardinality fields (thread ID/request ID/URL), you still need key limits, quotas, and aggregation policies to avoid millions of map entries.

Contrast with:

```java
List<RecordedEvent> all = RecordingFile.readAllEvents(path);
```

`readAllEvents` is a real API in Java 11, useful for small files and short tests, but **Javadoc explicitly states it is not intended for large files**. When bringing JFR into an analysis pipeline with long-running data or many events, prefer `RecordingFile` and `hasMoreEvents/readEvent` to avoid forcing everything into RAM.

### Counting Occurrences Differs from Summing Durations and Sample Statistics

The total `RecordedEvent` count read is only the number of **events actually stored by the recording**. Built-in events such as method sampling, allocation, and periodic CPU samples have collection mechanisms that differ from custom events committed on every occurrence. When displaying a dashboard:

- Label **count of recorded events** instead of "total method calls" if using samples.
- For durations, state the unit and how overlap is handled.
- For percentages, state the denominator, window, and event settings.
- For custom events, note `@Threshold`, `@Period`, `commit()`, and whether the type was enabled in `Recording`.
- If there is no data, state "no events were recorded in this window under the settings used", **do not** infer that the activity definitely did not occur.

## 8. Complete Java 11 Program: Generating a Real Recording Then Iterating Event-by-Event

To give the lesson **real input**, write a single Java source program **`RecordingFileWalkDemo.java`** with two modes:

- **`capture`:** creates JFR recording `sample.jfr` with three `lesson.StageStep` events (load 5, transform 7, save 11) and one `lesson.Marker` event (done).
- **`inspect`:** opens that exact file with `RecordingFile`, reads `readEventTypes()` to verify the schema, iterates **event-by-event** via `hasMoreEvents/readEvent`, filters types, uses `hasField`/typed getters, aggregates `units` by stage, and checks for non-negative durations.

The program is designed for **deterministic stdout**, independent of timestamps, file size, internal IDs, thread IDs, or other JDK events. `TreeMap` sorts stage names alphabetically when printing; do not infer that this is the order in which events occurred.

**The recording is created using the official JFR API inside the JVM itself** — not a fake list of objects claiming to parse a JFR file. The code accesses no network, writes no sensitive data, and writes only the file specified by the learner in the test directory.

### 8.1. Source Code `RecordingFileWalkDemo.java`

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Map;
import java.util.StringJoiner;
import java.util.TreeMap;
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.EventType;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public final class RecordingFileWalkDemo {
    @Name("lesson.StageStep")
    @Label("Stage step")
    @Category({"Lesson", "Workflow"})
    public static class StageStep extends Event {
        @Label("Stage")
        public String stage;
        @Label("Units")
        public int units;
    }

    @Name("lesson.Marker")
    @Label("Marker")
    public static class Marker extends Event {
        @Label("Message")
        public String message;
    }

    private static void capture(Path output) throws IOException {
        try (Recording recording = new Recording()) {
            recording.enable(StageStep.class).withThreshold(Duration.ZERO)
                    .withoutStackTrace();
            recording.enable(Marker.class).withThreshold(Duration.ZERO)
                    .withoutStackTrace();
            recording.start();

            String[] stages = {"load", "transform", "save"};
            int[] amounts = {5, 7, 11};
            for (int i = 0; i < stages.length; i++) {
                StageStep e = new StageStep();
                e.stage = stages[i];
                e.units = amounts[i];
                e.begin();
                e.end();
                e.commit();
            }
            Marker m = new Marker();
            m.message = "done";
            m.commit();

            recording.stop();
            recording.dump(output);
        }
        System.out.println("recording-created=" + Files.isRegularFile(output));
    }

    private static void inspect(Path input) throws IOException {
        long stages = 0;
        long markers = 0;
        long totalUnits = 0;
        boolean fieldsOk = true;
        boolean durationOk = true;
        Map<String, Integer> totalsByStage = new TreeMap<>();

        try (RecordingFile file = new RecordingFile(input)) {
            boolean stageTypeFound = false;
            for (EventType type : file.readEventTypes()) {
                if ("lesson.StageStep".equals(type.getName())) {
                    stageTypeFound = type.getFields().stream()
                            .anyMatch(field -> "stage".equals(field.getName()))
                            && type.getFields().stream()
                            .anyMatch(field -> "units".equals(field.getName()));
                }
            }

            while (file.hasMoreEvents()) {
                RecordedEvent event = file.readEvent();
                String name = event.getEventType().getName();
                if ("lesson.StageStep".equals(name)) {
                    fieldsOk &= event.hasField("stage")
                            && event.hasField("units");
                    String stage = event.getString("stage");
                    int units = event.getInt("units");
                    stages++;
                    totalUnits += units;
                    totalsByStage.merge(stage, units, Integer::sum);
                    durationOk &= !event.getDuration().isNegative();
                } else if ("lesson.Marker".equals(name)) {
                    markers++;
                }
            }

            StringJoiner joined = new StringJoiner(",");
            totalsByStage.forEach((name, units) ->
                    joined.add(name + ":" + units));
            System.out.println("stage-type-found=" + stageTypeFound);
            System.out.println("stage-events=" + stages);
            System.out.println("marker-events=" + markers);
            System.out.println("units-total=" + totalUnits);
            System.out.println("by-stage=" + joined);
            System.out.println("fields-present=" + fieldsOk);
            System.out.println("durations-nonnegative=" + durationOk);
        }
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: capture|inspect <file.jfr>");
        }
        Path file = Path.of(args[1]);
        switch (args[0]) {
            case "capture":
                capture(file);
                break;
            case "inspect":
                inspect(file);
                break;
            default:
                throw new IllegalArgumentException("Unknown command");
        }
    }
}
```

### 8.2. Compiling and Running

Use **JDK 11 or later** with the `jdk.jfr` module (a JDK installation supporting Flight Recorder). The `--release 11` flag forces the compiler to use only syntax and public APIs compatible with Java 11.

```bash
javac -encoding UTF-8 --release 11 RecordingFileWalkDemo.java
java RecordingFileWalkDemo capture sample.jfr
java RecordingFileWalkDemo inspect sample.jfr
```

**Verified exact eight-line stdout:**

```text
recording-created=true
stage-type-found=true
stage-events=3
marker-events=1
units-total=23
by-stage=load:5,save:11,transform:7
fields-present=true
durations-nonnegative=true
```

The lines above are the consecutive outputs from the two runs: `capture` prints the first line, `inspect` prints the next seven lines.

### 8.3. Exact Explanation of the Output

1. **`recording-created=true`:** the `sample.jfr` path exists as a regular file after `Recording.stop()` and `dump(...)`. This is a **real JFR file**, not a text file.
2. **`stage-type-found=true`:** `readEventTypes()` finds an `EventType` named `lesson.StageStep` with fields `stage` and `units`. That verifies the metadata is understood by the parser; it is not an occurrence counter.
3. **`stage-events=3`:** the loop reads three `RecordedEvent` instances with exact type name `lesson.StageStep`; only the filtered type is counted.
4. **`marker-events=1`:** the second event, `lesson.Marker`, is also in the same recording; the code explicitly filters so it does not add a `units` field that Marker does not have.
5. **`units-total=23`:** the three values `5 + 7 + 11`, which are application data generated by the fixture; not JFR byte counts or CPU utilization.
6. **`by-stage=load:5,save:11,transform:7`:** `TreeMap` sorts by **name**, not by timestamp. The fixture's capture order is load, transform, save.
7. **`fields-present=true`:** each StageStep read has both required fields. The code still relies on typed getters based on a fixture-controlled schema; when reading external files, check **types as well** if the schema can change.
8. **`durations-nonnegative=true`:** the StageSteps have no negative durations. The test does not assert that the steps took a fixed number of milliseconds; the duration can be very small or zero.

The program also creates `Marker.message="done"`, but does not print this string to stdout because the example focuses on **separating and processing event types**. Readers can use the `jfr print` tool to inspect Marker data.

### 8.4. Independent Verification with the JDK CLI

In the same directory containing `sample.jfr`:

```bash
jfr summary sample.jfr
jfr print --events lesson.StageStep,lesson.Marker sample.jfr
```

In the test environment where this was run:

- `jfr summary` reported **`lesson.StageStep`: 3** and **`lesson.Marker`: 1**.
- `jfr print` output three `lesson.StageStep` events with `stage=load/transform/save`, `units=5/7/11`, along with one `lesson.Marker` with `message="done"`.

`jfr` may additionally print timestamps, durations, thread IDs, stack metadata, and other system fields; this data is determined by the runtime. File size and internal event types also vary depending on JDK/OS/configuration, so **do not hardcode the file byte count** as an assertion.

To view type layout and machine-readable formats when supported by the tool, you can use:

```bash
jfr metadata sample.jfr
jfr print --json --events lesson.StageStep sample.jfr
```

`jfr print --json` is an **export step from the JFR file**, not proof that the original file was JSON.

## 9. Building Reusable Analysis Functions

After understanding the demo, a practical pipeline can be separated into:

- **File validation:** verify the path is within an allowed directory, permissions, size, origin, and openable format.
- **Reader:** create `RecordingFile` inside a try-with-resources scope; do not keep the reader alive arbitrarily long.
- **Schema adapter:** know which event type names/field names the parser version supports, detecting missing or mistyped fields.
- **Filter:** specify event type, time window, thread, duration/threshold, and business conditions.
- **Aggregator:** keep statistical state sufficiently small (count, sum, min/max, cardinality-bounded histogram).
- **Reporter:** publish results, units, timeframe, recording settings, and data limitations.

An application-defined event-processing API might take a callback like:

```java
interface EventVisitor {
    void accept(RecordedEvent event);
}
```

This is an **illustrative definition**, not a public interface in `jdk.jfr`; using it requires a wrapper managing the file source and handling `IOException`. Example adapter:

```java
static void walk(Path path, EventVisitor visitor) throws IOException {
    try (RecordingFile f = new RecordingFile(path)) {
        while (f.hasMoreEvents()) {
            visitor.accept(f.readEvent());
        }
    }
}
```

The code above is only a snippet within the same class that declared `EventVisitor` and imports; `RecordingFile` is still closed even if the callback throws a runtime exception.

**Watch out for object lifetime:** do not assume keeping `RecordedEvent` instances in a list is an optimal snapshot for a multi-gigabyte file, even though it is a Java object read from disk. If you need to retain fields after the loop, prefer creating a small DTO containing only the needed fields; discard high-cardinality object graphs/stack traces to protect RAM.

## 10. Compatibility Across Recordings from Different JDKs and Event Schemas

Recordings from different JDKs may vary in:

- **Binary format/version:** an overly old reader may fail to parse a file created by a newer JDK.
- **Event type list:** JDK events may be added, changed, or absent depending on configuration.
- **Field names/types:** an event may gain fields, change a field/annotation, or have different nested values.
- **Timespan/timestamp annotations:** raw data may use different units/encodings; typed getters help interpret them accurately.
- **Stack/thread metadata:** may not be enabled/recorded; `null` results are normal.
- **Sampling/threshold:** the same event name can have different recorded occurrence counts because recorder configurations differ.

Compatibility principles:

1. Check the **JDK version that wrote the file** and the **JDK running the reader**.
2. Inspect `readEventTypes()` upfront or check specific types inside the loop.
3. Rely on **type name + field metadata**, not hardcoded numeric IDs.
4. Prefer parsing only needed fields and **ignoring unknown fields** if the protocol permits.
5. For missing/mistyped required fields, report **unsupported schema** instead of silently defaulting to 0/null.
6. Write integration tests with a corpus of files from the JDK versions supported by the product.
7. If legacy tooling cannot read new files, use an **updated reader in a separate analysis environment**; there is no need to alter the production JVM just for reading.
8. With `--release 11`, use only APIs **present in Java 11**; do not copy newer helpers from JDK 21/25 Javadoc without checking `@since`.

### A Safer Field Validation Pattern

```java
EventType type = event.getEventType();
boolean unitsAsInt = type.getFields().stream()
        .anyMatch(f -> "units".equals(f.getName())
                   && "int".equals(f.getTypeName()));
if (!unitsAsInt) {
    throw new IllegalArgumentException(
            "Unsupported event schema: " + type.getName());
}
int units = event.getInt("units");
```

This is a snippet based on `RecordedEvent event` and requires importing `EventType`. Compared to only `hasField("units")`, it checks **both name and type** in the schema before reading. If a data source uses an unsigned annotation, numeric widening, or a different field type, logic should be designed per the event specification rather than unchecked casting.

**Do not treat an `EventType` field label "Units" as identical to field name `units`.** GUIs may display a friendly label, while typed getter APIs use the exact **field name**.

## 11. Resilience and Performance When Iterating Large Files

A `.jfr` file can be recorded over many minutes or hours, containing many chunks/events. Even if the consumer loop does not load all events into a `List`, the application can still spend CPU/RAM/disk I/O decoding metadata and reading event payloads.

Points to control:

| Risk | Design Approach |
| --- | --- |
| `readAllEvents` on large files | Use `RecordingFile` to iterate event-by-event. |
| Storing full `RecordedEvent` objects in a large list | Aggregate on the fly; keep only small DTOs or bounded Top-N. |
| Extremely high cardinality of `Map<key,count>` | Choose appropriate keys, cap groups, apply windowing, or spill to quota-bounded storage. |
| Parsing untrusted files | Do not let the parser process files from uncontrolled sources inside a privileged process; isolate/limit resources. |
| Corrupted/truncated files | Catch I/O errors; do not emit a complete report from partial data without marking it partial. |
| Unknown event types/schemas | Safely ignore if irrelevant, or report incompatible schema when required fields are missing. |
| Duration overflow when summing | Use `long` or controlled `Duration`, clearly stating units/limits. |
| Logging every event | Log only sampled/anonymized summaries; avoid accidentally printing secrets, paths, or sensitive stack traces. |
| Comparing non-equivalent recordings | Record window duration, workload, event settings, JDK/runtime, and sampling rate. |
| Reading a file still being written | Prefer a completed dump/snapshot before analyzing; verify file/permissions. |

JFR data can contain details such as command-line args, hostnames/paths, stack frames, thread names, class names, and **custom event fields**. Do not automatically send raw files or event JSON to public chat, public issue trackers, or unapproved third-party services.

### A "Fail Visibly" Principle

If a read error occurs **after iterating 50,000 events**, the application should not silently output `success=true` with statistics from those 50,000 events and mislead users into thinking that is the entire recording. Instead:

- Report the sanitized file/source and error category.
- Mark as **partial/incomplete**, or fail the reporting transaction if complete statistics are required.
- Do not repair/reconstruct the original binary file by guessing corrupted data.
- You may retry with a **completely dumped recording** or an appropriate reader, but do not assume retrying the same operation will succeed when the data itself is corrupted.

## 12. Common Error Scenarios and Diagnostics

| Symptom | Possible Cause | Reasonable Action |
| --- | --- | --- |
| `NoSuchFileException` on open | Wrong path, file not yet dumped, or moved. | Check path and access permissions; do not guess and read another file. |
| `IOException` creating `RecordingFile` | Not a JFR file, corrupted file, reader doesn't understand format, or I/O error. | Verify file is from a trusted source; try `jfr summary` with a compatible reader. |
| `EOFException` from `readEvent()` | Called when no events remain. | Iterate with `hasMoreEvents()` first; do not treat EOF as a valid occurrence. |
| Custom event not seen | Event disabled, not committed (`commit`), different threshold/sampling/recording window, or wrong name filter. | Check recording config, `readEventTypes()`, and `jfr summary`. |
| `hasField` returns false | Different schema or mismatched field name. | Inspect `EventType.getFields()`; do not fabricate default values. |
| `getInt/getString` throws exception | Getter does not match field type or name. | Check `ValueDescriptor.getTypeName()` first. |
| `getStackTrace() == null` | Stack trace disabled or not recorded for the event. | Check recording settings; do not infer "no stack existed". |
| Duration equals 0 | Instant event or duration too short/resolution limit. | Check event semantics; do not automatically flag as error. |
| Very large file causes out-of-memory | Using `readAllEvents` or keeping too many DTOs/groups. | Use streaming iteration and bound cardinality/memory. |
| Reports `event count = 0` even though app ran | Recording didn't enable type, threshold, sampling, or time window. | Cross-check config and target events; do not infer activity didn't happen. |
| Newer reader/GUI shows differently from older reader | Different JDK/JMC version or event schema. | Cross-check metadata and tool versions; test against that exact file. |
| Unusually high "CPU time" figure | Summing elapsed durations across multiple threads or I/O waits. | Separate wall time, blocked time, and CPU samples. |
| Output partially missing because file was truncated | I/O/chunk error occurred after some events. | Report incomplete; do not claim full scan succeeded. |

## 13. Testing Strategy for JFR Consumers

Do not just test that `new RecordingFile(...)` succeeds. Also verify **content and semantics**:

| Test | Fixture | Expected Result |
| --- | --- | --- |
| **Valid single-type file** | Record a few `lesson.StageStep` custom events. | `hasMoreEvents/readEvent` iterates exact count/type. |
| **Multiple types in same file** | StageStep + Marker as in section 8. | Sum `units` only for StageStep; Marker counted separately. |
| **Metadata** | `readEventTypes()` and StageStep fields. | Contains `stage` and `units` with matching types. |
| **Aggregation** | StageStep load=5/transform=7/save=11. | Count=3, total=23, groups accurate. |
| **Timestamp/duration** | Events with `begin/end`. | Do not assume fixed millis; duration non-negative. |
| **Unknown event type** | Recording contains extra JVM/custom events. | Safely skipped without breaking filtered stats. |
| **Different schema version** | File with renamed/retyped field. | Adapter rejects with clear error or uses explicit compatibility branch. |
| **Empty file / missing target type** | Recording has no occurrences of the type. | Count = 0, while noting settings may be the reason. |
| **Corrupted/truncated file** | Truncated copy / non-JFR file. | Reports `IOException` or appropriate error; does not report false success. |
| **Large recording** | Multi-chunk file with millions of occurrences. | Memory scales with bounded groups/DTOs, not linearly from retaining every event. |
| **Sensitive data** | Fixture has fields requiring masking before output. | Reporter does not print raw secrets/PII/stack dumps outside policy. |
| **JDK versions** | Files from JDK versions supported by the product. | Reader parses valid schemas or reports incompatibility instead of guessing. |

Section 8 is a **consumer-API-level unit/integration test**, because it both creates a **real JFR file** and reads it back using `RecordingFile`. When developing a production parser, also maintain **golden files** from different JDK versions and cross-check tests using `jfr summary`/`jfr print`.

Note: test data can vary in file size/timestamps across runs, so **do not** write assertions comparing the entire binary file byte-for-byte or `Instant.now()`. Assert deterministic properties: types, field values, counts, grouping, duration validity, and successful read paths.

## 14. Important Misconceptions

| Misconception | Reality |
| --- | --- |
| "`RecordingFile` is how you record JFR." | It **reads** files; `Recording` is the API controlling collection and dumping. |
| "`readEventTypes()` returns all occurrences." | It returns **event type metadata**, not a list of occurrences. |
| "`hasMoreEvents()` returns an event." | It only returns a `boolean`; `readEvent()` is needed to get the occurrence. |
| "`readEvent()` can be called indefinitely and returns `null`." | When no events remain, Javadoc describes `EOFException`; check `hasMoreEvents`. |
| "`readAllEvents` is always better than a loop." | It can hold every event in RAM; Oracle recommends it only for small files. |
| "Each JFR file has only one event type." | One recording can contain many event types, including JVM and custom events. |
| "An event type ID in one file stays the same across all files." | Do not hardcode numeric IDs; use type names/schemas. |
| "`getDuration` measures exact CPU time." | No: it is typically the event's **elapsed duration**; waiting on I/O/locks can also lengthen it. |
| "No events means that activity didn't happen." | It may be due to settings, sampling, threshold, or recording window. |
| "If present, `getThread`/`getStackTrace` are guaranteed non-null." | This information may not have been recorded. |
| "`hasField` true proves the field has the right type." | Check field type/schema before typed getters for multi-version sources. |
| "Accessing `thread.group.parent.name` is always safe." | Nested objects can be null, causing errors; check each level per schema. |
| "The reader will always return events sorted globally by start time." | Do not rely on an unguaranteed assumption to stop filtering early. |
| "A `.jfc` file is a recording for `RecordingFile` to read." | No: `.jfc` is **recording settings**, distinct from a `.jfr` file. |
| "A `.jfr` file is JSON." | No: it is a binary format; JSON is only an **export** format produced by tools. |
| "Having Java 11 automatically gives you the JMC GUI." | No: JMC is distributed separately, not bundled as a window with every JDK 11. |
| "JFR files from the Internet can be parsed freely." | `RecordingFile` Javadoc requires **trusted sources**; isolate/limit resources if untrusted sources must be processed. |
| "If part of the file parsed, you can report complete results." | No: mid-stream errors must be marked partial or failed per reporting requirements. |
| "New APIs in JDK 25 docs definitely run on Java 11." | No: check the Javadoc for your exact version and compile with `--release 11`. |

## 15. Java 11+ Implementation Checklist for a `RecordingFile` Reader

1. Accept only valid **`.jfr`** files from authorized sources; check read permissions and size quotas.
2. Use the **`jdk.jfr`** module and **`jdk.jfr.consumer`** package; do not manually parse binary files with `InputStream`/regex.
3. Open `RecordingFile` inside **try-with-resources** to close it in all cases.
4. If the schema is unknown, iterate `readEventTypes()`; distinguish type metadata from occurrences.
5. Iterate sequentially **`hasMoreEvents()` → `readEvent()`**, avoiding reading past EOF.
6. Filter `getEventType().getName()` before reading type-specific fields.
7. Check `hasField` and **`ValueDescriptor` type** if compatibility across multiple JDKs is needed.
8. Use `getStartTime/getEndTime/getDuration` with proper units/semantics; handle nullable thread/stack trace.
9. Aggregate into cardinality-bounded groups; avoid `readAllEvents` or keeping all `RecordedEvent` objects for large files.
10. Separate occurrence counts from sampling estimates and CPU time; read recording settings/window before drawing conclusions.
11. If the file is corrupted/reader errors out, report **incomplete/failed** with follow-up action; do not output partial figures as a full scan.
12. Test multi-type files, missing fields, mistyped fields, out-of-window timestamps, large files, and cross-version files.
13. Protect sensitive data: do not arbitrarily log full events, stack traces, command lines, paths, secrets, or user info.
14. Cross-check independently with **`jfr summary`**, `jfr print --events`, and metadata when needed.
15. Maintain Java 11 compatibility using `javac --release 11`; rely only on currently applicable knowledge/APIs rather than legacy JDK 8 commercial JFR flags or newer APIs missing from the target.

### Official Documentation Sources

- [Oracle Java SE 11 — `jdk.jfr.consumer.RecordingFile`, `hasMoreEvents/readEvent` loop, `readEventTypes`, and `readAllEvents`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html)
- [Oracle Java SE 11 — `jdk.jfr.consumer.RecordedEvent` and timestamps/durations](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html)
- [Oracle Java SE 11 — `jdk.jfr.consumer.RecordedObject`, `hasField`, and typed getters](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html)
- [Oracle Java SE 11 — `jdk.jfr.EventType` and event type information](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventType.html)
- [Oracle Java SE 11 — `jdk.jfr.ValueDescriptor` (field name/type)](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/ValueDescriptor.html)
- [Oracle Java SE 11 — `jdk.jfr.Recording`, `enable`/`start`/`stop`/`dump`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html)
- [Oracle Java SE 11 — `jdk.jfr` module](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/module-summary.html)
- [OpenJDK JEP 328 — Flight Recorder integrated into OpenJDK 11](https://openjdk.org/jeps/328)
- [Oracle Java SE 25 — `RecordingFile` to verify the API remains current](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html)
