# Hands-On Practice: Observing Tasks with `RecordingStream` and Custom JFR Events

## 1. Practice Objectives and Context

A Java application may run many data-processing tasks. When monitoring a system, we want to know **which task**, **how many items it processed**, **whether it succeeded**, **how long it took**, and **whether we can review this data later when needed**—without relying entirely on scattered `System.out.println` statements throughout the code.

**Java Flight Recorder (JFR)** is an event-recording framework built into the JVM. The `jdk.jfr` library lets an application define its own events; `jdk.jfr.consumer.RecordingStream` lets you register callbacks to **receive events from the current JVM while the program is running**.

This lesson builds a standalone, runnable program following this pipeline:

```text
Java task
  |
  +-- Create TaskEvent extends jdk.jfr.Event
  +-- Set taskId / items / success
  +-- begin() -> perform work -> end()
  +-- shouldCommit() -> commit()
                          |
                          v
                    Flight Recorder
                          |
                   flushed in batches
                          |
                          v
                 RecordingStream
                   onEvent(name, e)
                          |
              read and copy fields
                          |
                          v
                    Observation
                          |
               verify with CountDownLatch
                          |
               +----------+-----------+
               |                      |
               v                      v
        console/metrics        RecordingStream.dump
                               (Java 17 or newer)
                                      |
                                 .jfr file
                                      |
                              RecordingFile
```

After this lesson, learners will be able to:

1. Define a **custom JFR event** using `extends Event` and metadata annotations.
2. Distinguish an **event producer** from a **`RecordingStream` consumer**.
3. Enable events with `enable(Class)` and filter with `onEvent(String, Consumer)`.
4. Start `startAsync()`, record events with `commit()`, and inspect results via `RecordedEvent`.
5. Use `begin()`, `end()`, and `shouldCommit()` to record durations and thresholds.
6. Test asynchronous streams using `CountDownLatch`, `AtomicReference`, timeouts, and assertions.
7. Manage `onError`, `setReuse`, repository limits, and the `close()` lifecycle.
8. On JDK 17+, write a `.jfr` file for inspection with `RecordingFile` or the `jfr` tool.
9. Recognize key pitfalls: disabled events, wrong filter names, heavy callbacks, JFR batch latency, sensitive data, and version misunderstandings.

### Versions Still Supported

| Component | Since version | Current note |
| --- | --- | --- |
| `jdk.jfr.Event` and custom events | Java 9 | Standard API, still supported |
| `RecordingStream` / JFR Event Streaming | **Java 14**, JEP 349 | Core mechanism of this lesson, still supported |
| `RecordingStream.startAsync`, `onEvent`, `enable` | Java 14 | Used in the baseline demo |
| `EventStream.onMetadata` | Java 16 | Supplementary API, not used in the Java 14 demo |
| `RecordingStream.dump(Path)` | **Java 17** | Used only in the advanced Java 17+ demo |
| `RecordingStream.stop()` | Java 20 | Do not use to simulate Java 14/17; watch for deadlocks when called inside callbacks |

**Special Note:** This lesson covers only Java/JFR APIs still applicable today. Earlier milestones are mentioned solely for compatibility context, without teaching experimental mechanisms or legacy commands. **Do not pass `--enable-preview`** to run `RecordingStream` or custom events.

## 2. How Does a JFR Event Differ from an Ordinary Log?

A regular log line is a string: readers or parsers must parse text to extract task name, time, and status. A **JFR event** contains:

- **Event type/name**: e.g., `lesson.TaskObserved`.
- **Event metadata**: labels, categories, field descriptions.
- **Typed fields**: `String taskId`, `long items`, `boolean success`.
- **Timing information**: start time, end time, and duration when recorded properly.
- **Additional setting-controlled info**: stack traces and thread context when enabled.

Consumers access values via typed methods like `getString("taskId")` and `getLong("items")`, avoiding string parsing.

**Do not treat JFR as a business message queue**: JFR is for observability and profiling, subject to `enabled`, `threshold`, batching, and retention settings. JFR events do not promise exactly-once delivery of every transaction to a consumer or durability like database records. Business operations still need transactions, queues, and durable storage when required.

### Where do producer and consumer run?

`new RecordingStream()` creates a recording stream **for the current JVM**. It does not automatically monitor another JVM on the host or over the network. For monitoring external JVMs, choose APIs/tools designed for remote connections, recording files, or disk repositories with proper permissions.

The **producer** constructs `TaskEvent` and calls `commit`. The **consumer** sees a `RecordedEvent` after JFR flushes data—they are not the same Java instance.

## 3. Defining a Custom Event Properly

Example class:

```java
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.StackTrace;

@Name("lesson.TaskObserved")
@Label("Task completed")
@Category({"Learning", "Tasks"})
@StackTrace(false)
class TaskEvent extends Event {
    @Label("Task ID")
    String taskId;

    @Label("Items processed")
    long items;

    @Label("Success")
    boolean success;
}
```

This is an **illustrative standalone class**; the complete demo file below uses a nested class with the same structure.

| Component | Role |
| --- | --- |
| `extends Event` | Registers a custom event type with JFR |
| `@Name` | Event identifier used with `onEvent(name,...)` |
| `@Label` | Human-readable label in JFR tools |
| `@Category` | Event categorization |
| `@StackTrace(false)` | Omits default stack trace capture when unneeded |
| `String taskId` | Task identifier populated by the producer |
| `long items` | Number of units processed |
| `boolean success` | Business outcome |

**`@Label` does not replace `@Name`.** If the type name is `lesson.TaskObserved`, callbacks filter by that exact name, not `"Task completed"`.

### Supported field types

JFR event fields support primitive types `boolean`, `char`, `byte`, `short`, `int`, `long`, `float`, `double` and certain reference types: `String`, `Thread`, `Class`. **Arrays, `List`, `Map`, enums, custom objects, and many other reference types do not automatically become valid JFR event fields**. Static and transient fields are not recorded as instance event fields.

If you need to observe processing a list of 10,000 records, typically record `long items = 10_000` rather than putting the object list in a JFR field. For business errors, record a **safe error code** rather than raw exceptions, request payloads, or secrets.

### Type names and class loaders

`RecordingStream.enable(TaskEvent.class)` enables the specific known event class. `enable("lesson.TaskObserved")` enables by name; if multiple class loaders define events with the same name, name-based operations affect multiple types. In code that defines its own events, prefer `enable(Class)` when the class is in scope.

## 4. Event Lifecycle: Begin, End, and Commit

In the producer:

```java
TaskEvent task = new TaskEvent();
task.taskId = "job-42";
task.begin();
try {
    long count = doWork();
    task.items = count;
    task.success = true;
} finally {
    task.end();
    if (task.shouldCommit()) {
        task.commit();
    }
}
```

This is a **snippet**, assuming `doWork()` and `TaskEvent` are defined; it illustrates the API sequence rather than a standalone class.

- `new TaskEvent()` merely allocates the object; **it has not emitted an event**.
- `begin()` records the task start timestamp.
- `end()` records the task end timestamp; must be called after `begin()` when explicitly measuring duration.
- `isEnabled()` tells whether any active recording has this event type enabled; useful to avoid expensive payload construction when disabled.
- `shouldCommit()` checks whether the event is enabled and meets the configured duration threshold.
- `commit()` writes the event and its fields to JFR, after which consumers can receive it.

An **instant event** can simply assign fields and call `commit()`. However, when observing task duration, `begin`/`end` record meaningful durations.

### Business failures and events

For tasks that may throw exceptions, use `try/catch/finally` to decide whether to emit an event with `success=false`. Avoid letting telemetry hide the original exception stack trace or swallow exceptions. The JFR `onError` callback is different: it handles errors **inside the stream/consumer**, not business task failures.

### Thresholds

```java
stream.enable(TaskEvent.class)
      .withThreshold(java.time.Duration.ofMillis(50));
```

This snippet asks JFR to record events meeting the duration threshold; brief tasks may not be committed or received. To test a very fast event, use:

```java
stream.enable(TaskEvent.class)
      .withoutThreshold()
      .withoutStackTrace();
```

Do not default to `withoutThreshold()` for all production workloads. It can generate excessive data when tasks run at high frequency.

## 5. Java 14-Compatible Baseline Example — Receiving Custom Events

Create **`BasicJfr14Demo.java`**:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.consumer.RecordingStream;

public class BasicJfr14Demo {
    @Name("lesson.BasicTask")
    static class BasicTask extends Event {
        String taskId;
        long count;
    }

    public static void main(String[] args) throws Exception {
        CountDownLatch seen = new CountDownLatch(1);
        AtomicReference<String> value = new AtomicReference<>();

        try (RecordingStream stream = new RecordingStream()) {
            stream.enable(BasicTask.class).withoutThreshold();
            stream.onEvent("lesson.BasicTask", e -> {
                value.set(e.getString("taskId")
                        + ":" + e.getLong("count"));
                seen.countDown();
            });

            stream.startAsync();

            BasicTask event = new BasicTask();
            event.taskId = "t-1";
            event.count = 3;
            event.commit();

            if (!seen.await(20, TimeUnit.SECONDS)) {
                throw new AssertionError("JFR event timeout");
            }
            if (!"t-1:3".equals(value.get())) {
                throw new AssertionError(
                        "Wrong event: " + value.get());
            }
            System.out.println("seen=" + value.get());
        }
    }
}
```

Compile and run with a JDK that includes JFR:

```bash
javac --release 14 -encoding UTF-8 BasicJfr14Demo.java
java --add-modules jdk.jfr BasicJfr14Demo
```

**Verified stdout on Windows JDK 24 targeting Java 14:**

```text
seen=t-1:3
```

### Why does it work?

1. `BasicTask extends Event` declares a new event type.
2. `@Name("lesson.BasicTask")` names the event type.
3. `enable(BasicTask.class)` enables it.
4. `onEvent("lesson.BasicTask", ...)` registers a callback matching that exact name.
5. `startAsync()` starts the stream on a background thread.
6. The producer sets `taskId`/`count` and calls `commit()`.
7. The consumer reads `getString("taskId")` and `getLong("count")`.
8. `CountDownLatch` signals callback arrival instead of guessing with `sleep`.
9. The assertion checks `"t-1:3"` to verify payload contents.
10. `try-with-resources` always closes the stream after the test.

**This is a complete program requiring no external files or preview APIs.** For compatibility testing, `--release 14` is the compilation flag; the program still executes on an installed JDK providing module `jdk.jfr`.

### Why can a timeout occur?

Callbacks are invoked **asynchronously in batches**, with no guarantee of executing the instant `commit()` returns. If settings filter the event, the stream wasn't started, or JFR is unavailable, it will not arrive. A 20-second timeout in this test is a **test bound**, not a production SLA guaranteeing every event arrives within 20 seconds.

## 6. Comprehensive Java 17+ Example: `TaskEvent`, Snapshot, Assertions, and `.jfr` File

This is the main hands-on exercise. It executes the full chain: define a custom event, emit an event from a task, receive typed values in a callback, capture an immutable snapshot, verify a `.jfr` file contains the event, and close resources safely.

**Why target Java 17?** The program calls `RecordingStream.dump(Path)`, an API **available since Java 17**. Do not use `--release 14` for this entire program. The earlier `RecordingStream`, `Event`, and callback pieces still work from Java 14.

Create **`TaskJfrObserverDemo.java`**:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.StackTrace;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;
import jdk.jfr.consumer.RecordingStream;

public class TaskJfrObserverDemo {
    static final String EVENT_NAME = "lesson.TaskObserved";

    @Name(EVENT_NAME)
    @Label("Task completed")
    @Category({"Learning", "Tasks"})
    @StackTrace(false)
    static class TaskEvent extends Event {
        @Label("Task ID")
        String taskId;

        @Label("Items processed")
        long items;

        @Label("Success")
        boolean success;
    }

    static final class Observation {
        final String type;
        final String taskId;
        final long items;
        final boolean success;
        final boolean durationNonNegative;

        Observation(String type, String taskId, long items,
                    boolean success, boolean durationNonNegative) {
            this.type = type;
            this.taskId = taskId;
            this.items = items;
            this.success = success;
            this.durationNonNegative = durationNonNegative;
        }
    }

    public static void main(String[] args) throws Exception {
        CountDownLatch received = new CountDownLatch(1);
        AtomicReference<Observation> result =
                new AtomicReference<>();
        AtomicReference<Throwable> callbackError =
                new AtomicReference<>();

        try (RecordingStream stream = new RecordingStream()) {
            stream.enable(TaskEvent.class)
                    .withoutThreshold()
                    .withoutStackTrace();

            stream.setReuse(true);
            stream.setMaxAge(Duration.ofMinutes(1));
            stream.setMaxSize(8 * 1024 * 1024);

            stream.onError(error -> {
                callbackError.compareAndSet(null, error);
                received.countDown();
            });

            stream.onEvent(EVENT_NAME, event -> {
                try {
                    result.set(new Observation(
                            event.getEventType().getName(),
                            event.getString("taskId"),
                            event.getLong("items"),
                            event.getBoolean("success"),
                            !event.getDuration().isNegative()));
                } catch (Throwable error) {
                    callbackError.compareAndSet(null, error);
                } finally {
                    received.countDown();
                }
            });

            stream.startAsync();

            TaskEvent task = new TaskEvent();
            task.taskId = "job-42";
            task.begin();
            try {
                long processed = 0;
                for (int i = 0; i < 7; i++) {
                    processed++;
                }
                task.items = processed;
                task.success = true;
            } finally {
                task.end();
                if (task.shouldCommit()) {
                    task.commit();
                }
            }

            if (!received.await(20, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "JFR event delivery timed out");
            }
            if (callbackError.get() != null) {
                throw new IllegalStateException(
                        "JFR callback failed", callbackError.get());
            }

            Observation observation = result.get();
            if (observation == null ||
                    !EVENT_NAME.equals(observation.type) ||
                    !"job-42".equals(observation.taskId) ||
                    observation.items != 7 ||
                    !observation.success ||
                    !observation.durationNonNegative) {
                throw new AssertionError("Received event mismatch");
            }

            Path jfrFile = Files.createTempFile(
                    "task-observed-", ".jfr");
            try {
                stream.dump(jfrFile);

                boolean found = false;
                for (RecordedEvent item :
                        RecordingFile.readAllEvents(jfrFile)) {
                    if (EVENT_NAME.equals(
                            item.getEventType().getName()) &&
                            "job-42".equals(
                            item.getString("taskId")) &&
                            item.getLong("items") == 7) {
                        found = true;
                        break;
                    }
                }

                if (!found) {
                    throw new AssertionError(
                            "Missing event in dump");
                }
                System.out.println(
                        "recordingFileContainsEvent=" + found);
            } finally {
                Files.deleteIfExists(jfrFile);
            }

            System.out.println("eventType=" + observation.type);
            System.out.println("taskId=" + observation.taskId);
            System.out.println("items=" + observation.items);
            System.out.println("success=" + observation.success);
            System.out.println("durationNonNegative="
                    + observation.durationNonNegative);
            System.out.println("callbackError=false");
        }
    }
}
```

### Compile and Run

```bash
javac --release 17 -encoding UTF-8 TaskJfrObserverDemo.java
java --add-modules jdk.jfr TaskJfrObserverDemo
```

**Verified exact stdout on Windows JDK 24:**

```text
recordingFileContainsEvent=true
eventType=lesson.TaskObserved
taskId=job-42
items=7
success=true
durationNonNegative=true
callbackError=false
```

The program verifies all conditions before printing, so if the event type/fields mismatch or the callback never arrives, it throws an exception rather than printing false success. Exact duration **is not hardcoded** because it varies with machine and load; the check only requires duration to be non-negative.

## 7. Phase-by-Phase Program Breakdown

### Phase 1 — Enable the event type

```java
stream.enable(TaskEvent.class)
      .withoutThreshold()
      .withoutStackTrace();
```

`enable(Class)` selects the custom event class; `withoutThreshold` prevents microsecond-short tasks from being dropped; `withoutStackTrace` cuts unnecessary overhead when only `taskId`, `items`, and `success` are desired. In production, set a higher threshold if only slow tasks matter.

Register `onEvent(EVENT_NAME, ...)` **before** starting. The callback receives a `RecordedEvent`, not a `TaskEvent`.

### Phase 2 — Lifecycle and retention control

```java
stream.setMaxAge(Duration.ofMinutes(1));
stream.setMaxSize(8 * 1024 * 1024);
stream.startAsync();
```

`setMaxAge` and `setMaxSize` bound the data retained in the recording stream's repository; the `RecordingStream` Javadoc warns that if both are unlimited, recording size can grow very large in long-running systems.

**8 MiB is a retention budget**, not a promise that the JVM uses only 8 MiB of RAM or that every event is retained forever. In real applications, consider event rate, disk budget, required retention, and repository security.

`startAsync()` dispatches callbacks on a separate thread. Conversely, `start()` processes actions on the current thread and can block; when `main` needs to emit events afterward, `startAsync()` is the right choice.

### Phase 3 — Producer emits the event

```java
TaskEvent task = new TaskEvent();
task.taskId = "job-42";
task.begin();
try {
    long processed = 0;
    for (int i = 0; i < 7; i++) {
        processed++;
    }
    task.items = processed;
    task.success = true;
} finally {
    task.end();
    if (task.shouldCommit()) {
        task.commit();
    }
}
```

`taskId` is the identifier, `items` is the item count, and `success` is the task outcome. `begin`/`end` measure duration, `shouldCommit()` checks whether the event qualifies under settings, and `commit()` submits it to JFR.

**Never infer from `task.commit()` returning that the callback has already run.** JFR delivers events to callbacks in batches across varying flush intervals.

### Phase 4 — Callback turns `RecordedEvent` into a snapshot

```java
stream.onEvent(EVENT_NAME, event -> {
    result.set(new Observation(
            event.getEventType().getName(),
            event.getString("taskId"),
            event.getLong("items"),
            event.getBoolean("success"),
            !event.getDuration().isNegative()));
    received.countDown();
});
```

This is a **shortened snippet illustrating only the success path**; the complete program wraps it in `try/catch/finally` so errors are never lost. `RecordedEvent` exposes metadata, fields, and duration; it does not have a generated `taskId()` Java method, instead accessing fields by name.

`AtomicReference<Observation>` transfers the snapshot between the consumer thread and the main thread. `CountDownLatch.countDown()` signals callback completion. `await(20, TimeUnit.SECONDS)` enforces a bounded wait.

### Phase 5 — Distinguishing `onError` from task failures

```java
stream.onError(error -> {
    callbackError.compareAndSet(null, error);
    received.countDown();
});
```

`onError` reports failures of the stream or consumer action. `task.success = false` is **business state recorded by the producer**. Do not treat them as the same thing.

The full callback uses `try/catch` to capture errors, avoiding losing stack traces or printing `callbackError=false` when an error actually occurred. In production, add controlled logging/metrics so consumer errors are never ignored.

### Phase 6 — Dumping to a JFR file (Java 17+)

```java
Path file = Files.createTempFile("task-observed-", ".jfr");
try {
    stream.dump(file);
    // RecordingFile can read back the saved event.
} finally {
    Files.deleteIfExists(file);
}
```

`dump(Path)` is **available since Java 17** and requires the stream to be started and not yet closed. Javadoc recommends configuring `setMaxAge` or `setMaxSize` before starting; without proper retention, dumps may miss expected data.

In the demo, the code reads the file with `RecordingFile.readAllEvents(file)` to find `lesson.TaskObserved` with `job-42` and `items=7`. This is a **small file** created by the app itself. Javadoc advises against `readAllEvents` on large recordings because it can consume heavy RAM; use `RecordingFile.hasMoreEvents()/readEvent()` sequentially instead.

**The temporary file is deleted after the test.** Do not instruct users to open this file with `jfr` after the demo finishes without first updating the path and cleanup policy.

## 8. `setReuse(true)` and the Bug of Retaining `RecordedEvent` References

`EventStream` may reuse **a single `RecordedEvent` object** across multiple events. With `setReuse(true)`, callbacks must not retain `RecordedEvent` after the action finishes.

Wrong:

```java
// Anti-pattern: the queue may retain an object that gets reused.
stream.onEvent(EVENT_NAME, recorded ->
        queue.add(recorded));
```

This snippet assumes a `queue` exists; it is not a standalone program. If a worker inspects the object after the callback returns, its fields may no longer reflect the original event.

Right:

```java
stream.onEvent(EVENT_NAME, recorded -> {
    String taskId = recorded.getString("taskId");
    long items = recorded.getLong("items");
    queue.offer(new TaskSnapshot(taskId, items));
});
```

This snippet assumes an application-defined `TaskSnapshot` class and queue; use a **bounded queue** with backpressure control. The test program uses `Observation` with immutable final fields so it can be read safely after the callback returns.

An alternative is `stream.setReuse(false)` so each event allocates a separate object, at the cost of higher allocation. Even then, never retain unbounded event data in memory simply because reuse is disabled.

## 9. Fast Callbacks and Load Management

`RecordingStream.startAsync()` dispatches actions on a dedicated thread. If callbacks routinely make HTTP requests, write to databases, call `Thread.sleep`, or contend on long locks, event processing can fall behind.

A sound architecture for larger applications:

```text
JFR onEvent (stream reader thread)
    |
    +-- Read fields and copy snapshot only
    +-- queue.offer(snapshot)  [non-blocking]
    |
    v
Bounded queue of 1_000 snapshots
    |
    +-- independent worker processes/aggregates/logs
    |
    +-- when queue is full: increment droppedCount
         + alert and sampling policy
```

The numbers in this diagram are **examples**, not JFR defaults. The baseline exercise does not need a separate queue because the callback only copies a few fields.

Production principles:

1. Keep callbacks **fast and time-bounded**.
2. Avoid heavy processing or blocking I/O directly inside callbacks unless latency is controlled.
3. Monitor consumer lag, queue depth, and dropped event counts.
4. Never retain potentially reused `RecordedEvent` instances past callback completion.
5. Never rely on `onEvent` to commit mandatory business state.
6. If stricter backpressure is needed, use a dedicated telemetry pipeline or queue.
7. Avoid logging full events or stack traces if they may expose sensitive data.

### `onFlush` is not a transaction trigger

`onFlush(Runnable)` fires after a batch has been flushed, useful for aggregating or pushing metrics. It **does not mean business tasks have committed**, nor does it guarantee exactly-once delivery. If ordering is required, include sequence numbers/IDs from the producer and handle ordering downstream.

## 10. Event Enable/Disable Scenarios

**Observe all tasks in the demo:**

```java
stream.enable(TaskEvent.class).withoutThreshold();
```

**Observe only tasks with duration >= 100 ms:**

```java
stream.enable(TaskEvent.class)
      .withThreshold(Duration.ofMillis(100));
```

**Disable an event type by class:**

```java
stream.disable(TaskEvent.class);
```

These are **three alternative snippets** in code where `stream` and `TaskEvent` exist. Do not execute them together in one test expecting all tasks to be recorded.

### Why might `shouldCommit` return false?

- No active recording enables the event.
- The event is disabled by settings.
- Duration did not reach the configured threshold.
- Other event/recording conditions prevent recording.

When `shouldCommit()` is false, code can skip `commit()`. For events with expensive payloads, check `isEnabled()` early to avoid constructing strings or details unnecessarily, and check `shouldCommit()` before `commit()`.

### Do not use `withPeriod` to schedule jobs

`withPeriod` configures periodic polling for events designed to emit periodically. It **does not run your business work or automatically call `commit()` on your custom event** every second. For custom task events, the producer must emit the event when the task actually executes.

### Avoid asserting millisecond-exact threshold boundaries

`Thread.sleep(100)` experiences jitter from OS schedulers, CPU contention, and system load. When testing thresholds, pick margins well away from the threshold or assert recorded durations rather than relying on exact sleep accuracy.

## 11. Observing Failed Tasks

In real code, a task may throw an exception. A sound pattern:

```java
// Service snippet: processBatch(), safeTaskId, and TaskEvent
// are declared in the real program.
TaskEvent task = new TaskEvent();
task.taskId = safeTaskId;
task.begin();
try {
    task.items = processBatch();
    task.success = true;
} catch (RuntimeException failure) {
    task.success = false;
    // Log failure per policy; do not embed raw exceptions/user payloads.
    throw failure;
} finally {
    task.end();
    if (task.shouldCommit()) {
        task.commit();
    }
}
```

Note:

- `finally` executes on both success and failure.
- `success=false` is an **event field set by the producer**, unrelated to the consumer's `onError`.
- Never let observability mask the original business exception if telemetry fails.
- If `processBatch()` has side effects, JFR events do not perform rollbacks.
- Never write passwords, access tokens, personal data, or sensitive request contents into JFR fields.

## 12. Re-Reading Events and JFR Tools

Three observation methods can be combined:

| Need | API/tool | Characteristics |
| --- | --- | --- |
| Live observation in running process | `RecordingStream.onEvent` | In-process JVM callbacks |
| Analyzing small saved recordings | `RecordingFile.readAllEvents` | Convenient, but loads all events into RAM |
| Analyzing large recordings | `RecordingFile` with `hasMoreEvents`/`readEvent` | Sequential iteration |
| Inspecting via CLI/JMC | `jfr print`, JDK Mission Control | Requires an actual `.jfr` file |

If a `task-observed.jfr` file was kept after dumping:

```bash
jfr print --events lesson.TaskObserved task-observed.jfr
```

Do not run this directly against the demo's temp file if the demo already deleted it. To test it, change the file creation/deletion code to a confirmed writable path and keep the file after dumping.

Reading a file sequentially:

```java
// Snippet: Path recordingPath points to a trusted JFR file.
try (RecordingFile recording = new RecordingFile(recordingPath)) {
    while (recording.hasMoreEvents()) {
        RecordedEvent event = recording.readEvent();
        if ("lesson.TaskObserved".equals(
                event.getEventType().getName())) {
            // Process valid event.
        }
    }
}
```

Only read **JFR files from trusted sources** as warned in the Javadoc; never arbitrarily parse untrusted, huge, or sensitive files.

## 13. Distinguishing Versions to Avoid Teaching Obsolete or Wrong-Version APIs

**Java 14** introduced `RecordingStream`, `Event`, `start`/`startAsync`, `onEvent`, `enable`, `setMaxAge`, `setMaxSize`, and the baseline APIs used in `BasicJfr14Demo`. That program was verified with `javac --release 14`.

**Java 17** added `RecordingStream.dump(Path)`. `TaskJfrObserverDemo` uses this API and therefore must target `--release 17` or higher. With `--release 14`, the compiler reports **cannot find symbol: method dump(Path)**. This is an **API version boundary**, not an invalid event.

**Java 20** added `RecordingStream.stop()`; it remains supported, but cannot be used when targeting Java 14 or 17. Javadoc also warns that calling `stop()` **inside an `onEvent` callback** can block indefinitely waiting on event processing itself.

**`EventStream.onMetadata`** was added after Java 14; when building tools that must run on Java 14, do not use newer JDK additions without checking version compatibility. Conversely, in projects targeting 21/25, using newer APIs can be sensible after reading the matching Javadoc.

**Do not use** preview flags or legacy incubator JFR flags in place of standard `RecordingStream`. JFR streaming per JEP 349 is a standard API.

## 14. Diagnosing Common Errors

| Symptom/error | Possible cause | Check/fix |
| --- | --- | --- |
| No events appear | Missing `enable`, `start`, or `commit` | Check lifecycle and commit conditions |
| `onEvent` never runs | Filter name differs from `@Name` | Use a consistent `EVENT_NAME` constant |
| Callback arrives late | JFR delivers in batches | Use latch, timeout, measure real latency |
| Test times out | Threshold filtered it, repository inactive, callback threw | Check `shouldCommit`, settings, `onError` |
| `getString("taskId")` fails | Field name or type does not exist | Inspect event definition and metadata |
| `List`/`Map` field missing | Unsupported JFR field type | Record selected primitives/Strings |
| `getDuration` unexpected | `begin`/`end` not called around work | Scope timing calls properly |
| `start()` blocks `main` | Synchronous start on current thread | Use `startAsync()` in demos |
| Callback values mutate later | `RecordedEvent` was reused | Copy immutable snapshot inside callback |
| App slows under high JFR volume | High event rate/stack traces/heavy callbacks | Thresholds, sampling, bounded queues |
| `onError` misses task errors | Handles stream errors, not business errors | Record `success=false` in producer |
| `dump(Path)` fails on Java 14 | API added in Java 17 | Target Java 17+ or omit dump step |
| `dump` after `close` | Stream is no longer open | Dump while stream is started and open |
| `RecordingFile.readAllEvents` uses high RAM | Loads all events into a list | Switch to sequential reading |
| Calling `stop()` inside `onEvent` hangs | `stop()` waits for event processing; potential deadlock | Control lifecycle from another thread |
| File missing after demo | Demo deletes temp file in `finally` | Save to a persistent path if keeping |
| JFR fails to initialize | JVM lacks JFR or repository unavailable | Use a full suitable JDK, check stream errors |
| Logs leak sensitive data | Events carry sensitive payloads | Restrict fields, permissions, retention |

### Short troubleshooting checklist

1. First check **the JFR module and `RecordingStream` creation**.
2. Verify **the `@Name`, `enable`, and `onEvent` names match**.
3. Check that the producer actually calls **`commit`**.
4. For short events, test with **`withoutThreshold`** in the test environment.
5. Attach **`onError`** and save any `Throwable`.
6. Use a **timeout latch** instead of fixed sleeps.
7. Verify field types via `getString`/`getLong`/`getBoolean`.
8. When reuse is enabled, keep only snapshots.
9. For recording files, verify **`stream.dump` runs before `close`** and check retention.
10. When exact timing/delivery matters, measure pipeline metrics rather than guessing.

## 15. Testing and Acceptance Criteria for This Exercise

| Item | Evidence |
| --- | --- |
| Custom event defined | `TaskEvent extends Event`, `@Name`, and fields |
| Producer emits event | `begin`/`end`/`shouldCommit`/`commit` |
| Stream enabled and running | `enable(TaskEvent.class)`, `startAsync()` |
| Consumer sees correct type | `eventType=lesson.TaskObserved` |
| Consumer sees correct task | `taskId=job-42` |
| Consumer sees item count | `items=7` |
| Consumer sees status | `success=true` |
| Meaningful duration | `durationNonNegative=true` |
| No callback error | `callbackError=false` |
| Dumped file contains event | `recordingFileContainsEvent=true` |
| Resources cleaned up | `try-with-resources`, temp file deleted in `finally` |
| Java 14 baseline compatible | `javac --release 14` and `seen=t-1:3` |
| Java 17 composite passes | `javac --release 17` and stdout in Section 6 |

**Do not overgeneralize results**: a single run with a successful callback does not prove JFR has zero latency, does not guarantee exact OS timing, and does not turn events into committed durable business records.

## 16. Adoption Checklist

- [ ] Event class uses a stable name avoiding namespace collisions?
- [ ] Fields use only JFR-supported types and contain no sensitive info?
- [ ] `@Name` and the `onEvent` string match identically?
- [ ] `enable` is called before `startAsync`?
- [ ] Producer actually calls `commit`; threshold is appropriate?
- [ ] `begin`/`end` span the exact work duration to measure?
- [ ] Consumer reads fields with matching types?
- [ ] `onError` and callback timeouts are handled?
- [ ] `RecordedEvent` data is copied before callback exit if reuse is active?
- [ ] Retention limits `setMaxAge`/`setMaxSize` are configured?
- [ ] Callbacks stay lightweight with no blocking network/DB calls?
- [ ] Required metrics are defined, with a bounded queue if offloading?
- [ ] `close` vs. `stop` and target Java versions are clear?
- [ ] If using `dump`, target is Java 17+ and stream is still open?
- [ ] If post-run file analysis is desired, file is intentionally retained?
- [ ] For large JFR files, sequential reading is used instead of `readAllEvents`?
- [ ] Success, failure, filtering, and callback error paths are all tested?
- [ ] Telemetry is kept distinct from business queues/transactions?
- [ ] JFR files from untrusted sources are never deserialized or parsed?
- [ ] Legacy preview flags are not taught in place of standard APIs?

## 17. Self-Check Questions

**1. Which process's events does `new RecordingStream()` listen to?**

Those of **the current JVM**, not automatically all JVMs elsewhere.

**2. Can `@Name` and `@Label` be used interchangeably in `onEvent`?**

No. `onEvent(name,...)` filters by the event type name defined by `@Name`, not the display label.

**3. Is `new TaskEvent()` alone enough for the consumer to see an event?**

No. The producer must populate fields and call `commit()` when settings permit recording.

**4. Why is `startAsync` more useful than `start` in a program that both performs work and monitors itself?**

`startAsync` runs callbacks on a background thread; `start` runs on the current thread and can block.

**5. Why does the demo use `CountDownLatch` instead of `Thread.sleep(100)`?**

A latch waits for a **deterministic condition** (callback execution or timeout); sleep merely waits arbitrary time.

**6. What time does `RecordedEvent.getDuration` measure?**

The duration of the **producer event** based on `begin`/`end`, not callback wait time or consumer processing time.

**7. What bug can `setReuse(true)` cause?**

If you keep a `RecordedEvent` reference past callback return, it can be overwritten by another event. Copy fields into a snapshot.

**8. Is `onError` an event with `success=false`?**

No. `onError` reports stream/action errors; `success` is a status field set by the producer.

**9. Can `RecordingStream.dump(Path)` compile with `--release 14`?**

No. `dump` was added **in Java 17**; baseline `RecordingStream` exists since Java 14.

**10. Why can't `jfr print` find the file after running the advanced demo?**

Because the demo uses a temp file and deletes it in `finally`. Keep a persistent output path to inspect it afterward.

**11. Does a JFR event replace a transactional message queue guaranteeing exactly-once delivery?**

No. It serves observability/profiling and has its own settings, filtering, and retention policies.

**12. Should tokens or user data be placed in custom JFR fields?**

No. Record only necessary information vetted under security and retention policies.

## 18. Current Official References

- [Oracle Java 25 API — RecordingStream](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): `enable`, `start`/`startAsync`, `dump(Path)`, `setReuse`, `setMaxAge`/`Size`, versions, and lifecycle.
- [Oracle Java 25 API — EventStream](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): callbacks, event batching, `onError`, `onFlush`, `setReuse`, and close semantics.
- [Oracle Java 25 API — Event](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Event.html): custom events, field types, `begin`/`end`, `shouldCommit`, and `commit`.
- [Oracle Java 25 API — EventSettings](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): configuring thresholds and stack traces.
- [Oracle Java 25 API — RecordedEvent](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html) and [RecordedObject](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html): reading metadata, durations, and typed fields.
- [Oracle Java 25 API — RecordingFile](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading JFR recordings sequentially or as lists and warnings for large files.
- [OpenJDK JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349): milestone introducing `RecordingStream` in Java 14.
- [Oracle Java 14 API — RecordingStream](https://docs.oracle.com/en/java/javase/14/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): verifying original Java 14 APIs.
- [Oracle Java 17 API — RecordingStream](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): verifying `dump(Path)` added in Java 17.

**Conclusion:** Observing a task with JFR requires both a **producer emitting structured `Event`s** and a **`RecordingStream` enabling the right events, registering callbacks, starting, and managing its lifecycle**. `startAsync` lets the program keep running, `CountDownLatch` enables deterministic tests, snapshots prevent corruption when `RecordedEvent` is reused, and Java 17+'s `dump(Path)` persists data to disk. Always separate **JFR observability** from transactional guarantees, zero-latency assumptions, and sensitive data handling.