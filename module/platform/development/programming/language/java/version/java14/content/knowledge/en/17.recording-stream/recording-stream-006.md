# Starting RecordingStream Asynchronously with `startAsync()`

> **Java 14 Module — RecordingStream.** `jdk.jfr.consumer.RecordingStream` was introduced in Java 14 via **JEP 349 (JFR Event Streaming)** as an official API, not preview syntax. The API remains applicable in modern JDKs; this lesson uses currently supported knowledge, with examples compiled at **Java 17** using a JDK that supports Java Flight Recorder and is up to date. Neither legacy JDK 14 nor `--enable-preview` is needed.

## 1. Objectives

You will be able to explain:

1. Why `startAsync()` lets **the calling thread continue running** while callbacks are processed on **a separate thread**.
2. The difference between `RecordingStream.start()` and `RecordingStream.startAsync()`.
3. The sequence `enable` → `onEvent`/`onError` → `startAsync` → application work → `close`.
4. Why **`startAsync` returning does not mean events have arrived**; JFR delivers events in batches.
5. How to use `CountDownLatch`/`AtomicReference` to wait safely across threads for a specific event.
6. Limitations of `close()`/`awaitTermination()`, errors from calling `startAsync()` repeatedly, and handling exceptions inside callbacks.
7. Risks of holding `RecordedEvent` outside callbacks, plus managing overhead and sensitive information.
8. How to write tests with deterministic stdout without hardcoding event counts or environment-dependent CPU load.

## 2. What Is `RecordingStream`?

Java Flight Recorder (JFR) generates events describing JVM activity such as CPU load, garbage collection, file I/O, socket I/O, and application-defined custom events. `RecordingStream` enables **creating a recording and consuming events from the current JVM** while the application is still running, rather than forcing you to export a `.jfr` file and analyze it afterward.

Related types:

| Type | Meaning |
| --- | --- |
| `jdk.jfr.Event` | Custom event emitted by the application via `commit()`. |
| `jdk.jfr.consumer.RecordedEvent` | Object for reading received event details. |
| `jdk.jfr.consumer.RecordingStream` | Creates a recording and streams events from the current JVM. |
| `jdk.jfr.consumer.EventStream` | Interface for consuming events, registering actions, and starting/closing. |
| `EventStream.openFile(...)` | Reads a recording from a file, different from creating a `RecordingStream`. |

Import:

~~~java
import jdk.jfr.consumer.RecordingStream;
~~~

This is an **import fragment**, not a standalone program.

If a modular application uses `module-info.java`, it may need to declare:

~~~java
module demo.monitor {
    requires jdk.jfr;
}
~~~

This is a **module descriptor fragment**. Classpath-run programs in this lesson do not need this file. The JVM must support JFR; if a custom runtime stripped the `jdk.jfr` module, you must adjust the runtime environment rather than enabling Java preview flags.

## 3. How `start()` and `startAsync()` Differ

| Property | `start()` | `startAsync()` |
| --- | --- | --- |
| Starts processing event stream | Yes | Yes |
| Thread executing actions | **Thread calling `start()`** | **A separate thread** owned by the stream |
| Calling thread continues work immediately? | Usually held in processing until stream ends | **Yes**, after asynchronous startup |
| Return type | `void` | `void` |
| Returns a `Future` to wait on? | No | No |
| Calling when stream is already started/closed | `IllegalStateException` | `IllegalStateException` |

`startAsync()` **does not spawn a new thread per event**, does not accept an `Executor`, and does not turn `RecordingStream` into a `CompletableFuture`. Per the `EventStream` documentation, stream actions execute on **a separate thread**. That thread can run concurrently with `main` and other business threads.

### Control Model

~~~text
Main thread                         Stream thread
-----------                         -------------
new RecordingStream()
enable(...)
onEvent(...)
onError(...)
startAsync() ---------------------> start processing
startAsync returns
main continues work                 JFR flushes batch
                                    callback onEvent(event)
...                                ...
close() --------------------------> stream begins closing
main may continue                   callback not guaranteed to finish before close returns
~~~

Two points to remember: **`startAsync` returning does not prove an event has arrived**, and **`close` returning does not prove all callbacks have finished**.

## 4. Correct Usage Sequence

A common pattern:

~~~java
try (RecordingStream stream = new RecordingStream()) {
    stream.enable("jdk.CPULoad")
          .withPeriod(Duration.ofSeconds(1));

    stream.onEvent("jdk.CPULoad", event -> {
        // Read needed fields, keep processing brief.
    });

    stream.onError(error -> {
        // Record error in internal diagnostics channel.
    });

    stream.startAsync();

    doOtherWork();
}
~~~

This is an **illustrative code fragment**, requiring imports for `Duration`/`RecordingStream` and a definition of `doOtherWork()`.

Order to follow:

1. Create the stream.
2. Enable events to listen for via `enable("name")` or `enable(MyEvent.class)`, configuring appropriate period/threshold.
3. Register `onEvent`, `onError`, and `onClose` (if needed).
4. Call `startAsync()` **once**.
5. Keep the stream alive during the monitoring window; do not exit the `try` block immediately if you actually need to receive events.
6. If you need callback results, use an **explicit signal** such as `CountDownLatch`.
7. Close the stream via `try-with-resources` or `close()` when finished.

## 5. Example 1 — Main Continues When Using `startAsync()`

Create file **`AsyncLifecycleDemo.java`**:

~~~java
import java.time.Duration;
import jdk.jfr.consumer.RecordingStream;

public class AsyncLifecycleDemo {
    public static void main(String[] args) {
        try (RecordingStream stream = new RecordingStream()) {
            stream.enable("jdk.CPULoad")
                  .withPeriod(Duration.ofSeconds(1));
            stream.onEvent("jdk.CPULoad", event -> { });

            stream.startAsync();
            System.out.println("startAsync returned");
            System.out.println("main continues");
        }
        System.out.println("stream closed");
    }
}
~~~

Run:

~~~bash
javac --release 17 AsyncLifecycleDemo.java
java AsyncLifecycleDemo
~~~

**Exact stdout on a JVM capable of initializing JFR:**

~~~text
startAsync returned
main continues
stream closed
~~~

The callback intentionally prints nothing so output does not depend on actual events. The first two lines prove `startAsync()` returned control to `main`. `try-with-resources` calls `close()` before the last line, but **there is no guarantee callbacks completed just because close returned**.

A snippet that may receive no events:

~~~java
try (RecordingStream stream = new RecordingStream()) {
    stream.startAsync();
} // Closes stream immediately, without registering callbacks or keeping an observation window.
~~~

You should not use this scenario to conclude `startAsync()` does not work.

## 6. Example 2 — Time-Bounded CPU Monitoring

Create file **`AsyncCpuDemo.java`**:

~~~java
import java.time.Duration;
import jdk.jfr.consumer.RecordingStream;

public class AsyncCpuDemo {
    public static void main(String[] args) throws InterruptedException {
        try (RecordingStream stream = new RecordingStream()) {
            stream.enable("jdk.CPULoad")
                  .withPeriod(Duration.ofSeconds(1));

            stream.onEvent("jdk.CPULoad", event -> {
                float load = event.getFloat("jvmUser");
                if (load >= 0.0f) {
                    System.out.println("CPU sample observed");
                }
            });

            stream.onError(error ->
                    System.err.println("JFR callback error"));

            stream.startAsync();
            System.out.println("main working");
            Thread.sleep(4_000);
        }
        System.out.println("monitor closed");
    }
}
~~~

Run:

~~~bash
javac --release 17 AsyncCpuDemo.java
java AsyncCpuDemo
~~~

Two lines **printed by the main thread during a normal run**:

~~~text
main working
monitor closed
~~~

Additional `CPU sample observed` lines may appear with **non-deterministic** count and timing; therefore the block above is **not the complete** required stdout. `withPeriod(Duration.ofSeconds(1))` requests an event interval, not a guarantee the callback fires once every second. `Thread.sleep(4_000)` creates an observation window; it **does not prove an event occurred**.

Do not hardcode CPU load, GC count, or event counts as golden output: they depend on workload, JVM, OS, configuration, and flush schedules.

## 7. JFR Delivers Events in Batches: Do Not Confuse Timing

A valid timeline:

~~~text
T0  call startAsync()
T1  startAsync returns to main
T2  event committed by JVM
T3  JFR flushes a batch
T4  stream reads and decodes batch
T5  callback onEvent(...) invoked
~~~

There is no promise that T1 = T5. The streaming mechanism **does not invoke callbacks synchronously at `Event.commit()`**.

| Way of Waiting | What It Actually Waits For | Specific Event Received? |
| --- | --- | --- |
| `Thread.sleep(100)` | A duration of time | **Not certain** |
| `stream.awaitTermination(Duration.ofSeconds(5))` | Stream ending/closing, timeout, or interrupt | **Not proven** |
| `CountDownLatch.await(20, TimeUnit.SECONDS)`, target event callback calls `countDown()` | Callback signal or timeout | **Yes if returning `true`** |
| `BlockingQueue.poll(timeout)`, callback puts payload in queue | Payload arrival or timeout | **Yes if data retrieved** |

`awaitTermination(Duration)` returns `void`. It is **not an API to wait for an event to arrive** and may return simply due to timeout.

## 8. Example 3 — Waiting for a Custom Event with `CountDownLatch`

Create file **`AsyncCustomEventDemo.java`**:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.consumer.RecordingStream;

public class AsyncCustomEventDemo {
    @Name("lesson.TaskDone")
    @Label("Task done")
    static class TaskDone extends Event {
        @Label("Task")
        String task;
    }

    public static void main(String[] args) throws InterruptedException {
        CountDownLatch received = new CountDownLatch(1);
        AtomicReference<String> value = new AtomicReference<>();

        try (RecordingStream stream = new RecordingStream()) {
            stream.enable(TaskDone.class).withoutThreshold();

            stream.onEvent("lesson.TaskDone", event -> {
                value.set(event.getString("task"));
                received.countDown();
            });

            stream.onError(error ->
                    System.err.println("JFR callback failed"));

            stream.startAsync();

            TaskDone emitted = new TaskDone();
            emitted.task = "build";
            emitted.commit();

            if (!received.await(20, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "No matching event before timeout");
            }

            System.out.println("received: " + value.get());
        }
    }
}
~~~

Run:

~~~bash
javac --release 17 AsyncCustomEventDemo.java
java AsyncCustomEventDemo
~~~

**Exact stdout if the event arrives before timeout:**

~~~text
received: build
~~~

If the event does not arrive before the deadline, the program **throws a timeout exception** rather than silently treating it as success.

- `@Name("lesson.TaskDone")` sets a fixed event name.
- `enable(TaskDone.class).withoutThreshold()` enables the event without requiring a minimum duration.
- `onEvent` filters by name, reads `RecordedEvent.getString("task")`, updates the value, and calls `countDown()`.
- `main` creates and `commit()`s the event after `startAsync()`.
- `CountDownLatch` synchronizes information across both threads; actions before `countDown` *happen-before* operations after `await` succeeds.

This practice is more reliable than `Thread.sleep(200)` because it verifies **the actual callback ran**, not merely that time elapsed.

## 9. Sharing Data Between Callbacks and the Main Thread

Because callbacks run on another thread, reading/writing shared state requires visibility and synchronization.

Code fragment that is **invalid** because captured local variables must be *effectively final*:

~~~java
int count = 0;
stream.onEvent("jdk.CPULoad", event -> count++);
~~~

More appropriate approach:

~~~java
AtomicInteger count = new AtomicInteger();
stream.onEvent("jdk.CPULoad", event -> count.incrementAndGet());
~~~

Requires importing `AtomicInteger` and having a `stream` variable. You can use `AtomicReference` for the latest value, a bounded `BlockingQueue` for multiple events, or `CountDownLatch` when only a signal is needed.

### Example 4 — Callback on a Different Thread

Create file **`AsyncCallbackThreadDemo.java`**:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.consumer.RecordingStream;

public class AsyncCallbackThreadDemo {
    @Name("lesson.ThreadCheck")
    static class ThreadCheck extends Event { }

    public static void main(String[] args) throws InterruptedException {
        Thread mainThread = Thread.currentThread();
        AtomicReference<Thread> callbackThread = new AtomicReference<>();
        CountDownLatch done = new CountDownLatch(1);

        try (RecordingStream stream = new RecordingStream()) {
            stream.enable(ThreadCheck.class).withoutThreshold();
            stream.onEvent("lesson.ThreadCheck", event -> {
                callbackThread.set(Thread.currentThread());
                done.countDown();
            });

            stream.startAsync();
            new ThreadCheck().commit();

            if (!done.await(20, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Event not delivered");
            }

            System.out.println(callbackThread.get() != mainThread);
        }
    }
}
~~~

Run:

~~~bash
javac --release 17 AsyncCallbackThreadDemo.java
java AsyncCallbackThreadDemo
~~~

**Exact stdout when the event arrives before timeout:**

~~~text
true
~~~

Do not compare thread names like `"JFR Event Stream"` since names can change across JVMs/versions. What matters is asserting the callback ran on **a thread other than main**.

## 10. `onError` When a Callback Throws an Exception

An exception from an async callback **is not automatically rethrown at the `startAsync()` call site that already returned in `main`**. `EventStream` provides `onError(Consumer<Throwable>)`:

~~~java
stream.onError(error ->
        System.err.println("JFR processing error"));
~~~

This is a code fragment. If unregistered, action exceptions may be printed with a stack trace to `stderr`. When `onError` is registered, the application handles it explicitly. **Do not let the error handler itself throw an exception**; the documentation states that behavior is undefined.

### Example 5 — Receiving a Signal from the Error Handler

Create file **`AsyncErrorHandlingDemo.java`**:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.consumer.RecordingStream;

public class AsyncErrorHandlingDemo {
    @Name("lesson.Fault")
    static class Fault extends Event { }

    public static void main(String[] args) throws InterruptedException {
        CountDownLatch errorSeen = new CountDownLatch(1);

        try (RecordingStream stream = new RecordingStream()) {
            stream.enable(Fault.class).withoutThreshold();

            stream.onEvent("lesson.Fault", event -> {
                throw new IllegalStateException("simulated failure");
            });

            stream.onError(error -> errorSeen.countDown());

            stream.startAsync();
            new Fault().commit();

            if (!errorSeen.await(20, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Error callback not observed");
            }

            System.out.println("error callback observed");
        }
    }
}
~~~

Run:

~~~bash
javac --release 17 AsyncErrorHandlingDemo.java
java AsyncErrorHandlingDemo
~~~

**Exact stdout when event/error callback is delivered before timeout:**

~~~text
error callback observed
~~~

This demo **intentionally throws a simulated error** to illustrate `onError`. In real applications, keep callbacks brief without long blocking or uncontrolled raw event logging.

## 11. `close()`, `awaitTermination()`, and `stop()`

### `close()`

`RecordingStream` implements `AutoCloseable`; `try-with-resources` fits cleanup well. However, `EventStream.close()` explicitly notes the stream may stop immediately or after the next flush and **does not guarantee all actions have completed before returning**.

Therefore, do not treat `close()` like `Thread.join()`; if you need callback results, wait for the callback's signal as needed before using results.

### `awaitTermination(Duration)`

~~~java
stream.startAsync();
stream.awaitTermination(Duration.ofSeconds(5));
~~~

This fragment must handle `InterruptedException`. It can return because the stream finished/closed, timed out, or was interrupted. **It does not indicate event X arrived**, does not return an event count, and does not auto-close the stream merely on timeout.

### `stop()`

`RecordingStream.stop()` exists **since Java 20**. On supporting versions, it stops a running recording and waits for remaining events to be consumed. Do not use it in files compiled with `--release 17`. Documentation warns that **calling `stop()` from a callback of the stream itself can block indefinitely**; if needed on Java 21/25, call it from an appropriate management thread.

## 12. Example 6 — Calling `startAsync()` in the Wrong State

Create file **`AsyncStartStateDemo.java`**:

~~~java
import jdk.jfr.consumer.RecordingStream;

public class AsyncStartStateDemo {
    public static void main(String[] args) {
        try (RecordingStream stream = new RecordingStream()) {
            stream.startAsync();

            try {
                stream.startAsync();
            } catch (IllegalStateException expected) {
                System.out.println("already started");
            }
        }

        RecordingStream closed = new RecordingStream();
        closed.close();

        try {
            closed.startAsync();
        } catch (IllegalStateException expected) {
            System.out.println("already closed");
        }
    }
}
~~~

Run:

~~~bash
javac --release 17 AsyncStartStateDemo.java
java AsyncStartStateDemo
~~~

**Exact stdout on a JVM supporting JFR:**

~~~text
already started
already closed
~~~

Calling `startAsync()` again on an already started/closed instance throws `IllegalStateException`. When a new recording is needed, create a **new instance**, rather than restarting a closed stream.

## 13. `RecordedEvent` Can Be Reused

According to `EventStream`, **the same `RecordedEvent` object may be passed to multiple callbacks** representing different events. Thus holding onto that object past the callback can be hazardous.

Code fragment you should avoid if keeping references long-term by default:

~~~java
List<RecordedEvent> saved = new ArrayList<>();
stream.onEvent("jdk.CPULoad", saved::add);
~~~

**Right approach:** read and copy only the fields actually needed inside the callback (e.g., `event.getFloat("jvmUser")`) and send numbers/custom DTOs via a queue. If you truly must keep `RecordedEvent` objects, set **`stream.setReuse(false)` before starting** and accept the memory/allocation cost.

## 14. Batching, Overhead, and Security

`EventStream` delivers events in **batches**. `onFlush(Runnable)` notifies after a batch is flushed:

~~~java
stream.onFlush(() -> {
    // Aggregate batch metrics, lightweight work.
});
~~~

Per documentation, events within a batch are sorted by end time, yet overall ordering **across batches is not guaranteed**. If ordering is not required, you can choose `setOrdered(false)`.

To reduce overhead:

- Only `enable` events that serve monitoring goals.
- Pick appropriate `withPeriod`/`withThreshold`, rather than enabling every event and printing everything by default.
- Set `setMaxAge(Duration)` and `setMaxSize(long)` according to retention needs.
- Keep callbacks brief and avoid blocking HTTP/file I/O; optionally push minimal payloads to a **bounded queue**.
- Do not treat JFR as a business message queue with exactly-once guarantees.
- Do not log raw events without classification: JFR events can contain paths, hosts, thread names, stack traces, and sensitive metadata.
- Use `onError`, lifecycle cleanup, and clear task cancellation/interruption policies.

Configuration fragment:

~~~java
stream.setMaxAge(Duration.ofMinutes(5));
stream.setMaxSize(16L * 1024 * 1024);
stream.enable("jdk.CPULoad")
      .withPeriod(Duration.ofSeconds(1));
~~~

These are **illustrative values**, not optimal thresholds for every production JVM.

## 15. Common Mistakes

| Mistake | Fix |
| --- | --- |
| `startAsync()` then exiting `try` immediately | Keep stream alive; closing too early can lose the chance to receive events. |
| Using `start()` while wanting `main` not to block | Use `startAsync()`. |
| Calling `startAsync()` twice | Manage state; start only once per instance. |
| Calling start after close | Create a new instance. |
| `Thread.sleep(100)` then asserting the event arrived | Use `CountDownLatch`/queue with a timeout. |
| Using `awaitTermination` like waiting for an event | It waits for stream state, not callback X. |
| Assuming `close()` waited for all callbacks | Not guaranteed by API; use a separate completion signal. |
| Using unsynchronized mutable variables between callback and main | Use atomics, queues, latches, or locks. |
| Retaining `RecordedEvent` without understanding reuse | Copy data or use `setReuse(false)`. |
| Not handling callback errors | Register a concise `onError` that does not itself throw. |
| Calling `stop()` inside a callback | Can deadlock; call from a management thread on Java 20+. |
| Using `stop()` with target Java 17 | API does not exist there; use close/signals. |
| Comparing exact CPU load, event count, or thread name | Those values vary across environments. |
| Printing all JFR events | Can waste resources and leak data; log only permitted fields. |

## 16. Practice and QA

Run each example independently:

~~~bash
javac --release 17 AsyncLifecycleDemo.java
java AsyncLifecycleDemo

javac --release 17 AsyncCpuDemo.java
java AsyncCpuDemo

javac --release 17 AsyncCustomEventDemo.java
java AsyncCustomEventDemo

javac --release 17 AsyncCallbackThreadDemo.java
java AsyncCallbackThreadDemo

javac --release 17 AsyncErrorHandlingDemo.java
java AsyncErrorHandlingDemo

javac --release 17 AsyncStartStateDemo.java
java AsyncStartStateDemo
~~~

The custom-event examples have timeouts: if the event arrives, stdout matches what was written; if not, the program **fails explicitly** instead of reporting PASS. For CPU samples, do not assert the entire stdout because callbacks are non-deterministic.

### Exercises

1. Write a `RecordingStream` listening to `jdk.CPULoad`, start asynchronously, keep the stream open for a monitoring window, and close via `try-with-resources`. Explain why `startAsync()` does not wait for CPU samples.
2. Replace `Thread.sleep` with `CountDownLatch` for a custom event `lesson.Done`, wait with a timeout, and verify the payload.
3. Have a callback update an `AtomicReference` and `main` read it after the latch. Explain the memory visibility issue without synchronization.
4. Call `startAsync()` twice and catch `IllegalStateException`. Call it after `close()` and verify the same result.
5. Explain why `awaitTermination(Duration)` cannot prove an event has arrived.
6. Compare `close()` and `stop()` (Java 20+), emphasizing not calling `stop` inside a callback.
7. Design monitoring that does not leak PII: event filtering, minimal field capture, bounded queue, access permissions/retention.

**Completion criteria:** You succeed when you understand that `startAsync()` only **starts asynchronous processing on a separate thread**, without guaranteeing events arrive or callbacks complete. Always configure beforehand, synchronize properly on events, manage shutdown, and bound callback work.

## 17. Current Official Sources

- [Oracle Java SE 25 — RecordingStream API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): `startAsync`, lifecycle, `enable`, `stop`, `awaitTermination`.
- [Oracle Java SE 25 — EventStream API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): callbacks, batching, `onError`, `onClose`, `setReuse`, and `close` limits.
- [OpenJDK JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349): feature goals and Java 14 release.
- [Oracle Java SE 25 — Event](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Event.html): custom events and `commit()`.
- [Oracle Java SE 25 — RecordedEvent](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): extracting received event data.
- [Oracle Java SE 25 — CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html): synchronizing callbacks and happens-before.
- [Oracle Java SE 25 — AtomicReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): safely sharing data across threads.

**Takeaway:** `RecordingStream.startAsync()` launches JFR processing **on another thread and returns control to the calling thread**. To use it properly, enable events and register callbacks before starting, keep the stream alive, use callback signals when waiting for data, handle thread safety, and close resources intentionally.