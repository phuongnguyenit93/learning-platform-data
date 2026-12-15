# Tracking Custom Events Using the Same Streaming Mechanism in Java JFR

## 1. Goal: Custom Events Flow Through the Same JFR Stream as JDK Events

**Java Flight Recorder (JFR)** provides JVM/JDK events such as `jdk.CPULoad`, `jdk.GarbageCollection`, and `jdk.ThreadSleep`, and also allows applications to **define new event types**. A custom event does not require a "separate streaming system": once **enabled in a recording** and **committed**, it can be consumed through the exact same `jdk.jfr.consumer.EventStream` API, using the same `onEvent(...)` callback registration as JDK events.

Conceptual example:

~~~java
// Event named "app.BatchFinished" recorded by application code.
stream.onEvent("app.BatchFinished", event -> {
    System.out.println(event.getInt("itemCount"));
});
~~~

The callback receives a `RecordedEvent`, not the original custom event object. Values are read using methods such as `getString("stage")`, `getInt("itemCount")`, or `getDuration()` depending on the schema.

Clearly distinguish **three roles**:

1. **Producer:** application code creates an `Event`, populates fields, and calls `commit()`.
2. **Recording/configuration:** JFR determines whether the event type is collected, its threshold, whether stack traces are captured, and how long data is retained.
3. **Consumer:** `RecordingStream` or `EventStream` receives recorded/flushed events and delivers them to callbacks via `onEvent`.

To receive events, **all three** parts must align. Simply extending `Event` without enabling it in a recording, or having a recording without calling `commit()`, will produce no events for the stream to consume.

`EventStream` and `RecordingStream` were introduced in **Java 14** (JEP 349). They remain supported in modern Java. Examples in this lesson target **Java 17+**, without preview APIs or deprecated JFR configuration styles.

## 2. Defining a Proper Custom Event

Suppose an application processes data batches and wants to record an event upon finishing each batch:

~~~java
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.StackTrace;

@Name("app.BatchFinished")
@Label("Batch Finished")
@Category({"Application", "Processing"})
@StackTrace(false)
class BatchFinished extends Event {
    @Label("Stage")
    String stage;

    @Label("Item Count")
    int itemCount;
}
~~~

This is an **event declaration fragment**, excluding `main`. The complete program in section 6 uses a nested class for easy compilation.

Explanation:

- **`extends jdk.jfr.Event`:** defines an event type that JFR can record.
- **`@Name("app.BatchFinished")`:** sets a *stable identifying name for the event type*. The same name is passed to `onEvent("app.BatchFinished", ...)`.
- **`@Label` and `@Category`:** provide human-readable metadata for JFR/JMC tools; they do not automatically record or enable the event.
- **Instance fields:** form the event payload. `String stage` and `int itemCount` are both JFR-supported types.
- **`@StackTrace(false)`:** disables stack trace capture by default for this event; useful when call paths are unneeded and you want lower data volume/overhead.
- **No special constructor required:** you can call `new BatchFinished()`, set fields, and call `commit()`.

Event names should be namespaced by application domain, such as `com.example.inventory.BatchFinished`, to avoid accidentally colliding with built-in `jdk.*` names or custom events from other libraries. A single recording can hold multiple event types from multiple class loaders.

### JFR-supported field types

Per the `jdk.jfr.Event` API, common event fields are primitive types: `boolean`, `char`, `byte`, `short`, `int`, `long`, `float`, `double`, and reference types `String`, `Thread`, `Class`.

You **cannot** automatically record arbitrary objects by declaring:

~~~java
class InvalidPayload extends Event {
    java.util.List<String> items; // Not a valid event field.
    int[] values;                 // Arrays are not recorded as event fields.
}
~~~

This is an **anti-pattern example for payload design**: fields of unsupported types are ignored by JFR from the schema. Do not treat compiling cleanly as proof that those fields will appear in `RecordedEvent`.

Other rules:

- `static` fields do not become event fields.
- `transient` fields are not recorded as event fields.
- Avoid large object graphs or personal data; JFR events should carry **small, clearly contracted measurement values**.
- The event type schema is derived from the class/metadata; changing field structure or names in real applications requires checking the impact on consumers accessing fields by name.

## 3. Emitting Events: Instantiate, Populate, Commit

To record an instant custom event:

~~~java
BatchFinished event = new BatchFinished();
event.stage = "aggregate";
event.itemCount = 42;
event.commit();
~~~

`commit()` writes the field values, timestamp, and duration of the event into Flight Recorder **if the recording configuration permits recording**. Callbacks do not necessarily run the exact instant `commit()` returns: `EventStream` delivers events in batches upon flush.

If assembling the payload consumes CPU or allocates strings, check beforehand:

~~~java
BatchFinished event = new BatchFinished();

if (event.isEnabled()) {
    // Only build payload if at least one recording enables the event.
    event.stage = "aggregate";
    event.itemCount = expensiveCount();
    if (event.shouldCommit()) {
        event.commit();
    }
}
~~~

This is an **integration snippet**; `expensiveCount()` must exist as a real method in your application.

Distinguish:

| API | Meaning |
| --- | --- |
| `event.isEnabled()` | Is at least one active recording running and enabling this event type? |
| `event.shouldCommit()` | Does the current event qualify for recording given enabled state and threshold? |
| `event.commit()` | Records the event when eligible; makes no direct synchronous callback to `onEvent` |
| `event.begin()` | Marks the start of a duration event |
| `event.end()` | Marks the end of a duration event |

For **instant events**, code typically assigns fields and calls `commit()`. For **duration events**, call `begin()` before the measured operation, `end()` afterward, and then `shouldCommit()`/`commit()` so thresholds apply meaningfully.

Do not construct strings containing request bodies or SQL with private parameters before calling `isEnabled()` and expect JFR to eliminate that work or encrypt them automatically.

## 4. Enabling Events and Registering Callbacks: Two Separate Actions

In `RecordingStream`, you can configure:

~~~java
try (var stream = new jdk.jfr.consumer.RecordingStream()) {
    stream.enable(BatchFinished.class)
          .withoutThreshold()
          .withoutStackTrace();

    stream.onEvent("app.BatchFinished", event -> {
        System.out.println(
            event.getString("stage") + ":" +
            event.getInt("itemCount")
        );
    });

    stream.startAsync();
    // Code here must emit events and manage stream lifetime.
}
~~~

This is a **code fragment**; exiting `try-with-resources` immediately after `startAsync()` closes the stream early and may **miss events before delivery**. The complete program in section 6 uses `CountDownLatch` for bounded waiting on callbacks.

**`stream.enable(BatchFinished.class)`** configures JFR to collect the event type. **`stream.onEvent("app.BatchFinished", ...)`** registers the consumer by event type name. Calling `onEvent` alone does not ensure the event is enabled; calling `enable` alone does not register any consumer callback.

### Enabling by `Class` vs. by `String`

~~~java
stream.enable(BatchFinished.class);
stream.enable("app.BatchFinished");
~~~

Both work. For custom event classes in your own codebase, **`enable(Class)` is clearer** and avoids surprises when different class loaders load events sharing the same name. The `RecordingStream.enable(String)` documentation notes that if multiple event classes share a name, enabling by name can enable **all** types with that name.

Conversely, `onEvent("app.BatchFinished", callback)` registers the consumer **by event name**; if name collisions exist, the application must distinguish the right event type by design and metadata rather than assuming identical names share identical schemas.

### Configuring thresholds and stack traces

~~~java
stream.enable(BatchFinished.class)
      .withoutThreshold()
      .withoutStackTrace();
~~~

- `withoutThreshold()` disables duration threshold filtering, allowing the example to record instant events.
- `withoutStackTrace()` skips capturing stack traces for this event type in that recording.
- When measuring durations, you can use `withThreshold(Duration.ofMillis(10))` to record only events meeting the threshold. **Ensure the event has called `end()` before `shouldCommit()`** so duration is evaluated accurately.
- Enable only useful event types and fields; avoid streaming or logging everything indiscriminately.

**Remember:** metadata annotations, recording event settings, and consumer callbacks operate at **different layers**.

## 5. Same `onEvent` Mechanism for Built-in and Custom Events

JFR built-in event:

~~~java
stream.onEvent("jdk.CPULoad", event -> {
    System.out.println(event.getFloat("jvmUser"));
});
~~~

Custom event:

~~~java
stream.onEvent("app.BatchFinished", event -> {
    System.out.println(event.getInt("itemCount"));
});
~~~

Both callbacks receive the same **`jdk.jfr.consumer.RecordedEvent`** type. Differences lie in **event name and field schema**:

- `jdk.CPULoad` is defined by the JDK; fields follow the event metadata of the running JDK.
- `app.BatchFinished` is defined by the application; the consumer uses field names declared by the event class.
- Both flow through the same pipeline: JFR recording → flush → dispatch → `onEvent`.
- You can register **multiple callbacks** on one stream. When interested in specific types, use `onEvent(String, Consumer)` rather than receiving every event and filtering manually.
- `onEvent(Consumer)` receives all dispatched events; useful for general-purpose tools, yet more expensive when only one event type is needed.

**You cannot fetch fields by arbitrary names.** `event.getInt("itemCount")` is valid only if the schema includes `itemCount` with a compatible type. Wrong names or types throw `IllegalArgumentException`. Use `RecordedEvent.getEventType()` and `ValueDescriptor` when building dynamic consumers needing introspection.

## 6. Complete Java 17+ Program: Live Streaming Then Replaying the Same File

This example has been **compiled and run on OpenJDK 24**. It uses:

1. A custom event `BatchProcessed extends Event` with two fields: `stage` and `items`.
2. `RecordingStream` to **both enable recording and receive custom events live**.
3. `CountDownLatch` to await three callbacks before closing the stream and dumping.
4. `EventStream.openFile(path)` to **replay the very same recording file using the identical `onEvent(name, callback)` mechanism**.
5. Thread-safe counters so correctness does not depend on event order or flush timing.
6. A temporary file and `finally` block to clean up demo artifacts without touching real user files.

Create file **`CustomJfrStreamingDemo.java`**:

~~~java
import java.nio.file.*;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import jdk.jfr.*;
import jdk.jfr.consumer.*;

public class CustomJfrStreamingDemo {

    @Name("demo.BatchProcessed")
    @Label("Batch Processed")
    @Category({"Demo", "Operations"})
    @StackTrace(false)
    static class BatchProcessed extends Event {
        @Label("Stage") String stage;
        @Label("Items") int items;
    }

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("jfr-custom-", ".jfr");
        try {
            AtomicInteger liveCount = new AtomicInteger();
            AtomicInteger liveTotal = new AtomicInteger();
            CountDownLatch received = new CountDownLatch(3);

            // RecordingStream creates a recording and processes events in the same JVM.
            try (RecordingStream stream = new RecordingStream()) {
                stream.setMaxAge(Duration.ofMinutes(2));
                stream.setMaxSize(32L * 1024 * 1024);
                stream.enable(BatchProcessed.class)
                      .withoutThreshold()
                      .withoutStackTrace();

                stream.onEvent("demo.BatchProcessed", event -> {
                    liveCount.incrementAndGet();
                    liveTotal.addAndGet(event.getInt("items"));
                    received.countDown();
                });

                stream.startAsync();

                for (int count : new int[] {2, 3, 5}) {
                    BatchProcessed event = new BatchProcessed();
                    if (event.isEnabled()) {
                        event.stage = "aggregate";
                        event.items = count;
                        if (event.shouldCommit()) {
                            event.commit();
                        }
                    }
                }

                if (!received.await(15, TimeUnit.SECONDS)) {
                    throw new AssertionError(
                        "Live event callback timeout"
                    );
                }

                // Dump while the stream is still running, before close().
                stream.dump(file);
            }

            AtomicInteger replayCount = new AtomicInteger();
            AtomicInteger replayTotal = new AtomicInteger();

            // EventStream receives the same type/name, but from the .jfr file.
            try (EventStream replay = EventStream.openFile(file)) {
                replay.onEvent("demo.BatchProcessed", event -> {
                    replayCount.incrementAndGet();
                    replayTotal.addAndGet(event.getInt("items"));
                });
                replay.start();
            }

            System.out.println("live-count=" + liveCount.get());
            System.out.println("live-total=" + liveTotal.get());
            System.out.println("replay-count=" + replayCount.get());
            System.out.println("replay-total=" + replayTotal.get());
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Compile and run on JDK 17 or later:

~~~bash
javac -encoding UTF-8 CustomJfrStreamingDemo.java
java CustomJfrStreamingDemo
~~~

**Output verified when running on OpenJDK 24:**

~~~text
live-count=3
live-total=10
replay-count=3
replay-total=10
~~~

### Detailed analysis of the output

- The name `demo.BatchProcessed` is determined by `@Name`; the same string is used for both live callbacks and file replay.
- `stream.enable(BatchProcessed.class)` enables the event type in `RecordingStream`; no separate logging or event-bus system is required to emit/receive custom events.
- Three `BatchProcessed` events carry `items=2,3,5` respectively; the callback sums `2 + 3 + 5 = 10`.
- `stream.startAsync()` lets the producer continue on `main`; the consumer dispatches on a separate thread. `CountDownLatch` ensures the program **does not close the stream before receiving all three callbacks**, within a bounded timeout.
- `AtomicInteger` safely updates counters on the callback thread and reads them on the main thread. For richer processing, add explicit thread-safety and backpressure policies.
- `setMaxAge` and `setMaxSize` limit retained data for the recording stream; these are resource-control settings, **not a guarantee that every dumped file is strictly smaller than the limit**.
- `stream.dump(file)` writes recording data to disk **before closing the stream**. The file may contain other JDK events; the replay callback filters by the custom event name and counts only the three target events.
- `EventStream.openFile(file)` reads the finite stored data; `replay.start()` executes callbacks synchronously until the file finishes.
- `Files.deleteIfExists(file)` deletes the **temporary recording created by the example**; do not blindly copy that cleanup onto JFR files meant to be preserved as incident evidence.

The demo intentionally **avoids printing temporary paths, timestamps, file sizes, or event ordering**, since those vary by environment. The counter sums are what get verified.

**Testing limitations:** on very slow machines, in environments disabling JFR, or where the disk repository is unusable, the demo may fail or time out. That reflects environmental constraints, not a guarantee that every JVM delivers events within 15 seconds.

## 7. Two Streaming Paths and When to Choose Which

| Criterion | `RecordingStream` | `EventStream` |
| --- | --- | --- |
| Role | Creates/controls a recording on the **current JVM** and receives events | Consumes events from an existing file or repository |
| Construction | `new RecordingStream()` or with `Configuration` | `EventStream.openFile(path)`, `openRepository()` |
| Enabling custom events | `enable(MyEvent.class)` / `enable(name)` | No `enable(...)` on interface; events must be collected by another recording |
| Receiving custom events | `onEvent("app.MyEvent", callback)` | `onEvent("app.MyEvent", callback)` |
| Live monitoring | Suitable when the app configures its own recording | `openRepository` fits a repository with an active recording |
| Replaying files | `dump(path)` exports recordings, not the primary replay API | `openFile(path)` replays files, useful for post-mortem diagnostics |
| Lifecycle | `start/startAsync`, `close`, settings/retention; newer APIs also add `stop()` | `start/startAsync`, `close`, callbacks/metadata |

**Version note:** `RecordingStream.stop()` was added in Java 20, so in Java 17-compatible examples we use **`close()`/try-with-resources** instead of calling `stop()`. Do not assume every method in JDK 25 documentation exists in Java 17.

### Consuming events from a repository

If another `Recording` has enabled `app.BatchFinished` in the same JVM and is emitting events, you can open a repository stream:

~~~java
try (EventStream stream = EventStream.openRepository()) {
    stream.onEvent("app.BatchFinished", event -> {
        System.out.println(event.getInt("itemCount"));
    });
    stream.start();
}
~~~

This is an **illustrative code fragment**: this stream may wait indefinitely if there is no event source or if it is never closed. In real applications, manage lifecycle, threads, and timeouts. **`openRepository()` does not enable event types itself**; make sure a recording is already collecting the events.

By default, repository streams begin from the **next flushed events**, rather than reviving history already evicted from the repository. To read an already-occurred interval, the source must still retain the data and you can call `setStartTime` before `start()`. Reading a dumped file is clearer for reproducible post-hoc inspection.

## 8. Tracking Duration Events with the Same Mechanism

Custom events are not limited to representing "a single point in time." They can measure a block of execution:

~~~java
@Name("app.TaskDuration")
@Label("Task Duration")
static class TaskDuration extends Event {
    String taskType;
}
~~~

In executing code:

~~~java
TaskDuration event = new TaskDuration();
if (event.isEnabled()) {
    event.taskType = "catalog-read";
    event.begin();
    try {
        runCatalogRead();
    } finally {
        event.end();
        if (event.shouldCommit()) {
            event.commit();
        }
    }
} else {
    runCatalogRead();
}
~~~

Both blocks above are **integration snippets**, not a standalone program; `runCatalogRead()` is application-defined. `try/finally` ensures duration measurement ends even when the work throws an exception. Recording depends on `isEnabled`/threshold; never use JFR as the sole business system confirming an operation succeeded.

Setting a threshold:

~~~java
stream.enable(TaskDuration.class)
      .withThreshold(Duration.ofMillis(20));
stream.onEvent("app.TaskDuration", event -> {
    System.out.println(event.getDuration());
});
~~~

This is a **configuration snippet**, requiring an appropriate stream and `Duration` import. Events lasting less than 20 ms will not be recorded under this configuration. Thus, if the callback does not run, **no events may have met the threshold** rather than the listener being broken.

**`begin/end` defines measurement bounds:** calling `shouldCommit()` before `end()` can prevent the threshold check from reflecting the full duration. For instant events, use the shorter style from section 6.

## 9. When Callbacks Do Not Run: Verification Checklist

A missing custom event usually traces back to one of these causes:

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| No events at all | No running recording or event type not enabled | Call `event.isEnabled()`; check `stream.enable(MyEvent.class)` before start |
| Event created, yet no callback | `commit()` not called or `shouldCommit() == false` | Inspect emission path and threshold |
| Listener misses event, yet file contains it | `onEvent` uses wrong name (`@Name` mismatch) | Inspect `getEventType().getName()` or `jfr metadata` |
| Error reading a field | Wrong field name or type; field unsupported by JFR | Compare against schema in `RecordedEvent.getEventType()` |
| Exited `try` right after `startAsync()` | Stream closed before flush/dispatch | Await callback signals/timeout before `close` |
| Callbacks arrive late | JFR delivers data in batches after flushes | Distinguish commit time from callback delivery time |
| Fewer events than expected | Threshold, recording limits, disabled event, data loss/timeout | Check `isEnabled`, `shouldCommit`, repository/retention |
| Program hangs at `start()` | Live source does not terminate; `start()` is synchronous | Use async with explicit lifecycle or read a finite file |
| Replay sees only JDK events | File was dumped from a different recording where custom event was disabled | Verify right producer/recording and event name |
| Callback throws exception | Missing error handler or only printed to stderr | Register `onError`, log safely, test separately |
| Data corrupted after callback | `RecordedEvent` may be reused | Extract fields immediately in callback or call `setReuse(false)` |

When debugging, avoid changing event name, threshold, sampling, retention, and stream startup all at once. Enable a minimal custom event, verify `event.isEnabled()` and the callback, and then add detail incrementally.

## 10. Callbacks and Metadata in a JFR Stream

The `EventStream` API offers several hooks:

| Hook | When to use |
| --- | --- |
| `onEvent(String, Consumer<RecordedEvent>)` | When you want only a single event type by name |
| `onEvent(Consumer<RecordedEvent>)` | When you want to observe every event type in the stream |
| `onMetadata(Consumer<MetadataEvent>)` | When you want to learn about newly appearing event types and their metadata |
| `onFlush(Runnable)` | When you want to summarize results after a batch is flushed |
| `onError(Consumer<Throwable>)` | When you want to handle callback/stream errors per application policy |
| `onClose(Runnable)` | When you want notification when the stream closes |

In modern Java versions, you can register `onMetadata` to receive new event type metadata and then dynamically register listeners by event type name. This supports building observability tools for many custom events **without knowing all names upfront**.

**Note:** `onMetadata` was added in JDK 16. If targeting original Java 14 specifically, check your target JDK's API; in this lesson's Java 17+ examples, it is present. Registering listeners from inside a metadata callback is supported by the API documentation, though general-purpose code should guard against schema/name collisions.

### Extracting data immediately inside the callback

Per the documentation, `EventStream` may **reuse the same `RecordedEvent` object** across multiple dispatches. Do not keep that raw object in a list and read its fields later without changing the reuse policy.

Safer approach:

~~~java
stream.onEvent("app.BatchFinished", event -> {
    int count = event.getInt("itemCount");
    String stage = event.getString("stage");
    acceptSummary(stage, count);
});
~~~

This is an **integration snippet** with an application-defined `acceptSummary` method. It extracts values immediately inside the callback. If you truly need to retain `RecordedEvent` past the callback, call `stream.setReuse(false)` **before starting** to receive distinct objects, bearing in mind higher memory allocation.

### Synchronous, asynchronous, and ordering

- `start()` invokes actions on the calling thread and can block indefinitely if the source is an open repository.
- `startAsync()` dispatches on a dedicated thread; shared state needs a concurrency policy.
- Within each batch, events are sorted by end time when ordering is enabled; **ordering across batches is not guaranteed to be strictly increasing by timestamp**. Do not rely on callbacks always arriving in exact producer order for business semantics.
- Slow callbacks delay event consumption and put pressure on observability; keep work short, compute aggregates, or push to a bounded queue for heavy work.
- Calling `close()` does not guarantee all pending callbacks have finished before returning. When completion guarantees are needed, use explicit signals/lifecycle such as `CountDownLatch` in section 6.

## 11. Measuring Overhead and Avoiding Data Leaks in Custom Events

JFR is **in-JVM observability**, not a durable business messaging bus. Pay special attention to:

### 11.1. Cost of emitting and consuming events

Committing a custom event on **every request** along a hot path can introduce CPU, allocation, buffer, I/O, file size, and callback processing overhead. Cost depends on event type, volume, thresholds, stack traces, payload assembly, and recording configuration.

Ways to control overhead:

1. Define an event only when it answers a useful diagnostic question.
2. Check `isEnabled/shouldCommit` before expensive payload calculations.
3. Use duration thresholds or deliberate sampling at high traffic rates.
4. Disable stack traces when unneeded.
5. Limit `maxAge/maxSize`, recording duration, enabled event types, and access to recordings.
6. Benchmark overhead under realistic load: throughput, p95/p99 latency, CPU, GC, and disk I/O.

Never claim JFR is completely free simply because its streaming mechanism is well engineered.

### 11.2. Sensitive data fields

An event can easily be poorly designed:

~~~java
class RiskyRequestEvent extends Event {
    String userEmail;
    String rawAuthorizationHeader;
    String requestBody;
}
~~~

This is an **anti-pattern example** illustrating risk. If a recording is enabled and the event is committed, these `String` fields get written into JFR data. Do not assume a binary `.jfr` file extension makes contents harmless.

Prefer:

~~~java
class SafeRequestEvent extends Event {
    String routeGroup;  // Fixed label without private query parameters.
    int itemCount;      // Summary count.
}
~~~

These fields should receive values vetted against data governance rules. Even group labels/IDs capable of re-identifying users require review.

**Never** put tokens, passwords, cookies, raw URLs with query parameters, SQL with user inputs, request/response bodies, or PII into custom events when you only need performance measurements. JFR files can also carry built-in metadata about classes, methods, threads, files/network, or environment; treat unreviewed recordings as potentially sensitive internal artifacts.

### 11.3. Streaming does not replace logging or queuing systems

JFR may drop or skip events due to configuration, thresholds, or retention. Dispatch may lag due to flushing. Therefore:

- **Do not use custom JFR events as the sole source for business auditing**, financial reconciliation, invoicing, transaction guarantees, or strictly reliable message delivery.
- For diagnostic telemetry with small, bounded-cost event names and payloads, JFR is a fitting choice.
- Where business reliability is required, use storage/queues/audits engineered with explicit guarantees; JFR complements observability.
- Never upload raw JFR files to external organizations by default; review contents and access permissions first.

## 12. Inspecting Schemas and Contents with JDK Tools

Given a `recording.jfr` file you are authorized to inspect:

~~~bash
jfr summary recording.jfr
jfr metadata recording.jfr
jfr print --events demo.BatchProcessed recording.jfr
~~~

- `jfr summary` shows event counts and types inside the file.
- `jfr metadata` reveals exact event names, field names, and field types.
- `jfr print --events demo.BatchProcessed` only **displays** matching events; it does not delete other events from the file.

These are **integration commands**: they require an existing saved file and the JDK's `jfr` tool. Modern JDKs also let you inspect programmatically via `RecordedEvent.getEventType()` and `EventType.getFields()`.

Security note: running `jfr print` writes event data to console, CI logs, or text files; that output is itself a copy requiring proper access control.

### Naming and class loaders

If multiple class loaders load event classes with the same `@Name`, `enable(String)` may enable all of them; an `onEvent(name)` consumer does not guarantee every class sharing that name has the exact same schema.

When building plugin frameworks, consider:

- Giving event names sufficiently unique namespaces.
- Enabling known producers with `enable(Class)`.
- Inspecting metadata before reading fields in generic listeners.
- Versioning custom event schemas as applications and consumers evolve.

Do not hardcode sensitive assumptions based on believing every event name has only one class loader system-wide.

## 13. Common Mistakes and Fixes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Only `new MyEvent()` without `commit()` | Never submits the event to JFR | Call `commit()` when eligible |
| Only `onEvent(...)` without enabling recording/event | No data source is collected | Use `RecordingStream.enable(...)` or configure an external recording |
| `onEvent("wrong.name", ...)` | Listener does not match `@Name` | Match event name against actual metadata/type |
| Using `List<String>` as an event field and reading via `getString` | `List` is not a JFR-supported field type | Use valid primitives/`String`/`Thread`/`Class` or aggregates |
| Expecting `commit()` to invoke callback immediately on same thread | JFR dispatches via flushes/batches | Use proper synchronization and timeouts |
| `startAsync()` then closing stream immediately | Callbacks have no time to receive events | Await callback signals and manage lifecycle |
| Using `RecordingStream.stop()` when targeting Java 17 | `stop()` API was added in Java 20 | Use `close()` and coordinate event receipt properly |
| Not receiving duration events | Threshold unmet or `shouldCommit` called too early | Use `begin/end` and check `shouldCommit` after `end` |
| Reading wrong field name in callback | Schema lacks that name/type | Check metadata and use the right accessor |
| Sharing an `ArrayList` across threads unsynchronized | Prone to data races | Use atomic counters, thread-safe collections, or proper synchronization |
| Retaining `RecordedEvent` past callback with reuse enabled | Object may be reused for subsequent events | Read fields immediately or set `setReuse(false)` |
| Assuming raw JFR files are safe to share | May contain sensitive metadata and payloads | Review, restrict access, limit retention, minimize data at source |

## 14. Pre-Deployment Checklist

1. **What needs measuring?** Does the new event add diagnostic value absent from built-in JFR events?
2. **Are event names stable and distinct?** Does `@Name` use a clear namespace?
3. **Are fields within supported types?** Do not assume arrays, `List`, enums, or arbitrary objects serialize automatically.
4. **Is the event explicitly enabled?** Are `RecordingStream.enable`, `Recording.enable`, or recording configs controlled?
5. **Does the producer call commit?** For duration events, are `begin/end/shouldCommit` in the right order?
6. **Does the consumer register the exact name before starting?** Are fields read with exact names and types?
7. **Live or replay?** `RecordingStream` for the current JVM, `EventStream.openFile` for `.jfr` files, `openRepository` for repositories.
8. **Is async lifecycle finalized?** Timeouts, latches, error callbacks, closing, worker threads, and late-callback handling?
9. **Are delivery expectations realistic?** Events may be dropped, arrive late, and sort per batch—not an exactly-once transaction log.
10. **Is overhead bounded?** Thresholds, event counts, stack traces, buffers, `maxAge/maxSize`, and baseline overhead?
11. **Is data protected?** No PII/tokens in fields; dumped files classified and access-controlled?
12. **Verified both live and via file replay?** Checked event counts, metric sums, schema, and error handling on target JDK?

## 15. Practice Exercises

### Exercise 1 — Minimal custom event

Create `@Name("lab.CacheRefresh") class CacheRefresh extends Event` with `String cacheGroup` and `int entryCount`. Enable the event in `RecordingStream`, register a listener with the exact name, and emit three events. Write the program to aggregate `entryCount` instead of printing every raw payload.

**Hint:** reuse the structure of `CustomJfrStreamingDemo`, replace `BatchProcessed` with `CacheRefresh`, update the name in `onEvent`, and use `AtomicInteger`.

### Exercise 2 — Event name mismatch

Change `onEvent("demo.BatchProcessed", ...)` to `onEvent("demo.WrongName", ...)` while keeping the producer unchanged. Explain why `CountDownLatch.await` times out.

**Answer:** the recording may still capture the custom event, yet the consumer only registered a callback for a different name, so it never receives the three expected events. Restore the exact name or inspect `getEventType().getName()`.

### Exercise 3 — Duration threshold

Create `TaskDuration extends Event` and enable `withThreshold(Duration.ofMillis(20))`. Measure two simulated tasks: one around 5 ms and one around 50 ms. Which callback is likely to fire?

**Answer:** with the threshold applied properly, the short event under 20 ms is filtered out, while the sufficiently long event is recorded. Actual sleep times can vary, so avoid sleeping right on the threshold for strict tests; measure/check thresholds with generous margins.

### Exercise 4 — Live and replay

Run the original code in section 6 and verify:

~~~text
live-count=3
live-total=10
replay-count=3
replay-total=10
~~~

Then change `{2, 3, 5}` to `{1, 4, 6}`. Predict both totals to be `11`, and both counts `3`. Observe that the **same callback schema** can read both sources.

### Exercise 5 — Privacy

A developer adds `String sessionToken` and `String customerEmail` to a custom event because "it makes lookups easier." Propose replacement fields for measuring performance without personal data.

**Suggested answer:** pre-approved fixed route/category names, item counts, durations, status groups, or normalized error codes; avoid raw URLs/queries, tokens/emails, and buckets narrow enough to re-identify individuals.

### Exercise 6 — Clarifying asynchronous lifecycle

Remove `received.await(...)` from the example, call `stream.dump(file)` immediately after emitting events, and then close. Explain why replay output may not reflect all expected data.

**Answer:** dispatch occurs after flushes/batches; closing or dumping too early can prevent events from reaching callbacks or appearing in the file as expected. Tests require explicit synchronization and bounded timeouts.

## 16. Still-Applicable Official Documentation

- [Oracle JDK 25 — Event API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Event.html): defining events, supported field types, `isEnabled()`, `shouldCommit()`, `begin/end`, and `commit()`.
- [Oracle JDK 17 — RecordingStream API](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): recording the current JVM, `enable(Class)`, `onEvent`, `startAsync`, `dump`, retention limits.
- [Oracle JDK 17 — EventStream API](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): `openFile`, `openRepository`, `onEvent`, `onMetadata`, `onFlush`, reuse, and callback lifecycle.
- [Oracle JDK 17 — jdk.jfr Package](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/package-summary.html): metadata, annotations, settings, and custom event conventions.
- [Oracle JDK 17 — RecordedEvent API](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): reading fields, timestamps, event types, and durations in consumers.
- [OpenJDK JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349): streaming architecture added in Java 14.
- [Oracle — Java Flight Recorder API Programmer's Guide (Java 17)](https://docs.oracle.com/en/java/javase/17/jfapi/flight-recorder-api-programmers-guide.pdf): guide to defining events and streaming.