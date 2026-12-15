# Default Starting Point Difference Between File and Repository in `EventStream` (Java 14+)

> **Goal:** understand why, under the same `jdk.jfr.consumer.EventStream` interface, `openFile(Path)` reads by default from the **first event in the file**, while `openRepository()` and `openRepository(Path)` start by default from the **next event flushed by Flight Recorder**. This lesson explains the impact when analyzing JFR files versus monitoring an active stream, how to explicitly set `setStartTime(Instant)`, the limits of repository history, a runnable Java example, and common mistakes. `EventStream` has been available since Java 14 and remains supported in modern JDKs; examples compile with JDK 17+.

## 1. One `EventStream` Interface, Two Types of Data Sources

Java Flight Recorder (JFR) records JVM activity events such as CPU load, garbage collection, thread activity, or custom events. The `EventStream` interface in module `jdk.jfr` provides a mechanism to read those events and deliver them to callbacks registered via `onEvent(...)`.

Two commonly used sources:

- **An existing `.jfr` recording file on disk:** `EventStream.openFile(Path file)`. Suitable for post-mortem analysis, reporting, or incident investigation from a collected file.
- **A JFR repository:** `EventStream.openRepository()` (the current JVM's repository) or `EventStream.openRepository(Path directory)` (a specific repository directory). Suitable for monitoring chunks/events currently being written and flushed by JFR.

Even though both return an `EventStream`, **the default starting point is not the same**. This is the API contract, not a Java bug or a result of the two sources having different event types.

```java
import jdk.jfr.consumer.EventStream;

EventStream fromFile = EventStream.openFile(file);
EventStream fromRepository = EventStream.openRepository();
```

These two lines are an **illustrative snippet**, assuming `file` is a `java.nio.file.Path` pointing to a valid JFR recording; in real code you must close streams with `try-with-resources`, register callbacks before starting, and handle `IOException`.

## 2. Exact Comparison Table of Default Starting Points

| Stream Factory API | Source | Default Starting Point per JavaDoc | Practical Meaning |
|---|---|---|---|
| `EventStream.openFile(Path file)` | A `.jfr` file | **First event in the file** | Reads the history saved in the file, starting from the beginning of the file's data range |
| `EventStream.openRepository()` | Repository of the **running JVM** | **Next event flushed by JFR** | By default monitors from the next flushed data, without automatically replaying the entire repository history |
| `EventStream.openRepository(Path directory)` | Repository directory on disk | **Next event flushed by JFR** | Same default behavior as the current JVM's repository; the source is determined by the path |

Oracle's `EventStream` JavaDoc states both English sentences explicitly:

- For files: “By default, the stream starts with the first event in the file.”
- For repositories: “By default, the stream starts with the next event flushed by Flight Recorder.”

**Do not equate “the first event in the file” with “the first event the JVM ever recorded.”** A `.jfr` file contains only the data within that recording/dump scope, which may cover a short duration, be bounded by size, or omit disabled event types.

**Also do not translate “next event flushed” as “every event with a timestamp from `Instant.now()` onward.”** An event may have been recorded/committed before opening the stream and only flushed into a chunk at the next flush cycle. The distinguishing point of the repository default is the **next JFR data flush boundary**, not a timestamp filter guaranteed to match the exact wall-clock instant `openRepository()` was called.

## 3. Visual Scenario: Files Replay, Repositories Monitor

Suppose a recording contains three timed events:

```text
Time:         t1            t2            t3            t4
               |             |             |             |
Committed:    A             B             C
.jfr file:    [ A --------- B ----------- C ]
Open file:                                        ^ openFile(file) then start()
Default result: processes starting from A if A is the first event in the file.
```

`openFile` reads from the beginning of an existing file **even if the open call happens after t3**. This is the right approach for investigating what happened before the analysis tool ran.

For a repository, the progression differs:

```text
Repository:    [old chunks ...]   [next flushed chunk]   [subsequent chunks ...]
Open stream:                        ^ initialize and start
Default:                             monitors from the next flushed event
```

`openRepository()` **does not** automatically seek back to the oldest chunk to replay the entire history. If you want to read past events still **retained** in the repository, you must set an explicit starting timestamp with `setStartTime(...)` **before `start()` or `startAsync()`**.

Both behaviors match their purpose:

- **Analyzing a closed recording from the start:** open the file and read from the beginning.
- **Monitoring a running JVM:** open the repository and receive upcoming flushed JFR data; if you also need to observe an interval prior to registration, consider setting a start time intentionally.

## 4. Why “Next Flushed” Is Not Necessarily “Just-Created Event”?

JFR writes data into buffers and chunks, then flushes/delivers data to the consumer. Thus, three moments must be distinguished:

1. **Event is emitted/committed** by the JVM or application.
2. **Event data is flushed** into a source that `EventStream` can read.
3. **`onEvent` callback receives** `RecordedEvent` after the stream processes flushed data.

They do not necessarily coincide. A callback can receive an event that was **committed earlier** yet included in newly flushed data. Therefore, when testing repository streams:

- Do not expect every event to have `getStartTime()` greater than the time `openRepository()` was called.
- Do not treat a delayed callback as proof that `setStartTime` or the repository default is broken.
- Do not use `Thread.sleep(100)` as a barrier asserting that all older events have completed.
- When time analysis is needed, read `RecordedEvent.getStartTime()` or `getEndTime()` according to event semantics and clarify the monitoring system's time window.

**The guarantee here is the API contract** on where reading begins, not a promise that callbacks arrive at the instant of commit or deliver a fixed number of events.

## 5. Reading a JFR File from the Beginning with `openFile`

Once you have a `Path file` to a recording:

```java
try (EventStream stream = EventStream.openFile(file)) {
    stream.onEvent("jdk.GarbageCollection", event -> {
        System.out.println(event.getStartTime());
    });
    stream.start();
}
```

This is a **snippet** inside a method that `throws IOException` or handles `IOException`, with `EventStream` and `Path` imported. Key characteristics:

- `openFile(file)` is a factory returning a stream from **a JFR file**, not a repository folder path.
- Without calling `setStartTime(...)`, JavaDoc specifies starting from the **first event in the file**.
- `onEvent("jdk.GarbageCollection", ...)` filters **which event types the callback receives**; it does not change where reading begins in the file.
- `start()` processes synchronously on the calling thread. For a finite file, processing finishes when the file's data ends or when the stream is closed.
- If there is no `jdk.GarbageCollection` in the file, the callback does not run; that **does not prove** the stream started in the wrong place.

**Important:** only events actually present in the file can be read. If an event was not recorded while the recording ran, `openFile` cannot recover it by adjusting timestamps or registering more callbacks.

### Need to Skip the Beginning of the File?

You can explicitly set a later start time using `setStartTime`:

```java
import java.time.Instant;
import jdk.jfr.consumer.EventStream;

Instant cutoff = Instant.parse("2026-01-01T00:00:00Z");
try (EventStream stream = EventStream.openFile(file)) {
    stream.setStartTime(cutoff); // MUST be before start().
    stream.onEvent(event -> {
        System.out.println(event.getEventType().getName());
    });
    stream.start();
}
```

This is a **snippet** assuming `file` is declared and the method handles I/O exceptions. The `cutoff` timestamp only takes effect if data in the file falls in that range; if no events exist at or after the cutoff, no callbacks fire. The ISO-8601 date is an illustrative example, not a “default timestamp of EventStream.”

## 6. Monitoring a Repository with the “Next Flushed Event” Default

A repository stream reads JFR chunks managed by a JVM or at a specific repository path. A pattern for monitoring the current JVM:

```java
import jdk.jfr.consumer.EventStream;

try (EventStream stream = EventStream.openRepository()) {
    stream.onEvent("jdk.CPULoad", event -> {
        System.out.println("CPU event at " + event.getEndTime());
    });
    stream.start(); // Monitors synchronously until closed/stopped.
}
```

This is a **snippet**: in a real monitoring application, you need a valid stop mechanism (`close()`) or run `startAsync()`. Do not call `start()` directly on a UI or HTTP request thread unless you want to block that execution thread.

By default, a repository stream receives data starting from the **next event flushed by JFR** after the stream becomes active, rather than automatically re-reading all events previously stored in the repository. That is the difference from files.

An `EventStream` created via `openRepository(Path directory)` has the same default, but reads from a specific **repository directory**:

```java
try (EventStream stream = EventStream.openRepository(repositoryDirectory)) {
    stream.onEvent(event -> {
        System.out.println(event.getEventType().getName());
    });
    stream.start();
}
```

`repositoryDirectory` is a `Path` to a **JFR repository**, not a `.jfr` file. Open only trusted repositories per the JavaDoc security warning. If you want to read a `.jfr` file, use `openFile` rather than passing a file to `openRepository(Path)`.

### A Repository Does Not Automatically Create a Recording for the Application

`EventStream.openRepository()` is a **reading** API, not an API to create recordings or auto-enable every event type. If no events are emitted or an event type is not enabled by JFR in an appropriate recording, registering callbacks will not make them appear.

When you want to start a recording and stream events in the same application code, `jdk.jfr.consumer.RecordingStream` can be more convenient because it manages its own recording alongside the event stream. However, that is a **different API**, and it does not alter the respective defaults of `EventStream.openFile` and `EventStream.openRepository`.

## 7. Explicitly Changing the Starting Point with `setStartTime(Instant)`

The `EventStream` contract provides:

```java
void setStartTime(java.time.Instant startTime)
```

Standard usage:

1. Open the right stream type: file or repository.
2. **Before calling `start()`/`startAsync()`**, call `setStartTime(instant)`.
3. Register appropriate `onEvent`/`onError`/`onClose` handlers.
4. Start the stream, receive events, and close/await termination with proper lifecycle management.

`setStartTime` **must be called before the stream starts**; calling it after `start()` or `startAsync()` has started throws `IllegalStateException` per JavaDoc. The argument must not be `null`.

### Wanting to Read Past Data Still Retained in the Repository

Example of explicitly requesting a trailing 5-minute window:

```java
import java.time.Duration;
import java.time.Instant;
import jdk.jfr.consumer.EventStream;

Instant since = Instant.now().minus(Duration.ofMinutes(5));
try (EventStream stream = EventStream.openRepository()) {
    stream.setStartTime(since);
    stream.onEvent("jdk.CPULoad", event -> {
        System.out.println(event.getEndTime());
    });
    stream.startAsync();
    // Keep the stream alive and close it when the app no longer needs monitoring.
}
```

The snippet above is a **snippet**, not an example guaranteeing immediate callbacks. `try-with-resources` closes the stream on block exit; in an application that monitors longer, manage the lifecycle instead of exiting the block immediately.

**Very important limitation:** choosing `since` in the past **does not guarantee** the repository still holds the full history. Old chunks may have been evicted due to retention policies, size limits, recording lifecycles, and JVM activity. `setStartTime(Instant.EPOCH)` is also **not** a command to “reload every event since the JVM started”; it only specifies a time range, while the actual data must **still exist and be accessible**.

### Combining with an End Time

`EventStream.setEndTime(Instant endTime)` lets you specify an ending timestamp **before starting the stream**. This method is useful when reading a file time window or bounding streaming duration. JavaDoc states that the stream is closed at the end time. Do not confuse the scheduled stream-close time with “a guarantee that all events within that range were delivered,” because JFR uses flushing and buffering.

## 8. Complete Java 17+ Program: Create a File, Read It Back, and Open a Repository

The file **`EventStreamStartDemo.java`** below creates a real recording with two custom events, saves it to a `.jfr` file, reads the file with `openFile` *without setStartTime*, and also opens a repository stream to demonstrate that initialization paths for both API sources are valid.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.EventStream;

public class EventStreamStartDemo {
    @Name("demo.Checkpoint")
    static class Checkpoint extends Event {
        String label;
        Checkpoint(String label) { this.label = label; }
    }

    static void emit(String label) {
        new Checkpoint(label).commit();
    }

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("start-demo-", ".jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.enable(Checkpoint.class).withoutThreshold();
                recording.start();
                emit("first");
                emit("second");
                recording.stop();
                recording.dump(file);
            }

            List<String> fileEvents = new ArrayList<>();
            try (EventStream fileStream = EventStream.openFile(file)) {
                fileStream.onEvent("demo.Checkpoint",
                    event -> fileEvents.add(event.getString("label")));
                fileStream.start();
            }
            System.out.println("fileEvents=" + fileEvents);
            System.out.println("fileCount=" + fileEvents.size());

            try (EventStream repositoryStream = EventStream.openRepository()) {
                repositoryStream.onEvent("demo.Checkpoint", event -> {});
                repositoryStream.startAsync();
                System.out.println("repositoryStarted=true");
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

Compile and run with **JDK 17+ having the `jdk.jfr` module and Flight Recorder support**:

```bash
javac -encoding UTF-8 EventStreamStartDemo.java
java EventStreamStartDemo
```

**Stdout verified on OpenJDK 24:**

```text
fileEvents=[first, second]
fileCount=2
repositoryStarted=true
```

**Accurately interpreting the scope of what the program proves:**

- `recording.enable(Checkpoint.class)` enables the `demo.Checkpoint` event defined by the sample class; then `emit("first")` and `emit("second")` commit two events to the recording.
- `recording.stop()` and `recording.dump(file)` produce a `.jfr` file with data. Then `openFile(file)` and `start()` read existing events and the callback appends labels to `fileEvents`.
- `fileEvents=[first, second]` proves the file-reading path from the start on the tested JVM; `fileCount=2` is the count of the demo's custom events, not the total count of other JFR events in the recording.
- `repositoryStarted=true` is printed only after `openRepository()` and `startAsync()` succeed. It **does not** claim that the repository returned a specific number of events. The repository callback is intentionally empty because live events and flush timing **do not guarantee a fixed count** within a very short window.
- The test intentionally does not assert that the repository “skipped first/second” based on callback count: the **next flushed event** rule is specified by JavaDoc; live event collection also depends on flushing, retention, and active recordings.
- `Files.deleteIfExists(file)` in `finally` cleans up the temporary file, and `try-with-resources` closes the JFR objects.

**Environment limits:** the runtime must have `jdk.jfr` and JFR enabled. A specialized JVM with Flight Recorder disabled or an environment lacking permission to write temporary files may fail to run the example even though the code is valid. In that case, check the JDK, JFR configuration, and file permissions; do not assume the API defaults changed.

## 9. Common Misconceptions

| Misconception | Correct Understanding and Fix |
|---|---|
| `openFile` starts from the moment the API is called | Wrong: by default it starts from the **first event in the saved file** |
| `openRepository` replays all old events automatically | Wrong: by default it starts from the **next flushed event** |
| “Next flushed” means event timestamps are always greater than `Instant.now()` | Inaccurate: events may be committed earlier and flushed later |
| `setStartTime(Instant.EPOCH)` retrieves the entire JVM history | Wrong: it only reads events still present within the repository's retained range |
| `onEvent` makes JFR enable that event type | Wrong: callbacks only listen; events must be enabled in a recording and actually emitted |
| `openRepository(Path)` accepts a `.jfr` file | Wrong: this method accepts a **repository directory**; for files use `openFile(Path)` |
| `setStartTime` can be called after `startAsync` | Wrong: `IllegalStateException`; configure before starting |
| Not seeing callbacks means the stream is broken | Could be because events were not emitted, not flushed yet, disabled, or outside the filter range |
| `start()` and `startAsync()` behave identically | No: `start()` processes on the current thread; `startAsync()` uses a separate thread |
| Closing the stream guarantees all handlers finished running | `close()` does not guarantee all registered actions finish before returning; design proper synchronization when needed |
| Reading arbitrary files or repositories has no risk | The JDK warns to **open only trusted files/repositories**; restrict inputs and access permissions |

### An Example of Choosing the Wrong API

You have an `incident.jfr` file dumped between 10:00 and 10:05 and want to investigate the cause at 10:02. Use `EventStream.openFile(Path.of("incident.jfr"))` to read the existing data; by default, the stream starts from the first event in the file. You can call `setStartTime(Instant.parse("..."))` if you want to narrow the investigation window.

If instead you call `openRepository()` on a JVM running at 11:00, you are reading **that JVM's repository**, monitoring from the next flushed event by default—not “reopening `incident.jfr`.” To inspect a past file, you must specify the file explicitly.

## 10. Implementation Checklist

1. **Identify the source:** a `.jfr` file or a repository being written by a JVM?
2. **Identify the goal:** replay file history from the beginning, receive future flushes, or read a custom time window?
3. **Choose the right factory:** `openFile(Path)` for files; `openRepository()`/`openRepository(Path)` for repositories.
4. **Remember the defaults:** files start at the first event in the file; repositories start at the next flushed event.
5. **Configure `setStartTime` before `start/startAsync`** when overriding the default; check UTC timestamps with `Instant`.
6. **Verify data availability:** does the file contain the right event type? Does the repository still retain data for the requested window?
7. **Register `onEvent` before starting**, handle the exact event type, and do not assume events occur periodically on any fixed test schedule.
8. **Separate commit/flush/callback timestamps** when debugging latency or inspecting ordering.
9. **Manage lifecycle:** use `try-with-resources`, `close()`, `awaitTermination` when needed, and clean up temporary files properly.
10. **Protect data sources:** open only trusted JFR files/repositories and avoid exposing sensitive information in recordings.
11. **Keep examples current:** use current Java 14+ APIs and JDK 17+ for testing; do not rely on preview flags or outdated technical docs.

## Official Documentation References

- Oracle Java SE 26 API, `EventStream` — the three factories and default behavior descriptions for files/repositories: https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html
- Oracle Java SE 17 API, `EventStream` — `setStartTime`, `start`, `startAsync`: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html
- Oracle Java SE 25 API, `EventStream` — streaming interface and callbacks: https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html
- Oracle Java SE 17 API, `Recording` — creating and dumping recordings to files: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Recording.html
- Oracle Java SE 17 API, `RecordedEvent` — event timestamps and values: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html
- Oracle Java SE 17 API, `RecordingStream` — another API to create a recording and stream simultaneously: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html