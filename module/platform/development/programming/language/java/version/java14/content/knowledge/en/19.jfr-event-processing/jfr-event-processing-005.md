# Reusing JFR Event Objects via `setReuse`: Performance and Data Safety

## 1. Objective and Nature of the Problem

Java Flight Recorder (**JFR**) records JVM activity as events with specific types and data fields. When reading events with `jdk.jfr.consumer.EventStream` or `RecordingStream`, application code can register callbacks with `onEvent(...)`. Each time the callback is invoked, it receives a `RecordedEvent` object describing the event being consumed.

When event rates are high, allocating too many Java objects for the consumer can add allocation and garbage collection pressure. To tune that cost, the API provides:

```java
stream.setReuse(true);
stream.setReuse(false);
```

These are **two mutually exclusive options** for the same stream, not two calls to invoke back-to-back. `setReuse(boolean)` specifies **whether the consumer is allowed to reuse the `RecordedEvent` object across callbacks**.

Two design goals often conflict:

- **Reduce allocations:** allow reusing the wrapper object when processing many events, suited to callbacks that process immediately and do not retain references.
- **Retain events after the callback:** require a distinct object per event if the application needs to keep `RecordedEvent` references to read later.

**Most important rule:** if `setReuse(true)`, **do not retain a reference to `RecordedEvent` after the callback finishes**. If you need to pass data to another thread or store it long-term, extract the needed fields into separate data **inside the callback**.

This lesson uses current Java 17+ JFR Event Streaming without preview features or legacy mechanisms. Event streaming was introduced in Java 14 (JEP 349); `EventStream.setReuse` and `RecordingStream.setReuse` remain standard APIs on modern JDKs.

## 2. Distinguishing `jdk.jfr.Event` from `RecordedEvent`

Two objects have similar names but sit on **opposite sides** of JFR:

| Concept | Role | How it is used |
| --- | --- | --- |
| `jdk.jfr.Event` | Object used by the application to **emit an event** | Create instance, populate fields, call `begin()`/`end()`/`commit()` |
| `jdk.jfr.consumer.RecordedEvent` | Object used by the consumer to **read a recorded event** | Received from `onEvent(...)`, call `getString(...)`, `getInt(...)`, `getDuration()`, etc. |
| `EventStream` | API for registering callbacks and consuming events from a stream/file/repository | `onEvent(...)`, `setReuse(...)`, `start()`/`startAsync()` |
| `RecordingStream` | Stream that both manages a JFR recording and provides the consumer API directly | `enable(...)`, `onEvent(...)`, `setReuse(...)`, `startAsync()` |

`setReuse` affects the **`RecordedEvent` object passed to the consumer's callback**. It does **not** mean JFR will automatically reuse `jdk.jfr.Event` instances created by your program, does not replace `Event.commit()`, and does not guarantee fewer JFR records are written.

Example declaring a custom event:

```java
import jdk.jfr.Event;
import jdk.jfr.Name;

@Name("demo.Measurement")
class Measurement extends Event {
    String sensor;
    int reading;
}
```

This is a class declaration; not a program with `main`. On the producer side, code can instantiate `new Measurement()`, assign `sensor` and `reading`, and call `commit()`. On the consumer side, code receives a **`RecordedEvent` with a different role** and reads those fields.

Do not infer allocation cost on the producer side solely from enabling `setReuse(true)` on the consumer side.

## 3. What Does `setReuse(true)` Do?

The Java SE documentation for `EventStream` states that, by default, **the same `RecordedEvent` object may be used to represent two or more different events**, even when delivered to multiple callbacks. `setReuse(true)` allows this mechanism to operate.

```java
// Snippet inside a method, with stream as an EventStream/RecordingStream.
stream.setReuse(true);

stream.onEvent("demo.Measurement", event -> {
    String sensor = event.getString("sensor");
    int reading = event.getInt("reading");
    System.out.println(sensor + "=" + reading);
});
```

The snippet above is a **callback pattern**, requiring a configured stream and an event source; it is not a complete program. Inside the callback:

1. `event` describes the **current event**.
2. Calling getters and using the values **while the callback is still executing** matches the contract of reuse mode.
3. After the callback returns, the stream **is permitted** to reuse the same `event` object to represent a different event.

**Note on the word "may":** `setReuse(true)` **permits reuse**; it does not promise that every event uses the exact same object or that `System.identityHashCode(event)` is always identical. The exact strategy depends on the implementation, event type, and how the stream dispatches data.

Therefore, do not build a test like "every callback receives the same reference via `==`" to prove reuse works. Not seeing reuse in a small dataset **does not** prove the mode is ineffective.

### Why is retaining references dangerous?

Suppose code stores the event object in a list:

```java
List<RecordedEvent> captured = new ArrayList<>();

stream.setReuse(true);
stream.onEvent("demo.Measurement", captured::add);
```

This is an **anti-pattern** when the programmer intends to read `captured` back after the callback finishes. An object in the list may be reused by the stream to represent another event. The list may appear to have added many elements, yet the elements may share the same reference or no longer hold the contents they had when added.

Do not rely on the current program "occasionally still showing the right data": when `reuse=true`, using a `RecordedEvent` **after the callback** is outside the safety contract.

## 4. What Does `setReuse(false)` Do?

When calling:

```java
stream.setReuse(false);
```

The API requests **a new `RecordedEvent` object for each event**. This is the right choice when the application wants to retain `RecordedEvent` after the callback ends for later reading.

Example:

```java
List<RecordedEvent> retained = new ArrayList<>();

stream.setReuse(false);
stream.onEvent("demo.Measurement", retained::add);
```

After the stream finishes processing, the `RecordedEvent` instances added to the list can be used after the callback under the non-reuse mode contract.

However, **convenience has a cost**: creating more objects increases allocation and memory pressure on the consumer thread at high event volumes. Even with `reuse=false`, storing **all** events indefinitely in a list is poor design for a continuously running service.

If you only need a few fields, a small **snapshot** is still usually better design than retaining the entire event object.

| Criterion | `setReuse(true)` | `setReuse(false)` |
| --- | --- | --- |
| May `RecordedEvent` be reused across events? | Yes | No, a new object for each event |
| Safe to retain `RecordedEvent` reference after callback? | **Should not / must not rely on stability** | Can be retained |
| Best suited for | Immediate processing in callback, reading fields and aggregating | Needing to retain `RecordedEvent` for later processing |
| Cost impact | May reduce object allocations on the consumer side | May increase allocations and heap retention |
| Guarantees fewer JFR events emitted? | No | No |
| Guarantees thread safety for application collections? | No | No |
| Changes `onEvent`, `start`, `onFlush`, or event ordering? | Not the purpose of this flag | Not the purpose of this flag |

**Default to remember:** Per the Java SE API, reuse **is permitted by default**. Therefore, if an application needs to retain `RecordedEvent` for use after the callback, explicitly set `setReuse(false)` rather than assuming every callback invocation already receives a fresh object.

## 5. Preferred Approach: Extract Data into Your Own Snapshot

To process data elsewhere while still benefiting from `setReuse(true)`, extract the needed values inside the callback and store an **application-owned** object.

For example, if the only data of interest is `sensor` and `reading`:

```java
record Snapshot(String sensor, int reading) {}

List<Snapshot> snapshots = new ArrayList<>();

stream.setReuse(true);
stream.onEvent("demo.Measurement", event -> {
    snapshots.add(new Snapshot(
            event.getString("sensor"),
            event.getInt("reading")
    ));
});
```

This is an **illustrative snippet in a stream context**, and `Snapshot` must be declared in an appropriate scope. Here:

- `RecordedEvent event` is accessed **only while the callback is running**.
- `event.getString("sensor")` and `event.getInt("reading")` are read immediately; values are placed into an independent `Snapshot`.
- `Snapshot` is a record containing an immutable `String` and an `int`, so it can safely be retained after the callback.
- The list stores **independent snapshots**, not `RecordedEvent` objects subject to reuse.

**Not every snapshot is automatically deeply immutable.** If you extract a mutable component or complex object, copy it appropriately for that structure. For complex JFR fields such as stack/thread info, extract the needed attributes into your own data and consider sensitive data, rather than assuming keeping a reference to a nested object is always safe.

### Offloading processing to another thread

With an executor, the following code risks bugs:

```java
// Intentionally unsafe if reuse=true.
stream.onEvent("demo.Measurement", event ->
        executor.execute(() -> process(event)));
```

The callback may finish **before** the task in the executor runs. By then, the `event` object may already have been reused.

The right way for deferred processing:

```java
stream.onEvent("demo.Measurement", event -> {
    Snapshot snapshot = new Snapshot(
            event.getString("sensor"),
            event.getInt("reading"));
    executor.execute(() -> process(snapshot));
});
```

Both snippets above are **integration patterns**, requiring `executor`, `process(...)`, and `Snapshot` to be defined. Extracting data before submitting the task avoids depending on `RecordedEvent`'s lifecycle, though it does not automatically solve backpressure, unbounded queues, task failures, or executor shutdown. For high-load systems, add bounded queues and an overload policy.

## 6. Complete Java 17+ Program: Same Recording, Two Modes

This example uses **one `.jfr` file with three custom events** to read the same dataset twice, helping verify the two different contracts without depending on whether the JVM happens to emit GC, socket, or allocation events during a brief measurement window.

In the first pass, `setReuse(true)` is set and the callback copies fields into `Snapshot`. In the second pass, `setReuse(false)` is set and the callback retains `RecordedEvent` to read **after `EventStream.start()` has finished**.

**File `Main.java`:**

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.EventStream;
import jdk.jfr.consumer.RecordedEvent;

public class Main {
    @Name("demo.Measurement")
    static class Measurement extends Event {
        String sensor;
        int reading;
    }

    record Snapshot(String sensor, int reading) {}

    static void produce(Path output) throws Exception {
        try (Recording recording = new Recording()) {
            recording.enable(Measurement.class).withThreshold(Duration.ZERO);
            recording.start();
            for (int i = 1; i <= 3; i++) {
                Measurement event = new Measurement();
                event.sensor = "s-" + i;
                event.reading = i * 10;
                event.commit();
            }
            recording.stop();
            recording.dump(output);
        }
    }

    public static void main(String[] args) throws Exception {
        Path output = Files.createTempFile("jfr-reuse-", ".jfr");
        try {
            produce(output);

            List<Snapshot> snapshots = new ArrayList<>();
            try (EventStream stream = EventStream.openFile(output)) {
                stream.setReuse(true);
                stream.onEvent("demo.Measurement", event -> {
                    snapshots.add(new Snapshot(
                            event.getString("sensor"),
                            event.getInt("reading")));
                });
                stream.start();
            }
            System.out.println("REUSE_TRUE=" + snapshots);

            List<RecordedEvent> retained = new ArrayList<>();
            try (EventStream stream = EventStream.openFile(output)) {
                stream.setReuse(false);
                stream.onEvent("demo.Measurement", retained::add);
                stream.start();
            }
            List<String> values = retained.stream()
                    .map(event -> event.getString("sensor")
                            + ":" + event.getInt("reading"))
                    .toList();
            System.out.println("REUSE_FALSE=" + values);
            System.out.println("COUNT=" + retained.size());
        } finally {
            Files.deleteIfExists(output);
        }
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac --release 17 -encoding UTF-8 Main.java
java Main
```

**Verified stdout:**

```text
REUSE_TRUE=[Snapshot[sensor=s-1, reading=10], Snapshot[sensor=s-2, reading=20], Snapshot[sensor=s-3, reading=30]]
REUSE_FALSE=[s-1:10, s-2:20, s-3:30]
COUNT=3
```

### Step-by-step explanation

1. `produce(...)` enables the custom event `demo.Measurement`, emits three distinct values (`s-1`/`10`, `s-2`/`20`, `s-3`/`30`), stops the recording, and writes the file.
2. `EventStream.openFile(output)` opens a stream reading from the recording file; `start()` **runs synchronously** and does not return until the stream finishes reading the file.
3. With `reuse=true`, the callback reads `sensor` and `reading` while the callback is still valid, creating a `Snapshot`. The snapshot list is safely used afterward.
4. With `reuse=false`, each event is represented by a fresh `RecordedEvent`, so the `retained` list can hold events to read back after callbacks complete.
5. Both passes observe the **same business data**; `setReuse` changes the consumer-side object lifecycle contract, not the logical content of the three events.
6. The `finally` block deletes the temporary file. This is a bounded example suited for testing. In real systems, choose storage locations and retention/deletion policies according to operational requirements.

**Do not compare `RecordedEvent` instances with `==` in the `reuse=true` pass.** The proper check here is that business results are snapshotted or stored per contract. Permitting reuse does not force the JVM to reuse the object in every situation.

## 7. Applying This in a Live `RecordingStream`

Besides `EventStream.openFile(...)`, `RecordingStream` also supports `setReuse(boolean)`. For a stream recording and reading JVM events in real time, the lifecycle principles are completely identical.

Integration skeleton:

```java
// Snippet inside a lifecycle-managed component.
try (jdk.jfr.consumer.RecordingStream stream =
        new jdk.jfr.consumer.RecordingStream()) {
    stream.enable("jdk.GarbageCollection");
    stream.setReuse(true);

    stream.onEvent("jdk.GarbageCollection", event -> {
        String type = event.getEventType().getName();
        long durationMillis = event.getDuration().toMillis();
        System.out.println(type + ": " + durationMillis + " ms");
    });

    stream.startAsync();

    // The application must keep the stream alive during the measurement phase.
    // The shutdown/close path must belong to the application's lifecycle.
}
```

**This is only a skeleton showing where to configure it**, not a complete long-running collection application: if the `try` block exits immediately after `startAsync()`, the stream will close too early and may miss events. Structure the stream's lifetime around the service, a shutdown signal, or the work being measured.

In this example, the callback only reads information and prints **while the callback is running**, so it is compatible with reuse. When passing data to another thread, pass `String`, numbers, timestamps, or an application-owned snapshot, **never pass `RecordedEvent` directly** when reuse is enabled.

Do not treat `setReuse` as a way to ensure callbacks have run. `setReuse` governs reuse of **event objects**; `startAsync()`, `awaitTermination(...)`, callback signaling, and `close()` are separate **lifecycle and synchronization** concerns.

## 8. Relationship with `onFlush`, `setOrdered`, and Event Filtering

### `onFlush` does not extend `RecordedEvent` lifetime

A JFR consumer may deliver events in batches; `onFlush(Runnable)` signals when a flush finishes and is useful for aggregating or pushing data outward.

If `reuse=true`, do not store a `List<RecordedEvent>` and wait until `onFlush` to read them. **The callbacks have already ended**, and the stream may already have reused those objects. Instead, extract fields, increment counters, or build snapshots **right inside `onEvent`**, and have `onFlush` process **the application-owned aggregated results**.

```java
// Illustrative skeleton: application-owned counters/buffers with appropriate synchronization.
stream.setReuse(true);
stream.onEvent("demo.Measurement", event -> {
    snapshots.add(new Snapshot(
            event.getString("sensor"),
            event.getInt("reading")));
});
stream.onFlush(() -> flushSnapshots(snapshots));
```

This pattern requires defining `snapshots`, `Snapshot`, and `flushSnapshots`, and **must** account for thread safety, clearing the list after flushing, error handling, and backpressure in real applications. The essence is that data inside `snapshots` **does not depend on `RecordedEvent` references**.

### `setOrdered` is a separate choice

`setOrdered(boolean)` adjusts the policy for event delivery ordering to callbacks; it does **not** control whether objects are reused. If you need chronological sorting or windowed aggregation, pick the ordering setting and verify it suits your goal. Do not assume `setReuse(false)` makes events always arrive in timestamp order or `setReuse(true)` runs callbacks in parallel.

### Filtering by event type often beats handling every event

When you only need one event type, prefer:

```java
stream.onEvent("demo.Measurement", event -> {
    // handle a selected type
});
```

over registering `onEvent(event -> ...)` for all types and filtering manually in the callback, when name-based registration fits your needs. This lets the implementation skip irrelevant events and reduce consumer work. Actual performance still depends on recording, decoding, and stream settings.

## 9. Costs and Trade-offs: When to Choose True vs. False?

**Choose `setReuse(true)` when:**

- The callback only reads a few fields, computes metrics, or updates counters and returns.
- Data to retain is copied immediately into small, immutable, independent snapshots.
- Event volume is high and you want to reduce allocations on the consumer side.
- You have verified that neither normal paths nor error-handling callbacks accidentally retain `RecordedEvent`.

**Choose `setReuse(false)` when:**

- Downstream components genuinely need to keep `RecordedEvent` after the callback, such as a later analysis step reading many fields.
- Writing custom snapshots is impractical and you deliberately accept the allocation/retention cost.
- You can bound the number of stored events, retention duration, and release strategy.

**Do not decide on intuition alone.** Benchmark under a representative workload and track allocation rate, GC, consumer CPU usage, callback throughput, processed event count, and retained memory. `setReuse(true)` can reduce wrapper allocation cost, but it does not eliminate JFR parsing, I/O, callback logic, computations, or application-created snapshots.

An application that must snapshot many fields may still allocate noticeably even with `setReuse(true)`. At very high event rates, limiting event types, sampling/thresholds, and batch processing can matter more than the reuse flag itself.

## 10. Misconceptions That Easily Lead to Bugs

| Misconception | Reality | How to handle it |
| --- | --- | --- |
| "`setReuse(true)` caches recorded events" | It allows reusing the **consumer's `RecordedEvent` object** | Do not confuse with JFR retaining/recording data |
| "All callbacks receive the same object when reuse=true" | The API only says it **may** reuse; identity is not fixed | Do not assert `==` |
| "`setReuse(false)` makes JFR record fewer events" | It affects reader-side objects, not recording filtering | Use `enable`/`disable` and event settings |
| "You can put events into a queue and read them later when reuse=true" | Event objects may be reused after the callback | Extract data inside the callback or choose false |
| "Keeping `List<RecordedEvent>` is safe in all modes" | Only valid under the non-reuse contract; still risks unbounded memory growth | `setReuse(false)` or snapshot + retention policy |
| "Using `setReuse(false)` deep-copies all nested objects" | The API guarantees distinct event objects; not a deep-copy strategy for arbitrary application data | Extract/copy the specific fields needed |
| "`onFlush` protects stored `RecordedEvent`s" | Flushing does not alter the callback object lifecycle contract | Store snapshots or aggregated metrics |
| "Once `startAsync()` returns, all events are processed" | It only starts asynchronous processing | Wait on signals and manage lifecycle properly |
| "`setReuse(true)` makes callbacks thread-safe" | It does not synchronize collections, variables, or executors | Use appropriate synchronization mechanisms |
| "Fewer new objects is always faster" | Cost depends on workflow, decoding, callbacks, snapshots, and GC | Measure with a representative workload |

**Be especially careful** when two callbacks are registered on the same stream: the same `RecordedEvent` object may be passed multiple times, even across callbacks. Never use **object identity** as a unique key for business events.

## 11. Testing and Verification Approach

Do not test `setReuse` by counting occurrences of an object identity, because reuse **is permitted but not guaranteed to happen in any given run**.

Instead, write tests for your **application's required contract**:

1. Emit a set of custom events with distinct identifying fields (`sensor`, `reading`).
2. With `reuse=true`, read inside the callback and store snapshots; after the stream finishes, assert the snapshots contain the exact values.
3. With `reuse=false`, retain `RecordedEvent` for post-callback processing and verify the read values match the emitted events.
4. When offloading to an executor, verify only **snapshots** are submitted when reuse is enabled.
5. Test longer runs, higher event counts, and controlled stream termination to catch invalid reference retention or unbounded queues.
6. Test consumer errors, stream interruption, shutdown paths, and retention policies; do not test only a single happy path.

### Why does the example use `EventStream.openFile`?

Reading a finite JFR file lets `start()` run deterministically to the end of the file, keeping the test focused on **`RecordedEvent` reuse** instead of guessing when real-time events will flush. In a real service using `RecordingStream.startAsync()`, you still need separate lifecycle management, callback synchronization, or shutdown configuration.

The example in this lesson was compiled with `javac --release 17` and executed on a JVM with JFR; the results confirm both modes read the exact **three events**. This is **not a speed benchmark** and does not promise identical memory savings across all workloads.

## 12. Checklist Before Deploying `setReuse` in an Application

- **Does the consumer retain `RecordedEvent` after the callback?** If yes, choose `false` or switch to snapshots.
- **Is the event reference passed to another thread/task?** If yes and `reuse=true`, extract data before the callback ends.
- **Are there multiple callbacks on the same stream?** Do not use object identity to identify events.
- **Is heap-retained data bounded?** `reuse=false` does not solve memory growth caused by keeping too many events in the application.
- **Are error reporting and close timing verified?** Reuse is distinct from stream lifecycle.
- **Have you compared actual performance?** Decide using measurements, not an assumption that "true is always faster."

**Key takeaway:** `setReuse(true)` permits the JFR consumer to reuse `RecordedEvent` objects and is generally suited to **immediate in-callback processing**. To store or hand off data for later use, **snapshot the needed fields inside the callback**. `setReuse(false)` provides a fresh event object per event when you truly need to retain `RecordedEvent`, at the potential cost of extra memory pressure. It is an **object lifecycle contract**, not an event-emission, filtering, or asynchronous synchronization mechanism.

### Official References

- [Java SE 21 — EventStream, `setReuse` section and default behavior description](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html).
- [Java SE 21 — RecordingStream](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html).
- [Java SE 21 — RecordedEvent](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html).
- [JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349).