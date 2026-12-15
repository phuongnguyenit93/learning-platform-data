# Waiting for RecordingStream to Terminate: Interruptible or Timed

## Objectives

In Java Flight Recorder (JFR), `RecordingStream` allows an application to **receive JFR events while the JVM is still running**. When `startAsync()` is called, receiving and processing events happens asynchronously. If the coordinating method needs to **wait until the stream finishes**, Java provides two overloads:

- `awaitTermination()`: waits until the stream terminates or the waiting thread is interrupted.
- `awaitTermination(Duration timeout)`: waits up to a **maximum duration**, and can also be interrupted.

Both **return `void`**, both can throw `InterruptedException`, and **neither closes the stream**. This is an important difference from some other concurrency APIs such as `ExecutorService.awaitTermination(...)`, which has a `boolean` return value.

After this lesson, you will:

- Understand the `RecordingStream` lifecycle: configure → `startAsync()` → process events → `close()` → terminate.
- Grasp the exact contract of `awaitTermination()` and `awaitTermination(Duration)`.
- Distinguish **timeout**, **interruption**, and **closed stream**.
- Handle `InterruptedException` properly, including **restoring the interrupt flag** when catching the exception in a layer that cannot or does not want to propagate it upward.
- Use `try-with-resources` and `finally` to avoid forgetting to close the stream.
- Know how to use `onClose(...)`, `CountDownLatch`, or safely updated cross-thread flags when you need to distinguish termination from a wait timeout.
- Choose between `start()` (synchronous), `startAsync()` plus `awaitTermination(...)`, and `setEndTime(...)` when you want the stream to stop automatically at a timestamp.
- Compile and run **Java 17+** examples, verifying timeout, interruption, and explicit closing accurately.

**Current Java scope:** JFR Event Streaming was added in **Java 14** ([JEP 349](https://openjdk.org/jeps/349)), and the `jdk.jfr.consumer.RecordingStream`/`EventStream` APIs remain supported in modern Java. Examples use **JDK 17+**, requiring neither `--enable-preview` nor external libraries outside the JDK.

## 1. What Is RecordingStream Used For?

`RecordingStream` belongs to module **`jdk.jfr`**, package **`jdk.jfr.consumer`**. It starts a recording stream from the **current JVM** to consume JFR events, such as CPU load, GC, I/O activity, contention, or application-created custom events.

Typical usage pattern:

~~~java
import java.time.Duration;
import jdk.jfr.consumer.RecordingStream;

// Illustrative snippet inside a method that throws InterruptedException.
try (RecordingStream stream = new RecordingStream()) {
    stream.enable("jdk.CPULoad")
          .withPeriod(Duration.ofSeconds(1));

    stream.onEvent("jdk.CPULoad", event -> {
        System.out.println(event);
    });

    stream.startAsync();
    stream.awaitTermination(Duration.ofSeconds(5));
}
~~~

Notable points:

1. `enable(...)` enables the event type of interest.
2. `onEvent(...)` registers the action invoked when a matching event arrives.
3. `startAsync()` begins processing on **another thread**, allowing the calling thread to continue.
4. `awaitTermination(Duration.ofSeconds(5))` waits **at most roughly 5 seconds**; it is not responsible for closing the stream automatically when the timeout expires.
5. Upon exiting `try-with-resources`, `close()` is called automatically to release resources.

**There is no fixed CPU output** for this example: the count of `jdk.CPULoad` events, callback timing, and metrics depend on the JVM, configuration, and actual workload.

### What Does Waiting for Termination Mean?

“Termination” in this context means **event processing has ended, or the stream has been closed and related actions have completed** per the `EventStream` contract. It **does not** mean the entire JVM stopped, all application threads finished, or a business task was confirmed.

`RecordingStream` performs observability/diagnostics; it is **not** a message broker or queue guaranteeing every business event is processed.

## 2. Lifecycle and Where awaitTermination Fits

You can picture it as:

~~~text
new RecordingStream()
        |
        v
enable(...), onEvent(...), onClose(...)
        |
        v
startAsync()
        |
        +----------------------------+
        |                            |
        v                            v
JFR processes events         Coordinating thread calls
on separate thread           awaitTermination(...)
        |                            |
        |                    +-------+---------+
        |                    |       |         |
        v                    v       v         v
close() requested          closed  timeout  interrupt
        |                    |       |         |
        v                    |       |         |
stream terminates <----------+       |         |
        |                            |         |
        v                            |         |
onClose(...)                         |         |
        |                            |         |
        +------> waiting thread can resume <---+
                        |
                        v
            finally / try-with-resources
                     close()
~~~

This diagram shows **the scenarios that can cause the wait call to return**, without claiming they all occur simultaneously. Crucially, **a timeout or interrupt is not equivalent to calling `close()`**.

Before waiting, start the stream properly. For asynchronous operation, use `startAsync()`; with synchronous `start()`, the `start()` call itself already blocks the current thread until processing ends.

## 3. Exact Two Overloads per the Java API

| API | Return Type | When It Exits | Notable Exceptions |
| --- | --- | --- | --- |
| `void awaitTermination()` | `void` | When actions finish/stream closes or waiting thread is interrupted | `InterruptedException` |
| `void awaitTermination(Duration timeout)` | `void` | Any of the above **or** the wait timeout elapses | `InterruptedException`; `IllegalArgumentException` if timeout is negative; `NullPointerException` if timeout is null |

These two methods are specified in the `EventStream` interface, and `RecordingStream` implements them.

### 3.1. It Does Not Return `boolean`

**Compile-time type error:**

~~~java
// Intentionally WRONG snippet, only to explain the error:
boolean finished = stream.awaitTermination(Duration.ofSeconds(3));
~~~

Invalid because the return type is **`void`**, not `boolean`. You cannot write `if (stream.awaitTermination(...))`.

Some familiar APIs have similar names yet different contracts, for instance:

~~~java
// API comparison snippet, NOT a RecordingStream call:
boolean ended = executor.awaitTermination(3, TimeUnit.SECONDS);
~~~

`ExecutorService.awaitTermination(long, TimeUnit)` returns `boolean` per the **executor** contract, but that rule does not apply to JFR's `RecordingStream` just because the name is similar.

### 3.2. There Is No Overload Accepting Pure Milliseconds

Pass `java.time.Duration`:

~~~java
stream.awaitTermination(Duration.ofMillis(200));
stream.awaitTermination(Duration.ofSeconds(5));
stream.awaitTermination(Duration.ofMinutes(1));
~~~

These are **illustrative calls**, assuming `stream` was created and started, and the method handles `InterruptedException`.

A negative `Duration` is invalid. An overly short `Duration` can end the wait before the JVM has time to emit meaningful events; the wait timeout and the **event emission period** are two separate settings.

**Recommendation:** When you want **an unbounded wall-clock wait**, use the no-arg overload `awaitTermination()`. When you want a clear bound, use a positive `Duration` with business meaning rather than relying on vague assumptions about `Duration.ZERO`.

## 4. Waiting Without a Timeout: awaitTermination()

Basic pattern:

~~~java
// Illustrative snippet; something elsewhere must actively close the stream.
try (RecordingStream stream = new RecordingStream()) {
    stream.enable("jdk.CPULoad")
          .withPeriod(Duration.ofSeconds(1));
    stream.startAsync();
    stream.awaitTermination();
}
~~~

Key points to understand:

- `startAsync()` launches asynchronous processing.
- `awaitTermination()` **blocks the calling thread** until the stream ends/closes or the thread is interrupted.
- If nothing causes the stream to terminate and nothing elsewhere calls `close()`, the wait **can block indefinitely**.
- `try-with-resources` **closes only when control exits the block**. If stuck waiting indefinitely right inside the block, there is no automatic trigger for `close()` to run.

Therefore, for a stream expected to run continuously, you must have a **real shutdown strategy**: an appropriate shutdown hook, a signal from a managing component, cancel/close from another thread, or setting an end time before starting. Do not expect `awaitTermination()` itself to decide when to stop.

### When Is It Appropriate?

- `main`/a worker needs to wait for a JFR stream running until the application manager issues a stop command.
- A monitoring component is closed by the service lifecycle; the coordinating thread waits for event processing to finish.
- Integration tests where another thread guarantees calling `close()` at a defined time.

**Do not use an unbounded wait** on an HTTP request thread, UI thread, or any execution path with a short deadline, unless that is an explicitly designed contract.

## 5. Waiting with a Timeout: awaitTermination(Duration)

~~~java
// Illustrative snippet, assuming stream was started with startAsync().
stream.awaitTermination(Duration.ofSeconds(3));
~~~

This call returns when:

1. The stream has ended/closed and related actions completed; **or**
2. The maximum wait duration has elapsed; **or**
3. The waiting thread is interrupted, in which case it throws `InterruptedException`.

**Key takeaway:** If three seconds pass while the stream is still running, the call **returns normally (`void`)**. It does not invoke `stream.close()` itself. Nor does it return a flag distinguishing “timeout” from “normal close”.

If the business goal is “wait at most three seconds and then stop observing”, **two actions** are needed:

~~~java
// Illustrative snippet; caller must handle InterruptedException.
try (RecordingStream stream = new RecordingStream()) {
    stream.enable("jdk.CPULoad");
    stream.startAsync();

    // Wait up to 3 seconds, but does NOT stop the stream by itself.
    stream.awaitTermination(Duration.ofSeconds(3));

    // Explicitly close when observation is no longer needed.
    stream.close();
}
~~~

This style **always closes the stream once the wait ends**, even if the wait returned because the stream already terminated. If you only want to close **on the branch that actually timed out**, you need an additional signal to distinguish the cases, such as an `onClose` callback updating state or a `CountDownLatch`; the `void` return itself cannot distinguish them.

### Using onClose to Track Stream Termination

~~~java
// Illustrative snippet; requires import java.util.concurrent.atomic.AtomicBoolean.
AtomicBoolean closed = new AtomicBoolean();

try (RecordingStream stream = new RecordingStream()) {
    stream.onClose(() -> closed.set(true));
    stream.startAsync();

    stream.awaitTermination(Duration.ofSeconds(3));
    if (!closed.get()) {
        // Stream was not yet confirmed closed at check time.
        stream.close();
    }
}
~~~

This example only illustrates coordination: **reading `closed.get()` is not a timeout clock**, and between reading the flag and calling `close()`, another thread might have closed the stream. Thus you should not attach an atomicity assumption like an “exactly-once business action”. `close()` is part of resource cleanup, not a transaction.

If the application needs a termination signal to compose multiple futures/lifecycle objects, `onClose` can call `CountDownLatch.countDown()` or complete a `CompletableFuture`; then use that coordination object's waiting API that returns a result. That is an **application-managed mechanism**, not a return value of `RecordingStream.awaitTermination(Duration)`.

## 6. Interruptible Waiting: InterruptedException

Both overloads declare `throws InterruptedException`. Interruption means **the waiting thread** received a cancellation/state-transition signal. It **does not mean** the JFR stream closed.

~~~java
// Illustrative snippet placed inside a method.
try {
    stream.awaitTermination();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt(); // Restore the interrupt flag.
    // Caller must have a policy for stopping/releasing the stream.
}
~~~

Why call `Thread.currentThread().interrupt()` in many cases? When a blocking method throws `InterruptedException`, the thread's interrupt status may have been **cleared**. If the current layer **catches the exception and does not propagate it**, restoring the flag lets higher coordination layers still see that an interrupt was requested.

**Two proper strategies depending on contract:**

1. **Allow `InterruptedException` to propagate to the caller**: declare `throws InterruptedException` and let the caller decide to close resources, cancel tasks, or stop processing.
2. **Catch and handle immediately**: inside `catch`, restore the interrupt flag, then terminate current work per the component's policy; use `finally` or `try-with-resources` to close the stream.

Robust example when resources must be closed:

~~~java
// Illustrative snippet; does not automatically flush/save all callbacks before closing.
try (RecordingStream stream = new RecordingStream()) {
    stream.enable("jdk.CPULoad");
    stream.startAsync();
    try {
        stream.awaitTermination();
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        // Continue exiting the block so try-with-resources closes the stream.
    }
}
~~~

**Do not swallow the exception** with `catch (InterruptedException ignored) {}` and continue an infinite loop: the component loses the shutdown signal and may fail to exit on time.

### Difference Between Interrupt and Close

| Action | Direct Effect on Waiting Thread | Automatically Closes RecordingStream? |
| --- | --- | --- |
| `waiter.interrupt()` | `awaitTermination(...)` may throw `InterruptedException` | **No** |
| Timeout of `awaitTermination(Duration)` | Wait call returns normally | **No** |
| `stream.close()` | Stream ends, releases resources; waiting thread may resume | **Yes** |
| Exiting `try (RecordingStream stream = ...)` | `close()` is invoked automatically | **Yes** |
| `setEndTime(...)` before start, upon reaching target time | Stream terminates per configured timestamp | **Yes**, per stream lifecycle |

*Note:* “May throw” in the interrupt row reflects the case where the thread is currently or about to perform an interruptible wait. You must also handle the case where the thread already finished waiting for another reason before you called `interrupt()`.

## 7. Complete Java 17 Example with Deterministic Results

The example below is designed so **it does not require a specific CPU event to occur**. It enables `jdk.CPULoad` to illustrate `RecordingStream` yet prints only states actively controlled by the program.

Create file **`JfrAwaitTerminationDemo.java`**:

~~~java
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicBoolean;
import jdk.jfr.consumer.RecordingStream;

public final class JfrAwaitTerminationDemo {
    static void timedWait() throws InterruptedException {
        AtomicBoolean closed = new AtomicBoolean();

        try (RecordingStream stream = new RecordingStream()) {
            stream.enable("jdk.CPULoad")
                  .withPeriod(Duration.ofSeconds(1));
            stream.onClose(() -> closed.set(true));
            stream.startAsync();

            // Wait up to 200 ms without explicitly closing the stream.
            stream.awaitTermination(Duration.ofMillis(200));
            System.out.println("afterTimeoutClosed=" + closed.get());

            stream.close();
            stream.awaitTermination();
            System.out.println("afterCloseClosed=" + closed.get());
        }
    }

    static void interruptedWait() throws InterruptedException {
        AtomicBoolean closed = new AtomicBoolean();
        AtomicBoolean caughtInterrupt = new AtomicBoolean();
        AtomicBoolean interruptRestored = new AtomicBoolean();

        try (RecordingStream stream = new RecordingStream()) {
            stream.enable("jdk.CPULoad")
                  .withPeriod(Duration.ofSeconds(1));
            stream.onClose(() -> closed.set(true));
            stream.startAsync();

            CountDownLatch waiting = new CountDownLatch(1);
            Thread waiter = new Thread(() -> {
                waiting.countDown();
                try {
                    stream.awaitTermination();
                } catch (InterruptedException ex) {
                    caughtInterrupt.set(true);
                    Thread.currentThread().interrupt();
                    interruptRestored.set(
                            Thread.currentThread().isInterrupted());
                }
            }, "jfr-waiter");

            waiter.start();
            waiting.await();
            waiter.interrupt();
            waiter.join(2_000);

            System.out.println("caughtInterrupt="
                    + caughtInterrupt.get());
            System.out.println("interruptRestored="
                    + interruptRestored.get());
            System.out.println("interruptClosesStream="
                    + closed.get());

            stream.close();
            stream.awaitTermination();
            System.out.println("closedAfterExplicitClose="
                    + closed.get());
        }
    }

    public static void main(String[] args) throws InterruptedException {
        timedWait();
        interruptedWait();
    }
}
~~~

Command to run on JDK 17 or later:

~~~bash
javac --release 17 -encoding UTF-8 JfrAwaitTerminationDemo.java
java JfrAwaitTerminationDemo
~~~

**Actually compiled and verified output:**

~~~text
afterTimeoutClosed=false
afterCloseClosed=true
caughtInterrupt=true
interruptRestored=true
interruptClosesStream=false
closedAfterExplicitClose=true
~~~

Explanation of results:

1. `afterTimeoutClosed=false`: after `awaitTermination(Duration.ofMillis(200))`, the stream is still running because the program has not called `close()`.
2. `afterCloseClosed=true`: after `close()` and `awaitTermination()`, the `onClose(...)` callback updated the status flag.
3. `caughtInterrupt=true`: the `jfr-waiter` thread waiting in `awaitTermination()` was interrupted and caught `InterruptedException`.
4. `interruptRestored=true`: the thread restored the interrupt flag via `Thread.currentThread().interrupt()`.
5. `interruptClosesStream=false`: interrupting the waiter **did not** close `RecordingStream`.
6. `closedAfterExplicitClose=true`: the main thread called `close()`, waited for termination, and received the closed signal.

**Testing boundary:** The output above was confirmed in a JDK run compiled with `--release 17` and an environment with active JFR. In an environment undergoing shutdown or other system failures, a stream could close earlier than expected; do not turn `afterTimeoutClosed=false` into an invariant law for every process or thread race. The takeaway to learn is that **timeout does not auto-close the stream** and **interrupting a waiter does not auto-close the stream**.

**Why `AtomicBoolean`?** The `onClose` callback may execute on a thread different from the one reading state. `AtomicBoolean` provides cross-thread visibility without relying on an unsynchronized `boolean` variable.

**Why `CountDownLatch`?** `waiting.countDown()` lets the main thread know the waiter has entered the wait section in program order. It does not guarantee the waiter already entered `awaitTermination()` before `interrupt()` is called; however, if the interrupt arrives before the blocking call, the interruptible wait still observes the interrupt signal. This is a lifecycle testing pattern, not nanosecond-precise proof.

**Why `waiter.join(2_000)`?** The test does not want to wait forever for the sample thread. In a real application, if the waiter stays alive past the join timeout, there must be an error/cancellation mechanism; do not simply print `caughtInterrupt=false` and assume success. The sample calls `close()` afterward to ensure the stream is cleaned up.

## 8. If You Need to Know Whether Waiting Timed Out or Terminated, Use a Separate Signal

Because `awaitTermination(Duration)` itself returns `void`, it provides no distinguishing result. A simple way to **get a boolean result for the wait operation** is `CountDownLatch` with `onClose`:

~~~java
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import jdk.jfr.consumer.RecordingStream;

// Illustrative snippet inside a method that throws InterruptedException.
CountDownLatch closed = new CountDownLatch(1);

try (RecordingStream stream = new RecordingStream()) {
    stream.onClose(closed::countDown);
    stream.enable("jdk.CPULoad");
    stream.startAsync();

    boolean closedWithinTime =
            closed.await(3, TimeUnit.SECONDS);

    if (!closedWithinTime) {
        // Decide to stop observing if deadline exceeded.
        stream.close();
    }
}
~~~

**Reading the result properly:**

- `CountDownLatch.await(long, TimeUnit)` **returns a boolean**, reflecting whether the latch reached 0 within the wait interval.
- This **differs from `RecordingStream.awaitTermination(Duration)`**, which returns `void`.
- `onClose` is an action invoked by the stream when closed; a callback may lag behind the moment the stop signal was requested. Thus the result reflects the **callback signal**, not a nanosecond-accurate measurement of the stop instant.
- If the caller is interrupted during `closed.await(...)`, `InterruptedException` must be propagated/restored, and `try-with-resources` still guarantees calling `close()`.

**Do not treat a latch as a transaction guarantee.** Closing a JFR stream does not guarantee every buffered event has been forwarded to a business system. For monitoring data, define a tolerance policy for dropped samples/buffers and inspect the data actually collected.

## 9. Automatically Stopping the Stream by Clock: setEndTime(...)

Another way to avoid waiting indefinitely is to **configure the stream's own end timestamp** before starting:

~~~java
import java.time.Instant;
import jdk.jfr.consumer.RecordingStream;

// Illustrative snippet inside a method that throws InterruptedException.
try (RecordingStream stream = new RecordingStream()) {
    stream.enable("jdk.CPULoad");
    stream.setEndTime(Instant.now().plusSeconds(5));
    stream.startAsync();
    stream.awaitTermination();
}
~~~

Per the `EventStream.setEndTime(Instant)` API, when the configured end time is reached, the stream is closed. This method must be called **before starting**; if the stream has already started, it may throw `IllegalStateException`.

**Distinctions:**

| Goal | Suitable Tool |
| --- | --- |
| “Main thread waits at most 5 seconds then continues work” | `awaitTermination(Duration.ofSeconds(5))` |
| “The stream itself should terminate near timestamp X” | `setEndTime(Instant X)` before `startAsync()` |
| “Request stopping the stream right now” | `stream.close()` |
| “Wait until a closed signal arrives” | `awaitTermination()` or `onClose` + latch/future |
| “A manager thread asks to cancel the wait” | `waiter.interrupt()` then handle `InterruptedException` |
| “Know for sure whether the latch completed before deadline” | `CountDownLatch.await(timeout, unit)` (boolean) |

Mechanisms can be **combined**: set the stream's end time, then wait with a separate safety bound for the caller; when that bound expires, close/cancel resources if policy requires.

Do not assume `setEndTime` triggers to the exact milli/microsecond in every environment: streaming events depends on processing and scheduling. If business logic demands a strict deadline, use application timeout/cancellation infrastructure rather than turning JFR into a transaction clock.

## 10. Comparing start(), startAsync(), and awaitTermination()

| Call | Effect on Calling Thread | When to Use |
| --- | --- | --- |
| `start()` | Runs event actions **directly on the current thread**, usually blocking until stream closes | A dedicated thread solely for monitoring |
| `startAsync()` | Launches processing on **another thread**, returns control to caller | Need to continue other work or coordinate shutdown |
| `awaitTermination()` | Caller waits without its own timeout (interruptible) | Caller wants to wait for a running stream to finish |
| `awaitTermination(Duration)` | Caller waits with its own timeout (interruptible) | Need to bound blocking time |
| `close()` | Requests stream to stop and frees resources | Shutdown, business timeout expired, test cleanup |

Avoid a design like this:

~~~java
// Illustrative design-bug snippet: stream runs on the same thread.
stream.start();       // Can block for a very long time.
stream.awaitTermination(); // May never reach this line.
~~~

If you want to call `awaitTermination(...)` right after starting while the caller retains control, use `startAsync()`. If you choose synchronous `start()`, put it on a dedicated thread and ensure something elsewhere closes the stream.

## 11. Common Mistakes

| Mistake | Why It Is Dangerous/Wrong | Fix |
| --- | --- | --- |
| Using `if (stream.awaitTermination(timeout))` | Method returns `void`, compile error | Manage a completion flag/latch yourself if a boolean is needed |
| Confusing with `ExecutorService.awaitTermination` | Executor API returns `boolean`, JFR API does not | Read the `RecordingStream`/`EventStream` Javadoc properly |
| Thinking timeout expiry stops the stream | Timeout bounds only **the wait** | Call `close()` if policy requires stopping |
| Interrupting the waiter and thinking JFR stopped | Interrupt affects the waiting thread, not stream lifecycle | Close the stream explicitly when shutdown is needed |
| Catching `InterruptedException` and ignoring it | Loses cancellation signal, shutdown may hang | Propagate or restore the interrupt flag |
| Calling `awaitTermination()` with no exit path | Can block indefinitely | Shutdown mechanism, timeout, or `setEndTime(...)` |
| Calling `start()` and expecting to await right after | `start()` already blocks the current thread | Use `startAsync()` if asynchronous management is needed |
| Reading a `boolean` across threads without synchronization | May fail to see updates | Use `AtomicBoolean`, latch/future, or proper synchronization |
| Using a tiny timeout to “wait for enough events” | Events arrive in batches/periods with latency | Pick collection window by workload; do not use event counts as a clock |
| Closing stream on one branch while forgetting `finally` | Resource leak on error/interrupt | `try-with-resources` or `finally` |
| Assuming `onClose` means all events were business-processed | JFR is diagnostics, not a durable event bus | Decouple transactional requirements from observability streams |
| Calling `setEndTime` after `startAsync()` | Invalid per lifecycle | Configure before starting |
| Passing negative `Duration` | API throws `IllegalArgumentException` | Validate timeout is non-negative and meaningful |
| Calling `awaitTermination(Duration)` without handling exception | `InterruptedException` is a checked exception | Declare `throws` or use proper `try/catch` |
| Assuming “no events” means “no activity” | JFR uses sampling/batching/thresholds; timeout does not force events | Check config/period/threshold, avoid over-inferring |

## 12. Workflow for Designing Shutdown of an Observability Component

When using JFR in a modern service, clearly separate **data-source lifecycle** from **coordinating-thread lifecycle**:

1. **Initialize and configure**: create `RecordingStream`, enable required event types, register `onEvent`, `onError`, and `onClose` if helpful.
2. **Choose execution model**: `startAsync()` if caller has other work or must enforce deadlines; `start()` for a dedicated thread.
3. **Define stop mechanism**: shutdown from application lifecycle, explicit `close()`, or `setEndTime(...)` before start.
4. **Choose waiting strategy**: `awaitTermination()` when another component definitely stops the stream; `awaitTermination(Duration)` when the caller has a bound.
5. **On timeout**: remember `void` does not reveal why it returned; use a flag/latch if distinction is needed. Close the stream deliberately per policy.
6. **On interrupt**: propagate the exception or restore the flag when catching; release the stream via `finally`/`try-with-resources`.
7. **If completion confirmation is needed**: `onClose` + `CountDownLatch`/`CompletableFuture` and a dedicated bound for that signal.
8. **Clean up resources**: close the stream; if dumping recordings to files, manage access permissions, size, and sensitive data.
9. **Test three scenarios**: normal termination, timeout while stream stays open, interruption not auto-closing the stream. Avoid depending on non-deterministic CPU/GC event counts.

**When logging is needed:** record start/wait/close timestamps and shutdown reason via the service's logging system; do not assume JFR automatically wrote required business audit trails.

## 13. Self-Check Quiz

**Question 1.** Which snippet is syntactically valid?

~~~java
// A (WRONG)
boolean success = stream.awaitTermination(Duration.ofSeconds(2));

// B (CORRECT if caller handles InterruptedException)
stream.awaitTermination(Duration.ofSeconds(2));
~~~

**Answer:** B. The JFR overload returns `void`, with no `boolean` status.

**Question 2.** `awaitTermination(Duration.ofSeconds(2))` returns after two seconds. Is the stream guaranteed to be closed?

**Answer:** No. The wait may have timed out while the stream is still running. Another signal or calling `close()` is needed if stopping is required.

**Question 3.** A worker receives `interrupt()` while waiting on `stream.awaitTermination()`. Does the stream close automatically?

**Answer:** No. Interruption targets the waiting thread. `InterruptedException` must be handled, and the stream must be closed per its own policy.

**Question 4.** Why is `Thread.currentThread().interrupt()` needed inside `catch (InterruptedException ex)` when not propagating?

**Answer:** To restore the interrupt flag that may have been cleared when the API threw the exception, letting upper layers know the thread needs cancellation/stopping.

**Question 5.** You want a method to wait at most 10 seconds and then **close the stream**. What must you do?

**Answer:** `startAsync()`, `awaitTermination(Duration.ofSeconds(10))` inside a block handling exceptions, then `close()` (or let `try-with-resources` close upon exiting the block). Do not merely call await and believe it stopped.

**Question 6.** If the goal is for the stream to close itself after roughly 10 seconds instead of only the caller waiting 10 seconds, which API do you use?

**Answer:** `stream.setEndTime(Instant.now().plusSeconds(10))` **before `startAsync()`**, then wait/work per policy.

**Question 7.** What can you use to know whether the `onClose` callback ran within a deadline?

**Answer:** `CountDownLatch` and `closed.await(timeout, TimeUnit)` to obtain a `boolean`, or a separate `CompletableFuture`. Do not attribute that result to `RecordingStream.awaitTermination(Duration)`.

**Question 8.** A `RecordingStream` session saw no `jdk.CPULoad` events in 200 ms. Is the stream broken?

**Answer:** Not enough evidence. Events have periods/sampling and batch processing, and a 200 ms timeout is too short to guarantee receiving a sample. Check settings, recording duration, and lifecycle state.

## Official Documentation

- [OpenJDK JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349): streaming API introduced in Java 14.
- [Oracle Java 17 — `RecordingStream`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): `startAsync`, `close`, `awaitTermination()`, and `awaitTermination(Duration)`.
- [Oracle Java 17 — `EventStream`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): official contract of both await overloads; `onClose`, `onError`, `setEndTime`, and lifecycle.
- [Oracle Java 25 — `EventStream`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): verifying both `void awaitTermination(...)` overloads remain in modern Java.
- [Oracle Java 17 — JFR API Programmer's Guide](https://docs.oracle.com/en/java/javase/17/jfapi/index.html): architecture of recordings, streaming, events, and usage.
- [Java SE 17 — `InterruptedException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/InterruptedException.html): thread interruption mechanism.
- [Java SE 17 — `Thread.interrupt()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Thread.html#interrupt()): how to send and check interrupt signals.
- [Java SE 17 — `CountDownLatch`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html): timed waiting for a completion signal returning `boolean`.
- [Java SE 17 — `Duration`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Duration.html): representing wait durations.
- [Java SE 17 — `AtomicBoolean`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/AtomicBoolean.html): reading/writing status flags across threads.

**Takeaway:** `RecordingStream.awaitTermination(Duration)` is a **timed wait**, **not a timeout command to stop JFR**. `awaitTermination()` is an **interruptible wait**, **not auto-closing the stream on interrupt**. Both return **`void`** and can throw `InterruptedException`. To actually stop, design `close()`/`setEndTime(...)`; to get a boolean termination signal, use `onClose` with a separate synchronization mechanism.