# Reading JFR Recordings — Correlating Business Events with JVM Events (Java 11+)

## Learning Objectives

**Java Flight Recorder (JFR)** records events emitted by the JVM as well as custom events explicitly defined by the application. A single recording can simultaneously contain `jdk.ThreadSleep`, `jdk.GarbageCollection`, `jdk.SocketRead`, `jdk.ExecutionSample`, and a business event such as `demo.BusinessAction`. However, having those events in the same file **does not automatically tell you which JVM event belongs to which request or caused which delay**.

This lesson walks through **reading JFR recordings and correlating business events with JVM events** using **Java 11** APIs that remain applicable on modern JDKs. Topics include correlation by time, thread, and correlation ID; synchronous/asynchronous cases; sampling and event threshold limitations; a runnable Java 11 program, false-positive guard tests, a production workflow, and exercises.

By the end of this lesson, you will know how to:

1. Define a custom business event with `requestId`, `operation`, `success`, quantitative data, and start/end timing.
2. Enable custom events alongside JVM events in one recording and write to a `.jfr` file.
3. Read `RecordingFile`, `RecordedEvent`, `RecordedThread`, event names, durations, thread IDs, start/end times, and stack traces.
4. Match JVM events to a **synchronous business event** via **same thread + time interval**.
5. Match an **asynchronous child event** to its parent via an **explicitly propagated correlation ID**, then match JVM events on the child's thread.
6. Test for false positives: a `ThreadSleep` outside every request must not be wrongly attributed to a request solely for sharing a thread.
7. Understand correlation vs. causation: observing GC/CPU/sleep alongside a slow request is not sufficient to confirm root cause.
8. Handle missing events due to thresholds, sampling, retention, different JVMs, clock skew, thread pooling, or faulty context propagation.
9. Test code with `javac --release 11` and record exact output, avoiding APIs introduced only on newer JDKs.

**Special Note:** prefer JFR APIs that remain current. Do not rely on `-XX:+UnlockCommercialFeatures` or legacy commercial licensing mechanisms obsolete since before Java 11. Tools added in newer JDKs are not required for Java 11 source.

## 1. Problem: Which JVM Events Relate to a "Slow Request"?

Suppose an application processes two business operations:

```text
Same JVM / same JFR recording span

MAIN THREAD:
  [BusinessAction req-A ------------------]
       [jdk.ThreadSleep 130ms]
                         [ThreadSleep 75ms]   (outside transactions)
                                              [BusinessAction req-B -------------]
                                                  [jdk.ThreadSleep 130ms]

WORKER THREAD:
       [AsyncStage req-A ----]
          [jdk.ThreadSleep 55ms]
```

In the recording:

- `demo.BusinessAction` and `demo.AsyncStage` are emitted by the application, explicitly recording `requestId`.
- `jdk.ThreadSleep` is provided by the JVM, carrying timing/thread, **with no `requestId`**.
- One sleep intentionally sits **outside both A and B**; if an algorithm groups only by thread ID, it can be misattributed.
- `AsyncStage` shares ID `req-A` yet runs on a different thread; grouping only by thread ID fails to link it to its parent.

When reading the file, distinguish **three levels of linkage**:

| Level | Evidence | What Can Be Concluded | What Cannot Be Concluded |
| --- | --- | --- | --- |
| **Explicit ID** | Two custom events share the same request/trace ID | Both belong to the application-defined context | That the JVM verified the ID or that they have parent-child causality |
| **Thread + interval** | Built-in event shares the Java thread and falls inside the business time window | The event occurred during that thread's execution window | That it definitely caused a business failure |
| **JVM-wide overlap** | GC/CPU/heap events overlap in time and JVM | A JVM fluctuation occurred worth investigating | That fluctuation was the sole cause of latency |

**Correlation does not equal causation.** In the demo we know the code calls `Thread.sleep`, so sleeping contributes to duration; in real systems, overlapping timestamps alone cannot support concluding "GC caused the slow request".

## 2. Foundational Data in a RecordedEvent

The following APIs are in the `jdk.jfr.consumer` module since Java 11:

| API | Data | Note |
| --- | --- | --- |
| `e.getEventType().getName()` | Event type name, e.g., `demo.BusinessAction` | Use event name; do not hardcode numeric IDs |
| `e.getStartTime()` | `Instant` when event started | Instant events have equal start/end |
| `e.getEndTime()` | `Instant` when event ended | Used for interval comparisons |
| `e.getDuration()` | `Duration` elapsed time | Not automatically equal to CPU time |
| `e.getThread()` | `RecordedThread` or `null` | Many JVM-wide events have no Java thread |
| `e.getStackTrace()` | `RecordedStackTrace` or `null` | May be disabled or truncated |
| `e.getString("requestId")` | ID from custom event field | Do not call on events lacking that field |
| `e.getBoolean("success")` | Boolean outcome of custom event | Outcome recorded by the application |
| `e.getLong("payloadBytes")` | Byte count from custom event | Annotation only describes the unit |
| `e.getFields()` | Metadata for checking schema | Helpful across multiple event versions |

On `RecordedThread`:

- `getJavaThreadId()`: value corresponding to `Thread.getId()`; may be **-1** if not a Java thread.
- `getId()`: ID used by JFR for the thread within the JVM lifetime; not identical to the Java thread ID.
- `getJavaName()`: Java thread name, may be `null` or duplicated across threads.

When joining on Java thread, you must **check that the thread is non-null and the Java thread ID is valid**. Do not treat `-1 == -1` or two `null`s as evidence that two events share a thread.

### Elapsed Time Differs from CPU Time

If a business event has `getDuration() = 130ms`, that can include:

- CPU executing Java/native code.
- Waiting on locks, conditions, thread parks, or sleeps.
- Network/file I/O blocking.
- Waiting for thread scheduling.
- GC pauses or system time affected by the runtime.

Do not convert every 130 ms into "consumed 130 ms of CPU". To categorize, combine relevant events/thread states/stacks and metrics.

## 3. Defining Custom Business Events with Correlation IDs

An event type should have a namespaced name, low-sensitivity business fields, and clear duration.

```java
@Name("demo.BusinessAction")
@Label("Business action")
@Description("One business operation with a non-sensitive test ID")
@Category({"Example", "Business"})
static final class BusinessAction extends Event {
    @Label("Request ID")
    String requestId;

    @Label("Operation")
    String operation;

    @DataAmount(DataAmount.BYTES)
    long payloadBytes;

    boolean success;
}
```

This is an **illustrative declaration**, not standalone. The complete definition is in the section 7 program.

**Schema semantics:**

- `@Name` identifies the event as `demo.BusinessAction` when reading the file or filtering with `jfr print`.
- `requestId` is **application-created and propagated context**, not automatically attached by the JVM to `ThreadSleep`, `GC`, or `SocketRead`.
- `operation` should be from a low-cardinality catalog (like `reserve`, `cancel`), not full URLs containing personal data.
- `success` is determined by business logic, not inferred from JFR writing the event successfully.
- `payloadBytes` must actually be measured in bytes; `@DataAmount(BYTES)` **does not convert** values if code passes bits.

**Security rule:** correlation IDs should be test strings or safe IDs, containing no emails, phone numbers, JWTs, access tokens, card numbers, secrets, customer data, or request payloads. JFR files may be exported/shared with operations teams, so access controls and retention must apply.

### A Code-Scoped Business Duration

```java
BusinessAction action = new BusinessAction();
action.requestId = safeRequestId;
action.operation = "reserve";
action.begin();

try {
    doBusinessWork();
    action.success = true;
} finally {
    action.end();
    action.commit();
}
```

This is an illustrative snippet with application-defined `safeRequestId`/`doBusinessWork()`. Call `begin()` and `end()` at the boundaries you want to measure; if placed only around a DB call, the event **does not represent** the entire request from the gateway. On exceptions, record the appropriate outcome in `finally` without masking the original error or logging sensitive payloads.

### Java 11 Event API

- `Event.begin()` starts the interval.
- `Event.end()` ends the interval.
- `Event.commit()` records payload and timestamp/duration according to settings.
- `Event.isEnabled()` and `Event.shouldCommit()` help avoid computing expensive payloads if the event will not be recorded.
- `@Label/@Description/@Category` and unit annotations are metadata, **not validation or data-masking mechanisms**.

Do not assume `commit` noticeably slows every request; JFR is generally optimized, though overhead depends on event rate, stack traces, and recording settings.

## 4. Enabling Business Events and JVM Events in the Same Recording

Java 11 code:

```java
try (Recording recording = new Recording()) {
    recording.enable(BusinessAction.class)
            .withThreshold(Duration.ZERO)
            .withStackTrace();
    recording.enable("jdk.ThreadSleep")
            .withThreshold(Duration.ZERO)
            .withStackTrace();

    recording.start();
    // Emit business events and related JVM events.
    recording.stop();
    recording.dump(file);
}
```

This is an **illustrative snippet** requiring `BusinessAction`, `Duration`, and `Path file`. Section 7's runnable example also enables custom `AsyncStage`.

Why enable explicitly?

- If an event type is not enabled, JFR may not record it.
- For `jdk.ThreadSleep`, `withThreshold(Duration.ZERO)` captures even short sleeps in the fixture.
- `withStackTrace()` enables call-path inspection, though stack collection incurs cost.
- `Recording.start/stop/dump` creates a `.jfr` file for offline analysis.
- In the fixture, `recording.dump(file)` runs **after stop**; this is the Java API, differing in syntax from `jcmd JFR.dump`, though both export recording data.

**Do not enable all events and all stacks with zero threshold indefinitely in production.** For high-load environments, use `default`/`profile` or a custom JFC, bound duration/retention, and measure overhead.

### Working with an Already-Running JVM via `jcmd`

If the program already has custom event classes firing regularly, you can record JFR without embedding a recorder in business source:

```bash
jcmd -l
jcmd 12345 JFR.start name=Incident settings=profile disk=true maxage=10m maxsize=64m
jcmd 12345 JFR.check
jcmd 12345 JFR.dump name=Incident filename=incident.jfr
jcmd 12345 JFR.stop name=Incident
```

`12345` is only an illustrative PID. The `profile` settings **do not guarantee** enabling every custom/JVM event/threshold you need; check the JFC and `jcmd PID help JFR.start` on the actual JVM. `JFR.dump` takes a snapshot without **stopping** the recording; `JFR.stop` ends it.

## 5. Reading JFR Files: APIs, Schema, and Handling Large Sizes

Small example:

```java
List<RecordedEvent> all = RecordingFile.readAllEvents(file);

for (RecordedEvent e : all) {
    System.out.println(e.getEventType().getName());
    System.out.println(e.getStartTime());
    System.out.println(e.getEndTime());
}
```

This is an illustrative snippet requiring imports and `Path file`. **Call `getString("requestId")` only** on event types that actually have this field (such as `demo.BusinessAction`, `demo.AsyncStage`); JVM event `jdk.ThreadSleep` lacks that context.

### When `.jfr` Files Are Large: Read Event-by-Event

Java 11 Javadoc notes `RecordingFile.readAllEvents(Path)` is intended for small cases, not an efficient way to read very large files. Use:

```java
try (RecordingFile reader = new RecordingFile(file)) {
    while (reader.hasMoreEvents()) {
        RecordedEvent e = reader.readEvent();
        // Filter event types, time window, store aggregated data.
    }
}
```

This is an illustrative snippet; if you add **all** events to an unbounded `List` yourself, you can still exhaust the heap. For large recordings, keep only the subset needed for analysis, bucket by time ranges, or build an appropriate index. Open JFR files only from trusted sources, control I/O, and restrict sensitive data.

### Do Not Assume the Event List Is in Business Order

JFR writes data from multiple threads/chunks; file order is not proof of causality among concurrent operations. Use `Instant` start/end to sort timelines and keep parent/child IDs.

If sorting a `List`:

```java
List<RecordedEvent> ordered = new ArrayList<>(all);
ordered.sort(Comparator.comparing(
        RecordedEvent::getStartTime));
```

This is an illustrative snippet importing `ArrayList`, `Comparator`, and `List`. **Do not sort the `List` returned by `readAllEvents` directly** without knowing whether it is modifiable: Javadoc does not guarantee it.

### Distinguishing One JVM from Multiple JVMs

- Java thread IDs are meaningful only within **one JVM's scope**.
- Timestamps within the same recording build a relative timeline; joining across hosts requires accounting for clock skew.
- If multiple snapshots from the same recording overlap, handle duplicate events/time windows to avoid double counting.
- If recording started after the incident, earlier events cannot be recovered.
- Sampling, thresholds, and repository retention can drop data.

## 6. Matching Algorithms: Thread + Time Window and Explicit IDs

### 6.1. Same-Thread Containment

For a JVM event `jvm` and business span `business`, a **strictly contained** condition is:

```text
jvm.startTime >= business.startTime
jvm.endTime   <= business.endTime
jvm.javaThreadId == business.javaThreadId
```

Java:

```java
private static boolean within(
        RecordedEvent inner, RecordedEvent outer) {
    Instant s = inner.getStartTime();
    Instant e = inner.getEndTime();
    return !s.isBefore(outer.getStartTime())
            && !e.isAfter(outer.getEndTime());
}
```

Uses `java.time.Instant`. For Java thread:

```java
private static long threadId(RecordedEvent e) {
    RecordedThread t = e.getThread();
    return t == null ? -1L : t.getJavaThreadId();
}
```

In **general-purpose code**, exclude `threadId <= 0` from joins; `-1` means "no Java thread", not a shared thread. Section 7's sample uses `jdk.ThreadSleep` and custom events that have valid Java threads.

**Why require both conditions?** Thread pools typically execute A, B, C sequentially on the same thread. Grouping only by thread wrongly attributes a sleep between A and B. Comparing only timestamps wrongly attributes another concurrent worker's sleep to A.

### 6.2. Time Overlap vs. Containment

A JVM event can **partially overlap** a request without lying wholly inside the interval:

```text
contained:   child.start >= parent.start AND child.end <= parent.end
overlap:     a.start < b.end AND b.start < a.end
             (for two duration intervals of positive length)
```

- `contained` fits short events happening inside a specific stage.
- `overlap` fits analyzing GC pauses/long lock waits alongside business intervals.
- Instant events with `start=end` need a separate interval check; do not blindly apply zero-length overlap conditions.
- Overlaps may match multiple parent requests; explicitly note the **confidence** level.

A `jdk.GarbageCollection` event does not necessarily carry a Java thread with request context; match **same JVM + time overlap** to form a hypothesis, then inspect pause durations and other metrics before concluding.

### 6.3. Cross-Thread: ID First, Thread/Time Second

When request `req-A` dispatches a task to a worker:

```text
main thread:
  BusinessAction(requestId=req-A)
         |
         +-- submit task with req-A context
                    |
worker thread:      v
  AsyncStage(requestId=req-A)
         |
         +-- jdk.ThreadSleep (worker thread, inside stage)
```

Reasoning chain:

1. `BusinessAction(req-A) ↔ AsyncStage(req-A)`: joined directly via the explicit ID propagated by the app.
2. `AsyncStage(req-A) ↔ jdk.ThreadSleep(worker)`: joined via same worker thread + stage window.
3. `BusinessAction(req-A) ↔ jdk.ThreadSleep(main)`: joined via same main thread + business window.

**JVM events have no natural `requestId`.** They are linked through a custom stage carrying the ID. Without emitting a stage event or propagating context, the JFR file may lack sufficient data to link worker JVM events back to request A.

### 6.4. Factors Causing False Positives

- Nested spans on the same thread and time window.
- One thread interleaving multiple logical requests.
- Async tasks dispatched and finishing after the parent event already committed.
- Concurrent background work unrelated to the request.
- Retries/fan-out producing multiple stages with the same request ID.
- Uncleaned `ThreadLocal` context leaving stale IDs on pooled threads.
- Reused worker threads and duplicate thread names.
- Events committed on a different thread from where the duration began.
- Missing events due to thresholds/sampling.

**Solution:** with multiple spans, add `spanId`/`parentSpanId` and clear parent-child rules; do not force an event onto a single parent solely from thread+time.

## 7. Complete Java 11 Program, Compiled and Run

The `JfrBusinessCorrelationDemo.java` example creates **two business requests**, one **async child**, one out-of-transaction sleep, and `jdk.ThreadSleep` events inside them. The recording writes to a JFR file; the consumer reads it back and asserts every result.

This is a controlled fixture, **not a production request handler or distributed tracer**. It needs no libraries outside the JDK and uses no `HexFormat`, `RecordingStream`, or newer JDK APIs unavailable in Java 11.

### 7.1. Source Code

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;
import jdk.jfr.Category;
import jdk.jfr.DataAmount;
import jdk.jfr.Description;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedThread;
import jdk.jfr.consumer.RecordingFile;

public final class JfrBusinessCorrelationDemo {
    @Name("demo.BusinessAction")
    @Label("Business action")
    @Description("One business operation with a non-sensitive test ID")
    @Category({"Example", "Business"})
    static final class BusinessAction extends Event {
        @Label("Request ID")
        String requestId;
        @Label("Operation")
        String operation;
        @DataAmount(DataAmount.BYTES)
        long payloadBytes;
        boolean success;
    }

    @Name("demo.AsyncStage")
    @Label("Async processing stage")
    @Category({"Example", "Business"})
    static final class AsyncStage extends Event {
        @Label("Request ID")
        String requestId;
        String stageName;
    }

    private static void perform(String requestId, boolean async)
            throws InterruptedException {
        BusinessAction action = new BusinessAction();
        action.requestId = requestId;
        action.operation = "reserve";
        action.payloadBytes = 2048L;
        action.begin();

        AtomicReference<Throwable> workerFailure =
                new AtomicReference<>();
        Thread worker = null;
        if (async) {
            worker = new Thread(() -> {
                try {
                    AsyncStage stage = new AsyncStage();
                    stage.requestId = requestId;
                    stage.stageName = "inventory";
                    stage.begin();
                    Thread.sleep(55);
                    stage.end();
                    stage.commit();
                } catch (Throwable ex) {
                    workerFailure.set(ex);
                }
            }, "inventory-worker");
            worker.start();
        }

        Thread.sleep(130);
        if (worker != null) {
            worker.join();
            if (workerFailure.get() != null) {
                throw new IllegalStateException(
                        "Async worker failed", workerFailure.get());
            }
        }
        action.success = true;
        action.end();
        action.commit();
    }

    private static long threadId(RecordedEvent event) {
        RecordedThread thread = event.getThread();
        return thread == null ? -1L : thread.getJavaThreadId();
    }

    private static boolean within(RecordedEvent inner,
            RecordedEvent outer) {
        Instant s = inner.getStartTime();
        Instant e = inner.getEndTime();
        return !s.isBefore(outer.getStartTime())
                && !e.isAfter(outer.getEndTime());
    }

    private static int countSleepInside(
            List<RecordedEvent> sleeps, RecordedEvent span) {
        int count = 0;
        for (RecordedEvent sleep : sleeps) {
            if (threadId(sleep) == threadId(span)
                    && within(sleep, span)) {
                count++;
            }
        }
        return count;
    }

    private static RecordedEvent find(
            List<RecordedEvent> events,
            String name, String requestId) {
        RecordedEvent found = null;
        for (RecordedEvent event : events) {
            if (name.equals(event.getEventType().getName())
                    && requestId.equals(event.getString("requestId"))) {
                if (found != null) {
                    throw new AssertionError(
                            "Duplicate event " + name);
                }
                found = event;
            }
        }
        if (found == null) {
            throw new AssertionError("Missing event " + name);
        }
        return found;
    }

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("jfr-business-", ".jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.enable(BusinessAction.class)
                        .withThreshold(Duration.ZERO)
                        .withStackTrace();
                recording.enable(AsyncStage.class)
                        .withThreshold(Duration.ZERO)
                        .withStackTrace();
                recording.enable("jdk.ThreadSleep")
                        .withThreshold(Duration.ZERO)
                        .withStackTrace();
                recording.start();

                perform("req-demo-A", true);
                Thread.sleep(75); // Outside any business operation.
                perform("req-demo-B", false);

                recording.stop();
                recording.dump(file);
            }

            List<RecordedEvent> all =
                    RecordingFile.readAllEvents(file);
            List<RecordedEvent> sleeps = new ArrayList<>();
            int businessCount = 0;
            for (RecordedEvent event : all) {
                String name = event.getEventType().getName();
                if ("jdk.ThreadSleep".equals(name)) {
                    sleeps.add(event);
                }
                if ("demo.BusinessAction".equals(name)) {
                    businessCount++;
                }
            }

            RecordedEvent a = find(
                    all, "demo.BusinessAction", "req-demo-A");
            RecordedEvent b = find(
                    all, "demo.BusinessAction", "req-demo-B");
            RecordedEvent async = find(
                    all, "demo.AsyncStage", "req-demo-A");

            int aSleep = countSleepInside(sleeps, a);
            int bSleep = countSleepInside(sleeps, b);
            int asyncSleep = countSleepInside(sleeps, async);
            int outsideMain = 0;
            for (RecordedEvent sleep : sleeps) {
                if (threadId(sleep) == threadId(a)
                        && !within(sleep, a)
                        && !within(sleep, b)) {
                    outsideMain++;
                }
            }

            boolean asyncDifferentThread = threadId(async) > 0
                    && threadId(async) != threadId(a);
            boolean asyncInsideBusiness = within(async, a);
            boolean stackPresent = a.getStackTrace() != null
                    && !a.getStackTrace().getFrames().isEmpty()
                    && async.getStackTrace() != null
                    && !async.getStackTrace().getFrames().isEmpty();
            boolean successValues = a.getBoolean("success")
                    && b.getBoolean("success")
                    && a.getLong("payloadBytes") == 2048
                    && b.getLong("payloadBytes") == 2048;
            boolean intervalsValid =
                    a.getDuration().toMillis() >= 100
                    && b.getDuration().toMillis() >= 100;

            if (businessCount != 2 || sleeps.size() < 4
                    || aSleep != 1 || bSleep != 1
                    || asyncSleep != 1 || outsideMain != 1
                    || !asyncDifferentThread || !asyncInsideBusiness
                    || !stackPresent || !successValues
                    || !intervalsValid) {
                throw new AssertionError(
                        "JFR correlation failed: "
                        + "business=" + businessCount
                        + ", sleeps=" + sleeps.size()
                        + ", a=" + aSleep + ", b=" + bSleep
                        + ", async=" + asyncSleep
                        + ", outside=" + outsideMain);
            }

            System.out.println("businessCount=" + businessCount);
            System.out.println("threadSleepEventsAtLeast4="
                    + (sleeps.size() >= 4));
            System.out.println("sameThreadSleepA=" + aSleep);
            System.out.println("sameThreadSleepB=" + bSleep);
            System.out.println(
                    "outsideBusinessSleep=" + outsideMain);
            System.out.println("asyncMatchedByRequestId=true");
            System.out.println(
                    "asyncDifferentThread=" + asyncDifferentThread);
            System.out.println(
                    "asyncWithinBusiness=" + asyncInsideBusiness);
            System.out.println("asyncThreadSleep=" + asyncSleep);
            System.out.println(
                    "businessStacksPresent=" + stackPresent);
            System.out.println(
                    "payloadAndSuccessValid=" + successValues);
            System.out.println(
                    "durationsAtLeast100ms=" + intervalsValid);
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

**On thread checks:** the `countSleepInside` helper in this fixture only encounters events attached to Java threads with valid IDs; in general production data, check `threadId > 0` before comparing. Two events both having `-1` must not be counted as the same thread. The program prints concise test output, **without printing raw `.jfr`, stack traces, or request payloads**.

### 7.2. Run Commands

Save the file as `JfrBusinessCorrelationDemo.java` and run:

```bash
javac --release 11 -encoding UTF-8 JfrBusinessCorrelationDemo.java
java JfrBusinessCorrelationDemo
```

**Verified stdout after compiling targeting Java 11 and running on a JFR-enabled JDK:**

```text
businessCount=2
threadSleepEventsAtLeast4=true
sameThreadSleepA=1
sameThreadSleepB=1
outsideBusinessSleep=1
asyncMatchedByRequestId=true
asyncDifferentThread=true
asyncWithinBusiness=true
asyncThreadSleep=1
businessStacksPresent=true
payloadAndSuccessValid=true
durationsAtLeast100ms=true
```

The program **compiled with `javac --release 11 -encoding UTF-8` and ran successfully**. It verifies results before printing; if an expected JVM event is missing or mis-matched, it throws `AssertionError`. This is a fixture with intentional timing/sleeps, not a guarantee that every JDK will always capture the exact same count of background events under every configuration.

**Java 11 note:** compiling with `--release 11` on a newer JDK proves the code uses Java 11-targeted APIs/classfiles. To prove **JDK 11 runtime** compatibility for a product, CI must also actually run on JDK 11. Do not infer runtime verification from compilation alone.

### 7.3. Explaining the Assertions

| Output | Proves |
| --- | --- |
| `businessCount=2` | Two business events carrying `req-A` and `req-B` exist |
| `threadSleepEventsAtLeast4=true` | At least the 4 intentional sleeps were captured by JFR; does not hardcode all background sleeps |
| `sameThreadSleepA=1` | One sleep on the main thread lies within interval A |
| `sameThreadSleepB=1` | One sleep on the main thread lies within interval B |
| `outsideBusinessSleep=1` | The sleep between A/B was not wrongly attributed |
| `asyncMatchedByRequestId=true` | The child event carries the same `req-A`, propagated by the app |
| `asyncDifferentThread=true` | The async stage is not on the main thread |
| `asyncWithinBusiness=true` | The async stage lies inside window A |
| `asyncThreadSleep=1` | One sleep on the worker lies inside the stage |
| `businessStacksPresent=true` | JFR captured stacks for business/async events |
| `payloadAndSuccessValid=true` | Business fields were read accurately |
| `durationsAtLeast100ms=true` | Both business spans contain at least a 100 ms sleep |

**Warning against over-inference:** `asyncMatchedByRequestId=true` is a **test result label**, not a `requestId` field natively present on `jdk.ThreadSleep`. The application layer creates custom events to build the evidence chain.

### 7.4. Why Include an Out-of-Request Sleep?

The 75 ms sleep sits between the two business durations on the same main thread. If a query only did:

```text
WHERE jvm.threadId = business.threadId
```

it could wrongly attach the out-of-transaction sleep to A or B. Correct tests require **both same thread and time window**. For events overlapping multiple parent spans, manage `spanId/parentSpanId` or a deepest-enclosing-span rule.

### 7.5. What Does the Async Stage Illustrate?

The async stage starts on `inventory-worker`, sharing `requestId` `req-A` on a different thread. The JVM `ThreadSleep` inside the worker cannot be matched to business event A's thread; it is linked to request A only by:

```text
req-A BusinessAction
       |
       | explicit requestId
       v
req-A AsyncStage on worker
       |
       | worker thread + stage interval
       v
jdk.ThreadSleep on worker
```

This pattern scales when an application creates multiple child stages with propagated IDs. In distributed systems, trace/span context must cross the network; JFR does not automatically propagate IDs to other JVMs.

## 8. Types of JVM Events and Join Reliability

| JVM Event | How It Links to a Business Span | Caution |
| --- | --- | --- |
| `jdk.ThreadSleep` | Same thread + interval | Sleeps may be intentional; no `requestId` |
| `jdk.ThreadPark` | Thread+time; inspect stack/duration | Could be normal executor/lock/condition wait |
| `jdk.JavaMonitorEnter` | Thread+time; inspect lock and stack | Threshold may filter short waits |
| `jdk.SocketRead`/`jdk.SocketWrite` | Thread/time and endpoint metadata if present | Connection pooling/multiplexing can mislead |
| `jdk.FileRead`/`jdk.FileWrite` | Thread/time and file/path metadata | Paths may be sensitive; background I/O |
| `jdk.ExecutionSample` | Thread/sample time/stack | **Sampling**, not a count of every method call |
| `jdk.ObjectAllocationSample` | Sample time/stack/thread | Does not represent every allocation |
| `jdk.GarbageCollection` | Same JVM + time overlap; inspect pauses | JVM-wide; cannot assign cause to one request by overlap alone |
| `jdk.CPULoad` | Process-wide time series/metrics | Not per-request CPU time |
| Custom `demo.BusinessAction` | Explicit request/trace ID | App-supplied ID; wrong if propagation breaks |

Event types are not guaranteed to be enabled in every JFR profile. Check actual schemas and settings via `jfr summary`, `jfr metadata`, or `RecordingFile.readEventTypes()` before relying on an event. Names and availability may also vary by JDK vendor/version.

### Analyzing GC Overlapping a Request

Suppose request A is slow while `jdk.GarbageCollection` occurs. A cautious procedure:

1. Verify the events belong to the **same JVM instance**.
2. Inspect actual GC pauses and interval overlap with the request.
3. Compare timestamps, durations, and number of affected requests.
4. Cross-check GC metrics, heap usage, allocation rate, and pause event types.
5. Rule out other lock, I/O, network, queueing, and CPU saturation hypotheses.
6. If feasible, reproduce/load test to quantify contribution.

**Do not conclude "GC is the cause" from a single overlap.** A GC cycle can include concurrent phases that do not pause the application. Distinguish GC start/end events from actual pause spans.

## 9. Async, Thread Pools, and Distributed Context

### Within One JVM

- Pass `requestId`/`traceId` explicitly into tasks, or use an appropriate context propagation mechanism.
- Each major stage should emit a custom event with ID and duration.
- Include `spanId`/`parentSpanId` if parallel stages must be distinguished.
- A main thread's `ThreadLocal` **does not automatically propagate** to tasks in a thread pool.
- When using `ThreadLocal` wrappers, clean up in `finally` to prevent ID leaks between requests.
- Do not use thread names as unique keys; they can collide/change.
- One worker can execute request A then B on the same Java thread ID; time windows and IDs remain necessary.

### Across Multiple JVMs/Services

- Use distributed trace context, e.g., standardized propagation per your chosen observability system across HTTP/message queues.
- Carry trace/span IDs into custom JFR events or an analysis backend with appropriate access controls.
- Identify JVM/process/node when merging multiple recording files; service A's thread ID is unrelated to an identical ID in service B.
- Synchronize clocks across hosts and understand clock skew; do not treat cross-host timestamps as strict causal ordering when clocks drift.
- Account for retries, fan-out, batching, and async queues; one `traceId` may have many spans.
- Do not blindly accept a client-supplied `requestId` as a unique internal key if it can be spoofed or cause cardinality explosion.

**Causal parent-child** belongs to the tracing/business protocol; it cannot be inferred solely from a set of `Instant`s when multiple tasks run concurrently.

## 10. Sampling, Thresholds, and Absent Data

Not seeing a JVM event in `.jfr` **does not prove the behavior never occurred**. Possible reasons include:

1. Recording had not started or had already stopped at that time.
2. Event type was not enabled.
3. Threshold filtered out events that were too short.
4. Sampling/periodic events only capture selected points.
5. Disk repository/`maxage`/`maxsize` evicted older data.
6. JFR buffers did not flush before a crash, or snapshot was taken too early.
7. Different runtimes/vendors/profiles have different event types/settings.
8. Reading the wrong JVM/node/PID or wrong time window.
9. Consumer filtered with wrong event name, schema, or thread ID.
10. Clock/time zone/interval boundary mismatches broke the join.

Example:

```java
recording.enable(BusinessAction.class)
        .withThreshold(Duration.ofMillis(100));
```

Business events under 100 ms may be omitted, leaving you without a parent to attach JVM events to. If `jdk.ThreadSleep` also uses a 10 ms threshold, short 1–5 ms sleeps won't appear. Therefore, **a correlation algorithm needs an "insufficient evidence" state**, not just absolute true/false.

### Stack Traces and Sampling

`RecordedEvent.getStackTrace()` can be `null` if stacks were not recorded. Stack traces can be truncated and frame counts vary across JDK builds. `ExecutionSample` is a runtime sample, not a log of every method in a request. When multiple threads run concurrently, stack samples give helpful evidence without directly answering "how many exact milliseconds were lost in business operation A".

## 11. CLI Tools and Offline File Analysis

Assuming you have an `incident.jfr` file from the right JVM and recording:

```bash
jfr summary incident.jfr
jfr metadata incident.jfr
jfr print --events demo.BusinessAction incident.jfr
jfr print --events demo.AsyncStage incident.jfr
jfr print --events jdk.ThreadSleep incident.jfr
```

- `jfr summary` checks which event types appeared.
- `jfr metadata` inspects fields/content types and identifies names to filter on.
- `jfr print` reads timestamps, durations, threads, and payloads.
- JDK Mission Control visually displays timelines, stacks, CPU, GC, and an event browser.

Do not assume a production file contains `demo.BusinessAction`; that is a custom name defined by the fixture. When analyzing real services, filter by **custom event names emitted by that service** and inspect the schema from the recording.

**To avoid corrupted data:** do not count an event twice when two JFR snapshots overlap in time; do not merge two JVMs just because thread IDs match.

## 12. Production Runbook: From Latency to Verified Hypothesis

**Step 1 — Locate the right process and time window.** Identify service, JVM instance/PID/node, version, latency-spike interval, and matching JFR file.

**Step 2 — Check recording settings.** Which events were enabled? Thresholds/sampling/stacks? Max file retention? If data is missing, document the limitation.

**Step 3 — Read custom business spans.** Filter by name, operation/result, and safe ID. Look at duration distributions/latency outliers instead of cherry-picking one random request.

**Step 4 — Link custom child stages via ID.** Mark thread handoffs, parent/child spans, retries/fan-out. Infer parent relationships only when the schema genuinely defines them.

**Step 5 — Link JVM events.** For each business/async stage with a valid thread ID, find events on the same JVM, same Java thread, within the time window (or overlapping per event type).

**Step 6 — Inspect global JVM context.** Check GC pauses, process CPU, heap/threads, and JVM-wide events in the incident window. This is context, not a per-request key.

**Step 7 — Verify root cause.** Cross-check stacks, durations, metrics/logs/traces, and resource state. Avoid claiming causation from overlap alone.

**Step 8 — Report with confidence levels.** For each finding, state the evidence basis: direct ID, thread+window heuristic, or same-JVM overlap. Note clearly if sampling left gaps.

**Step 9 — Security.** `.jfr` files can contain names, paths, classes, stacks, and custom fields. Enforce access controls, encryption, retention, and redact/mask sensitive data when sharing.

**Step 10 — Stop recordings intentionally.** Stop unnecessary recordings/profiles to avoid unbounded collection and disk pressure.

## 13. Common Mistakes

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| Assuming every JVM event has `requestId` | Reads nonexistent field or invents fake IDs | Explicit IDs exist only on designed custom events |
| Grouping only by thread | Wrongly assigns out-of-request sleeps | Thread ID + time window |
| Grouping only by timestamp | Joins events from unrelated threads | Process/thread/context at the same time |
| Treating GC overlap as root cause | Wrong conclusion | Check GC pauses and corroborating evidence |
| Treating elapsed duration as CPU time | Misjudges performance | Inspect thread states, sampling, and I/O |
| Using only same-thread to link async | Loses worker linkage | Propagate `requestId`/`traceId` |
| Failing to clean up `ThreadLocal` context | Tags request B with request A's ID | `finally` cleanup |
| Treating two `null` threads as the same thread | Wrongly joins JVM-wide events | Skip join if thread is invalid |
| Using thread name as unique key | Names can collide/change | Identity + process + time |
| Checking window with only one point | Events with duration misattributed | Start/end interval |
| Treating missing events as non-occurrence | Blind spot from recording settings | Check threshold/sampling/retention |
| Using `readAllEvents` on huge files | OOM | Streaming/aggregation |
| Sorting `readAllEvents` List directly | Not guaranteed modifiable | Copy List before sorting |
| Matching JVMs on two hosts by thread ID | IDs are not global | JVM ID/trace context/clock sync |
| Writing JWTs/emails into custom events | Leaks info via JFR files | Non-sensitive IDs + file access policy |
| Ignoring nested spans | One event attributed to multiple parents | `parentSpanId`/deepest span policy |
| Enabling all events+stacks at threshold 0 forever | Overhead/disk/privacy risk | Scope/threshold/retention and measure |

## 14. Designing Correlation Testing and QA

A good test suite must include both **positive** and **negative cases**.

### Positive

- Custom `demo.BusinessAction` records `req-A` and `req-B`.
- `jdk.ThreadSleep` inside A/B on the main thread matches.
- Child `demo.AsyncStage` carries `req-A` despite a different thread.
- JVM `ThreadSleep` inside the child matches via child thread/time.
- Duration, payload, boolean outcome, and stack are actually recorded.
- `.jfr` file can be opened/read after recording stop/dump.

### Negative

- A JVM event **outside both business intervals** is not attributed to A/B.
- An event on a worker cannot automatically acquire a JVM-generated `requestId`.
- Same thread in a different request window does not match.
- Events without a valid Java thread ID are not joined via `-1`.
- When events are missing due to threshold/sampling, the system reports "insufficient data" rather than inferring zero activity.
- With multiple nested spans, results may yield multiple parents; do not pick one arbitrarily without a rule.
- Do not assert exact stack frames/PIDs/timestamps or all background event counts across every JDK/vendor.

### CI Matrix

| Dimension | Tests to Include |
| --- | --- |
| Java source target | `javac --release 11` |
| Java 11 runtime | Actually run on JDK 11 if compatibility is promised |
| Current runtime | Production JDK/vendor/version |
| JVM event settings | Proper enabled/threshold/stack |
| Business context | Sync, async, retries, fan-out |
| File | Small `.jfr` and streaming large files |
| Time | Interval containment, overlap, and boundaries |
| Thread | Valid Java thread IDs, thread reuse |
| Distributed | Clock skew and trace propagation |
| Data safety | No PII/secrets in event payloads |
| Negative controls | Out-of-request events excluded; missing events explained |

## 15. Exercises and Answers

**Exercise 1.** Can you call `getString("requestId")` on `jdk.ThreadSleep` and expect a value? **No.** Built-in events do not carry business context by default.

**Exercise 2.** Two requests A/B run sequentially on the same worker; a sleep occurs between them. Is comparing thread ID alone valid? **No**; a time window is needed.

**Exercise 3.** `AsyncStage` runs on a different thread from `BusinessAction`; what links them? An **explicit request/trace ID** propagated by the application.

**Exercise 4.** Does a JVM `ThreadSleep` inside an async stage directly carry `req-A`? **No**. Link via the custom stage event that has the ID, then by worker thread/time.

**Exercise 5.** If a JVM GC event overlaps a request, does that prove GC caused the slow request? **No**; inspect pause duration and corroborating evidence.

**Exercise 6.** Does a 130 ms business duration mean 130 ms of CPU was consumed? **No**; elapsed time includes sleep/I/O/waits.

**Exercise 7.** If `RecordedEvent.getThread()==null`, can you join using `-1==-1`? **No**.

**Exercise 8.** Why not sort the `List` returned by `readAllEvents` directly? Because Javadoc does not guarantee the `List` is modifiable; copy into `new ArrayList<>(events)` first.

**Exercise 9.** No `jdk.ThreadSleep` appears in the file; conclude the application never called sleep? **No**. Check enabled status, threshold, time window, and retention.

**Exercise 10.** Does `jdk.ExecutionSample` count every method call of a request? **No**; that is sampled evidence.

**Exercise 11.** Two JVMs both have `Thread.getId()==17`; are they the same logical thread? **No**; IDs belong to their respective JVMs.

**Exercise 12.** Should email/JWT be used as correlation IDs in JFR? **No**; use non-sensitive IDs.

**Exercise 13.** Which commands inspect event schemas/files? **`jfr summary`**, `jfr metadata`, and `jfr print --events ...`.

**Exercise 14.** When a JVM event lies inside two nested spans, what should the system do? **Define a parent/deepest-span policy or use `parentSpanId`**; do not choose arbitrarily.

**Exercise 15.** Does `javac --release 11` on a newer JDK prove it runs on actual JDK 11? **Not yet**; runtime testing on JDK 11 is required.

### Checklist Before Concluding an Incident

1. Correct JVM/process/node and recording interval?
2. App-defined custom event schemas/IDs consistent?
3. Event types/thresholds/sampling/retention verified?
4. Compared start/end/duration properly, not just a single timestamp?
5. For same-thread joins, Java thread IDs valid?
6. Excluded out-of-request events to avoid false positives?
7. Async contexts propagated across boundaries?
8. Distinguished explicit ID joins from thread+time heuristics?
9. Accounted for nested/retry/fan-out spans and events on other JVMs?
10. Treated JVM-wide GC/CPU strictly as context?
11. Checked stacks, metrics, and logs/traces before concluding causation?
12. Protected IDs, event payloads, and JFR files?
13. Executed tests on the exact JDK/runtime supported?
14. Explicitly documented confidence level and missing data?

## References

- [Oracle Java SE 11 — jdk.jfr package](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/package-summary.html): custom JFR `Event` and `Recording` APIs.
- [Oracle Java SE 11 — Event](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html): `begin`/`end`/`commit`/`isEnabled`/`shouldCommit`.
- [Oracle Java SE 11 — Recording](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html): `enable`, `start`, `stop`, and `dump`.
- [Oracle Java SE 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): `readAllEvents`, `hasMoreEvents`, `readEvent`, and large-file warning.
- [Oracle Java SE 11 — RecordedEvent](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): `getStartTime`/`getEndTime`/`getDuration`/`getThread`/`getStackTrace`.
- [Oracle Java SE 11 — RecordedThread](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedThread.html): `getJavaThreadId`/`getId`/`getJavaName`.
- [Oracle Java SE 11 — RecordedObject](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html): reading custom payload fields.
- [Oracle Java SE 11 — EventSettings](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): threshold and stack settings.
- [Oracle Java SE 25 — jdk.jfr.consumer](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/package-summary.html): JFR consumer APIs remain current.
- [Oracle Java SE 25 — jfr tool](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): `jfr summary`/`metadata`/`print`.
- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): integrating JFR into OpenJDK.
- [JDK Mission Control](https://openjdk.org/projects/jmc/): GUI for analyzing JVM events and runtime performance.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): propagating distributed context across services.

**Conclusion:** place **business IDs on custom JFR events**, link JVM events during synchronous execution using **Java thread + time interval**, and propagate IDs through async stages before matching worker JVM events. A JVM-wide event coinciding in time is only context, not automatic proof of cause. Read `RecordingFile`, validate schemas/settings/stacks, avoid false positives and sampling blind spots, combine metrics/logs/traces, and manage JFR file security.
