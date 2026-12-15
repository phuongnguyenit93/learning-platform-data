# Reading Start Time, Duration, and Thread Information of a JFR Event

> **Context:** Java 14 → *JFR Event Processing* → **Reading start time, duration, and thread information**. The JFR Event Streaming API (`RecordingStream`) appeared in Java 14 (JEP 349); `RecordedEvent`, `RecordedThread`, and `RecordingFile` remain part of the supported `jdk.jfr.consumer` API in modern JDKs. This lesson uses **Java 17+** and clearly distinguishes certain capabilities available only from **Java 21+**. No `--enable-preview` or legacy APIs are needed.

## 1. Why Are These Three Groups of Information Needed?

When analyzing a Java Flight Recorder (JFR) event, we typically need to know:

1. **When did the event start?** Use `RecordedEvent.getStartTime()` to get an `Instant`.
2. **How long did the event last, and when did it end?** Use `getDuration()` to get a `Duration` and `getEndTime()` to get an `Instant`.
3. **Which thread is associated with the event?** Use `getThread()` to get a `RecordedThread`, if thread information was recorded; from there read the thread's name and IDs.

These three groups serve practical questions:

- How long did a task take; did it exceed a monitoring threshold?
- Did the event occur before or after a given point in time?
- On which Java threads did slow events appear?
- Is it the thread that performed the work or merely the **thread reading the JFR stream**?
- When was the event recorded compared to when the consumer callback received it?

**Core point:** `RecordedEvent` is **recorded event data**. The time and thread inside it generally describe **the event in the JVM**, not the time when the current Java callback was just invoked.

## 2. Current Standard API Table

| Method | Return type | Meaning |
| --- | --- | --- |
| `event.getStartTime()` | `java.time.Instant` | Event start time |
| `event.getEndTime()` | `java.time.Instant` | Event end time |
| `event.getDuration()` | `java.time.Duration` | Event duration, with up to nanosecond resolution |
| `event.getThread()` | `RecordedThread` or `null` | Thread from which the event was committed, **if recorded** |
| `event.getEventType().getName()` | `String` | Event type name, e.g., `jdk.ThreadSleep` or `demo.TimedTask` |
| `event.getStackTrace()` | `RecordedStackTrace` or `null` | Stack trace if the event collected a stack trace |
| `event.getString("fieldName")` | `String` or `null` | Custom field of the event type if name/type matches |
| `thread.getJavaName()` | `String` or `null` | Recorded Java thread name |
| `thread.getJavaThreadId()` | `long` | Java thread ID, or `-1` if no Java thread |
| `thread.getId()` | `long` | JFR ID of the recorded thread; not identical to Java/OS thread IDs |
| `thread.getOSName()` | `String` or `null` | OS thread name if available |
| `thread.getOSThreadId()` | `long` | OS thread ID, or `-1` if unavailable |
| `thread.getThreadGroup()` | `RecordedThreadGroup` or `null` | Thread group if information is available |

The methods listed above are available in **JDK 17**. Specifically, `RecordedThread.isVirtual()` is only available starting in **Java 21**, so **do not call it** in files compiled with `--release 17`. If a project uses JDK 21+, you can distinguish virtual threads using that API, but you should not infer virtual/platform solely from `getOSThreadId()`.

In JFR, event names and field lists can vary across event types and JDK versions. Use strongly typed APIs like `getStartTime()`, `getDuration()`, and `getThread()` for common metadata; read custom fields only after checking the event type's schema.

## 3. Reading Timestamps: `Instant` vs. Length `Duration`

### 3.1. Start and end times

~~~java
Instant begin = event.getStartTime();
Instant end = event.getEndTime();
~~~

This is a **snippet placed inside a handler or method receiving `RecordedEvent event`**, requiring `import java.time.Instant`. According to the Javadoc, `getStartTime()` and `getEndTime()` return non-null `Instant` values. For an **instant event**, these two values are equal.

An `Instant` is a **point on the UTC timeline**, not by default the local time of the JVM, console, or user's system. To display in a time zone:

~~~java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
String displayed = event.getStartTime().atZone(zone).toString();
~~~

The snippet above requires `import java.time.ZoneId`. Changing the time zone only changes **how a point in time is represented**; it does not alter the timestamp recorded by JFR. Use `Instant` for storage, comparison, and event correlation; choose an explicit time zone when rendering reports.

### 3.2. Duration

~~~java
Duration duration = event.getDuration();
long millis = duration.toMillis();
long nanos = duration.toNanos();
~~~

This is also a **code snippet inside a method**, requiring `import java.time.Duration`. `getDuration()` returns a non-null `Duration`; `toMillis()` converts to milliseconds by truncating sub-millisecond fractions. An event lasting 500 microseconds can return `toMillis() == 0` even though its duration is **not** zero.

`Duration.toNanos()` can throw `ArithmeticException` if the duration is too large to fit in a `long`; keep the `Duration` type when you do not strictly need an integer nanosecond count. `Duration.toString()` displays ISO-8601 format suitable for debugging, e.g., `PT0.08S`, though there is no guarantee an event will last exactly 80 ms just because the program called `Thread.sleep(80)`.

If you want to measure an event in milliseconds for a dashboard:

~~~java
double milliseconds =
        event.getDuration().toNanos() / 1_000_000.0;
~~~

This approach is reasonable for **small, bounded durations** (such as JFR task-measurement examples); for durations that could be very large, handle `long` overflow before calling `toNanos()`.

### 3.3. What `getDuration()` Does NOT Measure

- Not the time the `onEvent(...)` handler took to run.
- Not the time from `commit()` until the stream callback received the event.
- Not the JVM's uptime or the time since `RecordingStream.start()` was called.
- Not necessarily equal to another `System.currentTimeMillis()` measurement on the consumer side.

It is the **duration recorded by JFR for the event**. For a custom event with `begin()` and `end()`, the duration corresponds to the activity span marked by the producer; for an instant event, per the Javadoc, `getStartTime()` equals `getEndTime()` and the duration is 0.

**Precision boundaries:** measurements depend on how the event is generated, timestamp resolution, threshold settings, and JVM scheduling. Do not write a unit test requiring a task with `Thread.sleep(80)` to have `duration.toMillis() == 80`.

## 4. Reading Thread Info: `RecordedThread` Is Not the Running `Thread`

~~~java
RecordedThread recordedThread = event.getThread();

if (recordedThread != null) {
    String javaName = recordedThread.getJavaName();
    long javaId = recordedThread.getJavaThreadId();
    long jfrId = recordedThread.getId();
}
~~~

This is a **snippet inside a handler**, requiring `import jdk.jfr.consumer.RecordedThread`.

`RecordedEvent.getThread()` returns the thread **from which the event was committed**, or `null` if thread information was not recorded. It does **not** have the same type as `java.lang.Thread` and does not mean "the current thread running the handler."

### 4.1. Distinguishing the IDs

- `getJavaThreadId()`: Java thread ID, matching the ID concept of `java.lang.Thread`; **-1** if no corresponding Java thread exists.
- `getId()`: JFR identifier of the recorded thread, distinct from the Java ID system and distinct from the OS thread ID; do not substitute these values for one another.
- `getOSThreadId()`: OS thread ID, **-1** if it does not exist or was not recorded. With virtual threads or special threads, do not assume a 1:1 OS thread ID always exists.

To analyze logs or correlate events within the **same JVM/recording**, store the ID along with the event name, timestamp, and context. **Thread names can change and can repeat**, and are not unique identifiers. Thread IDs are not global IDs across multiple JVMs or across restarts.

### 4.2. Handling nullable fields

~~~java
RecordedThread thread = event.getThread();

String displayName = thread == null
        ? "(thread not recorded)"
        : thread.getJavaName();

if (displayName == null) {
    displayName = "(Java name unavailable)";
}
~~~

**Do not** write `event.getThread().getJavaName()` when you do not know for certain that the event type records a thread, because `getThread()` can return null. `getOSName()` and `getThreadGroup()` can also be null; `getJavaThreadId()` and `getOSThreadId()` can be `-1`.

Do not treat thread name as a mandatory value in every event, and do not assume null thread metadata is a JFR bug. There are JVM events and system data not attached to a regular Java thread.

### 4.3. Do not confuse the event-committing thread with the consumer thread

When using `RecordingStream.onEvent(...)`:

- **Producer** is the thread where the JFR event occurred/was committed; `event.getThread()` describes that info if recorded.
- **Consumer** is the thread executing the Java callback. `Thread.currentThread()` **inside the handler** only tells you the consumer callback thread.
- `RecordingStream.start()` processes actions on the **thread calling `start()`**; `startAsync()` processes actions on a separate thread.
- Events may be delivered after a batch is flushed. Do not assume `event.commit()` causes the callback to run synchronously immediately.

For example, a worker named `jfr-worker` might emit an event, while the thread running `onEvent` is `main` if `main` called `stream.start()`. Both thread names **are accurate**, but they answer **two different questions**.

## 5. Runnable Program: Recording Events and Reading Metadata from a JFR File

To keep the demonstration output stable, the example creates a **custom event with a fixed name**, records it with `Recording`, stops recording, and reads the recording via `RecordingFile.readAllEvents(...)`. Actual timestamps, durations, and thread IDs vary across runs, so the program prints only **verifiable properties**.

**File: `JfrEventFieldsDemo.java`**

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedThread;
import jdk.jfr.consumer.RecordingFile;

public class JfrEventFieldsDemo {

    @Name("demo.TimedTask")
    public static class TimedTask extends Event {
        public String operation;
    }

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("jfr-fields-", ".jfr");

        try {
            try (Recording recording = new Recording()) {
                recording.enable(TimedTask.class).withoutThreshold();
                recording.start();

                Thread worker = new Thread(() -> {
                    TimedTask event = new TimedTask();
                    event.operation = "load";

                    event.begin();
                    try {
                        Thread.sleep(80);
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                    }
                    event.end();

                    event.commit();
                }, "jfr-worker");

                worker.start();
                worker.join();

                recording.stop();
                recording.dump(file);
            }

            List<RecordedEvent> events =
                    RecordingFile.readAllEvents(file);

            RecordedEvent selected = events.stream()
                    .filter(event -> "demo.TimedTask"
                            .equals(event.getEventType().getName()))
                    .findFirst()
                    .orElseThrow();

            RecordedThread thread = selected.getThread();

            System.out.println(
                    "type=" + selected.getEventType().getName());
            System.out.println(
                    "operation=" + selected.getString("operation"));
            System.out.println(
                    "startPresent=" + (selected.getStartTime() != null));
            System.out.println(
                    "endPresent=" + (selected.getEndTime() != null));
            System.out.println(
                    "durationPositive=" + selected.getDuration().isPositive());
            System.out.println(
                    "ordered=" + !selected.getEndTime()
                            .isBefore(selected.getStartTime()));
            System.out.println(
                    "thread=" + (thread == null
                            ? "missing" : thread.getJavaName()));
            System.out.println(
                    "threadIdPositive=" + (thread != null
                            && thread.getJavaThreadId() > 0));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Compile and run with JDK 17+ supporting the `jdk.jfr` module:

~~~bash
javac --release 17 -encoding UTF-8 JfrEventFieldsDemo.java
java JfrEventFieldsDemo
~~~

**Stdout in a JDK 24 test run:**

~~~text
type=demo.TimedTask
operation=load
startPresent=true
endPresent=true
durationPositive=true
ordered=true
thread=jfr-worker
threadIdPositive=true
~~~

### Walkthrough of the code

1. `@Name("demo.TimedTask")` creates a clear event name for filtering, avoiding dependence on nested class names.
2. `recording.enable(TimedTask.class).withoutThreshold()` ensures short custom events are not dropped due to a duration threshold. Do not assume every event type has the same recording settings.
3. The worker named `jfr-worker` calls `event.begin()`, performs simulated work, then calls `event.end()` and `event.commit()`. Timestamps and duration are recorded into the event.
4. `worker.join()` ensures the worker has finished before `recording.stop()` and `recording.dump(file)`. That gives the custom event a chance to be written to the file upon stopping.
5. `RecordingFile.readAllEvents(file)` reads all events from the file, not just `demo.TimedTask`; you must **filter by event type name** before accessing the custom field `operation`.
6. `selected.getStartTime()`, `getEndTime()`, and `getDuration()` return time data types; the example prints booleans instead of hardcoded timestamps and duration.
7. `getThread().getJavaName()` identifies the worker that committed the event, not the file-reading thread. The ID is checked only to demonstrate a valid positive Java thread ID exists.
8. The temporary file is deleted in `finally`, even if an error occurs; `Recording` is closed via `try-with-resources`.

**Environment note:** The example requires a JDK distribution with working Flight Recorder and permission to create temporary files. JVM latency, system load, or configuration differences mean **exact timings cannot be fixed**; if JFR is disabled or fails to record the event, the program will throw at `orElseThrow()` rather than silently reporting success.

In production, reading an entire file with `readAllEvents` can consume substantial memory if the file is large. Consider using `RecordingFile` iteratively with `hasMoreEvents()` and `readEvent()`, or stream processing so the whole file is not loaded into a list.

## 6. Equivalent Usage in `RecordingStream.onEvent(...)`

Since Java 14, `RecordingStream` allows reading events being emitted in the **current JVM**. The callback receives a `RecordedEvent`, so **the way time and thread metadata are read is identical**:

~~~java
try (var stream = new jdk.jfr.consumer.RecordingStream()) {
    stream.enable("jdk.ThreadSleep").withoutThreshold();

    stream.onEvent("jdk.ThreadSleep", event -> {
        var start = event.getStartTime();
        var duration = event.getDuration();
        var thread = event.getThread();

        String name = thread == null
                ? "(unknown)" : thread.getJavaName();

        System.out.println(
                start + " | " + duration + " | " + name);
    });

    stream.setEndTime(
            java.time.Instant.now().plusSeconds(3));

    stream.start();
}
~~~

This is an **illustrative snippet placed inside a method**, not a standalone file. It uses a common JDK event (`jdk.ThreadSleep`), but **does not guarantee printing events** if the JVM has no matching sleep event or has not flushed before the stream closes. `start()` itself **blocks the calling thread** while processing, so `setEndTime` or closing from another thread is needed.

Distinguish from `startAsync()`:

~~~java
stream.startAsync(); // onEvent runs on a separate stream thread.
doUsefulWork();      // Application-defined method.
// After completing the intended activity, close the stream deliberately.
stream.close();
~~~

This is only a **structural pattern** after creating/configuring the stream. Do not call `startAsync()` and immediately exit `try-with-resources` if your goal is to receive events, because the stream may close before a batch is processed.

### Event recording time and callback receipt time differ

~~~java
stream.onEvent("jdk.ThreadSleep", event -> {
    java.time.Instant eventStart = event.getStartTime();
    java.time.Instant receivedAt = java.time.Instant.now();

    // Do not replace eventStart with receivedAt.
    // The difference includes event duration and processing/flush delay.
});
~~~

`receivedAt` is only the time **the consumer executes the callback**. In JFR Event Streaming, event delivery may go through buffering/flushing, so never use `receivedAt` as `getStartTime()`. Likewise, `event.getDuration()` is **not** callback execution time.

## 7. Details About Timestamps and Duration to Watch Out For

### 7.1. Instant events vs. duration events

- **Instant event**: per the Javadoc, `getStartTime()` = `getEndTime()`; `getDuration()` corresponds to `Duration.ZERO`.
- **Duration event**: spans from start to end, such as a custom event using `begin()`/`end()`. Do not assume every event has a positive duration; many events simply mark a point in time.
- **JFR threshold:** some events have a threshold; events with short durations may not be recorded if they do not exceed the configured threshold. For the custom event in the example, `withoutThreshold()` ensures even short events are recorded.
- **Nanosecond vs. millisecond:** `Duration` supports nanosecond precision; `toMillis()` can become 0 for very short events. This is not necessarily an error.
- **Very large durations:** if converting to integer `toNanos()`, watch out for overflow; keep `Duration` or use a unit suited to the data range.

### 7.2. Event time is not absolute callback order

Multiple events can be recorded on different threads, and the consumer then receives them in batches. When analyzing, use event timestamps to order or correlate, not merely the order of log lines printed from callbacks.

Do not assume an event is always delivered the instant the producer calls `commit()`. Do not assume two events with the same timestamp necessarily occurred on the same thread. If business logic requires synchronization, JFR is **not a replacement for a message queue or transaction mechanism**.

### 7.3. Do not manually compute every duration from another clock

`event.getEndTime().toEpochMilli() - event.getStartTime().toEpochMilli()` can lose sub-millisecond parts; a result of 0 does not mean the event had no duration. To read duration, use **`event.getDuration()`**, which is the purpose-built API.

If local time display is needed, convert `Instant` to `ZonedDateTime` with an explicit `ZoneId`. Avoid concatenating timezone-less time strings and comparing them lexicographically.

## 8. Thread Metadata: Common Mistakes

### 8.1. `getThread()` and `getThread("fieldName")` are two different APIs

`RecordedEvent` extends `RecordedObject`, so it also has an accessor for **a specific field**:

~~~java
RecordedThread eventThread = event.getThread();

if (event.hasField("someThreadField")) {
    RecordedThread related =
            event.getThread("someThreadField");
}
~~~

This is an **illustrative snippet**, where `someThreadField` is just an **example name**, not a common field present on all JFR events. `event.getThread()` returns **the event/commit thread** metadata; `event.getThread(String)` queries **a Thread-typed field** in the event type's schema and can throw `IllegalArgumentException` if the field does not exist or has the wrong type.

**Right approach:** only call `getThread("fieldName")` when you already know the event type's schema (e.g., from `event.getFields()`, `getEventType()`, or the corresponding JDK documentation). `hasField(...)` only confirms the name exists; it **does not guarantee the field type is Thread**.

### 8.2. JFR ID differs from Java thread ID and OS thread ID

~~~java
RecordedThread thread = event.getThread();

if (thread != null) {
    long jfrId = thread.getId();
    long javaId = thread.getJavaThreadId();
    long osId = thread.getOSThreadId();

    String javaName = thread.getJavaName();
    String osName = thread.getOSName();
}
~~~

This is an **illustrative snippet inside a method**. Do not treat the three IDs as identical, do not use the thread name as a unique key, and do not assume a missing OS ID means the JVM is broken. For events that do not record a thread, `getThread()` may be null, so you must check.

**Virtual threads:** starting in **Java 21**, `RecordedThread.isVirtual()` indicates whether it is a virtual thread. A virtual thread does not correspond to a dedicated OS thread; do not assume `getOSThreadId()` follows a 1:1 model. If compiling with `--release 17`, do not call `isVirtual()` because that method does not exist in the Java 17 API.

### 8.3. Thread names can change and are not durable IDs

The Java thread name is helpful for debugging, but it can repeat or be changed by the application. When grouping events by thread, use thread identifiers within the **scope of a single recording/JVM**, together with the event type and appropriate timestamps. Do not use `getJavaName()` as a global ID across multiple hosts or JVM sessions.

### 8.4. Stack traces are not guaranteed to be present

`event.getStackTrace()` can be null because some events do not collect stack traces or configuration has them disabled. If call stacks are needed, enable/configure stack traces for supported events and handle the absent case. **Do not** infer thread name or duration from a self-rendered stack trace string.

## 9. Comparison Table: Reading Methods by Analysis Goal

| Analysis question | Primary API | Caution |
| --- | --- | --- |
| When did the event start? | `getStartTime()` | Returns `Instant`; timezone must be explicit when displayed |
| When did the event end? | `getEndTime()` | Instant events have end equal to start |
| How long did the event run? | `getDuration()` | Not consumer callback time; avoid losing nanos via `toMillis` |
| What type is the event? | `getEventType().getName()` | Must know event type before querying custom fields |
| Which thread committed the event? | `getThread()` | May be null; distinct from consumer's `Thread.currentThread()` |
| What is the Java thread name? | `RecordedThread.getJavaName()` | May be null/duplicate/renamed |
| Java thread ID? | `getJavaThreadId()` | `-1` if not a Java thread |
| OS thread ID? | `getOSThreadId()` | `-1` if non-existent/unavailable |
| JFR thread ID? | `getId()` | Not identical to Java/OS IDs; scoped to JVM |
| Is it a virtual thread? | `isVirtual()` (Java 21+) | Not in the Java 17 API |
| Is there a call stack? | `getStackTrace()` | May be null; depends on event/configuration |
| When did the callback receive the event? | `Instant.now()` inside callback | That is consumer time, not event time |

## 10. Common Practice Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `getDuration()` as callback processing time | Misjudges monitoring latency | Measure callback time separately if needed, distinct from event duration |
| Printing `Instant.now()` and calling it event start | Mixes event time and receive time | Use `getStartTime()` |
| Checking `getDuration().toMillis() == 0` and concluding zero duration | Loses sub-millisecond part | Keep `Duration`/use nanos when appropriate |
| Calling `event.getThread().getJavaName()` without null check | Possible `NullPointerException` | Check `getThread() != null` |
| Using `Thread.currentThread().getName()` in `onEvent` as producer | That is the thread running the callback | Use `event.getThread()` |
| Treating `getId()`, `getJavaThreadId()`, and `getOSThreadId()` as the same number | Wrong correlation | Store each ID's exact name and meaning |
| Using `getJavaName()` as a unique key | Names duplicate/change | Prefer IDs scoped to recording/JVM |
| Calling `RecordedThread.isVirtual()` in `--release 17` code | Fails to compile | Call only on Java 21+ or design compatible code |
| Calling `getThread("someField")` for all event types | Field may be missing or wrong type | Check event schema and field descriptor |
| Assuming callbacks always receive all committed events immediately | Wrong due to batch/flush/threshold | Choose proper config, track lifecycle and errors |
| Testing timestamps against a fixed epoch number | Unstable across runs | Test presence, ordering, and qualitative conditions |
| Reading an entire huge JFR file with `readAllEvents` | Consumes significant RAM | Use sequential reading or streaming APIs |
| Calling `getStackTrace()` and dereferencing immediately | Possible NPE | Check for null and event configuration |

## 11. Checklist for Properly Handling a `RecordedEvent`

- [ ] Identify **event type** with `getEventType().getName()` before accessing custom fields.
- [ ] Use `getStartTime()/getEndTime()` for timestamps, `getDuration()` for length.
- [ ] Represent time using `Instant`/`Duration`; do not assume milliseconds is the native unit.
- [ ] Use an explicit timezone when presenting on UI or reports.
- [ ] Do not confuse callback receipt time with event start/end.
- [ ] Retrieve `RecordedThread` with `getThread()` and **handle null**.
- [ ] Distinguish thread name, Java thread ID, JFR thread ID, and OS thread ID.
- [ ] Do not confuse the producer thread with `Thread.currentThread()` inside the callback.
- [ ] Do not use Java 21+ APIs in code that must compile with `--release 17`.
- [ ] Do not assume custom fields exist on every event type.
- [ ] Do not hardcode event counts, timestamps, or durations in JFR tests.
- [ ] For large datasets, prefer sequential reading/streaming and retain only needed metadata.
- [ ] Configure appropriate file permissions, recording paths, JFR resources, and cleanup.

## 12. Practice Exercises

1. Run `JfrEventFieldsDemo`. Change `Thread.sleep(80)` to `Thread.sleep(150)` and compare the actual duration via `getDuration().toMillis()`. Why should you not assert exactly `150`?
2. Rename the worker to `"billing-jfr-worker"` and verify `getThread().getJavaName()`. Compare it with `Thread.currentThread().getName()` when reading the file.
3. Add an instant event via `new TimedTask().commit()` (populate `operation` first), filter for that event, and verify `getStartTime().equals(getEndTime())` and `Duration.ZERO`.
4. Print `start.atZone(ZoneId.of("UTC"))` and `start.atZone(ZoneId.of("Asia/Ho_Chi_Minh"))`; why do the displayed outputs differ even though they represent the same `Instant`?
5. Print `getJavaThreadId()`, `getId()`, and `getOSThreadId()` for the same recorded event. Should you assume the three numbers are equal across JDKs/platforms?
6. Write `RecordingStream.onEvent("jdk.ThreadSleep", e -> ...)` printing start, duration, and thread name when an event arrives; configure a stopping mechanism to avoid blocking indefinitely. Explain why event counts can vary.
7. Write guards handling `event.getThread() == null` and `thread.getJavaName() == null` with a clear display rule.
8. Use `hasField("someThreadField")` and inspect `getFields()` to check whether the field is of Thread type before calling `getThread("someThreadField")`.
9. Run on JDK 21+ and try `RecordedThread.isVirtual()` with a virtual thread. Then try `javac --release 17` to observe the API difference.
10. From a large JFR file, write a loop with `RecordingFile.hasMoreEvents()` and `readEvent()`, storing only time and thread for the event types of interest.

## 13. Official References

- [Oracle Java SE 25 – RecordedEvent](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): `getStartTime`, `getEndTime`, `getDuration`, `getThread`, `getEventType`, and semantics.
- [Oracle Java SE 17 – RecordedEvent](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): confirms APIs usable in `--release 17` programs.
- [Oracle Java SE 17 – RecordedThread](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedThread.html): IDs, Java/OS names, nulls, and field meanings.
- [Oracle Java SE 25 – RecordedThread](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedThread.html): `isVirtual()` and updated behavior since Java 21+.
- [Oracle Java SE 25 – RecordingStream](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): handling live events.
- [Oracle Java SE 25 – RecordingFile](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading events from recordings.
- [OpenJDK JEP 349 – JFR Event Streaming](https://openjdk.org/jeps/349): JFR streaming introduced in Java 14.

**Remember:** `RecordedEvent.getStartTime()` and `getEndTime()` provide `Instant` timestamps; `getDuration()` provides the `Duration` of **the event**, not the callback. `getThread()` provides the **RecordedThread of the event-committing thread** if recorded, distinct from the thread executing the consumer callback. Read values using strongly typed APIs, handle missing metadata, and ensure your code only calls methods present in your target JDK version.