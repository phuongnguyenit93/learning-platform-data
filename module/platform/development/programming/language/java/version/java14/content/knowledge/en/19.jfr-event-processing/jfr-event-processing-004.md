# JFR Event Ordering and the `setOrdered` Option in `RecordingStream`

## 1. Objectives and Core Conclusions

**Java Flight Recorder (JFR)** records events related to the JVM and the application. With **`jdk.jfr.consumer.RecordingStream`**, a Java program can register an `onEvent(...)` callback and receive event data continuously from the **current JVM**, instead of only reading a recording file after completion.

Since **Java 14**, JEP 349 introduced **JFR Event Streaming** into Java. In this API, learners commonly need to know: *does callback order reflect the exact chronological order of all events?* And when should you call:

```java
stream.setOrdered(true);  // Sort chronologically within each batch.
stream.setOrdered(false); // Disable sorting performed by the stream.
```

These are **two mutually exclusive configuration choices**, not commands to call sequentially on the same stream: in practice, **pick one** depending on your processing needs.

According to the official Java 17 and Java 25 Javadocs:

- Events arrive in **batches**. With **`setOrdered(true)`**, events **within the same batch** are sorted chronologically based on the **event end time** (`RecordedEvent.getEndTime()`).
- **There is no guarantee of global chronological ordering across batches**: an event in a later batch may still have an end time **earlier** than an event already delivered to the callback in a previous batch.
- **`setOrdered(false)`** skips sorting to avoid unnecessary sorting overhead when the application does not care about order; this **does not force** events to arrive out of order. They may still *incidentally* arrive in chronological order.
- Both values only affect **event delivery order to callbacks**; they do **not** alter when events actually occurred, recorded timestamps, enabled event types, event generation rate, stream lifecycle, or data retention limits.

**Distinction to keep in mind:** the `setOrdered` method description in the Javadoc mentions *chronological order / time committed to stream*, while the `EventStream` overview clearly explains **sorting by end time within each batch** and guarantees ordering only within a batch. When verifying, use **`RecordedEvent.getEndTime()`** and compare **per batch**, rather than assuming every callback across the entire application will have monotonically increasing timestamps forever.

This lesson uses **stable Java 17+** APIs present in modern JDKs, without `--enable-preview` or workarounds from older versions. All standalone code in this lesson has been verified with `javac --release 17`.

After studying this, you will know how to create a stream, choose `true`/`false` appropriately, understand `onFlush`, verify order with data rather than assumptions, avoid confusing timestamps with sequence numbers, and handle cases requiring global order.

## 2. Prerequisite Concepts

### 2.1. `Event`, `RecordedEvent`, and callbacks

A JFR event represents information about an activity. Applications can define a custom class extending `jdk.jfr.Event` or use built-in event types such as `jdk.CPULoad` and `jdk.GarbageCollection`.

When the stream processes recording data, the callback receives **`jdk.jfr.consumer.RecordedEvent`**:

```java
stream.onEvent("jdk.CPULoad", event -> {
    System.out.println(event.getEndTime());
});
```

This is a **snippet** to place in a scope that has a `RecordingStream stream` and enables the required event. `getEndTime()` returns the event end time as an `Instant`. If an event has a duration, `getStartTime()` and `getEndTime()` may differ.

Do not confuse:

- **Start time:** `event.getStartTime()` — when the recorded activity began.
- **End time:** `event.getEndTime()` — when it ended, used as the sort key within a batch per the `EventStream` documentation.
- **Callback execution time:** when the consumer actually processes the event; it can be later due to buffering, chunk/flush, scheduling, load, and stream activity.
- **Business sequence field:** a `long sequence` you store in an event yourself; it **does not replace timestamps** and does not by itself prove all sources are causally ordered.

### 2.2. Batches and `onFlush(Runnable)`

`EventStream` delivers data in **batches**. When a batch finishes, the stream can invoke a registered action:

```java
stream.onFlush(() -> {
    System.out.println("Finished one batch");
});
```

The `onFlush` callback is a suitable place to aggregate or push a batch's processed data onward as the JVM prepares the next batch.

Visualization:

```text
Events recorded in the JVM
       |
       v
JFR repository / data available at a flush
       |
       v
Batch A: [event A1, A2, A3] -- sorted if ordered=true
       |
       v
onEvent(A1), onEvent(A2), onEvent(A3), onFlush()
       |
       v
Batch B: [event B1, B2] -- sorted independently
       |
       v
onEvent(B1), onEvent(B2), onFlush()
```

**Important:** ordering by end time is guaranteed only **within the set of events available in the same batch**. An event coming from another thread or just published in the next batch can have an end time **smaller** than an event from the previous batch.

### 2.3. Callback order is not proof of causality

Suppose event X starts before event Y but completes after Y. When sorted by **end time**, Y may be delivered to the callback before X — **consistent** with JFR rules, not a bug. Equal timestamps also do not automatically establish a stable business tie-breaker.

For business processing requiring "step 1 must come before step 2," record a reliable **request/trace ID** or **sequence** and design separate synchronization/correlation logic. `setOrdered(true)` does not establish *happens-before* across two threads, does not build a system-wide total order, and does not provide an exactly-once guarantee.

## 3. Syntax, Placement, and Scope of Effect

The `RecordingStream` class implements the `EventStream` interface. `setOrdered(boolean)` is defined in `jdk.jfr.consumer.EventStream` and implemented by `RecordingStream`.

**Enabling sorting when relative time within a batch matters:**

```java
try (var stream = new jdk.jfr.consumer.RecordingStream()) {
    stream.setOrdered(true);
    stream.enable("jdk.CPULoad");
    stream.onEvent("jdk.CPULoad",
                   event -> System.out.println(event.getEndTime()));
    stream.start(); // Blocks the current thread until the stream closes.
}
```

This is a **snippet illustrating configuration and lifecycle**. In a long-running service, another thread or condition must call `close()`, or `startAsync()` must be used. The example is not a program with fixed stdout.

**Disabling sorting when only order-independent aggregation is needed:**

```java
try (var stream = new jdk.jfr.consumer.RecordingStream()) {
    stream.setOrdered(false);
    stream.enable("jdk.CPULoad");
    stream.onEvent("jdk.CPULoad",
                   event -> updateMetrics(event));
    stream.start();
}
```

The second snippet assumes an application-defined `updateMetrics(RecordedEvent)` method exists; it is an **illustrative snippet**, not a standalone runnable program. Applications that merely count, sum, or build histograms without needing sorting can choose `false`.

**Best practice:** choose and set `setOrdered(...)` **before `start()`/`startAsync()`** alongside `enable` and callbacks so the policy is clear from the first batch. Do not claim calling the setter after starting *always* fails: the `setOrdered` Javadoc does not state the same "must be set before starting" restriction as some start/end time setters.

### 3.1. Is calling the setter mandatory?

No. The `EventStream` Javadoc describes within-batch sorting as normal behavior; you can call `setOrdered(true)` explicitly to express intent to depend on order. If order does not matter, use `setOrdered(false)` to avoid sorting work. When measuring performance, document the JVM/JDK and settings rather than implicitly assuming "skipping sorting is definitely X% faster."

### 3.2. Do not confuse `RecordingStream` with `EventStream.openFile`

| Stream type | Purpose | Has `setOrdered`? |
| --- | --- | --- |
| `RecordingStream` | Both collects and consumes JFR for the current JVM | Yes |
| `EventStream.openFile(Path)` | Reads events from an existing `.jfr` file | Yes |
| `EventStream.openRepository()` | Reads events from a repository via API | Yes |
| `jdk.jfr.Recording` | Controls a recording and dumps data | Does not have consumer stream `setOrdered` |

Java 17/25 documentation continues to publish `setOrdered` on `EventStream` and `RecordingStream`. Although `EventStream.openFile` is useful for testing on fixed data, **the focus of this lesson is `RecordingStream`**, and the same ordering rule applies to the interface it implements.

## 4. Java 17+ Program: Processing a Stream in the Current JVM

To avoid relying on GC/CPU events that vary across machines, the program defines a custom event named `demo.OrderingPulse`. It runs the stream in both modes, waits to receive **at least one** event within at most 10 seconds, and checks non-decreasing end times **within observed batches** when `ordered=true`.

**File `RecordingStreamOrderingDemo.java`:**

```java
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.consumer.RecordingStream;

public class RecordingStreamOrderingDemo {
    @Name("demo.OrderingPulse")
    static class Pulse extends Event {
        long sequence;
    }

    static void observe(boolean ordered) throws Exception {
        CountDownLatch seen = new CountDownLatch(1);
        AtomicReference<Instant> previous = new AtomicReference<>();
        AtomicBoolean orderedInsideBatch = new AtomicBoolean(true);

        try (RecordingStream stream = new RecordingStream()) {
            stream.setOrdered(ordered);
            stream.setMaxAge(Duration.ofMinutes(2));
            stream.setMaxSize(8L * 1024 * 1024);
            stream.enable(Pulse.class).withoutThreshold();

            stream.onEvent("demo.OrderingPulse", event -> {
                Instant time = event.getEndTime();
                Instant old = previous.getAndSet(time);
                if (old != null && time.isBefore(old)) {
                    orderedInsideBatch.set(false);
                }
                seen.countDown();
            });

            stream.onFlush(() -> previous.set(null));
            stream.startAsync();

            for (long i = 0; i < 100; i++) {
                Pulse p = new Pulse();
                p.sequence = i;
                p.commit();
            }

            boolean received = seen.await(10, TimeUnit.SECONDS);
            System.out.println("orderedFlag=" + ordered);
            System.out.println("observedAnEvent=" + received);

            if (ordered) {
                System.out.println("orderedWithinObservedBatches=" +
                        orderedInsideBatch.get());
            }
        }
    }

    public static void main(String[] args) throws Exception {
        observe(true);
        observe(false);
    }
}
```

**Compile and run on Java 17+:**

```bash
javac --release 17 -encoding UTF-8 RecordingStreamOrderingDemo.java
java RecordingStreamOrderingDemo
```

**Output observed on HotSpot JDK 24:**

```text
orderedFlag=true
observedAnEvent=true
orderedWithinObservedBatches=true
orderedFlag=false
observedAnEvent=true
```

The `observedAnEvent` lines depend on JFR availability, flush progress, and environment speed: if no event arrives before the deadline, it could be `false`. The example deliberately **does not print a fixed event count** or `sequence` order; asynchronous callback invocation does not allow assuming all 100 events are received within 10 seconds. In environments where JFR is unavailable or the repository cannot be accessed, instantiating `RecordingStream` may fail.

### 4.1. Structure-by-structure analysis

1. `@Name("demo.OrderingPulse")` names the custom event type. `Pulse extends Event` has one data component `sequence`, updated and committed via `commit()` in a loop.
2. `setOrdered(ordered)` sets the stream mode. The same class runs with two different values, making comparison easy without two separate classes.
3. `setMaxAge` and `setMaxSize` limit history stored in the JFR disk repository; they are **separate** from callback sorting. These are auxiliary operational settings, not prerequisites for `setOrdered`.
4. `stream.enable(Pulse.class).withoutThreshold()` enables collection of the custom event with an appropriate threshold for the demo.
5. `stream.onEvent("demo.OrderingPulse", ...)` receives `RecordedEvent`; `getEndTime()` is compared with the previous value via `AtomicReference`. If earlier, the program marks ordering as violated.
6. `onFlush(() -> previous.set(null))` **resets the marker at the end of each batch**, so an event in a later batch with an earlier end time than the previous batch is not mistaken for an ordering rule violation.
7. `startAsync()` moves callback processing to a separate thread. `CountDownLatch` waits for at least one event; the program does not use `Thread.sleep(...)` as proof that a flush occurred.
8. `try-with-resources` guarantees `close()`, preventing the JFR thread from running indefinitely. In the `ordered=false` branch, no ordering assertion or claim is made; even though events *may* arrive chronologically, there is no guarantee to rely on.

**Testing limitation:** `orderedWithinObservedBatches=true` reflects only data **delivered to callbacks** in that run; it does not prove the stream received all events or that every batch was large. `setOrdered(true)` gets its semantics from the Javadoc; the program demonstrates how to verify, not a proof replacing the specification.

### 4.2. Why not print and compare `sequence` to check chronological sorting?

`sequence` in `Pulse` is the event-creation loop index. It is not a standard clock, nor does it always align with `getEndTime()` when events have durations or are created from multiple threads. Therefore, even though `setOrdered(true)` works properly by **end time within a batch**, `sequence` should not be used as the sole criterion for whether sorting succeeded or failed.

If business goals require a **logical order** (such as transaction steps), include a sequence/correlation ID in the event and use application-level mechanisms to validate the sequence, rather than inferring logical order solely from JFR timestamps.

## 5. Deterministic Example: Testing the Same JFR File with `true` and `false`

Live streaming has asynchronous timing. To test `setOrdered` behavior without depending on real-time delivery speed, you can create a JFR file containing **10 custom events**, read that file via `EventStream.openFile(...)` twice, and compare event counts and within-batch ordering properties.

This example still exercises the **same `EventStream.setOrdered` implemented by `RecordingStream`**. It is not meant to prove that `false` inevitably scrambles events; it compares the two modes on fixed data.

**File `OrderedFileEventsDemo.java` — Java 17+:**

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.EventStream;

public class OrderedFileEventsDemo {
    @Name("demo.OrderedPulse")
    static class Pulse extends Event {
        int index;
    }

    record Stats(int count, boolean monotonicWithinBatches,
                 int batches) {}

    static Stats consume(Path file, boolean ordered) throws Exception {
        AtomicInteger count = new AtomicInteger();
        AtomicInteger batches = new AtomicInteger();
        AtomicReference<Instant> last = new AtomicReference<>();
        boolean[] monotonic = {true};

        try (EventStream events = EventStream.openFile(file)) {
            events.setOrdered(ordered);
            events.onEvent("demo.OrderedPulse", event -> {
                Instant end = event.getEndTime();
                Instant previous = last.get();

                if (previous != null && end.isBefore(previous)) {
                    monotonic[0] = false;
                }

                last.set(end);
                count.incrementAndGet();
            });
            events.onFlush(() -> {
                batches.incrementAndGet();
                last.set(null);
            });
            events.start();
        }

        return new Stats(count.get(), monotonic[0], batches.get());
    }

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("jfr-order-demo-", ".jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.enable(Pulse.class).withoutThreshold();
                recording.start();

                for (int i = 0; i < 10; i++) {
                    Pulse pulse = new Pulse();
                    pulse.index = i;
                    pulse.commit();
                }

                recording.stop();
                recording.dump(file);
            }

            Stats ordered = consume(file, true);
            Stats unordered = consume(file, false);

            System.out.println("orderedCount=" + ordered.count());
            System.out.println("orderedWithinBatchNondecreasing=" +
                    ordered.monotonicWithinBatches());
            System.out.println("unorderedCount=" + unordered.count());
            System.out.println("sameCount=" +
                    (ordered.count() == unordered.count()));
            System.out.println("orderedFlushCallbacks=" + ordered.batches());
            System.out.println("unorderedFlushCallbacks=" + unordered.batches());
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

**Compile and run:**

```bash
javac --release 17 -encoding UTF-8 OrderedFileEventsDemo.java
java OrderedFileEventsDemo
```

**Verified output on HotSpot JDK 24:**

```text
orderedCount=10
orderedWithinBatchNondecreasing=true
unorderedCount=10
sameCount=true
orderedFlushCallbacks=1
unorderedFlushCallbacks=1
```

The `FlushCallbacks` count reflects how JFR segmented the file in **that specific run**, which may differ on another JVM or under different recording conditions. When the readable file contains exactly 10 custom events, the count for each mode will be 10. `sameCount=true` shows that toggling sorting does not act as an event filter. In another environment, flush timing/chunk boundaries may differ; **do not use a fixed batch count as a pass/fail condition for the API**.

### 5.1. Why compare by `getEndTime()` and reset on `onFlush`?

- A JFR recording can contain events with durations, so `getStartTime()` and `getEndTime()` differ; the ordering specification in the `EventStream` overview refers to end time.
- `last` is the marker within the **current batch**. After `onFlush`, it is reset to `null` so a new batch is not compared against the previous batch.
- `ordered.monotonicWithinBatches()` reflects the condition "timestamps are non-decreasing among events received **in the same batch**," not evaluating global order.
- `consume(file, false)` still computes `monotonic` for observation, but the program assigns no guarantee meaning to that result. `setOrdered(false)` **drops the sorting guarantee**; it does not mean every batch is guaranteed to contain an inversion.
- `Files.deleteIfExists(file)` cleans up the temporary file when done, avoiding keeping recordings with unnecessary internal data.

### 5.2. Is `getEndTime()` guaranteed to be *strictly* increasing?

**No.** Events can have equal timestamps due to clock resolution or how they are recorded. The right rule when checking an ordered batch is **non-decreasing** (`!current.isBefore(previous)`), not **strictly increasing** (`current.isAfter(previous)`). When timestamps are equal, do not assume a fixed order by event name, thread ID, or `sequence`, unless your application contract explicitly defines a tie-breaker.

## 6. `setOrdered(true)`: When Is It Valuable?

Consider `true` when the consumer needs to inspect events within each batch **in chronological progression**:

- **Performance analysis timeline:** print GC, I/O, lock, or CPU events sequentially by end time for easier reading.
- **Time-gap analysis:** compute intervals between events in a batch without re-sorting each batch yourself.
- **Dashboard/diagnostic display:** ordering within each batch makes displayed results easier to read.
- **Local event sequence processing:** a processing step can rely on within-batch order, while still handling the case where a new batch brings an older timestamp.
- **Offline streams:** reading a JFR file and wanting within-batch ordering when exporting data.

Setting `true` cannot solve every delivery requirement:

1. It **does not create** a permanently sorted global history across multiple batches.
2. It **does not guarantee** immediate or complete delivery of all events when JFR is overloaded, events are disabled/sampled, retention drops data, or the consumer falls behind.
3. It **does not alter** event start/end timestamps.
4. It **does not establish** causal relationships across multithreaded operations.
5. It **does not define** a stable order for events with equal end times.

**Real-world example:** if your observability system draws a per-batch timeline and simply appends all batches together, the chart may contain a few backward steps in end time at batch boundaries. This is a documented JFR behavior in the Javadoc, not necessarily a bug in `setOrdered(true)`.

## 7. `setOrdered(false)`: When Should Sorting Be Disabled?

Consider `false` when **computation results do not depend on callback order**:

- Counting occurrences of an event type.
- Summing durations or recorded bytes.
- Computing latency histograms, duration distributions, or min/max/average with proper thread-safe handling.
- Aggregating metrics by event type, service, or interval after reading the timestamp.
- Forwarding events to a downstream system that has its own sorting/correlation pipeline.

Example:

```java
java.util.concurrent.atomic.LongAdder total =
        new java.util.concurrent.atomic.LongAdder();

stream.setOrdered(false);
stream.onEvent("jdk.GarbageCollection", event -> total.increment());
```

This is a **snippet** inside a method with a `RecordingStream stream` and the appropriate event enabled. The total count of processed events **is unaffected** by callback order.

Disabling sorting may reduce the CPU/memory work required for the sorting step, though **no specific performance speedup is guaranteed**. For small workloads, the difference may be unmeasurable; on other systems, cost depends on event count, batch size, callback work, and JFR recording overhead. Benchmark with the same event settings, JDK, and realistic load.

### 7.1. Does `false` mean reverse sorting?

No. `setOrdered(false)` means the stream **does not need to sort events before delivering them to callbacks**. When reading a file whose events are already nearly chronological, even `false` mode may look completely ascending. **Do not write a unit test expecting to observe an inversion** just to prove sorting is off.

### 7.2. Does it change the event count?

The `ordered` parameter only controls ordering. It is **not a filter** and not an event-selection setting. If the same file read executes completely in both modes, the number of matching events read should not change *solely because* of `setOrdered`. However, in a **live stream**, do not mechanically compare callback counts across two separate runs: runtime data and stream closing times differ.

## 8. When Is Global Ordering Needed?

The Javadoc clearly states that streams do not promise chronological order **across batches**. Some applications require broader ordering, such as merging timelines from multiple sources, analyzing trace chains, or reconstructing an incident when data arrives late.

**For a finite file or a completely collected dataset**, you can store immutable snapshots of the needed fields and sort after reading finishes:

```java
record Point(java.time.Instant endedAt,
             String eventName,
             long sequence) {}

java.util.List<Point> points = new java.util.ArrayList<>();

stream.onEvent("demo.OrderingPulse", event -> {
    points.add(new Point(
        event.getEndTime(),
        event.getEventType().getName(),
        event.getLong("sequence")));
});

// After the stream completes and no callback writes to points anymore:
points.sort(java.util.Comparator
    .comparing(Point::endedAt)
    .thenComparingLong(Point::sequence));
```

This is an **illustrative snippet**; `Point` and `stream` must be placed in proper scope, and it is not a standalone program. `sequence` in the example assumes the actual event source has that field. For large datasets, bound the number of elements and avoid keeping all events in the heap.

**Note:** sorting by `endedAt` and `sequence` only defines an **output order in the list**. It **does not prove** causal relationships between events, recover data that was never recorded, or guarantee that timestamps across systems share the same clock quality.

### 8.1. Unbounded streaming requires windows and a late-arrival policy

For an infinitely running real-time stream, you cannot guarantee that **no** older event will ever arrive in the future without assuming a maximum delay. A practical approach:

1. Determine an acceptable maximum lateness based on data sources and business requirements.
2. Buffer events in a **bounded buffer** keyed by end time and appropriate correlation key.
3. Emit results after a chosen **watermark/wait window**; adopt a policy for handling late events.
4. If an event arrives after the window closes, decide whether to drop it, update metrics, or emit a correction.
5. Monitor latency, buffer memory, late events, and data dropped due to retention.

This is **application pipeline design**, not an automatic feature of `RecordingStream.setOrdered(true)`. Be aware of uncertainty from cross-system clocks, events with durations, and differing sources.

### 8.2. Ensuring logical order via sequence/correlation

When reconstructing the order of **processing steps within a request**, record `requestId` and an application-managed sequence. Do not treat end time alone as logical order across threads. If a request consists of multiple events created at different times, an application sequence helps interpret the steps; however, ensure sequence assignment is thread-safe and meaningful in your domain.

## 9. Distinguishing `setOrdered` from Other JFR Settings

| Category | API | Effect |
| --- | --- | --- |
| Callback ordering | `setOrdered(boolean)` | Enable/disable sorting by end time **within each batch** |
| Age-based data retention | `RecordingStream.setMaxAge(Duration)` | Retention of recording data in the repository |
| Byte-based data retention | `RecordingStream.setMaxSize(long)` | Size retention, evicting old chunks |
| Event selection | `enable(Class/String)`, `disable(...)` | Which event types are recorded |
| Event recording conditions | `EventSettings.withThreshold`, `withPeriod` | Per-event-type threshold/period |
| Receiving callbacks | `onEvent(...)` | Handle events consumed by the stream |
| Batch boundary | `onFlush(Runnable)` | Signals a batch flush completed; suited for aggregation |
| Reusing callback objects | `setReuse(boolean)` | Whether `RecordedEvent` instances may be reused |
| Starting processing | `start()`, `startAsync()` | How callbacks execute: blocking or asynchronous |
| Closing stream | `close()` | Stop/release resources |
| Consumption time bounds | `setStartTime(Instant)`, `setEndTime(Instant)` | Select time window to read/stop |
| Creating a recording file | `Recording.dump(Path)` or appropriate export API | Save JFR to file, not sorting |

**Important note about `setReuse`:** per the `EventStream` Javadoc, the same `RecordedEvent` object may be reused to represent multiple events. If you want to **retain event objects after the callback finishes**, consider `setReuse(false)`. In many cases it is better to **extract needed fields into an immutable copy** (like the `Point` record in the previous section) rather than storing `RecordedEvent` references directly in an unbounded `List`.

Do not confuse `setReuse(false)` with `setOrdered(false)`: one controls **object reuse**, while the other controls **sorting**. Default object reuse can affect how you store, correlate, and inspect timestamps later, making this an important consideration when building pipelines that require global sorting.

## 10. Common Mistakes and How to Avoid Them

### Mistake 1 — Assuming `setOrdered(true)` sorts the entire history permanently

Incorrect. It sorts **per batch** for events the JVM has at that flush. A later batch can carry timestamps older than an earlier batch. **Fix:** if global order is needed, process further downstream or sort the file after full collection.

### Mistake 2 — Assuming `setOrdered(false)` intentionally reverses order

Incorrect. It only **disables sorting**, not shuffling or reversing. **Fix:** do not write tests expecting inversions; assert that business outputs do not depend on callback order.

### Mistake 3 — Using `getStartTime()` to claim `setOrdered` is broken

Events can have durations: event A starts before B yet finishes after B. JFR sorts by **end time within a batch**. **Fix:** use `getEndTime()` for the appropriate check, and consider duration when analyzing timelines.

### Mistake 4 — Checking global monotonicity without resetting at `onFlush`

If an event in a later batch is older than one in the previous batch, a global check may falsely report an API error. **Fix:** reset your marker at batch boundaries or keep tests measuring global lateness separate from `setOrdered`'s contract.

### Mistake 5 — Assuming every event will trigger a callback

Filtering, thresholds, sampling, flushing, retention, and stream closing time can all affect observed event counts. **Fix:** measure actual callbacks, use bounded synchronization, and do not require all N callbacks just because `commit()` was called N times in a live demo.

### Mistake 6 — Confusing logical order with chronological order

Thread scheduling and async work can make completion order differ from request submission order. **Fix:** record sequence/correlation IDs when business order needs to be represented and ensure proper ID generation.

### Mistake 7 — Forgetting to use `onFlush` when analyzing batches

If tracking order within a batch, missing the boundary easily causes false conclusions across two batches. **Fix:** register `onFlush` and clearly demarcate which batch's data was processed.

### Mistake 8 — Putting heavy work directly inside callbacks

Heavy CPU/I/O inside `onEvent` can delay the stream, increase resource usage, and degrade throughput. **Fix:** keep callbacks short, offload to a bounded queue/pipeline if needed, and measure latency and throughput.

### Mistake 9 — Keeping `RecordedEvent` long-term without considering `setReuse`

Event objects may be reused per the Javadoc. **Fix:** use `setReuse(false)` when retaining references, or snapshot fields into separate objects; manage memory explicitly.

### Mistake 10 — Setting `setOrdered(false)` and believing no events can arrive in chronological order

Having no sorting guarantee does not mean order is required to be scrambled. **Fix:** do not infer from one lucky run that `false` is still guaranteed by the JVM to be chronologically ordered.

### Mistake 11 — Using `setMaxAge` instead of `setOrdered`

`maxAge` limits the age of recorded data retained in the disk repository; it does not determine callback ordering. **Fix:** choose the API with the right responsibility.

### Mistake 12 — Thinking sorting is free or always equally fast/slow

Sorting adds processing; skipping sorting can help throughput, but the effect depends on batch size, JDK, CPU, and load. **Fix:** benchmark on realistic data; do not claim fixed speedup percentages without measuring.

### Mistake 13 — Forgetting to close the stream

`start()` can block the calling thread, and `startAsync()` continues processing separately. An unclosed stream can hold resources unintentionally. **Fix:** use `try-with-resources` and an explicit closing policy.

### Mistake 14 — Depending on order among events with identical timestamps

Two events with equal `getEndTime()` have no business tie-breaker guaranteed by `setOrdered`. **Fix:** if deterministic output is required, sort additionally by a meaningful key you manage (such as a per-request sequence).

### Mistake 15 — Comparing two separate live recording runs as an absolute benchmark

Callback counts and ordering can vary due to JVM load, flush timing, and non-identical data. **Fix:** for testing sorting logic, use a fixed JFR file; for live benchmarks, stabilize load and settings and track latency/CPU across multiple runs.

## 11. Responsible Testing and Operations

When building a service that consumes JFR continuously, check the following items:

- [ ] Explicitly choose `setOrdered(true)` if within-batch order matters, or `false` if computations are order-independent.
- [ ] Document clearly in the consumer that **global chronological order is not guaranteed**.
- [ ] Use `RecordedEvent.getEndTime()` to verify ordering per the Javadoc.
- [ ] Track batch boundaries with `onFlush` if logic depends on each batch.
- [ ] Do not treat `false` as an event-scrambling mode and do not write tests depending on inversions.
- [ ] Keep event callbacks short; do not block with long I/O or heavy computation.
- [ ] If caching data, use bounded buffers and understand `setReuse`.
- [ ] Distinguish retention via `setMaxAge`/`setMaxSize` from ordering.
- [ ] Test in JDKs and environments where JFR is active.
- [ ] With live streams, use timeouts and accept non-deterministic timing.
- [ ] With JFR files, maintain deterministic tests on the same data for both modes.
- [ ] If global ordering is required, implement a late-event policy, window/watermark, or offline sort.
- [ ] If data contains thread names, stack traces, or sensitive application details, restrict read/export/retention permissions.
- [ ] Ensure `close()` cleanup and monitor latency, batch size, and flush rate.
- [ ] Do not infer causality solely from timestamps or callback invocation order.

## 12. Practice Exercises

1. **Conceptual distinction:** state two reasons why `setOrdered(true)` does not guarantee absolute chronological order across all callbacks of a long-running stream.
2. **Syntax:** create a `RecordingStream`, enable `jdk.CPULoad`, and choose `setOrdered(false)` because you only want to count events.
3. **Within-batch verification:** use `onFlush` to reset `Instant last`, and inside `onEvent` compare the new event's `getEndTime()` with the previous event.
4. **Start vs. end:** create two events with different durations such that the event starting earlier finishes later. Predict the ordering rule if they are in the same batch.
5. **Unordered:** run the same JFR file with `true` and `false`. Why might `false` still appear chronologically ordered?
6. **Offline:** modify `OrderedFileEventsDemo` to produce 30 `Pulse` events; verify the count and non-decreasing end time within each batch.
7. **Callback reuse:** try storing `RecordedEvent` directly in a list and reading it after the callback; look up in the Javadoc why `setReuse(false)` or snapshotting fields is needed.
8. **History retention:** explain why `setMaxAge(Duration.ofMinutes(5))` does not mean `setOrdered(true)`.
9. **Throughput:** propose a benchmark measuring sorting cost using the same file with many events, run multiple times and compared properly.
10. **Global order:** for late events arriving across two batches, propose a buffer/window/watermark or offline sort.
11. **Sequence:** add `requestId` and `sequence` to a custom event; distinguish logical order by sequence from completion order by end time.
12. **Production:** propose a dashboard showing event rate, callback lag, batch count, dropped/unprocessed events, disk pressure, and queue length.
13. **Race conditions:** if multiple threads emit events concurrently, why cannot one thread's loop order serve as proof of global order?
14. **Security:** when dumping `.jfr` files to test ordering, what access permissions and retention limits are needed?

**Answer hints:** (1) sorting is within a batch only; a later batch may contain older timestamps; (2) `setOrdered(false)` suits order-independent counting; (3) compare `getEndTime()` within batch, reset on `onFlush`; (4) sorts by end time, not start time; (5) disabling sorting does not scramble events; (6) fixed files reduce test variability; (7) reuse can make an old reference reflect a different event; (8) retention differs from ordering; (9) controlled benchmarks, avoid inferring from one run; (10) dedicated late-event policy needed; (11) logical sequence differs from wall clock; (12–14) monitoring, permissions, and lifecycle are managed separately.

## 13. Official Documentation

- **Oracle Java SE 17 Javadoc — `jdk.jfr.consumer.EventStream`:** ordering **within a batch by end time**, cross-batch limits, `setOrdered(boolean)`, `onFlush`, `setReuse`: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html
- **Oracle Java SE 17 Javadoc — `jdk.jfr.consumer.RecordingStream`:** `RecordingStream` implements `EventStream` and exposes `setOrdered`, `startAsync`, `onEvent`, `setMaxAge`/`setMaxSize`: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html
- **Oracle Java SE 25 Javadoc — `EventStream`:** confirms APIs and ordering/batch semantics remain applicable in modern JDKs: https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html
- **OpenJDK JEP 349 — JFR Event Streaming:** event stream API introduced in Java 14: https://openjdk.org/jeps/349
- **Oracle Java SE 17 Javadoc — `RecordedEvent`:** `getStartTime()`, `getEndTime()`, accessing fields: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html
- **Oracle Java SE 17 Javadoc — `Recording`:** creating, starting, stopping, and dumping `.jfr` recordings as test fixtures: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Recording.html

**Remember:** `setOrdered(true)` guarantees sorting **by end time only within each batch**; `setOrdered(false)` skips sorting work when order does not matter. **Do not treat either mode as guaranteeing global order, causal order, or completeness of all events.** Use `onFlush` to distinguish batches, choose separate downstream mechanisms when a global timeline is needed, and measure before optimizing performance.