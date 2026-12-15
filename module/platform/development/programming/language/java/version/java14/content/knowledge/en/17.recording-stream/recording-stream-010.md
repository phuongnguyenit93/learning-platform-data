# Avoiding Application Exit Before `RecordingStream`'s Async Thread Processes Events

## 1. The Problem: `startAsync()` Does Not Mean Events Were Already Received

`jdk.jfr.consumer.RecordingStream` is an API for **recording and consuming Java Flight Recorder (JFR) events while the JVM is running**. It lets you register callbacks with `onEvent(...)` and start streaming. An important choice is between the two startup methods:

- `start()`: begins event processing **synchronously**, and the call blocks the current thread until the stream terminates.
- `startAsync()`: begins processing **asynchronously** on another thread and **returns control to calling code** without waiting for callbacks to finish running.

Consequently, the following code sequence **does not prove that events were processed**:

```java
stream.startAsync();
performWork();          // May emit JFR events.
System.out.println("Done");
```

This is an illustrative snippet inside a method that already has a `RecordingStream` variable `stream` and an appropriate `performWork()` method. `Done` only indicates the calling thread reached the print statement; the `onEvent` callback may still not have received the event. Events take time to be committed, fed into recording/streaming machinery, and delivered to consumers. Having `Event.commit()` return **does not mean** the callback has run.

**Lesson topic:** how to keep an application from exiting prematurely, avoid closing `RecordingStream` too early, and avoid checking results before asynchronous processing has actually completed.

**Version context:** JFR Event Streaming was introduced in **Java 14** (JEP 349) and remains the applicable API in modern Java 17/21+. Examples use Java 17 or later, **without** preview syntax or legacy workarounds.

## 2. Understanding the RecordingStream Lifecycle Properly

A common usage flow:

1. Create `RecordingStream`.
2. Choose event types with `enable(...)` and adjust needed thresholds/settings.
3. Register `onEvent(...)` and `onError(...)` before starting.
4. Call `startAsync()`.
5. Let the application perform work and generate events.
6. **Keep the stream alive** until required callbacks are processed or the service receives a stop signal.
7. Close the stream with `close()`, usually via `try-with-resources` or `finally`.

Timing model:

```text
Calling/main thread          JFR processing thread
      |                            |
      | register onEvent           |
      | enable event type          |
      | startAsync()               |
      |--------------------------->| start processing stream
      | startAsync returns         |
      | work emits event           |
      | Event.commit()             |
      |                            | receive event after a delay
      |                            | run onEvent(...) callback
      |<------ latch signal -------|
      | confirm processed          |
      | close() stream             |
      v                            v
  application finishes       stream stops running
```

The delay between `commit` and callback **is not a bug**. It is an inherent characteristic of asynchronous processing and JFR's buffer/chunk mechanics. You should never assume a callback runs inside the same `commit()` call.

### Do Not Rely on Daemon-Thread Assumptions

A reasoning error is assuming “`startAsync()` definitely creates a daemon thread so when `main` returns the JVM exits”, or conversely “the JFR thread will keep the JVM alive so there is no need to close the stream”. **Do not build lifecycle logic on an assumption about daemon status**: implementation details and runtimes can differ, while frameworks, containers, `System.exit(...)`, or external shutdown can still terminate the application.

What must be ensured at design level is: **the code owning `RecordingStream` is responsible for keeping the stream alive while needed and closing it when finished**. Daemon status is not a mechanism for confirming callbacks processed events.

## 3. Anti-pattern: Closing the Stream Immediately After `startAsync()`

The snippet below looks like clean resource management yet easily loses the chance to consume events:

```java
// Risk-illustration snippet; depends on DemoEvent and event variable.
try (RecordingStream stream = new RecordingStream()) {
    stream.enable(DemoEvent.class);
    stream.onEvent("demo.DemoEvent",
            event -> System.out.println("Received"));
    stream.startAsync();
    new DemoEvent().commit();
} // close() runs immediately when the try block ends.
```

Because `startAsync()` does not wait for callbacks, `try-with-resources` can call `close()` **before** the consumer processes the event. The `Received` output is not guaranteed to appear. This is an **anti-pattern example**, not a complete program since `DemoEvent` is not defined.

**The fault is not `try-with-resources`.** That construct is great for guaranteeing `close()`; the fault is **the stream's lifetime scope was cut too short** relative to the asynchronous work needing completion. The fix is waiting for the right completion signal **inside** the `try` block, then letting it close the stream at the end.

Similarly, calling `System.exit(0)` or asking a container to stop right after `startAsync()` can prevent processing from finishing. Calling `startAsync()` cannot be taken as proof that events were received.

## 4. Solution for Short-Lived Programs: `CountDownLatch` Waiting for the Callback

When the problem has **a specific event** that must be received before finishing, `CountDownLatch` is a clear synchronization mechanism:

- Initialize `CountDownLatch(1)`.
- Register `onEvent(eventName, callback)`.
- When the callback receives the expected event, store the result and call `countDown()`.
- Main code calls `await(timeout, TimeUnit.SECONDS)`.
- If the wait times out, report an error explicitly; if the consumer errors, handle the error.
- Only **after** verifying the result does the `try-with-resources` block finish and call `close()`.

`CountDownLatch.await(...)` establishes a synchronization relationship between the callback and the waiting thread. When the callback decrements the latch to 0, the main thread wakes up and can safely use the recorded result without guessing how long is long enough. The example below also uses `AtomicReference` to pass data/errors across thread boundaries explicitly.

### Complete Java 17+ Program

Save the entire snippet below as **`Main.java`**. It uses a **custom JFR event** to produce a testable result without depending on whether the JVM happens to emit GC, CPU sample, or socket events within a few seconds.

```java
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.consumer.RecordingStream;

public class Main {
    @Name("demo.TaskCompleted")
    @Label("Task Completed")
    static class TaskCompleted extends Event {
        String taskId;
        int items;
    }

    public static void main(String[] args) throws Exception {
        CountDownLatch signal = new CountDownLatch(1);
        AtomicReference<String> observed = new AtomicReference<>();
        AtomicReference<Throwable> failure = new AtomicReference<>();

        try (RecordingStream stream = new RecordingStream()) {
            stream.enable(TaskCompleted.class).withThreshold(Duration.ZERO);

            stream.onEvent("demo.TaskCompleted", recorded -> {
                observed.set(recorded.getString("taskId")
                        + ":" + recorded.getInt("items"));
                signal.countDown();
            });
            stream.onError(error -> {
                failure.compareAndSet(null, error);
                signal.countDown();
            });

            stream.startAsync();

            TaskCompleted event = new TaskCompleted();
            event.taskId = "JOB-7";
            event.items = 3;
            event.commit();

            if (!signal.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Timed out waiting for JFR event");
            }
            if (failure.get() != null) {
                throw new IllegalStateException("JFR consumer failed", failure.get());
            }

            System.out.println("RECEIVED=" + observed.get());
            System.out.println("HANDLER_FINISHED=true");
        }

        System.out.println("STREAM_CLOSED=true");
    }
}
```

**Compile and run with JDK 17 or later:**

```bash
javac --release 17 -encoding UTF-8 Main.java
java Main
```

**Verified stdout in a JFR-enabled environment:**

```text
RECEIVED=JOB-7:3
HANDLER_FINISHED=true
STREAM_CLOSED=true
```

The wait window is **at most 10 seconds**, not a fixed delay. If the runtime is overloaded, the stream fails, or the event does not arrive, the program reports an error instead of printing a fake success result. An appropriate timeout for a real application should be chosen based on event recording/consumption latency and operational requirements.

### Why Does the Example Work?

1. **`@Name("demo.TaskCompleted")`:** sets the JFR event identifier name. `@Label` is a display label; the callback filters by **type name** `demo.TaskCompleted`.
2. **`stream.enable(TaskCompleted.class)`:** enables this event before streaming. `withThreshold(Duration.ZERO)` allows even ultra-short events so the example can be recorded.
3. **`stream.onEvent(...)`:** registers the handler in advance. The callback extracts the `taskId` and `items` fields from `RecordedEvent`.
4. **`stream.startAsync()`:** returns while stream processing occurs asynchronously. The next lines emit the event via `event.commit()`.
5. **`signal.await(10, TimeUnit.SECONDS)`:** keeps the main thread **from leaving the `try` scope** until the callback signals completion. This prevents closing the stream prematurely.
6. **`stream.onError(...)`:** records consumer errors into `failure` and wakes up the waiting thread so it does not sit until timeout when a callback fails.
7. **`try-with-resources`:** after succeeding or hitting an error/timeout, the stream is closed. Printing `STREAM_CLOSED=true` runs only on the success path after exiting the `try` block.

**Important meaning of the latch:** `CountDownLatch(1)` only proves **one matching callback ran**. If a stream records multiple events and the application needs to process *all* of them, a different completion protocol is needed (known count, sentinel event, producer/consumer synchronization, or managed lifecycle); never infer “received one event” means “no unprocessed events remain”.

## 5. Why `Thread.sleep(...)` Is Not a Primary Solution

A common workaround:

```java
stream.startAsync();
produceEvents();
Thread.sleep(1000); // Merely guessing 1 second is enough.
```

This is an illustrative snippet inside a method where `produceEvents()` is defined. It might “work” in one trial yet **does not guarantee** callbacks finished. JFR processing time can vary with load, buffering, CPU, GC, CI environment, and OS.

If the sleep is too short, tests flake. If the sleep is very long, the program is needlessly slow. When the consumer hits an error, `sleep` also fails to report that events were not processed.

**Preferred alternatives:**

- Known exact event awaited: `CountDownLatch` or `CompletableFuture` completed when the callback receives the event.
- Waiting for multiple items: synchronization by count or explicit producer/consumer state.
- Long-lived service: tie `RecordingStream` to service lifecycle and shutdown signals.
- Reading a recording after a period: explicitly design start time, stop time, data verification, and storage location, rather than treating sleep as proof events reached callbacks.

`Thread.sleep` can be used to **simulate workload or create an observation interval**, but it does not replace a “work completed” signal.

## 6. Distinguishing `awaitTermination()` from Waiting for **an Event**

`RecordingStream`/`EventStream` provides these methods:

```java
stream.awaitTermination();
stream.awaitTermination(java.time.Duration.ofSeconds(10));
```

These are illustrative calls inside a method with a suitable `stream`. Meaning: **wait for the stream to end**, not “wait for the next event” or “wait for a specific callback”. If the stream runs continuously, awaiting termination can keep waiting indefinitely even though the target event was already processed long ago.

| What Do You Want to Wait For? | Appropriate Tool | Do Not Confuse With |
| --- | --- | --- |
| Callback receiving `demo.TaskCompleted` | `CountDownLatch` counted down by callback | `awaitTermination()` |
| Async result with data or error | `CompletableFuture` completed by callback | `Thread.sleep(...)` |
| Entire stream having terminated | `awaitTermination(...)` in a design with stop logic | “Event arrived” |
| Stopping and releasing resources | `close()` via `try-with-resources`/`finally` | “Closing guarantees unread events finished processing” |

The `awaitTermination(Duration)` form is a bounded wait overload, yet **does not return a Boolean confirming a specific event**. So do not replace `signal.await(...)` in the example with `stream.awaitTermination(Duration.ofSeconds(10))` and infer `observed` definitely has data.

When you want to consume events continuously until a stop request arrives, a sensible approach is designing a clear stop path and then awaiting termination within a suitable bound. That differs from the one-shot case needing just one callback.

## 7. Long-Running Services: Managing the Stream with Application Lifecycle

In servers, services, or background daemons, there is usually **no fixed count of events** to wait for. The goal is capturing events throughout the service's uptime and then stopping in a controlled way.

A structural pattern could be:

```java
// Illustrative snippet inside a lifecycle-management method.
// shutdownSignal is a CountDownLatch created/controlled by the application.
// handleEvent is an already-defined processing callback.

try (RecordingStream stream = new RecordingStream()) {
    stream.enable("jdk.JavaMonitorEnter")
            .withThreshold(java.time.Duration.ofMillis(20));
    stream.onEvent("jdk.JavaMonitorEnter", event -> handleEvent(event));

    stream.startAsync();

    // Service does not exit try immediately after startAsync().
    shutdownSignal.await();
} // Stream is closed when the application actually receives a stop request.
```

This is an **integration pattern**, not standalone runnable code: `shutdownSignal` and `handleEvent` must be defined by the system owning the service. This latch is a **shutdown signal from the application lifecycle**, not a signal waiting for the first event.

A complete design should specify:

1. **Who owns the stream?** Which component creates it and is responsible for closing it?
2. **When does it start?** Typically after configuring events and callbacks, before the workload window to observe.
3. **When does it stop?** On service shutdown, task completion, or administrative stop command.
4. **Where are errors handled?** Register `onError(...)`, route diagnostics to appropriate logging, and signal if the consumer cannot continue.
5. **Does data need to be retained?** When long-term analysis storage is needed, choose an appropriate JFR recording/dump mechanism; real-time callbacks do not replace a storage strategy.
6. **How are resources released?** Close the stream on the normal shutdown path, even if the main thread is interrupted or another task throws an error.

**Note:** When the JVM is killed abruptly, a process crashes, or a container is force-stopped, there is no promise every buffered event was delivered to callbacks before exit. Therefore, for critical diagnostic data, design appropriate shutdown/retention and do not treat streaming as a durable message queue with absolute delivery guarantees.

## 8. Where Do `start()` and `startAsync()` Differ?

| Criterion | `start()` | `startAsync()` |
| --- | --- | --- |
| Does the call wait for stream processing lifecycle? | Yes, blocks calling thread until stream ends | No, returns early |
| How do callbacks run? | Processes events inside synchronously started streaming | Processes events on another thread |
| Calling thread continues other work right after start? | No, unless another thread manages stopping | Yes |
| When appropriate? | A dedicated program/worker consuming the stream | App runs business logic while observing JFR |
| Must have a stop path and close stream? | Yes | Yes |
| Does the call returning prove target events were received? | Cannot arbitrarily infer event counts from termination | No |

You can use `start()` on a dedicated thread when continuous consumption is desired; or use `startAsync()` and synchronize explicitly with the rest of the application. **Neither choice automatically turns event consumption into “exact, complete, durable” processing.**

In applications with frameworks managing thread pools, schedulers, or lifecycles, integrate opening/closing the stream into the proper component instead of placing an arbitrary wait loop inside an HTTP request handler or UI.

## 9. Common Race Conditions

### 9.1. Callback Registered After Starting

```java
// Do not arrange like this:
stream.startAsync();
stream.onEvent("demo.TaskCompleted", event -> process(event));
```

This is an illustrative snippet where `process` is undefined. Events can occur before the callback is registered or before configuration completes, causing the initial phase to be missed. **Configure and register callbacks before starting the stream.**

### 9.2. Reading the Result Immediately After `startAsync()`

```java
AtomicReference<String> latest = new AtomicReference<>();

stream.onEvent("demo.TaskCompleted", event ->
        latest.set(event.getString("taskId")));
stream.startAsync();

System.out.println(latest.get()); // May still be null.
```

Seeing `null` in the example does not necessarily prove the stream failed; the callback may simply not have run yet. Wait for an update signal if the application needs that result to make decisions.

### 9.3. Starting and Closing in the Same Very Short Method

```java
static void badLifecycle() {
    try (RecordingStream stream = new RecordingStream()) {
        stream.startAsync();
    }
}
```

This method is **syntactically valid** inside a class importing `RecordingStream`, yet closing happens right after `startAsync()`. If you expect to process events afterward, this lifecycle fails that goal.

### 9.4. Not Handling Errors in Callbacks

If a callback can throw an exception, do not silently let the main thread proceed as if all data were processed. Instead:

- Register `onError(...)` to detect issues in stream processing.
- For important business operations, handle exceptions within the callback's scope and propagate error state to waiting threads via a thread-safe mechanism.
- Do not let a callback wait forever on the very thread responsible for reading events, as that can stall the stream.
- Limit heavy work or blocking operations inside callbacks; if needed, hand off data to a bounded queue/executor and monitor processing latency at that layer.

In the verified `Main.java`, `onError` updates `AtomicReference<Throwable>` and wakes the latch. Errors are thus reported to the main thread instead of turning into hard-to-diagnose timeouts.

### 9.5. Treating `close()` as a Way to “Wait for Everything to Finish”

`close()` primarily serves to **terminate the stream and release resources**. Do not treat having just called `close()` as proof that every pending event passed through callbacks. Designs must distinguish the workload's completion signal, the callback-processed signal, and the stream/recording stop instant.

If saving the **entire recording** for offline analysis is required, consider JFR recording/dump APIs and appropriate retention policies; do not substitute data-retention requirements with an assumption that every real-time callback definitely ran.

## 10. Timeouts, Interruption, and Cleanup

In the example:

```java
if (!signal.await(10, TimeUnit.SECONDS)) {
    throw new IllegalStateException("Timed out waiting for JFR event");
}
```

`await` returns `false` if the timeout expires before the latch reaches 0. This is a **bounded** wait mechanism so a stream failure does not hang the application indefinitely. In real applications, timeout duration should be sized based on load, consumption latency, and business requirements; do not treat 10 seconds as a universal standard.

If the waiting thread is **interrupted**, `CountDownLatch.await(...)` throws `InterruptedException`. With `try-with-resources`, the stream is still closed along the exceptional exit path. When writing APIs that cannot propagate `InterruptedException`, you usually need to restore the interrupt flag with `Thread.currentThread().interrupt()` when catching the exception, then handle stopping appropriately.

**Distinguish these situations:**

- **Event-processing timeout:** callback did not confirm the event within the allowed window.
- **Consumer error:** callback/stream reported an error; report the specific cause rather than assuming it was merely slow.
- **Intentional shutdown:** application requested stopping; close the stream per the defined lifecycle.
- **Crash/forced termination:** cannot guarantee opportunity for further processing or normal cleanup.

Do not write a busy-wait `while (...)` loop checking an unsynchronized Boolean variable. Use `CountDownLatch`, `CompletableFuture`, or proper synchronization primitives to avoid both race conditions and wasted CPU.

## 11. Testing Asynchronous Lifecycle

When writing unit/integration tests for `RecordingStream`, verify at least:

| Case | What to Verify |
| --- | --- |
| Stream enabled and callbacks registered before `startAsync()` | Event types and handlers are configured properly |
| Target event committed | Callback receives the event **within the test deadline** |
| Callback receives data | Fields read from `RecordedEvent` are accurate, not merely checking “a callback ran” |
| Success path | Mark completion **only after** callback signal |
| Timeout path | Test fails explicitly; do not print fake “success” |
| Stream reports error | Error is forwarded to waiting thread; not silently lost |
| Exception/interrupt occurs | Stream is still closed on exit path |
| Application stops normally | Stop signal exists, stream is closed |
| Multiple consecutive events | Do not infer a latch of count 1 processed everything |

For tests needing to receive events of a specific type, defining a custom event like `demo.TaskCompleted` makes test conditions more meaningful than hoping the JVM happens to emit `jdk.GarbageCollection` or `jdk.CPULoad` within a very short interval.

**Do not assert the exact instant a callback runs**, because scheduling and JFR buffering make event delivery timing variable. Instead verify **eventually received within a reasonable bound**, and always release the stream at the end of the test.

## 12. Practice Checklist

Before deploying `RecordingStream.startAsync()`:

1. **Did I register `onEvent` and `onError` before starting?**
2. **Does something hold the stream reference and own responsibility for `close()`?**
3. **For short tasks, how does the main thread wait for callbacks?** Is there a timeout and error distinction?
4. **For long-lived services, where are shutdown signals and cleanup managed?**
5. **Am I confusing `Event.commit()` with callbacks having already run?**
6. **Am I confusing `awaitTermination()` with “event received”?**
7. **Am I relying on `Thread.sleep` or daemon-thread assumptions to decide termination?**
8. **If all events must be processed, is the completion protocol stronger than a count-1 latch?**
9. **If the JVM stops abruptly, can the system tolerate losing unprocessed streaming events?**

**Takeaway:** `startAsync()` lets the application continue work without being blocked by JFR reading, yet **does not guarantee callbacks ran before the current code finishes**. Design stream lifecycles explicitly: configure before starting, wait for proper completion signals when needed, handle errors and timeouts, and close the stream at the right point. Correct asynchronous code does not rely on “sleeping long enough” or the JVM happening to stay alive.

### Official References

- [JEP 349 — JFR Event Streaming (Java 14)](https://openjdk.org/jeps/349).
- [Java SE API — RecordingStream](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html).
- [Java SE API — EventStream](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html).
- [Java SE API — CountDownLatch](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CountDownLatch.html).
- [Java SE API — Event](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/Event.html).