# Setting Time Ranges with setStartTime and setEndTime in Java JFR EventStream

## 1. Goal: Reading the Exact Portion of JFR Events Needed for Analysis

**Java Flight Recorder (JFR)** collects JVM and application activity events: GC, CPU, threads, memory allocation, I/O, and **custom events**. The `jdk.jfr.consumer.EventStream` API allows registering callbacks to process events, reading from a `.jfr` recording file or a JFR repository.

When an application only needs to analyze a specific time range—such as a few minutes during an incident—two methods on `EventStream` are very useful:

~~~java
void setStartTime(java.time.Instant startTime);
void setEndTime(java.time.Instant endTime);
~~~

- **`setStartTime(Instant)`** specifies the **start time** of the event stream to be processed.
- **`setEndTime(Instant)`** specifies the **end time** of the stream; the Java documentation specifies that **at the end time, the stream is closed**.
- Both must be called **before `start()` or `startAsync()`**. Calling them after the stream has started throws `IllegalStateException`.
- `Instant` is an absolute point on the timeline; it is not a local time string, a relative duration, or a number of minutes from the API call.

Usage pattern:

~~~java
try (EventStream stream = EventStream.openFile(path)) {
    stream.setStartTime(from);
    stream.setEndTime(to);
    stream.onEvent("jdk.CPULoad", event -> {
        System.out.println(event.getEndTime());
    });
    stream.start();
}
~~~

This is an **illustrative code fragment**: it requires imports, a `Path path` pointing to a real JFR file, and computed `Instant from/to` values. The **complete standalone runnable program** is in Section 6.

The `EventStream` API has existed since **Java 14** and continues to be supported in modern JDKs. This lesson uses **Java 17+**, requiring no preview flags or obsolete idioms.

## 2. Distinguishing Three Time Concepts

| Concept | Java Representation | What Is It Used For? |
| --- | --- | --- |
| Time to **start reading the stream** | `Instant from` → `setStartTime(from)` | Chooses the starting point for consuming events |
| Time to **end the stream** | `Instant to` → `setEndTime(to)` | Bounds the endpoint; the stream closes when reached |
| Time **of each event** | `RecordedEvent.getStartTime()`, `getEndTime()`, `getDuration()` | Analyzes when an event occurred and how long it lasted |

**Do not equate stream bounds with the timestamps of every event.**

A duration event might start at `10:00:00` and end at `10:00:05`. If you want to find “all operations **overlapping** the interval 10:00:02–10:00:04,” that is an **application analysis policy** that must be expressed explicitly using `getStartTime()` and `getEndTime()`. Do not assume that merely calling both setters guarantees every reported event **both starts and ends entirely within that range**.

For **instant events**, the `RecordedEvent` documentation notes that `getStartTime()` equals `getEndTime()`. For duration events, the two timestamps may differ.

In applications requiring **exact boundary semantics** (for example `[from, to)` vs `[from, to]`), add an **explicit timestamp comparison inside the callback**, while using `setStartTime/setEndTime` to bound how much data the stream consumes. The setters are not a SQL query contract guaranteeing all business rules on time boundaries.

## 3. Syntax and Lifecycle: Must Be Set Before Running

Proper usage, in order:

~~~java
EventStream stream = EventStream.openFile(file);
try (stream) {
    stream.setStartTime(from);
    stream.setEndTime(to);
    stream.onEvent("demo.Order", event -> process(event));
    stream.start();
}
~~~

This is a **code fragment** example, where `file` is a `Path` and `process` is an application-defined function.

Sequence:

1. **Open the stream** matching the data source: `openFile`, `openRepository`, or a specialized stream type.
2. **Configure the time window** before the stream starts.
3. **Register callbacks** by event name with `onEvent(String, Consumer)`.
4. **Start processing** using `start()` (synchronous) or `startAsync()` (asynchronous).
5. **Close the stream** using try-with-resources or an appropriate termination mechanism.

### Wrong: Changing the Time Range After Starting

~~~java
// Intentionally wrong lifecycle order:
EventStream stream = EventStream.openFile(file);
stream.startAsync();
stream.setStartTime(from); // IllegalStateException.
~~~

Both `setStartTime` and `setEndTime` require configuration before the stream runs. They cannot be used to **“jump” to another range within the same running stream**.

If you need to inspect a different window in the **same JFR file**, close the old stream, create a **new `EventStream`**, configure the new timestamps, and start it. For an actively changing repository source, old data may have been rotated/deleted, so opening a new stream **does not guarantee** re-reading the entire history.

### `start()` vs. `startAsync()`

| API | Mechanism | Appropriate Use |
| --- | --- | --- |
| `start()` | Dispatches callbacks on the calling thread; runs until the source ends or the stream is closed | Reading a finite `.jfr` file completely; easy to test and aggregate results |
| `startAsync()` | Dispatches callbacks on a separate thread | Observing a live source, GUI, or service that must keep working |
| `awaitTermination(Duration)` | Waits until the stream completes/closes or until timeout/thread interruption | Bounded waiting on an asynchronous source |
| `close()` | Requests closing/releasing resources; may stop at the next flush | Cleanup when no further data is needed |

Do not call `start()` a second time on a stream that has already started or closed. With asynchronous callbacks, protect shared data according to concurrency rules; an ordinary `ArrayList` should not be read and written concurrently without synchronization. The example in Section 6 intentionally uses **synchronous `start()`** to make exact stdout verification straightforward.

## 4. Timestamps Are `Instant`, Not Display Time Zones

Argument type:

~~~java
import java.time.Instant;

Instant from = Instant.parse("2026-11-07T02:00:00Z");
Instant to = Instant.parse("2026-11-07T02:05:00Z");
~~~

The `Z` denotes **UTC offset +00:00**. Both `Instant`s are absolute points in time, independent of the default time zone of the host machine.

If a user provides local time (for example, `09:00` in a region), **attach the right `ZoneId`** and convert to `Instant`:

~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.Instant;

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant from = LocalDateTime.of(2026, 11, 7, 9, 0)
        .atZone(zone).toInstant();
Instant to = LocalDateTime.of(2026, 11, 7, 9, 5)
        .atZone(zone).toInstant();
~~~

This is a **conceptually standalone code fragment** (it does not need to sit alongside the earlier snippet). With UTC+07:00 on that date, the two instants correspond to `2026-11-07T02:00:00Z` and `2026-11-07T02:05:00Z`.

**Common mistake:** writing `Instant.parse("2026-11-07T09:00:00")` without a time zone or offset. `Instant.parse` requires a timestamp format with an offset/UTC designator and cannot guess which time zone `09:00` belongs to.

### Selecting an Entire Local Calendar Day

If you want data for **November 7, 2026 in a specific time zone**, build a half-open interval from the **start of that day** to the **start of the next day**:

~~~java
import java.time.LocalDate;
import java.time.ZoneId;

LocalDate day = LocalDate.of(2026, 11, 7);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant from = day.atStartOfDay(zone).toInstant();
Instant to = day.plusDays(1).atStartOfDay(zone).toInstant();
~~~

Use `day.plusDays(1).atStartOfDay(zone)` rather than assuming adding exactly 24 hours works in every region, if the application may handle Daylight Saving Time (DST) transitions. A local calendar day is not always 24 absolute hours in time zones with DST.

### Validating the Order of the Two Timestamps

Before calling the setters, validate the contract yourself:

~~~java
if (!from.isBefore(to)) {
    throw new IllegalArgumentException("from must be before to");
}
~~~

This is an **application-enforced check**, not a claim that `EventStream` always throws this exact exception for every `from >= to` case. An empty or inverted window is usually an input error that should be caught early.

## 5. Choosing the Source: Recording File or Repository?

`EventStream` provides stream factories:

| Creation Method | Data Read | Default When No Start Time Is Set |
| --- | --- | --- |
| `EventStream.openFile(Path file)` | Existing `.jfr` recording file | Starts from the first event in the file |
| `EventStream.openRepository()` | Current JVM's JFR repository | Starts with the **next flushed** event, without re-reading full history |
| `EventStream.openRepository(Path directory)` | Caller-specified JFR disk repository | Also starts by default with newly flushed events |
| `RecordingStream` | Configures and creates a recording for the current JVM | Controls the recording and processes events in the same object |

**Key difference:** A `.jfr` file is a **finite source** with already stored data; a repository is a **source that may receive new data over time**. Setting `setStartTime` in the past **cannot recreate events that were never recorded or have already been evicted from the repository**.

For a file, setting a range completely outside the file's timespan normally yields **no matching events** and the stream ends when the source finishes; do not treat that as a mandatory error. For a repository, the source may keep producing new events, so `start()` may wait for more data, and setting an end time or closing the stream bounds its lifecycle.

When the goal is “read from 10:00 to 10:05 **yesterday**,” the safe, reproducible choice is usually a **saved `.jfr` file** covering that timeframe. Do not open the current repository and assume yesterday's data is still there.

### Combining Event Name and Time Range

~~~java
try (EventStream stream = EventStream.openFile(file)) {
    stream.setStartTime(from);
    stream.setEndTime(to);
    stream.onEvent("jdk.GarbageCollection", event -> {
        System.out.println(event.getDuration());
    });
    stream.start();
}
~~~

This is an **integration snippet**. `onEvent("jdk.GarbageCollection", ...)` dispatches only for **that event type**, reducing work inside the callback. Meanwhile, `setStartTime/setEndTime` determines the stream's time range. The two filters serve **different** dimensions and do not replace one another.

## 6. Runnable Java 17+ Example: Selecting Exact Events in a Range

The following example directly demonstrates using both setters **without depending on real-world wall-clock time**.

Instead of hardcoding `Instant.now().minusSeconds(5)` without knowing exact event times, the program:

1. Creates a temporary JFR file containing **three custom instant events** with IDs 1, 2, and 3 separated in time.
2. Reads the real timestamps from the generated file.
3. Computes a `from` timestamp **halfway between event 1 and event 2**, and a `to` timestamp **halfway between event 2 and event 3**.
4. Opens an `EventStream` on that same file, sets start/end before `start()`, and listens only for the custom event type.
5. Verifies that only **ID 2** is received, then deletes the temporary file.

Create the file **`EventStreamWindowDemo.java`**:

~~~java
import java.nio.file.*;
import java.time.*;
import java.util.*;
import jdk.jfr.*;
import jdk.jfr.consumer.*;

public class EventStreamWindowDemo {

    @Name("demo.WindowPoint")
    @StackTrace(false)
    static class Point extends Event {
        int id;
    }

    // Midpoint between two events, avoiding ambiguity over
    // whether an event exactly on a boundary is included.
    static Instant middle(Instant first, Instant second) {
        if (!first.isBefore(second)) {
            throw new IllegalArgumentException("events too close");
        }
        return first.plusNanos(
            Duration.between(first, second).toNanos() / 2
        );
    }

    public static void main(String[] args) throws Exception {
        Path path = Files.createTempFile("event-window-", ".jfr");
        try {
            // 1. Generate sample data in a real recording.
            try (Recording rec = new Recording()) {
                rec.setToDisk(true);
                rec.enable(Point.class)
                   .withoutThreshold()
                   .withoutStackTrace();
                rec.start();

                for (int id = 1; id <= 3; id++) {
                    Thread.sleep(180);
                    Point e = new Point();
                    e.id = id;
                    e.commit();
                }
                rec.stop();
                rec.dump(path);
            }

            // 2. Determine actual timestamps from the sample file.
            List<RecordedEvent> events =
                RecordingFile.readAllEvents(path).stream()
                    .filter(e -> "demo.WindowPoint"
                        .equals(e.getEventType().getName()))
                    .sorted(Comparator.comparing(
                        RecordedEvent::getEndTime))
                    .toList();

            if (events.size() != 3) {
                throw new AssertionError(
                    "Events = " + events.size()
                );
            }

            Instant from = middle(
                events.get(0).getEndTime(),
                events.get(1).getEndTime()
            );
            Instant to = middle(
                events.get(1).getEndTime(),
                events.get(2).getEndTime()
            );

            // 3. Select a range in the middle of the 3 events.
            List<Integer> selected = new ArrayList<>();

            try (EventStream es = EventStream.openFile(path)) {
                es.setStartTime(from);
                es.setEndTime(to);
                es.onEvent("demo.WindowPoint",
                    e -> selected.add(e.getInt("id")));
                es.start();
            }

            System.out.println(
                "source-count=" + events.size()
            );
            System.out.println("window-ids=" + selected);
            System.out.println(
                "window-count=" + selected.size()
            );
        } finally {
            Files.deleteIfExists(path);
        }
    }
}
~~~

Compile and run with JDK 17 or newer (no external libraries needed):

~~~bash
javac -encoding UTF-8 EventStreamWindowDemo.java
java EventStreamWindowDemo
~~~

**Verified output by running on OpenJDK 24:**

~~~text
source-count=3
window-ids=[2]
window-count=1
~~~

### Detailed Mechanism Explanation

- `@Name("demo.WindowPoint")` sets the event type name used when calling `onEvent("demo.WindowPoint", ...)`.
- `@StackTrace(false)` avoids recording stack traces for a custom event that does not need call stacks; `withoutStackTrace()` ensures the recording configuration does not capture stack traces for this event type.
- `rec.enable(Point.class).withoutThreshold()` enables recording for the event type without a duration threshold, suitable for the instant events in the example.
- `Thread.sleep(180)` creates sufficient separation for the demo; it does **not** mean event timestamps are defined by sleep clocks or have exact 180 ms precision.
- `RecordingFile.readAllEvents` reads all events in the file, and the code then filters for the demo's events and sorts by `getEndTime()`.
- `middle(t1,t2)` computes a midpoint between two distinct timestamps, avoiding dependence on exact boundary rules when an event lies **directly on a boundary**. If timestamps do not increase, the program fails clearly instead of producing ambiguous results.
- `setStartTime(from)` and `setEndTime(to)` are called **before `es.start()`**. The callback is registered only for `demo.WindowPoint` and extracts the `id` field.
- Because these are **instant events** with timestamps 1 < 2 < 3, the window from midpoint(1,2) to midpoint(2,3) includes only event 2. Thus the output IDs are `[2]`.
- `es.start()` synchronously processes the matching portion of the file and finishes; `awaitTermination()` is not needed.
- `Files.deleteIfExists(path)` in `finally` cleans up demo data. For production files, **do not delete user recordings automatically**.

This example creates real data and reads real data rather than printing hardcoded values. However, computing a range from midpoints between events is only for testing; in real applications, `from/to` typically come from incident timestamps, log timestamps, or user input.

## 7. Controlling Exact Time-Boundary Policies

The setter names `setStartTime/setEndTime` sound like a SQL `WHERE eventTime BETWEEN ...` filter. However, the documentation describes them as **stream bounds**, without claiming every business policy for multi-second duration events.

When you need a **half-open window [from, to)** on **event end time**, write an explicit condition:

~~~java
static boolean endsWithin(
        RecordedEvent event, Instant from, Instant to) {
    Instant time = event.getEndTime();
    return !time.isBefore(from) && time.isBefore(to);
}
~~~

This is a **method fragment**; it requires importing `jdk.jfr.consumer.RecordedEvent` and `java.time.Instant`, and can be used inside callbacks if exact `[from, to)` semantics are needed.

- `!time.isBefore(from)` corresponds to `time >= from`.
- `time.isBefore(to)` corresponds to `time < to`.
- Thus, an event ending **exactly at `from` is accepted**, while one ending exactly at `to` is excluded under this custom policy.

For duration events, you can choose one of three questions:

| Policy | Meaning | Illustrative Condition |
| --- | --- | --- |
| End within | Event ends in [from, to) | `end >= from && end < to` |
| Fully contained | Entire event falls within [from, to) | `start >= from && end < to` |
| Overlaps | Duration event intersects [from, to) | `start < to && end > from` |

The conditions in the table are **mathematical expressions** and must be translated into `Instant.isBefore/isAfter` calls in Java.

Be careful: the **overlaps** rule `start < to && end > from` applies to **positive-duration events**. An **instant event** with `start == end == from` would not satisfy that condition, even though a point-in-window `[from, to)` policy might intend to include it. For instant events, use a point timestamp check such as `endsWithin`.

**Do not use the setters as an absolute substitute for an exact boundary-checking predicate.** Depending on the source and how JFR delivers events across flushes/chunks, stream-level filtering governs stream consumption/closing semantics rather than business data policies.

## 8. Time-Bounded EventStream Does Not Create or Recover Data

`setStartTime(from)` **does not**:

- Enable collection for events the recording/JVM never recorded.
- Recover chunks already evicted by the JVM repository due to retention.
- Modify event timestamps.
- Make a `Recording` start recording retroactively into the past.
- Automatically open other `.jfr` files or merge multiple files.
- Replace time zone resolution and date parsing on input.

`setEndTime(to)` **does not**:

- Automatically set `Recording.setMaxAge/setMaxSize` or `Recording.setDuration`.
- Delete generated `.jfr` files.
- Guarantee all data timestamped before `to` was flushed if a live source closes too early or loses data.
- Cancel other JFR recordings running in the same JVM.

This is especially important in production diagnostics: if an instance stopped before a recording was saved, asking `EventStream` to read “30 minutes ago” cannot reconstruct events that do not exist in the source.

### Finished Files Differ from Live Repositories

When processing a JFR file, `EventStream.openFile(file)` stops after processing available data; if the end time lies after the end of the file, no extra data appears. For a repository actively updated by a JVM, the stream can wait for new events; `setEndTime` can serve as an auto-close bound.

Because events are flushed in batches/chunks, **the time a callback receives an event does not necessarily equal the time the event occurred**. Do not use `Instant.now()` inside a callback as a substitute for `event.getStartTime()/getEndTime()` when performing historical analysis.

## 9. Event Ordering and Delivery: Do Not Infer Global Ordering

The `EventStream` documentation states:

- Events are delivered **in batches**.
- Within a batch, events are sorted by **end time**.
- An event in a later batch may carry an earlier timestamp than an event in an earlier batch, because only events available at flush time are sorted relative to that batch.
- You can call `setOrdered(false)` when sorting is unnecessary to reduce sorting overhead.

Therefore, with a **live repository** source, **do not** assert that all callbacks receive events in strictly increasing timeline order. If a globally ordered report is needed after collection, store the required fields and re-sort by timestamp within a bounded scope; also account for flush latency, late-arriving data, and memory cost.

### Avoid Retaining `RecordedEvent` Beyond the Callback When Reuse Is Enabled

`EventStream.setReuse(boolean)` allows reusing the same `RecordedEvent` object across dispatches. When reuse is `true`, do not keep references to the event after the callback finishes. **Extract needed data directly inside the callback**, or set `setReuse(false)` before starting the stream if you want distinct objects (at the cost of extra memory allocation).

In the Section 6 example, the callback extracts only `int id` and adds it to `List<Integer>`, without retaining `RecordedEvent`. Thus, changing reuse is unnecessary there.

## 10. Usage with a Running Repository Source

An illustrative pattern for the current JVM:

~~~java
import java.time.Duration;
import java.time.Instant;
import jdk.jfr.consumer.EventStream;

try (EventStream stream = EventStream.openRepository()) {
    Instant from = Instant.now().minus(Duration.ofSeconds(30));
    Instant to = Instant.now().plus(Duration.ofSeconds(10));

    stream.setStartTime(from);
    stream.setEndTime(to);

    stream.onEvent("jdk.CPULoad", event -> {
        System.out.println(
            "CPU event end time: " + event.getEndTime()
        );
    });

    stream.startAsync();
    stream.awaitTermination(Duration.ofSeconds(15));
}
~~~

This is a **code fragment inside a method handling `IOException/InterruptedException`**; it is not a standalone runnable class.

Key points to understand:

1. `openRepository()` uses the JVM's own repository; it **does not create a new recording** merely by opening the stream. Events must actually be collected/flushed into the source.
2. `from` set 30 seconds before `Instant.now()` only asks to start looking from that point **if the data is still present** in the repository.
3. `to` is 10 seconds in the future. Upon reaching the end time, the stream is closed; the callback may receive a few, many, or **0** `jdk.CPULoad` events depending on recordings, event settings, and flushes.
4. `startAsync()` lets the calling thread continue. `awaitTermination(Duration.ofSeconds(15))` waits **at most** that duration; it does not prove all desired events were collected.
5. Try-with-resources closes the stream even on errors; avoid leaving a stream running indefinitely after monitoring is finished.

### When You Need to Create a Recording Simultaneously

`jdk.jfr.consumer.RecordingStream` implements `EventStream` and can enable specific events and start a recording on the current JVM. Example:

~~~java
import java.time.Duration;
import java.time.Instant;
import jdk.jfr.consumer.RecordingStream;

try (RecordingStream stream = new RecordingStream()) {
    stream.enable("jdk.CPULoad")
          .withPeriod(Duration.ofSeconds(1));
    stream.setEndTime(Instant.now().plusSeconds(5));
    stream.onEvent("jdk.CPULoad", event -> {
        System.out.println(event.getEndTime());
    });
    stream.start();
}
~~~

This is an **integration snippet**. It does not promise a fixed event count because periodic events depend on runtime execution and flushing. `RecordingStream` fits when an application wants to **create and consume** a recording from the present onward. `EventStream.openFile` fits when you need to **replay history in a file**.

Setting `setStartTime` to a past time on a `RecordingStream` **cannot make it generate events from before the recording started**.

## 11. Common Mistakes and Fixes

| Mistake or Misconception | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| Calling `setStartTime` after `startAsync()` | The stream has already started; the API throws `IllegalStateException` | Configure before starting |
| Passing `LocalDateTime` directly | The setter requires `Instant` | Convert via `ZoneId` then `toInstant()` |
| Using local date/time while assuming UTC | Off by hours, selects the wrong window | Specify zone/offset on input |
| Calling `Instant.parse("2026-11-07T09:00")` | Missing appropriate offset/UTC designator | Use `LocalDateTime + ZoneId` or ISO-8601 with `Z` |
| Allowing `from >= to` | Nonsensical range for business logic | Check `from.isBefore(to)` before configuring |
| Thinking setters filter every event by exact business `[from, to)` | Setters configure **stream** bounds, not all duration-event policies | Use an explicit predicate on `getStartTime/getEndTime` |
| Assuming event end time equals callback execution time | Events may be delivered when a batch/chunk flushes | Read timestamps from `RecordedEvent` |
| Assuming `setStartTime` recovers deleted history | Data is no longer in the repository/file | Ensure retention and recording beforehand |
| Opening `openRepository()` and expecting all events | Defaults to next flushed event; source may not be recording | Check recording/event settings |
| Using `onEvent(event -> ...)` and handling all types | Excessive unneeded callbacks and classification cost | Use `onEvent("event.name", ...)` when type is known |
| Retaining `RecordedEvent` with reuse enabled | The object may be reused for another event | Extract data in the callback or call `setReuse(false)` |
| Expecting `startAsync()` to have finished processing | Callbacks run on another thread | Use `awaitTermination`/signals and proper lifecycle |
| Thinking `setEndTime` stops all JFR in the JVM | It is the end bound of **this stream**, not a kill switch for other recordings | Control recordings via dedicated management APIs |
| Testing live-source event counts against a hardcoded number | Depends on flushing, event settings, and frequency | Create a finite fixture file like Section 6 for tests |
| Analyzing JFR files from untrusted locations | Files may contain sensitive or malformed data | Open recordings only from trusted sources with restricted permissions |

## 12. Application Implementation Checklist

1. **Data source:** reading a `.jfr` file, a running JVM repository, or creating a new recording?
2. **Timestamps:** are `from/to` accurate UTC `Instant`s? If derived from local date/time, is the zone right?
3. **Validity:** does `from.isBefore(to)` hold? If an empty window is intentional, how will the application report it?
4. **Lifecycle:** were setters called and callbacks registered **before** `start/startAsync`?
5. **Event types:** should you specify `onEvent("jdk.EventName", ...)` instead of processing everything?
6. **Event condition:** for duration events, does the app want events ending in, fully contained in, or overlapping the range?
7. **Boundaries:** do you need `[from, to)` or `[from, to]`? Does the in-callback predicate express that accurately?
8. **Availability:** does the source contain data for that range, or has repository retention expired?
9. **Delivery:** sync or async? Possible flush delay? Are callbacks thread-safe and handling exceptions?
10. **Ordering:** are there any false assumptions about global ordering across batches?
11. **Performance:** are too many events held in RAM or filters set too broadly?
12. **Security:** `.jfr` files can hold class/thread/file/network metadata or custom payloads; are read permissions and retention managed?

## 13. Exercises and Suggested Answers

### Exercise 1 — Setting a 5-Minute Window

You have a recording file and want to read CPU load from `09:00` to `09:05` on November 7, 2026 in Vietnam. Create two `Instant`s and configure the setters before starting.

**Answer:**

~~~java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant from = LocalDateTime.of(2026, 11, 7, 9, 0)
        .atZone(zone).toInstant();
Instant to = LocalDateTime.of(2026, 11, 7, 9, 5)
        .atZone(zone).toInstant();

try (EventStream stream = EventStream.openFile(file)) {
    stream.setStartTime(from);
    stream.setEndTime(to);
    stream.onEvent("jdk.CPULoad", event -> {
        System.out.println(event.getEndTime());
    });
    stream.start();
}
~~~

This is an **integration snippet** (requires type imports and `file` pointing to a real file). The two UTC instants are `02:00:00Z` and `02:05:00Z`.

### Exercise 2 — Calling `startAsync` Then Changing the Window

~~~java
stream.startAsync();
stream.setEndTime(Instant.now().plusSeconds(30));
~~~

**Answer:** wrong. `setEndTime` must be called **before** the stream starts; the API may throw `IllegalStateException`. Fix the order: set the end time, register callbacks, then call `startAsync()`.

### Exercise 3 — Duration Event Overlapping a Window

An event starts at 10:00:00 and ends at 10:00:05. Does the analysis interval `[10:00:02, 10:00:04)` contain this event?

**Answer:** under the **fully contained** policy, no; under **overlaps**, yes; under the **end within** policy, no. Therefore, the application must clarify the semantics before filtering. The two setters do not replace this decision.

### Exercise 4 — No Events Despite a Valid Window

`from` is 30 minutes ago, yet you open `EventStream.openRepository()` and receive zero `jdk.CPULoad` events. List at least three possible causes.

**Suggested answer:** the repository no longer retains older data; no recording or event type is enabled; events have not been flushed yet; the window has already ended; or no events existed in that window. Do not rush to blame the setters.

### Exercise 5 — Proving Range Filtering from a Fixture

Run `EventStreamWindowDemo.java` and observe `window-ids=[2]`. Then adjust `from` to lie between event 2 and event 3, and `to` to be slightly after event 3. Predict which events will be selected by timestamp, then run and compare. Be careful not to place boundaries directly on event timestamps so results do not depend on boundary edge cases.

### Exercise 6 — Choosing the Right Timestamp

In a duration event, `getStartTime()` is before `from` and `getEndTime()` lies in `[from, to)`. State whether the event is accepted under the three policies in Section 7.

**Answer:** `end within`: yes; `fully contained`: no; `overlaps`: yes (since the event has positive duration and actually overlaps the interval).

## 14. Applicable Official Documentation

- [Oracle JDK 25 — EventStream API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): `setStartTime`, `setEndTime`, `openFile`, `openRepository`, `start/startAsync`, flush, ordering, reuse, and callback lifecycle.
- [Oracle JDK 17 — EventStream API](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): confirms methods are stable and available since Java 14.
- [Oracle JDK 17 — RecordedEvent API](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): event start/end timestamps and `getDuration()`.
- [Oracle JDK 17 — RecordingFile API](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading saved recordings, `readAllEvents`.
- [Oracle JDK 17 — Recording API](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Recording.html): creating and dumping recordings used in examples.
- [Oracle JDK 17 — Event API](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Event.html): custom events and `commit()`.
- [OpenJDK JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349): design basis for event streaming introduced in Java 14.