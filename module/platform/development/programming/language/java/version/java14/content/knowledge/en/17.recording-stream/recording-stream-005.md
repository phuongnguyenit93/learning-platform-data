# Blocking Startup with `RecordingStream.start()` in Java Flight Recorder

> **Topic:** Java 14 → *RecordingStream* → **Blocking Startup with start**. The JFR Event Streaming API (`jdk.jfr.consumer.RecordingStream` and `EventStream`) was introduced in **Java 14 (JEP 349)** and remains supported in modern JDKs. The main examples use **JDK 17+** and do not rely on preview features, removed APIs, or legacy ways of starting JFR.

## 1. What Does `start()` Mean?

`RecordingStream` is a **Java Flight Recorder (JFR)** class used to **start recording JFR events and consume events from the current JVM**. Unlike reading a pre-created `.jfr` file, `RecordingStream` manages an active recording alongside the event-consumption stream.

Typical syntax:

~~~java
try (var stream = new jdk.jfr.consumer.RecordingStream()) {
    stream.enable("jdk.CPULoad")
            .withPeriod(java.time.Duration.ofSeconds(1));

    stream.onEvent("jdk.CPULoad", event -> {
        System.out.println(event.getEventType().getName());
    });

    stream.start(); // BLOCKS the calling thread
}
~~~

This is an **illustrative snippet**, not an example meant to run forever in an application. Key points:

- `stream.start()` **starts event processing on the calling thread** (*current/calling thread*). If called from `main`, event handlers also run on that same thread while `start()` executes.
- While `start()` is running, **the calling thread does not proceed to statements after it**. It is actively processing stream actions/callbacks rather than returning immediately like a “fire-and-forget start” method.
- `start()` typically **returns only when the stream terminates**, such as when `close()` is called from another thread, the configured end time is reached, or the system stops it.
- `start()` does not return a `Thread`, `Future`, or `RecordedEvent`; its signature is `void start()`.
- If you need to perform other work concurrently on the calling thread, consider **`startAsync()`**, or create an application-managed thread to call `start()`.

**Brief distinction:** `start()` = **synchronous processing, occupies the calling thread**; `startAsync()` = **asynchronous processing on a separate thread**.

The JFR API is not a preview feature like early `record` or `switch`; `--enable-preview` is not needed. However, it requires a JDK runtime with the `jdk.jfr` module and the capability to create a Flight Recorder recording.

## 2. Correct Step Sequence

Before calling `start()`, an application typically does:

1. **Create** `RecordingStream`.
2. **Enable event types to monitor** via `enable("jdk.CPULoad")`, `enable(MyEvent.class)`, or an existing configuration. You can configure `withPeriod`, `withoutThreshold`, data retention limits, etc., according to event semantics.
3. **Register handlers** with `onEvent("event.name", action)` to receive events, optionally adding `onError`, `onClose`, `onFlush`.
4. **Determine how to stop** before blocking: use `setEndTime(...)`, have a thread call `close()`, or have a business condition call `close()` from a callback.
5. Call **`start()` on a thread allowed to be occupied**.
6. Once the stream stops and `start()` returns, run subsequent code, then `try-with-resources` ensures resources are closed.

~~~text
Calling thread (e.g., main)              JVM / JFR
------------------------                -----------------------
new RecordingStream() ----------------> prepare recording and streaming
enable(...), onEvent(...)
println("before")
start() -------------------------------> start collecting/reading events
   |                                    events recorded, flushed in batches
   |<----------------------------------- dispatch events to onEvent(...)
   | run callbacks on calling thread
   | continue processing loop/waiting for events
   |                         another thread may call stream.close()
   |<----------------------------------- stream terminates
start() returns
println("after")
close resource at end of try-with-resources
~~~

**Important point about `try-with-resources`:** it **does not automatically call `close()` while the thread is still blocked inside `start()`**. The `finally` block of `try-with-resources` runs only when execution exits the `try` body. Therefore, code calling `stream.start()` without a proper stop condition can keep the program stuck in the streaming loop indefinitely.

## 3. Complete Program: Another Thread Calls `close()` to Unblock `start()`

This is an easily verifiable demonstration: the `main` thread calls `start()`, and a helper thread waits briefly then calls `close()`. A handler is registered without printing events so stdout demonstrates synchronous ordering **independent of how many events JFR actually emits**.

Save as **`JfrBlockingCloseDemo.java`**:

~~~java
import java.time.Duration;
import jdk.jfr.consumer.RecordingStream;

public class JfrBlockingCloseDemo {

    public static void main(String[] args)
            throws InterruptedException {

        try (RecordingStream stream = new RecordingStream()) {
            stream.enable("jdk.CPULoad")
                    .withPeriod(Duration.ofSeconds(1));

            // Real handler; does not print so demo output stays stable.
            stream.onEvent("jdk.CPULoad", event -> {
                // Read event and emit metrics if needed by the application.
            });

            Thread closer = new Thread(() -> {
                try {
                    Thread.sleep(700);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }

                System.out.println("worker: closing");
                stream.close();
            }, "jfr-closer");

            System.out.println("main: before start");
            closer.start();

            stream.start(); // main is held here until the stream stops.

            System.out.println("main: after start");
            closer.join();
        }
    }
}
~~~

Compile and run with JDK 17+ having `jdk.jfr`:

~~~bash
javac --release 17 -encoding UTF-8 JfrBlockingCloseDemo.java
java JfrBlockingCloseDemo
~~~

**Stdout in a test run:**

~~~text
main: before start
worker: closing
main: after start
~~~

**Explanation of ordering:**

1. `main` prints `main: before start`, creates, and starts the helper thread.
2. `main` calls `stream.start()` and begins processing the stream on the `main` thread itself. Because this call is **blocking**, `main` cannot yet print `main: after start`.
3. The helper thread sleeps for roughly 700 ms, then prints `worker: closing` and calls `stream.close()`. That `close()` call requests stopping the active stream.
4. Once `start()` finishes stopping, `main` continues to `main: after start`. `closer.join()` simply ensures the helper thread finishes before leaving the block.
5. Actual elapsed time may exceed 700 ms due to JFR initialization, JVM scheduling, flush timing, and system load. **Do not treat the absolute runtime of a run as a performance contract.**

**Property to remember:** `close()` may stop the stream immediately or after the next flush; per the API, it **does not promise all callbacks have finished before `close()` returns**. The example guarantees the **ordering of the printed synchronization lines**, not that any particular JFR event was received.

### Why Not Close the Stream with a Statement Right After `start()`?

~~~java
try (var stream = new RecordingStream()) {
    stream.start();
    stream.close(); // Cannot close in time while start() is still blocking.
}
~~~

This snippet is **solely to illustrate a design flaw**, assuming `RecordingStream` is imported. Placing `close()` after `start()` on the **same thread** will not execute while `start()` is blocking. You must have an **independent stop mechanism**, or choose `startAsync()`.

## 4. Second Complete Program: Setting `setEndTime()` Before Calling `start()`

Not every application needs a helper thread. When the goal is to **collect for a finite window**, `EventStream.setEndTime(Instant)` lets you specify an **end timestamp**, and JDK documentation states the stream closes at the end time.

Save as **`JfrEndTimeDemo.java`**:

~~~java
import java.time.Duration;
import java.time.Instant;
import jdk.jfr.consumer.RecordingStream;

public class JfrEndTimeDemo {

    public static void main(String[] args) {
        try (RecordingStream stream = new RecordingStream()) {
            stream.enable("jdk.CPULoad")
                    .withPeriod(Duration.ofSeconds(1));

            // Application can register event handling here.
            stream.onEvent("jdk.CPULoad", event -> {
                // Not printing: event counts can vary across systems.
            });

            stream.setEndTime(Instant.now().plusSeconds(2));

            System.out.println("before");
            stream.start(); // Blocks until the stream ends.
            System.out.println("after");
        }
    }
}
~~~

~~~bash
javac --release 17 -encoding UTF-8 JfrEndTimeDemo.java
java JfrEndTimeDemo
~~~

**Stdout:**

~~~text
before
after
~~~

- `setEndTime(...)` should be configured **before** `start()`. Do not confuse it with `awaitTermination(Duration)`: it sets the **closing timestamp**, rather than just waiting a duration and returning.
- `start()` is still a blocking call. `after` appears only when the stream has ended, not because `start()` ran in the background.
- `Instant.now().plusSeconds(2)` captures the timestamp when configured; this is a finite example, **not a guarantee of an exact 2,000 ms runtime**. JFR initialization and event dispatch introduce latency.
- `jdk.CPULoad` is enabled to illustrate monitoring configuration, yet **stdout intentionally does not print events**, because the exact event count cannot be guaranteed across all JVMs.

### When to Use Each Stopping Approach?

| Stop Method | When Appropriate | What to Watch Out For |
| --- | --- | --- |
| `stream.setEndTime(instant)` before `start()` | Fixed-duration monitoring | Wall-clock timestamp must be set before starting |
| `stream.close()` from another thread | User cancellation, service shutdown, task termination | Stops immediately or after flush; does not guarantee draining all callbacks |
| `stream.close()` from `onEvent` | Stop once a business condition is met | Callbacks from an already-received batch/pipeline may still run; make handlers idempotent |
| `startAsync()` then `close()` | Main thread must continue other work | Can close too early if the `try` block exits immediately |
| `stop()` on Java 20+ | Want to stop and wait to consume already-recorded events | Do not call `stop()` **directly inside a callback**, as it can block forever; unavailable in `--release 17` examples |

**Distinguishing `stop()` and `close()`:** `RecordingStream.stop()` is a new API from **Java 20**, also used in modern JDKs to stop and wait until the recording's events are consumed; `close()` exists from the base API and works when writing Java 17+ examples. Using `stop()` in a program compiled with `--release 17` fails because the API did not exist in Java 17.

## 5. Thread Running Callbacks When Calling `start()`

Per the `EventStream` contract:

- `start()` executes actions **on the current thread**. If you call `start()` from `main`, `onEvent` actions are dispatched on `main` during streaming.
- `startAsync()` executes actions **on a separate thread** managed by the stream.
- Even when callbacks run on the current thread, **JFR can still generate events from other JVM threads**. The thread **producing an event** and the thread **receiving the callback** are two different concepts.
- Callbacks may be invoked when the JVM flushes an event batch; do not assume `event.commit()` on one thread instantaneously triggers the callback on the thread running `start()`.

Example defining a custom event and registering a handler (**snippet placed inside a class/method, not a standalone file**):

~~~java
@jdk.jfr.Name("demo.Ping")
public static class Ping extends jdk.jfr.Event {
    public String message;
}

// Inside a method, after creating RecordingStream stream:
Thread caller = Thread.currentThread();

stream.enable(Ping.class).withoutThreshold();
stream.onEvent("demo.Ping", event -> {
    System.out.println(event.getString("message"));
    System.out.println(
            Thread.currentThread() == caller);
});
~~~

If the enclosing class can create `Ping` events and another thread calls `commit()` while `stream.start()` is running, the handler runs on the **thread that called `start()`**. Documentation does not guarantee **timing, counts**, or **cross-batch ordering** like a synchronous event bus. Do not write tests expecting the callback to run right after `new Ping().commit()`.

### Avoid Holding Callbacks for Too Long

Callbacks execute inside `start()`'s streaming processing loop. If a callback performs slow I/O, blocks on the network, or holds locks for a long time, processing subsequent events can be delayed, increasing monitoring latency. For real applications:

- Keep handlers short; extract needed data and pass it to a separate queue/consumer if heavy processing is needed.
- Avoid locks that could deadlock with threads calling `close()` or emitting events.
- Account for possible missed/dropped events due to configuration, storage limits, buffers, and flush cycles; JFR is not a message queue guaranteeing per-event delivery.
- Do not hold references to `RecordedEvent` outside the callback if object reuse is enabled on the stream. Per `EventStream`'s contract, `RecordedEvent` objects may be reused; if you need to keep an event after the callback, consider `setReuse(false)` or **copy the required fields**.
- Do not attach absolute real-time meaning to `onFlush`: it reflects flushed batches, not a millisecond-exact callback clock.

## 6. Comparing `start()` with `startAsync()` and `awaitTermination()`

| Method | Returns immediately? | Where do callbacks run? | Typical scenario |
| --- | --- | --- | --- |
| `start()` | **No**; blocks until stream ends | **Calling thread** | Dedicated monitoring thread, CLI task running until stopped |
| `startAsync()` | Usually **returns after launching the processing thread**, does not wait for stream end | **A separate stream thread** | Application needs to continue work on the calling thread |
| `awaitTermination()` | **Blocks** until termination/close or interrupted | Does not start stream; only waits | Waiting for `startAsync()` to finish |
| `awaitTermination(Duration)` | Blocks **at most the specified time**, unless terminated early/interrupted | Not an auto-close mechanism | Bounded wait for an already-started stream |

With `startAsync()`, the following is a **sensible structural pattern**:

~~~java
try (var stream = new RecordingStream()) {
    stream.enable("jdk.CPULoad")
            .withPeriod(Duration.ofSeconds(1));
    stream.onEvent("jdk.CPULoad", event -> {
        // Process events without blocking main at startAsync().
    });

    stream.startAsync();
    doSomeOtherWork(); // Application-defined method.
    stream.close();
}
~~~

This is an **illustrative snippet**, needing imports for `RecordingStream`/`Duration` and an implementation of `doSomeOtherWork()`. `startAsync()` lets the calling thread **run `doSomeOtherWork()`**. Ensure the stream stays alive while that work proceeds. If the `try` block closes right after `startAsync()`, the stream may close too early, before any event is processed.

If only a bounded wait is needed:

~~~java
stream.startAsync();
stream.awaitTermination(Duration.ofSeconds(3));
// 3 seconds elapsing does NOT mean the stream stopped by itself.
// Call close() if you actually want to terminate it.
stream.close();
~~~

This is an illustrative snippet inside a method that may declare `throws InterruptedException`. `awaitTermination(Duration)` can return due to timeout **while the stream is still running**. Do not equate it with `setEndTime(Instant)`, because `setEndTime` is what configures **closing the stream at a timestamp**.

## 7. Error Handling and Stream Lifecycle

### 7.1. `IllegalStateException` When Called in the Wrong State

`start()` and `startAsync()` start stream processing lifecycle; per the API, they can throw `IllegalStateException` if the stream has already been started or closed. Do not call `start()` a second time on the same `RecordingStream` just to “wait for more events”. If a new monitoring session is needed, create a new `RecordingStream` and reconfigure it.

Creating a stream can also fail (e.g., JVM lacking Flight Recorder support or inaccessible repository location). These cases must be handled/logged explicitly; do not assume every stripped-down runtime has full JFR modules and configuration.

### 7.2. `onError` Does Not Replace All `try/catch`

~~~java
stream.onError(error -> {
    System.err.println("JFR action error: " + error);
});
~~~

This is an **illustrative snippet after creating `stream`**. `onError(Consumer<Throwable>)` handles unexpected errors in actions/callbacks detected by JFR; if unregistered, the default may print a stack trace to stderr. `onError` itself should not throw further errors. Errors during stream creation, bad configuration, or `IllegalStateException` from invalid lifecycle calls still need handling at the appropriate creation/startup layer.

### 7.3. `onClose` and Exit Conditions

~~~java
stream.onClose(() -> {
    System.out.println("JFR stream closed");
});
~~~

Use `onClose` when you need to know the stream closed to clean up state or mark completion. Do not assume `onClose` always runs on `main`: it is an action tied to the close event and may run in the context of the stream or the thread calling `close`; the API also specifies that if registered after the stream is already closed, the callback runs immediately on the current thread.

`close()` is allowed to be called again on an already-closed stream with no additional effect. However, **closing does not guarantee every action has finished before `close` returns**; if draining all recording events is required, check `stop()` on supporting JDKs and avoid calling it inside a callback.

### 7.4. Do Not Block UI Threads or Request Threads

In GUI applications, HTTP servers, or concurrent request-processing systems, calling `start()` directly on the UI thread or a request-serving thread can freeze the UI or hang requests indefinitely. Instead:

- Call `startAsync()`, holding the stream's lifecycle inside a dedicated service/component.
- Or create a dedicated monitoring thread, place `start()` on that thread, and proactively stop with `close()` on service shutdown.
- Establish resource lifecycle policies, data limits (such as `setMaxAge`/`setMaxSize`), and clear error handling before running continuously.

The decision to make is **not just** “use `start` or `startAsync`”, but **which thread is allowed to wait, who owns the stream, and which thread has authority to terminate it**.

## 8. Stopping from a Callback: Batching and Blocking Considerations

A useful case is stopping once a desired event is seen:

~~~java
java.util.concurrent.atomic.AtomicBoolean finished =
        new java.util.concurrent.atomic.AtomicBoolean();

stream.onEvent("demo.Ping", event -> {
    if (finished.compareAndSet(false, true)) {
        // Received a matching event.
        stream.close();
    }
});
~~~

This snippet sits inside a method after creating `stream` and setting up the `demo.Ping` event type; it **does not emit events itself**. Because JFR delivers events in batches, calling `close()` in a callback **does not guarantee zero additional callbacks will run** before streaming actually ends. `AtomicBoolean` ensures the stop logic triggers only once. Application code must tolerate callbacks seeing events that were already buffered.

**Modern version warning:** starting in Java 20, `RecordingStream.stop()` allows stopping the recording and **waiting for all events in the recording to be consumed**. Oracle's documentation warns **not to call `stop()` from an action such as `onEvent`** because it can cause **indefinite blocking**; use `close()` if interrupting the stream from an action. The Java 17+ `start()` examples here use `close()` for broad compatibility without requiring newer APIs.

To prevent the application from hanging when **no matching event occurs**, real designs should have an independent stop mechanism (overall timeout, shutdown hook, coordinator thread, or `setEndTime`), rather than relying solely on an event type that may never happen.

## 9. Event and Timing Limitations You Should Not Ignore

- `RecordingStream` reads events via **JFR Event Streaming**, where events can be delivered in **batches/flushes**; do not equate it with a synchronous call like `event.commit()` directly invoking `onEvent`.
- When you need a specific event, you must **enable the right event** and set compatible thresholds/periods: e.g., `enable("jdk.ThreadSleep").withoutThreshold()` or `enable("jdk.CPULoad").withPeriod(Duration.ofSeconds(1))`. Some events may not be emitted under current runtime conditions.
- Event delivery within a batch is ordered by event end time if sorting is enabled, but do not assume all batches across a session form a strict global order; JFR is not an event bus guaranteeing immediate per-event arrival.
- If a run is short or closed early, you may **miss** already-created events. `close()` does not promise to drain everything; consider `stop()` on newer JDKs when the goal is preserving recorded batches.
- Handlers may receive a reused `RecordedEvent` if reuse is enabled. Do not hold that object past the callback unless you understand `setReuse`; extract needed primitives/`String`s and pass them to an internal queue.
- JFR has storage/CPU cost even though it is optimized for observability. For long-lived streams, decide lifetime, event types, and storage limits.

## 10. Common Misconceptions

| Mistake | Why It Is Wrong | Right Approach |
| --- | --- | --- |
| “`start()` just starts and returns immediately.” | It **blocks** on the calling thread for the duration of streaming. | Use `startAsync()` or a dedicated thread if blocking is undesired. |
| Placing `close()` right after `start()` on the same thread | `close()` will not run until `start()` returns. | Stop from another thread, callback, or end time. |
| Thinking `try-with-resources` auto-exits upon entering `start()` | `close()` runs automatically **when leaving** `try`, not while stuck inside `start()`. | Design a termination condition before calling. |
| Using `awaitTermination(Duration)` as a stop command | It only waits with a timeout; **it does not close** the stream. | `close()` or `setEndTime`/`stop()` (on appropriate JDK). |
| Calling `start()` twice on the same stream | Invalid lifecycle; may throw `IllegalStateException`. | Create a new stream for a new session. |
| Assuming the `onEvent` handler runs on the thread that committed the event | With `start()`, actions run on the **thread calling `start`**. | Distinguish producer from consumer. |
| Assuming `event.commit()` makes the callback run immediately | Events involve batching/flushing and scheduling. | Design asynchronous handling around JFR delivery. |
| Calling `stop()` inside `onEvent` | Can deadlock/block forever waiting for event consumption. | Use `close()` from callbacks; `stop()` when appropriate from a coordinator thread. |
| Relying solely on a rare event to terminate | If the event never arrives, `start()` can block forever. | Add an end time or independent shutdown mechanism. |
| Closing the stream right after `startAsync()` | Stream may close before events are received. | Keep scope/lifecycle alive long enough. |
| Callback performing long I/O or blocking | Slows event processing on the streaming thread. | Keep handlers short; offload heavy work. |
| Assuming `close()` synchronizes with all callbacks | API does not guarantee all actions finished before `close` returns. | Design around `close`/`stop` semantics and verify drain policy. |
| Treating event counts as fixed output across JVMs | Event counts and flush timing vary. | Assert only guaranteed lifecycle relationships; test events conditionally. |

## 11. Checklist When Using `RecordingStream.start()`

- [ ] JVM has the `jdk.jfr` module and Flight Recorder support; project uses current APIs (Java 17+ for example code).
- [ ] `RecordingStream` is created in a scope with a clear owner, typically `try-with-resources`.
- [ ] Desired events are enabled with appropriate thresholds/periods.
- [ ] Important handlers are registered before streaming so the startup window is not missed.
- [ ] Identified **which thread will be blocked** when calling `start()`; not a UI/request thread unless intended.
- [ ] Established at least one **independent stop mechanism**: `setEndTime`, closing from another thread, or an event with guards and fallbacks.
- [ ] Did not place the only stream-closing logic **after `start()`** on the same thread.
- [ ] Handlers execute briefly, avoid deadlocks, and do not retain reused `RecordedEvent` instances past callback lifetime.
- [ ] Distinguished `close()` and `stop()` (Java 20+) when deciding whether event draining is required.
- [ ] `onError`/`onClose` are used when helpful for diagnostics or lifecycle management; error handlers do not throw.
- [ ] Production policies exist for runtime duration, storage limits, event volume, and shutdown.
- [ ] Program is tested for the case where **no events appear**, not only when events occur.

## 12. Practice Exercises

1. Run `JfrBlockingCloseDemo`. Predict why `main: after start` must appear **after** `worker: closing`. Change the helper thread's sleep duration; what about the **ordering** must still hold?
2. Run `JfrEndTimeDemo` and measure total program runtime with a wall clock. Explain why you should not write a test requiring duration to equal exactly 2,000 ms.
3. Add an `onEvent("jdk.CPULoad", ...)` handler printing a CPU value. Increase end time sufficiently; explain why the number of lines/events can differ between runs.
4. Write `new RecordingStream(); stream.start(); stream.close();` on the same thread (with JFR available). Explain why that is a design bug if there is no other stop mechanism.
5. Replace `stream.start()` in a task with `stream.startAsync()`; let the main thread perform work, then close the stream when finished. Compare callback threads.
6. Try `awaitTermination(Duration.ofSeconds(1))` after `startAsync()`; when it returns on timeout, why can the stream still be running?
7. Define a custom `jdk.jfr.Event`, enable it with `enable(MyEvent.class)`, emit events from another thread, and verify the handler runs on the thread calling `start()`.
8. Read the Java 25 Javadoc for `RecordingStream.stop()` and explain why calling `stop()` directly in `onEvent` can block indefinitely, whereas `close()` is better suited for interrupting.
9. Design a safe shutdown mechanism for a JFR monitoring service: who creates the stream, who closes it, which thread runs callbacks, and how to avoid resource leaks when startup fails.
10. Write a test verifying the order `before → close from helper → after` instead of asserting how many JFR events were delivered in 700 ms.

## 13. Current Standard References

- [Oracle Java SE 25 – RecordingStream](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): `start`, `startAsync`, `close`, `stop`, `enable`, and `RecordingStream` lifecycle.
- [Oracle Java SE 25 – EventStream](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): callbacks running on current thread with `start()`, closing, error handling, batching, and `awaitTermination`.
- [Oracle JFR API Guide – Create Event Stream in Process, Active](https://docs.oracle.com/en/java/javase/25/jfapi/create-event-stream-process-active.html): example using `RecordingStream` in the JVM and confirmation that `start()` blocks until closed.
- [OpenJDK JEP 349 – JFR Event Streaming](https://openjdk.org/jeps/349): official feature introduced in Java 14.
- [Oracle Java 17 – RecordingStream API](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): API usable when compiling examples with `--release 17`.

**Takeaway:** `RecordingStream.start()` is not “start and return”—it **occupies the calling thread to process JFR events** and returns only when streaming ends. Configure events and handlers beforehand, **design a stop mechanism before blocking**, and choose `start()` or `startAsync()` based on thread management and application lifecycle needs.