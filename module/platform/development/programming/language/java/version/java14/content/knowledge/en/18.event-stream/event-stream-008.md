# Handling Data Source Completion or I/O Errors with JFR EventStream

## 1. Problem to Solve

`jdk.jfr.consumer.EventStream` allows a Java program to process a **Java Flight Recorder (JFR) event stream** through callbacks. A stream can read from a completed `.jfr` recording file or monitor a **JFR repository** where new events continue to arrive. When building a real consumer, beyond reading `onEvent(...)`, you must answer three questions:

1. **Source finishes normally:** Once the end of a file is reached, how does the program know the stream closed and finish its aggregation?
2. **Source fails to open or hits an I/O error:** Does the error happen during `openFile(...)`, during processing, or inside a callback? How should it be caught and reported?
3. **Explicit stop or abnormal termination:** How do `close()`, `onClose(...)`, `startAsync()`, and `awaitTermination(...)` work together so threads do not hang or falsely report success?

This is not merely a syntax question. An incident-analysis consumer may miss data because a file is corrupt, incomplete, the process was stopped, or a callback threw an exception; if every case is reported as “finished reading successfully,” summary metrics can be misleading.

**Currency:** JFR Event Streaming was officially introduced in **Java 14 (JEP 349)**. `EventStream` belongs to module `jdk.jfr`, package `jdk.jfr.consumer`, and remains available in modern JDKs. The examples here use **Java 17+**, standard supported APIs, **without preview APIs or deprecated JFR setups**.

Goals after this lesson:
- Distinguish **normal EOF**, **stream closing**, **I/O error**, and **callback error**.
- Use `onEvent`, `onClose`, `onError`, `start`, `startAsync`, `awaitTermination`, and `close` properly.
- Catch `IOException` when opening the source **directly around `openFile(...)`**, rather than relying solely on `onError`.
- Record processing status honestly, especially when running asynchronously.
- Run a program that creates a JFR file, reads it completely, tests a missing file, simulates a callback error, and verifies stream closure.

## 2. Choosing the Right Source Type: File, Repository, or New Recording

`EventStream` is an interface; you obtain a stream via standard factories without implementing the interface yourself.

| Source Factory | When to Use | Termination Characteristics |
| --- | --- | --- |
| `EventStream.openFile(Path)` | Reading an existing `.jfr` file | **Finite**: once file contents are processed, the stream ends and closes automatically |
| `EventStream.openRepository()` | Monitoring the current JVM's JFR repository | Can **continuously** receive event batches; typically requires explicit `close()` or a time bound |
| `EventStream.openRepository(Path)` | Monitoring an accessible disk repository | Can be continuous; must handle repository access errors and source shutdown |
| `new RecordingStream()` | Wanting to **both create a recording and stream events** in the JVM | An implementation of `EventStream` capable of managing a recording; stops/closes per application lifecycle |

Important distinctions:

- `openFile` starts from the **first event in the file** by default.
- `openRepository` starts by default from the **next flushed event**, without automatically reading the entire repository history.
- `EventStream.openRepository()` **does not mean starting a new recording**. If you want to stream while managing a recording, `RecordingStream` is more suitable.
- `EventStream` does not guarantee that every event type is enabled, retained, or delivered once. That depends on the recording and flush/retention mechanisms.

Because the two source types have different lifecycles, **do not expect `start()` on a continuous repository to return on its own like reading a finite file** unless an end time or explicit close mechanism is configured.

## 3. EventStream Lifecycle

Simple flow for a finite file:

~~~text
openFile(file)
    |
    v
Create stream; register callbacks onEvent/onError/onClose
    |
    v
start()  -- reads events, invokes callbacks on the current thread
    |
    +-- finishes reading file (normal completion)
    |          |
    |          v
    |       Stream auto-closes -> onClose runs
    |
    +-- exception thrown in action
    |          |
    |          v
    |       onError receives Throwable (if registered)
    |       Do not assume the whole stream failed or remained safe
    |
    +-- application / system calls close()
               |
               v
            Stream stops, onClose runs
               |
               v
   After start(): inspect errors and status, publish results
~~~

**Key point:** `onClose()` tells you **the stream closed**, not **why** it closed. Possible causes include:
- Finishing a finite file.
- The application calling `close()`.
- Reaching the time limit set via `setEndTime(...)`.
- The monitored source/JVM ending or an abnormal condition causing the stream to close.

Therefore, **`onClose` is not `onSuccess`**. Do not mark a job as “succeeded” merely because this callback ran. You need error status, processing requirements, source type, and stop reason.

### 3.1. What Is Guaranteed About Resource Closing?

`EventStream` extends `AutoCloseable`, so use **try-with-resources**:

~~~java
try (EventStream stream = EventStream.openFile(path)) {
    stream.onEvent("my.Event", event -> {
        // Process event.
    });
    stream.start();
}
~~~

This is an **illustrative snippet**, requiring `path` declaration and imports. Whether `start()` finishes normally or exits the block via an exception, `try-with-resources` calls `close()` to release resources. Calling `close()` repeatedly on an already closed stream **has no additional side effects** per the contract.

**Do not assume** that `close()` waits for all asynchronous callbacks to finish: the API documentation explicitly states `close()` may stop immediately or after the next flush and **does not guarantee all registered actions have completed before it returns**. When thread coordination is required, design explicit waiting or state tracking.

## 4. Callbacks Used in Their Proper Roles

| API | When Is It Useful? | Caution |
| --- | --- | --- |
| `onEvent(String, Consumer<RecordedEvent>)` | Handles events of a specified type | Callback may throw exceptions; avoid heavy work that slows the consumer |
| `onEvent(Consumer<RecordedEvent>)` | Receives every event delivered by the stream | Can cause high overhead if only a few types are needed |
| `onFlush(Runnable)` | Pushes per-batch counts/aggregates to another system | Flush **does not** mean EOF or overall stream success |
| `onError(Consumer<Throwable>)` | Receives notifications when exceptions occur in stream/callbacks | Handler **must not throw an exception itself**; docs state behavior is undefined if an error handler throws |
| `onClose(Runnable)` | Signals that the stream has closed | Can fire on EOF, manual close, or abnormal conditions |
| `start()` | Begins processing on the **calling thread** | May block until the source ends/closes |
| `startAsync()` | Begins processing on **another thread** | Caller must coordinate via callbacks, shared state, and/or `awaitTermination` |
| `awaitTermination()` | Waits for actions to finish or stream close/interrupt | May wait forever if the stream is continuous and nobody closes it |
| `awaitTermination(Duration)` | Waits up to a bounded duration | Returns `void`; merely returning **does not prove processing finished** |
| `close()` | Stops and releases resources | Does not guarantee all actions finished before returning |

### 4.1. Register Handlers Before Starting

~~~java
try (EventStream stream = EventStream.openFile(file)) {
    stream.onEvent("com.example.Request", e -> {
        System.out.println(e.getStartTime());
    });
    stream.onError(error -> {
        System.err.println("EventStream failure: " + error);
    });
    stream.onClose(() -> System.out.println("stream closed"));
    stream.start();
}
~~~

This is an illustrative snippet requiring a `file` recording and matching event type. Registering handlers before `start()`/`startAsync()` prevents missing events or exiting before handlers are ready.

### 4.2. Multiple Error Handlers Are Allowed

You can register multiple `onError` callbacks; according to the documentation, they are invoked in registration order. If you **do not** register `onError`, the default behavior prints the exception and stack trace to `System.err`. Once you register a handler, you **replace the default behavior**; if you only increment a counter without logging the error, the cause may disappear from logs.

**Practical approach:** Inside `onError`, log with a traceback, increment an error counter, and mark the result untrustworthy. Do not throw a new exception from the handler itself, because the API contract leaves behavior undefined when an error handler fails.

## 5. Normal File Source Completion (EOF)

For a finite `.jfr` file:

~~~java
AtomicInteger seen = new AtomicInteger();
AtomicBoolean closed = new AtomicBoolean();

try (EventStream stream = EventStream.openFile(path)) {
    stream.onEvent("com.example.Request", event -> seen.incrementAndGet());
    stream.onClose(() -> closed.set(true));
    stream.start(); // Processes on the current thread.
}
System.out.println("events=" + seen.get());
System.out.println("closed=" + closed.get());
~~~

This is an **illustrative snippet**, requiring `import java.util.concurrent.atomic.*`, `jdk.jfr.consumer.EventStream`, and a `path` variable. If the file opens successfully and no abnormal errors occur, `start()` runs to the end of the stream; the stream closes automatically and `onClose` is invoked.

**Do not confuse EOF with an I/O exception.** Reaching the end of events in a valid JFR file is the **normal state**; do not throw an error or manufacture an “out of data” failure.

### 5.1. Having “Read to the End” Is Not Enough to Know Processing Was Complete

`closed == true` + `seen == 0` is not necessarily an error. Possible reasons:
- The file does not contain the monitored event type.
- The event type was not enabled when recording.
- No events fell within the selected time range.
- Callbacks registered an event name that does not exist in the file.

If the problem requires at least one event, enforce an **explicit business validation** after completion, such as `if (seen.get() == 0) throw new IllegalStateException("No required events");`. That is application validation, not an EOF property of `EventStream`.

### 5.2. Distinguishing Full File Read from Early Close

If another thread calls `close()` mid-stream, `onClose` still runs even though not all events may have been processed. To distinguish them, track **cancellation intent** or **execution state** at the application layer rather than relying on a single `closed` boolean.

Within a batch, events are delivered in end-time order, but ordering across batches may not form a strict global chronological sequence. For complex aggregations, do not silently assume the final callback always carries the largest timestamp in the recording.

## 6. I/O Errors Right at Open Time: Catch `IOException` Outside

`EventStream.openFile(Path)` and `openRepository(...)` can throw **`IOException`**, for example:
- File does not exist or path cannot be opened.
- Source or repository cannot be accessed.
- I/O error reading data or opening the recording structure.

If `openFile(...)` fails, **no `EventStream` object is returned**, so `onError` or `onClose` on that stream **could not be registered yet**. Therefore, registering `onError` inside `try` alone is insufficient.

~~~java
import java.io.IOException;
import java.nio.file.Path;
import jdk.jfr.consumer.EventStream;

class ReadFileSafely {
    static void consume(Path file) {
        try (EventStream stream = EventStream.openFile(file)) {
            stream.onEvent(event -> {
                // Process event.
            });
            stream.onError(error -> {
                System.err.println("during streaming: " + error);
            });
            stream.start();
        } catch (IOException io) {
            System.err.println("cannot open/read JFR file: " + io);
        }
    }
}
~~~

This is **syntactically complete illustrative Java**, without a `main` method. Note that an I/O error can surface at different stages, and whether it arrives via callback or thrown exception depends on context/implementation. The snippet proactively handles **both the factory throw path** and **the stream error-reporting path**.

### 6.1. Do Not Rely on an Exact `IOException` Subclass

For a missing file, a JDK may throw `FileNotFoundException` (a subtype of `IOException`). Instead of catching only `FileNotFoundException` and missing other failures, **catch `IOException`** per the API contract and record the full cause/path in secure logs.

Do not expose sensitive internal paths, tokens, or personal data in error messages returned to end users; log detailed diagnostics internally and return safe error codes externally.

### 6.2. Errors Reading/Decoding the Source After the Stream Opens

If `.jfr` data is corrupt, permissions are revoked, disk errors occur, or the repository disappears, the source may fail to provide further events. `onError` handles **exceptions reported by the stream**; after receiving any error, mark the result **incomplete/failed** per job contracts rather than lumping it into “successful EOF” merely because `onClose` fires afterwards.

**Important:** `onError` also receives errors from **your own callbacks**; therefore, do not assume every `Throwable` received by `onError` is an `IOException`. Inspect the exception type and stack trace when classifying. Critical errors may require job-abort or alerting policies; do not assume the stream continues or stops identically across all implementations.

## 7. Callback Errors Are Not Source I/O Errors

Consider:

~~~java
stream.onEvent("lesson.FlowEvent", event -> {
    if (event.getInt("index") == 2) {
        throw new IllegalStateException("bad-handler");
    }
});
stream.onError(error -> System.err.println(error));
~~~

This is an **illustrative snippet** with a properly created stream before starting. Here the file may be completely valid; **event-handling code** intentionally throws `IllegalStateException`. `onError` receives that exception per the API.

This differs from:
- `openFile(missingFile)` throwing `IOException` before a stream exists.
- `onClose` running after reading the whole file.
- `close()` running on a stop request.

A real application should **classify and track separately**:
- `SOURCE_OPEN_ERROR`: failed to open source.
- `STREAM_ERROR`: stream processing hit an unexpected error.
- `HANDLER_ERROR`: event-processing logic failed (when identifiable).
- `CANCELLED`: stopped on request.
- `COMPLETED`: finished meeting job success criteria.

These are **application-designed status labels**, not an enum provided by `EventStream`.

### 7.1. Error Handlers Should Not Throw Another Exception

According to `EventStream.onError` documentation: if an `onError` action throws an exception itself, the resulting behavior is **undefined**. Therefore:

~~~java
stream.onError(error -> {
    try {
        safeLogger(error);
    } catch (RuntimeException loggingFailure) {
        // Fall back to a minimal approach that does not throw.
        System.err.println("Could not record streaming failure.");
    }
});
~~~

This is an **illustrative snippet**: `safeLogger(...)` is a hypothetical application helper, not a Java API. When writing real programs, provide a concrete logging implementation. Never write `throw error` inside an error handler or carelessly invoke a logger that might throw without a fallback.

### 7.2. Callback Failures Can Affect Data Completeness

A failing event handler can cause you to skip incrementing counts, miss validations, or produce wrong data. In the Java 17 experiment in Section 9, the stream still processed the third event after the handler threw on the second event; **that is an observation from the demo**, not a reason to assume all errors/implementations recover without losing data.

When accuracy is required, record the error state and **do not publish a success report** while unresolved handler errors exist.

## 8. Synchronous and Asynchronous: `start()`, `startAsync()`, `awaitTermination()`

### 8.1. `start()` Runs Callbacks on the Calling Thread

~~~java
try (EventStream stream = EventStream.openFile(file)) {
    stream.onEvent(event -> process(event));
    stream.start();
    // By here, a finite file stream has finished or been closed.
}
~~~

This is illustrative code; `process(...)` is application-defined. For finite files without early cancellation, `start()` is usually the **simplest** choice: once it returns, counters/aggregates can be inspected without synchronizing a separate worker thread.

With continuous repositories, `start()` can occupy the current thread long-term. Define a stop mechanism before calling it.

### 8.2. `startAsync()` Returns Control Immediately

~~~java
AtomicInteger processed = new AtomicInteger();
AtomicBoolean closed = new AtomicBoolean();

try (EventStream stream = EventStream.openFile(file)) {
    stream.onEvent(event -> processed.incrementAndGet());
    stream.onClose(() -> closed.set(true));
    stream.startAsync();
    stream.awaitTermination(Duration.ofSeconds(10));
    System.out.println("closed=" + closed.get());
}
~~~

This is illustrative code requiring `import java.time.Duration`, `java.util.concurrent.atomic.*`, and a `file` variable. Callbacks run on **another thread**, so shared data must be thread-safe; `AtomicInteger` and `AtomicBoolean` work well for a single counter or flag.

**Watch out for timeouts:** `awaitTermination(Duration)` returns `void` whether it stops because the stream finished or because **the timeout elapsed**. When it returns, **check the status you recorded**, rather than printing “completed” just because the method returned.

Example post-wait logic:

~~~java
if (!closed.get()) {
    // Exceeded application wait limit; explicitly close/cancel stream.
    stream.close();
    // Do not treat data processed so far as complete.
}
~~~

For jobs that must guarantee all callbacks finished, design additional coordination and avoid race conditions. `close()` alone **does not guarantee joining all callbacks**.

### 8.3. Do Not Forget to Handle `InterruptedException`

`awaitTermination(...)` can be interrupted:

~~~java
try {
    stream.awaitTermination(Duration.ofSeconds(10));
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    stream.close();
    // Report job cancelled / interrupted per application contract.
}
~~~

This is an illustrative snippet with an already created stream. **Restoring the interrupt flag** is an important habit when not rethrowing the exception to the caller, so upper layers know the thread was asked to stop.

### 8.4. `onClose` May Run on Another Thread

With `startAsync()`, callbacks run on the stream-processing thread; a registered `onClose` callback may run when the stream ends or on close. Documentation also notes: registering `onClose` **after the stream has already closed** invokes the action immediately on the current thread. Therefore, do not assume the close callback always runs on the same thread that created the stream.

Use thread-safe structures if mutating shared state, and avoid long blocking inside callbacks.

## 9. Verified Complete Java 17+ Program

The following program creates an in-memory JFR recording, enables custom event `lesson.FlowEvent`, records **3 events**, and saves to `flow-events.jfr`. It then tests four scenarios:

1. Read a valid file completely with `start()` → count all events, `onClose` runs, zero `onError`s.
2. Open a nonexistent file → `IOException` caught at the `openFile(...)` call site.
3. `onEvent` callback intentionally throws `IllegalStateException` on the second event → `onError` receives the failure.
4. Read the file using `startAsync()` + `awaitTermination(...)` → count events and confirm stream closure.

Save the code as **`EventStreamEndErrorDemo.java`**:

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.EventStream;

public class EventStreamEndErrorDemo {
    @Name("lesson.FlowEvent")
    static class FlowEvent extends Event {
        int index;
    }

    static Path createRecording(Path output) throws IOException {
        try (Recording rec = new Recording()) {
            rec.enable(FlowEvent.class).withThreshold(Duration.ZERO);
            rec.start();
            for (int i = 1; i <= 3; i++) {
                FlowEvent e = new FlowEvent();
                e.index = i;
                e.commit();
            }
            rec.stop();
            rec.dump(output);
        }
        return output;
    }

    static void readFile(Path recording) throws IOException {
        AtomicInteger count = new AtomicInteger();
        AtomicInteger errors = new AtomicInteger();
        AtomicBoolean closed = new AtomicBoolean();

        try (EventStream stream = EventStream.openFile(recording)) {
            stream.onEvent("lesson.FlowEvent", event -> {
                count.incrementAndGet();
                System.out.println("event=" + event.getInt("index"));
            });
            stream.onError(t -> errors.incrementAndGet());
            stream.onClose(() -> closed.set(true));
            stream.start();

            System.out.println("sync-event-count=" + count.get());
            System.out.println("sync-errors=" + errors.get());
            System.out.println("sync-closed=" + closed.get());
        }
    }

    static void missingFile(Path missing) {
        try (EventStream stream = EventStream.openFile(missing)) {
            stream.start();
        } catch (IOException ex) {
            System.out.println("missing-file-io=" + (ex instanceof IOException));
            System.out.println("missing-file-class="
                    + ex.getClass().getSimpleName());
        }
    }

    static void callbackFailure(Path recording) throws IOException {
        AtomicInteger errors = new AtomicInteger();
        AtomicInteger processed = new AtomicInteger();
        AtomicBoolean closed = new AtomicBoolean();

        try (EventStream stream = EventStream.openFile(recording)) {
            stream.onEvent("lesson.FlowEvent", event -> {
                processed.incrementAndGet();
                if (event.getInt("index") == 2) {
                    throw new IllegalStateException("bad-handler");
                }
            });
            stream.onError(t -> {
                errors.incrementAndGet();
                System.out.println("callback-error-type="
                        + t.getClass().getSimpleName());
                System.out.println("callback-error-message=" + t.getMessage());
            });
            stream.onClose(() -> closed.set(true));
            stream.start();
        }

        System.out.println("callback-attempts=" + processed.get());
        System.out.println("callback-errors=" + errors.get());
        System.out.println("callback-closed=" + closed.get());
    }

    static void asyncFile(Path recording)
            throws IOException, InterruptedException {
        AtomicInteger seen = new AtomicInteger();
        AtomicBoolean closed = new AtomicBoolean();

        try (EventStream stream = EventStream.openFile(recording)) {
            stream.onEvent("lesson.FlowEvent", event -> seen.incrementAndGet());
            stream.onClose(() -> closed.set(true));
            stream.startAsync();
            stream.awaitTermination(Duration.ofSeconds(10));
            System.out.println("async-events=" + seen.get());
            System.out.println("async-closed=" + closed.get());
        }
    }

    public static void main(String[] args) throws Exception {
        Path recording = createRecording(
                Path.of(args[0], "flow-events.jfr"));

        readFile(recording);
        missingFile(Path.of(args[0], "does-not-exist.jfr"));
        callbackFailure(recording);
        asyncFile(recording);
    }
}
~~~

### 9.1. Compiling and Running

Use **JDK 17 or newer** with the `jdk.jfr` module. The program requires **one argument: an existing writable directory**. Example running directly in the project directory:

~~~bash
javac -encoding UTF-8 --release 17 EventStreamEndErrorDemo.java
java EventStreamEndErrorDemo .
jfr summary flow-events.jfr
~~~

The `jfr summary` command inspects the generated file; it is not Java program stdout. During verification, the `lesson.FlowEvent` event type showed **Count = 3**.

**Verified stdout on a HotSpot JDK:**

~~~text
event=1
event=2
event=3
sync-event-count=3
sync-errors=0
sync-closed=true
missing-file-io=true
missing-file-class=FileNotFoundException
callback-error-type=IllegalStateException
callback-error-message=bad-handler
callback-attempts=3
callback-errors=1
callback-closed=true
async-events=3
async-closed=true
~~~

**Note on portability:** The line `missing-file-class=FileNotFoundException` reflects the **verified run**, not a promise that `openFile` always throws this exact subtype on every JVM/OS. The API contract requires catching only `IOException`. Event counts and completion timing in the example were verified in an environment allowing recordings; a system with restricted permissions, disk space, or resources may yield different outcomes or throw exceptions requiring handling.

### 9.2. Interpreting Each Output Group

**`sync-event-count=3`**: the `onEvent("lesson.FlowEvent", ...)` handler observed all three recorded events.

**`sync-errors=0`**: no exceptions were sent to `onError` during normal file reading. This is a good condition, though **not a guarantee the whole pipeline is bug-free** if application logic has silent bugs that do not throw exceptions.

**`sync-closed=true`**: on the finite file-reading path, the stream closed after reaching the end of data. This aligns with the auto-close contract on stream completion.

**`missing-file-io=true`**: opening a missing file causes `openFile(...)` to throw `IOException`, caught **externally**; `onError` is unavailable when no stream object could be created.

**`callback-error-type=IllegalStateException`**, **`callback-error-message=bad-handler`**: the error came from application handler logic. This is **not** file corruption or a disk failure.

**`callback-attempts=3`**: in this run, the program still invoked the callback for all three events even though the second event threw an exception; do not rely on this behavior to assume “failing events are skipped and everything still succeeds.”

**`callback-errors=1`**: one exception was reported, so this execution path needs a different status from `COMPLETED` in a production job requiring complete data.

**`callback-closed=true`**: the stream closed despite the callback error; proving that **closed does not mean successful**.

**`async-events=3`**, **`async-closed=true`**: asynchronous reading completed with three events and the stream closed within the demo wait window.

## 10. Handling Error States in Real Programs

The Section 9 demo prints to the console for learning; a production system should produce a **clear final outcome**. Example states:

| Application Status (proposed, not a built-in Java enum) | Meaning | Next Action |
| --- | --- | --- |
| `COMPLETED` | Finite source finished as expected, zero unhandled errors, data checks passed | Publish results |
| `EMPTY` | Source readable yet contains no target events | Accept or warn depending on business logic |
| `OPEN_FAILED` | Could not open file or repository | Log cause; check path/permissions/source |
| `PROCESSING_FAILED` | Handler or stream reported an exception | Do not publish results as if complete |
| `CANCELLED` | Stopped intentionally by user or system | Keep cancelled status; treat data as incomplete |
| `TIMED_OUT` | Asynchronous wait exceeded limit | Close stream and handle timeout explicitly |

### 10.1. Classifying Before Aggregating Results

A logical flow:

~~~text
Attempt openFile(...)
   |
   +-- IOException -> OPEN_FAILED -> log and finish
   |
   +-- Success -> register onError / onClose / onEvent
                         |
                         v
                   start / startAsync
                         |
                         +-- onError -> Mark PROCESSING_FAILED
                         |
                         +-- explicit close -> CANCELLED
                         |
                         +-- timeout -> TIMED_OUT
                         |
                         +-- file finished reading and closed
                                   |
                                   +-- any errors? -> FAILED
                                   +-- no errors, sufficient data? -> COMPLETED
                                   +-- no errors, missing required data? -> EMPTY/FAILED
~~~

This is an **application-defined workflow**, not an official state machine queryable directly from `EventStream`. If the system performs reconnect/retry, account for **re-reading or missing events** per source mechanics. Do not treat resume as exactly-once when the API makes no such guarantee.

### 10.2. Handling Errors Without Hiding Stack Traces

Callback registration example:

~~~java
AtomicReference<Throwable> firstFailure = new AtomicReference<>();

stream.onError(error -> {
    firstFailure.compareAndSet(null, error);
    System.err.println("Stream action failed:");
    error.printStackTrace(System.err);
});
~~~

This is an illustrative snippet; it requires `import java.util.concurrent.atomic.AtomicReference` and an existing stream. When the job ends, check `firstFailure.get() != null` so you **do not publish a success report**. Never rethrow exceptions from inside `onError`; API documentation leaves the result undefined when an error handler throws.

In production, use a logger with data-safety policies, error classification, and appropriate alerting; `System.err` in the example is purely illustrative.

## 11. Risks of `onClose` and Unfinished Data

### 11.1. Closing the Stream Does Not Necessarily Finish All Callbacks

Documentation states clearly for `close()`:
- May stop immediately or after the next flush.
- **Does not guarantee all registered actions have completed before returning**.
- Calling it again on an already closed stream has no further effect.

Therefore, if accurate data is required, do not write:

~~~java
stream.startAsync();
stream.close();
publishResults(); // Mistake: assumes all events were processed.
~~~

This is **illustrative code**, where `publishResults` is a hypothetical function. Once the stream is closed, events may remain undelivered to callbacks or secondary work may still be in progress. If callbacks dispatch tasks to another worker pool, waiting for that pool to drain is the **application's responsibility**, not `EventStream`'s.

### 11.2. Reused Event Objects May Be Encountered

The `EventStream` documentation notes that by default a `RecordedEvent` object may be **reused** to represent multiple events; retaining a reference to the event after the callback can mean the data is no longer the snapshot you expect.

If the application needs to keep each `RecordedEvent` for processing after the callback:

~~~java
stream.setReuse(false);
~~~

This is an illustrative snippet that must be called **before** processing events. Or better yet: extract needed fields into an immutable application object or record inside the callback. Do not naively pass references to a potentially reused object to another thread.

### 11.3. `onFlush` Is Not a Completion Signal

~~~java
stream.onFlush(() -> {
    // One batch finished; intermediate aggregates can be pushed.
});
~~~

`onFlush` runs after a batch of data; subsequent batches may follow. Do not mark a job finished, close the source, or publish final reports merely because a flush occurred.

### 11.4. Asynchronous Processing Requires Thread-Safe State

With `startAsync()`, handlers and the calling thread are different execution contexts. An ordinary `int count` read/written by multiple threads without synchronization can produce unreliable values. `AtomicInteger`, `AtomicBoolean`, `AtomicReference`, `ConcurrentHashMap`, or a message-queue model may fit depending on the problem.

It is crucial to **prevent race conditions between running callbacks and the result-publishing thread**. Before declaring `COMPLETED`, enforce reliable completion conditions and handle timeouts, interrupts, and cancellations.

## 12. Continuous Repository Sources and Abnormal Termination

### 12.1. Why Does `openRepository` Differ from `openFile`?

~~~java
try (EventStream stream = EventStream.openRepository()) {
    stream.onEvent("jdk.CPULoad", event -> {
        System.out.println(event.getFloat("jvmUser"));
    });
    stream.start(); // May continue waiting for new batches.
}
~~~

This is a **single-block illustrative snippet**, with no guarantee of `jdk.CPULoad` if no recording enables that event type. A repository is a **live** source and does not automatically hit EOF merely because no events arrived for a few seconds.

To monitor CPU continuously, design:
- A service/process stop signal.
- A timeout policy or `setEndTime(...)` set **before the stream starts** when appropriate.
- Logging and alerting when the stream closes unexpectedly.
- Bounded retry/backoff if the source is temporarily inaccessible.
- Mechanisms to avoid duplicate processing when re-reading older events.

### 12.2. `setEndTime` as a Content Boundary

`EventStream.setEndTime(Instant)` specifies an end time, and the API documents that **at the end time the stream is closed**. It must be set **before calling `start()` / `startAsync()`**:

~~~java
stream.setEndTime(java.time.Instant.now().plusSeconds(30));
stream.start();
~~~

This is an illustrative snippet. End time is not a universal recovery mechanism: it does not replace timeouts, access permissions, error checking, or closing resources when the application cancels a job. `awaitTermination(Duration)` is also a **caller wait limit**, not the same thing as `setEndTime` filtering and bounding the stream's events.

### 12.3. When the Monitored JVM Exits

The API notes that a stream may close automatically under exceptional circumstances, such as when the monitored JVM exits. `onClose` is invoked, yet you should not mark the source “processed successfully” by the same EOF criteria used for a finite `.jfr` file. For a JVM-monitoring subscription, unexpected closure may require an alert or stream retry/recreation.

### 12.4. Open Files and Repositories Only from Trusted Sources

API documentation recommends opening only **trusted recording files and disk repositories**. Do not accept an arbitrary external file path and parse it as a standard source without checking access permissions, size, quotas, data types, and resource bounds. JFR files can contain stack traces, method names, paths, and internal metadata.

## 13. Common Mistakes and Fixes

| Design Mistake | Consequence | Fix |
| --- | --- | --- |
| Having only `stream.onError(...)` without catching `IOException` on `openFile` | If opening fails, no stream exists to call the handler | Catch `IOException` around the factory/try-with-resources |
| Treating `onClose` as success | Manual close, source failure, or JVM exit can still invoke the callback | Track errors/cancellations/timeouts and separate success criteria |
| Calling `start()` on a continuous repository on main without a stop path | Application stays blocked indefinitely | Manage lifecycle explicitly or use `startAsync` with shutdown |
| Calling `startAsync` and immediately reading `count` | Callbacks may not have run yet | Use `awaitTermination`/synchronized state |
| Declaring `COMPLETED` when `awaitTermination(Duration)` returns | May have returned due to timeout | Check `closed` flag, errors/cancellations, and policy |
| Letting `onError` throw an exception itself | Undefined behavior per API | Error handler should only record/log safely |
| Seeing `onError` and assuming a disk failure | Business handlers can also throw exceptions | Inspect exception subtype, stack trace, and stage |
| Hitting file EOF and throwing a synthetic “no more data” `IOException` | Turns normal completion into a fake failure | EOF is completion if job contracts are met |
| Calling `close` and assuming callbacks finished processing | Not guaranteed by API | Coordinate synchronization and manage remaining work |
| Retaining `RecordedEvent` outside callbacks under default reuse | May reference a mutated/reused object | Call `setReuse(false)` or copy needed fields |
| Marking completion when `onFlush` runs | Flush is only a batch boundary | Wait on the proper stream lifecycle |
| Failing to log errors after registering `onError` | You replaced the default stack-trace printing behavior | Log/record status with full cause |
| Assuming a zero-event file is corrupt | Could be due to filters or absent event types | Distinguish valid empty sources from broken sources |
| Retrying file streams without handling duplicates | May reprocess already consumed events | Implement idempotency or checkpoints per business logic |

## 14. Knowledge-Check Exercises

### Exercise 1 — Is Reading to the End of a File an Error or Success?

~~~java
try (EventStream stream = EventStream.openFile(file)) {
    stream.onEvent("lesson.FlowEvent", event -> count.incrementAndGet());
    stream.onClose(() -> closed.set(true));
    stream.start();
}
~~~

**Question:** Does `onClose` running after reading the whole file mean an exception occurred?

**Answer:** **No.** A finite stream closes automatically upon normal completion. `onClose` only indicates the stream closed, not whether an exception occurred or how many events arrived. If the application requires complete data, check error/cancel state and record count criteria separately.

### Exercise 2 — Opening a Nonexistent File

~~~java
EventStream stream = EventStream.openFile(
        Path.of("missing-recording.jfr"));
~~~

**Question:** Is registering `onError` on this stream sufficient?

**Answer:** **No.** `openFile` can throw `IOException` before returning an `EventStream`. You must `catch (IOException)` outside at the factory call site; without a stream, callbacks cannot be registered.

### Exercise 3 — Handler Throws an Exception

~~~java
stream.onEvent("lesson.FlowEvent", event -> {
    throw new IllegalStateException("bad handler");
});
stream.onError(error -> System.err.println(error));
~~~

**Question:** Does this error prove the `.jfr` file is corrupt?

**Answer:** **No.** The exception was intentionally thrown by **event-handling logic**. `onError` reports errors during streaming/callbacks; inspect stage and exception type before concluding an I/O error.

### Exercise 4 — Asynchronous Timeout

~~~java
stream.startAsync();
stream.awaitTermination(Duration.ofMillis(1));
System.out.println("complete");
~~~

**Question:** Can you declare “complete” because `awaitTermination` returned?

**Answer:** **No.** The method may have returned due to timeout. You need a reliable status signal from the consumer, a cancellation policy if unfinished, and error inspection. The 1 ms duration illustrates an easy-to-trigger timeout condition.

### Exercise 5 — Identifying Data Gaps

A job writes 500 events to JFR, yet the consumer processes only 260 events before being closed on user request. `onClose` ran and `onError` reported no errors.

**Question:** Should the job be marked `COMPLETED`?

**Answer:** No. This is **early cancellation (`CANCELLED`)**, even though the stream closed and no callback threw an error. You must not publish a report claiming all 500 events were processed.

### Exercise 6 — Choosing How to Read a Finite File

You need to read a `.jfr` file in a batch job, aggregate event counts, and write a final report without needing extra threads.

**Suggested answer:** Choose `EventStream.openFile(file)`, register `onEvent` + `onError`, call synchronous `start()` inside `try-with-resources`, catch `IOException` when opening the source, check errors and data conditions after `start()` returns, and then publish the report. `startAsync` is only needed if the application has a reason to manage asynchronous execution.

## 15. Safe Operational Checklist

- [ ] Know clearly whether the source is a **finite file** or a **continuous repository**.
- [ ] Attempt to open the source and catch `IOException` **outside the factory call**.
- [ ] Register `onEvent`, `onError`, and `onClose` **before** starting.
- [ ] `onError` records errors **without throwing exceptions**.
- [ ] Do not equate **closed = successful**.
- [ ] Use `try-with-resources` to close resources along every exit path.
- [ ] When running asynchronously, use `awaitTermination`, timeout/cancel handling, and thread-safe state.
- [ ] Do not treat a wait timeout as proof of completed processing.
- [ ] Verify event counts and data quality using explicit application rules.
- [ ] Do not use `onFlush` as EOF, and do not forget potential event-object reuse.
- [ ] Recording/repository sources are **trusted and authorized for access**.
- [ ] Retries, if any, must account for duplicate events and shifting data windows.

## 16. Summary

- **EOF of a JFR file** is normal completion; the stream closes automatically and `onClose` runs.
- **`onClose` does not state why it closed**: EOF, manual close, end time, or abnormal termination can all trigger it.
- **`openFile(...)` / `openRepository(...)` can throw `IOException` before a stream exists**; catch at the factory call layer.
- **`onError(Consumer<Throwable>)` receives exceptions during streaming/callbacks**; a handler error is not automatically a source I/O error.
- **Do not let `onError` itself throw exceptions**; the API leaves that behavior undefined.
- **`start()` is synchronous; `startAsync()` is asynchronous**; `awaitTermination(Duration)` does not return success status.
- **`close()` does not guarantee all callbacks finished**; job status must be managed by the application.
- For rigorous analysis, clearly separate `COMPLETED`, `OPEN_FAILED`, `PROCESSING_FAILED`, `CANCELLED`, and `TIMED_OUT`.

**Official sources still applicable:**
- [Java SE 17 API — `jdk.jfr.consumer.EventStream`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): `openFile`, `onError`, `onClose`, `start`, `startAsync`, `awaitTermination`, and `close`.
- [Java SE 25 API — `EventStream`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): verifying API behavior in a modern JDK.
- [Java SE 17 API — `RecordingStream`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): handling a source that both records and streams.
- [Java SE 17 API — `jdk.jfr.Recording`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Recording.html): creating recordings for practice.
- [OpenJDK JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349): streaming model and introduction of `EventStream` in Java 14.