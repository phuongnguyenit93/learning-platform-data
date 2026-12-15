# Reading JFR Recordings: Filtering by Type, Time Range, and Context (Java 11)

## 1. Why Must a JFR Recording Be Filtered?

A **JDK Flight Recorder (JFR)** file can hold thousands to millions of events from the JVM, JDK, and application: GC, CPU sampling, thread park, lock contention, file/socket I/O, and custom events. When investigating an incident, printing an entire `.jfr` file usually creates too much noise and obscures the root cause.

Three foundational questions:

1. **Which event type?** For example `jdk.GarbageCollection`, `jdk.SocketRead`, or custom type `lesson.Work`.
2. **Which time range?** Interested only in 10:02–10:05 UTC, or the interval before/after a latency spike.
3. **Which context?** Only events with `operation="load"`, `outcome="OK"`, a safe correlation code, or belonging to the target thread/stack/call site under investigation.

A systematic approach is **filtering by intersection (AND)** across all three dimensions, and only then aggregating counts, durations, byte counts, or anomaly detection. In Java 11, you can use **`jdk.jfr.consumer.RecordingFile`** and **`RecordedEvent`** to read a JFR file event-by-event without loading the entire file into the heap.

**Lesson goal:** understand type/time/context properly, use `Instant` and half-open intervals `[from, to)`, validate field schemas before reading, distinguish start time from duration overlap, run a complete Java 11 example, use the `jfr` CLI when appropriate, and avoid performance/privacy/correlation pitfalls.

**Version scope:** JFR was integrated into OpenJDK 11 under JEP 328. `RecordingFile`, `RecordedEvent`, `EventType`, and `RecordedThread` remain supported on modern JDKs. Do not use `RecordingStream` in code that must compile with `--release 11`: **JFR Event Streaming arrived in JDK 14 (JEP 349)**. This lesson uses Java 11 APIs and rules that still apply today.

## 2. Reading Diagram: File → Event → Predicate → Result

```text
                         incident.jfr
                              |
                    RecordingFile(path)
                              |
                       hasMoreEvents?
                              |
                          readEvent()
                              |
              +---------------+-----------------+
              |               |                 |
        Type predicate   Time predicate   Context predicate
       EventType.name    Instant [a,b)   event fields/thread
              |               |                 |
              +---------------+-----------------+
                              |
                   All conditions true?
                       /             \
                     NO              YES
                      |               |
                    skip      count / duration / sum
                              |
                       minimal report
```

JFR events are already **structured**; do not parse text output of `RecordedEvent.toString()` as though each event were a stable log line. Use the API to retrieve strongly typed fields.

Key classes in Java 11:

| API | Role | Things to Remember |
| --- | --- | --- |
| `RecordingFile(Path)` | Opens a `.jfr` file | Read only from trusted sources; close with try-with-resources |
| `hasMoreEvents()` | Checks if unread events remain | Pair with `readEvent()` |
| `readEvent()` | Reads the next event | May throw `IOException` on invalid file or I/O error |
| `RecordedEvent.getEventType()` | Retrieves type metadata | `getName()` is the identifier, not `getLabel()` |
| `RecordedEvent.getStartTime()` | Start timestamp `Instant` | Good for filtering by start time |
| `RecordedEvent.getEndTime()` | End timestamp `Instant` | For instant events, end = start |
| `RecordedEvent.getDuration()` | Event `Duration` | Not every event type has a meaningful duration |
| `RecordedEvent.hasField(name)` | Checks if schema has field | Use before reading fields across JDKs/schemas |
| `getString(name)`, `getInt(name)` | Reads typed field | Wrong name/type may throw `IllegalArgumentException` |
| `RecordedEvent.getThread()` | Thread associated with event, if any | May be `null` |
| `RecordedEvent.getStackTrace()` | Stack trace, if recorded | May be `null` due to settings or event type |
| `RecordingFile.readEventTypes()` | Inspects type metadata in file | Can verify schema before filtering |
| `RecordingFile.readAllEvents(path)` | Loads all events into a `List` | Javadoc notes **not intended for large files** |

Distinguish the **event type** (declared and recorded as metadata) from a **specific record** (carrying start time, thread, values). You cannot safely call `event.getString("operation")` on every event type, because `jdk.GarbageCollection` does not have the custom event's `operation` field.

## 3. Selecting the Right Events by Type Name

### 3.1. Type Identifier Is Neither Label Nor Category

JFR has type names such as:

```text
jdk.GarbageCollection
jdk.CPULoad
jdk.JavaMonitorEnter
jdk.SocketRead
lesson.Work
```

With a custom event:

```java
@Name("lesson.Work")
@Label("Synthetic Work")
@Category({"Application", "Diagnostics"})
static class WorkEvent extends Event {
    public String operation;
}
```

This is a **snippet** placed inside another Java class; it requires importing `jdk.jfr.*`. When reading, filter by exact name:

```java
if ("lesson.Work".equals(event.getEventType().getName())) {
    // Only now read the schema specific to lesson.Work.
}
```

`@Name` is the **machine-readable identifier**. `@Label` is the display name; `@Category` is the grouping path for JFR UIs. Filtering by label can break when developers edit display text; keeping the type name fixed is much more stable for consumers.

Do not filter by simple Java class name `WorkEvent` if `@Name` specifies another name. Without `@Name`, the type name usually derives from the fully qualified class name, though refactoring packages/classes can change the name and lose events in old queries.

### 3.2. Event Type vs. Event Field

`jdk.CPULoad` is a type; `jvmUser` or `jvmSystem` are fields in that type's schema. `lesson.Work` is a type; fields defined by this lesson include `operation`, `context`, `outcome`, and `units`.

Do not use `hasField("outcome")` to guess that an event is `lesson.Work`: many other types may share a field name with different meanings/types. **Check the type first, then check the fields.**

Standard predicate:

```java
if (!"lesson.Work".equals(event.getEventType().getName())) {
    continue;
}
if (!event.hasField("context") ||
    !event.hasField("operation") ||
    !event.hasField("outcome") ||
    !event.hasField("units")) {
    throw new IOException("Unexpected Work event schema");
}
```

This is a **snippet inside a `throws IOException` method** with a `RecordedEvent event` variable inside a read loop. The complete program later uses this exact pattern.

### 3.3. Filtering One or More Types

If GC and monitor contention are needed:

```java
String name = event.getEventType().getName();
if (!"jdk.GarbageCollection".equals(name) &&
    !"jdk.JavaMonitorEnter".equals(name)) {
    continue;
}
```

This is a **snippet** allowing two types (**OR**). Afterward, branch per type to read the right fields. Do not run `getInt("units")` for all events just because those types passed the filter.

In large applications, you can use an immutable `Set<String>` for the type name list; however, the type set must come from an approved configuration—do not let users pass unbounded regex/glob patterns over massive files without setting quotas.

## 4. Filtering by Time Range: Using `Instant` and Explicit Boundaries

### 4.1. Representing Timestamps with Time Zones

`RecordedEvent.getStartTime()` returns a `java.time.Instant`, representing a point on the timeline independent of display time zone. A consumer API should accept from–to in **ISO-8601 format with offset**, then normalize to `Instant`.

Example:

```java
Instant from = Instant.parse("2026-11-07T03:00:00Z");
Instant to = Instant.parse("2026-11-07T03:05:00Z");
```

These two lines are a **snippet** requiring `java.time.Instant`. They use **illustrative timestamps** with no accompanying real recording file. The `Z` suffix means UTC; when users input local time, convert explicitly via `ZonedDateTime`/`OffsetDateTime` before comparing with `Instant`. Avoid timezone-less strings like `"2026-11-07 10:00"` and guessing the server's time zone.

### 4.2. Defining the Half-Open Interval `[from, to)`

When filtering by **start time**:

- **Include** the event if `start >= from`.
- **Exclude** the event if `start >= to`.
- Equivalent to `!start.isBefore(from) && start.isBefore(to)`.
- Require `from.isBefore(to)`; if reversed or equal, handle as invalid input or empty result per API contract.

```java
Instant start = event.getStartTime();
boolean inWindow =
        !start.isBefore(from) && start.isBefore(to);
```

Half-open intervals eliminate double counting at the junction between two adjacent windows:

```text
Window A: [10:00:00Z, 10:05:00Z)
Window B: [10:05:00Z, 10:10:00Z)

Event starting at exactly 10:05:00Z:
  Not in A
  In B
```

If both ends were **closed** `[from,to]`, an event right on the shared boundary could be counted twice across consecutive windows. If both ends were open, boundary events could be missed.

### 4.3. Start Time vs. Events Overlapping the Interval

A **duration event** has `startTime` and `endTime`. When querying events that **started** within an interval, use `getStartTime` as above. When looking for events with **at least part of their duration** occurring in the interval, the predicate differs:

```java
boolean overlaps =
        event.getStartTime().isBefore(to) &&
        event.getEndTime().isAfter(from);
```

For two half-open intervals with **positive duration** `[eventStart,eventEnd)` and `[from,to)`, the condition holds when their intersection is non-empty. However, for **instant events** (`start=end`), this overlap predicate is **not** equivalent to "timestamp lies in window". To handle both, for example:

```java
boolean match;
if (event.getStartTime().equals(event.getEndTime())) {
    Instant at = event.getStartTime();
    match = !at.isBefore(from) && at.isBefore(to);
} else {
    match = event.getStartTime().isBefore(to) &&
            event.getEndTime().isAfter(from);
}
```

This is a **snippet**, not a standalone runnable program; it requires `RecordedEvent event` and valid `Instant from/to`. In the main demo, we **filter only by start time**, so output does not depend on overlap cases.

**Important example:** an I/O event starts at 10:04:59 and ends at 10:05:02. If the window is `[10:05:00,10:06:00)`, filtering by **start** excludes it; filtering by **overlap** includes it. The two approaches serve different purposes; neither is universally the only right one.

### 4.4. Timestamps Are Not Absolute Processing Order

JFR stores high-precision timestamps, yet do not assume:

- Every event is printed in the same logical order as business transactions.
- Duration/stack samples reflect every real operation.
- Two events on different threads share a *happens-before* relationship just because their timestamps are close.
- The UI's time zone matches the recording or reading machine's time zone.
- Absence of events in a window means the application did no work at all.

In multi-JVM/multi-host investigations, clock skew and infrastructure time sync affect comparing timestamps across multiple files. `Instant` aligns timestamps on a common timeline; it does not automatically fix clock drift.

## 5. What Is "Context" When Reading a JFR File?

The word **context** can refer to very different things. To filter accurately, state the **source and semantics** of the context:

| Context Source | Example | Automatically Available? | How to Filter |
| --- | --- | --- | --- |
| **Custom field** | `context="run-demo"` | **Only when code recorded it** | `hasField` and `getString("context")` |
| **Operation code** | `operation="load"` | Only when event schema has that field | Match exact fixed code |
| **Outcome/error class** | `outcome="OK"` or error code | Depends on event type | Filter with matching field type/semantics |
| **Thread** | `event.getThread().getJavaName()` | May be present, depends on event/settings | Check `null` and compare thread name safely |
| **Stack trace** | Method/class in call stack | May be absent if disabled | `getStackTrace()` + inspect frames |
| **Event category** | `Application / Diagnostics` | Type metadata if present | `EventType.getCategoryNames()` |
| **JVM/process metadata** | JVM name, process ID, host | Depends on event/file/environment | Read appropriate metadata; do not infer from absent fields |
| **Distributed trace/span** | Safe correlation token | **Not present by default** just from using JFR | Must integrate via approved library/protocol |

**JFR does not automatically attach a distributed trace ID to every event in a Java 11 JVM.** If per-request correlation is needed, the application must put an allowed correlation code into a **custom event**, or use a trace-context integration tool with dedicated design and security.

Do not use **user emails, access tokens, session cookies, raw URLs, or request bodies** as context. JFR files can be dumped and shared with investigation teams. Use the synthetic code `run-demo` in lessons; in real systems use short-lived, secret-free codes with an appropriate retention policy.

### 5.1. What Should a Context String Look Like?

In the example, `context="run-demo"` is a **synthetic test code**, identifying no user or partner. When extending:

- `operation`: value from a stable catalog, e.g., `load`, `transform`, `save`.
- `outcome`: safe code, e.g., `OK`, `ERROR`, `TIMEOUT`.
- `context`: non-secret, short-lived correlation code, added only if needed to identify a specific event group.
- `units`: primitive number for summing/averaging without storing raw payloads.

Avoid attaching hundreds of large `String` fields or calling `toString()` on business objects: it increases CPU/heap/recording size and easily exposes PII/credentials.

### 5.2. Thread Is Not Synonymous with Request

In backends using thread pools, one thread can process **many requests sequentially**. One reactive/async request can run across **multiple threads**. Thus, `RecordedEvent.getThread()` is a **technical investigation hint**, not a reliable request identifier.

```java
RecordedThread thread = event.getThread();
String threadName = thread == null
        ? "(no-thread)" : thread.getJavaName();
```

This is a **snippet** requiring `import jdk.jfr.consumer.RecordedThread` and a `RecordedEvent event`. Do not filter solely by `pool-1-thread-3` and conclude all events belong to the same request.

### 5.3. Stack Traces May Not Exist

```java
RecordedStackTrace stack = event.getStackTrace();
if (stack != null) {
    // Only inspect frames when JFR actually recorded a stack trace.
}
```

This is a **snippet** requiring `jdk.jfr.consumer.RecordedStackTrace`. A recording may disable `stackTrace` to reduce overhead; an event type may not capture stacks, or sampling/thresholds may have their own rules. **Having no stack** does not mean the operation "went through no methods".

When you truly want to filter by method, iterate `RecordedFrame`/`RecordedMethod` and match class/method by name; check null/availability, do not parse `toString()` of the entire stack, and do not export stacks to public files.

## 6. Three-Dimensional Filtering Must Be an Intersection

A complete query:

```text
MATCH(event) =
  (event.type == "lesson.Work")
  AND (from <= event.startTime < to)
  AND (event.context == "run-demo")
  AND (event.operation == "load")
  AND (event.outcome == "OK")
```

Beneficial ordering of conditions:

1. **Type first:** avoids reading fields under the wrong schema.
2. **Time next:** typically a cheap predicate without decoding many fields.
3. **Schema check:** verifies required fields exist.
4. **Context/operation/outcome:** reads proper `String`/`int` types without arbitrary casting.
5. **Aggregate:** increments count, sums units, calculates duration, or records **only needed fields**.

```java
if (!"lesson.Work".equals(event.getEventType().getName())) {
    continue;
}
Instant start = event.getStartTime();
if (start.isBefore(from) || !start.isBefore(to)) {
    continue;
}
if (!event.hasField("context") || !event.hasField("units")) {
    throw new IOException("Unexpected Work event schema");
}
if (!wantedContext.equals(event.getString("context"))) {
    continue;
}
count++;
totalUnits += event.getInt("units");
```

This is a **snippet**; add `operation/outcome` filters if required by the query; the program in section 8 includes all of them. If a required schema field is missing, the application should **fail with a clear message** rather than silently counting 0 and concluding "no errors".

### 6.1. Condition Truth Table

Assume window `[t1,t4)` and context `run-demo`, operation `load`, outcome `OK`:

| Event | Type | Timestamp | Context | Operation | Outcome | Result |
| --- | --- | --- | --- | --- | --- | --- |
| A | `lesson.Work` | `t1` | `run-demo` | `load` | `OK` | **Keep** |
| B | `lesson.Work` | `t2` | `run-demo` | `load` | `OK` | **Keep** |
| C | `lesson.Work` | `t3` | `another-run` | `load` | `OK` | **Drop — context** |
| D | `lesson.Work` | `t4` | `run-demo` | `load` | `ERROR` | **Drop — on upper bound and outcome** |
| E | `lesson.Marker` | any | — | — | — | **Drop — type** |

This illustrates **AND**: only A+B are summed, not the union of all events satisfying any individual condition.

## 7. Sequential Reading to Keep Heap Stable

### 7.1. Recommended Reading Pattern

```java
try (RecordingFile input = new RecordingFile(pathToJfr)) {
    while (input.hasMoreEvents()) {
        RecordedEvent event = input.readEvent();
        // Filter and aggregate immediately; do not retain all events.
    }
}
```

This is a **snippet**; it requires `Path pathToJfr`, `RecordingFile`, `RecordedEvent`, and `IOException` handling. `try-with-resources` ensures the file closes even if filtering errors out.

`RecordingFile.readAllEvents(path)` can be convenient for **small files**, but Java 11 Javadoc explicitly states this method is **not intended for large files**. On multi-GB files, retaining an entire `List<RecordedEvent>` can cause heap pressure or `OutOfMemoryError`.

### 7.2. Do Not Confuse "Event-by-Event Reading" with a Random-Access Index

The `hasMoreEvents()/readEvent()` loop processes one event at a time; it does **not** turn `RecordingFile` into an indexed database optimized for arbitrary queries. To know whether an event falls in a later range, the parser may still need to scan through many events/chunks, so:

- Scope source files by incident time if possible.
- Apply the event type filter as early as possible in the program.
- Extract only needed fields; do not construct gigantic JSON structures.
- Avoid printing raw events unnecessarily, since string building and I/O are costly.
- Enforce quotas on processing time, file size, file count, and event count.
- For multi-file reports, aggregate memory-bounded metrics like counts/sums/percentiles rather than retaining all event objects.

**Do not assume that loop is O(1) CPU.** CPU cost still depends on recording size and events decoded. Its primary benefit is **not keeping all events in memory simultaneously**.

## 8. Complete Java 11 Program: Creating a JFR File and Filtering by Type, Time, and Context

This self-contained example demonstrates **all three filter dimensions** in a single JVM, without network/server dependencies or real user data. It creates:

- 4 **`lesson.Work`** events with varying `operation`, `context`, `outcome`, and `units`.
- 1 **`lesson.Marker`** event to test type filtering.
- A recording enabling only the two custom types in the test.
- A temporary `.jfr` file, read in **two sequential passes**: the first pass derives time bounds from the synthetic recording itself, and the second applies the full predicate.

**Why derive bounds from test data instead of hardcoding times?** Because `Instant.now()` and JFR execution timing vary across machines/CI. Taking the start time of the `units=2` event as `from` and the `units=7` event as `to` establishes a verifiable bounded window. `Thread.sleep(40)` merely **separates the demo data timestamps**, not to wait for JFR synchronization; the program calls `stop()/dump()` before reading.

The program **has been compiled with `javac --release 11` and verified on modern OpenJDK**. Create **`JfrWindowFilterDemo.java`**:

```java
import jdk.jfr.*;
import jdk.jfr.consumer.*;
import java.io.IOException;
import java.nio.file.*;
import java.time.Instant;

public class JfrWindowFilterDemo {

    @Name("lesson.Work")
    @Label("Synthetic Work")
    @Category({"Application", "Diagnostics"})
    static class WorkEvent extends Event {
        @Label("Operation") String operation;
        @Label("Context") String context;
        @Label("Outcome") String outcome;
        @Label("Units") int units;
    }

    @Name("lesson.Marker")
    @Label("Synthetic Marker")
    @Category({"Application", "Diagnostics"})
    static class MarkerEvent extends Event {
        String tag;
    }

    static void emit(String operation, String context,
                     String outcome, int units) {
        WorkEvent event = new WorkEvent();
        event.operation = operation;
        event.context = context;
        event.outcome = outcome;
        event.units = units;
        event.commit();
    }

    static final class Summary {
        int matches;
        int units;
    }

    static Summary scan(Path path, Instant from, Instant to,
                        String wantedContext) throws IOException {
        if (!from.isBefore(to)) {
            throw new IllegalArgumentException("Empty or reversed window");
        }
        Summary result = new Summary();
        try (RecordingFile input = new RecordingFile(path)) {
            while (input.hasMoreEvents()) {
                RecordedEvent event = input.readEvent();
                if (!"lesson.Work".equals(event.getEventType().getName())) {
                    continue;
                }
                Instant start = event.getStartTime();
                if (start.isBefore(from) || !start.isBefore(to)) {
                    continue;
                }
                if (!event.hasField("context") ||
                    !event.hasField("operation") ||
                    !event.hasField("outcome") ||
                    !event.hasField("units")) {
                    throw new IOException("Unexpected Work event schema");
                }
                if (!wantedContext.equals(event.getString("context"))) {
                    continue;
                }
                if (!"load".equals(event.getString("operation")) ||
                    !"OK".equals(event.getString("outcome"))) {
                    continue;
                }
                result.matches++;
                result.units += event.getInt("units");
            }
        }
        return result;
    }

    public static void main(String[] args) throws Exception {
        if (!FlightRecorder.isAvailable()) {
            System.out.println("jfr_available=false");
            return;
        }
        Path dump = Files.createTempFile("jfr-window-", ".jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.setToDisk(true);
                recording.enable(WorkEvent.class)
                         .withoutThreshold().withoutStackTrace();
                recording.enable(MarkerEvent.class)
                         .withoutThreshold().withoutStackTrace();
                recording.start();
                emit("load", "run-demo", "OK", 2);
                Thread.sleep(40);
                emit("load", "run-demo", "OK", 3);
                Thread.sleep(40);
                emit("load", "another-run", "OK", 5);
                Thread.sleep(40);
                emit("load", "run-demo", "ERROR", 7);
                MarkerEvent marker = new MarkerEvent();
                marker.tag = "ignore";
                marker.commit();
                recording.stop();
                recording.dump(dump);
            }

            Instant from = null;
            Instant to = null;
            try (RecordingFile input = new RecordingFile(dump)) {
                while (input.hasMoreEvents()) {
                    RecordedEvent event = input.readEvent();
                    if (!"lesson.Work".equals(event.getEventType().getName())) {
                        continue;
                    }
                    int units = event.getInt("units");
                    if (units == 2) {
                        from = event.getStartTime();
                    } else if (units == 7) {
                        to = event.getStartTime();
                    }
                }
            }
            if (from == null || to == null || !from.isBefore(to)) {
                throw new AssertionError("Cannot derive test window");
            }
            Summary result = scan(dump, from, to, "run-demo");
            System.out.println("window_valid=" + from.isBefore(to));
            System.out.println("matched_events=" + result.matches);
            System.out.println("matched_units=" + result.units);
            System.out.println("verified="
                    + (result.matches == 2 && result.units == 5));
        } finally {
            Files.deleteIfExists(dump);
        }
    }
}
```

### 8.1. Compiling and Running

On a JDK with the `jdk.jfr` module, run:

```bash
javac --release 11 -encoding UTF-8 JfrWindowFilterDemo.java
java JfrWindowFilterDemo
```

**Verified output when JFR is available:**

```text
window_valid=true
matched_events=2
matched_units=5
verified=true
```

The code does not print timestamps or file paths because they vary across runs. The synthetic data is deterministic: the first event has `units=2`, the second has `units=3`, totaling `5`. The `another-run` event has `units=5` but is excluded by context. The `units=7` event lies **right on the upper bound** `to`, so it is excluded; it also has `outcome=ERROR`, so it would still fail the predicate even if the window were widened. `MarkerEvent` is excluded immediately by type name.

### 8.2. Step-by-Step Explanation of Classes and Logic

1. **`WorkEvent`** declares a 4-field schema, category `Application/Diagnostics`, and stable name `lesson.Work`.
2. **`MarkerEvent`** has type `lesson.Marker`. Even though it shares the category, it does not pass the `lesson.Work` condition.
3. **`emit(...)`** creates an instance and calls `commit()`. These are synthetic events, unrelated to real requests or users.
4. **Recording** enables both event types with `withoutThreshold()` so very short events are not filtered out in the test; `withoutStackTrace()` avoids unneeded data.
5. The `Thread.sleep(40)` calls merely separate timestamps in the file, **not** wait for `commit()` to finish on another thread.
6. **`recording.stop(); recording.dump(dump)`** finalizes the data for analysis into a stable file.
7. **The first pass** selects `from` and `to` from the events with `units=2` and `units=7`, because this is a controlled synthetic dataset. Do not use `units`-based selection as a heuristic on production files.
8. **`scan`** validates `from < to`, opens the file, and iterates sequentially. The type predicate runs first, followed by start-time `[from,to)`, then schema fields, context, operation, and outcome.
9. **`hasField`** prevents reading missing fields; if the schema is wrong, the code fails loudly instead of silently reporting 0 events.
10. **`Summary`** keeps only `matches` and `units`, without collecting all `RecordedEvent` instances in a list.
11. **`finally`** deletes the temp file even if assertions fail; real incident files require dedicated retention and permissions.
12. `FlightRecorder.isAvailable()` handles cases where JFR is unavailable on a runtime that includes the module; a custom runtime image lacking `jdk.jfr` altogether must be configured to add the module before running the code.

**Point to remember:** the exact filter resides in `scan`. The first pass creates bounds only to test deterministic results independent of the machine's date/time. In production, pass validated user- or alert-supplied `from`/`to` bounds and call `scan` directly.

### 8.3. Why Not Pass `Instant.now()` Arbitrarily?

If you capture `Instant from = Instant.now()` right before or after `event.commit()`, you might accidentally create a boundary excluding the event due to measurement timing differences, JFR timestamp conversions, or scheduling. Deriving bounds from real events in tests is more reliable for demonstration. In production systems, incident timestamps come from monitoring and must follow a clear time zone/clock policy.

### 8.4. Cost of Two Passes

Two passes in the demo **self-construct the window**; JFR does not require two passes. When `from/to` and context are known upfront, production needs only **one pass**. Scanning multi-GB files twice increases I/O; avoid doing so without good reason.

## 9. A Filter Reusable on Real Files

When building a real-world incident analysis tool, accept explicit inputs:

```text
file      = /secure-jfr/incident.jfr
eventType = lesson.Work
from      = 2026-11-07T03:00:00Z
to        = 2026-11-07T03:05:00Z
context   = run-demo
operation = load
outcome   = OK
```

This is an **example configuration**, not a real file or incident. Parse timestamps via:

```java
Instant from = Instant.parse(fromArg);
Instant to = Instant.parse(toArg);
if (!from.isBefore(to)) {
    throw new IllegalArgumentException("from must precede to");
}
```

This is a **snippet**; the two `String fromArg/toArg` variables come from validated input; it is not a complete program. If `+07:00` offsets must be accepted, use:

```java
Instant from = java.time.OffsetDateTime
        .parse("2026-11-07T10:00:00+07:00")
        .toInstant();
```

This value **equals** `2026-11-07T03:00:00Z`. Do not adjust timestamps by manually subtracting 7 hours in scattered places; let the time API handle time zones/offsets, especially in systems running across multiple regions.

Bound the following:

- Maximum window length per business rules.
- File size and input file count.
- Allowed event types for querying, if exposed via a UI.
- Output row count/total data size; prefer aggregation and bounded pagination.
- Processing/I/O time and CPU.
- File access permissions and field sensitivity.
- Parse/unsupported-schema errors, without exposing exceptions containing raw event payloads.

## 10. Filtering at Read Time Differs from Filtering at Capture Time

Two stages must be distinguished:

| Stage | What Happens | Impact |
| --- | --- | --- |
| **Capture** | Enable `jdk.SocketRead` or custom `lesson.Work`, choose threshold/period/stack trace | Determines which events **get written** to the repository/file |
| **Consumer** | Read the file and filter by type/time/context | Selects only from events **already in the file** |

A consumer cannot "recover" events that were never recorded because:

- The event was disabled.
- Duration did not exceed the threshold.
- Sampling skipped that execution.
- Rolling retention purged older chunks.
- The recording missed the target time range.
- The JVM/process exited before dumping, or dumping failed.

For example, if the recording enabled `jdk.CPULoad` but did not enable custom `lesson.Work`, filtering for `lesson.Work` afterward yields **0 events**. That does **not** prove no `load` work occurred. Therefore, reports should state **recording configuration, file coverage, and reasons events might not be observable**.

### 10.1. Checking Schema Before Generating Reports

Java 11 allows reading stored type metadata:

```java
try (RecordingFile input = new RecordingFile(pathToJfr)) {
    boolean known = input.readEventTypes().stream()
            .anyMatch(t -> "lesson.Work".equals(t.getName()));
    if (!known) {
        System.out.println("Event type not present in file metadata");
    }
}
```

This is a **snippet** requiring `Path pathToJfr`, `RecordingFile`, and appropriate imports. Presence of metadata **does not guarantee the file contains an instance** inside your chosen window; absence of metadata requires checking the file/version/recording settings. Do not conclude a business activity did not occur just because a filter returns empty.

## 11. Using the `jfr` CLI to Quickly Filter by Type or Category

The JDK provides the `jfr` tool for inspecting JFR files. With a generated file you have permission to read:

```bash
jfr summary /secure-jfr/incident.jfr
jfr metadata /secure-jfr/incident.jfr
jfr print --events jdk.GarbageCollection /secure-jfr/incident.jfr
jfr print --events lesson.Work /secure-jfr/incident.jfr
jfr print --categories Application /secure-jfr/incident.jfr
```

**`/secure-jfr/incident.jfr` is only an illustrative path**. On Windows, use an appropriate path; read from files from trusted sources. `jfr summary` gives an overview of event counts/types; `jfr metadata` inspects type schemas; `jfr print` displays selected content.

**A subtle CLI filter combination pitfall:**

```bash
jfr print --events jdk.CPULoad --categories GC /secure-jfr/incident.jfr
```

Per the `jfr` documentation, when both `--events` and `--categories` are provided, the output includes events matching **either** filter (**OR/union**), **not** "only CPULoad belonging to GC" (AND). Therefore, **you cannot rely on this CLI combination to achieve three-dimensional filtering type AND time AND context**.

Versions of `jfr` may support `--json` or `--xml` when printing:

```bash
jfr print --json --events lesson.Work /secure-jfr/incident.jfr
```

For machine processing, JSON from the CLI can be used in a separate pipeline, provided you check tool version, schema, and output size. For Java 11, the clear, memory-controlled choice for **time + context + multi-field** conditions remains **`RecordingFile` with Java predicates**. Do not assume Java 11's `jfr print` has `--from/--to` time flags without checking `jfr help print` on your JDK.

### 11.1. The CLI Is Not an Arbitrary Query Backend

`jfr print --events ...` filters by **symbolic event name**, and `--categories` filters groups, rather than evaluating SQL-like predicates. To filter by fields like `context="run-demo"` and half-open start times, use a Java consumer or an appropriate JFR analysis tool.

In addition, `jfr print` output may contain **stack traces, hostnames, file paths, network addresses, and custom field values**. Do not paste raw dumps directly into unauthorized tickets/chats.

## 12. Context and Correlated Events Across Threads/Processes

### 12.1. A Request Does Not Stay on One Thread Forever

With executors, `CompletableFuture`, or reactive frameworks, a single request can traverse multiple threads. Conversely, a thread named `pool-worker-1` can process many requests sequentially. Therefore, filtering `getThread().getJavaName()` only answers **"events recorded on this thread"**, not **"the same request"**.

Example:

```text
HTTP request R
  ├─ thread-A: parse
  ├─ thread-B: downstream call
  └─ thread-C: write result

If all three events have context="run-demo":
  context filtering can link the right group of custom events.

If filtering only thread-A:
  B/C are easily missed.
```

**There is no automatic propagation** of application context merely from using JFR. You must design event fields and propagate correlation codes safely across async/thread boundaries. With tracing libraries, integration with trace context is possible, subject to API/version rules and privacy protection.

### 12.2. A Correlation ID Is Not a Credential

An ideal `context` code:

- Does not directly expose user identity.
- Is not a session token or bearer token usable for login.
- Is retained only for the required incident/recording lifetime.
- Has a clear namespace/scope to prevent unintended collisions.
- Does not change between events within the same correlated unit.
- Has documentation defining its meaning: request ID, batch ID, or operation group.

Even a "random" ID can correlate system usage behavior if retained long-term and joined with other sources. Design against your threat model/privacy policy; do not assume all correlation IDs are harmless.

### 12.3. Type + Thread + Stack Do Not Replace True Context

A `jdk.SocketRead` event and a custom `lesson.Work` event occurring close together on the same thread may indicate a relationship, but are **not enough to prove a causal link**. A queue/async boundary or another operation could lie in between. When establishing business causality, rely on validated explicit contexts/spans/traces, combining the JFR timeline as a diagnostic source.

## 13. Schema Compatibility Across JDK and Application Versions

Do not read fields carelessly assuming all JDK runtimes share the same schema:

- Built-in event names may change or differ in presence depending on JDK version and collector type.
- Fields may be added, retyped, or absent across JDKs/providers/runtimes.
- Custom event `@Name` and field `@Name` can change within an application.
- `getString("field")` requires type `String`; `getInt("field")` requires a compatible primitive.
- `EventType.getLabel()` is not a machine key. Use `getName()` and field descriptor lists.
- Category is a display grouping path; do not assume `@Category` is a field on each event instance.
- Event IDs (numeric metadata) can change across JVMs/sessions; do not use them as default persistent identifiers.

**How to fail clearly:** for a required schema, after confirming the type, check `hasField` first, then read with the matching getter; if missing/mistyped, return an actionable schema error. Do not silently drop invalid events and report "0 OK events", skewing the investigation.

**How to support multiple versions:** define per-schema-version adapters, or use distinct versioned type names for breaking changes. Test with real `.jfr` fixtures from supported versions rather than testing exclusively on data generated by a single new JDK.

## 14. Incident Timing, Time Zones, and Recording Boundaries

An incident often comes with a timestamp from an operator-timezone dashboard, whereas JFR stores timestamps as `Instant`. Before filtering:

1. Note the alert's time zone.
2. Convert to UTC/`Instant`.
3. Pad the window before/after reasonably to catch causes leading up to the spike (e.g., 2 minutes before, 1 minute after).
4. Choose **start-in-window** or **duration-overlap**, and document it in the report.
5. Verify the JFR file has **coverage** over that period.
6. Across multiple JVMs, check clock sync/skew.
7. Do not confuse event timestamps with the time the file was dumped/exported.

**Wrong example:** a dump file created at 10:10 does not mean all events occurred at 10:10. Dump time is only when the file was exported, not each event's timestamp. A 30-minute JFR recording can contain many timestamps prior to the dump.

**Boundary timing example:** an event starting at exactly `2026-11-07T03:05:00Z` is excluded from a window ending at that point under `[from,to)`, even if a UI formats it as `10:05:00` local time. Comparing via `Instant` avoids formatting discrepancies.

## 15. Consumer Performance and Reliability

| Risk | Common Mistake | Correct Direction |
| --- | --- | --- |
| OOME | `readAllEvents` on multi-GB files | Sequential `RecordingFile` |
| High CPU | Formatting/parsing full `toString()` even on non-matches | Filter type/time first; read only needed fields |
| Huge output | Printing millions of events | Aggregate counts/sums; cap rows/bytes |
| Wrong schema | Calling `getInt("units")` on a GC event | Check type and `hasField` |
| Wrong timestamps | Comparing locally formatted `String` timestamps | `Instant`, UTC, and boundary policy |
| Wrong filter logic | Using OR across type/time/context | AND conditions per query |
| Wrong statistics | Treating sampled events as complete behavior | Explicitly note threshold/period/sampling |
| Untrusted file | Parsing stranger-uploaded recordings in a privileged JVM | Only vetted sources, sandbox/quotas |
| Mid-stream I/O error | Treating partial stats as full results | Fail or report partial status clearly |
| Data leak | Dumping raw URLs/secrets/stacks into reports | Allowlisting, redaction, access control |
| Multi-file duplicates | Double-counting overlapping snapshot files | Check coverage/overlap/dedup policy |
| Clock differences | Joining multiple JVMs assuming synchronized timestamps | Account for NTP/clock skew margins and correlation |
| Concurrency | Sharing one `RecordingFile` arbitrarily across threads | Sequential consumer or safe file partitioning |

A filtering function is operationally safe only when bounded by **size, time, CPU, memory, read permissions, and output data**. If analyzing hundreds of recordings, consider a dedicated pipeline storing aggregated metrics instead of repeatedly loading files into giant event lists.

### 15.1. Which Events Are Recorded Depends on Capture Settings

JFR is not an exact audit log for every operation. Duration events may appear only when exceeding a `threshold`; execution samples are not method invocation counts; events may be disabled or dropped by rolling retention. Zero matches should be interpreted as **"no matching events observed in the file under these conditions"**, not "that activity did not happen in the application".

### 15.2. Reading Files from Trusted Sources

Java SE 11 Javadoc for `RecordingFile` states it should only be used with recording files from **trusted sources**. If an application allows external `.jfr` uploads, design sandboxing, file size limits, timeouts, quotas, parser isolation, least privilege, and path traversal prevention. Do not run the parser inside a JVM holding sensitive keys and high privileges and return full stacks/fields over public HTTP.

## 16. Using Filter Results to Find Root Causes, Not Just Count Events

Counting `2` events in the example is an exercise; in real investigations, convert matches into evidence-backed hypotheses.

An example workflow:

1. Metrics report a p99 latency spike.
2. Pick the UTC-normalized alert timestamp and a before/after window.
3. Verify the JFR file covers the required time range and event types.
4. Filter `jdk.JavaMonitorEnter`, `jdk.ThreadPark`, `jdk.SocketRead` in the window for waits/I/O.
5. Filter custom events by `operationCode` and `outcome` if the app is instrumented.
6. Compare duration distributions, byte counts, or stack patterns at the same time.
7. Correlate via safely recorded correlation context if present; do not assume one thread = one request.
8. Separate concurrency from causality; cross-check logs/traces.
9. Reproduce in staging with comparable load and settings.
10. Document conclusions with **recording coverage, filters, thresholds, sampling**, and limitations.

**Example:** seeing many long `jdk.SocketRead` events in the window does not prove the network service is the sole slowdown source. The service might have waited on locks or GC before I/O. Inspect the overall timeline and correlation with the slow request/operation.

## 17. Testing: Mandatory Cases

| Scenario | Test Input | Expectation |
| --- | --- | --- |
| Exact event type filter | `lesson.Work` and `lesson.Marker` in same file | Only `lesson.Work` proceeds |
| Lower bound `from` | Event starting at exactly `from` | Included |
| Upper bound `to` | Event starting at exactly `to` | Excluded |
| Reversed window | `from >= to` | Error reported; do not silently substitute another window |
| Different context | `another-run` | Excluded |
| Different operation | `transform` instead of `load` | Excluded |
| Different outcome | `ERROR` instead of `OK` | Excluded |
| Missing schema | Missing `context` field | Clear schema error, or explicit skip policy |
| Different-schema event type | Built-in GC in same file | Custom-type getters not called |
| Instant event | `start==end` | Start filtered by `[from,to)` |
| Duration crossing window | `start<from<end` | Differs between start-based and overlap-based |
| No matching events | Valid filter with no matches | Count 0, explicitly noted as not observed |
| Sampling/threshold | Event disabled/filtered at capture | Consumer cannot recover it |
| Large file | Many events, multi-GB | Sequential scan with quotas; no OOME |
| Invalid/untrusted file | Not JFR, truncated, or corrupt | `IOException` / fail closed |
| Different clock sources | JVM A/B files with different time zones/skew | Normalize `Instant`, note limitations |
| Privacy | Context with fake secret | Test detects and forbids printing secret |
| Multi-file overlap | Two dumps with overlapping time ranges | Do not double-count without a policy |

**A key test in this lesson:** the `units=2` event sits right at `from`, and the `units=7` event sits right at `to`; thus even if context/outcome change, the **boundary rule** remains deterministic. Intermediate events are retained only when type and context/operation/outcome all match.

## 18. Common Misconceptions

| Misconception | Truth to Remember |
| --- | --- |
| "Printing the whole `.jfr` and grepping is enough" | Use typed fields, `Instant`, and structured predicates |
| "Label is the event name" | `EventType.getName()` is the stable filter identifier |
| "Category is a field on each event instance" | Category is **event type metadata** for display grouping |
| "Combining `--categories` and `--events` in the CLI is AND" | `jfr print` docs state **union/OR**, not intersection |
| "Java 11 `jfr print` definitely supports `--from/--to`" | Do not guess; use the Java `RecordingFile` API for time filtering |
| "Timezone-less `LocalDateTime` is fine" | Prone to timezone skew; use explicit `Instant`/offset |
| "Intervals `[from,to]` and `[from,to)` are the same" | Differ at the upper bound; closed intervals can double-count |
| "Starting in window = overlapping window" | Duration events can start earlier and extend into the window |
| "`getThread()` is always non-null" | Some events do not record a thread |
| "Thread name is the request ID" | Thread pools reuse threads; async switches threads |
| "Stack trace is always present" | Depends on event/settings; can be null |
| "JFR automatically captures trace IDs for all events" | Must instrument/correlate per application protocol |
| "No events seen means no activity occurred" | Threshold/period/sampling/retention may exclude events |
| "`hasField` is enough without checking type" | Two event types can share a field name with different meanings |
| "`readAllEvents` is safe for all files" | Javadoc advises against it for large files |
| "Consecutive snapshots have non-overlapping contents" | Dumps may retain overlapping chunks/events |
| "JFR files can be made public" | Can contain hostnames, paths, stacks, PII, and secrets |
| "`RecordingStream` existed in Java 11" | Event Streaming API arrived in JDK 14 |
| "Matching timestamps mean the same transaction" | Requires real correlation/causal evidence, not just same timestamp |

## 19. Practice Exercises with Answers

**Exercise 1.** A file contains `jdk.GarbageCollection` and `lesson.Work`. Why filter type before `getString("context")`?

**Answer:** Not every event type has a `context` field. Calling the getter without checking the schema can throw `IllegalArgumentException` or misinterpret data. Match `getEventType().getName()` first, then `hasField`.

**Exercise 2.** With window `[10:00:00,10:05:00)`, is an event starting at exactly 10:05:00 counted?

**Answer:** **No.** A half-open interval excludes the upper bound. That event belongs to the next window `[10:05:00,10:10:00)` if data is still recorded.

**Exercise 3.** An event starts at 10:04:59 and ends at 10:05:02; what happens for query `[10:05,10:06)`?

**Answer:** **Start-in-window** excludes it; **duration-overlap** retains it. Choose the right semantics for the investigation goal and handle instant events separately.

**Exercise 4.** What events does `jfr print --events jdk.CPULoad --categories GC file.jfr` return?

**Answer:** Events matching **CPULoad or the GC category**. Per documentation, these CLI filters combine with **OR**, not only CPULoad within GC.

**Exercise 5.** In the Java example, why are `matched_events=2` and `matched_units=5`?

**Answer:** Only two `lesson.Work` events with start times in `[from,to)`, `context=run-demo`, `operation=load`, `outcome=OK` are counted, having `units=2` and `3`. The remaining events are filtered out by type/context/upper bound/outcome.

**Exercise 6.** Why not use `RecordingFile.readAllEvents` for an 8 GiB file?

**Answer:** It builds a list of all events on the heap and is not intended for large files. Iterate sequentially using `RecordingFile.hasMoreEvents/readEvent` and aggregate on the fly; still apply CPU/I/O quotas.

**Exercise 7.** Can all requests be filtered using only `getThread().getJavaName()`?

**Answer:** No. Thread pools reuse threads and async requests can cross multiple threads. You need a properly instrumented correlation field or appropriate tracing.

**Exercise 8.** Why doesn't an empty JFR window prove the JVM had no GC?

**Answer:** You must check file coverage, enabled events, recording settings, threshold/sampling, and rolling retention. "Not observed" differs from "did not happen".

**Exercise 9.** Why use `Instant` instead of comparing time strings like `"10:00"`?

**Answer:** Strings lack time zone/date and can vary in format; `Instant` compares absolute points in time. Convert inputs with explicit offset/time zone before filtering.

**Exercise 10.** To find blocking events stretching across the start of a window, use start-time or overlap?

**Answer:** Use **overlap** with `getStartTime()/getEndTime()` for duration events, while handling instant events and half-open boundaries properly.

**Exercise 11.** Why not print raw `RecordedEvent.toString()` onto production tickets?

**Answer:** It can leak hostnames, stack traces, paths, custom fields containing secrets, and produce huge output. Export only allowlisted fields and summaries after authorization checks.

**Exercise 12.** Java 11 reports `RecordingStream` does not exist. What is the equivalent approach in this lesson?

**Answer:** Use `Recording`/`jcmd` to record and `RecordingFile` to read `.jfr` snapshots. If near-realtime Event Streaming is truly needed, that API was added in JDK 14, requiring a runtime upgrade or a separate suitable solution.

## 20. Checklist Before Finalizing Investigation Results

- [ ] Selected **event type names** actually present in the file, without using labels as machine keys?
- [ ] Verified the `.jfr` file matches the right JVM, version, and time coverage?
- [ ] `from/to` have explicit time zone/offset and are normalized to `Instant`?
- [ ] Defined start-in-window vs. duration-overlap, with consistent `[from,to)` boundaries?
- [ ] Type filter runs before field getters to avoid reading the wrong schema?
- [ ] Checked `hasField`, field types, and JDK/schema differences?
- [ ] Context/operation/outcome were recorded by the application, not guessed from threads?
- [ ] Thread/stack are null-checked and not treated as request IDs?
- [ ] Condition logic is **AND** as intended, not confused with CLI union/OR?
- [ ] Sequential file reading, bounded size/CPU/I/O/output, without retaining all events?
- [ ] Respected threshold/period/sampling and retention when interpreting zero matches?
- [ ] Correlation fields contain no credentials, user PII, or unauthorized data?
- [ ] Files come only from trusted sources, parse errors are handled, and snapshots are protected per policy?
- [ ] Tested events on `from` and `to` boundaries, different types/contexts, missing fields, and corrupted files?
- [ ] Report states window, event types, predicates, match counts, and coverage limitations?

## 21. Key Takeaways and Official Documentation

**Simple formula from this lesson:** filter for the **right type** (`getEventType().getName()`), **right time** (`getStartTime()` and `Instant` with `[from,to)`), and **right context** (instrumented/validated fields), then aggregate with the right metric. When investigating duration events intersecting the window, consider `getEndTime()` and handle instant events separately.

**Do not mistake JFR for an audit log or automatic tracing system**: analyze only what the recording actually kept; event types have thresholds/sampling; request context exists only if properly instrumented. Use `RecordingFile` sequentially to reduce heap pressure; do not log raw secrets.

Authoritative sources, still applicable on modern JDKs:

- [Oracle Java SE 11 — `RecordingFile`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): open, read event-by-event, `hasMoreEvents`, `readEventTypes`, and warnings about large files/trusted sources.
- [Oracle Java SE 11 — `RecordedEvent`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): `getStartTime`/`getEndTime`/`getDuration`, event type, thread, stack.
- [Oracle Java SE 11 — `RecordedObject`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html): `hasField`, `getString`, `getInt`, and typed getters.
- [Oracle Java SE 11 — `RecordedThread`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedThread.html): thread metadata usable as technical context.
- [Oracle Java SE 11 — `EventType`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventType.html): event name, label, category, and field schema.
- [Oracle Java SE 11 — `Recording`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html): recording events and dumping to file.
- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): integrating JFR into Java 11.
- [OpenJDK JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349): streaming API from JDK 14, distinguished from the Java 11 consumer.
- [Oracle Java SE 11 — Diagnostic Tools/JFR](https://docs.oracle.com/en/java/javase/11/troubleshoot/diagnostic-tools.html): JFR in diagnostics, presets, and tools.
- [Oracle Java SE 17 — `jfr` CLI](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jfr.html): `jfr print` by type/category and filter union behavior, supporting corresponding analysis.
- [Oracle Java SE 25 — `RecordedEvent`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): verify event consumption remains present in modern JDKs.
