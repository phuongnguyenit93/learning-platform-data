# Avoiding Blocking or Heavy Processing Inside JFR EventStream Callbacks (Java 14+)

## 1. Problem: Event-Receiving Callbacks Are Not Where All Work Belongs

Java Flight Recorder (JFR) provides event data about JVM behavior as well as custom application-defined events. With `jdk.jfr.consumer.EventStream` and `RecordingStream`, we register an `onEvent(...)` callback to receive each `RecordedEvent` as the stream reads data.

Minimal example:

```java
// Snippet inside try (RecordingStream stream = new RecordingStream()).
stream.enable("jdk.CPULoad")
      .withPeriod(java.time.Duration.ofSeconds(1));
stream.onEvent("jdk.CPULoad", event -> {
    System.out.println(event.getFloat("machineTotal"));
});
stream.startAsync();
```

In a small example, printing to the console looks harmless. However, if every callback calls a remote API, writes to a database, waits on a lock, or runs an expensive algorithm, the **JFR event-consuming thread** must wait for those tasks to finish before processing subsequent callbacks.

This matters especially because **`EventStream.startAsync()` executes actions on a single dedicated thread** under the current API contract; it **does not spawn a separate worker thread per event**. With `start()`, actions execute **on the thread that called `start()`**. In both cases, slow callbacks can delay event processing.

**Lesson:** A JFR callback should **receive – filter – capture needed data – hand off quickly**. Operations that may take significant time or block unpredictably should be executed outside the callback, using a bounded queue, dedicated thread/worker, and an overload strategy.

### Features and versions

- `EventStream` and `RecordingStream` appeared in **Java 14** via [JEP 349 – JFR Event Streaming](https://openjdk.org/jeps/349), and remain supported APIs in modern JDKs.
- Examples in this lesson use Java 17+ with standard `jdk.jfr`, `java.util.concurrent`, and stabilized `record` syntax. No preview flags or deprecated techniques are used.
- Oracle Java 17/25 documentation covers `startAsync`, `onEvent`, `onError`, `setReuse`, and stream lifecycle. The application also requires a JVM distribution with JFR support.

## 2. Where Do JFR Callbacks Actually Run?

High-level processing flow diagram:

```text
Application/JVM code calls Event.commit()
             |
             v
     JFR recording / repository
             |
             v
      EventStream consumes
             |
             v
    single action-processing thread
             |
             +-- onEvent("name1", handler1)
             +-- onEvent("name2", handler2)
             +-- onFlush(...) / other actions
             |
             v
        next batch
```

JFR may deliver events to consumers **in batches**, after data is written/flushed. Events do not necessarily reach the callback at the exact moment `Event.commit()` is called. If a callback blocks for hundreds of milliseconds or seconds, that time occupies the consumption pipeline.

**Exact distinctions:**

- **Event-producing thread:** the thread running application logic and calling `Event.commit()`; it is not by default the thread invoking callbacks.
- **Stream-processing thread:** the thread running actions registered via `onEvent`; `startAsync()` uses a dedicated thread, while `start()` uses the calling thread.
- **Heavy-processing worker:** an application-designed thread/executor that performs time-consuming work after data has been extracted from the callback.

A slow callback **does not mean** all application threads immediately block, nor is there a guarantee that JFR will immediately "lose all events." Practical consequences may include increased **consumption latency**, backlog, memory/disk pressure, or data loss depending on configuration and system limits. When evaluating, measure rather than assuming one fixed consequence for every JVM.

### Comparing `start()` and `startAsync()`

| Method | Where actions run | Consequence of a slow callback |
| --- | --- | --- |
| `stream.start()` | Thread calling `start()` | `start()` does not return while the stream runs; slow callbacks tie up this thread |
| `stream.startAsync()` | **A single dedicated thread** consuming the stream | Calling thread keeps working, but the dedicated callback thread still slows down |
| `stream.onEvent(name, consumer)` | Registers the action only | Does not start the stream or spawn a worker per event |

Do not try to solve slow callbacks by reasoning "I called `startAsync()`, so all callbacks automatically run in parallel." **Asynchronous relative to the caller** does not mean **parallel across every callback**.

## 3. Operations That Should NOT Be Placed Directly Inside `onEvent`

Inside callbacks, avoid actions with **unbounded or highly variable latency**:

1. **Synchronous I/O:** HTTP calls, file downloads, database writes, blocking network requests, or expensive synchronous logging.
2. **Waiting:** `Thread.sleep`, `CountDownLatch.await`, `Future.get`/`join`, `wait`, or condition loops with unknown completion time.
3. **Potentially blocking queues:** `BlockingQueue.put` or `offer(item, timeout, unit)` when the queue is full, if the callback goal is fast responsiveness.
4. **Contended locks:** `synchronized` over heavily contended sections, long-held locks, or coordinating with a thread waiting for the stream to finish processing.
5. **Heavy CPU processing:** parsing huge payloads, looking up extensive auxiliary data, large sorts/aggregations, complex data transformations.
6. **Printing every event to console:** `System.out.println` inside callbacks can become a bottleneck at high event rates; console I/O is not a high-performance telemetry sink.
7. **Blocking lifecycle calls:** especially **`RecordingStream.stop()` inside a callback**, because the Javadoc warns this can block the stream **indefinitely**. Let a separate control thread decide when to stop/close the stream.

**Example to avoid:**

```java
// Snippet: very dangerous if events arrive frequently.
stream.onEvent("lesson.TaskSample", event -> {
    String id = event.getString("taskId");
    database.save(id);            // Unpredictable I/O latency.
    remoteService.notify(id);     // Network wait.
    Thread.sleep(1000);           // Blocks the stream processing line.
});
```

This is an **anti-pattern illustration**, not standalone compilable Java source: it assumes `database`, `remoteService`, and `InterruptedException` handling for `Thread.sleep`. Do not copy it as real code.

Not all work inside callbacks is forbidden. Reading a few small fields with `event.getString(...)`/`getInt(...)`, quick comparisons, incrementing a lightweight counter, and offering a **small snapshot** into a queue are usually reasonable. What counts as "lightweight" should be verified against **event rate, load, target latency, and JVM environment**.

## 4. Recommended Model: Short Callback + Bounded Queue + Dedicated Worker

A basic architecture:

```text
                  RecordingStream
                        |
                 very short onEvent(...)
                        |
              read / capture needed fields
                        |
                queue.offer(snapshot)
                      /     \
               accepted     queue full
                   |             |
                   v             v
              bounded queue   increment dropped
                   |
                   v
              worker thread
                   |
              time-consuming work
               (I/O, aggregation...)
                   |
                   v
              results / metrics
```

**Keys:**

- **Callbacks perform no long tasks.**
- **Capacity-bounded queue:** avoids turning callback bottlenecks into unbounded memory growth.
- **`offer(item)` does not wait for free space:** if the queue is full, it returns `false`; the application decides to count lost samples, downsample, roll up statistics, or raise alerts. `ArrayBlockingQueue.offer` may take a brief internal lock; "not waiting for queue space" **does not mean completely lock-free**.
- **Workers** are allowed to perform slow work and must define timeout, retry, error-handling, and shutdown strategies.
- **Do not pass `RecordedEvent` directly to the worker** if the stream may reuse objects; snapshot the required fields into an independent object.

### Why snapshot data instead of putting `RecordedEvent` in the queue?

The `EventStream` Javadoc has a crucial rule: **by default, a `RecordedEvent` object may be reused to represent multiple different events**. When `stream.setReuse(true)` is active, the object received in a callback **must not be retained for use after the callback finishes**. Putting `RecordedEvent` itself into a queue lets the worker read it after the stream reuses it and see **another event's data**.

Right approach for simple data:

```java
// An immutable type for copying data inside the callback.
record TaskData(String taskId, int amount) {}

// Inside the onEvent callback:
TaskData snapshot = new TaskData(
        event.getString("taskId"),
        event.getInt("amount"));
queue.offer(snapshot);
```

This is a **snippet**, not a complete program: it requires `event` and `queue`. `TaskData` contains an immutable `String` and a primitive `int`, detaching the data from the reusable JFR object.

For fields carrying potentially mutable data (arrays, collections, custom objects), **snapshots must enforce an appropriate copy policy**; never assume every nested object is immutable. For events with many fields, extract only what the worker truly needs to minimize callback overhead.

You can set `stream.setReuse(false)` so JFR allocates a new event object per event. However, that option **increases allocation overhead** and does not solve unbounded queues, heavy logic, or unbounded data transfers. **A safe and efficient default is usually copying the small needed values**, even when non-reuse is available.

## 5. Complete Java 17+ Program: Real JFR Events, Bounded Queue, Dedicated Worker

The example below creates a custom JFR event, receives data in a callback, passes data through a **capacity-32 `ArrayBlockingQueue`**, and uses a separate thread to run a simulated 20 ms task. The waiting happens on the **worker**, not in the callback.

The program self-verifies that the event is actually processed by the worker and that the callback thread differs from the worker thread. It uses bounded waiting instead of waiting indefinitely, without assuming a single commit is delivered immediately.

Create file **`JfrCallbackQueueDemo.java`**:

```java
import java.util.Locale;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;
import jdk.jfr.Event;
import jdk.jfr.EventType;
import jdk.jfr.Name;
import jdk.jfr.consumer.RecordingStream;

public class JfrCallbackQueueDemo {
    @Name("lesson.TaskSample")
    public static class TaskSample extends Event {
        public String taskId;
        public int amount;
    }

    record TaskData(String taskId, int amount) {}

    public static void main(String[] args) throws Exception {
        ArrayBlockingQueue<TaskData> queue = new ArrayBlockingQueue<>(32);
        CountDownLatch completed = new CountDownLatch(1);
        AtomicBoolean running = new AtomicBoolean(true);
        AtomicReference<String> result = new AtomicReference<>();
        AtomicReference<Thread> callbackThread = new AtomicReference<>();
        AtomicReference<Throwable> callbackError = new AtomicReference<>();
        AtomicReference<Throwable> workerError = new AtomicReference<>();
        AtomicLong dropped = new AtomicLong();

        Thread worker = new Thread(() -> {
            try {
                while (running.get() || !queue.isEmpty()) {
                    TaskData task = queue.poll(100, TimeUnit.MILLISECONDS);
                    if (task == null) continue;

                    Thread.sleep(20); // Slow work happens outside the callback!
                    if ("JOB-42".equals(task.taskId())) {
                        result.set(task.taskId().toLowerCase(Locale.ROOT)
                                + ":" + task.amount());
                        completed.countDown();
                    }
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            } catch (Throwable failure) {
                workerError.compareAndSet(null, failure);
                completed.countDown();
            }
        }, "jfr-work-queue-consumer");
        worker.start();

        try (RecordingStream stream = new RecordingStream()) {
            String eventName = EventType
                    .getEventType(TaskSample.class).getName();

            stream.enable(TaskSample.class).withoutThreshold();
            stream.setReuse(true);

            stream.onEvent(eventName, event -> {
                try {
                    callbackThread.set(Thread.currentThread());

                    // Copy needed data immediately.
                    TaskData snapshot = new TaskData(
                            event.getString("taskId"),
                            event.getInt("amount"));

                    // Do not wait for queue space.
                    if (!queue.offer(snapshot)) {
                        dropped.incrementAndGet();
                    }
                } catch (Throwable failure) {
                    callbackError.compareAndSet(null, failure);
                }
            });

            stream.onError(error ->
                    callbackError.compareAndSet(null, error));
            stream.startAsync();

            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(12);

            while (completed.getCount() != 0
                    && System.nanoTime() < deadline
                    && callbackError.get() == null) {
                TaskSample e = new TaskSample();
                e.taskId = "JOB-42";
                e.amount = 7;
                e.commit();

                // Main thread waits; JFR callback does not wait.
                completed.await(200, TimeUnit.MILLISECONDS);
            }

            if (callbackError.get() != null) {
                throw new AssertionError(
                        "JFR callback failed", callbackError.get());
            }
            if (workerError.get() != null) {
                throw new AssertionError(
                        "Worker failed", workerError.get());
            }
            if (completed.getCount() != 0) {
                throw new AssertionError(
                        "Timed out without a processed event");
            }
            if (callbackThread.get() == null
                    || callbackThread.get() == worker) {
                throw new AssertionError(
                        "Callback was not separated from worker");
            }
            if (!"job-42:7".equals(result.get())) {
                throw new AssertionError("Wrong worker output");
            }

            System.out.println("eventName=" + eventName);
            System.out.println("queueCapacity=32");
            System.out.println("offloaded=true");
            System.out.println("processed=" + result.get());
            System.out.println("callbackError=false");
            System.out.println("workerError=false");
        } finally {
            running.set(false);
            worker.interrupt();
            worker.join(2000);

            if (worker.isAlive()) {
                throw new AssertionError(
                        "Worker did not terminate");
            }
        }
    }
}
```

**Compile and run** with JDK 17+ supporting JFR:

```bash
javac --release 17 -encoding UTF-8 JfrCallbackQueueDemo.java
java JfrCallbackQueueDemo
```

**Standard output when the example succeeds:**

```text
eventName=lesson.TaskSample
queueCapacity=32
offloaded=true
processed=job-42:7
callbackError=false
workerError=false
```

This is the output from `System.out.println` statements in `main`, **not automatic JFR logger output**. The program throws `AssertionError` if no event is received within the 12-second deadline, if the callback fails, if the worker fails, or if the callback thread is the same as the worker thread.

### 5.1. Enabling the event, registering the handler, and starting the stream

`@Name("lesson.TaskSample")` defines the event type name. `EventType.getEventType(...).getName()` obtains that exact name for `onEvent(eventName, ...)`.

`stream.enable(TaskSample.class).withoutThreshold()` enables the custom event without using a duration threshold to filter out ultra-short events. `startAsync()` begins the processing pipeline on a dedicated thread.

This is a **demo**: in production, thresholds and event types must match the telemetry volume you want to collect. Do not blindly enable `withoutThreshold()` on high-frequency events without justification.

### 5.2. Callback snapshots `TaskData` instead of storing `RecordedEvent`

```java
stream.onEvent(eventName, event -> {
    try {
        callbackThread.set(Thread.currentThread());

        TaskData snapshot = new TaskData(
                event.getString("taskId"),
                event.getInt("amount"));

        if (!queue.offer(snapshot)) {
            dropped.incrementAndGet();
        }
    } catch (Throwable failure) {
        callbackError.compareAndSet(null, failure);
    }
});
```

This is extracted from the full program. Inside the callback:

1. Only reads the task ID, `amount`, and callback thread.
2. Packages data into **`record TaskData`**, avoiding retaining `RecordedEvent` past the callback when `setReuse(true)`.
3. Calls `queue.offer(snapshot)`, not `put(snapshot)`. If the queue is full, increments `dropped`, **without waiting for the worker to free space**.
4. Records errors in an `AtomicReference` without performing heavy I/O or logging inside the callback.

`dropped` illustrates a **measured sample-loss policy**. The demo does not print the dropped count because it depends on batch count, callback timing, and JVM load. Production code should export appropriate metrics periodically **outside the callback**, such as received events, processed events, dropped events, and queue depth.

**Complexity detail:** `ArrayBlockingQueue.offer` involves brief internal synchronization; it does not wait for a free slot, though it is not a lock-free primitive and does not guarantee constant latency across all environments.

### 5.3. The worker is where slow tasks execute

The worker uses `queue.poll(100, TimeUnit.MILLISECONDS)` and `Thread.sleep(20)` to simulate time-consuming computation/I/O. Both calls **may block**, yet they reside in the worker rather than on the JFR consumption path.

In real application code, the slow work might be batch database writes, data analysis, or metric aggregation. For critical tasks, add timeouts, bounded retries, idempotency, error policies, and proper executor management.

`CountDownLatch` synchronizes the `main` thread with **the worker having processed at least one task**. `AtomicReference` fields exchange results and errors across threads. The commit loop has a 12-second deadline to avoid false conclusions just because a JFR event has not flushed right after the first emission.

### 5.4. Stopping the stream and worker with proper lifecycle

`RecordingStream` is closed via `try-with-resources`. Afterward, the `finally` block sets `running=false`, calls `interrupt()`, and runs `join(2000)` on the worker.

**Demo limitation:** on shutdown, interrupting may cause the worker to skip remaining items in the queue; the test only requires processing **one** event, not draining every emitted item. For a pipeline that must not lose accepted events, you cannot copy the demo's shutdown policy verbatim; you need a sequence of **stop accepting → drain accepted items → confirm completion → close resources** with controlled timeouts, while accounting for JFR buffering/flushing.

The `EventStream.close()` Javadoc states explicitly that it **does not guarantee all registered actions finish before `close()` returns**. Therefore, if the application requires completion guarantees, design separate synchronization rather than taking `close()` returning as proof all events finished.

## 6. Why Use a Bounded Queue Instead of an Unbounded Queue?

Moving work out of the callback solves **direct blocking**, yet an unbounded queue can exhaust the heap if events arrive faster than the worker processes them.

Let:

- `λ`: arrival rate (events/sec) entering the queue after filtering.
- `μ`: worker processing rate (events/sec).
- `Q`: number of items waiting in the queue.

When **`λ > μ` persists**, waiting items grow; if the queue is unbounded, memory grows until the event source slows, the worker speeds up, or the application runs out of resources. A bounded queue turns that risk into an **explicit overload decision** when full.

### Three strategies when the queue is full

| Strategy | Inside callback | Trade-off |
| --- | --- | --- |
| **Drop new event and increment metric** | `if (!queue.offer(snapshot)) dropped.incrementAndGet();` | Loses some telemetry, yet callback never waits for a slot |
| **Aggregate counts** | Update lightweight counters/summaries | Reduces granularity while preserving useful trends |
| **Throttle source / narrow events** | Configure JFR event types, period, threshold at control layer | Less data recorded, reducing source overhead |

**Do not use `queue.put(snapshot)` by default** inside a callback when the queue may fill up. `put` is a call that **can block until space is available**, converting a backlog problem into a **stalled callback**.

In systems requiring **zero loss of business events**, JFR streaming + an intentionally dropping queue **is not the sole reliable business channel**. Use a message broker or transactional log with explicit durability/acknowledgment; JFR is designed for JVM observability and diagnostics. If telemetry must not lose samples, design durability, retries, and end-to-end acknowledgments outside JFR callback scope.

### Considering queue depth

There is no single magic number like "32," "1,000," or "10,000" right for every application. Choose based on:

- Average and peak snapshot size (bytes per item).
- Average and burst arrival rate (`λ`).
- Actual worker throughput (`μ`), including I/O wait times.
- Acceptable latency bounds: larger queues can **increase event latency**.
- Memory budget allocated for telemetry versus other JVM subsystems.
- Tolerance for dropping samples vs. keeping aggregated summaries under overload.

Queue size is only part of the picture. Also monitor arrival rate, processing rate, latency, age of oldest queued item, and dropped count.

## 7. Avoiding Bugs with Reused `RecordedEvent` Objects

This is a key difference between JFR callbacks and many conventional data callbacks.

Per the `EventStream` Javadoc, the **same `RecordedEvent` object** may represent multiple different events, **even when passed to multiple actions**. When `setReuse(true)`, the object may be reused once the action finishes.

**Anti-pattern:**

```java
// Illustrative snippet, UNSAFE when the stream permits reuse:
BlockingQueue<RecordedEvent> queue = ...;
stream.onEvent("lesson.TaskSample", event -> queue.offer(event));
```

If the worker reads the object after the callback returns, its contents may no longer belong to the original event. This is not just a full-queue issue or external race; **the API object itself may be reused per contract**.

**Better:**

```java
// Illustrative snippet:
record TaskData(String taskId, int amount) {}

stream.onEvent("lesson.TaskSample", event -> {
    TaskData snapshot = new TaskData(
            event.getString("taskId"),
            event.getInt("amount"));
    queue.offer(snapshot);
});
```

If you need to inspect a `RecordedEvent` after the callback, you can set `setReuse(false)` to request a separate object allocation per event. Even then, evaluate deep immutability of retained data, heap pressure, queue capacity, stream lifecycle, and event volume limits. For most callbacks needing only a few fields, a **minimal snapshot** is easier to control.

### Which values should you capture?

- Primitive fields: `getInt`, `getLong`, `getBoolean`, etc., for simple values.
- Strings or event type names: `getString`, `getEventType().getName()` when needed.
- Timestamps/durations: `getStartTime()`, `getEndTime()`, `getDuration()` when measurement is required.
- Stack traces/complex structures: extract only when necessary, as reading and copying large objects can be expensive; do not push large graphs across queues if downstream only needs counters.

Do not attempt to "serialize every attribute" of a `RecordedEvent` inside a callback when only a few fields matter. Reduce work right at event selection and field extraction.

## 8. Error Handling in Callbacks and Off-Thread Processing

`EventStream.onError(Consumer<Throwable>)` registers an action when a callback or stream raises an unexpected error:

```java
// Snippet: AtomicReference<Throwable> error already initialized.
stream.onError(cause -> error.compareAndSet(null, cause));
```

**Without registering `onError`**, JFR prints exceptions and stack traces to `System.err` by default. Once a handler is registered, the program assumes responsibility for proper error visibility. The Javadoc also warns that **if an error handler itself throws an exception, the result is undefined**, so the `onError` action must remain brief and reliable.

Usage in the full example:

```java
AtomicReference<Throwable> callbackError = new AtomicReference<>();
stream.onError(error ->
        callbackError.compareAndSet(null, error));
```

That is only a **demo error channel**. Production code should not merely store an `AtomicReference` and ignore it; it needs a dedicated monitoring/lifecycle channel to log or alert while **preserving the `Throwable` and stack trace** rather than only `getMessage()`.

**For heavy-processing workers:** errors occurring in workers **do not automatically go through `stream.onError`**, because they are outside JFR callbacks. Workers need their own error handlers, metrics, retry policies, and shutdown logic. The demo tracks `workerError` and checks it upon completion.

### Should you catch `Throwable` routinely in callbacks?

The demo catches `Throwable` solely to **report failures deterministically back to the main thread** in a test. In production applications, catching broadly requires caution because `Throwable` includes severe `Error` conditions (such as out-of-memory errors). Typically, let `EventStream`'s error handler handle callback exceptions or catch **recoverable exceptions**, while keeping clear policies for unrecoverable errors.

**Strictly avoid** turning `onError` into another callback that makes long network/database calls or throws new exceptions.

## 9. Lifecycle: Do Not Call `RecordingStream.stop()` from `onEvent`

A case prone to hanging:

```java
// Anti-pattern: do not call stop() inside an action of the stream itself.
stream.onEvent("lesson.TaskSample", event -> {
    stream.stop();
});
```

The `RecordingStream.stop()` Javadoc states clearly that this method **stops the recording stream and waits for all recorded events to be consumed**; calling it directly from an action such as `onEvent` **may block the stream indefinitely**. The callback waits for the stream to finish, while the stream must wait for the current callback to return: a classic deadlock to avoid.

**Better approach:** the callback sets a **lightweight flag or signal**, and a control thread outside the callback decides when to call `stop()`/`close()`. Only the management thread should block waiting.

```java
// Snippet: requesting stop from a callback.
AtomicBoolean stopRequested = new AtomicBoolean(false);
stream.onEvent("lesson.TaskSample", event -> {
    if (shouldStop(event)) {    // Assumes this check is very fast.
        stopRequested.set(true);
    }
});
// Management thread checks stopRequested periodically and closes the stream.
// Do not call stop() directly inside onEvent.
```

This snippet assumes `stream`, `shouldStop`, and the management thread are defined elsewhere. In a real application, use `CountDownLatch` or an out-of-band notification channel instead of polling.

**Difference between `stop()` and `close()`:** `close()` requests stopping and releases resources; per `EventStream`, it **does not guarantee all actions have completed when `close()` returns**. `stop()` is meant to wait for consuming stream events, making it especially dangerous when called from the consuming thread itself. Lifecycle design must state whether to **drain data** or stop immediately.

## 10. Reducing Data Volume at the Source

Offloading does not replace **enabling only the right event types and appropriate recording settings**. When you only care about one event:

```java
stream.enable("jdk.CPULoad")
      .withPeriod(java.time.Duration.ofSeconds(1));

stream.onEvent("jdk.CPULoad", event -> {
    // Minimal work; forward a snapshot to another pipeline if needed.
});
```

`onEvent("name", handler)` filters by event name so the stream invokes only matching actions. This can be more efficient than `onEvent(event -> ...)` receiving all events and comparing names in user code.

Other measures:

- **`enable(name/class)` only when needed**; turn off unneeded events via `disable`.
- **`withThreshold(Duration)`** if you only want events lasting long enough; note not all events carry meaningful durations.
- **`withPeriod(Duration)`** for periodic events supporting period configuration.
- **`withoutStackTrace()`** when stack traces are unnecessary and stack-capture overhead is significant.
- Use `setOrdered(false)` **when chronological order is not needed** in the stream and the API/data characteristics fit; sorting events can add overhead.
- With `EventStream` supporting `onMetadata`, you can register listeners by name for event types your application actually cares about, rather than processing the entire source when only a subset is needed.
- Set appropriate data retention limits for the stream type, especially for long-running recordings.

**Do not turn every event into mandatory business data.** JFR is an observability/diagnostic tool: critical data requiring strict auditing, durability, or guaranteed ordering should use an independent pipeline with guarantees different from JFR callbacks.

## 11. When Is Processing Directly in the Callback Acceptable?

Adding another thread is not always necessary. A brief callback might simply increment a counter:

```java
java.util.concurrent.atomic.LongAdder counter =
        new java.util.concurrent.atomic.LongAdder();

stream.onEvent("jdk.GarbageCollection", event -> counter.increment());
```

This is a snippet with an existing `stream`. If the requirement is merely counting events and actual cost is low, **calling `increment()` directly can be simpler and faster** than allocating a snapshot and enqueuing it. Do not force everything through a queue just for the sake of having a queue.

Decide based on task characteristics:

| Work | Usually okay in callback? | Notes |
| --- | --- | --- |
| Reading 1–3 simple fields | Yes | Avoid reading unnecessary complex data |
| Incrementing a lightweight counter | Yes | Choose thread-appropriate primitives/metrics |
| Offering a small snapshot to a bounded queue with `offer` | Yes | Have a policy when the queue is full |
| Analyzing a large object graph | Should offload | Callback duration could grow long |
| Waiting on HTTP/database | Should not | Latency depends on network and external services |
| `Thread.sleep` / `Future.get` / `BlockingQueue.put` | Should not | Can block the event pipeline |
| `System.out.println` for every high-rate event | Should not | Console I/O easily becomes a bottleneck |
| Calling `RecordingStream.stop()` | No | Javadoc warns it may wait indefinitely inside an action |
| Sending ready batches in `onFlush` | Evaluate carefully | Sending should remain lightweight; flush callbacks also run on the stream thread |

If a callback needs external lookup data to decide, pass the **ID and timestamp** to the worker and look it up afterward. Avoid performing I/O lookups when receiving JFR events.

## 12. Monitoring Backlog and Latency to Detect Pipeline Bottlenecks

A "bounded queue + worker" design is incomplete without metrics to detect overload.

**Recommended metrics:**

| Metric | Why needed | Action when degraded |
| --- | --- | --- |
| Total events received by callback (`received`) | Know input rate | Adjust event types/periods/thresholds |
| Total snapshots accepted into queue (`accepted`) | Know intake capacity | Compare against processed and dropped |
| Total snapshots rejected (`dropped`) | Know when the queue overflows | Optimize worker, lower rate, increase sampling |
| `queue.size()` / capacity | Observe near-current backlog | Bound and alert; do not rely on a single sample |
| Snapshot age when processing starts | Measure queue latency | Reduce backlog or adjust strategy |
| Worker processing time | Know how long real work takes | Profile I/O or CPU bottlenecks |
| Callback/worker errors | Prevent silent failures | Report `Throwable` and enforce policy |
| Actual JFR events recorded | Distinguish producer drops from queue drops | Cross-check with source observability |

A `dropped` metric of 0 **does not prove zero event loss across all layers**. It only indicates the application-managed queue did not reject snapshots sent by callbacks. If JFR did not record an event due to settings, events have not flushed, or the stream missed them, the queue has no way to count those events.

A small `queue.size()` also does not guarantee fast processing if the worker is stuck on a single in-flight task. Monitor backlog, latency, throughput, and errors together.

## 13. Testing JFR's Asynchronous Nature Properly

### 13.1. Do not test with a single `commit()` followed by `sleep(100)`

JFR event streaming typically delivers events in batches. A test with:

```java
event.commit();
Thread.sleep(100);
assertTrue(received);
```

can fail even when the code is right, because the stream has not received or flushed the event yet. Furthermore, without synchronization, a `received` flag written on another thread may suffer visibility issues.

Solution in the full program:

- **`CountDownLatch`** to wait until the worker meets the test condition.
- **`AtomicReference`** to share results/errors safely across threads.
- **Finite deadlines** so tests never hang forever.
- **Conditional repeated commits** until the stream observes a matching event or the deadline expires.
- **Do not print/assert fixed commit counts**, since callback timing varies across machines and JDKs.

### 13.2. Important test cases

1. **Without offloading:** a callback simulating `sleep` can significantly delay subsequent callbacks; use only in controlled benchmarks, never in production.
2. **With offloading:** callback only creates a snapshot and calls `offer`, while the worker performs actual work; verify at least one valid event is processed.
3. **Thread separation:** callback thread differs from worker thread; confirm waiting occurs off the stream thread.
4. **Full queue:** intentionally slow the worker and emit many events, verifying `offer` fails per design and `dropped` increases; do not expect a fixed drop count across differing JFR scheduling.
5. **Reuse:** enable `setReuse(true)`, verify worker data via snapshots; never enqueue `RecordedEvent`.
6. **Callback errors:** verify `onError` or error channels are tested and do not swallow stack traces.
7. **Worker errors:** worker failures must not look like stream success; report worker failures separately.
8. **Shutdown:** stop and release resources on timeout/success; verify the worker is no longer alive if required by design.
9. **High-rate events:** measure callback latency, backlog, allocated bytes, and GC cost under realistic load.
10. **Multiple recordings:** test when another recording also enables the same event type, so you do not assume the current stream exclusively controls source enable state.

### 13.3. When every accepted event must be preserved

If an application must preserve **every snapshot already accepted by the queue** during shutdown, the policy should follow these steps:

1. Prevent **new callbacks** from pushing further items using synchronized lifecycle and a clear stop boundary.
2. Let the worker **drain the queue** rather than interrupting mid-task immediately.
3. Bound the shutdown wait time and define clear fallback behavior on timeout (warn, persist, fail, etc.).
4. Report "complete" only after **workers finish processing** and downstream tasks are acknowledged.
5. Track dropped/rejected items separately, because even draining the queue cannot bring back previously rejected events.

This policy is more involved than the demo; do not treat `stream.close()` as a promise that all actions and data have finished, because the Javadoc states the opposite.

## 14. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling HTTP or database directly inside `onEvent` | Callback blocks on external services | Snapshot data and offload to a worker |
| Using `queue.put` in callback | Full queue blocks the callback | Use non-waiting `offer` + overload policy |
| Using an unbounded queue | Heap can grow with backlog | Bounded queue, metrics, and overload policy |
| Enqueuing `RecordedEvent` itself with reuse on | Worker may read a reused event | Copy needed fields into a snapshot |
| Thinking `startAsync` spawns one thread per event | Callbacks still run on one consumption thread | Use a dedicated worker/executor |
| Calling `stop()` inside a callback | May block indefinitely | Signal and stop from a control thread |
| Assuming `close()` means all callbacks finished | Actions may not have drained yet | Synchronize completion explicitly when needed |
| Throwing exceptions in `onError` | Undefined behavior per API | Keep handler short and reliable |
| Catching worker errors silently | Pipeline looks healthy while failing | Separate worker error metric/handler |
| Synchronous logging per event | Log I/O becomes a bottleneck | Aggregate, sample, emit periodic metrics |
| Treating `dropped==0` as zero data loss | Misses JFR source and upstream drops | Measure each layer, distinguish semantics |
| Waiting `Thread.sleep(100)` in tests then asserting receipt | Flaky due to batching/flushing | Latch + bounded deadline |
| Not setting appropriate event thresholds/periods | Producer emits more events than needed | Enable selectively and tune settings |
| Putting sensitive data into queued snapshots/logs | Privacy/security risks | Extract only needed fields, enforce retention |

## 15. Checklist for Designing a Good JFR Callback

- [ ] Identified **event types and frequencies** genuinely needed for observation?
- [ ] Registered `onEvent(name, ...)` only for desired events, enabled events, and set proper thresholds/periods?
- [ ] Avoided **blocking I/O, sleep, wait, put, join, and stop** inside callbacks?
- [ ] **Snapshotted small values** instead of retaining `RecordedEvent` after returning?
- [ ] If offloading, used a **capacity-bounded queue** with an explicit overload strategy?
- [ ] Equipped workers with timeouts, error handling, throughput/latency metrics, and independent lifecycles?
- [ ] Separated stream `onError` from worker errors?
- [ ] Monitored queue size, accepted, processed, dropped, and latency?
- [ ] Defined clearly at shutdown whether to **stop fast or drain remaining items**?
- [ ] Written tests with latches/deadlines verifying real events, not just printed strings?
- [ ] Measured CPU, heap, and GC impact as event rates increase?
- [ ] Kept sensitive data out of events and logs?

### Self-Check Questions

**1. Why does `startAsync` not solve slow callbacks?** Because actions still execute on a single dedicated consumer thread. It only decouples consumption from the calling thread; it does not create a parallel worker pool for every event.

**2. If `ArrayBlockingQueue.offer(snapshot)` returns `false`, should you immediately call `put(snapshot)`?** Not if keeping callbacks non-blocking is a priority: `put` can wait for queue space. Apply an overload policy instead, such as counting drops, sampling, or throttling the source.

**3. Why can enqueuing `RecordedEvent` fail even if its fields look immutable?** Because the **`RecordedEvent` object itself is reused by the API** to represent another event after the callback finishes. Snapshot extracted fields or use `setReuse(false)` after weighing costs.

**4. Can you call `RecordingStream.stop()` right inside the callback upon seeing the target event?** No. The Javadoc warns calling `stop` from a consuming action can block indefinitely. Signal a control thread outside the callback instead.

**5. Does closing the stream prove all prior events finished processing?** No. `EventStream.close()` does not guarantee all actions finish before returning. When completion guarantees are needed, implement explicit synchronization and draining.

**6. When is a queue unnecessary?** When the callback truly performs only tiny reads and lightweight counter updates with measured low latency. Do not add offload machinery if it adds more complexity and overhead than benefit.

## 16. Official, Still-Applicable Documentation

- [Oracle Java 25 API — EventStream](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): `start()`, `startAsync()`, `onEvent`, `onError`, `setReuse`, `close`, batch delivery, and event handling.
- [Oracle Java 25 API — RecordingStream](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): `enable` settings, lifecycle, and warning on `stop()` inside callbacks.
- [Oracle Java 17 API — EventStream](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): confirms APIs usable with Java 17.
- [Oracle Java 25 API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): bounded queue, `offer`, `put`, and full-queue blocking semantics.
- [OpenJDK JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349): foundation of event streaming since Java 14.

**Key takeaway:** JFR callbacks should **run fast, copy needed data, and hand off safely**. Avoid I/O, waiting, and heavy computation inside `onEvent`; use a **bounded queue + worker** when offloading is genuinely needed. In particular, **never retain `RecordedEvent` past a callback when it may be reused** and **never call `RecordingStream.stop()` from within a callback itself**.