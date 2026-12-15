# Java 11 — `begin`, `end`, `commit`, and Business Duration in the JFR API

**Topic:** Java 11 → **JFR API (Java Flight Recorder)**. This lesson explains how to use `jdk.jfr.Event.begin()`, `end()`, and `commit()` to record **business processing duration**, along with `isEnabled()`, `shouldCommit()`, `@Threshold`, and `RecordingFile`. Every API in the examples belongs to **Java 11** and remains applicable today; it does not use internal JFR APIs or methods introduced only in newer JDKs.

**Goals:** After this lesson, you can define events, measure the exact scope of a business operation, preserve both success and failure paths with `try/finally`, distinguish JFR collection thresholds from timeouts, export/read `.jfr` files, write deterministic outcome tests, and check durations without depending on exact millisecond values. Both full Java programs below compiled with `javac --release 11` and ran on JDK 24; testing on a real JDK 11 runtime should be added in CI if production runs Java 11.

## 1. Why Measure Business Duration?

An order creation request might consist of authentication, queuing, inventory checks, database writes, payment calls, and response serialization. Not all of these belong to the same business stage:

~~~text
HTTP request arrival
   authenticate      [-----]
   wait queue                 [----------]
   business operation                    [---- begin ---------------- end ----]
   inventory                             [----]
   database                                    [----------]
   payment                                               [---------]
   response serialization                                                        [---]
HTTP response complete

JFR OrderProcessing event:                    timestamp -------- duration -------- timestamp
                                                                                     |
                                                                                   commit
~~~

If the `OrderProcessing` event starts only inside the service method and ends once the business result is ready, `RecordedEvent.getDuration()` measures **that exact begin→end interval**. It does not automatically include HTTP decoding, queue wait, or serialization outside that scope.

**Timing categories to distinguish:**

| Category | Scope | Usage |
| --- | --- | --- |
| **Business duration** | Code section bracketed by developer using begin/end. | Custom JFR Event. |
| **End-to-end request latency** | From request arrival to sending response per API contract. | HTTP instrumentation/metrics/tracing. |
| **CPU time** | Actual CPU time consumed by the thread/process. | Thread CPU time/JFR CPU-related events. |
| **Queue wait** | From enqueue until worker starts. | Queue metrics or dedicated event. |
| **Distributed trace duration** | Across multiple processes/services and contexts. | Distributed tracing; JFR does not auto-propagate span context. |

JFR events let you view business operations on the same timeline as GC, CPU samples, allocations, thread states, and I/O. However, they do not replace metrics for SLO/SLA calculations when recordings can be disabled, threshold-filtered, or incomplete.

## 2. `Event` Lifecycle: begin, end, commit

Each event instance typically represents **one execution** of a business operation:

~~~java
OrderEvent event = new OrderEvent();
event.operation = "create-order";
event.begin();
try {
    createOrder();
    event.result = "OK";
} catch (RuntimeException ex) {
    event.result = "FAILED";
    throw ex;
} finally {
    event.end();
    if (event.shouldCommit()) {
        event.commit();
    }
}
~~~

**This is an illustrative snippet**, where `OrderEvent` and `createOrder` are application-defined; a standalone runnable program appears in Section 6.

| Java 11 API | Effect |
| --- | --- |
| `begin()` | Starts the event's timer. |
| `end()` | Ends the event's timer; call only after begin. |
| `commit()` | Submits field values, timestamp, and duration to Flight Recorder per recording settings. |
| `isEnabled()` | True when at least one running recording enables the event type. |
| `shouldCommit()` | True when the event is enabled and duration meets configured thresholds. |

`begin()` and `end()` **do not directly write JFR files**. `commit()` submits the event to the recording system. `Recording.dump(path)` is what exports the recording to a `.jfr` file; never dump per request like normal logging.

### 2.1. Can `end()` Be Omitted?

Java 11 Javadoc permits:

~~~java
event.begin();
doBusinessWork();
event.commit();
~~~

If `begin()` was called without `end()`, `commit()` **automatically ends event timing**. However, this snippet **lacks `finally`**: if business logic throws an exception, the event may not be recorded. Also, if you spend time preparing metadata before commit, that time gets included in the duration.

A better pattern:

~~~java
event.begin();
try {
    doBusinessWork();
} finally {
    event.end();
}
event.details = collectSmallMetadata();
event.commit();
~~~

These snippets are **non-standalone illustrations**. In production, ensure exceptions while collecting metadata do not mask business errors; if metadata is expensive, call `shouldCommit()` right after `end()` and enrich only if eligible.

### 2.2. Instant Events vs Duration Events

If you only want to record "cache invalidated" with no meaningful time span, you can do:

~~~java
CacheInvalidatedEvent event = new CacheInvalidatedEvent();
event.cacheGroup = "products";
event.commit();
~~~

This is an **instant event**, not a transaction duration measurement. Do not call dummy begin/end just to create a near-zero duration. `Event` supports both instant and duration styles depending on how you use it.

## 3. What Duration Is Actually Measured

~~~text
t0: event.begin()
      run business code
      wait on lock / database / Thread.sleep
      CPU computation
t1: event.end()
      format metadata for JFR
t2: event.commit()

duration = t1 - t0
not t2 - t0
~~~

Duration is **elapsed wall-clock time**, including time spent waiting on I/O, thread scheduling, or GC pauses if they occur inside the measured block. It is **not CPU time**. With `Thread.sleep(35)`, the observed duration may be 35 ms or higher; never assert `getDuration().toMillis() == 35` in automated tests.

**Business scope must be clearly defined:**

- `OrderCore`: begins before validation/inventory; ends when the business result is formed.
- `OrderTransaction`: if success requires DB commit, `end` must happen **after commit**.
- `OrderEnqueueWait`: measures enqueue to dequeue, distinct from execution time.
- `DbRead`: begin before query, end when retrieval finishes per contract.
- `HttpRequestTotal`: may be broader than `OrderCore`, covering queue, routing, and response flush up to the end point.

Do not reuse the same event name across services with different begin/end boundaries and compare them as if they shared identical semantics.

## 4. Defining a Custom Event in Java 11

`jdk.jfr.Event` lets you declare fields and annotations. Example:

~~~java
@Name("demo.OrderProcessing")
@Label("Order processing")
@Description("Duration of a single business operation")
@Category({"Application", "Orders"})
@Threshold("10 ms")
@StackTrace(false)
public static class OrderEvent extends Event {
    @Label("Operation")
    public String operation;

    @Label("Result")
    public String result;

    @Label("Item count")
    public int itemCount;

    @Label("Error code")
    public String errorCode;
}
~~~

This is a valid nested class inside a class with the required imports. `@Name` identifies the event type in recordings; `@Label`/`@Description` support display; `@Category` groups events; `@Threshold` sets the default threshold; `@StackTrace(false)` avoids unnecessary stack traces on hot paths.

**Field types supported by Java 11 JFR:** primitives `boolean`, `char`, `byte`, `short`, `int`, `long`, `float`, `double`, plus `String`, `Thread`, and `Class`. Never assume `List`, `Map`, enums, arrays, or business objects are serialized; unsupported fields may be ignored.

Good metadata consists of **fixed operation codes, results, error codes, and counts**. Do not write raw SQL, request bodies, tokens, emails, passwords, or exception messages containing PII into `String` event fields.

### 4.1. Duration Data Directly Attached to the Event

`RecordedEvent.getDuration()` is already provided when recording with begin/end. You do not need to add a redundant `long durationMs` field holding the exact same duration. `@Timespan(Timespan.MILLISECONDS)` is useful if you genuinely have **a secondary long field measuring another duration**, such as `databaseWaitMillis`. It only attaches unit metadata to that field; it does not create an event duration replacing begin/end.

## 5. Failure Paths Must Be Recorded While Propagating Exceptions

The following protects event recording on both success and failure:

~~~java
OrderEvent event = new OrderEvent();
event.operation = "reserve-stock";
event.begin();
try {
    reserveStock();
    event.result = "OK";
    event.errorCode = "NONE";
} catch (ValidationException ex) {
    event.result = "FAILED";
    event.errorCode = "VALIDATION";
    throw ex;
} catch (RuntimeException ex) {
    event.result = "FAILED";
    event.errorCode = "INTERNAL";
    throw ex;
} finally {
    event.end();
    if (event.shouldCommit()) event.commit();
}
~~~

This is an **illustrative snippet**; methods and exception classes are application-defined.

A common operational bug: setting `result=OK` upfront when creating the event, then throwing before updating result, causing JFR to report a false success. **Only set OK when the work succeeds**, set FAILED/CANCELLED/TIMEOUT per actual cause in each catch branch, and never swallow exceptions for instrumentation's sake.

`finally` is not guaranteed to run if the process/JVM dies abruptly or hangs forever. Missing events in a file **do not prove** the business logic never ran; combine with in-flight metrics, timeouts, and recovery policies.

## 6. Complete Java 11 Demo: Two Operations and JFR Readback

This program uses no libraries outside the JDK. It records:
- One successful business operation with `result=OK`, `itemCount=3`.
- One operation throwing `IllegalArgumentException`, still recording `result=FAILED` and `errorCode=VALIDATION`.
- Two events with positive duration, without asserting exact millisecond counts.
- Recording `stop`/`dump`, read back via `RecordingFile.readAllEvents`, then deleting the temp file.

**File `BusinessJfrDemo.java`:**

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import jdk.jfr.Category;
import jdk.jfr.Description;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.StackTrace;
import jdk.jfr.Threshold;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public final class BusinessJfrDemo {
    private BusinessJfrDemo() {}

    @Name("demo.OrderProcessing")
    @Label("Order processing")
    @Description("Duration of a single business operation")
    @Category({"Application", "Orders"})
    @Threshold("10 ms")
    @StackTrace(false)
    public static class OrderEvent extends Event {
        @Label("Operation")
        public String operation;

        @Label("Result")
        public String result;

        @Label("Item count")
        public int itemCount;

        @Label("Error code")
        public String errorCode;
    }

    static String process(boolean reject) {
        OrderEvent event = new OrderEvent();
        event.operation = "process-order";
        event.begin();
        try {
            Thread.sleep(35); // Simulates work; do not use in production.
            if (reject) {
                throw new IllegalArgumentException("Business validation failed");
            }
            event.itemCount = 3;
            event.result = "OK";
            event.errorCode = "NONE";
            return "ok";
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            event.result = "INTERRUPTED";
            event.errorCode = "INTERRUPTED";
            throw new IllegalStateException("Processing interrupted", interrupted);
        } catch (IllegalArgumentException expected) {
            event.result = "FAILED";
            event.errorCode = "VALIDATION";
            throw expected;
        } finally {
            event.end();
            if (event.shouldCommit()) {
                event.commit();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("business-jfr-demo-", ".jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.enable(OrderEvent.class)
                    .withThreshold(Duration.ZERO)
                    .withoutStackTrace();
                recording.start();

                if (!"ok".equals(process(false))) {
                    throw new AssertionError("Success branch failed");
                }
                try {
                    process(true);
                    throw new AssertionError("Error branch should throw");
                } catch (IllegalArgumentException expected) {
                    if (!"Business validation failed".equals(
                            expected.getMessage())) {
                        throw expected;
                    }
                }
                recording.stop();
                recording.dump(file);
            }

            List<RecordedEvent> found = new ArrayList<>();
            for (RecordedEvent event : RecordingFile.readAllEvents(file)) {
                if ("demo.OrderProcessing".equals(event.getEventType().getName())) {
                    found.add(event);
                }
            }
            if (found.size() != 2) {
                throw new AssertionError("Expected two business events: " +
                    found.size());
            }

            int ok = 0, failed = 0, positiveDuration = 0;
            for (RecordedEvent event : found) {
                if (!"process-order".equals(event.getString("operation"))) {
                    throw new AssertionError("Unexpected operation");
                }
                if (event.getDuration().compareTo(Duration.ZERO) > 0) {
                    positiveDuration++;
                }
                String result = event.getString("result");
                if ("OK".equals(result) &&
                        event.getInt("itemCount") == 3 &&
                        "NONE".equals(event.getString("errorCode"))) {
                    ok++;
                } else if ("FAILED".equals(result) &&
                        "VALIDATION".equals(event.getString("errorCode"))) {
                    failed++;
                } else {
                    throw new AssertionError("Unexpected event fields");
                }
            }
            if (ok != 1 || failed != 1 || positiveDuration != 2) {
                throw new AssertionError("JFR content mismatch");
            }
            System.out.println("events=2");
            System.out.println("successful=1");
            System.out.println("failed=1");
            System.out.println("positive.duration.events=2");
            System.out.println("business.scope=process-order");
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Commands:

~~~bash
javac --release 11 -encoding UTF-8 BusinessJfrDemo.java
java BusinessJfrDemo
~~~

**Verified exact stdout:**

~~~text
events=2
successful=1
failed=1
positive.duration.events=2
business.scope=process-order
~~~

**Output explanation:**

1. The program creates an `OrderEvent` for each `process` call, calling `begin` before sleep/work.
2. The success path returns `ok` and records `itemCount=3`.
3. The error path rethrows the exception, yet `finally` still calls `end/commit`.
4. `recording.enable(OrderEvent.class).withThreshold(Duration.ZERO)` overrides the default 10 ms threshold so every eligible test event is recorded.
5. `RecordingFile.readAllEvents` reads the dumped file, filtering only `demo.OrderProcessing` so it does not depend on other JDK events in the recording.
6. `RecordedEvent.getDuration()` is compared against `Duration.ZERO` rather than exact milliseconds.
7. Recording and temp file are closed and deleted after the test.

**Code QA:** The example compiled with `javac --release 11` and ran on JDK 24 with matching stdout. Do not assume it was executed on a real JDK 11 runtime in that run; production CI should include a dedicated JDK 11 job.

## 7. `isEnabled()` vs `shouldCommit()`

`isEnabled()` reflects whether **the event type is enabled** by at least one running recording. `shouldCommit()` additionally checks whether **duration met the threshold**. Therefore:

| Condition | `isEnabled()` | `shouldCommit()` after `end` |
| --- | --- | --- |
| No running recording | false | false |
| Event type disabled | false | false |
| Enabled but duration below threshold | true | false |
| Enabled and duration meets threshold | true | true |
| Enabled and threshold 0 | true | true, under normal JFR conditions |

**Do not call `shouldCommit()` before `end()` to guess the result**, because the duration is not finalized yet. Call it **after end** to avoid computing expensive metadata for events that won't be captured. Use `isEnabled()` to avoid allocating unnecessary auxiliary fields when recording is off, without altering business behavior.

~~~java
OrderEvent event = new OrderEvent();
event.begin();
try {
    performBusinessOperation();
} finally {
    event.end();
    if (event.shouldCommit()) {
        event.operation = safeShortOperationCode();
        event.commit();
    }
}
~~~

This is an illustrative snippet; define the application functions and assign outcomes if failures should be tracked.

### 7.1. Threshold Is a Filter, Not a Timeout

- `@Threshold("10 ms")`: default threshold when not overridden by recording config.
- `recording.enable(OrderEvent.class).withThreshold(Duration.ofMillis(50))`: threshold for that recording.
- `withThreshold(Duration.ZERO)`: removes minimum threshold for tests or capturing short events.
- `withoutStackTrace()`: disables stack trace capture for the event in that recording.

**A 50 ms threshold does not cancel the operation after 50 ms** and does not cap a long event's duration at 50 ms. Business timeouts, cancellation, retries, and alerting are separate logic/policies.

If **multiple recordings** exist, each has its own threshold; do not infer from a single annotation that every recording stores the same set of events.

## 8. Second Demo — Measuring the Effect of Thresholds

The program creates a very short `MeasuredEvent` across two sequential recordings:
1. 1-hour threshold: `shouldCommit=false`, zero events recorded.
2. 0 threshold: `shouldCommit=true`, event recorded.

The 1-hour threshold is a **very large test value** to avoid flaky scheduler timing tests, not an operational recommendation.

**File `JfrThresholdDemo.java`:**

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Label;
import jdk.jfr.Threshold;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public final class JfrThresholdDemo {
    @Name("demo.ThresholdExample")
    @Label("Business threshold")
    @Threshold("5 ms")
    public static class MeasuredEvent extends Event {
        public String operation;
    }

    static boolean emit(String value) {
        MeasuredEvent event = new MeasuredEvent();
        event.operation = value;
        event.begin();
        event.end();
        boolean eligible = event.shouldCommit();
        if (eligible) event.commit();
        return eligible;
    }

    static int count(Path file) throws Exception {
        int found = 0;
        for (RecordedEvent e : RecordingFile.readAllEvents(file)) {
            if ("demo.ThresholdExample".equals(e.getEventType().getName())) {
                found++;
            }
        }
        return found;
    }

    public static void main(String[] args) throws Exception {
        Path high = Files.createTempFile("jfr-high-threshold-", ".jfr");
        Path zero = Files.createTempFile("jfr-zero-threshold-", ".jfr");
        try {
            boolean highEligible;
            try (Recording recording = new Recording()) {
                recording.enable(MeasuredEvent.class)
                    .withThreshold(Duration.ofHours(1));
                recording.start();
                highEligible = emit("short");
                recording.stop();
                recording.dump(high);
            }
            boolean zeroEligible;
            try (Recording recording = new Recording()) {
                recording.enable(MeasuredEvent.class)
                    .withThreshold(Duration.ZERO);
                recording.start();
                zeroEligible = emit("short");
                recording.stop();
                recording.dump(zero);
            }
            int highCount = count(high);
            int zeroCount = count(zero);
            if (highEligible || !zeroEligible || highCount != 0
                    || zeroCount != 1) {
                throw new AssertionError("Unexpected threshold filtering");
            }
            System.out.println("threshold.1h.shouldCommit=" + highEligible);
            System.out.println("threshold.1h.events=" + highCount);
            System.out.println("threshold.0.shouldCommit=" + zeroEligible);
            System.out.println("threshold.0.events=" + zeroCount);
        } finally {
            Files.deleteIfExists(high);
            Files.deleteIfExists(zero);
        }
    }
}
~~~

Commands:

~~~bash
javac --release 11 -encoding UTF-8 JfrThresholdDemo.java
java JfrThresholdDemo
~~~

**Verified exact stdout:**

~~~text
threshold.1h.shouldCommit=false
threshold.1h.events=0
threshold.0.shouldCommit=true
threshold.0.events=1
~~~

`@Threshold("5 ms")` sets the default, while each recording calls `withThreshold` to configure itself. The program compiled and ran on JDK 24 targeting Java 11 source/API; do not assume every release/provider has identical micro-timing.

## 9. Reading `RecordedEvent` and Business Durations

`RecordingFile.readAllEvents(Path)` is convenient for small files. Use `RecordedEvent` to retrieve:

| Method | Value |
| --- | --- |
| `getEventType().getName()` | Event identifier, e.g. `demo.OrderProcessing`. |
| `getStartTime()` | Event start timestamp. |
| `getEndTime()` | Event end timestamp. |
| `getDuration()` | Elapsed `java.time.Duration` of the event. |
| `getString("result")` | Outcome field. |
| `getInt("itemCount")` | Numeric event field. |
| `getThread()` | Thread metadata (if available). |
| `getStackTrace()` | Stack trace if recorded. |

Example:

~~~java
for (RecordedEvent e : RecordingFile.readAllEvents(file)) {
    if ("demo.OrderProcessing".equals(e.getEventType().getName())) {
        Duration elapsed = e.getDuration();
        String result = e.getString("result");
        System.out.println(result + ": " + elapsed.toMillis() + " ms");
    }
}
~~~

**Illustrative snippet:** output varies with actual execution speed; do not put a fixed value in expected stdout.

**Large files:** `readAllEvents` loads all events into memory; for multi-GB files, use a streaming reader:

~~~java
try (RecordingFile input = new RecordingFile(path)) {
    while (input.hasMoreEvents()) {
        RecordedEvent event = input.readEvent();
        if ("demo.OrderProcessing".equals(event.getEventType().getName())) {
            consume(event);
        }
    }
}
~~~

`consume` and `path` are application-defined. Never read untrusted JFR files without resource bounds; recordings can contain stack traces, class names, paths, and internal data.

## 10. Ending Events When Using `CompletableFuture`

A common mistake with async code:

~~~java
event.begin();
CompletableFuture<Result> future = service.startAsync();
event.end(); // WRONG if you want to measure until the future completes.
event.commit();
return future;
~~~

If `startAsync` returns a future immediately, the duration measured above **is only task submission time**, not end-to-end business processing.

A better illustrative pattern:

~~~java
OrderEvent event = new OrderEvent();
event.operation = "async-order";
event.begin();

CompletableFuture<Result> future;
try {
    future = service.startAsync();
} catch (RuntimeException startFailure) {
    event.result = "FAILED";
    event.errorCode = "START";
    event.end();
    if (event.shouldCommit()) event.commit();
    throw startFailure;
}

return future.whenComplete((result, failure) -> {
    event.result = failure == null ? "OK" : "FAILED";
    event.errorCode = failure == null ? "NONE" : "ASYNC";
    event.end();
    if (event.shouldCommit()) event.commit();
});
~~~

**Illustrative snippet**, where `Result`/`service` are application types/functions. If cancellation/timeouts have paths independent of the callback, use a terminal guard (e.g., `AtomicBoolean.compareAndSet`) to guarantee **each event ends and commits at most once**. If a future never completes, no event may be recorded; add timeouts/watchdogs to protect the business flow.

A JFR event **is not automatically a distributed trace**, and callbacks can execute on another thread; do not treat the thread attached to the event as all threads involved. For cross-process correlation, combine with tracing that propagates trace/span context and uses managed clocks.

## 11. Instrumentation Must Not Alter Business Logic

**Wrong:**

~~~java
if (event.isEnabled()) {
    validateOrder(); // Does not run when JFR is off.
}
~~~

**Right:**

~~~java
validateOrder();
if (event.isEnabled()) {
    event.operation = safeOperationCode(); // Optional metadata only.
}
~~~

If JFR is disabled, business logic must run identically. Use `isEnabled` and `shouldCommit` to skip **optional instrumentation cost**, never as conditional flags controlling authorization, transactions, or validation.

JFR incurs overhead from allocating event objects, collecting stack traces, metadata, buffering, and files; select useful event types, tune thresholds, disable unnecessary stack traces, avoid large Strings, and benchmark performance under real workloads. Never start/stop/dump a recording per call.

## 12. Computing Percentiles from JFR Can Be Biased by Thresholds

~~~text
10,000 business operations:
  9,900 operations run 10–40 ms
    100 operations run 150–500 ms

threshold = 100 ms
  recording may contain only the 100 slow operations

p95(recorded events) DIFFERS FROM p95(10,000 operations).
~~~

If JFR only captures slow events, the dataset in the file has **selection bias**. Never use percentiles of threshold-filtered events as service-wide latency SLAs. Use unfiltered histogram/counter metrics for SLAs, and JFR to diagnose why slow events happened.

An event having positive duration also does not tell you whether the service failed or succeeded unless you record `result`; therefore, outcome/error fields are necessary. `RecordedEvent.getDuration()` also does not tell you on its own how much time was spent in CPU, database, or remote APIs.

## 13. Automated Testing with JUnit Jupiter 5.x

JUnit is an external dependency outside the JDK. If your project already has Jupiter 5.x and a Java 11-compatible test runner, you can place `BusinessJfrDemoTest.java` in the same package as `BusinessJfrDemo.java`:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;
import java.util.stream.Collectors;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class BusinessJfrDemoTest {
    @Test
    void bothBusinessOutcomesHaveDuration() throws Exception {
        Path file = Files.createTempFile("jfr-test-", ".jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.enable(BusinessJfrDemo.OrderEvent.class)
                    .withThreshold(Duration.ZERO);
                recording.start();
                assertEquals("ok", BusinessJfrDemo.process(false));
                assertThrows(IllegalArgumentException.class,
                    () -> BusinessJfrDemo.process(true));
                recording.stop();
                recording.dump(file);
            }

            List<RecordedEvent> events =
                RecordingFile.readAllEvents(file).stream()
                    .filter(e -> "demo.OrderProcessing".equals(
                        e.getEventType().getName()))
                    .collect(Collectors.toList());

            assertEquals(2, events.size());
            assertEquals(1, events.stream()
                .filter(e -> "OK".equals(e.getString("result"))).count());
            assertEquals(1, events.stream()
                .filter(e -> "FAILED".equals(e.getString("result"))).count());
            assertTrue(events.stream().allMatch(
                e -> e.getDuration().compareTo(Duration.ZERO) > 0));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

**Note:** the JUnit test is provided as a Java 11 source-compatible example and **was not executed separately in this run**; the two standalone demos above were compiled and executed. JFR tests require CI environments with permissions to create recordings/files and the `jdk.jfr` module.

### 13.1. Recommended Test Matrix

| Case | Expectation |
| --- | --- |
| Success | OK event present, duration > 0. |
| Validation failure | FAILED event present, exception still propagates. |
| Recording disabled | `isEnabled() == false`, business still runs. |
| High threshold | `shouldCommit() == false` for short events. |
| Threshold 0 | Short events can be recorded. |
| Begin not called | Instant event, not treated as a business call duration. |
| Begin + commit without end | Implicit end at commit. |
| Async future | End on future completion, not on method return. |
| Large file | Use `RecordingFile` streaming to reduce heap usage. |
| JDK 11 runtime | Compile and run on actual target JVM, not just `--release 11`. |

## 14. Reading Recordings in Operations

The JDK ships the `jfr` command-line utility. Given an actually saved `recording.jfr` file (the demos delete temp files):

~~~bash
jfr summary recording.jfr
jfr print --events demo.OrderProcessing recording.jfr
~~~

You can open files in JDK Mission Control to inspect the timeline of business events alongside GC, threads, CPU, and I/O. If an event is missing, check in order: whether the recording started in time, event enabled state, threshold, `@Name`, begin/end scope, right process file, and stop/dump/retention steps.

**Security:** JFR files can contain stack traces, class names, thread names, file paths, custom fields, and internal info. Enforce read permissions, retention, encryption-at-rest, and sharing policies; never upload raw production recordings to public issues without scrubbing.

## 15. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling only `commit()` and calling it duration | Instant event. | `begin/end` around business work. |
| `begin` halfway through logic | Duration misses initial steps. | Set proper scope. |
| `end` before transaction commit | Misses DB commit time. | End per "success" contract. |
| Missing `finally` | Events lost on exception paths. | Catch status + finally end/commit. |
| Setting `result=OK` upfront | Failures can be misreported as OK. | Set after success. |
| Omitting `end` then computing slow metadata before commit | Inflates duration erroneously. | End before enrichment. |
| `shouldCommit` before `end` | Checks threshold before duration is finalized. | Call after end. |
| Using `isEnabled` instead of `shouldCommit` | Enabled event may still be filtered by threshold. | Understand both checks. |
| Using threshold as a business timeout | Work does not auto-stop. | Separate timeout/cancellation. |
| Dumping recording after every request | Massive overhead. | Commit events; dump per lifecycle. |
| Sharing one Event across threads | Races, corrupt fields/spans. | One event per operation. |
| Measuring future until method return | Excludes async completion. | End in terminal callback. |
| Computing p95 from filtered events | Severe bias. | Use unfiltered metrics for SLOs. |
| Treating `getDuration` as CPU time | Wrong since elapsed includes waits. | Separate CPU/thread diagnostics. |
| `Map`/`List` fields | Not serialized as expected. | Supported primitives and short Strings. |
| Writing tokens/emails/raw SQL | PII leak in recordings. | Safe error/operation codes. |
| `readAllEvents` for huge files | Exhausts heap. | Use `hasMoreEvents/readEvent`. |
| Testing on JDK 24 and claiming JVM 11 verified | Target runtime not proven. | JDK 11 CI job. |

## 16. Practice Exercises

1. **Scope:** Sketch three events `OrderTotal`, `DbWrite`, `PaymentCall`; explain why their durations overlap and cannot simply be summed.
2. **Exception:** Write a `try/finally` pattern that always records FAILED if business logic throws `IllegalArgumentException` without swallowing the exception.
3. **Threshold:** A recording overrides `@Threshold("10 ms")` with 100 ms. Is a 50 ms event recorded in that recording? **No**.
4. **Enabled vs shouldCommit:** Recording enabled, 3 ms event, 10 ms threshold: `isEnabled()==true`, `shouldCommit()==false` after end.
5. **Implicit end:** In `begin(); work(); metadata(); commit();`, is `metadata()` included in the duration? **Yes**, when `end()` is not called beforehand.
6. **Runnable:** Run `BusinessJfrDemo.java` and verify two events and five stdout lines. Why not assert exact 35 ms?
7. **Threshold demo:** Change the 1-hour threshold to 50 ms and add ~100 ms of work; explain flaky timing risks in tests.
8. **Async:** For a future completing after 700 ms, choose the `end` point and how to prevent double commits on timeout/cancel.
9. **Privacy:** Replace raw user IDs/exception strings with low-cardinality operation/result/errorCode fields.
10. **SLA:** Why can't JFR capturing only slow events be used to compute overall traffic p95?
11. **Streaming:** Read a large JFR file with `RecordingFile` event-by-event, filtering by custom event name.
12. **CI:** Build a test matrix covering a JDK 11 runtime and a newer JDK, verifying custom events, thresholds, dump/read, and schema.

## 17. Checklist and Sources

**Checklist:** pick exact scope; create dedicated event instance; `begin` before work, `end` at business completion; record outcome before commit including errors; `shouldCommit` after end; deliberate thresholds; recording start/stop/dump decoupled from business logic; do not confuse duration with CPU, timeout, or SLO; keep files and fields free of PII; test on Java 11 runtime and real JFR files.

**Official sources:**

- [Java SE 11 — jdk.jfr.Event](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html): begin, end, commit, isEnabled, shouldCommit.
- [Java SE 11 — jdk.jfr package](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/package-summary.html): defining events, supported field types, and threshold settings.
- [Java SE 11 — jdk.jfr.Recording](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html): recording lifecycle.
- [Java SE 11 — EventSettings](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): withThreshold, withoutStackTrace.
- [Java SE 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading events from JFR files.
- [Java SE 11 — RecordedEvent](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): timestamps, duration, and fields.
- [JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): JFR as part of the JDK platform.

**Remember:** `begin()` marks the start time, `end()` **locks in the business duration**, and `commit()` submits the event (implicitly ending if `end` was omitted). `isEnabled()` only reflects enablement; `shouldCommit()` also evaluates thresholds. For accurate observability, define scope clearly, preserve error paths via finally, read duration from `RecordedEvent`, and never conflate elapsed time with CPU time, timeouts, SLAs, or distributed tracing.