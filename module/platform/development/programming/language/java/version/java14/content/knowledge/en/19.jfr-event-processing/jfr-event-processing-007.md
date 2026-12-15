# `onFlush`, `onError`, `onClose`, and Unregistering Callbacks in `EventStream` (Java 14+)

> **Objective:** know when to use `onFlush(Runnable)` to handle completion of a JFR batch, `onError(Consumer<Throwable>)` to centralize error handling, `onClose(Runnable)` to react when a stream closes, and `remove(Object)` to unregister one or more registrations. Clearly distinguish these callbacks from `onEvent(...)`, understand the `start`/`startAsync`/`close` lifecycle, and avoid false assumptions about threads, ordering, and invocation counts. The `jdk.jfr.consumer.EventStream` API is an official feature since Java 14 and remains supported in current JDKs; examples run on JDK 17+.

## 1. Context: Processing JFR Events with `EventStream`

**Java Flight Recorder (JFR)** records JVM activity as events with types, timestamps, and attributes. The `jdk.jfr.consumer.EventStream` interface represents a stream that reads those events and dispatches them to registered callbacks.

An `EventStream` can be created from a `.jfr` recording file using `EventStream.openFile(path)`, or read from a JFR repository via `EventStream.openRepository()` / `openRepository(path)`. `RecordingStream` (in the same package) implements `EventStream` and also manages creating a recording. The four methods in the title belong to the **`EventStream` interface**, so corresponding stream implementations support them.

A stream typically goes through this lifecycle:

1. **Open the source** and create an `EventStream` instance.
2. **Register actions**: `onEvent` to receive data, `onFlush` to aggregate/push results after each batch, `onError` to receive errors, `onClose` to clean up state or signal completion.
3. **Start processing**: `start()` processes synchronously on the calling thread; `startAsync()` processes on a separate thread.
4. **Monitor and finish**: when the source ends or `close()` is called, the stream enters closing; release resources via `try-with-resources` where appropriate.

Registering callbacks **does not automatically start the stream**. You must call `start()` or `startAsync()`. In a multithreaded application, prepare callbacks and related state before starting processing; do not rely on registering callbacks after starting to catch every event in time.

### API Signature Table

| Method | Callback type | Purpose / timing |
|---|---|---|
| `onEvent(Consumer<RecordedEvent>)` | `Consumer<RecordedEvent>` | Receives events in the stream |
| `onEvent(String, Consumer<RecordedEvent>)` | `Consumer<RecordedEvent>` | Receives only events matching **event name** |
| `onFlush(Runnable)` | `Runnable` | Invoked **after the stream is flushed**, at batch boundaries |
| `onError(Consumer<Throwable>)` | `Consumer<Throwable>` | Handles exceptions occurring during streaming / callbacks |
| `onClose(Runnable)` | `Runnable` | Executes an action when the stream closes |
| `remove(Object action)` | The exact callback object previously registered | Unregisters; returns `true` if found and removed at least once |

These methods **do not return a subscription handle**. To remove a callback, the application must **keep the exact `Runnable` or `Consumer` instance** that was registered and pass it to `remove`. `remove` is a single general method, not separately named `removeEvent`/`removeFlush` methods.

## 2. `onFlush(Runnable)`: Knowing When a Batch Has Been Delivered

JFR delivers data in **batches**. Once the current batch has been processed through event callbacks, `EventStream.onFlush(Runnable)` lets an action run after the stream is flushed.

```java
import java.util.concurrent.atomic.AtomicLong;
import jdk.jfr.consumer.EventStream;

AtomicLong count = new AtomicLong();

try (EventStream stream = EventStream.openFile(file)) {
    stream.onEvent("demo.Callback", event -> count.incrementAndGet());
    stream.onFlush(() -> {
        System.out.println("events processed so far: " + count.get());
    });
    stream.start();
}
```

This is a **snippet** inside a method that has a `Path file` variable pointing to a valid JFR file and handles `IOException`; event `demo.Callback` must exist in the file to receive data. Its purpose is to demonstrate receiving a **flush/batch signal**, not to promise a specific stdout count or number of invocations.

**What may be inferred:**

- After `onEvent` processes the events in a batch, `onFlush` provides a convenient point to **push aggregated metrics**, update buffers, write reports, or signal new data.
- Per the Javadoc, events **within the same batch** are sorted by end time; different batches have no global ordering guarantee. If order does not matter, `setOrdered(false)` can reduce sorting overhead.
- A single flush does not necessarily contain exactly one event; nor is every event guaranteed to be followed by its own `onFlush`.
- `onFlush` is **not** a command saying "flush the JFR system immediately right now," not a periodic timer every N milliseconds, and not equivalent to Java I/O's `OutputStream.flush()`.
- Running the flush callback **does not by itself prove** application data was successfully written to a database, sent over the network, or committed to another system. Those mechanisms have their own contracts.

A design example: each `onEvent` updates in-memory counters/aggregates, and `onFlush` takes a snapshot and pushes it to a metrics backend. When using `startAsync()`, data may also be read by other business threads; manage synchronization or use thread-safe primitives such as `AtomicLong` and `ConcurrentHashMap` appropriately.

**Note on `RecordedEvent`:** `EventStream` may reuse the same `RecordedEvent` object across multiple events depending on `setReuse(boolean)`. If you need to keep event objects **after the callback ends**, set `setReuse(false)` before starting, or extract only immutable data like `String`/`long` and store those. Do not casually store `RecordedEvent` references in a list used in `onFlush` and assume each entry still represents a distinct event.

## 3. `onError(Consumer<Throwable>)`: Receiving Errors Properly

`onError` accepts a `Consumer<Throwable>`. The Javadoc states explicitly: if **no error action is registered**, the stream prints the exception's stack trace to **standard error (`stderr`)**. If an `onError` handler is registered, the registered action **replaces this default behavior**.

```java
stream.onError(error -> {
    System.err.println(
        "JFR stream error: " + error.getClass().getSimpleName());
});
```

This is a **snippet** with an `EventStream stream` variable; the example only prints the exception type, whereas real error handling can use logging governed by data-protection policies. The `onError` method does not mean all exceptions will be **swallowed and the stream guaranteed to continue**. Continuation or termination depends on the error type and stream state.

**Rule for multiple error actions:** per the Javadoc, multiple `onError` actions run **in registration order**. Because registering a handler replaces the default behavior, if you want diagnostic details, your own handler must log them properly; do not assume stack traces will still appear on stderr automatically.

**Special limitation:** if **an `onError` callback itself throws an exception**, the documentation states the resulting behavior is **undefined**. Therefore, error handlers must be simple, avoid throwing new exceptions, avoid operations prone to deadlock, and include a fallback if logging fails. Do not add `throw error` inside a consumer without understanding how it affects the stream.

### Errors thrown from `onEvent` itself

When an `onEvent` callback throws `IllegalStateException`, the stream may forward that exception to the registered `onError` handler. In the verification program in section 8, two custom events cause the handler to throw intentionally, and `onError` records two `IllegalStateException` instances when running on OpenJDK 24.

This separates two aspects: the **data callback** can fail due to user logic; the **error-handling callback** observes that failure. This is a controlled test example, not a recommendation to intentionally throw exceptions to control JFR flow in production.

### Why should you not print all errors directly to users?

A `Throwable` can contain system details: file paths, class names, stack traces, thread information, or even payload data. Internal logs must redact secrets, enforce rate/volume limits, and never expose raw stack traces to public UIs. For fatal errors, implement an exit or stream-restart policy in a management layer rather than looping forever on the same failure.

## 4. `onClose(Runnable)`: Stream Termination Signal

`onClose` registers a `Runnable` invoked when the stream closes. A stream can close because:

- Code manually calls `close()` or exits a `try-with-resources` block.
- A file stream reaches the end of its source and terminates naturally.
- Stop conditions or exceptions occur during streaming, or the monitored JVM source terminates.

```java
stream.onClose(() -> {
    System.out.println("JFR stream closed");
});
```

**Important point in the Javadoc:** if the stream **is already closed before registering `onClose`**, the action is executed **immediately on the thread calling `onClose`**.

```java
try (EventStream stream = EventStream.openFile(file)) {
    stream.close();
    stream.onClose(() -> System.out.println("already closed"));
}
```

This is a snippet with a valid file. Printing `already closed` occurs immediately during the `onClose` call because the stream is already closed, not as a registration waiting for the future.

**Do not treat `onClose` as a command to automatically tear down all external resources** such as database connections, HTTP clients, or application-created executors. The action should release resources **owned by the application** according to the proper lifecycle and be safe if invoked again. In JDK 24 testing, do not draw assertions from an **exact invocation count of `onClose`** across a `start()` + `try-with-resources` sequence: the example in section 8 only checks that the close callback **occurred**.

### `close()` does not mean "all callbacks have finished"

Per the Javadoc, `EventStream.close()` releases resources and requests stopping processing, yet **does NOT guarantee that all registered actions have completed before `close()` returns**. With async processing, a callback may still be running or another loop iteration may be winding down.

`awaitTermination()` and `awaitTermination(Duration)` let the control thread wait according to the API contract. The specification defines waiting until actions finish, the stream is closed, or the thread is interrupted (or timeout expires), whichever comes first. Do not turn it into an absolute promise that **all side effects outside JFR have completed**. When exact acknowledgment is required, use application synchronization primitives such as `CountDownLatch`, `CompletableFuture`, or queues with completion signals.

**Avoid cross-locking:** do not hold an application lock while calling `close()`/`awaitTermination()` if a callback must acquire that very lock to finish.

## 5. `remove(Object)`: Unregistering Registered Callbacks

Signature:

```java
boolean remove(Object action)
```

`remove` unregisters an action from the stream. The Javadoc specifies:

1. Pass **the exact callback object** previously registered, not an event name or a new lambda even if it has identical code.
2. If the action object was registered **multiple times**, `remove` removes **all registrations** of it.
3. Returns `true` if a registered action was actually removed, `false` if no matching action was found to remove.
4. `action` must not be `null`.
5. Applies to callbacks registered via `onEvent`, `onFlush`, `onError`, and `onClose` as listed in the API's "See Also" section.

### Right: keep the callback reference to remove it

```java
import java.util.function.Consumer;
import jdk.jfr.consumer.RecordedEvent;

Consumer<RecordedEvent> listener = event ->
    System.out.println(event.getEventType().getName());

stream.onEvent("jdk.CPULoad", listener);
stream.onEvent("jdk.CPULoad", listener);

boolean removed = stream.remove(listener); // true if both registrations were present.
boolean again = stream.remove(listener);   // false since all were removed.
```

This is a snippet inside a method with an `EventStream stream` and appropriate imports. Registering the **same object** twice with `onEvent` is intentional to demonstrate the remove-all rule.

**Wrong:** calling `stream.remove(event -> System.out.println(...))` with a new lambda. `remove` matches by object; a new lambda expression typically produces a different object instance from the registered callback, so it will not unregister the old action.

**Difference between removing and closing the stream:**

- `remove(listener)` only stops calling that callback on future dispatches; the stream and other callbacks can keep running.
- `close()` requests stopping the **entire stream** and releasing stream resources.
- `remove` is **not** a way to disable a recording or turn off an event type in JFR. If you only want to stop recording an event while using `RecordingStream`, use the `disable(...)` API or recording configuration.
- Once a callback has already started executing on the processing thread, `remove` should not be treated as a mechanism to **immediately cancel an in-flight task**. Use application-level cancellation and synchronization if stronger guarantees are needed.

### Removing `onFlush`, `onError`, and `onClose` callbacks

The mechanism is identical as long as you retain the exact reference:

```java
Runnable flushAction = () -> System.out.println("flushed");
Runnable closeAction = () -> System.out.println("closed");
Consumer<Throwable> errorAction = error ->
    System.err.println(error.getClass().getName());

stream.onFlush(flushAction);
stream.onClose(closeAction);
stream.onError(errorAction);

stream.remove(flushAction);
stream.remove(errorAction);
// closeAction remains registered.
```

This is a **snippet** inside a method with variable `stream`; add the corresponding imports. Removing all `onError` handlers means subsequent errors may fall back to the default behavior of printing stack traces to `stderr`, depending on stream state. Removing an `onClose` handler prevents that action from receiving close notifications in future dispatches, without altering whether the stream actually closes.

**Caution with late registration:** the Javadoc permits `onClose` to run immediately if the stream is already closed, so calling `remove(closeAction)` afterward cannot "undo" the action that already ran. To avoid surprises, register lifecycle callbacks **before starting**.

## 6. Notes on Callback Ordering and Concurrency

Some semantics are well defined by the API, while others must not be assumed:

| Topic | What you CAN rely on | What you must NOT assume |
|---|---|---|
| Events in a batch | Events are sorted by end time within a batch by default | Different batches always form a global chronological order |
| `onFlush` | Runs after a flush/batch | Exactly one flush per event, or flushes on a fixed timer |
| Multiple `onError` actions | Run in **registration order** | Exceptions thrown by `onError` have defined behavior |
| `onClose` after already closed | Runs immediately on the thread calling `onClose` | Always waits on a separate future thread |
| `close()` | Releases resources and stops the stream | Returns only after all actions are guaranteed finished |
| `remove` | Removes all registrations of that action object | Instantly cancels a callback currently executing on another thread |
| `start()` | Processes on the calling thread | Suitable for running indefinitely on a UI/HTTP request thread |
| `startAsync()` | Processes on a separate thread | Callbacks may freely mutate unsynchronized shared state |

For example, with `startAsync`: a callback can run on the streaming thread while another thread calls `stream.remove(...)` or `stream.close()`. If both mutate a plain `ArrayList` or map, there is a data race risk. Use `AtomicInteger`, `ConcurrentLinkedQueue`, `ConcurrentHashMap`, or proper synchronization, and design lifecycle callbacks to be **idempotent**.

Do not invoke long-blocking operations from `onFlush`, `onError`, or `onClose` if they block the thread delivering events. For logging or network transmission, consider enqueuing tasks to an application worker and managing acknowledgment explicitly.

## 7. Testing Behavior with a Fixed JFR File

To test `onFlush/onError/onClose/remove`, **reading a `.jfr` file with controlled data** is more deterministic than depending on how many system events appear during a brief window.

In the program in section 8:

1. Define a custom event named `demo.Callback` with a `label` field.
2. Create a `Recording`, enable this event, commit `one` and `two`, and `dump` to a `.jfr` file.
3. Open `EventStream.openFile(file)`, register the **same callback** twice, call `remove` to unregister it, and register another callback to receive events.
4. Register `onFlush`, `onClose`, and `onError`, then call `start()` to process the file synchronously.
5. Open the file a second time; the event handler intentionally throws `IllegalStateException` to confirm `onError` receives errors in the verification environment.
6. Open a third time, call `close()` first, and then register `onClose` to verify immediate execution.

The program tracks `flushes`/`closes` counts but only prints **`> 0`** so callback counts are not turned into fixed constants expected across all runtimes. The labels `one` and `two` are sorted before printing for deterministic output; do not use this result to infer global JFR ordering.

## 8. Complete Java 17+ Program and Verified Stdout

Create file **`EventStreamCallbacksDemo.java`** with the following code:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Consumer;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.EventStream;
import jdk.jfr.consumer.RecordedEvent;

public class EventStreamCallbacksDemo {
    @Name("demo.Callback")
    static class Probe extends Event {
        String label;
        Probe(String label) { this.label = label; }
    }

    static void emit(String label) {
        new Probe(label).commit();
    }

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("callback-demo-", ".jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.enable(Probe.class).withoutThreshold();
                recording.start();
                emit("one");
                emit("two");
                recording.stop();
                recording.dump(file);
            }

            List<String> seen = new ArrayList<>();
            AtomicInteger removedCalls = new AtomicInteger();
            AtomicInteger flushes = new AtomicInteger();
            AtomicInteger closes = new AtomicInteger();
            List<String> unexpectedErrors = new ArrayList<>();
            Consumer<RecordedEvent> removed =
                event -> removedCalls.incrementAndGet();
            Consumer<RecordedEvent> kept =
                event -> seen.add(event.getString("label"));
            boolean firstRemove;
            boolean secondRemove;

            try (EventStream stream = EventStream.openFile(file)) {
                stream.onEvent("demo.Callback", removed);
                stream.onEvent("demo.Callback", removed);
                stream.onEvent("demo.Callback", kept);
                firstRemove = stream.remove(removed);
                secondRemove = stream.remove(removed);
                stream.onFlush(() -> flushes.incrementAndGet());
                stream.onClose(() -> closes.incrementAndGet());
                stream.onError(error ->
                    unexpectedErrors.add(error.getClass().getSimpleName()));
                stream.start();
            }

            Collections.sort(seen);
            System.out.println("seen=" + seen);
            System.out.println("removedCalls=" + removedCalls.get());
            System.out.println("removeFirst=" + firstRemove);
            System.out.println("removeAgain=" + secondRemove);
            System.out.println("flushOccurred=" + (flushes.get() > 0));
            System.out.println("closeObserved=" + (closes.get() > 0));
            System.out.println("unexpectedErrors=" + unexpectedErrors);

            List<String> errors = new ArrayList<>();
            try (EventStream stream = EventStream.openFile(file)) {
                stream.onError(error ->
                    errors.add(error.getClass().getSimpleName()));
                stream.onEvent("demo.Callback", event -> {
                    throw new IllegalStateException("demo handler failure");
                });
                stream.start();
            }
            System.out.println("handledErrors=" + errors);

            final boolean[] immediateClose = {false};
            try (EventStream stream = EventStream.openFile(file)) {
                stream.close();
                stream.onClose(() -> immediateClose[0] = true);
            }
            System.out.println("lateCloseAction=" + immediateClose[0]);
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

Compile and run with **JDK 17+ having the `jdk.jfr` module**, no preview flags needed:

```bash
javac -encoding UTF-8 EventStreamCallbacksDemo.java
java EventStreamCallbacksDemo
```

**Exact stdout verified on OpenJDK 24:**

```text
seen=[one, two]
removedCalls=0
removeFirst=true
removeAgain=false
flushOccurred=true
closeObserved=true
unexpectedErrors=[]
handledErrors=[IllegalStateException, IllegalStateException]
lateCloseAction=true
```

**Interpreting results strictly per contract and limitations:**

- `seen=[one, two]`: the retained callback read the two custom events in the file; the list is sorted before printing.
- `removedCalls=0`: the callback registered twice was removed via `remove` before `start`, so it was never invoked.
- `removeFirst=true`, `removeAgain=false`: the first call removed all registrations of the same callback object; the second found no remaining action.
- `flushOccurred=true`: the stream triggered a flush callback; the specific flush count is not used as an assertion.
- `closeObserved=true`: at least one close callback ran; do not assert the close callback always runs exactly once.
- `unexpectedErrors=[]`: the normal file stream raised no errors for the error consumer during the run.
- `handledErrors=[IllegalStateException, IllegalStateException]`: two event handler invocations intentionally threw on the test JDK, and `onError` received both corresponding exceptions.
- `lateCloseAction=true`: `onClose` was registered **after** closing the stream, so it executed immediately per the Javadoc.

**Do not test "number of flushes" or "number of closes" against a made-up constant.** For CI across different JDKs, write assertions on specified API behaviors (such as `remove` returning true/false, or `onClose` running when registered after closing) and use timeouts/synchronization latches for async events.

## 9. Common Mistakes and Fixes

| Error/symptom | Cause | Fix |
|---|---|---|
| `onEvent` callback does not run | Forgot `start()`/`startAsync()`, event absent from file, or event not enabled | Check source, register before start, and ensure event is recorded |
| Expecting `onFlush` to run after **every** event | JFR processes data in batches | Use `onEvent` per event; `onFlush` for post-batch aggregation |
| Expecting `onFlush` to force-flush to disk/network | It is a **notification** callback, not an arbitrary I/O flush command | Call appropriate I/O APIs inside the action if needed, with error handling |
| Registering `onError` and no longer seeing stderr on exceptions | The error action **replaced the default** stack trace printing | Log appropriately inside the handler |
| Error handler itself throws an exception | Javadoc states behavior is undefined | Keep handler simple, handle internal logging errors, do not rethrow |
| Calling `remove(e -> ...)` with a new lambda | Not the original callback object | Store the callback in a variable and pass the **same reference** |
| Calling `remove` once yet seeing another identical-looking callback still run | Separate lambda/object instances were registered individually | Remove each specific object; duplicate registrations of one object are all removed together |
| Registering `onClose` after stream closes and action runs immediately | Behavior **specified by documentation** | Register before start or make the action safe to run immediately |
| Assuming `close()` waits for all tasks to finish | Javadoc makes no such guarantee | Use appropriate application acknowledgment/synchronization mechanisms |
| Storing `RecordedEvent` past callback and reading wrong data | Event objects may be reused | `setReuse(false)` when retaining events, or store copies of needed values |
| `ArrayList` accessed concurrently from callback and control thread | `startAsync` uses a separate thread | Use synchronized data structures or thread-confined ownership |
| Confusing unregistering a callback with disabling recording | `remove` only changes action registration | Use JFR configuration APIs if you want to disable an event |

## 10. Production Deployment Checklist

1. Open the right JFR source: `openFile`, `openRepository`, or `RecordingStream` as needed.
2. Register `onEvent`, `onFlush`, `onError`, and `onClose` **before starting**; understand the purpose of each.
3. Use `onFlush` for post-batch processing, without assuming it is a timer or fires once per event.
4. Error handlers provide useful logs and throw no new errors; design a retry/stop policy in the stream management layer.
5. Close handlers are safe when run immediately and do not depend on a fixed call count; clean up application-owned resources.
6. Retain exact `Consumer`/`Runnable` references if planning to `remove`; check the boolean result and handle concurrency properly.
7. Handle async streams with thread-safe state; never block callbacks indefinitely.
8. If keeping events beyond callbacks, use `setReuse(false)` or extract needed data.
9. Manage `try-with-resources` and lifecycle; do not treat `close()` as a barrier for all side effects.
10. Test with custom events / `.jfr` files containing known data, without relying on random JVM event counts.
11. Protect logs and JFR data containing infrastructure details or sensitive information; use only modern JDK APIs.

## Official Documentation

- Oracle Java SE 26 API, `jdk.jfr.consumer.EventStream` — `onFlush`, `onError`, `onClose`, `remove`, and `close`: https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html
- Oracle Java SE 17 API, `EventStream` — API signatures, callback lifecycle, and registration rules: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html
- Oracle Java SE 25 API, `EventStream` — batches, sorting, event object reuse: https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html
- Oracle Java SE 17 API, `RecordingStream`: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html
- Oracle Java SE 17 API, `Recording` — enabling events and dumping JFR files: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Recording.html
- Oracle Java SE 17 API, `RecordedEvent`: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html