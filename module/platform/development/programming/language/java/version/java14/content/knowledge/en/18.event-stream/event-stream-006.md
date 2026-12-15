# Flush Timing and Observation Latency in JFR EventStream

> **Scope:** Knowledge article under **Java 14 → EventStream**. The `jdk.jfr.consumer.EventStream` and `RecordingStream` APIs were introduced in JDK 14 (JEP 349) and continue to be supported in current JDKs. This lesson uses **Java 17+** with official APIs; no preview features, legacy mechanisms, or custom streaming protocols are used. The focus is distinguishing **event emission time**, **JVM data flush time**, and **callback reception time**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the stages from `Event.commit()` to `EventStream.onEvent(...)` and why those two timestamps do not coincide.
2. Understand **batch/flush** in JFR, the exact meaning of `onFlush(Runnable)`, and event ordering limits.
3. Know that `EventStream.openRepository()` starts reading by default from the **next flushed event**, rather than automatically replaying full history.
4. Distinguish `start()` from `startAsync()`, and whether a delayed callback is caused by flushing or by thread/CPU/callback logic.
5. Intentionally measure **observation latency** using `System.nanoTime()` or `RecordedEvent` timestamps, without claiming SLAs the API does not promise.
6. Separate **no event because it was never recorded** from **event committed but not yet delivered by the stream**, or **consumer missed the retention window**.
7. Understand the effects of `enable`, `threshold`, event `period`, retention `maxAge/maxSize`, backlogs, and heavy callback work.
8. Use a runnable Java 17+ example to measure real latency, listen to `onFlush`, and compare with the **Recording → stop/dump → read file** path.
9. Choose testing and monitoring strategies suited to JFR's **near-real-time, non-hard-real-time** characteristics.

**Key message:** `commit()` is only a producer operation; the `onEvent` callback runs once the relevant data has been **recorded, flushed, read, and dispatched by JFR**. **There is no 1 commit = 1 immediate callback relationship.**

## 2. Three Commonly Confused Moments

Suppose an application emits a custom event:

```java
ProbeEvent event = new ProbeEvent();
event.sequence = 42;
event.commit();
```

This is an illustrative snippet assuming `ProbeEvent extends jdk.jfr.Event` is declared. In a recording that enables this event, there are three distinct moments:

- **`t_commit`:** the producer calls `commit()`, and JFR checks recording conditions and captures the event.
- **`t_flush`:** JFR makes data available via its flush/batch mechanism for the consumer to read.
- **`t_callback`:** the EventStream thread processes and invokes `onEvent(...)` for that event.

```text
Application / producer      JFR runtime, buffers/repository       EventStream consumer
        |                                 |                             |
        | commit()                        |                             |
        +-------------------------------->| enable/threshold checks     |
        |                                 | record/buffer event data    |
        | continues execution             |                             |
        |                                 | flush batch                 |
        |                                 +---------------------------->|
        |                                 |                             | onEvent(...)
        |                                 |                             | run callback
        |                                 |                             | onFlush(...) after batch
        v                                 v                             v
      t_commit                          t_flush                       t_callback
```

This model is **conceptual**: JFR can handle events from multiple threads and batches/chunks; there does not have to be an explicit flush command per event. The `t_commit → t_flush → t_callback` sequence illustrates the **data path** when a callback actually receives an event.

An event may **never reach the callback** if it was not enabled, fell below threshold, the consumer did not start in time, data was evicted by retention, a read error occurred, the stream closed early, or due to other operational reasons. Therefore, the timeline applies only to events that are **actually recorded and received**.

### 2.1. What Does Observation Latency Include?

A simple measurement:

```text
observation latency ≈ t_callback - t_emit
                    = producer/commit overhead
                    + buffer/flush time
                    + consumer read/receive time
                    + scheduling/queue wait time
```

In real code, there is also measurement overhead. **Do not label the entire time difference as “flush latency,”** because observing inside the callback yields only **end-to-end latency**. You cannot attribute a single `onEvent` measurement solely to JVM flushing.

## 3. Events Must Be Recorded Before Discussing Flush

There is a difference between **having called `commit()`** and **having an event recorded**:

| Condition | Consequence |
| --- | --- |
| Event type not enabled on the recording | There may be no event to flush or stream. |
| Event duration fails to meet `threshold` | May be discarded per settings. |
| Producer populates payload and calls `commit()` | No guarantee the callback has run. |
| Recording enabled the right type and event meets conditions | Event may be collected and appear later in a flushed batch. |
| Consumer only calls `onEvent` with no recording writing | Registering callbacks does not synthesize data. |

Producer example with JFR:

```java
import jdk.jfr.Event;
import jdk.jfr.Name;

@Name("demo.FlushProbe")
class FlushProbe extends Event {
    public int sequence;
}
```

Inside a method scope:

```java
FlushProbe event = new FlushProbe();
event.sequence = 1;
event.commit();
```

Both snippets are **illustrative code**, not a file with `main`. When creating a `RecordingStream`, configure:

```java
stream.enable(FlushProbe.class).withoutThreshold();
```

`withoutThreshold()` removes the duration threshold for that event type in the stream's recording. It **does not ask the JVM to flush immediately** after every `commit()` and sets no deadline for callbacks. Similarly, `withThreshold(...)` only decides which events qualify to be recorded; it is not a knob to adjust batch intervals.

### 3.1. `isEnabled()` and `shouldCommit()`

For expensive payloads, you can write:

```java
FlushProbe event = new FlushProbe();
if (event.shouldCommit()) {
    event.sequence = calculateSequence();
    event.commit();
}
```

`calculateSequence()` in this sample is a hypothetical application method. `shouldCommit()` helps avoid expensive work when an event does not need to be recorded. It **does not confirm** that a consumer has received or will receive the event. Any verification of observers must live on the consumer/test side, not rely on producer method results.

## 4. EventStream Delivers Data in Batches

According to the official `jdk.jfr.consumer.EventStream` Javadoc:

- **Events are delivered in batches**: consumers receive events in **batches**.
- The `onEvent(String, Consumer<RecordedEvent>)` callback runs for matching delivered events.
- The `onFlush(Runnable)` callback is invoked **after the stream has been flushed**, marking the boundary of a delivery batch; this is the right place to aggregate statistics before preparing for the next batch.
- Events **within the same batch** are ordered by event end time if default ordering is kept.
- **Well-ordering** is guaranteed only among events available at flush time. An event in a later batch may have an end time **earlier than** an event in a previous batch.
- You can call `setOrdered(false)` when intra-batch sorting is not needed to reduce sorting overhead; this **does not** eliminate the flush step or create a new SLA.

```text
JFR flush batch 1:
    event A (endTime 12:00:01.100)
    event B (endTime 12:00:01.200)
    └── onFlush(batch 1)

JFR flush batch 2:
    event C (endTime 12:00:01.150)
    event D (endTime 12:00:01.250)
    └── onFlush(batch 2)

Consumer may see: A, B, C, D
Within batch: ordered.
Across batches: C has an earlier endTime than B yet is delivered after B.
```

This diagram shows **example data** illustrating ordering limits, **not** stdout from a real run, nor a fixed JDK flush cadence.

### 4.1. `onFlush` Is Not “Force Flush”

`onFlush(() -> ...)` **registers an action to be called after a flush**. It does not ask the JVM to flush immediately at registration time; nor does it provide a `stream.flush()` API to “flush an event that was just committed.”

Example:

```java
// Illustrative statements inside a method,
// assuming stream is an EventStream / RecordingStream not yet started.
stream.onEvent("demo.FlushProbe", e -> {
    System.out.println("event=" + e.getInt("sequence"));
});

stream.onFlush(() -> {
    System.out.println("batch-end");
});
```

The number of `onFlush` callbacks **is not the number of events**. A single batch can contain many events, and flushes can occur under varying conditions. Do not use `onFlush` counts as a formula to infer “N events occurred” or “every exact second” when the JDK makes no such guarantee.

### 4.2. When Should You Use `onFlush`?

Batch boundaries are useful for **emitting aggregated metrics outward**:

```java
java.util.concurrent.atomic.AtomicInteger batchCount =
        new java.util.concurrent.atomic.AtomicInteger();

stream.onEvent("demo.FlushProbe", e -> {
    batchCount.incrementAndGet();
});

stream.onFlush(() -> {
    int events = batchCount.getAndSet(0);
    if (events > 0) {
        System.out.println("batch-events=" + events);
    }
});
```

This is an **illustrative snippet inside a method**; `stream` must exist before registering callbacks. Output varies with the number of flushed events. `AtomicInteger` serves as an example that scales safely when reading state from another thread. In an `EventStream` started via `startAsync()`, registered actions are dispatched on a separate thread per Javadoc.

**Do not confuse:** This callback aggregates only events **already delivered to the consumer**. It does not confirm that every event committed by the producer appeared in the batch. To detect drops, you need an independent count source and an appropriate reconciliation strategy.

## 5. `EventStream.openRepository()`: Defaulting to the Next Flush

With:

```java
try (jdk.jfr.consumer.EventStream stream =
        jdk.jfr.consumer.EventStream.openRepository()) {
    stream.onEvent("jdk.CPULoad", event -> {
        System.out.println("cpu-event");
    });
    stream.start();
}
```

this is an **illustrative code pattern** inside a method declaring `throws Exception`. `openRepository()` uses the **disk repository of the current JVM**. Per current Javadoc, by default the stream **starts with the next event flushed by Flight Recorder**, rather than reading all historical repository data from the start.

Three consequences:

1. If an event occurred and **was flushed before the stream's default start point**, the consumer will not automatically replay it.
2. If an event was committed but **not yet flushed**, the consumer may receive it after starting, provided the data is retained and arrives in a batch read by the stream.
3. If no recording is writing the event type you subscribed to, calling `onEvent` alone will not produce data.

### 5.1. Wanting to Read a Historical Time Range

`EventStream` provides `setStartTime(Instant)`, which must be set **before `start()` or `startAsync()`**:

```java
import java.time.Instant;
import jdk.jfr.consumer.EventStream;

// Illustrative snippet inside a method declaring throws Exception:
try (EventStream stream = EventStream.openRepository()) {
    stream.setStartTime(Instant.now().minusSeconds(30));
    stream.onEvent("jdk.CPULoad", event -> {
        System.out.println(event.getEndTime());
    });
    stream.startAsync();

    // Application work happens here.
    Thread.sleep(2_000);
}
```

This is **not a guarantee of receiving 30 seconds of historical data**. Past intervals can be read only if an earlier recording wrote them and **the repository still retains** the data. Retention, chunk sizes, permissions, and when events were enabled can all cause data to be absent. `Thread.sleep` does not guarantee callbacks ran; it merely illustrates a bounded consumer lifecycle.

### 5.2. Comparison with `EventStream.openFile()`

| Stream Opening Method | Source | Where Does It Start by Default? | Is It Live? |
| --- | --- | --- | --- |
| `EventStream.openRepository()` | Disk repository of the current JVM | **Next flushed event** | Can monitor continuously if new data arrives |
| `EventStream.openRepository(Path)` | Repository at a path | **Next flushed event** | Can monitor continuously if the repository keeps receiving data |
| `EventStream.openFile(Path)` | Saved `.jfr` file | **First event in the file** | Does not create a live producer |
| `RecordingStream` | Recording managed by the stream in the current JVM | Per the recording enabled by the stream | Records and consumes continuously |

The word `Stream` in `openFile` **does not** mean callbacks fire at the historical wall-clock time the events occurred. Events in a file can be replayed very quickly or faster/slower depending on read speed; the difference **callback-time − event-time** here is the age of stored data, not live JFR latency.

## 6. Measuring Observation Latency: Which Timestamps Should You Measure?

There are at least three ways to measure, with different semantics:

| Measurement | Suggested Formula | What Does It Measure? | Limitations |
| --- | --- | --- | --- |
| **Producer → callback in the same JVM** | `System.nanoTime()` in callback minus producer nanoTime | End-to-end latency, including commit/flush/dispatch/scheduling | Must pass timestamp from producer to consumer; only comparable within the same JVM using a monotonic clock. |
| **JFR event timestamp → callback** | `Duration.between(recorded.getEndTime(), Instant.now())` | Wall-clock time from event end until handling | Affected by system clock changes, overhead, event source, and event duration. |
| **Start waiting → first callback** | `System.nanoTime()` around `CountDownLatch.await()` | Wait time until any callback fires | Does not subtract producer startup; does not tell which event arrived or which batch it belonged to. |

**Define measurements clearly before reporting numbers.** If using `System.nanoTime()` on the producer right before `commit()` and on the consumer when received, the result includes:

- Time inside `commit()` and the producer pipeline;
- Waiting for data availability and flushing;
- Reading/parsing/dispatching in EventStream;
- CPU scheduling and callback load;
- Overhead of the measurement itself.

Do not name a metric `jfr_flush_latency_ms` and treat it as “pure flush time” when the actual formula is **end-to-end observation latency**.

### 6.1. Why Is `System.nanoTime()` Suitable Within the Same JVM?

`System.nanoTime()` returns relative monotonic time, useful when subtracting two readings taken **within the same JVM**. It is not an epoch timestamp and **must not be compared directly** with `Instant`/`RecordedEvent.getEndTime()` or values from another JVM.

Example:
```java
long emittedNanoTime = System.nanoTime();
// ... commit event recording emittedNanoTime field ...
long observedNanoTime = System.nanoTime();
long elapsedNanos = observedNanoTime - emittedNanoTime;
```

This is an example **illustrating the measurement**, not a standalone program. Under heavy load, the delta can fluctuate widely. Timer resolution also has limits; do not claim every event reaches the callback after an exact number of milliseconds.

### 6.2. Using `RecordedEvent.getEndTime()`

`RecordedEvent` provides `getStartTime()`, `getEndTime()`, and `getDuration()`. Inside a callback:

```java
stream.onEvent("demo.FlushProbe", e -> {
    java.time.Duration age = java.time.Duration.between(
            e.getEndTime(), java.time.Instant.now());
    System.out.println("age-ms=" + age.toMillis());
});
```

This is a pattern inside a method with a `stream` variable. The result depends on the wall-clock and read delay. If an event measures a long interval, `getStartTime()` and `getEndTime()` have different meanings; to analyze “how long after finishing did the callback process it,” **end time** is more appropriate.

**Do not use wall-clock timestamps from two unsynchronized machines** to infer network/JFR latency with absolute precision. For remote streams, manage NTP/PTP, transport delay, and appropriate external measurement strategies.

## 7. Complete Example: Measuring Real Latency of `RecordingStream`

This example creates a custom event and measures **the time from before `commit()` to the `onEvent` callback**. It also counts how many times the stream invokes `onFlush` to show that event count and flush count are two distinct quantities.

Save the file **`JfrFlushLatencyDemo.java`**:

```java
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.consumer.RecordingStream;

public class JfrFlushLatencyDemo {
    @Name("demo.FlushLatency")
    public static class Probe extends Event {
        public int sequence;
        public long emittedNanoTime;
    }

    public static void main(String[] args) throws Exception {
        CountDownLatch firstEvent = new CountDownLatch(1);
        AtomicInteger received = new AtomicInteger();
        AtomicInteger flushCallbacks = new AtomicInteger();
        AtomicLong firstLatencyNs = new AtomicLong(-1);

        try (RecordingStream stream = new RecordingStream()) {
            stream.enable(Probe.class).withoutThreshold();
            stream.setMaxAge(Duration.ofMinutes(2));
            stream.setMaxSize(16L * 1024 * 1024);

            stream.onEvent("demo.FlushLatency", recorded -> {
                int seq = recorded.getInt("sequence");
                long started = recorded.getLong("emittedNanoTime");
                long latencyNs = System.nanoTime() - started;

                if (seq > 0) {
                    firstLatencyNs.compareAndSet(-1, latencyNs);
                    received.incrementAndGet();
                    firstEvent.countDown();
                }
            });

            stream.onFlush(() -> {
                flushCallbacks.incrementAndGet();
            });

            stream.onError(Throwable::printStackTrace);
            stream.startAsync();

            // Emit multiple events within a bounded wait window.
            // Do not assume commit triggers an immediate callback.
            for (int i = 1; i <= 60 && firstEvent.getCount() > 0; i++) {
                Probe probe = new Probe();
                probe.sequence = i;
                probe.emittedNanoTime = System.nanoTime();
                probe.commit();
                firstEvent.await(100, TimeUnit.MILLISECONDS);
            }

            boolean seen = firstEvent.getCount() == 0;
            System.out.println("event-observed=" + seen);
            if (seen) {
                System.out.println("first-latency-ms="
                        + TimeUnit.NANOSECONDS.toMillis(
                                firstLatencyNs.get()));
            }
            System.out.println("received-so-far=" + received.get());
            System.out.println("flush-callbacks-so-far="
                    + flushCallbacks.get());
        }
    }
}
```

Compile with JDK **17 or newer** supporting target 17 and the `jdk.jfr` module:

```bash
javac --release 17 JfrFlushLatencyDemo.java
java JfrFlushLatencyDemo
```

**Example of a run where an event is received:** (the following numbers are **illustrative**, not fixed stdout)

```text
event-observed=true
first-latency-ms=850
received-so-far=1
flush-callbacks-so-far=0
```

On another run, you might see:

```text
event-observed=true
first-latency-ms=1030
received-so-far=7
flush-callbacks-so-far=1
```

Or if the wait times out before any callback arrives:

```text
event-observed=false
received-so-far=0
flush-callbacks-so-far=0
```

**Do not treat any of the three outputs above as a “required result.”** Streaming behavior depends on CPU load, flushing, startup, and environmental conditions. In fact, `flush-callbacks-so-far` can still be `0` right after `firstEvent` is counted, because `onFlush` for that batch usually runs **after** the `onEvent` callbacks and the main thread may print beforehand.

### 7.1. Step-by-Step Explanation

1. `@Name("demo.FlushLatency")` sets an event name matching `onEvent(...)`.
2. `stream.enable(Probe.class).withoutThreshold()` enables the custom event type. `Probe` uses two primitive fields (`int`, `long`) suitable for JFR.
3. `setMaxAge`/`setMaxSize` bound data retained in the recording stream's repository. **They do not control flush frequency.**
4. `stream.onEvent(...)` reads `emittedNanoTime` from `RecordedEvent`, captures `System.nanoTime()` in the callback, and computes the delta.
5. `AtomicLong.compareAndSet(-1, latencyNs)` stores the first measurement received by the callback; `AtomicInteger` lets the main thread safely read counts.
6. `CountDownLatch` notifies the main thread once at least one callback has run; this is a synchronization utility, not a JFR API.
7. `stream.onFlush(...)` simply increments a counter for flush boundaries observed by the consumer; it does not force a flush.
8. `startAsync()` runs the consumer on another thread so the main thread can keep emitting events.
9. The loop has a **bounded total timeout of roughly 6 seconds**, avoiding infinite waits and making no promise that an event must appear.
10. Try-with-resources calls `close()`. Per Javadoc, `close()` may stop immediately or after the next flush and **does not guarantee all actions have completed before returning**.

### 7.2. Limitations of This Measurement

- This is **end-to-end latency from before commit to callback**, not isolated flush time.
- It measures only **received events**; if an event is not recorded or misses the observation window, there is no latency sample for it.
- In the example, the producer may emit multiple events before the first callback arrives. `firstLatencyNs` reflects the **first event processed by the consumer**, not guaranteed to be `sequence == 1` if batching or ordering shifts.
- Times returned by `System.nanoTime()` must not be compared directly across different JVMs.
- `flushCallbacks` is the number of flush callbacks observed **up to the moment of printing**, not the batch count of all emitted events.
- Avoid cranking up emission frequency just to “force” a lower latency; doing so adds overhead, skews benchmarks, and increases JFR load.

## 8. `onFlush` and Callback Latency

A common question: “If `onFlush` has run, are all events from the producer guaranteed to have been received?”

**No.** `onFlush` only indicates that **the stream finished a batch/flush** per the consumer contract. It does not know how many more events the producer will commit, whether events passed thresholds, and does not mean all data across every buffer/runtime has been completely handed off.

### 8.1. Batch Boundaries Useful for Aggregators

Example counting events per batch:

```java
AtomicInteger inBatch = new AtomicInteger();

stream.onEvent("demo.FlushLatency", e -> {
    inBatch.incrementAndGet();
});

stream.onFlush(() -> {
    int count = inBatch.getAndSet(0);
    if (count > 0) {
        reportBatchCount(count);
    }
});
```

This is a snippet **inside a method**, where `reportBatchCount(int)` is an application-implemented function. It is not a standalone Java program.

If the `onEvent` callback filters one event type, `count` is only the number of **matching** events in that batch, not all JFR events. If you also register multiple `onEvent` callbacks for other types, establish a clear aggregation policy.

### 8.2. Why You Should Not Add `Thread.sleep(100)` and Assume Flushing Happened

`Thread.sleep` only pauses the thread for approximately the given minimum duration; it **does not command JFR to flush**. A test author might observe callbacks arriving in a few hundred milliseconds on their machine and accidentally turn that number into an assumption.

In reality, data readiness also depends on:

- CPU load and JVM/process scheduling;
- Event types, thresholds, and emission rates;
- JFR buffering/chunks, flush timing, and repositories;
- Parsing/ordering cost and callback work;
- Retention and whether the consumer keeps up with write throughput;
- I/O, disk, and access permission conditions;
- Whether the stream was actually started and kept alive long enough.

**Use synchronization signals** such as `CountDownLatch`/`CompletableFuture` and reasonable deadlines in tests, while still recognizing that a timeout is a **failure of the bounded observation condition**, not necessarily proof an event was never recorded.

## 9. Distinguishing “Event Period” from “Flush Interval”

In JFR, some system event types have a `period` setting, such as `jdk.CPULoad`. Configuration API:

```java
import java.time.Duration;

// Illustrative code snippet with RecordingStream stream variable:
stream.enable("jdk.CPULoad").withPeriod(Duration.ofSeconds(1));
```

This configures **how often the periodic event type is emitted** per the setting; it **does not guarantee** that every `jdk.CPULoad` event reaches `onEvent` exactly every 1,000 ms. Emission schedule + flush + callback introduce multiple sources of variance.

Similarly:

- `withThreshold(Duration.ofMillis(10))` applies an **event duration** threshold.
- `withoutStackTrace()` omits stack trace data, changing event overhead.
- `setOrdered(false)` disables consumer sorting, reducing overhead where ordering does not matter.
- `setMaxAge`/`setMaxSize` control **retention** duration/size, not flush cadence.

**Do not invent `RecordingStream.setFlushInterval(...)` for Java 17**: the Java 17 `RecordingStream` API publishes no such method. If a project uses another JDK/library with new flush options, read the **version-specific Javadoc/specification**. On the standard EventStream API covered here, `onFlush` is a notification callback, not a flush-control command.

## 10. Why Do Some Events “Arrive Late” Even After the Producer Finished?

There are four groups of causes to examine:

### Group A — No Valid Event Was Recorded

- Event type was not enabled on the recording.
- Event duration fell below the threshold.
- The event name in `onEvent("...")` did not match the actual custom event name.
- The callback was registered on the wrong type or the stream was not started.
- The JVM runtime configuration lacks JFR or cannot create a repository.

**Check:** Use a short recording with `enable(EventClass.class).withoutThreshold()`, run the producer, and dump/read the file. If the file lacks the expected event, isolate producer/settings before blaming the stream.

### Group B — Event Recorded, But Not Yet Through an Observable Flush

- Producer `commit()` is asynchronous with consumer delivery.
- The JVM uses buffering; data moves in batches.
- The stream just started and has not hit a flush cycle containing the event.
- The consumer opened the repository after a flush already occurred; by default it starts from the next flush.

**Check:** Register `onEvent` and `onFlush` callbacks and observe over a bounded wait window; compare against a dumped file when verifying whether data was recorded.

### Group C — Slow Consumer or Processing Issue

- `onEvent` performs heavy work (network, disk, database, synchronous logging).
- Consumer parsing/ordering and thread scheduling are delayed.
- The callback throws an exception that goes unreported.
- The application closes the stream immediately after `startAsync()`.

**Check:** Reduce callback cost, use `onError(...)`, copy needed fields, and offload heavy analysis to a bounded queue. Use latches/atomics for test synchronization.

### Group D — Historical Data Is No Longer Available

- The repository rotated chunks due to retention.
- `setMaxAge`/`setMaxSize` were too small relative to data rate.
- The stream could not keep up or requested `setStartTime` earlier than retained data.
- Events reside in a different recording file rather than the repository opened by the consumer.

**Check:** Manage retention policies and verify the exact source (`openRepository()`/`openRepository(Path)`/`openFile(Path)`). Do not treat `setStartTime` as a magic “recover” button for unrecorded or evicted data.

## 11. Comparing with Writing a File and Reading Offline

To separate delivery latency from whether events were collected at all, look at the **Recording → stop → dump → RecordingFile** pattern. Once recording stops and the dump succeeds, an offline consumer can inspect the dataset preserved in the recording.

Save standalone file **`JfrOfflineVerificationDemo.java`**:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordingFile;

public class JfrOfflineVerificationDemo {
    @Name("demo.Verification")
    public static class Verification extends Event {
        public int number;
    }

    private static void emit(int number) {
        Verification event = new Verification();
        event.number = number;
        event.commit();
    }

    public static void main(String[] args) throws Exception {
        Path path = Files.createTempFile("jfr-check-", ".jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.setToDisk(true);
                recording.enable(Verification.class).withoutThreshold();
                recording.start();

                emit(7);
                emit(8);
                emit(9);

                recording.stop();
                recording.dump(path);
            }

            List<Integer> values = RecordingFile.readAllEvents(path)
                    .stream()
                    .filter(event -> event.getEventType().getName()
                            .equals("demo.Verification"))
                    .map(event -> event.getInt("number"))
                    .sorted()
                    .toList();

            System.out.println("saved-values=" + values);
            System.out.println("saved-count=" + values.size());
        } finally {
            Files.deleteIfExists(path);
        }
    }
}
```

```bash
javac --release 17 JfrOfflineVerificationDemo.java
java JfrOfflineVerificationDemo
```

**Expected stdout on a JDK with working JFR and file permissions:**

```text
saved-values=[7, 8, 9]
saved-count=3
```

**Explanation:**

1. The recording selects the `Verification` event and disables the duration threshold.
2. The producer emits three events while the recording is active.
3. `stop()` ends the recording period; `dump(path)` saves the data file.
4. `RecordingFile.readAllEvents(path)` reads **offline**, filters for the matching event type, and sorts `number` for stable stdout.
5. `finally` deletes the file to avoid leaving diagnostic data on disk.

This is not a latency measurement of streaming callbacks: `RecordingFile` reads after the file has been written. An event present in the file yet missed by a callback within a deadline points toward investigating **stream windows, flushing, scheduling, retention, or consumer configuration**, rather than concluding the producer never committed. Conversely, if the file lacks the event, inspect the producer, enable/threshold settings, and recording window first.

**Handling very large files:** `readAllEvents` loads all events into memory; use `RecordingFile.hasMoreEvents()/readEvent()` to iterate event-by-event on large datasets.

## 12. `start()`, `startAsync()`, `close()`, and Stopping Risks

| Method | Behavior | Impact on Latency/Observation |
| --- | --- | --- |
| `start()` | Processes callbacks on the current thread, typically blocking until the stream ends | If called on the main thread, subsequent code **does not run** until the stream stops. |
| `startAsync()` | Processes callbacks on a separate thread | Main thread continues; lifecycle and synchronization must be managed. |
| `awaitTermination(Duration)` | Waits for stream completion or timeout/interruption | **Not** a force-flush operation or a wait for a specific event. |
| `close()` | Releases resources; may stop immediately or after the next flush | **Does not guarantee** all registered actions finish before returning. |
| `onClose(Runnable)` | Notifies when the stream closes | Not a signal that “all producer events have been processed.” |
| `onError(Consumer<Throwable>)` | Receives unexpected callback errors | Must be monitored so callback errors are not mistaken for slow flushing. |

**Dangerous example:**

```java
try (var stream = new jdk.jfr.consumer.RecordingStream()) {
    stream.enable("jdk.CPULoad");
    stream.onEvent("jdk.CPULoad", System.out::println);
    stream.startAsync();
}
// Exits try block immediately -> stream closes very early.
```

This is an **illustrative snippet**; callbacks are unlikely to have a chance to run before `close()`. Do not use this pattern as a JFR pass/fail test.

When consuming infrequent events or events with long periods, keep the stream alive for the designed observation window. In long-running applications, manage the stream as a service-level resource rather than creating and closing it per request without good reason.

## 13. Do Not Confuse Periodic Event Intervals with Streaming Latency

If you use `jdk.CPULoad` with `withPeriod(Duration.ofSeconds(1))`, there are two distinct intervals:

```text
Source event emission cadence:
event 1  ---------- period interval ---------- event 2 ...

Reception latency of each event:
event 1 --buffer/flush/dispatch--> callback 1
event 2 --buffer/flush/dispatch--> callback 2
```

The period interval configures **when the JVM emits periodic events**; latency is **how long after emission the consumer sees the event**. Events like GC or FileRead do not necessarily have a period like `CPULoad`; they are emitted when the corresponding activity occurs.

If someone asks “Why do I only see one CPU line per second?”, check `jdk.CPULoad`'s period setting first, before investigating flushing/latency. Do not tweak `threshold` expecting it to shorten `period`.

## 14. How Can Event Ordering and Batches Skew Metrics?

Suppose a dashboard computes the delta between two consecutive callbacks:

```text
callback A: event timestamp 12:00:01.100
callback B: event timestamp 12:00:01.300
callback C: event timestamp 12:00:01.200
```

Event C has an earlier timestamp than B yet arrives afterward due to separate batches. If code sets `lastTimestamp = current.getEndTime()` and assumes timestamps always increase, it may:

- Falsely flag events as “clock errors.”
- Compute negative durations when comparing timestamps across batches.
- Drop valid late-arriving samples.
- Assign events to the wrong aggregation bucket.

**Design approach:** adopt an appropriate out-of-order data policy, such as grouping by event time with a reasonable lateness tolerance, or explicitly accepting arrival order if only near-real-time telemetry is needed. Do not treat cross-batch ordering as a global JFR guarantee.

`setOrdered(false)` changes sorting within the stream; it does not erase event `endTime`s or alter producer emission order. Use it only once downstream is proven not to depend on ordering.

## 15. How to Isolate Latency Sources in Production

A reasonable diagnostic workflow:

1. **Verify JVM/JFR readiness:** is `jdk.jfr` present in the runtime? Can the repository be created/read? Is JFR access permitted?
2. **Verify event type:** exact event name? Custom `@Name`, and is it currently enabled?
3. **Verify source settings:** is a threshold filtering out short events? Is the event periodic or workload-driven?
4. **Verify producer:** is `commit()` actually being called while the recording is active?
5. **Verify consumer:** was `onEvent(...)` registered before `start()`? Is the stream reading the right repository? Was it started/closed properly?
6. **Verify batch/flush:** is `onFlush` running? Are other event types being delivered? Does data appear after a reasonable observation window?
7. **Cross-check offline:** if you suspect events are recorded but not streaming, use a short recording and stop/dump to inspect the `.jfr` file.
8. **Check backpressure:** are callbacks blocked by logging, I/O, or locks? Is CPU/disk busy? Is a bounded queue needed?
9. **Check retention:** does the repository still retain data for the target timeframe? Are `maxAge/maxSize` too small?
10. **Define real metrics:** clarify whether latency measures producer→callback or event end→callback. Analyze distributions rather than a single average.
11. **Test for missing/dropped data risks:** do you have an independent count source to reconcile against? Streaming reflects only **observed** events and maintains no automatic counter for unrecorded events.
12. **Do not turn observation into business logic:** when delivery guarantees and durability are needed, use a proper transaction log or message queue.

### 15.1. When Latency Spikes Suddenly

If stream latency jumps from sub-second to multiple seconds, inspect the **entire pipeline**, not just JVM flushing:

- Workload increases in event rate can require the consumer to decode far more data.
- Callbacks printing every event to console can hit slow I/O, especially when stdout flows through container/logging pipelines.
- Enabling many events with stack traces and large payloads increases both write and read cost.
- GC pauses or CPU saturation can delay the stream-processing thread.
- A heavily loaded or space-constrained disk repository can affect data reading.
- An event from long before stream startup may be replayed due to `setStartTime`; in that case, a “large age” is **historical age**, not live delivery latency.

**Improvements:** reduce event volume, filter by name with `onEvent(name, ...)`, keep callbacks lightweight, avoid unnecessary parsing, bound retention, and monitor event counts, batch counts, and latency per interval. Re-measure under representative load; never promise that a single configuration change reduces latency by a fixed ratio.

## 16. How to Name Metrics Without Misleading Readers

Illustrative names:

| Metric | Accurate Description | What It Does Not Prove |
| --- | --- | --- |
| `jfr_events_observed_total` | Number of events received by the consumer | Not the total `commit()` calls by the producer. |
| `jfr_stream_batches_observed_total` | Number of times the `onFlush` callback ran | Not the event count or JVM-wide flush count. |
| `jfr_observation_latency_ms` | Producer timestamp → callback time in the same JVM | Not “pure flush time.” |
| `jfr_event_age_at_callback_ms` | Event end timestamp → callback wall-clock time | Not suitable for comparison across unsynchronized JVMs/machines. |
| `jfr_stream_callback_errors_total` | Callback errors observed via `onError` | Not all errors on the producer side. |
| `jfr_events_per_batch` | Count of filter-matching events in a batch | Not all event types in the repository. |

A trustworthy dashboard must **document the measurement method** and make clear that **samples cover only received events**. For instance, computing p95 latency over callback-received events will not detect events dropped before recording; you need another count source or test.

When tracking both event time and processing time, retain both in aggregated data if out-of-order or correlation analysis is needed. Do not store only arrival timestamps and label them “when the event happened.”

## 17. Frequently Asked Questions and Common Mistakes

| Misconception | Reality | How to Handle |
| --- | --- | --- |
| “Once `commit()` finishes, `onEvent` must run immediately.” | Commit and callback go through buffers/flush/stream. | Use latches/timeouts; do not rely on synchronous delivery. |
| “`onFlush` is a force-flush button.” | It registers a post-batch callback. | Do not invent a fake `stream.flush()` API on EventStream. |
| “Each `onFlush` corresponds to one event.” | A batch may hold many events. | Count in `onEvent`; aggregate in `onFlush`. |
| “Repository streams read all events from the start.” | Defaults to the **next flushed event**. | Use `setStartTime` when needed and data is still retained. |
| “`openFile` shows live latency.” | Reads historical files; callbacks depend on read speed. | Do not subtract event-time to report live latency. |
| “No callback means the event wasn't committed.” | Could be unflushed, filter mismatch, closed stream, or retention. | Check the producer and offline recordings. |
| “`withPeriod(1 s)` forces a flush every second.” | Period configures periodic event emission. | Separate producer frequency from delivery latency. |
| “A low `setMaxSize` makes flushing faster.” | `maxSize` bounds disk retention. | Configure for storage capacity, not as a flush controller. |
| “`startAsync` makes the consumer synchronously ready.” | Consumer runs on a separate thread with scheduling/races. | Register before start, use timeouts and repeated test emissions. |
| “`close()` means all callbacks have finished.” | Javadoc explicitly denies that guarantee. | Design lifecycle/synchronization so critical data is not lost. |
| “Events are sorted by endTime across the whole stream.” | Ordering is guaranteed **within a batch**. | Handle cross-batch out-of-order events if needed. |
| “Measured latency is pure flush delay.” | End-to-end includes many components. | Name metrics accurately and use proper tools for isolated measurement. |
| “JFR guarantees exactly-once delivery.” | It is not a transactional queue. | Use a broker, database, or transaction log for business workflows. |

## 18. Self-Check Exercises

### Exercise 1 — Order of Timestamps

A custom event is emitted at `t0`, the JVM flushes at `t1`, and the callback handles it at `t2`. Can `t2 == t0` be assumed by contract?

**Answer:** No. JFR delivers in batches; callbacks run when the consumer reads the data. End-to-end latency is measured from `t0` to `t2`, and you cannot directly deduce `t1 − t0`.

### Exercise 2 — If `onFlush` Runs Twice

Does that guarantee exactly two events reached the consumer?

**Answer:** No. `onFlush` signals flush boundaries, not one callback per event. A batch can contain many events; to count matching events, increment a counter inside `onEvent`.

### Exercise 3 — Repository Stream Started Late

An event was flushed before `EventStream.openRepository()` started with default settings. Will it be replayed?

**Answer:** Not automatically. Per Javadoc, the stream starts by default from the **next flushed event**. You can use `setStartTime(Instant)` before starting to request historical data, provided the data is still in the repository.

### Exercise 4 — Measuring Latency with Two APIs

Does `Duration.between(e.getEndTime(), Instant.now())` have the same semantics as `System.nanoTime() − emittedNanoTime`?

**Answer:** Not quite. The first uses wall-clock time from the event's end time; the second measures monotonic time from a producer-captured mark to the callback in the same JVM. Neither isolates pure flush time.

### Exercise 5 — Why Can't a Fixed Millisecond Output Be Promised?

**Answer:** Flushing/buffering, thread scheduling, CPU/GC/disk load, event volume, and callback processing vary. The `EventStream` documentation offers no “callback within N ms” SLA per commit.

### Exercise 6 — Does `setOrdered(false)` Process Events Immediately on Commit?

**Answer:** No. It controls consumer sorting; it does not bypass flushing/batching and does not eliminate source latency.

### Exercise 7 — What Does `withPeriod(Duration.ofSeconds(1))` Mean?

**Answer:** A period setting for **periodic event sources** (when supported by the event type); not a flush interval. Callbacks still arrive when data becomes available and is dispatched.

### Exercise 8 — Closing the Stream After One `commit()`

If you call `startAsync()`, commit an event, and immediately exit the `try` block, is the callback guaranteed to have received the event?

**Answer:** No. `close()` may stop before or after a flush per the API, and does not guarantee all registered actions finish before returning. Manage lifecycle and timeouts properly.

### Exercise 9 — An Event Is in the File But Missing from the Stream

Is this a producer bug?

**Answer:** Not necessarily. The file proves the event was recorded during the recording window; check late stream startup, the next-flush default, retention, filters, thread scheduling, and close timing.

### Exercise 10 — Measuring Latency When Reading Historical Data

`EventStream.openFile("old.jfr")` replays an event from the previous day. `Instant.now() − getEndTime()` is large. Should this be called “today's JFR flush latency”?

**Answer:** No. This is primarily the **age of the historical event at read time**. Distinguish live observation latency from offline replay.

## 19. Applicable Official References

1. [Java SE 25 Javadoc — `jdk.jfr.consumer.EventStream`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): batch delivery, `onFlush`, `setOrdered`, `openRepository` default next flushed event, `start/startAsync`, and `close`.
2. [Java SE 17 Javadoc — `EventStream`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): API supported in Java 17, compilation baseline for the examples.
3. [Java SE 25 Javadoc — `RecordingStream`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): creating a recording alongside a live stream, `enable`, callbacks, and data limits.
4. [Java SE 17 Javadoc — `RecordingStream`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): `setMaxAge/setMaxSize/startAsync/onFlush` methods on the target version.
5. [Java SE 25 Javadoc — `jdk.jfr.Recording`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Recording.html): recordings, flushing to repository, `setToDisk`, `stop`, `dump`, and retention.
6. [Java SE 25 Javadoc — `jdk.jfr.consumer.RecordingFile`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading `.jfr` data after recording.
7. [Java SE 25 Javadoc — `jdk.jfr.consumer.RecordedEvent`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): `getEndTime`, `getStartTime`, `getDuration`, and field access.
8. [Java SE 25 Javadoc — `jdk.jfr.Event`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Event.html): `commit`, `isEnabled`, `shouldCommit`, and event lifecycle.
9. [Java SE 25 Javadoc — `jdk.jfr.EventSettings`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): `withPeriod`, `withThreshold`, and `withoutThreshold` as event settings, not stream flush commands.
10. [JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349): background introducing streaming in Java 14; for new applications, follow the current JDK APIs listed above.

**Key takeaway:** Producers call `Event.commit()`, but EventStream **does not dispatch synchronously on the spot**. Data passes through recording/buffering and is delivered **in batches upon flush**, after which `onEvent` runs; `onFlush` signals **batch boundaries**, without forcing a flush. `openRepository()` reads by default from the **next flushed event**, not the entire history. When reporting latency, label it accurately as **producer→callback** or **event end→callback**, state real-world variance, and **do not treat EventStream as a system with an exactly-once or hard real-time SLA**.