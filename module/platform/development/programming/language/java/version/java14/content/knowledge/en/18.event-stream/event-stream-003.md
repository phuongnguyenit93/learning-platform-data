# Reading Events from a Recording File with `EventStream.openFile(Path)` in Java Flight Recorder

## 1. Overview and Learning Outcomes

Java Flight Recorder (**JFR**) collects **structured events** emitted by the JVM and application, which can be saved into a recording file with the **`.jfr`** extension. To process events from a **recorded file**, Java provides the API:

```java
jdk.jfr.consumer.EventStream.openFile(Path file)
```

This method returns an **`EventStream`**—an event consumption stream following a **callback-registration model**. You register `onEvent(...)` actions, start processing with `start()` or `startAsync()`, and then close the stream to release resources.

Unlike `java.util.stream.Stream<T>`, **JFR's `EventStream` is not the Java Stream API** with direct `map/filter/collect` operations. It is an interface with its own callbacks and lifecycle designed to read `RecordedEvent` instances from a JFR source.

In this lesson, learners will:

1. Understand that `openFile(Path)` is for **recording files**, not a live running event repository.
2. Master the flow **`Recording` → `.jfr` file → `EventStream.openFile` → `onEvent` → `start`**.
3. Read typed fields from `RecordedEvent` by the event name registered with `@Name`.
4. Use `onError`, `onClose`, `setReuse`, `setOrdered`, and time-range filtering when needed.
5. Choose among `EventStream.openFile`, `RecordingFile`, `openRepository`, and `RecordingStream` based on the goal.
6. Avoid lifecycle mistakes, retaining references to reused events, mismatched event names, and risks from opening untrusted files.

**Current compatibility:** JFR Event Streaming was introduced in **JDK 14 (JEP 349)**; `EventStream.openFile(Path)` remains supported in **Java 17, 21, 25, 26**, and modern JDKs. The primary example uses stable APIs with **`javac --release 17`**; no preview flags or legacy mechanisms are required.

## 2. Prerequisites for `openFile` to Work

At minimum, you need:

- **A JDK with the `jdk.jfr` module** and a runtime that permits Java Flight Recorder. In standard JDK 17+, this module is included.
- **A valid `.jfr` file** created by JFR from a recording, such as via `Recording.dump(Path)` or the JDK `jcmd ... JFR.dump` command in an authorized operational workflow.
- **A `Path` pointing to the actual file**, readable, and supplied from a **trusted** source.
- **The target event types already recorded in the file**: a callback with a valid name will not synthesize data if matching events are absent.

Example with an existing file:

```java
import java.nio.file.Path;
import jdk.jfr.consumer.EventStream;

Path file = Path.of("capture.jfr");

try (EventStream stream = EventStream.openFile(file)) {
    stream.onEvent("jdk.CPULoad", event -> {
        float machineTotal = event.getFloat("machineTotal");
        System.out.println("CPU ratio: " + machineTotal);
    });

    stream.start();
}
```

This is a **snippet that must be placed inside a method handling exceptions**, not a standalone class. It only prints a line when `capture.jfr` contains `jdk.CPULoad` events and the `machineTotal` field has a compatible type. **Having zero events is not an API error.** The name `jdk.CPULoad` is the *event name*, not a callback class name.

The `openFile` API declares `throws IOException` if the file cannot be opened or an I/O error occurs while reading; additionally, pay attention to runtime file access permissions. An empty file or arbitrary data **is not a valid recording file** merely because it carries the `.jfr` extension.

### 2.1. Where Do `.jfr` Files Come From?

In Java code, a `Recording` can actively write results:

```java
import jdk.jfr.Recording;
import java.nio.file.Path;

try (Recording recording = new Recording()) {
    recording.start();

    // Run the workload whose events should be recorded.

    recording.stop();
    recording.dump(Path.of("capture.jfr"));
}
```

`Recording` manages **collection**; `EventStream.openFile` manages **replaying/reading** the file. Both can be performed on different processes or machines, provided the file is transferred safely and the reader runtime supports the data structures being read.

The demo in Section 5 creates a temporary file, records custom events, reads it back with `openFile`, and deletes the file when finished, so it runs standalone without needing a pre-existing uploaded file.

## 3. Basic Workflow: `openFile`, Register Callbacks, `start`

Proper reading pattern:

```java
try (EventStream stream = EventStream.openFile(file)) {
    stream.onEvent("demo.OrderPlaced", event -> {
        String id = event.getString("orderId");
        long amount = event.getLong("amount");
        System.out.println(id + ": " + amount);
    });

    stream.onError(error -> {
        System.err.println("JFR error: " + error.getClass().getSimpleName());
    });

    stream.start();
}
```

This is a **snippet** assuming `file` is of type `Path` and the `demo.OrderPlaced` event type exists in the file. The steps in order:

1. **Open the stream:** `EventStream.openFile(file)` — starts reading by default from the **first event in the file**.
2. **Register callback:** `onEvent("demo.OrderPlaced", ...)` — receives only events with a **matching name**, not every JVM event.
3. **Register error handling:** `onError(...)`, to control how callback/stream failures during dispatch are handled.
4. **Start processing:** `start()` — dispatches events **on the calling thread**; for a finite file, processing ends when the file finishes or the stream is closed.
5. **Release resources:** `try-with-resources` calls `close()` even on exceptions; a file stream also closes automatically upon completion.

**Note:** calling only `openFile` and `onEvent` does not cause events to be processed. **You must call `start()` or `startAsync()`.** Also register callbacks and apply settings **before starting** to avoid missing initial events.

### 3.1. Two Forms of `onEvent`

| API | Which Events Are Received? | When Is It Appropriate? |
| --- | --- | --- |
| `onEvent(Consumer<RecordedEvent>)` | All event types dispatched by the stream | General exploration tools or multi-type processing |
| `onEvent(String eventName, Consumer<RecordedEvent>)` | Only the event type named `eventName` | When only a few types are needed, avoiding unrelated processing |

For JFR files with many event types, **prefer named callbacks** when you only care about specific types; the API documentation notes this can be more efficient than filtering with `if` inside a catch-all callback.

If unsure of the event name, inspect the file metadata or `EventType.getName()`, rather than guessing from display labels in tooling. An `@Name("demo.OrderPlaced")` event has the name `demo.OrderPlaced`; `getLabel()` or the Java class name need not match.

## 4. Reading `RecordedEvent` and Typed Fields

Callbacks receive a **`jdk.jfr.consumer.RecordedEvent`** object. Key APIs:

| API | Purpose |
| --- | --- |
| `event.getEventType().getName()` | Event type name, e.g. `demo.OrderPlaced` |
| `event.getString("orderId")` | Reads the `String` field `orderId` |
| `event.getLong("amount")` | Reads numeric field `amount` as a supported long |
| `event.getInt("count")` | Reads an appropriate integer field |
| `event.getStartTime()` | Event start timestamp (`Instant`) |
| `event.getEndTime()` | Event end timestamp (`Instant`) |
| `event.getDuration()` | Duration (`Duration`) |
| `event.getStackTrace()` | Event stack trace, may be `null` |
| `event.hasField("name")` | Checks whether a field named `name` exists before reading |
| `event.getFields()` | Metadata of fields present in the event |

Example inside a callback:

```java
stream.onEvent("demo.OrderPlaced", event -> {
    String id = event.getString("orderId");
    long amount = event.getLong("amount");

    System.out.println("Order " + id + ", amount=" + amount);
});
```

**Schema must match:** `getString("orderId")` works only if the event has a string field named `orderId`. If the field does not exist or has an incompatible type, reading may throw an exception. For built-in events, field lists can vary across JDK versions; check with `hasField`/metadata when building cross-version analysis tools.

An event **may have no stack trace** if the recording configuration disabled stack traces or no stack trace data exists. Check `event.getStackTrace() != null` before calling `getFrames()`.

## 5. Standalone Java 17+ Program: Create a File and Read It Back with `openFile`

The following program defines two custom event types:

- `demo.OrderPlaced`: has `orderId` and `amount`.
- `demo.StockWarning`: has `sku`.

It writes **3 orders + 1 warning** into a `.jfr` file, then uses **`EventStream.openFile(Path)`** to receive events by name, safely retains `RecordedEvent` instances with `setReuse(false)`, computes statistics, and cleans up the temporary file.

Save the source code as **`JfrOpenFileDemo.java`**:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.EventStream;
import jdk.jfr.consumer.RecordedEvent;

public class JfrOpenFileDemo {
    @Name("demo.OrderPlaced")
    static class OrderPlaced extends Event {
        String orderId;
        long amount;
    }

    @Name("demo.StockWarning")
    static class StockWarning extends Event {
        String sku;
    }

    static void emit(String id, long amount) {
        OrderPlaced event = new OrderPlaced();
        event.orderId = id;
        event.amount = amount;
        event.commit();
    }

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("jfr-open-file-", ".jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.enable(OrderPlaced.class)
                         .withThreshold(Duration.ZERO);
                recording.enable(StockWarning.class)
                         .withThreshold(Duration.ZERO);

                recording.start();

                emit("O-101", 120);
                emit("O-102", 250);
                emit("O-103", 80);

                StockWarning warning = new StockWarning();
                warning.sku = "SKU-7";
                warning.commit();

                recording.stop();
                recording.dump(file);
            }

            List<RecordedEvent> orders = new ArrayList<>();
            List<RecordedEvent> warnings = new ArrayList<>();
            List<Throwable> errors = new ArrayList<>();
            AtomicBoolean closed = new AtomicBoolean(false);

            try (EventStream stream = EventStream.openFile(file)) {
                stream.setReuse(false);

                stream.onEvent("demo.OrderPlaced", orders::add);
                stream.onEvent("demo.StockWarning", warnings::add);
                stream.onError(errors::add);
                stream.onClose(() -> closed.set(true));

                stream.start(); // Synchronous: reads file and invokes callbacks.
            }

            if (!errors.isEmpty()) {
                throw new IllegalStateException(
                        "JFR parse error", errors.get(0));
            }

            List<String> ids = orders.stream()
                    .map(e -> e.getString("orderId"))
                    .sorted()
                    .toList();

            long total = orders.stream()
                    .mapToLong(e -> e.getLong("amount"))
                    .sum();

            System.out.println("fileRecorded=" + (Files.size(file) > 0));
            System.out.println("orders=" + orders.size());
            System.out.println("ids=" + ids);
            System.out.println("total=" + total);
            System.out.println("warnings=" + warnings.size());
            System.out.println("warningSku=" +
                    warnings.get(0).getString("sku"));
            System.out.println("closed=" + closed.get());
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

### 5.1. Compiling and Running

JDK 17+ with the JFR module:

```bash
javac --release 17 JfrOpenFileDemo.java
java JfrOpenFileDemo
```

**Verified standard output:**

```text
fileRecorded=true
orders=3
ids=[O-101, O-102, O-103]
total=450
warnings=1
warningSku=SKU-7
closed=true
```

### 5.2. Explanation of Each Output Line

1. **`fileRecorded=true`:** `Recording.dump(file)` creates a JFR file with content; `Files.size(file) > 0` returns `true`. This is not a detailed format check, but `openFile` subsequently reads it successfully and validates the expected events.
2. **`orders=3`:** the `onEvent("demo.OrderPlaced", ...)` callback receives exactly three events of this type; the `StockWarning` alert is not miscounted in the orders list.
3. **`ids=[O-101, O-102, O-103]`:** `orderId` fields are read **after `start()` completes**, safely because `setReuse(false)` was called. The list is `sorted()` so it does not depend on display ordering across JFR batches.
4. **`total=450`:** the three `amount` fields are 120, 250, and 80; `getLong("amount")` returns numeric values for aggregation.
5. **`warnings=1`:** the second callback receives only the single `demo.StockWarning` event that was `commit()`ted.
6. **`warningSku=SKU-7`:** the warning event's `sku` field is read using `getString("sku")`.
7. **`closed=true`:** `onClose(...)` ran when the stream ended; `try-with-resources` also guarantees resource cleanup.

**On reproducibility:** the demo event data is deterministic and does not rely on counts of other internal JVM events. File size, timestamps, and additional JDK-collected events may vary by runtime, but callbacks select only **two application event types** and print their values. The program was compiled and run directly with `javac --release 17` to verify the 7 stdout lines above.

### 5.3. Why Does the Example Use `withThreshold(Duration.ZERO)`?

Custom JFR events can carry durations and event types have a threshold setting. `withThreshold(Duration.ZERO)` ensures the example does not drop **instant events** due to a threshold greater than 0. Whether an event type is actually recorded still depends on its enabled configuration, `Recording` lifecycle, and `commit()`. In the demo, both event types are explicitly enabled.

### 5.4. Why Does `finally` Delete the File Only in the Demo?

Because the file was created by `Files.createTempFile` **specifically for this test program**, `finally` can delete it after verification. For `.jfr` files captured from production incidents or used for auditing, **never delete them automatically** after analysis unless retention contracts permit it. File cleanup always depends on data ownership.

## 6. Critical Rule: `RecordedEvent` May Be Reused

The `EventStream` documentation explains that **by default, the same `RecordedEvent` object may be reused** to represent different events and passed across different callbacks.

**Error-prone** example:

```java
List<RecordedEvent> captured = new ArrayList<>();

try (EventStream stream = EventStream.openFile(file)) {
    stream.onEvent("demo.OrderPlaced", captured::add);
    stream.start();
}

// Unsafe if assuming each captured[i] is an independent object
// without configuring setReuse(false).
```

This is a **snippet** requiring appropriate imports and a `file` variable. Because objects can be reused, multiple list elements risk pointing to the same instance mutated to represent a later event. That can corrupt data when aggregating after callbacks finish.

**Fix 1 — disable reuse before starting:**

```java
stream.setReuse(false);
stream.onEvent("demo.OrderPlaced", captured::add);
stream.start();
```

`setReuse(false)` prevents the stream from reusing `RecordedEvent` in a way that corrupts data when retaining references outside callbacks. This is the approach used in the complete program.

**Fix 2 — do not retain `RecordedEvent`; extract data immediately inside the callback:**

```java
AtomicLong amountTotal = new AtomicLong();

stream.onEvent("demo.OrderPlaced", event ->
        amountTotal.addAndGet(event.getLong("amount")));
stream.start();

System.out.println(amountTotal.get());
```

Using `AtomicLong` here illustrates an accumulator usable inside a lambda; if processing **synchronously**, callbacks run on the thread calling `start()`, so simpler structures can also be used. When only extracting primitive or `String` values inside the callback, you do not need to disable reuse or store every event, saving memory on large files.

**Rule:** if a `RecordedEvent` object is used **after the callback completes**, ensure reuse is disabled. If processing **immediately inside the callback** and storing only extracted values, avoid keeping references to `RecordedEvent`.

## 7. `start()`, `startAsync()`, and File Stream Lifecycle

### 7.1. Synchronous `start()` — The Simplest Option When Reading Files

```java
try (EventStream stream = EventStream.openFile(file)) {
    stream.onEvent("demo.OrderPlaced", event -> {
        // Runs on the thread calling start().
    });
    stream.start();

    // Here, callbacks have been dispatched until the stream finished.
}
```

`start()` executes actions on the **current thread**, avoiding manual synchronization or waiting on another worker. For finite JFR files, this is the cleanest approach for offline analysis or batch processing. After reading the entire source, the stream ends and closes automatically.

### 7.2. `startAsync()` for Non-Blocking Processing on the Calling Thread

```java
try (EventStream stream = EventStream.openFile(file)) {
    stream.onEvent("demo.OrderPlaced", event -> {
        System.out.println(event.getString("orderId"));
    });

    stream.startAsync();
    stream.awaitTermination();
}
```

`startAsync()` invokes callbacks on another thread. **Do not** open a `try` block, call `startAsync()`, and immediately exit the `try` block if you want to read the whole file: `close()` can stop the stream before callbacks finish processing.

`awaitTermination()` waits until actions complete or the stream closes (or the waiting thread is interrupted). There is an `awaitTermination(Duration timeout)` overload, but the timeout only limits **waiting**, not a guarantee that all events have finished processing; account for timeouts in your design.

In applications using async processing:

- Collections/metrics shared with the callback thread must ensure **thread safety** and clear rules for reading after callbacks finish.
- `close()` does not guarantee all callbacks finish before the method returns if the stream is processing asynchronously.
- `onError` and `onClose` should also be designed to avoid long blocking, preventing unnecessary overhead and deadlocks.

### 7.3. `onClose`

```java
stream.onClose(() -> System.out.println("JFR stream closed"));
```

Registers an action when the stream closes due to finishing the file, being stopped, or an exception. This callback is useful for **cleaning up state/logging**, but does not mean business data has been committed to another system. On an already closed stream, the documentation notes that an `onClose` action registered afterward may run immediately on the calling thread.

## 8. `onError` and Exceptions: Do Not Swallow Errors Silently

A common mistake in file processing is using callbacks without visibility into dispatch errors:

```java
try (EventStream stream = EventStream.openFile(file)) {
    stream.onEvent("demo.OrderPlaced", event -> {
        String id = event.getString("orderId");
        // Process id...
    });
    stream.start();
}
```

If a callback throws an exception without `onError`, `EventStream` by default prints the exception and stack trace to **stderr** per the API contract. For an automated processing job, merely printing to stderr may not be enough to mark the job as failed.

The complete program registers:

```java
List<Throwable> errors = new ArrayList<>();

stream.onError(errors::add);
stream.start();

if (!errors.isEmpty()) {
    throw new IllegalStateException("JFR parse error", errors.get(0));
}
```

Because the demo uses synchronous `start()`, checking `errors` after `start()` finishes is straightforward. With `startAsync()`, ensure exception storage/transfer is **thread-safe**, and wait for termination before deciding job status.

**Important notes:**

- `openFile(file)` can throw `IOException` **immediately when opening**; errors at this step must be handled by the caller's `try/catch`—**do not expect `onError` to handle a stream that could not be created**.
- Errors occurring during dispatch/callbacks may be routed to `onError`.
- If `onError` itself throws an exception, the API documentation states that the resulting behavior is **undefined**; therefore, error handlers should be simple, reliable, and avoid throwing further errors.
- Do not expose raw stack traces or sensitive JFR contents to unauthorized users.

### 8.1. Distinguishing Errors from “No Events Found”

If the `onEvent("demo.OrderPlaced", ...)` callback never runs, it could be because:
- The file **does not contain** the `demo.OrderPlaced` event type at all.
- The **event name** was mistyped.
- The event was not enabled/committed during the recording phase.
- A time filter excluded events from the read range.
- The recording/file is not from the expected source.

Do not call receiving **0 events** an I/O error without other evidence. Verify event names from the file and recording configuration first.

## 9. Choosing the Right Reading Mode and Filters

### 9.1. Reading from the First Event by Default

`EventStream.openFile(file)` by default **starts at the first event in the file**. This differs from `EventStream.openRepository()`, which by default starts from the **next flushed event** in the monitored repository.

To read only a historical time window, configure before starting:

```java
try (EventStream stream = EventStream.openFile(file)) {
    stream.setStartTime(startInstant);
    stream.setEndTime(endInstant);

    stream.onEvent("demo.OrderPlaced", event -> {
        // Process only within the requested time window.
    });

    stream.start();
}
```

This is a **snippet** with `startInstant`/`endInstant` of type `java.time.Instant` already defined. The API constrains the stream's time range. `setStartTime` and `setEndTime` must be set **before `start()`**; calling them after the stream has started violates the API contract.

To choose an accurate time range, prefer timestamps corresponding to the JFR data (and time zones when displaying) rather than guessing file creation time. A single file may contain multiple chunks and events from different times.

### 9.2. `setOrdered(boolean)` and Ordering Limits

`EventStream` supports:

```java
stream.setOrdered(true);  // Sort events chronologically when desired.
stream.setOrdered(false); // Do not require sorting; may reduce overhead.
```

According to the API documentation, events are dispatched in **batches**, sorted within the same batch by **end time** when ordering is enabled. **Strict chronological order across all batches is not guaranteed**, because an event in a later batch may still have an end time earlier than an event dispatched in a previous batch.

Therefore:

- If aggregated output requires deterministic ordering, collect the **needed values** and sort them during aggregation when appropriate.
- Do not infer that one business transaction “happened first” merely because its callback arrived first, especially across multiple threads, chunks, clocks, or varying event durations.
- In the demo, `ids.sorted()` is used to ensure stable output rather than relying on arbitrary dispatch order of events in the file.

### 9.3. `onFlush(Runnable)` and `onMetadata(Consumer)`

`onFlush(...)` registers an action when **a batch of events** is flushed. It can be used to push aggregated statistics to another system per batch. **Do not** confuse the flush callback with a signal that the entire file has finished processing; a file can have many batches.

`onMetadata(...)` (available since Java 16, supported in Java 17+) receives metadata for newly encountered event types. It is useful when you do not know all event names upfront or want to dynamically register `onEvent` based on `EventType.getName()` and patterns. You do not need the metadata callback for a simple demo with two known event names.

Illustrative example:

```java
stream.onMetadata(meta -> {
    meta.getAddedEventTypes().stream()
            .map(jdk.jfr.EventType::getName)
            .filter(name -> name.startsWith("demo."))
            .forEach(name ->
                    stream.onEvent(name, event -> {
                        // Process application event.
                    }));
});
```

This is a **sample snippet within the scope of a `stream` variable**, requires JDK 17+, and should only be used when dynamic event-type discovery is genuinely needed. According to the documentation, register `onMetadata` before starting; when event-type metadata arrives, JFR guarantees the type is reported before the actual event. Registering names dynamically avoids reading/dispatching unwanted types.

## 10. Comparing `openFile` with Other JFR APIs

| API | Source | Processing Model | Suitable Use Case |
| --- | --- | --- | --- |
| `EventStream.openFile(Path)` | **Recorded `.jfr` file** | Register callbacks and `start`/`startAsync` | File analysis by event type, conditional processing, or streaming aggregation |
| `RecordingFile` / `readAllEvents` | `.jfr` file | Read events one by one or build a list of all events | Simple offline analysis needing random/full access on small datasets |
| `EventStream.openRepository()` | Current JVM's on-disk JFR repository | Monitor flushed events, usually from the next event | Streaming events from a repository rather than a fixed file snapshot |
| `RecordingStream` | Recording created and monitored by the app | Configure recording + continuously consume events | Observing a running Java process in streaming mode |
| `jfr print` (JDK command-line tool) | `.jfr` file | Print data to terminal/file | Quick file inspection without writing code |

If you want to read a file and **only count or aggregate a few event types**, `EventStream.openFile` is often convenient because callbacks let you process inline without keeping all events in memory.

If you want to load all events of a **small file** into a list to use the Java Stream API, you can do:

```java
List<RecordedEvent> events =
        RecordingFile.readAllEvents(file);
```

This is a **snippet** requiring imports for `jdk.jfr.consumer.RecordingFile`, `RecordedEvent`, `List`, and a `Path file`. `readAllEvents` stores events in memory, so consider file size carefully for very large files. If you only need sequential iteration without callbacks, you can use `RecordingFile` with `hasMoreEvents()`/`readEvent()`.

**Do not confuse them:** `EventStream.openFile` reads a **single source file**; it is not the default way to continuously tail/subscribe to new JVM events. For live streaming, see `RecordingStream` or `openRepository` depending on the situation.

## 11. Performance, Safety, and Handling Large Files

### 11.1. Avoid Holding All Events in RAM

The demo stores a few `RecordedEvent` instances to illustrate `setReuse(false)`. In an application reading millions of events, prefer:

```java
LongAdder total = new LongAdder();

try (EventStream stream = EventStream.openFile(file)) {
    stream.onEvent("demo.OrderPlaced", event ->
            total.add(event.getLong("amount")));

    stream.start();
}

System.out.println(total.sum());
```

This is a **snippet requiring `import java.util.concurrent.atomic.LongAdder`**. This technique stores only the computed sum rather than every event. If using mutable structures with `startAsync()`, plan synchronization and wait for completion before using results.

### 11.2. Callbacks Should Be Short and Predictable

Callbacks execute within EventStream's dispatch lifecycle. Heavy processing, slow I/O, or long-held locks can increase file-reading duration and impede dispatch progress.

In practice, you can:
- Perform only lightweight filtering/counting/aggregation directly in the callback.
- Forward extracted data to a **bounded** worker/queue if heavy processing is required.
- Have a mechanism to report errors or cancel on downstream failure; do not lose errors inside `onError`.

### 11.3. Open Only Trusted JFR Files

The `openFile(Path)` Javadoc clearly states to **open recording files only from trusted sources**. `.jfr` files are structured binary data; do not unconditionally feed arbitrary uploaded files from untrusted users into sensitive analysis systems.

If user-supplied files must be processed, enforce source controls, size limits, compute resource limits, processing timeouts, and proper file permissions. Do not rely on the `.jfr` extension to determine whether a file is safe.

JFR files can contain class/method names, paths, stack traces, thread details, and custom fields written by applications. Protect access to these files and avoid inadvertently writing secrets into JFR events or logs while reading.

## 12. Common Mistakes

### Mistake A — Forgetting `start()`

```java
try (EventStream stream = EventStream.openFile(file)) {
    stream.onEvent("demo.OrderPlaced", event -> System.out.println(event));
    // Forgot stream.start();
}
```

No callbacks are dispatched because the stream was never started. You must call `start()` or `startAsync()`.

### Mistake B — Calling `startAsync()` and Immediately Exiting `try`

```java
try (EventStream stream = EventStream.openFile(file)) {
    stream.onEvent("demo.OrderPlaced", event -> doWork(event));
    stream.startAsync();
} // Closes the stream, potentially before reading everything.
```

`doWork` is a placeholder method name. Fix this with `stream.awaitTermination()` or an explicit async lifecycle design before closing. If using a timeout, add a mechanism to detect incomplete processing.

### Mistake C — Registering the Wrong Event Name

`onEvent("OrderPlaced", ...)` is not equivalent to `onEvent("demo.OrderPlaced", ...)` when `@Name` declares the latter. Use the actual `EventType.getName()` present in the file.

### Mistake D — Storing `RecordedEvent` and Forgetting `setReuse(false)`

A single object may be reused across multiple events; a stored list of objects may not reflect per-event data as expected. Fix by calling `stream.setReuse(false)` before starting, or extracting immutable/primitive values directly in the callback.

### Mistake E — Confusing `EventStream` with `Stream<RecordedEvent>`

You cannot directly call `EventStream.openFile(file).filter(...)` because it is not a `java.util.stream.Stream`. Use `onEvent` for callback-based processing, or `RecordingFile.readAllEvents(file).stream()` if you want the Java Stream API and the file is small enough.

### Mistake F — Holding the Entire File in RAM When Only a Sum Is Needed

Avoid defaulting to `readAllEvents` or adding every `RecordedEvent` to a list for large files. Use callbacks to accumulate statistics, then retain only the needed results.

### Mistake G — Assuming Every JVM Event Type Is Inside the File

An event type is recorded only if the recording enabled it, events occurred, and they passed settings such as threshold. `openFile` **does not create data** when the file lacks the events being observed.

### Mistake H — Ignoring `onError` or Letting the Handler Throw Again

Without `onError`, callback errors may simply be printed to stderr. The error handler should be simple, mark job status as failed, and avoid throwing new exceptions inside the handler itself since API behavior is undefined in that case.

### Mistake I — Treating `setOrdered(true)` as Guaranteeing Absolute Chronological Order Across All Events

Per the Javadoc, ordering is guaranteed within each batch, not necessarily globally across batches. If output requires deterministic order, sort the extracted data by the appropriate criteria.

### Mistake J — Opening the Wrong File or an Incomplete File

A nonexistent, truncated, invalid, or actively modified file can cause I/O or format errors. Ensure the file comes from a completed recording with read permissions; in multi-process applications, use safe file handoff rather than reading a file still being exported.

### Mistake K — Deleting Production Files by Copying Demo Cleanup

`Files.deleteIfExists(file)` in the standalone program only deletes the **temporary file created by the demo itself**. When reading diagnostic files managed by others, delete or move them only when authorized and after retention requirements are met.

## 13. Self-Check Exercises

**Question 1.** How does `openFile(Path)` differ from `openRepository()` regarding the default starting point?

**Answer:** `openFile` starts by default from the **first event in the file**, whereas `openRepository` monitors the **next** events flushed in the repository by default.

**Question 2.** Is `onEvent("demo.OrderPlaced", ...)` invoked for an event named `demo.StockWarning`?

**Answer:** No. A named callback receives only events matching that **event name**. To receive both, register two callbacks or use the general `onEvent(Consumer)`.

**Question 3.** Why is `stream.setReuse(false)` important when storing `RecordedEvent` into a list?

**Answer:** Because by default the object may be reused, making it unsafe to retain references after the callback. Disabling reuse preserves independent event instances for later processing.

**Question 4.** How do `start()` and `startAsync()` differ?

**Answer:** `start()` processes callbacks on the calling thread, while `startAsync()` processes them on a separate thread. With async, you typically need `awaitTermination()` before concluding the file has been fully read and closing the stream.

**Question 5.** If you only want to read events within a specific time range, where do you configure those settings?

**Answer:** Call `setStartTime(Instant)` and `setEndTime(Instant)` **before `start()`**, then register callbacks and begin reading.

**Question 6.** In the demo, why is `orders.size() == 3` even though the total number of events in the file may be greater than 4?

**Answer:** The demo may also record built-in JVM JFR events. The `demo.OrderPlaced` callback receives only events with that name, independent of unrelated event types.

**Question 7.** If `event.getString("orderId")` reports that the field does not exist, what should you do?

**Answer:** Check `event.getEventType().getName()` and `event.hasField("orderId")` metadata, verifying against the actual event schema. Do not assume field names from Java classes that were not recorded in the file.

**Question 8.** Why should `try-with-resources` be used with `openFile`?

**Answer:** `EventStream` is `AutoCloseable`; closing the stream releases processing resources. Reaching the end of a file normally closes it automatically, but `try` keeps cleanup safe on exceptions or early stops.

**Question 9.** Why should callbacks aggregate primitive values instead of storing every `RecordedEvent` for very large files?

**Answer:** To reduce memory consumption and avoid disabling reuse or retaining millions of objects; it is also easier to bound and process results. When detailed analysis of every event is genuinely required, design an appropriate storage or streaming strategy.

## 14. Checklist for Using `openFile` in Real Applications

- [ ] Verify the JFR file is valid and comes from a **trusted source**; enforce permissions and size policies.
- [ ] Choose `EventStream.openFile` when reading an **already recorded file**, rather than confusing it with `openRepository` or `RecordingStream` for live data.
- [ ] Open with `try (EventStream stream = EventStream.openFile(file))` for resource management.
- [ ] Register `onEvent(...)` and `onError(...)` callbacks **before `start`**.
- [ ] If the event name is known, use `onEvent("event.name", callback)`; obtain the actual name from `@Name`/`EventType.getName()`.
- [ ] Use `RecordedEvent.getString/getLong/getDuration/...` matching the schema; verify fields on events across JDK versions.
- [ ] If retaining `RecordedEvent` across callbacks, set `setReuse(false)`; if only aggregating, prefer extracting primitive/immutable values inside the callback.
- [ ] Use `start()` for synchronous file processing; with `startAsync()`, wait for completion and design thread safety before closing.
- [ ] When time bounds are needed, configure `setStartTime`/`setEndTime` before starting.
- [ ] Do not assume strict ordering across all batches; sort output data if ordering has business meaning.
- [ ] Check errors in `onError` as well as exceptions from `openFile`; do not ignore errors merely because callbacks were registered.
- [ ] Do not assume the file contains every event type; verify recording settings and that events were actually committed.
- [ ] Close the stream, handle files according to ownership, and do not delete others' files without authorization.
- [ ] For large files, use incremental processing instead of loading all events into RAM by default.

## 15. Applicable Official API Documentation

1. [Oracle Java SE 26 — EventStream](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): `openFile`, `onEvent`, `start/startAsync`, `awaitTermination`, `setReuse`, `setOrdered`, `onError`, and JFR file security.
2. [Oracle Java SE 17 — EventStream](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): Java 17 compatibility, `onMetadata` since Java 16, and callback/stream behavior.
3. [Oracle Java SE 17 — Recording](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Recording.html): event collection, `enable`, `start/stop`, and `dump(Path)`.
4. [Oracle Java SE 17 — RecordedEvent](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): `getEventType`, `getDuration`, `getStartTime`, `getEndTime`, and stack traces.
5. [Oracle Java SE 17 — RecordingFile](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading events individually or via `readAllEvents` from a JFR file.
6. [Oracle Java SE 17 — RecordedObject](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html): `getString`, `getLong`, `hasField`, and typed field access.
7. [OpenJDK — JEP 349: JFR Event Streaming](https://openjdk.org/jeps/349): added JFR event streaming via API in JDK 14.