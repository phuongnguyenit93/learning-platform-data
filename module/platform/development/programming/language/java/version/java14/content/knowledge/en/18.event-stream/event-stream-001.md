# Opening a Stream from the Current JVM Repository with EventStream.openRepository()

## 1. Problem Statement and Learning Outcomes

**Java Flight Recorder (JFR)** records events related to JVM and application activity: CPU load, memory allocation, garbage collection, I/O, lock contention, or custom events defined by developers. If you want to **process events as soon as JFR delivers them in readable batches** without waiting to export a complete `.jfr` file, you can use the **`jdk.jfr.consumer.EventStream`** API.

The focus of this lesson is one exact factory method:

~~~java
EventStream.openRepository()
~~~

This **zero-argument** method creates an event stream that reads from the **current JVM's disk repository**—meaning the JVM executing the call. You do not need to know the repository directory path and do not pass a recording name. After opening the stream, you register callbacks with `onEvent(...)`, then call `start()` or `startAsync()` to process the data.

**Distinguish this upfront:** opening a stream **does not mean starting a recording with the desired event settings**. To ensure custom events are recorded, you must have an active recording with that event enabled and an appropriate disk-repository configuration, or choose `RecordingStream` if you want the consumer itself to both manage the recording and read events.

`EventStream` was introduced in **Java 14** and continues to exist in modern Java APIs. The examples use stable **Java 17+**, without relying on preview features, commercial unlock flags, or legacy approaches.

## 2. How Do Recording, Repository, EventStream, and RecordedEvent Differ?

| Concept | Role | What Not to Confuse It With |
|---|---|---|
| **JFR recording** | Logical recording session with a list of enabled events, data policies, and start/stop lifecycle | Not the callback stream itself |
| **Disk repository** | Where the JVM/JFR manages recording data on disk as chunks | Not a named exported `.jfr` file |
| **EventStream** | Interface for registering callbacks and consuming events from a repository or file | Does not enable events by default or create a recording matching your needs |
| **RecordedEvent** | Object describing an event recorded by JFR and received by the consumer | Not the `jdk.jfr.Event` subclass used to emit custom events |
| **RecordingStream** | Consumer tied to creating/managing a recording on the current JVM | Differs from `EventStream.openRepository()`, which only reads the repository |
| **RecordingFile** | API for directly reading a generated `.jfr` recording file | Not an API for live streaming from a repository |

Typical data flow:

~~~text
   Application / JVM emits events
               |
               v
       Active JFR recording
         (disk=true, event enabled)
               |
               v
        JFR buffers / flush
               |
               v
      Current JVM repository
       (chunks managed by JFR)
               |
               v
     EventStream.openRepository()
               |
        onEvent / onFlush
               |
               v
     Callback processing RecordedEvent
~~~

This diagram describes the **logical data flow**, not a guarantee that every `commit()` causes a callback to be invoked immediately. JFR typically delivers data in **batches/flushes**; event reception latency depends on recording state, buffers, I/O, and flush schedules.

Importantly, the zero-argument method opens **the repository of the current JVM process itself**, not the repository of every Java process on the machine. If you want to open another repository by path, use the `openRepository(Path)` overload intentionally and exercise caution regarding trusted data.

## 3. API Signature and Prerequisites

In module `jdk.jfr` and package `jdk.jfr.consumer`:

~~~java
import jdk.jfr.consumer.EventStream;

EventStream stream = EventStream.openRepository();
~~~

`openRepository()` is a `static` method that returns an `EventStream` and declares `throws IOException`. Therefore, in real code, you must declare or handle `IOException`. The Java 17 API also lists `SecurityException` for environments with a security manager enforcing JFR permissions; this is API contract information, **not a recommendation to use a new security manager**.

Practical prerequisites:

1. Run on a **JDK/JVM with JFR**, with the `jdk.jfr` module available. If using a `module-info.java` module descriptor, declare `requires jdk.jfr;`.
2. The JVM must have events written to the repository if the consumer is to have anything to read. Opening a stream successfully does not guarantee events will arrive immediately.
3. For custom events, a recording must **enable** that event type and run long enough for data to be flushed. A `Recording` configured with `setToDisk(true)` is an appropriate demonstration approach.
4. The program needs permission to access the repository according to environment conditions and filesystem permissions.
5. Prepare a mechanism to **close the stream**, because live reading can run indefinitely.

If you only need to read data already exported to a file, do not use `openRepository()` and guess file locations: the APIs for that are `EventStream.openFile(Path)` or `RecordingFile`.

### Minimal Lifecycle Example

~~~java
import jdk.jfr.consumer.EventStream;

try (EventStream stream = EventStream.openRepository()) {
    stream.onEvent("jdk.CPULoad", event -> {
        System.out.println(event.getEndTime());
    });
    stream.start(); // blocks the current thread, typically running until closed
}
~~~

This snippet is a **code fragment placed inside a method that handles IOException**; it does not create a recording that enables `jdk.CPULoad` on its own. If the repository does not contain the events being looked for, the callback may never run even though the syntax is valid.

## 4. Registering Callbacks and Starting Consumption

### 4.1. Receiving Only One Event Type

~~~java
stream.onEvent("jdk.GarbageCollection", event -> {
    System.out.println(event.getEndTime());
});
~~~

`onEvent(String, Consumer<RecordedEvent>)` filters by **full event name**. If the name does not match an event written to the repository, the callback receives no events. The snippet above requires an already opened `EventStream stream` variable and an appropriate handling context.

### 4.2. Receiving All Event Types

~~~java
stream.onEvent(event -> {
    System.out.println(event.getEventType().getName());
});
~~~

The single-argument form receives every event and can generate a very large processing volume. In production applications, prefer filtering by event name, avoid printing every event continuously, and apply rate limiting/logging controls.

### 4.3. Registering onFlush and onError

~~~java
stream.onFlush(() -> {
    // Metrics can be aggregated when a flush batch completes.
});
stream.onError(error -> {
    System.err.println("JFR stream error: " + error);
});
~~~

`onFlush(Runnable)` runs when a flush cycle completes, which is useful for aggregating batch statistics. `onError(Consumer<Throwable>)` handles errors arising in callbacks; if no handler is registered, by default exceptions may be printed with a stack trace to stderr. In production operational code, serious errors must have a clear reporting and shutdown strategy, rather than logging and ignoring everything.

### 4.4. start() or startAsync()?

| Method | Behavior | When to Use |
|---|---|---|
| `start()` | Processes callbacks on the **current thread** and blocks at the call | Dedicated worker thread for the stream |
| `startAsync()` | Starts processing on another thread and returns so the caller can continue | Application needs to generate work while receiving events |
| `awaitTermination()` | Waits until callbacks complete, the stream closes, or the thread is interrupted per the API contract | Synchronizing termination |
| `awaitTermination(Duration)` | Limits the wait duration | Shutdown with timeout |
| `close()` | Closes the stream and releases resources | Explicit stop path or try-with-resources |

**Important:** `close()` does not guarantee that all callbacks have completed before it returns. If the application needs to guarantee that a dataset has finished processing, it must design its own synchronization, completion conditions, and error handling.

### 4.5. When Callbacks Must Be Registered

Configure `onEvent`, `onFlush`, `onError`, `setStartTime`, and stream options **before calling `start()/startAsync()`**. Time-bounding configurations such as `setStartTime` and `setEndTime` must be set before the stream starts.

Readable pattern:

~~~java
try (EventStream stream = EventStream.openRepository()) {
    stream.onEvent("demo.MyEvent", event -> process(event));
    stream.onError(error -> report(error));
    stream.startAsync();
    // Run other work; then close the stream at the appropriate time.
}
~~~

This snippet is **illustrative**: `process` and `report` must be defined. If the `try` block exits immediately after `startAsync()`, the stream will be closed too early and may not have received any events yet. In a real live program, you must keep the stream alive as long as observation is needed.

## 5. Reading from the Next Flushed Event by Default

The `EventStream.openRepository()` documentation states clearly: **by default, the stream starts with the next event flushed by Flight Recorder**, rather than automatically replaying the entire repository history since JVM startup.

This implies:

- An event that occurred before reading began but falls outside the default starting boundary may not be received by the callback.
- For live monitoring, the “from next flushed” behavior is usually appropriate: there is no need to scan old history.
- If you need to read older data **that is still retained in the repository**, you can call `stream.setStartTime(Instant)` **before `start()`**.
- `setStartTime(Instant.EPOCH)` is not a promise to recover every event since the JVM was created. Older chunks may already have been deleted by retention policies or never written to disk.
- `setEndTime(Instant)` can specify when the stream ends according to event timestamps.

Example of choosing a timestamp:

~~~java
import java.time.Instant;
import java.time.Duration;

Instant since = Instant.now().minus(Duration.ofMinutes(1));
stream.setStartTime(since);
~~~

This snippet illustrates usage when the `stream` variable is already open and not yet started. Depending on the actual repository, you may receive some events from the past minute or none at all. Using `Instant.EPOCH` to request the earliest possible data in the repository increases reading overhead if historical data is large.

### Batch Ordering and Event Timing

JFR delivers events to the stream **in batches**. Within a batch, events are ordered by end time; however, events across different batches are not guaranteed to form a strictly global chronological sequence. The API provides `setOrdered(boolean)` to adjust sorting, at the possible cost of performance.

Do not rely on callback arrival order as absolute proof of action ordering across multiple threads. When sequence analysis is needed, record the **timestamp**, event type, and appropriate identifying fields.

## 6. Complete Java 17+ Example: Opening the Current JVM Repository

The example below demonstrates the exact core of this lesson:

1. Create a **disk-based JFR recording** in the current JVM.
2. Enable a **custom JFR event** with an explicit name.
3. Open a stream using the **zero-argument `EventStream.openRepository()`**.
4. Register callbacks and start asynchronous reading.
5. Emit a custom event, wait for a bounded duration, and read data from `RecordedEvent`.
6. Close the stream and recording with proper lifecycle management.

Create the file **`CurrentJvmRepositoryDemo.java`**:

~~~java
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.EventStream;

import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class CurrentJvmRepositoryDemo {

    @Name("demo.CurrentPulse")
    @Label("Current JVM Pulse")
    static class Pulse extends Event {
        @Label("Sequence")
        int sequence;
    }

    public static void main(String[] args) throws Exception {
        CountDownLatch received = new CountDownLatch(1);
        AtomicInteger observedSequence = new AtomicInteger(-1);

        try (Recording recording = new Recording()) {
            recording.setName("local-jfr-demo");
            recording.setToDisk(true);
            recording.enable(Pulse.class)
                    .withThreshold(Duration.ZERO)
                    .withoutStackTrace();
            recording.start();

            try (EventStream stream = EventStream.openRepository()) {
                stream.onEvent("demo.CurrentPulse", event -> {
                    int value = event.getInt("sequence");
                    if (value == 42) {
                        observedSequence.set(value);
                        received.countDown();
                    }
                });

                stream.onError(error ->
                        System.err.println(
                                "JFR stream error: " + error
                        )
                );

                stream.startAsync();

                Pulse pulse = new Pulse();
                pulse.sequence = 42;
                pulse.commit();

                boolean delivered =
                        received.await(15, TimeUnit.SECONDS);

                System.out.println("repository-opened=true");
                System.out.println(
                        "recording-to-disk=" + recording.isToDisk()
                );
                System.out.println("event-committed=true");
                System.out.println("event-received=" + delivered);
                if (delivered) {
                    System.out.println(
                            "sequence=" + observedSequence.get()
                    );
                }
            }

            recording.stop();
        }
    }
}
~~~

Run with JDK 17 or newer (with JFR available):

~~~bash
javac --release 17 CurrentJvmRepositoryDemo.java
java CurrentJvmRepositoryDemo
~~~

**Sample output when the event is flushed and received by the callback within 15 seconds:**

~~~text
repository-opened=true
recording-to-disk=true
event-committed=true
event-received=true
sequence=42
~~~

**This is conditional output, not a guarantee of flush timing.** On a very slow JVM, under restricted JFR configuration, or when the repository has issues, waiting may time out after 15 seconds. If the callback is not invoked before the timeout, the program prints:

~~~text
repository-opened=true
recording-to-disk=true
event-committed=true
event-received=false
~~~

There is no `sequence=42` line in this case. That reflects an **observation timeout**, not proof that `pulse.commit()` failed; the event may still be buffered/not flushed in time, or there may be a configuration issue. If an I/O or JFR error occurs, the program may throw an exception or print a message to stderr instead of either normal output.

### Why Does the Example Have Two try-with-resources Blocks?

- `Recording` manages **emitting/recording** events. We enable `disk=true` and the `demo.CurrentPulse` event so the repository has data.
- `EventStream` only **reads** the repository. It does not need to know the recording name and does not hold the `Pulse` object after `commit()`.
- `EventStream` is closed at the end of the inner block to stop the consumer; afterwards, the recording is stopped and closed.
- No `.jfr` file is created because the task is **live streaming within the same JVM**, not dumping a recording to a file.

### Why Use CountDownLatch and AtomicInteger?

Callbacks execute on a thread created by `startAsync()`, which is different from the `main` thread. `CountDownLatch` lets the main thread wait with a timeout; `AtomicInteger` safely exchanges the sequence number between threads. If you keep a direct reference to `RecordedEvent` for use after the callback, see `setReuse(false)` in a later section; in this example, the callback reads the data immediately and stores an integer.

### Why Not Print Timestamps, Chunk Counts, or Specific Latencies?

Those numbers depend on flush cadence, machine load, event selection, and scheduling. Inventing a stdout line with fixed timestamps would be misleading. The example uses a fixed custom event `sequence=42` so learners focus on reading **data from an event that has been committed and flushed**.

## 7. Three Most Commonly Confused Factory Methods

`EventStream` has three important stream-creation methods:

| Factory | Data Source | Semantics |
|---|---|---|
| `EventStream.openRepository()` | Repository of the **current JVM** | Live reading, starting by default from the next flushed event |
| `EventStream.openRepository(Path directory)` | A **specified disk repository** | Reads a repository by path; open only trusted repositories |
| `EventStream.openFile(Path file)` | An **existing `.jfr` recording file** | Reads a file; starts by default from the first event in the file |

### Do Not Substitute openRepository with openFile

If a dump file already exists at a path:

~~~java
import java.nio.file.Path;
import jdk.jfr.consumer.EventStream;

try (EventStream stream =
        EventStream.openFile(Path.of("capture.jfr"))) {
    stream.onEvent(event ->
            System.out.println(event.getEventType().getName())
    );
    stream.start();
}
~~~

This is an illustrative snippet inside a method that handles `IOException`, running when the file exists and is valid. It is suitable for analyzing **completed/exported data**. Conversely, `openRepository()` is used when you need batches of data from the current JVM without knowing dump file names.

### openRepository(Path) Is Not Equivalent to a .jfr File

~~~java
EventStream stream =
        EventStream.openRepository(Path.of("/var/tmp/jfr-repo"));
~~~

The snippet above requires handling `IOException` and importing `Path` and `EventStream`. `Path` must point to a **JFR repository directory**, not a `.jfr` file. The API recommends opening only **trusted repositories**, because reading untrusted data poses security and application stability risks. Do not infer repository directory structure from arbitrary filenames while a JVM is running.

## 8. When Should You Use RecordingStream Instead of EventStream.openRepository?

`RecordingStream` is a class that implements `EventStream`. It allows you to **both configure which events to collect and receive callbacks** within the same abstraction. If an application wants to monitor events of the **current JVM** and does not already have an active recording, this is usually the simpler choice.

Illustrative Java 17 example (place in a method handling `InterruptedException` if needed):

~~~java
import jdk.jfr.consumer.RecordingStream;
import java.time.Duration;

try (RecordingStream stream = new RecordingStream()) {
    stream.enable("jdk.CPULoad")
            .withPeriod(Duration.ofSeconds(1));
    stream.onEvent("jdk.CPULoad", event -> {
        System.out.println(event.getFloat("machineTotal"));
    });
    stream.startAsync();
    Thread.sleep(3_000);
}
~~~

This snippet is not a standalone program and **has no fixed stdout** because the number and values of `jdk.CPULoad` events depend on the JVM and machine. When the `try` block ends, the stream is closed. No separate explicit `Recording` is created.

**Choose the right tool:**

- Use **`EventStream.openRepository()`** when you want to **consume JFR events already being collected by another recording into the current JVM's repository**.
- Use **`RecordingStream`** when you want this stream itself to **manage collection**, enable event settings, and stream in one place.
- Use **`EventStream.openFile(Path)`** to read an existing `.jfr` file.
- For **another JVM or another container**, do not call `openRepository()` and expect it to attach automatically to that JVM. You need a different connection/access design, or to export/read files with appropriate permissions.

## 9. Stream Lifecycle: onFlush, onClose, onError, and Shutdown

### onFlush: Opportunity for Batch Processing

~~~java
stream.onFlush(() -> {
    // Publish aggregated metrics for the current batch.
});
~~~

JFR sends events in batches. The `onFlush` callback is well suited for collecting or publishing metrics at the end of a flush cycle. If an application needs to analyze event order, remember that **within a single batch**, events are sorted by end time, but there is no guarantee of strict global ordering across batches. If sorting is not needed, `setOrdered(false)` can reduce processing overhead.

### onError: Have a Handler to Receive Callback Errors

~~~java
stream.onError(error -> {
    System.err.println("Problem consuming JFR: " + error);
});
~~~

If an `onEvent` callback throws an unhandled exception, this handler may be invoked. Do not let callbacks perform long blocking work or operations that risk hanging, because that slows down the consumer; use a bounded queue and a separate worker if needed.

### onClose and Safe Termination

~~~java
stream.onClose(() -> {
    System.out.println("JFR event stream closed");
});
~~~

`onClose` is invoked when the stream closes, including when closing due to an error or termination condition. Avoid doing excessive work inside the handler. Closing a stream multiple times does not require cleaning up resources multiple times.

When using `startAsync()`, a typical shutdown strategy consists of: **stop generating monitoring demand → close the stream → wait for callbacks/separate workers to finish with a timeout**. Do not claim that `close()` synchronously waits for every callback to finish: the Java API explicitly states this **is not guaranteed**.

## 10. The RecordedEvent Reuse Pitfall

An error-prone detail: according to the Java 17 API, **by default, the same `RecordedEvent` object may be reused to represent multiple events**. If a callback stores an `event` reference into a list for later processing without changing configuration, the values referenced by that object may no longer represent the original event when processed later.

There are two options:

1. **Read/extract the needed data immediately inside the callback**, such as `getInt("sequence")` or `getEndTime()`, and store immutable types or values. This approach usually saves memory.
2. If you truly need to retain the `RecordedEvent` object after the callback finishes, call **`stream.setReuse(false)` before `start()`** to create a new object per event, accepting the extra allocation cost.

Example (illustrative):

~~~java
stream.setReuse(false);
stream.onEvent("demo.CurrentPulse", event -> {
    // Safe to retain the event reference for use after the callback.
    queue.offer(event);
});
~~~

`queue` must be a thread-safe structure defined in the application, with size limits and overload-handling policies. Calling `setReuse(false)` alone does not solve memory growth if the consumer receives more events than downstream can keep up with.

## 11. Event Processing and Concurrency: Avoiding Two Common Mistakes

### 11.1. Do Not Close the Stream Immediately After startAsync

**Wrong in intent, even though syntactically valid:**

~~~java
try (EventStream stream = EventStream.openRepository()) {
    stream.onEvent("demo.CurrentPulse", event ->
            System.out.println(event.getInt("sequence"))
    );
    stream.startAsync();
} // Closes immediately: gives the stream no time to receive a flush.
~~~

This is an illustrative snippet inside a method handling IOException. `startAsync()` returns immediately, so a short scope can close the stream before an event batch arrives. You must keep the stream alive during the observation period or use an appropriate wait/stop condition.

### 11.2. Do Not Read Runtime Data Without a Corresponding Recording or Event

**No callback guaranteed:**

~~~java
try (EventStream stream = EventStream.openRepository()) {
    stream.onEvent("my.company.MissingEvent", event ->
            System.out.println(event)
    );
    stream.start();
}
~~~

If no recording enables that event type, the program may wait forever. This is **not a bug in `openRepository()`**; there is simply no data matching that event name in the repository. Set a timeout or stop mechanism and ensure appropriate recording configuration.

### 11.3. Callbacks May Run on Another Thread

With `startAsync()`, callbacks do not run on `main`. Use `AtomicInteger`, `CountDownLatch`, a thread-safe queue, or appropriate synchronization primitives when passing data between threads. Avoid updating ordinary collections from multiple threads without synchronization.

### 11.4. Do Not Conclude Events Were Lost Just Because of a Timeout

The stream receives data once JFR has flushed enough for the consumer to see it. If an event was just `commit()`ted but not yet flushed within the wait window, a timeout **only means the caller has not observed the event yet**, not proof that the event disappeared permanently. Check recording status, disk write permissions, event settings, and flush cadence before drawing conclusions.

## 12. Open Only Trusted Repositories and Watch for Sensitive Data

JFR events can contain class names, threads, stack traces, I/O details, or application-defined custom fields. If events contain sensitive business data, streaming them to logging or metrics systems carries the same data exposure risks as exporting a `.jfr` file.

- Do not put secrets such as passwords, access tokens, or customer data into custom JFR events just for debugging.
- Do not open repositories of unknown origin with `openRepository(Path)`; Javadoc emphasizes **trusted disk repositories**.
- Do not manually modify, rename, delete, or move repository chunks actively used by the JVM.
- Avoid overly slow handlers, continuous allocations, or logging every event in high-load systems.
- When taking a snapshot for storage or sharing, use the dump API or `jcmd ... JFR.dump` instead of treating temporary repository files as a complete artifact.

For long-running applications, monitor memory/I/O overhead, configure retention policies for disk-based recordings, manage repository directory permissions, and plan shutdown strategies when stopping the service.

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Correct Approach |
|---|---|---|
| Thinking `openRepository()` creates a recording automatically | Required events are not recorded | Create a recording separately and enable events, or use `RecordingStream` |
| Thinking the zero-argument stream connects to any JVM on the machine | Reads wrong scope or sees no data | Understand it uses the **current JVM's repository** |
| Calling `start()` on main and expecting main to proceed immediately | Main is blocked | Use `startAsync()` or a dedicated thread |
| Calling `startAsync()` and immediately exiting `try` | Stream closes before receiving events | Keep the stream alive and wait with bounds |
| Registering the wrong event name | No callbacks received | Use the full event name published by JFR |
| Not enabling the event in the recording | Data does not exist in the repository | Configure `recording.enable(...)` properly |
| Using a `disk=false` recording while expecting the stream to read disk history | No corresponding disk data to read | Use `disk=true` for repository streaming |
| Assuming callbacks arrive immediately after `commit()` | Wrong conclusions when delays occur | Account for batch/flush cadence and timeouts |
| Wanting to replay all past events without setting start time | Reads from the next flushed event by default | Call `setStartTime(...)` before start if needed and data still exists |
| Treating callback order as absolute JVM-wide order | Incorrect across multiple batches/threads | Use timestamps and correlation IDs |
| Storing `RecordedEvent` references with default reuse | Objects may be reused | Extract data immediately or call `setReuse(false)` |
| Handler doing slow I/O on every event | Consumer falls behind | Aggregate, batch, and use bounded queues |
| Not closing the stream | Resource leaks or inability to shut down | `try-with-resources` or explicit close procedure |
| Treating `close()` as “all callbacks finished processing” | Downstream data may still be incomplete | Synchronize separately and wait with a timeout |
| Using `openFile(Path)` on a repository directory | Wrong data source | Use `openRepository(Path)` for repositories and `openFile(Path)` for files |
| Using `openRepository(Path)` with untrusted data | Data-processing security/stability risks | Open only trusted repositories with proper permissions |

## 14. Implementation Workflow in a Real Service

**Step 1 — Identify the requirement:** monitor events from the current JVM only, or read an already exported file? For live consumption from the repository, `openRepository()` is the right factory.

**Step 2 — Configure the event source:** ensure a disk-based recording is running with the required event types enabled. Do not substitute this step with merely opening a consumer.

**Step 3 — Open and register:** call `openRepository()`, attach `onEvent("fully.qualified.EventName", ...)`, `onError(...)`, and if needed `onFlush(...)` and `onClose(...)`.

**Step 4 — Choose the starting timestamp:** if you only want upcoming data, keep the default; if you want to replay data still retained in the repository, set `setStartTime(Instant)` before starting.

**Step 5 — Run the stream:** use `start()` on a dedicated thread or `startAsync()` when main needs to continue.

**Step 6 — Manage callbacks:** keep processing lightweight and avoid long blocking API calls; if handing off to another worker, use a bounded queue and account for reuse.

**Step 7 — Monitor operational issues:** log handler errors, monitor backlogs, avoid emitting more events than can be processed, and verify JFR event settings.

**Step 8 — Shut down:** close the stream, ensure callbacks/downstream finish per application policy, and then stop any application-owned recording if no longer needed.

### Testing Checklist

- Is JFR available and is a `disk=true` recording running?
- Are the events enabled, and are the names registered in `onEvent` exact?
- Is `start()/startAsync()` called **after registering callbacks**?
- Does `startAsync()` have enough time to receive flush batches?
- Can the no-event case stop via timeout or close?
- Is there an error handler to distinguish I/O errors, access permissions, and callback errors?
- Is data shared between callbacks and main safely synchronized?
- If storing `RecordedEvent` across callbacks, was `setReuse(false)` considered?
- Are resources closed when the application stops, even on exceptions?
- Are the repository and event data protected from unauthorized access?

## 15. Self-Check Questions

**Question 1.** Which JVM's data does `EventStream.openRepository()` open?

**Answer:** The current JVM executing the call. It does not connect to every Java process on the machine.

**Question 2.** If you only call `openRepository()` and `onEvent("demo.Pulse", ...)`, is the program guaranteed to receive events?

**Answer:** No. The `demo.Pulse` event must actually be enabled by a recording and written to the repository; the event must be flushed, and the stream must still be alive when the batch arrives.

**Question 3.** By default, does the stream replay the entire repository from JVM startup or start from the next flushed event?

**Answer:** From the **next flushed event**. If you need older data still stored on disk, you can set `setStartTime(...)` before starting.

**Question 4.** What is the fundamental difference between `start()` and `startAsync()`?

**Answer:** `start()` processes on the calling thread and blocks it; `startAsync()` runs on a separate thread so the caller continues. Both require closing the stream when finished.

**Question 5.** Why should you not exit `try-with-resources` immediately after `startAsync()`?

**Answer:** The stream may be closed before JFR flushes a new batch, causing the callback to receive no events at all.

**Question 6.** When you need to read an already dumped file `capture.jfr`, which factory should you use?

**Answer:** `EventStream.openFile(Path.of("capture.jfr"))`. `openRepository()` does not read named dump files.

**Question 7.** Why shouldn't a callback directly retain `RecordedEvent` under default reuse?

**Answer:** The Java API allows reusing the same `RecordedEvent` object across multiple events. You should extract needed data immediately or call `setReuse(false)` before starting if you must retain the event object.

**Question 8.** Can you conclude an event was lost simply because `CountDownLatch.await(15, SECONDS)` returned `false`?

**Answer:** No. That is an observation timeout; you must check flushing, event settings, recording state, I/O, and stream state before concluding.

**Question 9.** Does `close()` guarantee that all callbacks have completed before returning?

**Answer:** No. The API states that close may stop immediately or after a flush and **does not guarantee** all callbacks finish before returning. Design separate synchronization if needed.

**Question 10.** To both create a recording and stream events with a single API, what should you consider?

**Answer:** `jdk.jfr.consumer.RecordingStream`; it differs from `EventStream.openRepository()`, which opens a consumer for the current JVM's repository.

## 16. References

- [Oracle Java SE 17 — jdk.jfr.consumer.EventStream](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): `openRepository()`, `openRepository(Path)`, `openFile(Path)`, `onEvent`, `startAsync`, `awaitTermination`, `setReuse`, `setStartTime`, `onFlush`.
- [Oracle Java SE 17 — jdk.jfr.consumer.RecordingStream](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): how to enable a recording and receive events simultaneously on the current JVM.
- [Oracle Java SE 17 — jdk.jfr.Recording](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Recording.html): configuring `setToDisk`, `enable`, `start`, `stop`, `close`, and `dump`.
- [Oracle Java SE 17 — jdk.jfr.consumer.RecordedEvent](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): how to read recorded event fields.
- [Inside Java — JFR Event Stream](https://inside.java/2022/05/12/sip49/): examples distinguishing EventStream types in the JDK.
- [Oracle Java SE 26 — EventStream](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): verifying the API still exists in modern JDKs.

**Key takeaway:** **`EventStream.openRepository()` is a consumer for the current JVM's JFR repository, not a command to “enable a recording.”** Ensure an appropriate recording is writing events to disk, register callbacks before starting, understand flush/batch timing, manage the stream lifecycle, and use `openFile(Path)` only when you actually want to read an exported `.jfr` file.