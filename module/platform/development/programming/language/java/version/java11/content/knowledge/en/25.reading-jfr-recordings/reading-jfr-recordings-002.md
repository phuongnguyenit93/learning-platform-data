# RecordedEvent and Timestamp/Duration Information in JFR (Java 11+)

**Parent topic: Reading JFR Recordings.** When reading a Java Flight Recorder (JFR) file, it is useful not only to know "how many events there are", but also to understand **when an event started, when it ended, and how long it lasted**. The `jdk.jfr.consumer.RecordedEvent` API directly supports these three operations:

- `getStartTime()` returns a `java.time.Instant` representing the start time.
- `getEndTime()` returns a `java.time.Instant` representing the end time.
- `getDuration()` returns a `java.time.Duration` representing how long the event lasted.

These APIs have been part of JFR shipped in the JDK and **remain supported in modern Java**, including Java 11 and later. This lesson uses examples that run on **JDK 11+**, without using diagnostic methods from obsolete JDK versions. We will distinguish instant events from duration events, read `.jfr` files with `RecordingFile`, compute time metrics with proper units, format by time zone, inspect event fields carrying their own time annotations, and avoid wrong conclusions when analyzing production performance.

## 1. What Does a RecordedEvent Represent?

JFR records a collection of **structured events**. Each event describes one occurrence of a phenomenon, such as:

- A GC pause or a processing phase with duration.
- A thread blocking/parking or waiting on a monitor.
- A CPU sample point, heap status, or compiler event.
- A custom event declared by the application using `jdk.jfr.Event`.

When reading a `.jfr` file, each event is represented by a `RecordedEvent` object. It extends `RecordedObject` to support accessing recorded fields.

```text
File .jfr
   |
   v
RecordingFile.hasMoreEvents()
   |
   v
RecordingFile.readEvent()
   |
   v
RecordedEvent
   |
   +-- getEventType().getName() --> "jdk.GarbageCollection" / "demo.Work"
   +-- getStartTime() ---------> Instant
   +-- getEndTime() -----------> Instant
   +-- getDuration() ----------> Duration
   +-- getThread() ------------> RecordedThread or null
   +-- getStackTrace() --------> RecordedStackTrace or null
   +-- getValue("field") ------> type-specific event data
```

**Important:** `RecordedEvent` is only **collected data**, not a live object on which you can call `begin()`/`end()` to alter timing. `begin()`, `end()`, and `commit()` belong to `jdk.jfr.Event` on the **event production** side. `RecordedEvent` is used on the **recording reading** side.

## 2. Three Timing Methods and Return Types

| Method | Java Type | Meaning | Can It Be `null`? |
| --- | --- | --- | --- |
| `getStartTime()` | `Instant` | Event start timestamp | No, per Javadoc |
| `getEndTime()` | `Instant` | Event end timestamp | No, per Javadoc |
| `getDuration()` | `Duration` | Event duration, expressed at nanosecond resolution | No, per Javadoc |

All three time objects belong to **`java.time`**, not `java.util.Date`. There is no need to convert to `Date`, `Calendar`, or `System.currentTimeMillis()` for normal operations.

Snippet reading an existing `RecordedEvent event`:

```java
Instant start = event.getStartTime();
Instant end = event.getEndTime();
Duration elapsed = event.getDuration();

System.out.println("start (UTC): " + start);
System.out.println("end   (UTC): " + end);
System.out.println("duration ms: " + elapsed.toMillis());
```

**This is an illustrative snippet**, not a standalone program. It requires `import java.time.Instant;`, `import java.time.Duration;`, and an `event` variable from `RecordingFile`.

### Instant and Duration Are Different

- **`Instant`** is a **point on the timeline**, such as `2026-11-07T08:15:30Z`. It does not carry the reader's local time zone on its own.
- **`Duration`** is an **amount of time**, such as 15 ms, 2.5 seconds, or 1 minute. It is not a timestamp.
- **`LocalDateTime`** has no offset/time zone, so it is unsuitable as a replacement for `Instant` when storing an event's actual point in time.
- **`Period`** represents calendar months/days, not the type to use for event latency.

Example:

```text
Start 2026-11-07T08:15:30.000Z
End   2026-11-07T08:15:30.250Z
Duration = PT0.25S = 250 ms
```

During analysis, keep `Instant`/`Duration` until display time. Only format into a time-zoned string when a human actually needs to read it.

## 3. Instant Events vs. Duration Events

Java 11 Javadoc specifies: if an event is an **instant event**, `getStartTime()` and `getEndTime()` return the same timestamp.

| Type | Interpretation | Start/End Relationship | Typical Duration |
| --- | --- | --- | --- |
| **Instant event** | Marks a single point in time, e.g., a status/sampling event | `start.equals(end)` | `Duration.ZERO` |
| **Duration event** | Tracks an activity with a start–end interval | `end` is not before `start` | Usually positive; can be very small or 0 |
| **Threshold-filtered event** | Not written to the file | No `RecordedEvent` to read | Cannot draw conclusions from absent data |
| **Disabled event** | Not recorded | No record | Does not prove the activity didn't happen |

For an application custom event:

```java
WorkEvent e = new WorkEvent();
e.begin();
// Perform work.
e.end();
e.commit();
```

usually creates a **duration event**. Conversely:

```java
MarkerEvent e = new MarkerEvent();
e.commit();
```

creates an **instant event**. These two snippets illustrate event emission and require declaring `WorkEvent`/`MarkerEvent` classes extending `jdk.jfr.Event`.

Per the `Event` Javadoc, if `begin()` was called without `end()`, `commit()` automatically ends the timing. However, using `begin() → try/finally → end() → commit()` is usually easier to read when measuring a task with clear boundaries.

### Duration.ZERO Does Not Mean "No Work Occurred"

If `getDuration().isZero()`, it may be an instant event, or a duration event shorter than the actual recorded resolution. Do not conclude a task "did not run" based solely on duration=0. Check the **event type** and the semantics of that specific event type.

## 4. Which Time Calculations Are Correct?

Suppose you already have:

```java
Instant start = event.getStartTime();
Instant end = event.getEndTime();
Duration duration = event.getDuration();
```

Useful operations:

```java
boolean validOrder = !end.isBefore(start);
boolean slow = duration.compareTo(Duration.ofMillis(100)) > 0;
long wholeMillis = duration.toMillis();
double milliseconds =
        duration.getSeconds() * 1_000.0 + duration.getNano() / 1_000_000.0;
```

This is an **illustrative snippet** requiring `import java.time.Duration`/`Instant`.

**Key points to remember:**

1. `Duration.toMillis()` returns **whole milliseconds**, discarding the fractional part. A duration of 1.9 ms yields `1`, not `1.9`.
2. `Duration.toNanos()` can **overflow** if the duration is very large; do not assume it always fits in a `long` across all data.
3. `getDuration()` returns a `Duration` representing units at nanosecond resolution; it **does not guarantee the hardware clock actually measured with single-nanosecond precision**.
4. Threshold comparisons should use `Duration.compareTo(...)`, without converting prematurely with `toMillis()`, which discards sub-millisecond information.
5. When only the event's duration is needed, prefer **`event.getDuration()`**. Do not grab `System.currentTimeMillis()` while reading the file and subtract the event's timestamp; that subtraction gives the "age of the event", not its processing duration.

### Is Duration.between(start, end) Always Identical to the Nanosecond?

For a typical event, `getDuration()` relates to the `start → end` interval. However, data from a performance recording system may undergo clock/tick/timestamp conversions. For analyses requiring the finest precision, **do not require the two expressions below to be equal down to every nanosecond** across every JDK/provider/JFR recording:

```java
event.getDuration();
Duration.between(event.getStartTime(), event.getEndTime());
```

They may be very close. If you want to evaluate duration as recorded by the event, **use `getDuration()` itself**. If you want to plot a timeline using points in time, use `getStartTime()`/`getEndTime()`. Do not turn minor conversion differences into false performance conclusions.

## 5. Standalone Example: Recording and Reading Both Event Types

The following program runs in a **single JVM**: it records a timed event, records an instant event, stops the recording, dumps it to a file, and then reads it back using `RecordingFile` to verify the timing method contracts.

### File `JfrRecordedEventTimesDemo.java`

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;

import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrRecordedEventTimesDemo {

    @Name("demo.TimedWork")
    static final class TimedWork extends Event {
        long jobId;
    }

    @Name("demo.InstantMarker")
    static final class InstantMarker extends Event {
        String label;
    }

    public static void main(String[] args) throws Exception {
        Path dir = Files.createTempDirectory("jfr-time-example-");
        Path file = dir.resolve("events.jfr");

        try (Recording recording = new Recording()) {
            recording.enable(TimedWork.class)
                    .withThreshold(Duration.ZERO);
            recording.enable(InstantMarker.class)
                    .withThreshold(Duration.ZERO);
            recording.start();

            TimedWork work = new TimedWork();
            work.jobId = 42L;
            work.begin();
            Thread.sleep(30);
            work.end();
            work.commit();

            InstantMarker marker = new InstantMarker();
            marker.label = "after-job";
            marker.commit();

            recording.stop();
            recording.dump(file);
        }

        int workCount = 0;
        int markerCount = 0;
        boolean validOrder = true;
        boolean validDuration = true;
        boolean instantSameTime = true;
        boolean instantZeroDuration = true;

        try (RecordingFile reader = new RecordingFile(file)) {
            while (reader.hasMoreEvents()) {
                RecordedEvent event = reader.readEvent();
                String type = event.getEventType().getName();

                if ("demo.TimedWork".equals(type)) {
                    workCount++;
                    Instant start = event.getStartTime();
                    Instant end = event.getEndTime();
                    Duration duration = event.getDuration();

                    validOrder &= !end.isBefore(start);
                    validDuration &= !duration.isNegative();
                } else if ("demo.InstantMarker".equals(type)) {
                    markerCount++;
                    instantSameTime &=
                            event.getStartTime().equals(event.getEndTime());
                    instantZeroDuration &= event.getDuration().isZero();
                }
            }
        }

        if (workCount != 1 || markerCount != 1
                || !validOrder || !validDuration
                || !instantSameTime || !instantZeroDuration) {
            throw new AssertionError("Recorded event timing mismatch");
        }

        System.out.println("timed events: " + workCount);
        System.out.println("instant events: " + markerCount);
        System.out.println("timed chronological: " + validOrder);
        System.out.println("timed duration nonnegative: " + validDuration);
        System.out.println("instant same start/end: " + instantSameTime);
        System.out.println("instant zero duration: " + instantZeroDuration);
    }
}
```

Run on JDK 11+ with the `jdk.jfr` module:

```bash
javac --release 11 -encoding UTF-8 JfrRecordedEventTimesDemo.java
java JfrRecordedEventTimesDemo
```

Expected stdout when JFR and the filesystem are working normally:

```text
timed events: 1
instant events: 1
timed chronological: true
timed duration nonnegative: true
instant same start/end: true
instant zero duration: true
```

**Explanation:**

- `Thread.sleep(30)` creates an observable interval, but **does not guarantee exactly 30 ms** due to scheduling, GC, and the environment. Therefore, the program does not assert that duration equals 30 ms.
- `recording.enable(...).withThreshold(Duration.ZERO)` specifically enables the two custom event types and removes duration threshold filtering for the test.
- `recording.stop()` followed by `recording.dump(file)` creates a file in an OS-allocated **temporary directory**; the path varies, so it is not printed to fixed stdout.
- `RecordedEvent.getEventType().getName()` filters for the right events; the file may also contain other JVM events.
- `try-with-resources` closes `Recording` and `RecordingFile`. The practice file can be deleted according to policy after inspection.
- This is a test on a standard JDK; environments with JFR disabled, missing modules, or restricted file writing need proper permission configuration rather than altering APIs to "bypass".

**Remember:** `Event.begin()/end()/commit()` are used when **emitting events**, while `RecordedEvent.getStartTime()/getEndTime()/getDuration()` are used when **reading**.

## 6. Reading Any JFR File with RecordingFile

With a previously captured recording, for example:

```bash
jcmd 12345 JFR.start name=incident settings=profile duration=60s filename=/var/tmp/incident.jfr
```

Once the recording completes, use `jdk.jfr.consumer.RecordingFile` to read events sequentially.

### File `JfrTimelineReader.java`

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;

import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrTimelineReader {
    private static final DateTimeFormatter FORMAT =
            DateTimeFormatter.ISO_OFFSET_DATE_TIME;

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: java JfrTimelineReader file.jfr eventType");
        }

        Path path = Path.of(args[0]);
        String wantedType = args[1];

        if (!Files.isRegularFile(path)) {
            throw new IllegalArgumentException("Not a regular JFR file");
        }

        ZoneId displayZone = ZoneId.of("Asia/Ho_Chi_Minh");
        long count = 0;
        Instant earliest = null;
        Instant latest = null;
        Duration longest = Duration.ZERO;

        try (RecordingFile reader = new RecordingFile(path)) {
            while (reader.hasMoreEvents()) {
                RecordedEvent event = reader.readEvent();
                if (!wantedType.equals(event.getEventType().getName())) {
                    continue;
                }

                Instant start = event.getStartTime();
                Instant end = event.getEndTime();
                Duration duration = event.getDuration();

                if (earliest == null || start.isBefore(earliest)) {
                    earliest = start;
                }
                if (latest == null || end.isAfter(latest)) {
                    latest = end;
                }
                if (duration.compareTo(longest) > 0) {
                    longest = duration;
                }

                if (count < 5) {
                    System.out.println("start=" +
                            FORMAT.format(start.atZone(displayZone))
                            + " duration=" + duration);
                }
                count++;
            }
        }

        System.out.println("events matched: " + count);
        if (count > 0) {
            System.out.println("earliest UTC: " + earliest);
            System.out.println("latest UTC: " + latest);
            System.out.println("longest duration: " + longest);
        }
    }
}
```

```bash
javac --release 11 -encoding UTF-8 JfrTimelineReader.java
java JfrTimelineReader /var/tmp/incident.jfr jdk.GarbageCollection
```

Output depends on the recording, JVM, time zone, and event type; **there are no fixed numbers**. If you want to use the custom type from the previous section's example, point to the file in the temp directory or modify the demo to save to a readily specifiable path.

**Why is `count < 5` not "the first 5 events chronologically"?** These are the **first 5 events in the order provided by the reader**, which is not guaranteed to be sorted by `getStartTime()` across all situations or versions. If you need a strictly sorted timeline chart, collect/externally sort timestamps in a bounded way and sort by `Instant`, or use a dedicated analysis tool.

**Why track min/max?** `earliest` and `latest` show the span covered by **events matching the filter**, not the start/end time of the entire recording. If that event type only occurred a few times, this span may be very narrow even if the recording lasted minutes.

### Avoid Loading the Entire File into the Heap Unnecessarily

`RecordingFile.readAllEvents(path)` exists and is convenient for small files, but Oracle explicitly notes it is not for large files. For files of hundreds of MBs or millions of events, use:

```java
try (RecordingFile reader = new RecordingFile(path)) {
    while (reader.hasMoreEvents()) {
        RecordedEvent event = reader.readEvent();
        // Process each event then drop the reference.
    }
}
```

This is an **illustrative snippet**; variable `path` must be a valid `Path`. Sequential reading avoids building a huge `List<RecordedEvent>` in the analyzer application.

## 7. Time Zones: JFR's Instant Is Not LocalDateTime

Event timestamps are provided as `Instant`. When printed with `toString()`, they usually appear in ISO 8601 format ending in `Z`, meaning UTC. Operators in Vietnam may want to display local time **UTC+07:00**:

```java
Instant instant = event.getStartTime();
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

String text = DateTimeFormatter.ISO_OFFSET_DATE_TIME
        .format(instant.atZone(zone));
```

This is an illustrative snippet importing `java.time.Instant`, `ZoneId`, and `DateTimeFormatter`.

**Distinctions:**

| Type/Value | Has Time Zone Info? | Used For |
| --- | --- | --- |
| `Instant` | Absolute point in time, no specific location | Storing and comparing event timestamps |
| `ZonedDateTime` | Has `ZoneId` and offset rules | Displaying in a requested time zone |
| `OffsetDateTime` | Has a fixed offset | Exchanging timestamps with an offset |
| `LocalDateTime` | No offset/zone | Local calendar time, insufficient to identify an absolute point in time |
| `Duration` | Not a timestamp | Measuring elapsed time |

Fixed example, independent of the machine's default time zone:

```java
import java.time.Instant;
import java.time.ZoneId;

public class JfrZoneExample {
    public static void main(String[] args) {
        Instant time = Instant.parse("2026-11-07T08:30:00Z");

        System.out.println(time);
        System.out.println(time.atZone(
                ZoneId.of("Asia/Ho_Chi_Minh")).toLocalTime());
    }
}
```

```bash
javac --release 11 -encoding UTF-8 JfrZoneExample.java
java JfrZoneExample
```

```text
2026-11-07T08:30:00Z
15:30
```

Displayed text changes if another `ZoneId` is used, but the **underlying `Instant` remains the exact same point in time**. Do not manually add 7 hours to a string to "convert a timestamp", and do not take the analysis machine's default time zone as proof that the JFR recording machine used the same time zone.

## 8. Event Timing and Time Fields in the Payload Are Two Different Things

`RecordedEvent.getDuration()` returns the **duration of the event itself**. However, an event can also carry **business fields** such as a deadline, request submission time, or timeout recorded by the application.

For example, a custom event has:

```text
Event timing: start=... end=... duration=35 ms
Payload field: requestBudgetMillis=750
Payload field: submittedAtEpochMillis=1700000000000
```

In this case:

- `getDuration()` is how long **the event took**.
- `getDuration("requestBudgetMillis")` can convert a field annotated with `@Timespan` into a `Duration`.
- `getInstant("submittedAtEpochMillis")` can convert a field annotated with `@Timestamp` into an `Instant`.
- **750 ms is the business budget/timeout**, not the actual duration. Do not confuse the two numbers.

The base class `RecordedObject` provides `getInstant(String)` and `getDuration(String)`. They are **different** from the two zero-argument methods on `RecordedEvent`.

### Time Annotations Supported in Java 11

- `@Timestamp(Timestamp.MILLISECONDS_SINCE_EPOCH)`: numeric field value representing milliseconds since the Unix epoch.
- `@Timestamp(Timestamp.TICKS)`: tick count according to JFR's internal clock mechanism; do not manually convert it to epoch millis.
- `@Timespan(Timespan.MILLISECONDS)`: field value representing a time span in milliseconds.
- `@Timespan(Timespan.NANOSECONDS)`, `MICROSECONDS`, `SECONDS`: other units for timespan fields.
- For annotated time fields, use the properly typed getter so JFR converts to `Instant`/`Duration`.

**Do not pair annotations and getters arbitrarily:** `getInstant("field")` requires the field to have appropriate timestamp metadata; `getDuration("field")` requires appropriate timespan metadata. Fields with the same name across two different event types may have different types/annotations/units.

## 9. Standalone Example: `@Timestamp` and `@Timespan` in the Payload

The following program creates an **instant event** carrying two additional fields: a fixed business timestamp and a 750 ms timeout. We read them back accurately using named field getters to show clearly that they are **not** the event's `getStartTime()/getDuration()`.

### File `JfrAnnotatedTimeFields.java`

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;

import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.Timestamp;
import jdk.jfr.Timespan;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrAnnotatedTimeFields {

    @Name("demo.BusinessTiming")
    static final class BusinessTiming extends Event {
        @Timestamp(Timestamp.MILLISECONDS_SINCE_EPOCH)
        long submittedAtEpochMillis;

        @Timespan(Timespan.MILLISECONDS)
        long budgetMillis;
    }

    public static void main(String[] args) throws Exception {
        Path dir = Files.createTempDirectory("jfr-fields-");
        Path file = dir.resolve("fields.jfr");

        try (Recording recording = new Recording()) {
            recording.enable(BusinessTiming.class)
                    .withThreshold(Duration.ZERO);
            recording.start();

            BusinessTiming event = new BusinessTiming();
            event.submittedAtEpochMillis = 1_700_000_000_000L;
            event.budgetMillis = 750L;
            event.commit();

            recording.stop();
            recording.dump(file);
        }

        int matched = 0;
        try (RecordingFile reader = new RecordingFile(file)) {
            while (reader.hasMoreEvents()) {
                RecordedEvent event = reader.readEvent();
                if (!"demo.BusinessTiming".equals(
                        event.getEventType().getName())) {
                    continue;
                }

                matched++;
                Instant businessTime =
                        event.getInstant("submittedAtEpochMillis");
                Duration budget = event.getDuration("budgetMillis");

                System.out.println("business instant: " + businessTime);
                System.out.println("budget ms: " + budget.toMillis());
                System.out.println("JFR event itself instantaneous: "
                        + event.getStartTime().equals(event.getEndTime()));
            }
        }

        if (matched != 1) {
            throw new AssertionError("Expected one business event");
        }
        System.out.println("matched events: " + matched);
    }
}
```

```bash
javac --release 11 -encoding UTF-8 JfrAnnotatedTimeFields.java
java JfrAnnotatedTimeFields
```

Expected stdout on JDK 11+ with JFR:

```text
business instant: 2023-11-14T22:13:20Z
budget ms: 750
JFR event itself instantaneous: true
matched events: 1
```

**Why the output is fixed:** the number `1_700_000_000_000L` was deliberately set to a **hypothetical timestamp for testing**, not the time JFR actually recorded the event. `event.getStartTime()` is still the machine's execution time; here we **do not print** that timestamp so stdout stays deterministic. `budgetMillis = 750` is a code-assigned timeout level, not processing duration.

**Why use two getters with the same name "Duration"?**

```java
event.getDuration();                 // Duration of the JFR event itself.
event.getDuration("budgetMillis");   // @Timespan field in the payload.
```

One is JFR metadata; the other is application-provided data. Specify the field name and its semantics clearly before computing metrics.

## 10. Reading Fields Robustly Across Multiple JDKs

Events with different names/types have **distinct schemas**. Some fields of JDK events may change, be removed, or differ in content across JDK versions. Oracle recommends checking field existence before accessing.

```java
if (event.hasField("duration")) {
    Object raw = event.getValue("duration");
    System.out.println("raw duration field: " + raw);
}

if (event.hasField("message")) {
    String message = event.getString("message");
    System.out.println(message);
}
```

This is an illustrative snippet; not every event has `duration` or `message`. `hasField("name")` checks only the field name; it **does not verify the field type**. Strongly typed getters can throw `IllegalArgumentException` if the field does not exist or cannot be converted as requested.

When writing a long-lived JFR parser:

1. Filter using `event.getEventType().getName()`; do not use `event.toString().contains(...)` to classify.
2. For universal start/end/duration information, use **`RecordedEvent`'s three methods** instead of guessing field names.
3. Only read business fields when `hasField(...)` holds and the schema matches.
4. Use `event.getFields()` or `event.getEventType().getFields()` to inspect metadata if a truly flexible parser is needed.
5. Do not assume `getThread()` and `getStackTrace()` are always non-`null`; they may not be captured in the recording.
6. Do not turn a timespan field into a wall-clock time if it is only a duration.

### Example Differences Between Fields and Event Metadata

| Expression | What Does It Read? |
| --- | --- |
| `event.getStartTime()` | Event start timestamp, always present on a valid RecordedEvent |
| `event.getEndTime()` | Event end timestamp |
| `event.getDuration()` | Event duration |
| `event.getInstant("createdAt")` | Timestamp field named `createdAt` if properly annotated |
| `event.getDuration("budget")` | Timespan field named `budget` if properly annotated |
| `event.getLong("budget")` | Raw long value of the field, unconverted by unit |
| `event.hasField("budget")` | Whether a field named `budget` exists |
| `event.getEventType().getName()` | Event type name, e.g., `demo.BusinessTiming` |

Do not convert a raw timestamp via `Instant.ofEpochMilli(raw)` when the annotation specifies `@Timestamp(TICKS)`; ticks have a different meaning and conversion mechanism from epoch millis. Use the semantic getter `getInstant("field")` when metadata is properly recorded.

## 11. Timestamps and Durations Across Various JDK Event Types

Not every event has "request latency" semantics:

| Example Event | What Time Usually Represents | Analysis Note |
| --- | --- | --- |
| `jdk.GarbageCollection` | Duration of the recorded GC event | Does not mean the entire application was stop-the-world for that exact span |
| `jdk.GCPhasePause` | A specific pause phase | Check GC type and relationship with other events |
| `jdk.JavaMonitorEnter` | Time spent waiting to enter a monitor, when enabled/above threshold | Inspect thread/stack/lock; do not directly equate to business latency |
| `jdk.ThreadPark` | Time a thread spent parked | May be due to normal scheduling/concurrency |
| `jdk.SocketRead` / `jdk.SocketWrite` | Recorded I/O span if event is enabled | Does not automatically represent an entire HTTP request/response |
| `jdk.CPULoad` | Periodic event sampling CPU | A measurement/sampling event, not a request lasting a duration |
| Custom `demo.TimedWork` | Span between code's `begin/end` calls | Depends on the application placing measurement boundaries properly |

Specific event names and fields must be verified from the **actual file**, JDK version, and event metadata. Do not use a single JDK event's duration as sole proof for conclusions across all layers of a request (DNS, TLS, queue, database, rendering).

A `ThreadPark` event can last a long time without the CPU doing work; a `CPULoad` event may be an instant/periodic measurement. **An event's duration takes its meaning from the event type**, not a fixed business rule.

## 12. How Do Threshold and Sampling Affect Timing Data?

JFR has common settings:

- **`enabled`:** whether the event type is allowed to be recorded.
- **`threshold`:** for duration events, the minimum duration an event must reach to be recorded.
- **`period`:** emission interval for certain periodic events.
- **`stackTrace`:** whether stack traces are captured.
- Other options depending on event/JDK.

Java code example:

```java
recording.enable(TimedWork.class)
        .withThreshold(Duration.ofMillis(20));
```

**This is an illustrative snippet** requiring a `Recording recording` object and event type `TimedWork`.

In that case, timed events below the threshold may **not appear** in the recording. This affects statistics:

- If only tasks longer than 20 ms are captured, the average duration of **observed events** will be skewed compared to the average of **all actual tasks**.
- Having 0 events in 1 second does not prove the application did no work during that second.
- Do not use the count of thresholded duration events as a complete request count without knowing sampling/configuration.
- Missing stack traces do not mean an event is invalid; stack capture may have been disabled or inapplicable.

During production analysis, note **which settings** were used to capture the JFR file, within **what time window**, and which event types were enabled. Statistics are meaningful only when considering the collection policy.

## 13. Computing Sum, Average, Min, and Max Duration by Event Type

A common question: "In this JFR file, what are the average, longest, and shortest durations for events of the same type?"

**First decide whether to include instant events.** Mixing duration-0 instant events with duration events pulls the average down without reflecting processing latency.

### File `JfrDurationStats.java`

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;

import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrDurationStats {

    static double milliseconds(Duration value) {
        return value.getSeconds() * 1000.0
                + value.getNano() / 1_000_000.0;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: java JfrDurationStats file.jfr type");
        }

        Path file = Path.of(args[0]);
        String type = args[1];
        if (!Files.isRegularFile(file)) {
            throw new IllegalArgumentException("Missing file");
        }

        long count = 0;
        Duration total = Duration.ZERO;
        Duration min = null;
        Duration max = null;
        Instant firstStart = null;
        Instant lastEnd = null;

        try (RecordingFile reader = new RecordingFile(file)) {
            while (reader.hasMoreEvents()) {
                RecordedEvent event = reader.readEvent();
                if (!type.equals(event.getEventType().getName())) {
                    continue;
                }

                Duration elapsed = event.getDuration();
                total = total.plus(elapsed);
                count++;

                if (min == null || elapsed.compareTo(min) < 0) {
                    min = elapsed;
                }
                if (max == null || elapsed.compareTo(max) > 0) {
                    max = elapsed;
                }

                Instant start = event.getStartTime();
                Instant end = event.getEndTime();
                if (firstStart == null || start.isBefore(firstStart)) {
                    firstStart = start;
                }
                if (lastEnd == null || end.isAfter(lastEnd)) {
                    lastEnd = end;
                }
            }
        }

        System.out.println("count: " + count);
        if (count != 0) {
            System.out.println("min: " + min);
            System.out.println("max: " + max);
            System.out.println("avg ms: " + milliseconds(total) / count);
            System.out.println("first start: " + firstStart);
            System.out.println("last end: " + lastEnd);
        }
    }
}
```

```bash
javac --release 11 -encoding UTF-8 JfrDurationStats.java
java JfrDurationStats /var/tmp/incident.jfr jdk.ThreadPark
```

**Fixed stdout cannot be given**: results depend on the file, event count, thresholds, and workload. This statistics collector maintains **O(1) state**, without accumulating every `RecordedEvent` in RAM.

**Important limitation:** adding very many `Duration` values can overflow if the total exceeds the representable range. For massive files or long-term analysis, control event counts/durations or use an appropriate accumulation strategy (e.g., bounded segments, checked arithmetic). The average above is the **average of collected events**, not automatically the average of all business operations.

### The Overlapping Time Issue

Two events can **overlap**, for example task A and task B running concurrently on two threads. Then:

```text
Task A: |----------- 100 ms -----------|
Task B:       |------ 70 ms ------|
Wall-clock coverage: 100 ms
Sum of durations:   170 ms
```

Therefore, the **sum of durations is not the elapsed wall-clock time** of the recording. If you want to compute the time a resource was occupied, understand concurrency and event types; do not blindly sum all durations and say "the application stalled for 170 ms".

## 14. Cross-Process Timelines: Clocks and Precision Limits

`Instant` timestamps are convenient for correlating JFR with service logs/metrics. However, if comparing timestamps **across multiple JVMs or multiple hosts**, note:

1. System clocks on different hosts can skew even if all return timestamps in UTC.
2. NTP/time synchronization may adjust the clock; accuracy is not absolute.
3. Each JFR file has its own time boundaries; events appear only when the recording was actually active.
4. A file may be captured in a different time zone, yet `Instant` still expresses a point on the timeline; time zones only affect **display**.
5. Two threads running concurrently have overlapping events; file read order does not always correspond to actual causal relationships.
6. **Do not infer client→server latency** by subtracting `Instant` values across two hosts without checking clock sync and measurement context.

To measure the duration of an operation **within the same process**, use properly scoped start/end events, or `System.nanoTime()` for elapsed measurements in the application. `System.currentTimeMillis()` is for timestamps relative to the epoch, not the right tool for short latency measurements that must remain stable against wall-clock adjustments.

**Do not directly compare JFR ticks across two JVMs.** `@Timestamp(TICKS)` fields must be interpreted per recording/runtime; do not carry a raw tick count to another machine and treat it as Unix epoch.

## 15. Analyzing Large Files and Handling Untrusted Data

A high-performance parser does not necessarily need a database or to retain all events:

```text
RecordingFile
     |
     v
hasMoreEvents + readEvent
     |
     v
Filter event type
     |
     +--> Count
     +--> Min/max Duration
     +--> Earliest/Latest Instant
     +--> Aggregate summaries
     |
     v
Discard event object
```

Operational recommendations:

- Use `RecordingFile` inside `try-with-resources` to close the file.
- Set limits on file size, read time, and event count if files are supplied externally.
- Avoid printing the **entire** event payload with `toString()` in production logs: it may include paths, thread names, classes/methods, socket endpoints, or sensitive custom data.
- Do not use `readAllEvents` on large files just to find one event type.
- If p95/p99 percentiles are needed, consider memory-bounded histogram/streaming quantile structures instead of storing millions of durations.
- When analyzing across multiple JDK versions, check field metadata instead of trusting that all events have a fixed field name/type.
- JFR files from untrusted sources may be corrupted or crafted to exploit the parser; Oracle Javadoc recommends reading recording files only from trusted sources.

## 16. Common Mistakes When Reading RecordedEvent

| Mistake | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| Using `System.currentTimeMillis()` during parsing instead of `getStartTime()` | That is the parse time, not when the event occurred | Read `event.getStartTime()` |
| Assuming `getDuration()` returns `long` milliseconds | The API returns `Duration` | Compare/convert units intentionally |
| Printing `Duration.toMillis()` and thinking it is accurate to every nano | Sub-millisecond fractions are discarded | Keep `Duration` or convert to `double` when displaying |
| Treating an instant event with duration=0 as "never happened" | Point-in-time events have duration 0 | Rely on event type/semantics |
| Calling `end()` on `RecordedEvent` | Confuses emission and reading APIs | `Event.end()` when creating; `RecordedEvent` is read-only |
| Mixing `getDuration()` with `getDuration("budget")` | One is event timing, the other is a `@Timespan` field | Separate metadata from payload |
| Reading raw ticks as epoch milliseconds | Different units | Use `getInstant(field)` if `@Timestamp` is valid |
| Using timezone-less `LocalDateTime` to compare hosts | Loses offset and can skew by hours | Keep `Instant`; format with `ZoneId` only for display |
| Summing all durations to measure wall-clock elapsed time | Events may overlap | Use start/end and an appropriate concurrency model |
| Assuming event lists are perfectly ordered by `startTime` | Not strictly guaranteed across all read paths/settings | Sort explicitly if needed |
| Absence of `jdk.ThreadPark` means no parking occurred | Event may be disabled or threshold-filtered | Check settings + event types |
| Using `readAllEvents` for very large files | Can consume excessive heap | Use `RecordingFile` streaming |
| Assuming `getThread()` is always non-null | Thread may not have been captured | Null-check |
| Assuming `getStackTrace()` is always non-null | Stack trace may not have been captured | Null-check |
| Logging full event payloads | Can leak sensitive information | Print only required data in a controlled manner |

## 17. Small Regression Test on Java Time (Independent of JFR)

To be sure you understand time types before processing real files, run the following program. It uses **fixed** hypothetical timestamps rather than measuring the JVM clock.

### File `InstantDurationRegression.java`

```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;

public class InstantDurationRegression {
    static int checks;

    static void check(String name, boolean condition) {
        checks++;
        if (!condition) {
            throw new AssertionError(name);
        }
    }

    public static void main(String[] args) {
        Instant start = Instant.parse("2026-11-07T08:30:00Z");
        Instant end = start.plusMillis(125);
        Duration elapsed = Duration.between(start, end);

        check("positive duration", !elapsed.isNegative());
        check("duration millis", elapsed.toMillis() == 125);
        check("duration nanos", elapsed.toNanos() == 125_000_000L);
        check("ordered instants", end.isAfter(start));
        check("zero difference",
                Duration.between(start, start).isZero());
        check("timezone display", start.atZone(
                ZoneId.of("Asia/Ho_Chi_Minh"))
                .getHour() == 15);
        check("milli truncation",
                Duration.ofNanos(1_900_000L).toMillis() == 1);

        System.out.println("PASS: " + checks + " checks");
    }
}
```

```bash
javac --release 11 -encoding UTF-8 InstantDurationRegression.java
java InstantDurationRegression
```

```text
PASS: 7 checks
```

**Explanation:** 7 checks covering sign, units, ordering, zero duration, time zone, and fractional truncation when converting nanos → millis. This is a **mathematical test of `java.time`**, not proof that a JFR recording has single-nanosecond precision. To test real JFR data, use the two integration examples in sections 5 and 9.

## 18. Review Checklist for a JFR Analysis Tool

- **Correct event type:** compare `getEventType().getName()` against the target type to analyze.
- **Timestamps:** keep `getStartTime()/getEndTime()` as `Instant` until display time.
- **Duration:** use `getDuration()` as `Duration`; compare against thresholds before rounding.
- **Distinguish instant vs. duration:** do not treat duration=0 as an error or discard it without reason.
- **Schema:** properly read business timestamp/timespan fields using `hasField` and appropriate annotation metadata.
- **Time zone:** display using an explicitly chosen `ZoneId`; do not mix server and client local times.
- **Statistics:** do not infer "all transactions" from an event type subject to sampling/thresholding.
- **Timeline:** earliest/latest apply only to filtered events; do not assume events do not overlap.
- **Large data:** streaming reader, limits, retention, and no logging of sensitive data.
- **Cross-host:** verify clock synchronization and event scope before comparing timestamps.
- **Testing:** cover instant events, duration events, `@Timestamp`/`@Timespan` payloads, missing events, and invalid files.

## 19. Self-Practice Questions

**1.** Do `getStartTime()` and `getEndTime()` return `long` milliseconds or `Instant`?

**2.** Does `getDuration()` return `Duration` or `long`? Is it milliseconds by default?

**3.** If an event is an instant event, do `getStartTime()` and `getEndTime()` differ?

**4.** If `getDuration().toMillis() == 0`, does that guarantee the event never occurred?

**5.** Is a field `@Timespan(MILLISECONDS) long budgetMillis = 750` the event's duration or an application-stored budget?

**6.** Can you subtract `getStartTime()` from the parser's current timestamp to measure the recorded operation's latency?

**7.** A `RecordedEvent` has an event duration of 25 ms, while a field named `budgetMillis` is 500 ms. Is there a contradiction?

**8.** If a file has no `jdk.JavaMonitorEnter` events, can you be certain there was no contention at all?

**9.** To convert UTC to Vietnam time, should you hardcode adding 7 hours to stored data?

**10.** When processing a file with millions of events, should you start with `readAllEvents` or `hasMoreEvents/readEvent`?

**Answers:**

1. **`Instant`** for both methods.
2. **`Duration`**, not an integer count of milliseconds; Javadoc specifies nanosecond resolution.
3. **No**; for instant events, both timestamps are equal.
4. **No**; it may be an instant event or an interval too small when truncated to milliseconds.
5. An **application-specific budget**, not the event's duration by default.
6. **No**; that gives the age of the event up to analysis time. Use `getDuration()` to measure event duration.
7. **No**; 25 ms is the actual elapsed time of the event, and 500 ms is the limit recorded by the business field.
8. **No**; the event type may have been disabled or filtered by a threshold.
9. **No**; keep `Instant` and format using `ZoneId.of("Asia/Ho_Chi_Minh")`.
10. **Sequential iteration**, with resource limits and streaming statistics.

## 20. Summary

- **`RecordedEvent.getStartTime()` and `getEndTime()` → `Instant`**: two points on the timeline; for instant events they are equal.
- **`RecordedEvent.getDuration()` → `Duration`**: the event's duration, not a `long` millisecond count.
- **`RecordedObject.getInstant(field)` and `getDuration(field)`** read **individual fields** carrying `@Timestamp`/`@Timespan` annotations; do not confuse them with event metadata.
- For real JFR files, use `RecordingFile` + `hasMoreEvents()` + `readEvent()`; filter for the exact event type.
- For performance data, **event type semantics, thresholds, sampling, recording windows, and clock accuracy** determine interpretation.
- Do not take the sum of durations as wall-clock time when events overlap; do not compare timestamps across hosts lacking clock sync; do not treat sub-1 ms values as absolute zero.
- These mechanisms **remain suitable for Java 11 and later**, without legacy APIs or old commercial tools.

## Official Documentation

- [Java SE 11 — RecordedEvent: getStartTime, getEndTime, getDuration](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html).
- [Java SE 11 — RecordedObject: getInstant, getDuration(String), hasField](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html).
- [Java SE 11 — RecordingFile: hasMoreEvents, readEvent, readAllEvents](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html).
- [Java SE 11 — Event: begin, end, commit, shouldCommit](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html).
- [Java SE 11 — Recording and EventSettings](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html).
- [Java SE 11 — @Timestamp and @Timespan](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Timestamp.html).
- [Java SE 11 — @Timespan](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Timespan.html).
- [Java SE 11 — jfr command](https://docs.oracle.com/en/java/javase/11/tools/jfr.html).
