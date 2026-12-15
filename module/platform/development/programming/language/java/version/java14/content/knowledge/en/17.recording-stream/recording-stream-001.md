# Creating an Event Stream from the Current JVM with RecordingStream

## Learning Objectives

`RecordingStream`, part of **JDK Flight Recorder (JFR)**, allows a Java program to **consume JFR events recorded in the currently running JVM** while the program is still active. You do not have to export a `.jfr` file and read it back after the application finishes. This forms the foundation for building continuous diagnostics, performance monitoring, anomaly detection, and tests that collect events.

After this lesson, you will be able to:

1. Understand the difference between `RecordingStream`, a regular JFR `Recording`, and reading a file with `RecordingFile`.
2. Create a new stream from the current JVM, enable the events to observe, register callbacks, start the stream, and close its lifecycle properly.
3. Use `startAsync()` and `CountDownLatch` to confirm that a **custom JFR event** actually reaches the consumer.
4. Distinguish custom events that the application calls `commit()` on from built-in JVM events such as `jdk.CPULoad`.
5. Identify risks: callbacks not having run yet, events filtered by threshold/period, callbacks throwing exceptions, retained resources growing, or environments that do not support JFR.
6. Know how to test without assuming instantaneous delivery speed or a fixed number of system events.

**Currency:** The JFR Event Streaming API, including `jdk.jfr.consumer.RecordingStream`, was officially introduced in **Java 14** (JEP 349) and remains available in modern Java. The examples use **JDK 17 or later**, do not require `--enable-preview`, and do not use legacy Java syntax or execution flags.

## 1. Where Does RecordingStream Actually Read Events From?

`RecordingStream` is a `final` class in the `jdk.jfr` module, package `jdk.jfr.consumer`. The constructor:

```java
RecordingStream stream = new RecordingStream();
```

creates **an event stream for the JVM of the very process executing the statement**. JFR events enabled and recorded in this JVM can be processed by the stream and dispatched to callbacks. Therefore, this is **in-process internal observation**, not a default connection to another JVM, not a log stream from `System.out`, and not a source-code analysis tool.

JFR records information as **events**, where each event has metadata describing its type and values such as timestamp, thread name, data fields, or stack trace (depending on configuration). Events can be emitted by the JVM, such as GC/CPU events, or created by the application itself via a subclass of `jdk.jfr.Event`.

High-level processing flow:

```text
Application + Current JVM
          |
          | Enabled and recorded JFR events
          v
  JFR recording/repository
          |
          v
    RecordingStream
          |
          | callback onEvent(...)
          v
  analysis / counting / alerting / testing
          |
          v
    close() when finished
```

**The word “streaming” does not mean synchronous, immediate execution on every `commit()` call.** Events are pushed through JFR's recording and data-processing mechanism; there can be latency due to buffers, chunks, flushing, and thread scheduling. Therefore, you need to wait a reasonable amount of time in tests and must not promise that every event is delivered at the exact instant it occurs.

## 2. Comparing Three Tools to Avoid Choosing the Wrong One

| Tool | What is it used for? | When to choose it |
| --- | --- | --- |
| `RecordingStream` | Create and consume a stream of JFR events in the **current JVM** | Continuous in-application observation, tests with callbacks |
| `Recording` | Control a JFR recording session, configure settings, and manage data lifecycle | When you want to manage a recording and save/extract data intentionally |
| `RecordingFile` | Read events from an **existing `.jfr` file** | Analyzing previously recorded results or offline processing |

All three are APIs in the JFR ecosystem, but **`RecordingStream()` does not take a file path**. If you start from an existing recording file, `RecordingFile` is more appropriate; if you need to consume events from the current process to react at runtime, use `RecordingStream`.

Other APIs support streaming from a repository or diagnosing an external JVM, but **the no-argument constructor of `RecordingStream` does not automatically connect to a remote JVM**. When the target is another application, you must explicitly design the appropriate process access, permissions, and data channel.

## 3. Sequence for Creating a Valid RecordingStream

Common steps:

1. Check whether the environment supports JFR with `FlightRecorder.isAvailable()` if you want a friendly error message. This is a **quick check** and does not guarantee every repository operation will succeed.
2. Create `new RecordingStream()` or `new RecordingStream(configuration)` when using an existing configuration.
3. Specify which events to record with `enable("jdk.CPULoad")` or `enable(MyEvent.class)`, and additionally configure threshold/period if that event type supports them.
4. Register a callback with `onEvent("event.Name", action)`. You can use `onEvent(action)` for all events, but filtering by name when you know the event type usually saves processing work.
5. Register `onError(action)` if you want to manage callback/stream errors explicitly.
6. Start with `startAsync()` if the calling thread needs to continue working, or `start()` if you accept **running synchronously and blocking** until the stream ends/is closed.
7. Proactively limit runtime, data retention, and call `close()`; use **try-with-resources** to ensure closing even if an exception occurs.

Sample snippet at the **method-body** level using a built-in JVM event:

```java
try (var stream = new jdk.jfr.consumer.RecordingStream()) {
    stream.enable("jdk.CPULoad")
          .withPeriod(java.time.Duration.ofSeconds(1));

    stream.onEvent("jdk.CPULoad", event -> {
        System.out.println("CPU event at: " + event.getStartTime());
    });

    stream.startAsync();
    Thread.sleep(3_000);
}
```

This snippet illustrates real JDK 17+ APIs; it needs to be placed inside a method that declares or handles `InterruptedException`. It **does not have fixed stdout**: the `jdk.CPULoad` event is a periodic event type that depends on JVM configuration, recording/flush scheduling, and the environment. Running for three seconds is **not** a guarantee that the callback will receive exactly three events.

In practice, `startAsync()` is the right choice when you do not want to block the main thread; the stream processes callbacks on **a separate thread**. Callbacks should be fast and avoid long blocking I/O or synchronization operations that risk stalling the event-processing thread.

## 4. Defining a Custom JFR Event to Verify the Pipeline

JFR allows applications to create structured events:

```java
@jdk.jfr.Name("lesson.Pulse")
@jdk.jfr.Label("Lesson pulse")
public static class Pulse extends jdk.jfr.Event {
    @jdk.jfr.Label("Message")
    public String message;
}
```

This is a **nested `static` class declaration**, which needs to be placed inside an enclosing class. `Pulse` is a custom event type; `@Name` sets the JFR name to `lesson.Pulse`, and the `message` field holds the payload.

An event instance can be recorded with:

```java
Pulse pulse = new Pulse();
pulse.message = "hello";
pulse.commit();
```

`commit()` hands the data over to the JFR recording system **if the event is enabled and satisfies recording conditions**. Calling `commit()` **does not mean the callback has already finished running**. If the stream has not actually started reading or the event was filtered out, you cannot deduce that the consumer definitely received it. Therefore, the full example below **enables the event, loops to emit several events within a bounded deadline, and waits for a callback signal**, rather than calling `commit()` once and checking immediately.

You do not need to call `begin()`/`end()` for a simple instantaneous event example. For an event measuring a span of work, you can use `begin()`/`end()` followed by `commit()`; in that case, the duration threshold is especially important.

## 5. Complete Java 17+ Example: Creating a Stream from the Current JVM and Receiving an Event

Save as **`CurrentJvmRecordingStreamDemo.java`**:

```java
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import jdk.jfr.Event;
import jdk.jfr.FlightRecorder;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.consumer.RecordingStream;

public final class CurrentJvmRecordingStreamDemo {
    private CurrentJvmRecordingStreamDemo() {
    }

    @Name("lesson.Pulse")
    @Label("Lesson pulse")
    public static class Pulse extends Event {
        @Label("Message")
        public String message;
    }

    public static void main(String[] args)
            throws InterruptedException {

        if (!FlightRecorder.isAvailable()) {
            throw new IllegalStateException(
                    "JFR is not available in this JVM");
        }

        CountDownLatch received = new CountDownLatch(1);
        AtomicReference<String> observed = new AtomicReference<>();

        try (RecordingStream stream = new RecordingStream()) {
            // Limit retention in the stream's JFR repository.
            stream.setMaxAge(Duration.ofMinutes(1));

            // Enable our custom event without a duration threshold.
            stream.enable(Pulse.class).withoutThreshold();

            // Register callback before starting the stream.
            stream.onEvent("lesson.Pulse", event -> {
                String text = event.getString("message");
                if ("hello".equals(text)) {
                    observed.compareAndSet(null, text);
                    received.countDown();
                }
            });

            stream.onError(error -> error.printStackTrace(System.err));
            stream.startAsync();

            // startAsync() is asynchronous. Send several bounded
            // events so a startup/flush delay does not lose the test.
            long deadline = System.nanoTime()
                    + Duration.ofSeconds(20).toNanos();

            do {
                Pulse pulse = new Pulse();
                pulse.message = "hello";
                pulse.commit();

                if (received.await(250, TimeUnit.MILLISECONDS)) {
                    break;
                }
            } while (System.nanoTime() < deadline);

            if (received.getCount() != 0) {
                throw new IllegalStateException(
                        "No matching JFR event within deadline");
            }

            if (!"hello".equals(observed.get())) {
                throw new AssertionError("Unexpected event payload");
            }

            System.out.println("received=" + observed.get());
        }

        System.out.println("streamClosed=true");
    }
}
```

**Compile and run:**

```bash
javac --release 17 CurrentJvmRecordingStreamDemo.java
java CurrentJvmRecordingStreamDemo
```

**Expected stdout when JFR is available and the callback receives the event within the deadline:**

```text
received=hello
streamClosed=true
```

This is the **expected output for a successful case**, not a guarantee across every JVM and every load condition. If JFR is not built in, the repository is inaccessible, or the event does not arrive before the deadline, the program **reports an error explicitly** instead of faking a passing result. In particular, the 20-second deadline is only a test bound; it does not prove that JFR has fixed latency or guarantees event delivery in every environment.

### Step-by-Step Walkthrough

1. `FlightRecorder.isAvailable()` performs a quick check that the JVM supports JFR; it does not replace error handling that may occur when the constructor needs to create a repository.
2. `new RecordingStream()` creates an event stream for the **JVM running the example**, without needing another process's PID and without a `.jfr` path.
3. `setMaxAge(Duration.ofMinutes(1))` sets an age limit for data retained in the stream's recording/repository, avoiding unbounded retention when a monitor runs for a long time. In real systems, you should also consider `setMaxSize(...)` according to allowed resources.
4. `enable(Pulse.class).withoutThreshold()` enables the custom event type. `withoutThreshold()` removes the minimum duration condition, fitting very short events. This configuration is necessary when you do not want events dropped due to a time threshold.
5. `onEvent("lesson.Pulse", ...)` registers the consumer before calling `startAsync()`. The callback receives a `RecordedEvent` and uses `getString("message")` to read the recorded field.
6. `CountDownLatch` counts down to 0 after the callback sees the `"hello"` payload. `AtomicReference` safely passes the value across the two threads with proper synchronization; when the main thread resumes after `await`, it verifies the payload actually received.
7. `startAsync()` starts event processing on a separate thread. The main thread **does not block at the start call**, so it can emit events using `Pulse.commit()`.
8. The loop bounds both the wait intervals and the overall duration, reducing the risk of emitting events **before the stream is ready** or checking **before data is flushed**. It also avoids a tight busy-wait loop.
9. If time expires without the callback receiving the event, the program throws `IllegalStateException`. This is a **real test failure**, and should not be “fixed” by always printing `PASS`.
10. When exiting the `try-with-resources` block, `close()` is called to close the stream and release resources. The line `streamClosed=true` is only printed after the resource-management block finishes normally.

This example does not print every event inside the callback, because when and how many times the callback runs can vary. Instead, the program only prints the value confirmed as received. This is how to produce **predictable test stdout** even though event delivery is asynchronous.

## 6. Using Built-in JVM Events Instead of Custom Events

An observability application often does not emit its own events, but enables built-in JVM event types. For example:

| JFR Event | What is observed | Notes |
| --- | --- | --- |
| `jdk.CPULoad` | Periodic CPU usage information | Periodic event; sampling/recording interval depends on configuration and runtime |
| `jdk.GarbageCollection` | A GC pause/cycle activity | Appears only when corresponding GC activity occurs and the event is recorded |
| `jdk.ThreadSleep` | Sleep operations per threshold/configuration | Can be filtered out when duration is below threshold |
| `jdk.SocketRead`, `jdk.SocketWrite` | JVM network I/O operations | May contain application details; restrict permissions and collected data |
| `jdk.ExceptionThrown` | Exceptions recorded when this event type is enabled | Can generate high data volume/overhead; should not be enabled unconditionally in production |

Event names, fields, and options may vary across JDK distributions/versions; inspect the runtime's **`EventType`/metadata** when integrating a durable system. Do not claim that every JVM emits those events continuously.

A valid Java snippet inside a method (must handle `InterruptedException`):

```java
try (var rs = new jdk.jfr.consumer.RecordingStream()) {
    rs.setMaxAge(java.time.Duration.ofMinutes(5));

    rs.enable("jdk.GarbageCollection");
    rs.onEvent("jdk.GarbageCollection", event ->
            System.out.println("GC at " + event.getStartTime()));

    rs.startAsync();
    Thread.sleep(5_000);
}
```

This snippet may **print zero GC lines** if no recorded GC event occurs during the test window. Do not try to force `System.gc()` to assume a fixed number of GC events: that call is a request to the JVM, not a guarantee that GC happens immediately.

If you are interested in periodic observation, `jdk.CPULoad` with `withPeriod(Duration.ofSeconds(1))` is usually easier to observe in a sufficiently long experiment, but **do not treat the number of event lines as exact expected output**.

## 7. start(), startAsync(), close(), and Lifecycle

| API | Behavior | Notes |
| --- | --- | --- |
| `new RecordingStream()` | Creates a stream for the current JVM | May fail if JFR/repository is unavailable |
| `new RecordingStream(Configuration)` | Creates a stream with settings from a JFR configuration | Suitable when an existing JFR profile/default is available |
| `enable(...)` | Enables an event type for recording and returns `EventSettings` | Can configure threshold/period |
| `onEvent(name, callback)` | Registers an action when an event with that name is dispatched | Should be registered before starting |
| `start()` | Processes callbacks **on the current thread**, may block | Needs an external close/stop mechanism if long-running |
| `startAsync()` | Processes callbacks on a **separate thread** | Main thread can continue; must keep the stream alive long enough |
| `close()` | Closes the stream and releases resources | Use `try-with-resources` whenever possible |
| `awaitTermination(...)` | Waits for the stream to terminate/close or until the wait limit | Does not mean the stream stops itself after timeout |
| `setMaxAge(...)`, `setMaxSize(...)` | Limits age/size of retained data | Should be considered for long-lived monitors |
| `onError(...)` | Registers handling for exceptions from the stream/actions | Do not let the handler itself throw unhandled errors |

### start() Blocks the Main Thread

```java
try (var rs = new jdk.jfr.consumer.RecordingStream()) {
    rs.enable("jdk.CPULoad")
      .withPeriod(java.time.Duration.ofSeconds(1));
    rs.onEvent("jdk.CPULoad", event -> {
        System.out.println(event.getStartTime());
    });
    rs.start(); // Blocks this thread while the stream remains active.
}
```

This snippet is **only for explaining semantics** and should not be run as-is in a test that needs to finish quickly: without a close mechanism or time limit, `start()` can keep waiting indefinitely. `startAsync()` is usually suitable for examples inside an application that still needs to perform other work.

### Do Not Close Immediately After startAsync()

An easy way to miss events:

```java
try (var rs = new jdk.jfr.consumer.RecordingStream()) {
    rs.onEvent("jdk.CPULoad", System.out::println);
    rs.startAsync();
}
// The stream was closed before there was enough time to deliver events.
```

The snippet above **compiles**, yet does not guarantee receiving any events. Keep the stream alive until the verification condition is met, the observation work completes, or a reasonable deadline expires. You can use `CountDownLatch`, `awaitTermination` depending on context, or application lifecycle; you should not use a fixed `Thread.sleep` as an absolute synchronization guarantee.

## 8. EventSettings: Enabling an Event Does Not Guarantee Receiving It

`rs.enable("event.Name")` configures that the event is **allowed to be recorded**. To actually be delivered to the consumer, additional conditions must hold:

- **The event must actually occur.** Enabling `jdk.GarbageCollection` does not cause a GC cycle to happen.
- **Threshold:** for duration-based events, a threshold can filter out events that are too short. `withoutThreshold()` removes the threshold; `withThreshold(Duration.ofMillis(...))` sets a new one.
- **Period:** periodic events such as `jdk.CPULoad` can use `withPeriod(Duration.ofSeconds(1))`, though actual emission timing is still influenced by the runtime.
- **Start timing:** if an event happens and finishes before the stream/recording is ready, the callback will not necessarily receive it.
- **Non-instantaneous delivery:** JFR uses buffering/flushing; the callback may run after `commit()`.
- **Configuration, JDK, and environment:** the event may not exist in the runtime, may have different settings, or may be restricted by permissions/resources.

Example checking payload collection optimization at the source:

```java
Pulse event = new Pulse();
if (event.shouldCommit()) {
    event.message = "small payload";
    event.commit();
}
```

`shouldCommit()` is useful when constructing the payload is expensive; it checks the enabled state and threshold at the time of invocation. This is an illustrative snippet assuming class `Pulse` is declared as in Section 4, not a standalone program. For verification tests, the pattern of repeating `commit()` within a deadline reduces the risk of missing the first event.

## 9. Where Do Callbacks Run and What Should They Do?

With `startAsync()`, the API executes callbacks on **a dedicated processing thread**. Therefore you need to think about thread safety:

- Do not automatically assume fields on the main thread will see new values assigned by a callback without synchronization. Use `CountDownLatch`, `AtomicReference`, `volatile`, or appropriate concurrency constructs.
- Avoid slow or blocking work inside a callback, such as synchronous network service calls or writing large amounts of logs. A slow callback can increase latency and the backlog of pending events.
- Do not let exceptions from callbacks go ignored. `onError` can log or forward errors to an observability system; a callback failure does not mean the caller received the exception directly on the main thread.
- Prefer `onEvent("jdk.CPULoad", action)` over a catch-all callback if you only care about one type; this can reduce unnecessary filtering overhead.
- If you push data onto a queue for processing outside the callback, set size bounds, a rejection/drop policy, and measure latency. **Do not** retain unbounded event data in RAM.
- If using `setReuse(true)` on the corresponding API, do not hold references to `RecordedEvent` past the callback; the event object may be reused. If you want to retain data longer, copy the needed fields into a separate value.

The example in this lesson keeps the callback very short: it only reads `message`, updates `AtomicReference`, and signals `CountDownLatch`. It neither prints every event nor retains the `RecordedEvent` object long-term.

## 10. Resource Management and Data Safety

JFR collects information that may include file paths, commands/programs, network endpoints, or application-specific details. Custom events may inadvertently contain sensitive data such as tokens or user information.

**Guidelines for running in production:**

1. Enable only **the event types and fields needed for a clear purpose**; do not enable all events and print full payloads unnecessarily.
2. For high-frequency events, consider threshold, period, and observation window; monitor CPU/I/O and memory overhead.
3. Configure `setMaxAge` and/or `setMaxSize` if the recording can live long. These limits control data stored in the repository; they **do not automatically bound** collections or queues your application builds itself.
4. Close the stream on time with `try-with-resources` or an explicit shutdown mechanism. Do not leave a stream alive forever just because you called `startAsync()`.
5. Export required data in accordance with security policies, log-access restrictions, and retention rules.
6. Do not treat an event stream as an **exactly-once delivery mechanism** or a mandatory business event bus: it is an observability/diagnostics channel; latency, buffers, and configuration affect consumed events.

## 11. Common Mistakes and Fixes

### Mistake A — Thinking RecordingStream Opens a `.jfr` File

`new RecordingStream()` creates a stream for the current JVM. Reading an existing `.jfr` file requires the `RecordingFile` API; dumping a live recording requires the appropriate API/configuration—do not assume the no-argument constructor automatically reads files in a directory.

### Mistake B — Enabling an Event Without Registering a Callback or Forgetting to Start

`enable(...)` only decides that the event is enabled in the recording; to consume it you need `onEvent(...)` and `start()`/`startAsync()`. Conversely, having only `onEvent(...)` while the event is disabled or never occurs may yield nothing.

### Mistake C — Closing the Stream Too Early

`startAsync()` returns before callbacks necessarily run. A `try-with-resources` block that exits immediately afterward can close the stream too early. Use an appropriate wait condition and deadline so tests do not hang forever.

### Mistake D — Waiting for start() to Finish Before Emitting Events on the Same Thread

`start()` executes synchronously and can block. If the same thread is supposed to emit events **after** `start()`, the emission part may never execute. Use `startAsync()` or a separate producer thread.

### Mistake E — Assuming Callbacks Deliver Events Immediately

Finishing `commit()` on an event does not mean the callback has run; do not test with `received.get()` right after `commit()` if the two threads are not synchronized. Use a latch/future with a timeout and handle the case where nothing arrives.

### Mistake F — Callback Accessing a Non-Existent Field

`recordedEvent.getString("fieldName")` can throw an exception if the field does not exist or has an incompatible type. For custom events, keep field names consistent; for built-in events, check metadata or `hasField(...)` before reading uncertain fields.

### Mistake G — Enabling Every Event Type in Production

Some events have significant overhead and data volume. Do not blindly configure all events with a threshold of 0 without evaluating resource impact, privacy, and analytical need.

### Mistake H — Not Handling Stream Errors

`RecordingStream` can throw `IllegalStateException` if Flight Recorder cannot be initialized, or if a callback encounters an error. Establish an appropriate error-handling strategy; do not rely solely on stdout to conclude that the stream is working.

## 12. Verification Checklist

| Item to Check | How to Verify | Expectation |
| --- | --- | --- |
| JVM supports JFR | `FlightRecorder.isAvailable()` | `true` on supported and properly configured JDK |
| Correct source JVM | Create `new RecordingStream()` directly inside the app | Receives data from the running JVM, does not auto-connect remotely |
| Event enabled | `enable(Pulse.class).withoutThreshold()` | Custom event can be recorded |
| Callback registered | `onEvent("lesson.Pulse", ...)` before start | Consumer receives the matching event name |
| Processing thread started | `startAsync()` | Main thread continues, callback runs asynchronously |
| Event emitted | Create `Pulse` and call `commit()` | Source event exists for JFR to record |
| Consumer confirmed | `CountDownLatch` + payload check | Never print PASS before receiving |
| Controlled shutdown | Deadline and try-with-resources | Never waits forever; `close()` is called |
| Test output | The two lines in Section 5 | Only when receive and close conditions succeed |
| Production | Configure retention, event selection, callback | No unbounded storage or uncontrolled overhead |

For built-in JVM events, instead of counting a fixed number of lines, test the **metadata/shape** of actual events and specific run conditions. If no event arrives in the observation window, distinguish among “not emitted”, “filtered out”, “not yet flushed”, and “not supported”.

## 13. Practice Exercises

**Exercise 1 — Stream from the current JVM:** Create `@Name("lesson.OrderProcessed")` for a class `OrderProcessed extends Event` with two fields `String orderType` and `long amount`. Create a `RecordingStream`, enable this event type, register `onEvent("lesson.OrderProcessed", ...)`, then start async and commit several events yourself. Count received callbacks with `AtomicInteger`; verify at least one event has the `orderType` you emitted.

**Exercise 2 — Built-in event:** Enable `jdk.CPULoad` every second and print `getStartTime()` for 5–10 seconds. Explain why the line count and callback timestamps are **not fixed** across runs. Record only observed results without claiming there are exactly 5 or 10 events.

**Exercise 3 — Lifecycle bug:** Try a version that calls `startAsync()` and exits `try` immediately; compare it with a version using `CountDownLatch`. Explain why the difference can depend on flush speed and thread scheduling.

**Exercise 4 — Blocking callback:** Intentionally put `Thread.sleep(500)` inside the callback in a test environment, emit many events, and observe the delay. Then remove `sleep` and only push short data to a bounded queue. Explain the impact on consumption throughput and the risk of data backlog.

**Exercise 5 — Handling failures:** Set a short timeout on the latch. If no event arrives, fail the test with configuration details; do not change the test to “always PASS”. Emphasize distinguishing **no source event** from **event not yet received via stream**.

**Completion criteria:** You have proven an event from the **current JVM** reached the callback via `RecordingStream`, explained the roles of `enable`, `onEvent`, `startAsync`, and `close`, and designed a test with synchronization/timeouts rather than relying on lucky timing.

## Official Documentation

- [Oracle JDK 26 — RecordingStream API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): latest description of current JVM, constructors, settings, callbacks, and lifecycle.
- [Oracle JDK 17 — RecordingStream API](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): APIs appearing in the Java 17+ programs in this lesson.
- [Oracle JDK 17 — Event API](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Event.html): subclassing, `commit`, `isEnabled`, `shouldCommit`.
- [Oracle JDK 17 — RecordedEvent API](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): metadata, timestamps, and fields of recorded events.
- [OpenJDK JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349): API added in Java 14.
- [dev.java — Configuring the JDK Flight Recorder](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/configure/): how to select events, thresholds, periods, and configure JFR.

**Takeaway:** `new RecordingStream()` is the starting point for **JFR events from the current JVM**. To receive events, you must enable the right types, register callbacks, start the stream, and keep it alive long enough. For safe code, manage resources, bound retained data, synchronize callbacks, and verify results without assuming streaming is instantaneous.