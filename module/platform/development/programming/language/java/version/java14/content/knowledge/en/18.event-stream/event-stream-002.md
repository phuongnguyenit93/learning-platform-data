# Reading a Path-Specified JFR Repository with EventStream

## 1. Introduction and Objectives

`jdk.jfr.consumer.EventStream` allows Java to read events recorded by **JDK Flight Recorder (JFR)**. When you already know where a **disk repository** is located, you use the overload:

```java
EventStream.openRepository(Path directory)
```

This call **opens an event stream from a repository directory on disk**—it is not a call to enable JFR in a JVM, create a new recording, or open an already exported `.jfr` file. This lesson falls under the **EventStream** topic, focusing on using the exact path correctly and handling practical issues when JFR data is written asynchronously by a producer.

By the end of this lesson, you will:

- Distinguish between a disk repository, chunk files, and a `.jfr` recording file.
- Know when to choose `EventStream.openRepository(Path)`, `openRepository()`, `openFile(Path)`, or `RecordingStream`.
- Use `java.nio.file.Path`, register `onEvent`, call `startAsync`, bound the reading duration, and automatically `close`.
- Understand why a stream may receive zero events without any programming error.
- Adjust the start timestamp using `setStartTime` to read retained events.
- Write and test a standalone Java program that accepts a repository path from the command line.
- Apply safety practices for read permissions, resources, event payloads, and threads.

**Currency:** The JFR Event Streaming API was introduced in Java 14 (JEP 349), is an official API, and remains present in modern Java. All hands-on programs in this lesson use **JDK 17 or newer**, require no preview flags, and use no legacy methods.

## 2. A Disk Repository Is Not a .jfr File

JFR can write events to disk as **chunks**, managed inside a **disk repository**. The source JVM writes and flushes those chunks; another program or component with filesystem permissions can read information from the repository via `EventStream`.

```text
Source JVM
  |
  | JFR recording: events enabled and emitted
  v
Disk repository (JFR chunks)
  |
  | EventStream.openRepository(Path)
  v
Stream of RecordedEvents
  |
  | onEvent(...) / onFlush(...) / onError(...)
  v
Analysis, statistics, or diagnostics application
```

Keep in mind:

- A **repository** is a managed JFR data directory that can change while the source JVM is running.
- A **chunk** is a segment of recording data. Chunks can be completed, removed, or expired depending on JFR retention policies.
- A **`.jfr` file** is a recording saved/dumped to a file. That is a different source type: do not pass a `.jfr` file into an API that expects a repository directory.
- **Callback timing** does not necessarily match the time an event was recorded; JFR uses buffering and flushing.

For example, `Path.of("/srv/jfr/recording.jfr")` describes a **file**; whereas `Path.of("/srv/jfr/active-repository")` is expected to be a **directory**. A path name alone does not prove the actual source type: you must verify the filesystem and JFR configuration.

## 3. Comparing JFR Event-Reading APIs

| API | Data Source | Usage |
| --- | --- | --- |
| `EventStream.openRepository()` | Repository of the **current JVM** | No Path passed |
| `EventStream.openRepository(Path)` | **Specified disk repository** | Pass the Path of the repository directory |
| `EventStream.openFile(Path)` | **A `.jfr` recording file** | Pass the Path of the file |
| `RecordingFile` | `.jfr` recording file | Offline file-based analysis |
| `RecordingStream` | Recording/stream of the **current JVM** | Has `enable` APIs to configure recorded events |
| `Recording` | A JFR recording session | Controls recording, stopping, and dumping |

**Important distinction:** `EventStream` is an **event-receiving interface** and **does not have an `enable(...)` method**. If the source JVM has not enabled `jdk.CPULoad`, writing a callback to read `jdk.CPULoad` will not cause the event to be generated. Enabling and emitting events is the responsibility of the **producer JVM** via recording configuration or appropriate APIs.

`EventStream.openRepository(Path)` also **does not** automatically connect to a JVM by PID, establish a JMX connection, or download files from another machine. It reads JFR chunks through a path accessible to the **consumer process**.

## 4. Initializing EventStream with the Right Path

Imports:

```java
import java.io.IOException;
import java.nio.file.Path;
import jdk.jfr.consumer.EventStream;
```

Example inside a method (not yet a standalone program):

```java
Path repository = Path.of("/absolute/path/to/jfr-repository");

try (EventStream stream =
        EventStream.openRepository(repository)) {

    stream.onEvent(event -> {
        System.out.println(event.getEventType().getName());
    });

    stream.start();
} catch (IOException error) {
    System.err.println("Cannot read JFR repository: "
            + error.getMessage());
}
```

`start()` uses the **calling thread** to process callbacks. If the repository is still being written to, this call can block until the stream ends or is closed. So that the application can continue doing other work, `startAsync()` is typically used along with a bounded observation window.

The official Javadoc specifies for `EventStream.openRepository(Path directory)`:

- Accepts a `Path` pointing to a **disk repository**, non-`null`.
- Produces a non-`null` `EventStream` upon success.
- May throw `IOException` if the stream cannot be opened or the repository cannot be read.
- **Should only open trusted repositories**, because JFR data is not guaranteed harmless content from arbitrary sources.
- **Starts by default with the next event flushed by JFR**, rather than replaying all older events by default.

`Path.of(...)` merely represents a path; it does not create a directory or recording, does not verify permissions, and does not assert that chunk data is valid.

## 5. How to Identify the Actual Repository Directory

On the source JVM, the JDK provides diagnostic commands to configure a recording, for example:

```bash
jcmd <PID> JFR.configure repositorypath=/srv/jfr/repository-base
jcmd <PID> JFR.start settings=default disk=true
```

Replace `<PID>` with the real PID and choose a writable path. These are **illustrative commands when operating the source JVM**: changing settings may be restricted if JFR is already initialized. In a real production deployment, prepare configuration early and verify recording status.

Alternatively, you can launch the JVM with JVM options:

```bash
java -XX:FlightRecorderOptions=repository=/srv/jfr/repository-base -XX:StartFlightRecording=settings=default,disk=true -cp app MyApplication
```

These two approaches are alternatives; they do not need to be run simultaneously.

**Especially important:** The `repositorypath` configuration parameter may specify a **base location**, while JFR may create a **per-process repository directory** inside it. The path passed to `EventStream.openRepository(Path)` must be the **directory containing the actual JFR chunks to read**, not just any parent folder whose name mentions JFR.

If the producer is in another JVM or on another machine, exposing the chunks to the consumer over the filesystem must be configured separately with restricted permissions. `openRepository(Path)` is not a networked JVM access API.

## 6. Why Doesn't the Stream Read the Full History by Default?

According to both Java 17 and modern Java Javadoc, a repository stream **starts by default with the next event flushed by Flight Recorder**. Therefore, opening a directory that already contains many chunks does not mean automatically replaying every event in those chunks.

When you want to start from an earlier timestamp, call **before starting**:

```java
stream.setStartTime(
        java.time.Instant.now().minusSeconds(60));

stream.onEvent(event -> {
    // Process retained events from the chosen timestamp onward.
});

stream.startAsync();
```

This snippet assumes `stream` has already been initialized in an enclosing scope.

Understand the limits:

1. `setStartTime` only changes the **reading start timestamp**; it does not create new events.
2. Chunks already deleted by the producer/JFR cannot be recovered by setting `Instant.EPOCH`.
3. If the producer did not enable an event type or has not flushed data yet, callbacks may receive nothing.
4. Setting a very distant timestamp like `Instant.EPOCH` on a large repository can cause heavy I/O and CPU usage; bound the window according to actual needs.
5. `setEndTime(Instant)` must also be called before `start`; it bounds the end time of the event stream, but does not replace timeouts, cleanup, or I/O error handling.

## 7. Operational Methods to Remember

| Method | Behavior | Notes |
| --- | --- | --- |
| `onEvent(Consumer)` | Callback for every delivered event | May receive a very large volume of events |
| `onEvent(String, Consumer)` | Callback for an exact event name | Requires knowing the JFR event name |
| `onFlush(Runnable)` | Callback when a batch completes | Suitable for aggregating data |
| `onError(Consumer<Throwable>)` | Receives processing errors | Does not throw onto the main thread by default |
| `onClose(Runnable)` | Notification that the stream closed | Used for cleanup/status |
| `start()` | Processes on the current thread | May block |
| `startAsync()` | Processes on a separate thread | Main thread continues |
| `awaitTermination(Duration)` | Waits for stream completion/close or timeout | Timeout does not automatically `close` |
| `setStartTime(Instant)` | Sets the reading start timestamp | Before `start` |
| `setEndTime(Instant)` | Sets the end timestamp | Before `start` |
| `setOrdered(boolean)` | Controls chronological event sorting | Does not guarantee strict global order |
| `setReuse(boolean)` | Controls `RecordedEvent` reuse | Avoid retaining references outside callbacks when reuse is enabled |
| `close()` | Closes the stream and releases resources | Does not guarantee all callbacks have finished |

**Safe sequence:** open source → set timestamps → register callbacks and error handler → start → observe/wait → close. With `startAsync`, do not close immediately on the very next statement if the goal is to receive events.

## 8. Runnable Java 17+ Program: RepositoryEventStreamDemo.java

This example requires **one path** from the command line. It reads every event delivered by the stream, counts them, and records the name of the first event, without depending on any specific event type guaranteed to exist in the repository.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

import jdk.jfr.consumer.EventStream;

public final class RepositoryEventStreamDemo {
    private RepositoryEventStreamDemo() {
    }

    public static void main(String[] args)
            throws IOException, InterruptedException {

        if (args.length != 1) {
            System.err.println(
                    "Usage: java RepositoryEventStreamDemo "
                    + "<jfr-repository-directory>");
            return;
        }

        Path directory = Path.of(args[0])
                .toAbsolutePath().normalize();

        if (!Files.isDirectory(directory)) {
            throw new IllegalArgumentException(
                    "Not a repository directory: " + directory);
        }
        if (!Files.isReadable(directory)) {
            throw new IllegalArgumentException(
                    "Repository is not readable: " + directory);
        }

        AtomicLong count = new AtomicLong();
        AtomicReference<String> firstType =
                new AtomicReference<>();
        AtomicReference<Throwable> failure =
                new AtomicReference<>();

        try (EventStream stream =
                EventStream.openRepository(directory)) {

            stream.setStartTime(Instant.now().minusSeconds(60));

            stream.onEvent(event -> {
                count.incrementAndGet();
                firstType.compareAndSet(null,
                        event.getEventType().getName());
            });

            stream.onError(error -> {
                failure.compareAndSet(null, error);
            });

            stream.startAsync();

            // Observe for a bounded period, not a delivery guarantee.
            Thread.sleep(5_000);
        }

        Throwable error = failure.get();
        if (error != null) {
            throw new IllegalStateException(
                    "JFR streaming failed", error);
        }

        System.out.println("repositoryOpened=true");
        System.out.println("eventsObserved=" + count.get());
        System.out.println("firstEventType="
                + (firstType.get() == null
                        ? "none"
                        : firstType.get()));
    }
}
```

### Compiling and Running

Use **JDK 17+**:

```bash
javac --release 17 RepositoryEventStreamDemo.java
java RepositoryEventStreamDemo "/absolute/path/to/jfr-repository"
```

The path in the command is an **illustrative value** and must be replaced with a real, trusted repository on the system. On Windows, you can use a real path such as `"C:\jfr\active-repository"`. Do not pass a `capture.jfr` file as this argument.

### Which Stdout Is Reliable?

When the directory opens successfully, no exception is recorded by the handler, and **no events are delivered**, one valid output is:

```text
repositoryOpened=true
eventsObserved=0
firstEventType=none
```

This is **one example case, not fixed stdout across every run**. When events are present, the last two lines depend on the repository. For instance, you might see `eventsObserved=12` and `firstEventType=jdk.CPULoad`; both the number `12` and the event name are purely illustrative.

If the directory is wrong or unreadable, the example throws the corresponding exception; it does not print a fake success report. If five seconds pass with no events yet, `eventsObserved=0` is an honest observation result and is not sufficient to conclude the API itself is broken.

### Program Breakdown

1. `args.length` requires the caller to pass exactly **one Path**. In a real service, restrict allowed sources; do not accept arbitrary user-supplied paths.
2. `toAbsolutePath().normalize()` normalizes the path representation syntactically. **Do not** treat it as a safeguard against unauthorized access, symbolic link checks, or repository trustworthiness verification.
3. `Files.isDirectory` and `Files.isReadable` verify preliminary conditions; they **do not** prove the directory contains valid chunks and do not rule out permission changes after the check.
4. `EventStream.openRepository(directory)` reads the specified disk repository. It does not use the consumer's own repository unless the Path actually points there.
5. `setStartTime(Instant.now().minusSeconds(60))` looks for recent **retained** events; removing this line reverts to the default starting at the next flushed event.
6. `onEvent` increments `AtomicLong` and stores the first event name in `AtomicReference`, because callbacks run on another thread when using `startAsync`.
7. `onError` records a reported processing error. The main thread checks that value after the observation window ends.
8. `startAsync` is non-blocking; `Thread.sleep(5_000)` keeps the stream alive for five seconds. This is a **demo time limit**, not a guarantee that JFR will flush and deliver every event within that window.
9. `try-with-resources` calls `close()` even on exceptions. Javadoc explicitly states that closing does not guarantee all callbacks have finished before the close method returns, so the count is only a **snapshot of received values**, not the total events that ever existed.
10. Because event sources, timing, and retention vary across environments, the program has no strictly fixed count in stdout. What is verified is that **the data path and handling are implemented with the correct API**.

## 9. Filtering Events by Name

When you only want to observe one type such as `jdk.CPULoad`, replace the catch-all callback with:

```java
stream.onEvent("jdk.CPULoad", event -> {
    if (event.hasField("machineTotal")) {
        System.out.println(event.getFloat("machineTotal"));
    }
});
```

This is an **illustrative code snippet within a scope that has a `stream` variable**, not a standalone program. `jdk.CPULoad` must be **enabled and recorded by the producer JVM**; the consumer has no `enable`. If no callbacks arrive during a short window, check the event type, recording configuration, start timestamp, and flush status before concluding the directory is broken.

For custom events, the name in `onEvent("my.company.EventName", ...)` must match `@Name(...)` or metadata emitted by the producer. `event.getEventType().getName()` and `event.hasField(...)` help inspect whether a field actually exists before calling typed getters.

## 10. Batches, Ordering, and Reuse Policy

The `EventStream` Javadoc states that events are delivered in **batches**. Events within the same batch are sorted by end time when ordering is enabled; do not infer that **all consecutive batches** have strict absolute order like a linear log file.

If order is not important, `setOrdered(false)` can skip sorting. `onFlush(Runnable)` helps finalize statistics when a batch finishes processing, but does not change which event types the producer records.

**`RecordedEvent` instances may be reused.** If a callback needs to retain results long-term, **copy the needed values** (type name, timestamp, checked fields) into an application object rather than keeping the `RecordedEvent` reference after the callback finishes. You can call `setReuse(false)` when you genuinely need distinct objects, though that incurs allocation overhead.

Fast callbacks help the stream keep up. Do not load unbounded data into RAM or call slow network services inside every callback if the application has high event throughput.

## 11. Security and Resource Considerations

- **Trusted repositories:** open only from verified sources; do not accept a path from an arbitrary user and have a privileged service read its contents.
- **Sensitive data:** JFR events can contain paths, network addresses, method names, or custom payloads. Do not log entire `RecordedEvent`s without a privacy policy.
- **Filesystem permissions:** the producer needs write access and the consumer needs read access; permissions and chunk locations may change while the stream is running.
- **Resource bounds:** for long-running streams, avoid keeping every event in a list; prefer counters, per-type statistics, or bounded queues with appropriate drop/pause policies.
- **Lifecycle:** `close()` must be called when stopping; with async streams, ensure a termination condition rather than relying on the program running forever.
- **Do not use as a guaranteed-delivery business event bus:** JFR is meant for observation and diagnostics and has recording/flush/retention constraints; do not assume it replaces a messaging system with strict delivery contracts.

## 12. Common Mistakes

| Mistake | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| Passing `capture.jfr` to `openRepository` | Path points to a file, not a repository directory | Use `openFile(Path)` |
| Passing parent directory `repository-base` | JFR may create the actual repository in a subdirectory | Verify the path containing chunks |
| Forgetting to start after registering `onEvent` | Callbacks are never processed | Call `start` or `startAsync` |
| Calling `stream.enable(...)` | `EventStream` has no `enable` API | Enable events on the producer JVM |
| Closing immediately after `startAsync` | Not enough time to receive events | Wait for a bounded time or proper signal |
| Expecting full history by default | Stream starts from the next flushed event | Call `setStartTime` before start |
| Receiving no events and assuming a bug | May have no source, not flushed yet, or filtered out | Check producer/settings/retention |
| Using `start()` on main when main must continue | `start` can block the thread | Use async and manage lifecycle |
| Testing only for a hardcoded stdout event count | Event count depends on timing and environment | Test behavior and handle the 0 case |
| Not handling `IOException` | Repository may fail to open or read | Report I/O error explicitly; do not fake success |
| Retaining all `RecordedEvent`s unboundedly | Uncontrolled memory growth | Aggregate or use bounded queues |
| Retaining references under default reuse | Event object contents may change after callback | Copy fields or call `setReuse(false)` |

## 13. Operational Checklist

1. Verify the **producer JVM** has a disk-based recording and the target event types are enabled.
2. Identify the **actual repository directory** containing JFR chunks, rather than guessing from folder names.
3. Open only **trusted** and readable sources.
4. Choose `EventStream.openRepository(Path)` instead of `openRepository()` when targeting a **specific path**.
5. Set `setStartTime` if you need to read previously retained events.
6. Register `onEvent`/`onError` before starting.
7. Choose `startAsync` if the main thread has other work; keep the stream alive long enough.
8. Record the **actual number of events received**, including 0, and distinguish 0 from `IOException`.
9. Do not rely on global ordering or instantaneous callbacks.
10. Always close the stream and bound collected resources.

## 14. Practice Exercises

**Exercise 1:** Using the complete program, pass a real disk repository, run it, and record the event count. Then try a `capture.jfr` file and a nonexistent directory; distinguish input errors from the zero-event case.

**Exercise 2:** Change to `onEvent("jdk.CPULoad", ...)`. Verify the producer enables this event type; explain why 10 seconds might yield 0 events and why you must not hardcode an expected count.

**Exercise 3:** Compare running with and without `setStartTime(Instant.now().minusSeconds(60))` on the same repository. Explain the difference when older events are still retained.

**Exercise 4:** Write a version that closes immediately after `startAsync()`; compare it with the version that keeps the stream alive for five seconds. Explain flush delay and thread scheduling risks.

**Exercise 5:** Replace the total counter with `ConcurrentHashMap<String, LongAdder>` to count per event type. Avoid storing all event objects in an unbounded collection.

**Exercise 6:** Set `setEndTime(...)` before `start`, with a wait timeout and cleanup. Explain why `awaitTermination(Duration)` timing out is **not a command to close the stream**.

**Passing criteria:** You can identify the exact repository path, use `openRepository(Path)` instead of the file-reading API, properly receive or explain zero-event outcomes, handle errors, and close the stream safely.

## Official References

- [Oracle Java SE 17 — EventStream API](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): `openRepository(Path)`, timestamps, callbacks, lifecycle.
- [Oracle Java SE 26 — EventStream API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): confirms API support and recommendation to read only trusted disk repositories.
- [Oracle Java SE 17 — jcmd](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html): configuring `JFR.configure repositorypath` and starting recordings.
- [Oracle Java SE 17 — java launcher](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): `FlightRecorderOptions` and `StartFlightRecording`.
- [OpenJDK JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349): API available since Java 14.
- [dev.java — Configuring JDK Flight Recorder](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/configure/): configuring repositories, events, and retention.

**Key takeaway:** `EventStream.openRepository(Path)` **reads a real disk repository at the specified path**; it does not open `.jfr` files, does not enable events at the source, and does not guarantee immediate event delivery. For reliable results, pick the right directory, configure the reading window, manage callbacks, and close the stream with the proper lifecycle.