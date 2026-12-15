# Capturing Needed Data Before Handing Off to Another Processing Thread in JFR

## 1. Goal: Process Asynchronously Without Losing Event Semantics

When using **Java Flight Recorder (JFR)**, an application can receive events via `jdk.jfr.consumer.EventStream` or `RecordingStream` using the `onEvent(...)` callback. Callbacks should execute quickly so they do not slow down the event-consumption thread. A common pattern is offloading heavy work (database writes, metric computation, analysis, report aggregation) to another **executor/worker thread**.

There is a trap, however: **do not push a `RecordedEvent` reference directly from a callback into a queue to read later**. Under the `EventStream` contract in modern JDKs, **by default the same `RecordedEvent` object may be reused across multiple events**. Once the callback finishes, that object may be reused to represent a different event. A slow lambda running on a worker risks seeing values that no longer belong to the original event.

The preferred solution is to **capture (snapshot) the fields actually needed right inside the callback** into an independent, sufficiently immutable data object, and **hand off only the snapshot** to the worker.

This lesson belongs to **JFR Event Processing**. These rules for `EventStream` and `RecordedEvent` began in Java 14 and still apply. The practical examples use **Java 17+**, including `record` types stabilized in Java 16, without preview APIs or legacy mechanisms.

**Outcomes after this lesson:**

- Explain why retaining a `RecordedEvent` reference after a callback can produce wrong data.
- Extract event fields using `getInt`, `getString`, `getEndTime`, and `getEventType()` while the callback is executing.
- Design a snapshot with well-defined, immutable fields, avoiding holding unnecessary object graphs.
- Hand off snapshots safely to an executor/queue while handling queue bounds and task errors.
- Contrast the snapshot approach with `stream.setReuse(false)` along with the costs of each.
- Use a deterministic Java 17+ program to verify cross-thread handoff.

## 2. Failure Mechanism: `RecordedEvent` Can Be Reused

### 2.1. How do callbacks work?

Example of a stream receiving custom events:

~~~java
stream.onEvent("demo.Task", event -> {
    System.out.println(event.getInt("id"));
});
~~~

This is an **illustrative snippet**, assuming `stream` is an opened `EventStream` and `demo.Task` has an `int` field `id`. The callback receives a `RecordedEvent` representing the event currently dispatched by the stream.

While the callback runs, you can read fields from `event`. Once the callback ends, **you must not assume the same object still represents the old event** if the stream keeps its default reuse mode.

The `EventStream` Javadoc states clearly:

- By default, a `RecordedEvent` object **may** represent multiple different events.
- That object may be passed to the same handler multiple times, or to different handlers.
- When `setReuse(true)` is active, handlers **should not keep references to the event after the callback finishes**.
- If you truly need to retain the event object beyond the callback, you can configure `setReuse(false)` so a new `RecordedEvent` object is allocated for each event.

The word **"may"** is critical. A short test sometimes shows no bug simply because the runtime happened not to reuse the object in an observable way. That is not proof that retaining the reference is safe.

### 2.2. Dangerous code

~~~java
// Intentionally WRONG example regarding data lifetime.
stream.onEvent("demo.Task", event -> {
    executor.execute(() -> {
        int id = event.getInt("id");
        saveTask(id);
    });
});
~~~

This is an illustrative snippet with application-provided `executor` and `saveTask(int)`. It **compiles cleanly**, yet its design is broken: the worker lambda **captures the `event` reference**, not the captured `id` value. When the worker runs is nondeterministic; by the time it calls `getInt("id")`, the callback may have returned and the stream may have reused the `RecordedEvent` object.

The fact that "the lambda is valid Java" or "the variable `event` is effectively final" **does not mean the captured object's contents are immutable**. In Java, the lambda above holds only a **reference** to the event object.

### 2.3. Easy-to-remember timeline

~~~text
JFR Reader Thread          Worker Thread
       |                        |
       | callback event A       |
       | event.id = 10          |
       |-------- queue(event) ->| (not running yet)
       | callback A finishes    |
       |                        |
       | stream may reuse       |
       | same RecordedEvent     |
       | for event B (id=20)    |
       |                        | worker reads event.id
       |                        | may see 20 instead of 10
       v                        v
  Corrupted data from passing a short-lived reference
~~~

This diagram illustrates the **risk per the API contract**, not a guarantee that the JVM always reuses at that exact moment.

## 3. Standard Pattern: Read Data First, Hand Off Snapshot After

Instead of forwarding the JFR object itself, extract the needed fields **inside the callback**:

~~~java
stream.onEvent("demo.Task", event -> {
    int id = event.getInt("id");
    String state = event.getString("state");
    java.time.Instant occurredAt = event.getEndTime();

    TaskSnapshot snapshot =
            new TaskSnapshot(id, state, occurredAt);

    executor.execute(() -> process(snapshot));
});
~~~

This is an **illustrative snippet**, requiring `TaskSnapshot`, `executor`, and `process` to be defined in the application. The three values are extracted while `event` is still inside the callback; the worker holds a reference only to `snapshot`.

In Java 17+, a suitable snapshot type is:

~~~java
record TaskSnapshot(
        int id,
        String state,
        java.time.Instant occurredAt
) {}
~~~

With these fields:

- `int` is a primitive: the value is copied and holds no reference to the event's internal data.
- `String` is immutable under Java's contract. Once extracted via `getString`, the string value can safely be kept in the snapshot.
- `Instant` is likewise immutable, representing the timestamp read from the event.
- `record` declares data with `private final` component fields and clean accessors. No need to write setters.
- Publishing the snapshot to a worker via `ExecutorService.execute(...)` uses the executor's thread-safe handoff mechanism; actions prior to submission happen-before execution of the submitted task per `Executor`'s memory consistency contract.

**Golden rule:** **All `RecordedEvent` reads required for asynchronous work must occur before the callback returns; the worker neither needs nor receives a `RecordedEvent` reference.**

### Not every snapshot is automatically deeply immutable

A `record` only ensures component fields cannot be reassigned after construction; it **does not automatically deep-copy** mutable objects. If you need to keep a list:

~~~java
record TraceSnapshot(java.util.List<String> frames) {
    TraceSnapshot {
        frames = java.util.List.copyOf(frames);
    }
}
~~~

This is a standalone record usable in Java 17. `List.copyOf` creates a list that cannot be modified through the `List` API, though it only copies **element references** and does not deep-copy mutable elements. With immutable `String` elements, this example works well. If the source is a `byte[]` array, consider `clone()`/`Arrays.copyOf(...)` on **both input and output** if the API exposes an array that could be mutated.

## 4. Which Exact Fields Should You Capture?

Do not decode the entire JFR event just because you can. Pick data based on **downstream processing goals**.

| Downstream need | Data to capture in callback | Notes |
|---|---|---|
| Event counts | Event name, outcome category, or a counter | Stack trace not necessarily needed |
| Task correlation | Request/task ID from custom event | ID must be meaningfully generated by the application |
| Latency analysis | `getStartTime()`, `getEndTime()`, or `getDuration()` | Use immutable `Instant`/`Duration`; do not use worker execution time as event time |
| Event type tracking | `getEventType().getName()` | Returns event type name string; check schema when handling multiple event types |
| Error metrics | Code/status field from event such as `getString("status")` | Only read fields defined in that event type's metadata |
| Thread diagnostics | Only genuinely needed thread properties, extracted inside callback | Do not retain the whole `RecordedThread` object out of habit |
| Stack diagnostics | Needed strings/method names or derived values | Stack may not be recorded; limit size and sensitive data |

A simple snapshot typically looks like:

~~~java
record EventSummary(
        String eventType,
        java.time.Instant endTime,
        String status,
        int requestId
) {}
~~~

The type above is only an **illustrative schema**; `status` and `requestId` are custom fields not present on every system JFR event. If handling a mix of `jdk.CPULoad`, `jdk.GarbageCollection`, and custom events, do not call the same field name on every type without checking `event.hasField(...)`, event metadata, or verifying the schema.

### Complex reference values

`RecordedEvent` can expose `getThread()`, `getStackTrace()`, `getEventType()`, or nested values. To create a snapshot **independent of stream lifecycle**, convert them into **selected simple values**: strings, numbers, `Instant`, `Duration`, and defensive copies of collections of those immutable values.

Avoid placing `RecordedEvent`, `RecordedObject`, `RecordedThread`, `RecordedStackTrace`, or heavy metadata structures directly into snapshots **if the worker only needs a few fields**. `setReuse(false)` can change how event objects are allocated, but it does not solve memory growth, privacy concerns, or capturing unnecessary fields.

## 5. Right vs. Wrong with Lambdas and Queues

### Wrong: capturing a reference instead of values

~~~java
stream.onEvent("demo.Task", event -> {
    queue.offer(event);
});
~~~

This keeps the `RecordedEvent` object after the callback. If the stream remains in reuse mode, a later consumer may read content belonging to another event. This is a **semantic lifetime bug**, not merely a matter of whether `queue` is thread-safe. A `BlockingQueue<RecordedEvent>` does not fix the data corruption.

### Right: capturing values and then sending

~~~java
stream.onEvent("demo.Task", event -> {
    int id = event.getInt("id");
    String state = event.getString("state");
    java.time.Instant endedAt = event.getEndTime();

    TaskSnapshot snapshot =
            new TaskSnapshot(id, state, endedAt);

    if (!queue.offer(snapshot)) {
        rejected.incrementAndGet();
    }
});
~~~

This is an **illustrative snippet**: `queue` is a **bounded** `BlockingQueue<TaskSnapshot>`, and `rejected` is an application-defined `AtomicInteger`. `offer` returns immediately if the queue is full instead of blocking the callback by default. Decide on a policy when it returns `false`: increment an error metric, sample, record a summary, or emit a rate-limited alert; do not silently drop critical events.

### Right: using an executor

~~~java
stream.onEvent("demo.Task", event -> {
    TaskSnapshot snapshot = new TaskSnapshot(
            event.getInt("id"),
            event.getString("state"),
            event.getEndTime()
    );

    try {
        worker.execute(() -> process(snapshot));
    } catch (java.util.concurrent.RejectedExecutionException ex) {
        onRejected(snapshot);
    }
});
~~~

This is an illustrative snippet: `worker`, `process`, and `onRejected` are application-defined. `worker.execute(...)` hands off execution per the executor's mechanics, but does not guarantee acceptance under all conditions. With a bounded-queue executor using `AbortPolicy`, overload can throw `RejectedExecutionException`; the program must handle it.

**Important:** do not perform heavy work inside `onRejected(...)` in the callback if that would end up blocking the JFR reader thread; policy choice depends on data criticality and resource budgets.

## 6. Complete Java 17+ Program: Snapshot Then Hand Off to Worker

The example below intentionally uses **`EventStream.openFile(...)` on a freshly created JFR file**, rather than depending on flush timing when opening a live repository. This keeps output **stable and reproducible** while learning the snapshot rule. The exact same `EventStream.onEvent` and reuse semantics apply when using `openRepository()` or `RecordingStream`.

The program:

1. Creates a JVM recording and enables custom event `demo.SnapshotEvent`.
2. Emits three events with IDs `1, 2, 3`, stops the recording, and dumps it to a temporary `.jfr` file.
3. Opens the file with `EventStream.openFile`.
4. Inside each callback, captures `id`, `phase`, and `endTime` into a **`Snapshot` record**.
5. Submits the **snapshot** to a bounded-queue executor so a worker thread processes it.
6. Waits for the executor to finish; checks callback count, processed snapshot count, rejection count, and cross-thread execution.
7. Deletes the temporary file/directory afterward.

Create file **`JfrSnapshotHandoffDemo.java`**:

~~~java
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.EventStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public class JfrSnapshotHandoffDemo {
    @Name("demo.SnapshotEvent")
    static final class SnapshotEvent extends Event {
        int id;
        String phase;
    }

    record Snapshot(int id, String phase, Instant endedAt) {}

    public static void main(String[] args) throws Exception {
        Path directory = Files.createTempDirectory("jfr-handoff-");
        Path capture = directory.resolve("capture.jfr");

        try {
            try (Recording recording = new Recording()) {
                recording.setToDisk(true);
                recording.enable(SnapshotEvent.class)
                        .withThreshold(Duration.ZERO)
                        .withoutStackTrace();
                recording.start();

                for (int i = 1; i <= 3; i++) {
                    SnapshotEvent event = new SnapshotEvent();
                    event.id = i;
                    event.phase = "done-" + i;
                    event.commit();
                }

                recording.stop();
                recording.dump(capture);
            }

            var processed =
                    new ConcurrentSkipListMap<Integer, Snapshot>();
            AtomicInteger callbacks = new AtomicInteger();
            AtomicInteger rejected = new AtomicInteger();
            AtomicBoolean differentThread = new AtomicBoolean();

            ThreadPoolExecutor worker = new ThreadPoolExecutor(
                    1, 1, 0L, TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(16),
                    new ThreadPoolExecutor.AbortPolicy()
            );

            try {
                try (EventStream stream = EventStream.openFile(capture)) {
                    stream.onEvent("demo.SnapshotEvent", event -> {
                        Snapshot snapshot = new Snapshot(
                                event.getInt("id"),
                                event.getString("phase"),
                                event.getEndTime()
                        );
                        Thread callbackThread = Thread.currentThread();
                        callbacks.incrementAndGet();

                        try {
                            worker.execute(() -> {
                                differentThread.set(
                                        Thread.currentThread() != callbackThread
                                );
                                processed.put(snapshot.id(), snapshot);
                            });
                        } catch (RejectedExecutionException ex) {
                            rejected.incrementAndGet();
                        }
                    });
                    stream.start();
                }
            } finally {
                worker.shutdown();
                if (!worker.awaitTermination(10, TimeUnit.SECONDS)) {
                    worker.shutdownNow();
                    throw new IllegalStateException("worker did not terminate");
                }
            }

            System.out.println("callbacks=" + callbacks.get());
            System.out.println("processed=" + processed.size());
            System.out.println("rejected=" + rejected.get());
            System.out.println("differentThread=" + differentThread.get());
            for (Snapshot snapshot : processed.values()) {
                System.out.println(
                        snapshot.id() + "=" + snapshot.phase()
                        + ", timePresent=" + (snapshot.endedAt() != null)
                );
            }
        } finally {
            Files.deleteIfExists(capture);
            Files.deleteIfExists(directory);
        }
    }
}
~~~

Compile and run with JDK 17 or later; the JVM must include the JFR module:

~~~bash
javac --release 17 JfrSnapshotHandoffDemo.java
java JfrSnapshotHandoffDemo
~~~

**Standard output verified by actual compilation and execution:**

~~~text
callbacks=3
processed=3
rejected=0
differentThread=true
1=done-1, timePresent=true
2=done-2, timePresent=true
3=done-3, timePresent=true
~~~

### Why did each output line appear?

- **`callbacks=3`:** three `SnapshotEvent` instances were recorded, dumped, read, and matched by `demo.SnapshotEvent` in the callback.
- **`processed=3`:** the executor processed all three handed-off snapshots.
- **`rejected=0`:** the bounded 16-element queue did not overflow in this three-event example.
- **`differentThread=true`:** the lambda ran in an executor thread distinct from the callback thread. This is checked by comparing **`Thread` objects**, not guessing by system-dependent thread names.
- **`1/2/3=done-*`:** the info captured in the callback remained intact until the worker processed it. `ConcurrentSkipListMap` prints in ascending ID order, avoiding relying on callback order as proof of JVM-wide ordering.
- **`timePresent=true`:** `getEndTime()` returns an `Instant` for the event; the program does not print hardcoded timestamps since timestamps depend on runtime.

The example uses a **single-thread worker** and `ConcurrentSkipListMap` for predictable output. With multiple workers, task completion order can differ from event arrival order; if business logic requires ordering, design appropriate serialization or sorting.

**Limitations:** the sample output assumes JFR is available, temporary file writing succeeds, and the machine encounters no I/O or timeout failures. If write permissions are denied, JFR is disabled, or the worker does not finish within the timeout, the program throws an error instead of printing these lines. The demo does not claim identical runtimes or file sizes across all environments.

## 7. Why Close the Stream Before Waiting for the Worker to Finish?

In the example, `stream.start()` reads the entire file and completes invoking all callbacks. Once reading finishes, the stream is closed; the executor has already received all snapshots to process and can be `shutdown()` and `awaitTermination(...)`.

Distinguish three milestones:

| Milestone | Meaning | What is NOT yet guaranteed? |
|---|---|---|
| `onEvent` callback returns | Snapshot was created and **submission was attempted** to queue/executor | That the worker has finished processing |
| EventStream finishes or closes | Reader will no longer dispatch new events | That all tasks in the executor have completed |
| Executor `awaitTermination(...)` succeeds after `shutdown()` | Tasks have been executed by workers until executor termination | That tasks succeeded in business terms if tasks swallowed errors or wrote invalid data |

`EventStream.close()` **does not guarantee** that all callbacks or downstream work have finished before returning; the Java API states this explicitly. Therefore, never use "stream closed" as the sole signal to report "all events have finished processing."

### When using `startAsync()` on a live stream

With `startAsync()`, callbacks run on a separate thread. The main thread must actively manage the lifecycle: when to stop receiving events, when to close the stream, when to stop accepting new tasks, and when to wait for workers to finish. In a real service, a **handoff coordinator** may be needed to prevent submitting after the executor has called `shutdown()`; catching `RejectedExecutionException` and counting rejections alone is insufficient if every event matters.

When using `start()` on a file as in the example, the sequence is simpler: file-reading callbacks run on the calling thread, and once the stream finishes, no further callbacks submit tasks.

## 8. When Can `setReuse(false)` Be Used?

`EventStream.setReuse(boolean)` lets you change event object reuse:

~~~java
try (EventStream stream = EventStream.openFile(file)) {
    stream.setReuse(false);
    stream.onEvent("demo.Task", event -> {
        queue.offer(event);
    });
    stream.start();
}
~~~

This is an **illustrative snippet**, with `file` and `queue` needing definitions, not a standalone program. When `setReuse(false)` is set, a new `RecordedEvent` is allocated per event. Thus, under the JFR contract, you can retain the event reference after the callback **without encountering errors from the stream itself reusing the event object**.

However, choosing this approach involves trade-offs:

- Creates additional objects on the hot path, increasing allocation and GC pressure at high event volumes.
- Retains associated metadata/graphs even when the worker only needs a few numbers and strings.
- May hold sensitive data in memory longer or pass it through queues unnecessarily.
- Does not automatically grant safe access to arbitrary mutable objects attached by the application during processing.
- **Does not solve** full queues, slow workers, task exceptions, or out-of-order shutdowns.
- Should be configured **before starting the stream** so behavior is clear and testable.

**Design recommendation:** prefer **capturing needed fields into a snapshot inside the callback**. Consider `setReuse(false)` only when you genuinely need the full `RecordedEvent` for deep downstream inspection and have evaluated allocation cost, memory retention, and data policies.

### Question: Is `setReuse(false)` the same as a snapshot?

**No.** `setReuse(false)` changes the **event-object allocation** contract in the reader. Snapshotting is the application's act of **selecting, extracting, normalizing, and publishing data** for other work. Snapshots can reduce retained data, convert types into immutable DTOs, and better control privacy.

## 9. Keeping Snapshots Safe with References and Collections

### 9.1. Primitives, `String`, `Instant`, and `Duration`

Types `int`, `long`, and `boolean` are copied by value. `String`, `Instant`, and `Duration` are immutable, making them well-suited for snapshots.

~~~java
record MetricSnapshot(
        String eventType,
        java.time.Instant startedAt,
        java.time.Duration duration,
        long count
) {}
~~~

This is a standalone type. When reading from a valid event:

~~~java
MetricSnapshot snapshot = new MetricSnapshot(
        event.getEventType().getName(),
        event.getStartTime(),
        event.getDuration(),
        event.getLong("count")
);
~~~

This snippet **illustrates** a callback for an event having a `long` field `count`; not every event has that field. Do not assume `getLong("count")` succeeds on other events.

### 9.2. Arrays and mutable objects

If intermediate data is a `byte[]`, copy-in/copy-out should be considered. Example:

~~~java
import java.util.Arrays;

record PayloadSnapshot(byte[] bytes) {
    PayloadSnapshot {
        bytes = Arrays.copyOf(bytes, bytes.length);
    }

    @Override
    public byte[] bytes() {
        return Arrays.copyOf(bytes, bytes.length);
    }
}
~~~

This is a **standalone record**. Both copies create a defensive barrier against external mutation. Note: arrays use reference `equals`, so a record with an array component does not automatically get **content-based value equality**; if value-based snapshot comparison is needed, design `equals/hashCode` or an appropriate wrapper. The purpose here is to illustrate **data independence across threads**, not to build a full array value object.

### 9.3. Collections and deep copies

For `List<String>`, `List.copyOf` is generally sufficient for an unmodifiable list with immutable elements. For `List<MutableFrame>`, it only creates a **shallow** copy; if elements remain mutable, the snapshot can still change meaning. Convert each element into an immutable DTO before calling `List.copyOf`.

### 9.4. Do not retain reused objects from buffers/pools

This rule is not unique to JFR: pooled buffers, iterator views, or reused objects typically have short lifetimes. If a worker needs data after the callback, extract or copy it according to the source's contract. With `ByteBuffer`, `duplicate()` or `slice()` can still share the underlying backing storage, so they are **not equivalent** to an independent byte copy.

## 10. Bounded Queues and Overload Strategies

Even with proper snapshots, a pipeline can still fail if it creates unbounded work when events per second exceed processing capacity.

**Principles:**

1. Choose a queue with an **explicit capacity bound**, based on event rate, average snapshot size, available RAM, and acceptable latency.
2. Measure received snapshots, processed snapshots, rejected snapshots, backlog, and queue wait time.
3. Define an overload policy, avoiding `DiscardPolicy` silently dropping data if event loss impacts accuracy.
4. `AbortPolicy` surfaces a full queue via `RejectedExecutionException`. In the sample code, the callback increments `rejected`.
5. `CallerRunsPolicy` can cause the task to execute **directly on the JFR reader thread**, slowing callbacks and making the stream fall behind; do not choose it blindly.
6. `BlockingQueue.put(...)` can block indefinitely when the queue is full. Inside a JFR callback, this risks stalling the event reader when downstream stops or degrades.
7. If intentional sampling/dropping is allowed, count drops and document the policy; if data loss is unacceptable, design durable storage, retries, or explicitly monitored backpressure.

A sizing rule of thumb: if a queue holds `N` snapshots and each snapshot takes an average of `B` bytes including referenced data and overhead, the minimum payload budget is roughly `N × B`, excluding queue, worker, and referenced-object overhead. Do not guess a queue capacity and treat it as a total RAM bound.

### Why did the demo use `ConcurrentSkipListMap`?

Reading events from JFR and executing tasks does not mean task completion order always matches emission order. In this learning program, `ConcurrentSkipListMap` stores by ID so output prints deterministically. In production, choose structures per actual needs: `ConcurrentHashMap` when only lookup is needed, ordered queues when sequential processing is required, or key-partitioned execution if per-request ordering must be preserved.

**Do not infer causality solely from callback order.** JFR may deliver events in batches; emission time, event end time, and downstream processing completion time are distinct concepts.

## 11. Which Timestamp to Capture? By the Time the Worker Runs, the Event Already Happened

A JFR event has `getStartTime()`, `getEndTime()`, and `getDuration()`:

- `getStartTime()`: when the event started.
- `getEndTime()`: when the event ended.
- `getDuration()`: event length; for instant events this may be zero.
- `Instant.now()` inside the worker: **when the worker is processing**, which does not become when the event occurred.

Do not record `Instant.now()` in the worker and call it `eventTime`: a queue can delay processing by seconds or more, skewing timelines. Snapshots should capture JFR timestamps before handoff; if measuring pipeline latency, store **additional** `enqueuedAt` and `processedAt` fields with distinct names.

Example schema:

~~~java
record TimedSnapshot(
        String kind,
        java.time.Instant eventEndedAt,
        java.time.Instant enqueuedAt,
        int id
) {}
~~~

Inside the callback, you can capture `event.getEndTime()` and `Instant.now()` when enqueuing, then have the worker record processing time to measure **pipeline latency**. This is distinct from the **event duration inside the JVM**.

## 12. Callback Errors and Thread Safety

### 12.1. Reading non-existent fields

Do not call `event.getInt("id")` on an event type lacking an `id` field. The API provides `event.hasField("id")`, though for name-filtered events, knowing the event's schema beforehand is best.

~~~java
stream.onEvent(event -> {
    if (event.getEventType().getName().equals("demo.Task")
            && event.hasField("id")) {
        long id = event.getLong("id");
        // Capture snapshot with the matching field type.
    }
});
~~~

This is an **illustrative snippet** for a custom event with a `long` field `id`. Having the field does not guarantee its type matches your expectation; the consumer must agree on schema with the source.

### 12.2. `onError` and exceptions inside callbacks

~~~java
stream.onError(error -> {
    System.err.println("JFR callback error: "
            + error.getClass().getSimpleName());
});
~~~

This should be registered before the stream starts. Without a handler, `EventStream` may print stack traces to `stderr`. However, **callback exceptions differ from task exceptions**: once offloaded to an executor, an exception occurring in a worker might not be routed to `EventStream.onError`. You must track worker errors and task outcomes separately downstream.

If using `execute(...)`, uncaught worker exceptions may be reported by the thread's uncaught exception handler; if using `submit(...)`, exceptions are typically stored in the `Future` and require `get()`/explicit monitoring. Do not treat "the executor did not throw during submit" as proof the task succeeded.

### 12.3. Thread-safe handoff

A plain variable such as:

~~~java
int processedCount = 0;
~~~

should not be incremented concurrently by multiple threads via `processedCount++` without proper synchronization. In the demo, `AtomicInteger` tracks callbacks and rejections; `AtomicBoolean` stores the thread-check result; `ConcurrentSkipListMap` collects worker output.

A `record` with appropriate components keeps snapshot data stable, but when **multiple workers** concurrently update a collection holding snapshots, the collection itself still needs thread-safe synchronization or a clear ownership model.

### 12.4. Keep callbacks lightweight

Callbacks should prioritize:

- Checking event name/schema when needed.
- Extracting the few fields genuinely required.
- Creating a small snapshot without huge object graphs.
- Submitting the snapshot to a bounded queue/executor with a clear rejection policy.
- Returning quickly so the reader can continue.

Do not perform long database transactions, blocking HTTP calls, heavy file I/O, or excessive logging inside a callback receiving thousands of events per second without evaluating the impact.

## 13. Live Streams vs. File Streams: Same Snapshots, Different Timing

Common options available:

| API | Data source | How it runs | Snapshot notes |
|---|---|---|---|
| `EventStream.openFile(Path)` | Dumped `.jfr` file | `start()` or `startAsync()` | Callbacks may still receive reused `RecordedEvent` objects |
| `EventStream.openRepository()` | Current JVM repository | `start()` or `startAsync()` | By default reads from the next flushed event; requires an active recording |
| `EventStream.openRepository(Path)` | Specified disk repository | `start()` or `startAsync()` | Open only trusted repositories |
| `RecordingStream` | Recording managed by the stream | `enable(...)`, `onEvent(...)`, `start...` | Both enables events and consumes them; still needs snapshots when offloading to workers |

**Do not look solely at the class name `RecordedEvent` and assume the object is an immutable permanent record.** With `EventStream`, the reuse contract applies whether data comes from a file or a repository.

### Switching to `RecordingStream`

~~~java
try (jdk.jfr.consumer.RecordingStream stream =
        new jdk.jfr.consumer.RecordingStream()) {
    stream.enable("jdk.CPULoad");
    stream.onEvent("jdk.CPULoad", event -> {
        double machineTotal = event.getFloat("machineTotal");
        executor.execute(() -> consumeMachineLoad(machineTotal));
    });
    stream.startAsync();
    // Maintain application lifecycle and close stream at the appropriate time.
}
~~~

This is an **illustrative snippet**, with application-provided `executor` and `consumeMachineLoad(double)`. It shows capturing the primitive `double` **before submitting**. Do not let a `try` block exit immediately after `startAsync()` in a real application, as that may close the stream before new events arrive.

## 14. Common Mistakes When Offloading JFR Processing to Another Thread

| Mistake | Symptom or risk | Fix |
|---|---|---|
| `executor.execute(() -> event.getInt("id"))` | Worker reads event after callback; object may be reused | Read `id` first, capture only the value |
| Putting `RecordedEvent` directly into a `BlockingQueue` | Queue is thread-safe, yet payload lifetime is unsafe | Use an immutable snapshot, or consider `setReuse(false)` under proper conditions |
| Assuming `setReuse(false)` makes all async processing safe | Full queues, memory pressure, and task failures still occur | Design handoff, shutdown, and error handling |
| Snapshot contains `List<MutableItem>` with only `List.copyOf` | Inner elements can still be mutated | Convert each element into an immutable value |
| Passing raw `byte[]` without copying | Worker or producer can mutate the same array | `Arrays.copyOf`, copy-in/copy-out as needed |
| Storing entire stack traces/metadata unnecessarily | Increases memory, overhead, and exposure risk | Extract only essential fields |
| Using `Instant.now()` in the worker as the event timestamp | Skewed when the queue adds delay | Capture `getEndTime()` inside the callback |
| Executor using an unbounded queue | Task accumulation, out-of-memory risk | Bounded queue, monitor backlog |
| Putting an unbounded blocking `BlockingQueue.put` in callback | Reader stalls, hard to shut down | Timeout or monitored overload policy |
| Using `CallerRunsPolicy` without considering consequences | Worker task executes on the callback thread | Evaluate backpressure and event rates |
| Ignoring `RejectedExecutionException` | Silent event loss | Count errors, alert, enforce explicit policy |
| Treating `EventStream.close()` as "workers are done" | Reports early while downstream writes are incomplete | `shutdown` and `awaitTermination`/Future as required |
| Calling `getString("status")` on every event | Fails if field does not exist or has a different type | Filter event name/schema and use matching getter |
| Logging every event in the callback | Wastes resources, may slow down the stream | Sample, batch, or emit metrics instead of per-event logging |
| Catching exceptions in `onError` while ignoring executor task errors | Downstream failures go unnoticed | Monitor `Future`, worker handlers, completion metrics |

## 15. Production Design Checklist

1. **Input:** do events come from `openFile`, `openRepository`, or `RecordingStream`? Are the right event types enabled?
2. **Schema:** are the names, types, and nullability of every field to capture clearly known?
3. **Snapshot:** are fields read from `RecordedEvent` inside the callback without retaining event references afterward?
4. **Immutability:** are primitives, `String`, `Instant`, and defensive collection copies appropriate?
5. **Sensitive data:** do snapshots carry unnecessary information or secrets?
6. **Thread safety:** is the queue/executor safe for handoff; are shared collections and counters synchronized?
7. **Ordering:** does business logic require processing in event-time order or per-key order, or is aggregation sufficient?
8. **Overload:** is the queue bounded with a clear reject/drop/retry policy?
9. **Errors:** are errors in the callback, at submission, and inside workers observed separately?
10. **Shutdown:** is the JFR stream closed, producer submission stopped, and executor awaited appropriately?
11. **Testing:** are there tests for rapid consecutive events, slow workers, full queues, missing fields, null events, and stream shutdown?
12. **Metrics:** are callback, processed, and rejected counts plus pipeline latency measured?

## 16. Self-Check Knowledge Quiz

**Question 1.** Why can `stream.onEvent("demo.Task", event -> executor.execute(() -> save(event.getInt("id"))))` be wrong even when the executor's queue is thread-safe?

**Answer:** The lambda holds a `RecordedEvent` reference and reads `id` later. `EventStream` may reuse the object once the callback finishes; a thread-safe queue does not alter payload lifetime. You must read `id` into an `int` variable or snapshot inside the callback before enqueuing.

**Question 2.** If using `setReuse(false)`, are snapshots still strictly mandatory?

**Answer:** Not strictly required solely to avoid **event object reuse**. However, snapshots are still generally better because they reduce retained data, decouple from JFR APIs, protect against mutable data, and establish a clear DTO contract. Queue bounds, errors, and shutdown still need handling.

**Question 3.** Can you call `event.getEndTime()` in the worker to obtain the exact timestamp?

**Answer:** Do not do so if the worker holds a `RecordedEvent` with default reuse enabled. Capture `Instant endedAt = event.getEndTime()` inside the callback and pass `endedAt`.

**Question 4.** Is a `record Snapshot(List<MutableData> items)` automatically safe to send to another thread?

**Answer:** No. `final` component fields only prevent reassigning the reference; the list or its elements may be mutable. Copy them, convert to immutable types, or establish explicit ownership/synchronization.

**Question 5.** Why does the example use `ThreadPoolExecutor` with `ArrayBlockingQueue<>(16)` instead of an unbounded queue?

**Answer:** To prevent unbounded backlog when the producer generates events faster than the consumer processes them. On overload, `AbortPolicy` rejects tasks; the callback increments `rejected` to detect overload instead of silently dropping.

**Question 6.** What might `callbacks=3` and `processed=2` mean in a pipeline?

**Answer:** Three callbacks occurred, but only two snapshots had been processed at the time of measurement. A task may have been rejected, still pending, failed in the worker, or shut down early. Inspect `rejected`, backlog, task failures, and termination state.

**Question 7.** Does closing `EventStream` guarantee every task submitted to the executor has finished?

**Answer:** No. Stream lifecycle and downstream lifecycle are two separate components. Manage `shutdown()`, `awaitTermination(...)`/`Future`, or an equivalent mechanism independently.

**Question 8.** Why should you not print an entire `RecordedStackTrace` in every callback?

**Answer:** It can increase processing overhead, store unnecessary data, and expose class/method names or runtime details. Extract only stack details truly needed, within security policies and performance budgets.

**Question 9.** If three snapshots are processed across three different threads, is completion order guaranteed to be 1–2–3?

**Answer:** No. With multiple workers, differing execution times make completion order vary. Enforce explicit ordering, keys, or timestamps if business logic requires it.

**Question 10.** Is a Java `record` always deeply immutable?

**Answer:** No. Record component fields are `final`, yet referenced objects inside may be mutable. Use immutable value types or defensive copies depending on the required guarantee.

## 17. Current Reference Documentation

- [Oracle Java SE 17 — EventStream](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): `RecordedEvent` reuse contract, `setReuse(boolean)`, `onEvent`, `onError`, `startAsync`, and `close`.
- [Oracle Java SE 17 — RecordedEvent](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): `getEventType`, `getStartTime`, `getEndTime`, `getDuration`, and event fields.
- [Oracle Java SE 17 — RecordedObject](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html): `getInt`, `getString`, `getLong`, `hasField`, and other getters.
- [Oracle Java SE 17 — Recording](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Recording.html): enabling custom events, recording, and dumping recordings for test reading.
- [Oracle Java SE 17 — Executor](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Executor.html): cross-thread task handoff contract and memory consistency.
- [Oracle Java SE 17 — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): bounded queues, `AbortPolicy`, and handling rejected work.
- [Oracle Java SE 17 — java.lang.Record](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Record.html): record component fields and limits of shallow immutability.

**Summary:** For **JFR Event Processing**, **read the exact fields needed from `RecordedEvent` inside the callback, place them into a sufficiently immutable snapshot, and only then submit to an executor or queue**. Do not capture the event object directly in a lambda running after the callback when the stream uses default reuse. `setReuse(false)` is an alternative with allocation costs and does not replace snapshot design, bounded queues, error management, and proper shutdown.