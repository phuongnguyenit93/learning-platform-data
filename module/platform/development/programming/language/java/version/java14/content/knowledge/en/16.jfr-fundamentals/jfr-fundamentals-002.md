# Distinguishing Event Recording from Continuous Event Consumption in Java Flight Recorder (JFR)

> **Scope:** Topic **Java 14 → JFR Fundamentals**. This lesson explains two distinct tasks: **recording event data** and **consuming events via a continuous stream**. JFR and the streaming API introduced in Java 14 remain supported in modern Java; examples use **JDK 17 or later**, do not require `--enable-preview`, and do not rely on legacy preview features.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the path of a JFR event from **producer** through the recording mechanism and repository/file to **consumer**.
2. Distinguish `jdk.jfr.Event` and `Event.commit()` from `jdk.jfr.Recording`, `RecordingFile`, `EventStream`, and `RecordingStream`.
3. Explain why `commit()` is **not** a synchronous call to `onEvent(...)`.
4. Choose between **record → stop/dump → offline file reading** and **record + continuous callbacks** depending on your needs.
5. Understand that `EventStream.openRepository()` only **reads the repository**, whereas `RecordingStream` **creates a recording in the current JVM and streams events**.
6. Write custom events and runnable Java 17+ code for both recording and streaming modes.
7. Master event emission conditions: `enable`, `threshold`, `isEnabled`, and `shouldCommit`.
8. Manage `start`/`stop`/`dump`/`close`, `maxAge`/`maxSize` limits, batching/flushing, and thread safety.
9. Know JFR's guarantee boundaries, avoiding treating it as a transactional database or a message broker with delivery guarantees.

**Foundational takeaway:** *Recording events* produces diagnostic data inside JFR; *continuous event consumption* reads that data as it is flushed by the JVM and delivered to callbacks. They are related, but not identical.

## 2. The Big Picture

**Java Flight Recorder (JFR)** is a mechanism for collecting runtime-related events such as CPU, GC, threads, I/O, and custom application-defined events. It serves observability, profiling, incident investigation, and performance signal detection.

```text
Custom event / JVM event
          |
          | e.commit() or internal JVM event emission
          v
JFR event collection engine
          |
          +----------------------+------------------+
          |                      |                  |
          v                      v                  v
Active Recording        Repository/chunks      RecordingStream
          |                      |                  |
          v                      v                  v
stop + dump(file)      EventStream.openRepository    onEvent(callback)
          |
          v
.jfr File
          |
          +--> RecordingFile.readEvent/readAllEvents
          +--> EventStream.openFile
          +--> jfr print, jfr summary, analysis tools
```

This diagram illustrates the ways data can be viewed. It does **not** guarantee that every event is recorded, kept forever in the repository, or delivered instantaneously to callbacks. Settings, duration thresholds, flushing, retention, consumer start timing, and environment limits can alter the actual dataset.

### API Names and Responsibilities

| API | Responsibility | Creates a recording automatically? |
| --- | --- | --- |
| `jdk.jfr.Event` | Base class for custom events, using `begin`/`end`/`commit` | No |
| `jdk.jfr.Recording` | Configures, `start`, `stop`, and `dump` to collect data | **Yes** |
| `jdk.jfr.consumer.RecordingFile` | Reads events already stored in a `.jfr` file | No |
| `jdk.jfr.consumer.EventStream` | Registers `onEvent` and consumes from a file or repository | **No** for `openFile`/`openRepository` |
| `jdk.jfr.consumer.RecordingStream` | Recording combined with streaming for the **current JVM** | **Yes** |
| `jdk.jfr.consumer.RecordedEvent` | Represents event data read by a consumer | No |

A `Recording` does not directly fire callbacks. An `EventStream` reading a repository does not automatically enable event types. A `RecordingStream` combines both responsibilities within the same JVM.

## 3. Producer: Creating and Committing Custom Events

A custom event extends `jdk.jfr.Event` and can carry `@Name` to stabilize its name:

```java
import jdk.jfr.Event;
import jdk.jfr.Name;

@Name("demo.OrderPlaced")
class OrderPlaced extends Event {
    public int orderId;
    public String status;
}
```

The application can then instantiate and commit it:

```java
OrderPlaced e = new OrderPlaced();
e.orderId = 101;
e.status = "ACCEPTED";
e.commit();
```

These two snippets are **illustrative code**, without a `main` method. `e.commit()` records the event through the JFR system **if the recording configuration and event conditions allow it**. It does not return a `RecordedEvent` object and does not wait for an `onEvent` consumer to finish processing.

**Key points:**

- There may be no recording enabling `demo.OrderPlaced`; in that case, do not assume the event was saved.
- Event settings such as `enabled` and `threshold` determine whether the event is recorded.
- `Event.isEnabled()` checks whether recording is enabled; `Event.shouldCommit()` helps avoid computing expensive payloads when the event does not meet recording criteria.
- JFR event fields only support specific types; primitives, `String`, `Thread`, and `Class` are the types listed in the `Event` Javadoc. Do not assume arbitrary custom objects or collections will be serialized intact.
- `commit()` does not create a separate file; writing a file is a **distinct** operation of a recording.
- Do not record secrets, tokens, sensitive personal data, or unnecessarily large payloads into JFR.

You can use this pattern:

```java
OrderPlaced e = new OrderPlaced();
if (e.shouldCommit()) {
    e.orderId = 101;
    e.status = calculateDiagnosticStatus();
    e.commit();
}
```

In this illustrative pattern, `calculateDiagnosticStatus()` is a hypothetical application method name, **not a Java/JFR API**. The goal is to demonstrate how to avoid computing payloads when the event does not need to be recorded.

## 4. Recording with `Recording`: Collect First, Read Later

`Recording` manages an explicitly configured recording window:

```text
new Recording()      → NEW state
recording.start()    → RUNNING
recording.stop()     → STOPPED
recording.dump(path) → recorded data exported to a .jfr file
recording.close()    → releases resources
```

Typical steps:

1. Create a recording (`new Recording()` or using a `Configuration` such as `"default"`).
2. Enable the event types to record, for example `recording.enable(OrderPlaced.class).withoutThreshold()`.
3. To persist data via a disk repository, configure `setToDisk(true)`; optionally bound it with `setMaxAge(...)` and `setMaxSize(...)`.
4. Call `start()`, run the application workload, then call `stop()` to end the collection interval.
5. Call `dump(Path)` to export the `.jfr` file, then close resources.
6. Read using `RecordingFile` or tools like `jfr`/JDK Mission Control.

**Separate these three concepts:** `stop()` ends collection, `dump()` exports data, and `close()` releases the recording. Do not treat these three operations as one or assume `stop` always creates a file at your desired path automatically.

### 4.1. Standalone Java Program: Recording Two Events and Reading Them Back

Save as **`JfrRecordingDemo.java`**:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordingFile;

public class JfrRecordingDemo {
    @Name("demo.OrderPlaced")
    public static class OrderPlaced extends Event {
        public int orderId;
        public String status;
    }

    static void placeOrder(int id) {
        OrderPlaced event = new OrderPlaced();
        event.orderId = id;
        event.status = "ACCEPTED";
        event.commit();
    }

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("jfr-orders-", ".jfr");

        try {
            try (Recording recording = new Recording()) {
                recording.setToDisk(true);
                recording.enable(OrderPlaced.class).withoutThreshold();

                recording.start();
                placeOrder(101);
                placeOrder(102);
                recording.stop();
                recording.dump(file);
            }

            // Read the file after the recording has stopped.
            List<Integer> ids = RecordingFile.readAllEvents(file)
                    .stream()
                    .filter(e -> e.getEventType().getName()
                            .equals("demo.OrderPlaced"))
                    .map(e -> e.getInt("orderId"))
                    .sorted()
                    .toList();

            System.out.println("recorded=" + ids);
            System.out.println("count=" + ids.size());
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

Compile on JDK 17+ with the `jdk.jfr` module:

```bash
javac --release 17 JfrRecordingDemo.java
java JfrRecordingDemo
```

**Expected stdout on a JDK supporting JFR with file write permissions:**

```text
recorded=[101, 102]
count=2
```

**Explanation:**

- `@Name("demo.OrderPlaced")` names the custom event type. The `orderId` field is a supported integer type.
- `enable(...).withoutThreshold()` enables the event type and removes the duration threshold for this recording so even very short events can be recorded.
- `recording.start()` starts recording, and `placeOrder` performs two `commit()` calls.
- `stop()` ends collection; `dump(file)` writes the `.jfr` file contents for reading.
- `RecordingFile.readAllEvents` reads events from the file, filters for the custom event type, and retrieves the field using `getInt("orderId")`.
- `sorted()` keeps the displayed result deterministic, independent of the order of system events that might also be recorded in the file.
- `finally` deletes the temporary file to avoid accumulating diagnostic data on disk.

**Large-file warning:** The `RecordingFile.readAllEvents` Javadoc notes that this method is a convenience helper and **should not be used to read an entire very large file into the heap**. For large files, use `RecordingFile` and iterate incrementally with `hasMoreEvents()/readEvent()`.

**Characteristics of this mode:** You get a **`.jfr` artifact** for analysis, but the consumer runs only after the file exists. This is **offline consumption**, not live callbacks.

## 5. Reading Recorded Files: `RecordingFile` and `EventStream.openFile`

There are two ways to read a `.jfr` file:

**Approach A — sequential iteration** using `RecordingFile`:

```java
// Illustrative code inside a method throwing Exception.
// File "trace.jfr" must exist beforehand.
try (var file = new jdk.jfr.consumer.RecordingFile(
        java.nio.file.Path.of("trace.jfr"))) {
    while (file.hasMoreEvents()) {
        var event = file.readEvent();
        if (event.getEventType().getName().equals("jdk.GarbageCollection")) {
            System.out.println(event.getEndTime());
        }
    }
}
```

**Approach B — callback style, still offline** using `EventStream.openFile`:

```java
// Illustrative code inside a method throwing Exception.
try (var stream = jdk.jfr.consumer.EventStream.openFile(
        java.nio.file.Path.of("trace.jfr"))) {
    stream.onEvent("jdk.GarbageCollection",
                   event -> System.out.println(event.getEndTime()));
    stream.start();
}
```

`EventStream.openFile` reads a finite file and normally terminates when all events have been read. **The word "stream" in the API name does not turn a static file into a continuous runtime monitoring source.**

Neither approach creates a new recording. The file must exist and contain trustworthy data; the Javadoc recommends reading recording files only from trusted sources.

## 6. Continuous Event Consumption with `EventStream`

`EventStream` is the interface for an event stream. A consumer registers an action:

```java
// Illustrative code inside a method throwing Exception.
try (var stream = jdk.jfr.consumer.EventStream.openRepository()) {
    stream.onEvent("jdk.GarbageCollection", event -> {
        System.out.println("gc-end=" + event.getEndTime());
    });
    stream.start();
}
```

Important points to understand:

- `openRepository()` reads the current JVM's repository; **it does not automatically start a recording or enable GC events**.
- If another recording is already writing matching events, the consumer can observe those events once flushed.
- By default, a repository stream starts from **the next event flushed by JFR**, rather than automatically replaying all past events.
- `onEvent(name, callback)` only filters and registers a callback; **it does not configure event settings on the producer**.
- `start()` processes callbacks on the current thread and may block until the stream closes.
- `startAsync()` processes callbacks on a separate thread. Call `close()` to stop the stream and release resources.
- Closing `EventStream.openRepository()` does not force an independent `Recording` configured elsewhere to stop.

**A typical mistake:** Opening a repository stream, registering `onEvent("demo.OrderPlaced", ...)`, without any producer/recording enabling `demo.OrderPlaced`. Seeing no callbacks does not prove the API is broken.

### 6.1. Can you start reading from an earlier point in time?

`EventStream` provides `setStartTime(Instant)` and `setEndTime(Instant)` to select a time range. However, requesting historical data only works if **the repository still retains** the corresponding chunks. Retention, file rotation, and when the recording was enabled determine what data is available. Do not treat `setStartTime` as a way to recover events that were never recorded.

## 7. `RecordingStream`: Self-Recording and Consuming from the Current JVM

`jdk.jfr.consumer.RecordingStream` combines a **recording + event stream** in the running JVM. It implements `EventStream` and adds the ability to select event types via `enable(String)` or `enable(Class<? extends Event>)`.

```text
RecordingStream created
    |
    +--> enable(custom JFR events)
    +--> onEvent(name, callback)
    +--> onError(handler)
    |
    v
startAsync() or start()
    |
    +--> JVM records events
    +--> JFR flushes events in batches
    +--> callbacks are invoked when matching events arrive
    |
    v
close() via try-with-resources
```

Unlike `EventStream.openRepository()`, you do not need to create a separate `Recording` just to begin recording events from the current JVM.

**Note:** Calling `onEvent(...)` does not replace `enable(...)` when an event is not yet enabled. `RecordingStream` manages its own recording, but you must still configure the right **event types** and thresholds.

### 7.1. Runnable Java 17+ Program with Timeout

Save as **`JfrStreamingDemo.java`**:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.consumer.RecordingStream;

public class JfrStreamingDemo {
    @Name("demo.Heartbeat")
    public static class Heartbeat extends Event {
        public int sequence;
    }

    public static void main(String[] args) throws Exception {
        CountDownLatch received = new CountDownLatch(1);

        try (RecordingStream stream = new RecordingStream()) {
            stream.enable(Heartbeat.class).withoutThreshold();

            stream.onEvent("demo.Heartbeat", event -> {
                if (event.getInt("sequence") > 0) {
                    received.countDown();
                }
            });
            stream.onError(Throwable::printStackTrace);
            stream.startAsync();

            boolean observed = false;
            for (int i = 1; i <= 50 && !observed; i++) {
                Heartbeat event = new Heartbeat();
                event.sequence = i;
                event.commit();

                // Callback may arrive after JFR flushes a batch.
                observed = received.await(100, TimeUnit.MILLISECONDS);
            }

            System.out.println("callback-observed=" + observed);
            // close() is called on exiting try-with-resources.
        }
    }
}
```

Compile and run:

```bash
javac --release 17 JfrStreamingDemo.java
java JfrStreamingDemo
```

**Illustrative output when an event is flushed and received in time:**

```text
callback-observed=true
```

**This stdout is not guaranteed on every machine or load.** If the callback does not get a chance to process an event within the finite wait time, the program may print `callback-observed=false`. This reflects **asynchronous delivery**, not a confirmation that all JFR events will be lost. The program uses a timeout to avoid hanging indefinitely.

Detailed breakdown:

1. `RecordingStream` creates both the recording and the consumer in the current JVM.
2. `stream.enable(Heartbeat.class).withoutThreshold()` enables the custom event without filtering out very short events.
3. `onEvent("demo.Heartbeat", ...)` attaches a callback to an event type. The data delivered to the callback is a `RecordedEvent`, not the original `Heartbeat` object.
4. `startAsync()` runs processing on a separate thread; the main thread can keep generating `Heartbeat` events.
5. `CountDownLatch` allows safe signaling between the two threads, avoiding a plain `boolean` variable without synchronization.
6. Emitting multiple events rather than just one reduces startup race risk when starting the stream, though it does **not** turn callbacks into real-time promises.
7. Try-with-resources always calls `close()` on the stream, even if an exception occurs.

**If you need to inspect an exact interval of work completely**, using `Recording` followed by `stop()/dump()/RecordingFile` usually provides clearer boundaries. If you need signals while the application keeps running, `RecordingStream` is a better fit.

## 8. Choosing the Right Mechanism

| Need | API to consider | Why |
| --- | --- | --- |
| Save history of a task for analysis the next day | `Recording` → `dump` → `RecordingFile`/JFR tools | Produces an offline file for analysis |
| Assert exact count of custom events after a task completes | `Recording` + `RecordingFile` | Clear stop/dump boundaries |
| Receive callbacks while the app is running | `RecordingStream` | Combines recording and consumption |
| Listen to events from an existing recording in the JVM | `EventStream.openRepository()` | Consumer does not own the recording |
| Use callbacks when reading a saved file | `EventStream.openFile()` | Callback style, data source is still a file |
| Guarantee transactions are stored exactly once with delivery acks | Dedicated database/transaction log/message broker | JFR is a diagnostic channel without exactly-once guarantees |

**Do not conflate them:** Writing a JFR event is neither writing a text log nor publishing to a message queue. An event can be used for near-real-time observation, written to a file, or both, depending on configuration.

## 9. When `commit()` Happens, Has the Callback Run Yet?

**Not necessarily.** The `EventStream` Javadoc specifies that events are delivered in **batches**; only after JFR flushes does the consumer have data to dispatch.

```text
Producer                  JFR / repository                 Consumer
   |                            |                            |
   | event.commit()             |                            |
   +--------------------------->| buffer / store event       |
   |                            |                            |
   | continues working          | flush a batch              |
   |                            +--------------------------->| onEvent()
   |                            |                            | callback processes
```

Consequences:

- `commit()` does not wait for `onEvent` to finish.
- There may be **latency** from producer to callback.
- `onFlush(Runnable)` runs after a batch flush, not after every individual event.
- `setOrdered(boolean)` controls ordering; the Javadoc describes ordering within batches and limits across batches, with **no absolute global ordering guarantee** when events are not ready simultaneously.
- If callbacks are slow, the system may not keep up with event rates; keep callback work lightweight and bound retention.
- Streaming does not replace systems with strict delivery, replay, and transactional semantics.

### 9.1. `onEvent` vs. `onFlush`

`onEvent("demo.Heartbeat", action)` executes the action for each dispatched **matching event**.

`onFlush(action)` executes the action **after a flush batch**, useful for emitting batch-aggregated metrics. A single batch can contain multiple events, so `onFlush` cannot be used directly as an event counter unless you explicitly aggregate inside preceding `onEvent` callbacks.

### 9.2. Timing of Opening a Repository Stream

`EventStream.openRepository()` defaults to starting from **the next newly flushed event**. If a consumer starts late, earlier events are not automatically replayed unless you use the appropriate start-time API and the data still remains in the repository.

With `RecordingStream`, configure callbacks and `enable` **before calling `start()`/`startAsync()`** to reduce late-registration races.

## 10. Lifecycle and Resource Management

### 10.1. `Recording`

- `new Recording()` creates a recording in the `NEW` state.
- `start()` begins it; `stop()` ends it. A stopped recording cannot be started again.
- `dump(path)` exports content per the Javadoc contract; you can dump while the recording is running or after it is stopped if configured properly for disk.
- `setDestination(path)` is another option to automatically write a file on `stop`; do not mix it with `dump` without understanding the lifecycle.
- `setMaxAge(Duration)` and `setMaxSize(long)` limit history retained in the disk repository.
- `close()` releases recording data and resources.

### 10.2. `EventStream` and `RecordingStream`

- Register `onEvent`, `onError`, and `onFlush` before starting.
- `start()` runs callbacks on the current thread and may block.
- `startAsync()` runs callbacks on a separate thread; keep the scope alive long enough.
- `close()` releases the stream. For `RecordingStream`, it also stops the recording managed by the stream.
- Closing `EventStream.openRepository()` **does not automatically close independent recordings** that are actively writing.
- Do not put long blocking code inside callbacks. Offload to a bounded queue if heavy processing is needed.

**Version note:** Some newer methods on `RecordingStream` were introduced after Java 17. The Java 17 examples in this lesson only use `enable`, `onEvent`, `onError`, `startAsync`, and `close`, without methods requiring a newer JDK.

### 10.3. Storage Limits and Cost

- `setToDisk(true)` configures a `Recording` to use a disk repository; this affects `dump` and `getStream` capabilities.
- `maxAge` and `maxSize` limit retained data; once exceeded, older history may no longer be available.
- Events with many stack traces, large payloads, or high frequency increase overhead.
- Do not load huge recording files via `readAllEvents`; process sequentially or with analysis tools.
- Do not retain `RecordedEvent` instances indefinitely in a list; filter or aggregate as needed.

**Important:** A `RecordingStream` snippet with successful callbacks does not prove data is persisted long term. If you need a `.jfr` artifact, design a dedicated dump/storage workflow with a retention policy.

## 11. Thread Safety and `RecordedEvent`

When calling `startAsync()`, callbacks can execute on a separate thread. Any state shared with the main thread requires proper visibility/synchronization, such as:

- `AtomicInteger` for counters;
- `CountDownLatch` or `CompletableFuture` for completion signals;
- Bounded concurrent queues to pass payloads to a dedicated worker.

`RecordedEvent` carries the recorded content. It is **not** the same instance as the custom `Event` created by the producer.

Example:

```java
// Illustrative code inside a method with a stream variable.
stream.onEvent("demo.OrderPlaced", recorded -> {
    int id = recorded.getInt("orderId");
    java.time.Instant timestamp = recorded.getEndTime();
    // Pass id/timestamp into a thread-safe aggregator if needed.
});
```

The `EventStream` Javadoc allows the same `RecordedEvent` object to be **reused** during dispatch. If you need to use an event object **after the callback**, check `setReuse(false)` or copy only the required values; do not assume the object is immutable or independently long-lived.

**Do not retain sensitive diagnostic data too long** just because a callback received it: enforce limits and access controls for files, queues, and metric systems alike.

## 12. JFR Command-Line Tools

For a running JVM, JDK tools such as `jcmd` and `jfr` allow controlling and reading recordings:

```bash
# List JVM processes available to inspect:
jcmd -l

# Replace the illustrative 12345 with the actual PID of the target JVM:
jcmd 12345 JFR.start name=app-monitor settings=default
jcmd 12345 JFR.dump name=app-monitor filename=app-monitor.jfr

# Read data from the generated file:
jfr summary app-monitor.jfr
jfr print --events jdk.GarbageCollection app-monitor.jfr
```

**`12345` is only an example**; replace it with the PID of a JVM you are authorized to manage. Using `jcmd` depends on attach permissions, JDK toolchain, and deployment environment. Do not run commands against production JVMs without checking impact and administrative authorization.

- `JFR.start` starts a **recording**.
- `JFR.dump` exports data to a file.
- `jfr summary` / `jfr print` **read offline files**.
- `RecordingStream` / `EventStream` are APIs for **consuming via callbacks** in Java code.

Do not confuse the `jfr print` tool with an `onEvent` call continuously monitoring runtime behavior.

## 13. Practical Scenarios

### Case A — Post-incident analysis

You want GC/CPU/thread history before and after the application slowed down. Enable an appropriate recording with retention limits, then dump the data and analyze it with JFR tools.

**Choice:** Recording + offline file. Reason: you need *continuous context over a time window* for post-hoc analysis.

### Case B — Updating metrics when GC occurs

`RecordingStream` lets you subscribe to system events:

```java
// Illustrative code inside a method throwing Exception.
try (var stream = new jdk.jfr.consumer.RecordingStream()) {
    stream.enable("jdk.GarbageCollection");
    stream.onEvent("jdk.GarbageCollection", event -> {
        System.out.println("gc-end=" + event.getEndTime());
    });
    stream.startAsync();
    Thread.sleep(5_000);
}
```

Output depends on workload and JVM configuration: there might be **no** GC events in five seconds. Do not promise GC callbacks will arrive on a fixed schedule, and do not rely on `System.gc()` as a guarantee that GC must occur.

### Case C — Counting exact custom events in an integration test

To verify a task emits exactly two `demo.OrderPlaced` events, use `Recording`, enable the exact event type, execute the task, stop/dump, read the file, and assert the count. A stream with a timeout can serve separate integration tests, but do not use arbitrary timing as the sole correctness criterion for the producer.

### Case D — Observing an already enabled recording

If another component manages the recording lifecycle, a consumer can use `EventStream.openRepository()`. Pay attention to repository permissions, event settings, and when the stream starts.

## 14. Common Mistakes and How to Fix Them

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Thinking `commit()` means callbacks already ran | Producer and consumer are decoupled by batching/flushing | Test recording and stream reception separately |
| Thinking creating a `Recording` streams events continuously | `Recording` does not register `onEvent` | Use `RecordingStream` or another consumer |
| Thinking `onEvent` automatically enables an event | It only registers a callback | Configure `enable` on the recording/`RecordingStream` |
| Using `EventStream.openRepository` with no recording | No matching data source exists | Start a suitable recording or use `RecordingStream` |
| Thinking `EventStream.openFile` is real-time | It reads a finite file | Use a repository stream or `RecordingStream` for live observation |
| Calling `startAsync()` and closing immediately | Callbacks have no time to receive a flush | Keep stream alive; use timeouts/synchronization |
| Calling `start()` on the main thread and expecting following code to run immediately | `start()` can block | Use `startAsync()` or close the stream from another control path |
| Believing every event is delivered exactly once | JFR is not an exactly-once message broker | Use a transactional system when required |
| Reading a huge `.jfr` with `readAllEvents` | Can consume large amounts of heap | Iterate event by event with `RecordingFile` |
| Assuming strict global ordering across all batches | Streams have ordering limits | Aggregate without relying on global ordering |
| Retaining raw `RecordedEvent` after the callback | Objects may be reused | Use `setReuse(false)` or copy needed fields |
| Ignoring retention configuration | Can exhaust disk or lose history | Configure `maxAge`/`maxSize` and file lifecycle |
| Writing secrets into JFR events | Files/callbacks can leak sensitive data | Design minimal event schemas and access controls |

## 15. Security, Performance, and Environment Notes

JFR is valuable in production, but still requires clear policies:

- **Security:** Event contents can include class names, threads, stack traces, paths, addresses, and custom fields. Minimize sensitive data; allow reading files/repositories only within authorized scope.
- **Performance:** Select only genuinely needed events, limiting frequency, stack traces, and payload computation cost. Use `shouldCommit()` when building payloads is expensive.
- **Callbacks:** Keep processing fast; avoid heavy network calls or slow I/O directly on the streaming thread; if needed, pass compact payloads to a bounded queue.
- **Storage:** Bound `maxAge`/`maxSize`, define `.jfr` retention periods and deletion procedures.
- **Deployability:** Custom runtime images may exclude the `jdk.jfr` module; JFR might not operate due to repository write permissions or JVM restrictions. Verify the target environment before operating.
- **Reliability:** JFR prioritizes observability/diagnostics, not a transactional database with delivery confirmations and lossless replay.

**Do not use JFR to store user-identifying data or strictly required business transactions just because emitting events is convenient.** Keep observability separate from business persistence systems.

## 16. Checklist for Reviewing JFR Code

1. **Goal:** do you need file history or continuous signals? Do you need a file artifact for later analysis?
2. **Event schema:** are event names, field types, sensitive data exposure, and payload computation costs reasonable?
3. **Producer settings:** is the event enabled, and are threshold/period settings right?
4. **Consumer source:** file, repository, or recording created by `RecordingStream`?
5. **Lifecycle:** are start/stop/dump/close in the right places, with try-with-resources?
6. **Async:** are callbacks registered before start, and does the main thread wait properly instead of closing too early?
7. **Tests:** are offline results verified via stop/dump/file read, and do streaming tests use reasonable timeouts?
8. **Batching:** does the author understand callbacks are not synchronous, and `onFlush` differs from `onEvent`?
9. **Retention:** are `maxAge`/`maxSize` and file deletion policies explicit?
10. **Thread safety:** do callbacks update shared state safely? Are `RecordedEvent` instances retained too long?
11. **Operations:** does the JDK provide module `jdk.jfr`, repository permissions, and JFR tools in the target environment?
12. **Reliability boundaries:** if exactly-once delivery or permanent storage is needed, is another mechanism responsible?

## 17. Self-Check Questions

**Question 1 — Choosing the right API:** You need to record a 30-second window and send the `.jfr` file to someone for later analysis.

**Answer:** `Recording` + `dump(Path)`, read with `RecordingFile` or JFR tools. No direct `onEvent` needed.

**Question 2 — Why no callbacks appear:** You called `EventStream.openRepository()` and `onEvent("demo.OrderPlaced", ...)`, but no events arrive.

**Answer:** The stream only consumes the repository; an active recording must enable that event type, data must be flushed, the stream must be running, and retention must permit it.

**Question 3 — Does `commit()` wait for callbacks?**

**Answer:** No. JFR records/buffers the event, and the consumer receives batches after flush; a commit does not confirm callback completion.

**Question 4 — How does `RecordingStream` differ from `Recording`?**

**Answer:** `Recording` configures/collects and exports data; `RecordingStream` both creates a recording in the current JVM and dispatches events to callbacks.

**Question 5 — Can `EventStream.openFile` monitor an app in real time?**

**Answer:** It consumes an existing file and does not create an active recording. For live monitoring, use a repository stream with an active recording or `RecordingStream`.

**Question 6 — Why is `CountDownLatch` needed in the async example?**

**Answer:** Callbacks run on a separate thread. A latch lets the main thread wait for a signal thread-safely, avoiding races on plain variables.

**Question 7 — Is `RecordingFile.readAllEvents` suitable for very large files?**

**Answer:** No; it loads all events into a `List`. Use `RecordingFile` to iterate sequentially or dedicated analysis tools.

**Question 8 — Is JFR a durable message queue?**

**Answer:** No. It is a diagnostic system. Do not rely on it for business workflows requiring exactly-once semantics, delivery acknowledgments, or lossless replay.

**Question 9 — If you want a callback every time `commit()` executes, can JFR guarantee that?**

**Answer:** There is no guarantee like a synchronous method call. Callbacks arrive only if the event is recorded and received by the stream after flush; rate, configuration, and retention all affect delivery.

**Question 10 — Distinguish `RecordedEvent` from a custom `Event`:**

**Answer:** A custom `Event` is created and committed by the producer; `RecordedEvent` is the decoded event data read by the consumer. They are not the same Java object.

## 18. Applicable Official References

1. [Java SE 25 — `jdk.jfr.Recording`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Recording.html): start/stop, dump, disk, maxAge, maxSize, and recording lifecycle.
2. [Java SE 25 — `jdk.jfr.Event`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Event.html): custom events, commit, shouldCommit, supported fields.
3. [Java SE 25 — `jdk.jfr.consumer.RecordingStream`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): combined recording and streaming from the current JVM, callbacks, and startAsync.
4. [Java SE 25 — `jdk.jfr.consumer.EventStream`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): onEvent, onFlush, openRepository, openFile, batching, ordering, and reuse.
5. [Java SE 25 — `jdk.jfr.consumer.RecordingFile`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): iterating/reading events from files; warning regarding `readAllEvents`.
6. [Java SE 25 — `jdk.jfr.EventSettings`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): withoutThreshold, withThreshold, and settings.
7. [Java SE 17 — `RecordingStream`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): API reference for `--release 17`.
8. [JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349): streaming introduced in Java 14, continuing as a stable API.
9. [Java SE 25 — package `jdk.jfr.consumer`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/package-summary.html): overview of consuming JFR data.

**Remember:** `Event.commit()` emits an event; `Recording` collects and stores a recording; `RecordingFile` reads files offline; `EventStream` consumes from files or repositories; `RecordingStream` combines recording and streaming in the current JVM. Recording and consumption can run concurrently, but **not synchronously per event**, because JFR uses batching, flushing, and retention.