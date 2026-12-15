# Closing `RecordingStream` with `try-with-resources`

## 1. The Problem: Why Do You Need to Close `RecordingStream`?

`jdk.jfr.consumer.RecordingStream` is a **Java Flight Recorder (JFR)** API that lets an application receive events emitted in the **current JVM**. A recording stream can collect and deliver events such as CPU usage, garbage collection, I/O operations, or application-defined custom events to callbacks.

It is a **lifecycle-managed resource**: while active, the stream can be tied to JFR recording and data-consumption machinery, an event-processing thread, and JVM buffers/resources. Therefore, an application **must close the stream when it is no longer needed**.

`RecordingStream` implements `AutoCloseable` (also via `EventStream`), so the standard management pattern is:

```java
try (RecordingStream stream = new RecordingStream()) {
    // Configure the stream, register callbacks, and start receiving events.
}
// Exiting the block: Java automatically calls stream.close().
```

This is an **illustrative code pattern**, not a standalone runnable program since imports are omitted and the stream is not started. The core idea: **even if a statement inside the `try` block throws an exception, Java still calls `close()` on resources that were successfully created**. This reduces the risk of leaving a stream running unintentionally.

**Version scope:** `RecordingStream` appeared in Java 14 and continues to be provided in Java 17, 21, and newer JDKs. `try-with-resources` is long-established Java syntax; this lesson focuses on current best practices without relying on preview flags or deprecated APIs.

## 2. `AutoCloseable` and the Automatic Closing Mechanism

`RecordingStream` has a type signature like the following (details omitted):

```java
public final class RecordingStream implements AutoCloseable, EventStream {
    // API methods provided by the JDK.
}
```

This snippet is **only to describe the API**, not to define your own `RecordingStream` class replacing the JDK's.

`AutoCloseable` provides the `close()` protocol. With the syntax:

```java
try (RecordingStream stream = new RecordingStream()) {
    stream.startAsync();
    System.out.println("Stream started");
}
```

Java executes the following semantics:

1. Initialize the resource variable `stream`.
2. Execute the `try` block body.
3. Upon exiting the block, **automatically invoke `stream.close()`** before moving to statements after the block.
4. If the `try` body throws an exception, the resource is still closed while exiting the block; the primary exception continues propagating if uncaught.

This differs from merely writing:

```java
RecordingStream stream = new RecordingStream();
stream.startAsync();
// If a subsequent statement throws an error without finally,
// stream.close() may never be called.
```

A manual `try/finally` approach is also valid, yet `try-with-resources` is usually **shorter, clarifies resource ownership, and is harder to forget**.

### Java 9+ Syntax When the Resource Is Already Declared

You can declare the variable beforehand and put it in the resource list, provided that variable is **final or effectively final**:

```java
RecordingStream stream = new RecordingStream();
try (stream) {
    stream.startAsync();
}
// From here on, stream is closed, even though the Java variable remains in scope.
```

This usage appears in the **verification program** in Section 5 to illustrate post-close state. In typical application code, prefer declaring the resource **directly inside the `try (...)` header** if you do not need to keep the variable name outside.

**Do not confuse a variable remaining in scope with the stream remaining alive:** after the `try` block finishes, calling `startAsync()` again on the closed stream throws `IllegalStateException`.

## 3. How `start()` and `startAsync()` Affect `try-with-resources`

`RecordingStream` has two common startup methods, both available in Java 17+.

| Method | Execution Mode | Meaning with `try-with-resources` |
| --- | --- | --- |
| `start()` | Processes callbacks on the **calling thread** and **blocks** while the stream runs | Execution does not leave the `try` block just because `start()` was called; another close/stop condition is needed |
| `startAsync()` | Starts processing on a **separate thread**, returning control to the calling thread | Fits a work scope with a clear start and end; closes automatically when the scope ends |

*Asynchronous* example:

```java
import java.time.Duration;
import jdk.jfr.consumer.RecordingStream;

try (RecordingStream stream = new RecordingStream()) {
    stream.enable("jdk.CPULoad")
            .withPeriod(Duration.ofSeconds(1));
    stream.onEvent("jdk.CPULoad", event -> {
        // Process received CPU sample.
    });

    stream.startAsync();

    // Calling thread continues running until the end of the try block.
}
```

This is an **illustrative snippet**, which must be placed inside an appropriate method. `close()` is called automatically upon exiting the block, even if no CPU events were received yet. **There is no guarantee** that a brief `try` block will receive a periodic event; delivery depends on emission timing, period, configuration, and scheduling.

With `start()`:

```java
try (RecordingStream stream = new RecordingStream()) {
    stream.onEvent(System.out::println);
    stream.start(); // Blocks here until the stream ends.
}
```

This code is also **valid** inside a complete method, but it is not a “reach `}` and auto-exit” pattern. Since `start()` can keep blocking, closing via `try-with-resources` happens **only after `start()` returns or throws an exception**. If active stopping is needed, design a termination signal, deadline, or mechanism to call `close()` from elsewhere. Avoid placing `start()` directly on an HTTP request-handling thread without an appropriate stop mechanism.

## 4. Registering Callbacks and Setting Resource Ownership Boundaries

A clean sequence is typically:

1. Create `RecordingStream` in the `try` resource header.
2. Select event types with `enable(...)` or turn off unneeded ones.
3. Register callbacks with `onEvent(...)` and an error handler with `onError(...)` if appropriate.
4. Call `startAsync()`.
5. Perform the work to be observed while the stream is alive.
6. Exit the `try` scope so `close()` is called automatically.

Example:

```java
try (RecordingStream stream = new RecordingStream()) {
    stream.enable("jdk.CPULoad")
            .withPeriod(Duration.ofSeconds(1));

    stream.onEvent("jdk.CPULoad", event -> {
        double machine = event.getDouble("machineTotal");
        // Forward machine metric to an observability system in a controlled way.
    });

    stream.onError(error -> {
        System.err.println("JFR callback failed: " + error);
    });

    stream.startAsync();
    Thread.sleep(2_500);
}
```

This snippet illustrates **configuration and a bounded lifetime**; it must sit inside a method with `throws InterruptedException` or interruption handling. The number of CPU events received is not fixed: **do not write tests requiring exactly 2 or 3 events** simply because it slept for 2.5 seconds.

The `try` scope should **encompass the entire duration of the work being observed**. If the stream is closed right after `startAsync()` while the work runs **after** the closing `}`, you will not capture events from that work.

### Registering `onError` Does Not Replace Resource Closing

`onError(Consumer<Throwable>)` receives errors occurring during event processing. When no error handler is registered, JFR may print a default stack trace to stderr. Adding `onError` helps control logging, yet **it is not a stream-closing command** and does not guarantee every callback succeeds. `try-with-resources` remains the primary lifecycle manager.

### `onClose` Is a Callback for Closing

`onClose(Runnable)` lets you register an action when the stream is closed. It can be used to update observation status or free auxiliary state, but **you should not assume all event callbacks finished just because `close()` returned**. Signaling closure and guaranteeing every event was consumed are two separate concerns.

## 5. Complete Java 17+ Program: Closing on Normal and Error Paths

Save the entire example below into **`RecordingStreamResourceDemo.java`**:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import jdk.jfr.FlightRecorder;
import jdk.jfr.consumer.RecordingStream;

public class RecordingStreamResourceDemo {
    public static void main(String[] args) {
        if (!FlightRecorder.isAvailable()) {
            System.out.println("JFR unavailable");
            return;
        }

        AtomicInteger samples = new AtomicInteger();
        RecordingStream stream = new RecordingStream();
        try (stream) {
            stream.enable("jdk.CPULoad")
                    .withPeriod(Duration.ofSeconds(1));
            stream.onEvent("jdk.CPULoad",
                    event -> samples.incrementAndGet());

            stream.startAsync();
            System.out.println("started=true");
        }

        try {
            stream.startAsync();
            System.out.println("closed=false");
        } catch (IllegalStateException expected) {
            System.out.println("closed=true");
        }

        RecordingStream exceptional = new RecordingStream();
        try (exceptional) {
            throw new IllegalArgumentException("demo failure");
        } catch (IllegalArgumentException expected) {
            System.out.println("caught=" + expected.getMessage());
        }

        try {
            exceptional.startAsync();
            System.out.println("closedAfterException=false");
        } catch (IllegalStateException expected) {
            System.out.println("closedAfterException=true");
        }

        System.out.println("finished=true");
    }
}
```

Run with JDK 17 or newer:

```bash
javac --release 17 RecordingStreamResourceDemo.java
java RecordingStreamResourceDemo
```

**Verified output on OpenJDK with JFR support:**

```text
started=true
closed=true
caught=demo failure
closedAfterException=true
finished=true
```

**Explanation:**

- `FlightRecorder.isAvailable()` checks the JVM's JFR capability. If the runtime does not support JFR, the program prints `JFR unavailable` and exits without attempting to create a stream.
- `AtomicInteger samples` illustrates how a callback can safely update shared data between the JFR processing thread and the calling thread. The example **does not print the CPU event count** because callback count is non-deterministic over a brief interval.
- `startAsync()` returns control to `main`. The line `started=true` indicates the method returned successfully, **not that a CPU event was processed**.
- Upon exiting `try (stream)`, Java calls `stream.close()`. The code deliberately attempts calling `startAsync()` again after closing, catching `IllegalStateException` to print `closed=true`. This is a **state-demonstration technique**, **not a recommendation** to try restarting closed resources in production code.
- In the `exceptional` case, the `try` body intentionally throws `IllegalArgumentException`. Java **still closes the stream** before entering the `catch` branch; hence the subsequent check prints `closedAfterException=true`.
- The line `finished=true` confirms the program continues running after handling the exception.

**Why not just call `close()` directly at the end?** Because the very purpose of `try-with-resources` is guaranteeing closure even across early returns, thrown exceptions, or abrupt block exits.

The program compiled with `javac --release 17` and ran successfully on a JFR-enabled JDK. The message when JFR is unavailable is a **separate branch**, not the five-line output above.

## 6. `close()` Is Not a “Wait for All Events to Finish Processing” Mechanism

This is a very important note in the `EventStream.close()` API:

> When closing a running stream, processing stops immediately or after the next flush; **there is no guarantee that all callback actions have completed before `close()` returns**.

Practical consequences:

- `try-with-resources` guarantees **requesting closure/releasing resources** at the end of the scope.
- It is **not** a command to “wait until every queued event has finished being processed”.
- Exiting the `try` block immediately after creating an event may prevent the callback from receiving that event in time.
- Do not rely on `close()` to ensure an `AtomicInteger` counter inside a callback has observed every event.

### So What Do You Do When You Really Need to Wait for an Event?

One strategy is registering a callback with a `CountDownLatch` and using a **finite wait timeout** inside the `try` block. Structural example:

```java
CountDownLatch seen = new CountDownLatch(1);

try (RecordingStream stream = new RecordingStream()) {
    stream.enable("demo.Operation").withThreshold(Duration.ZERO);
    stream.onEvent("demo.Operation", event -> seen.countDown());
    stream.startAsync();

    // Perform operation that emits the demo.Operation event.
    boolean delivered = seen.await(10, TimeUnit.SECONDS);
    if (!delivered) {
        throw new IllegalStateException("JFR event not observed in time");
    }
}
```

This is a **snippet showing the synchronization technique**, **not a standalone runnable program**: it needs imports for `CountDownLatch`, `TimeUnit`, `Duration`, a matching `demo.Operation` event type declaration, and actual event emission. `await(...)` must handle `InterruptedException` or declare `throws`. This waits for the **target callback** to run, yet does not prove **all** other events were processed too.

For long-lived monitoring, `awaitTermination(...)` can wait for the consumption thread to end **under certain conditions**, but do not call it unboundedly on a still-running stream expecting it to close by itself. Deadlines, stop signals, and ownership models must be explicitly designed.

### `stop()` Differs from `close()` — Version Note

Starting in **Java 20**, `RecordingStream` has a `stop()` method for when you need to **stop the stream and wait for recorded events to be consumed**. That method **does not exist in Java 17's `RecordingStream` API**.

- **Java 17+:** `close()` and `try-with-resources` are the standard ways to close the resource; do not call `stop()` in programs compiled with `--release 17`.
- **Java 20+:** if you truly need to finish processing already-recorded events before continuing, consider `stop()` on an appropriate control thread, while still closing the resource with `try-with-resources`.
- **Do not call `stop()` directly inside an `onEvent(...)` callback**: per API documentation, this can block the processing thread indefinitely. When requesting a stop from a callback, consider `close()` and an appropriate coordination mechanism.

Since this lesson focuses on **closing with `try-with-resources`**, it is crucial to separate the goal of **releasing resources** from the goal of **ensuring every event was consumed**.

## 7. Exception Handling, Thread Interruption, and Related Resources

### 7.1. The `try` Body Throws an Exception

`try-with-resources` follows standard Java rules: when the `try` body throws an exception, the runtime invokes `close()` on initialized resources before the exception is handled in outer layers.

In Section 5's program:

```java
RecordingStream exceptional = new RecordingStream();
try (exceptional) {
    throw new IllegalArgumentException("demo failure");
} catch (IllegalArgumentException expected) {
    System.out.println(expected.getMessage());
}
```

There is no explicit `close()` line, yet it is still called. If both the `try` body and `close()` throw exceptions, Java's **suppressed exceptions** rules apply: the exception from the block body is normally the primary exception, and closing errors are attached to the suppressed list. With normal `RecordingStream.close()`, no checked exception is declared, yet understanding the rule helps handle Java resources generally.

### 7.2. Resource Initialization Fails

If `new RecordingStream()` throws `IllegalStateException` or another exception before returning a valid object, that stream itself **was never successfully constructed**, so there is no object to `close()`. `FlightRecorder.isAvailable()` helps check support conditions, but does not guarantee repository creation, permissions, or runtime environment will always succeed.

### 7.3. When `Thread.sleep` or Waiting Occurs Inside the Block

Timed monitoring example:

```java
try (RecordingStream stream = new RecordingStream()) {
    stream.startAsync();
    Thread.sleep(5_000);
}
```

This illustrative snippet must sit inside a method handling `InterruptedException`. If `sleep` is interrupted, control exits the block and **the stream is still closed automatically**. When catching `InterruptedException` in application code, you should usually restore the interrupt flag via `Thread.currentThread().interrupt()` or let the exception propagate per contract, never silently swallowing the interrupt signal.

### 7.4. One Resource, One Owner Responsible for Closing

If an application passes a `RecordingStream` to multiple components, do not let arbitrary components call `close()` while another component still needs the stream. **Ownership** should be clear: for example, a monitoring service owns the stream, creates it at service startup, and closes it during shutdown.

For short lifetimes, `try-with-resources` expresses ownership clearly. For a continuous monitoring service, you can hold the stream as a field on the managing object and close it in the service shutdown lifecycle. Do not leave a stream open forever because you forgot `close()`, nor wrap it in a `try` block shorter than the work to be monitored.

## 8. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating `RecordingStream` and forgetting `close()` | Can retain threads/buffers/JFR resources unnecessarily | Use `try-with-resources` or explicit shutdown lifecycle |
| Calling `startAsync()` and exiting `try` immediately | Stream closes before receiving events | Put **all work to be monitored** inside the `try` scope |
| Calling `start()` expecting to reach the end of `try` after a few lines | `start()` is blocking | Use `startAsync()` or design a stop signal from another thread |
| Believing `close()` waits for all callbacks to finish | Not guaranteed by API | Wait for specific events or use `stop()` only on Java 20+ if draining is needed |
| Calling `stream.startAsync()` after already closed | `IllegalStateException` | Create a new stream when starting another session |
| Using `stop()` in a Java 17 target project | Compilation error: API does not exist yet | Use `close()`; use `stop()` only when targeting Java 20+ |
| Calling `stop()` inside a callback | Can block the processing thread indefinitely | Coordinate stopping outside the callback, or use `close()` appropriately |
| Printing callback counts right after `close()` as the complete event count | Can miss pending events | Synchronize on goals with deadlines and verify collection strategy |
| Registering `onError` and thinking it closes the stream | Callback errors must still be handled separately from ownership | Use `try-with-resources` alongside error handlers |
| Leaving `start()` on a request thread without a stop signal | Can hang the request | Use `startAsync()` and configure a bounded lifecycle |
| Printing raw JFR data to public logs | Can expose operational/sensitive details | Limit data, control logging and access permissions |
| Trying to handle JVM events without matching `enable` or callback | Desired data never appears | Select events and configure before `startAsync()` |

## 9. Self-Check Knowledge

**Question 1.** Why does `RecordingStream` work inside `try-with-resources`?  
**Answer:** Because the class implements `AutoCloseable`, so Java automatically calls `close()` when the `try` block finishes.

**Question 2.** If the `try` body throws `IllegalArgumentException`, is the created stream still closed?  
**Answer:** Yes, `try-with-resources` closes it automatically before the exception continues propagating.

**Question 3.** How do `start()` and `startAsync()` differ?  
**Answer:** `start()` processes on the calling thread and blocks; `startAsync()` uses another thread and returns control to the calling thread.

**Question 4.** Why should you not exit the `try` block immediately after `startAsync()` if you want to monitor a task?  
**Answer:** Because `close()` will be called before the task runs, failing to capture the events you wanted to monitor.

**Question 5.** Does `close()` guarantee all callbacks have finished running when it returns?  
**Answer:** No. `EventStream.close()` documentation explicitly states there is no guarantee all actions have completed.

**Question 6.** In a Java 17 project, can you call `RecordingStream.stop()`?  
**Answer:** No; that method was added in Java 20. In Java 17, close using `close()` or `try-with-resources`.

**Question 7.** Why is `AtomicInteger` used in the example's callback?  
**Answer:** Callbacks run on a separate thread when using `startAsync()`, so sharing a counter requires a thread-safe mechanism; the example also avoids relying on received event counts to determine output.

**Question 8.** When creating a stream for a service that runs for the application's lifetime, should you close it immediately after each request?  
**Answer:** No, if that service **owns a shared stream** for continuous monitoring. Tie `close()` to the appropriate shutdown lifecycle instead.

**Question 9.** Can an already-closed `RecordingStream` have `startAsync()` called on it again?  
**Answer:** No; `IllegalStateException` is the API-documented behavior. Create a new stream object to start another session.

## 10. Takeaways and Official Documentation

**Safe formula for short scopes:** create `RecordingStream` in `try (...)`, configure and register callbacks **before starting**, call `startAsync()`, run the work to be observed **inside the `try` scope**, and let Java call `close()`.

- `try-with-resources` handles **resource ownership and closing**, even when exceptions occur.
- `start()` is **blocking**; `startAsync()` is **non-blocking** for the calling thread.
- `close()` is **not** a guarantee that every event/callback has been consumed.
- If event synchronization is needed, use an appropriate wait mechanism; `stop()` is a **Java 20+** option for waiting to drain, not for Java 17 code.
- For long-running monitoring, design ownership and shutdown timing clearly.

**Official references:**

- [Oracle Java SE 17 — `RecordingStream`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): `AutoCloseable`, `start()`, `startAsync()`, `close()`, and `try-with-resources` examples.
- [Oracle Java SE 21 — `EventStream`](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): lifecycle, guarantees and limits of `close()`, `onError`, `onClose`.
- [Oracle Java SE 21 — `RecordingStream`](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): parameters, callbacks, `stop()`, and Java 20 notes.
- [Oracle Java SE 17 — `FlightRecorder`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/FlightRecorder.html): checking JFR availability with `isAvailable()`.
- [JLS Java SE 17 `14.20.3 — try-with-resources](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20.3): resource closing rules, exception paths, and suppressed exceptions.