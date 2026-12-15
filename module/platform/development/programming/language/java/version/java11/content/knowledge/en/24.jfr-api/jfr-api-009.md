# `isEnabled`, `shouldCommit`, and Avoiding Unnecessary Data Computation (JFR API — Java 11)

**Java Flight Recorder (JFR)** is a mechanism for collecting operational, performance, and diagnostic events right inside the JVM. Since Java 11, the public JFR API belongs to the **`jdk.jfr`** module, allowing applications to define custom events, measure durations, record fields, and read back `.jfr` files. JFR is designed for low overhead, yet **application code constructing event data can still be very expensive**: serializing large DTOs, formatting JSON, building stack traces, fetching extra context, converting bytes to hex, or formatting debug strings on hot paths.

Two important guards:

- **`event.isEnabled()`**: is this event type **currently enabled in at least one running recording in the JVM**? Use at the start of instrumentation to skip JFR-only work when the event is disabled.
- **`event.shouldCommit()`**: is this instance **eligible to be recorded at the time of inspection**? For duration events, the result also depends on the **threshold**. Call after `end()`, before constructing expensive diagnostic fields.

**The most useful order for a duration event:**

```text
Create an event instance
         |
     isEnabled() ?
      |         |
    false      true
      |         |
      |       begin()
      |         |
      +---- run normal business work
                |
              end()
                |
          shouldCommit() ?
             |       |
            false   true
             |       |
           skip    compute diagnostic details
                   assign event fields
                   commit()
```

**Never use these two guards to decide whether to run business logic.** They control only **instrumentation** cost; authorization, transactions, request execution, and business calculations must remain unchanged.

This lesson belongs to Java 11's **JFR API** series, using only APIs still present on modern JDKs. All complete programs are verified with **`javac --release 11`**; they do not rely on legacy Flight Recorder APIs or unsupported internal packages.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish enabled state, duration thresholds, and actual recording output.
2. Understand `Event.isEnabled()`, `Event.shouldCommit()`, `begin()`, `end()`, and `commit()` accurately.
3. Choose guard placement to avoid computing diagnostic data when recordings are off or events are filtered.
4. Measure duration of business work alone, preventing formatting/serialization cost from inflating measurements.
5. Configure `Recording.enable(Class).withThreshold(Duration)`, `withoutThreshold()`, and `withoutStackTrace()`.
6. Handle `try/finally` for both success and failure without swallowing business exceptions.
7. Read `.jfr` files via `RecordingFile`, filtering custom events and inspecting fields.
8. Understand the minimum threshold across **multiple concurrent recordings** in the same JVM; do not mistake `shouldCommit` for a per-file filter.
9. Avoid large payloads, exposing sensitive information, and unnecessary measurement overhead.
10. Run three Java 11 examples, verify stdout, and understand stability limits of duration tests.

## 2. Understanding Both Methods Properly

| Scenario | `isEnabled()` | `shouldCommit()` (after `end()`) | Decision |
| --- | --- | --- | --- |
| No recording running | `false` | `false` | Do not build JFR metadata |
| Recording running, event type disabled | `false` if no other recording enables it | `false` | Do not build metadata |
| Event type enabled, duration **below threshold** | **`true`** | **`false`** | Timed duration, skip enrichment |
| Event type enabled, duration **meets threshold** | **`true`** | **`true`** | Assign fields and commit |
| Event type enabled, threshold `0` | `true` | Typically `true` for valid events | Short events are considered for recording |
| Recording starts/stops or settings change mid-work | Can change between checks | Can change | Do not treat a guard result as immutable |
| Multiple recordings enable the same event with different thresholds | `true` | Uses the **minimum threshold** among running recordings | Do not infer each file definitely has or lacks the event |

### What Does `isEnabled()` Check?

Java SE 11 Javadoc: `isEnabled()` returns `true` if **at least one recording is running** and the event's `enabled` setting is `true`; otherwise `false`. It **does not check duration thresholds**.

Therefore, writing:

```java
if (event.isEnabled()) {
    event.details = expensiveSerialize(request);
}
```

is suboptimal if the event has a duration threshold and most requests are fast. You still serialize data for events that will not be retained.

### What Does `shouldCommit()` Check?

Java SE 11 Javadoc: `shouldCommit()` evaluates the enabled setting and whether **duration meets the threshold**, using the **minimum threshold across running recordings**. It is the official hint for skipping expensive data-gathering when an event would not be recorded.

Do not interpret `shouldCommit() == true` as confirmation that the `.jfr` file contains the event. Settings changes, retention limits, recording lifecycle, or multiple recordings sharing collection can still affect output.

### Why Are Both Needed?

- `isEnabled()` can be called **before business work**, skipping initial instrumentation overhead when JFR is off.
- `shouldCommit()` is more meaningful **after the complete duration is known**, avoiding building details for events shorter than the threshold.
- Using only `isEnabled`: skips disabled cases, but still pays enrichment cost for threshold-filtered events.
- Using only `shouldCommit` at the start: duration does not yet reflect the work, so decisions miss the purpose.

## 3. Lifecycle of a JFR Duration Event

A simple custom event:

```java
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

@Name("demo.Operation")
@Label("Operation")
class OperationEvent extends Event {
    @Label("Operation ID")
    String operationId;
}
```

This is a **class snippet**, without `main`.

Key methods:

| Java 11 API | Meaning | Notes |
| --- | --- | --- |
| `begin()` | Start timing | Call before the operation |
| `end()` | Stop timing | Call after `begin()`; prefer `finally` |
| `isEnabled()` | Check whether any recording enables the event | Ignores time threshold |
| `shouldCommit()` | Check whether event is eligible to be recorded | Best called after `end()` |
| `commit()` | Submit values, timestamp, and duration to JFR | Auto-ends if `begin` was called without `end` |
| `set(int,Object)` | Set field in dynamically created `EventFactory` events | Not a standard setter for subclasses |

### Why Is Explicit `end()` Important?

Suppose business work actually takes 3 ms, while serializing an object graph to diagnostic JSON takes 50 ms. If you call:

```java
event.begin();
doBusinessWork();
event.details = expensiveJson(); 
event.commit(); // Auto-ends if end() was not called.
```

then **JSON generation time gets included in the duration**. A fast operation can be flagged as slow *solely due to expensive instrumentation*.

Better:

```java
event.begin();
try {
    doBusinessWork();
} finally {
    event.end();
}
if (event.shouldCommit()) {
    event.details = expensiveJson();
    event.commit();
}
```

These are two **snippets** using custom functions and events. The second snippet commits only on normal completion of business work; to capture failures as well, see Example 3 below.

**Measurement rule:** place `end()` **before enrichment**. If `shouldCommit() == false`, skip formatters, payload allocation, and normally `commit()`. If eligible, assign fields and `commit()`.

### Protecting Business Execution with `try/finally`

```java
WorkEvent event = new WorkEvent();
boolean enabled = event.isEnabled();
if (enabled) {
    event.begin();
}
try {
    runBusinessOperation(); // Always runs even if JFR is off.
} finally {
    if (enabled) {
        event.end();
    }
}
```

This is a snippet assuming `WorkEvent`/`runBusinessOperation` are declared. When business code throws an exception, `finally` ensures timing still ends. To record failure events, place `shouldCommit`/`commit` in a flow covering the exception path.

## 4. Configuring Events and Thresholds in `Recording`

Java 11's `jdk.jfr.Recording` lets you start, stop, and save recordings:

```java
try (Recording recording = new Recording()) {
    recording.enable(WorkEvent.class)
            .withThreshold(Duration.ofMillis(100))
            .withoutStackTrace();
    recording.start();

    // Application work is instrumented here.

    recording.stop();
    recording.dump(Path.of("work.jfr"));
}
```

This is a snippet inside an exception-handling method importing `Recording`, `Duration`, `Path`, with `WorkEvent` defined. In real applications, tracing is enabled or configured by operations/agents rather than created per request inside business code.

| Setting | Meaning |
| --- | --- |
| `recording.enable(WorkEvent.class)` | Enables the event type for the recording |
| `recording.disable(WorkEvent.class)` | Disables the event type in this recording |
| `withThreshold(Duration.ofMillis(100))` | Requires duration to reach ~100 ms |
| `withoutThreshold()` | Removes duration threshold, equivalent to 0 |
| `withoutStackTrace()` | Disables stack trace capture for the event type |
| `recording.start()` / `stop()` | Manages capture lifecycle |
| `recording.dump(Path)` | Writes `.jfr` file for analysis |
| `recording.close()` | Releases recording resources |

`@Threshold("20 ms")` on an event class sets the **default threshold**, which `EventSettings` can override. `@Enabled(false)` defaults to off, yet recording configuration can still enable it. **Do not read annotations to infer whether an event is currently enabled**: use `isEnabled()` at runtime.

Example:

```java
@Name("demo.SlowQuery")
@Threshold("20 ms")
class SlowQueryEvent extends Event {
    String queryCategory;
}
```

This is a class snippet requiring imports `Name`, `Threshold`, `Event`.

**Do not treat 100 ms as a universal standard.** It only serves the exercise. Production values must reflect event frequency, profiling goals, latency SLOs, disk budgets, overhead, stack trace needs, and sensitive data exposure.

## 5. Example 1 — `isEnabled`/`shouldCommit` Eliminating Unnecessary Enrichment

The standalone program **`JfrGuardDemo.java`** covers three scenarios: recording disabled; recording enabled with a fast event; recording enabled with an event exceeding the 100 ms threshold. `expensiveDetail` is invoked only after `shouldCommit`.

`Thread.sleep(250)` simulates a slow operation, not a performance benchmark. Under heavy system load, a "fast" task could stall unusually on the scheduler; the stdout below was verified in a normal test environment, not a guarantee that every machine has identical scheduling.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Collectors;
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrGuardDemo {
    @Name("demo.WorkEvent")
    @Label("Work event")
    @Category({"Demo", "Business"})
    static final class WorkEvent extends Event {
        @Label("Job ID")
        String jobId;
        @Label("Diagnostic detail")
        String detail;
    }

    private static final AtomicInteger DETAIL_BUILDS =
            new AtomicInteger();

    static final class Outcome {
        final boolean enabled;
        final boolean eligible;
        Outcome(boolean enabled, boolean eligible) {
            this.enabled = enabled;
            this.eligible = eligible;
        }
    }

    private static String expensiveDetail(String id) {
        DETAIL_BUILDS.incrementAndGet();
        return "diagnostic-for-" + id;
    }

    private static Outcome performWork(String jobId, long delayMs)
            throws InterruptedException {
        WorkEvent event = new WorkEvent();
        boolean enabled = event.isEnabled();
        if (enabled) {
            event.begin();
        }
        try {
            if (delayMs != 0) {
                Thread.sleep(delayMs);
            }
            // Business work must run even when JFR event is disabled.
        } finally {
            if (enabled) {
                event.end();
            }
        }

        boolean eligible = enabled && event.shouldCommit();
        if (eligible) {
            event.jobId = jobId;
            event.detail = expensiveDetail(jobId);
            event.commit();
        }
        return new Outcome(enabled, eligible);
    }

    public static void main(String[] args) throws Exception {
        Path recordingFile = Files.createTempFile("jfr-guard-", ".jfr");
        try {
            try (Recording disabled = new Recording()) {
                disabled.disable(WorkEvent.class);
                disabled.start();
                Outcome result = performWork("disabled", 0);
                System.out.println("Disabled isEnabled: " + result.enabled);
                System.out.println("Disabled shouldCommit: " + result.eligible);
                disabled.stop();
            }

            try (Recording recording = new Recording()) {
                recording.enable(WorkEvent.class)
                        .withThreshold(Duration.ofMillis(100))
                        .withoutStackTrace();
                recording.start();

                Outcome fast = performWork("fast", 0);
                Outcome slow = performWork("slow", 250);

                System.out.println("Fast isEnabled: " + fast.enabled);
                System.out.println("Fast shouldCommit: " + fast.eligible);
                System.out.println("Slow isEnabled: " + slow.enabled);
                System.out.println("Slow shouldCommit: " + slow.eligible);
                recording.stop();
                recording.dump(recordingFile);
            }

            List<RecordedEvent> appEvents =
                    RecordingFile.readAllEvents(recordingFile).stream()
                            .filter(e -> e.getEventType().getName()
                                    .equals("demo.WorkEvent"))
                            .collect(Collectors.toList());

            System.out.println("Expensive detail builds: " +
                    DETAIL_BUILDS.get());
            System.out.println("Recorded work events: " +
                    appEvents.size());
            System.out.println("Recorded job ID: " +
                    appEvents.get(0).getString("jobId"));
            System.out.println("Recorded detail: " +
                    appEvents.get(0).getString("detail"));
        } finally {
            Files.deleteIfExists(recordingFile);
        }
    }
}
```

Compile and run on a JDK supporting `jdk.jfr`:

```sh
javac --release 11 -encoding UTF-8 JfrGuardDemo.java
java JfrGuardDemo
```

**Verified stdout:**

```text
Disabled isEnabled: false
Disabled shouldCommit: false
Fast isEnabled: true
Fast shouldCommit: false
Slow isEnabled: true
Slow shouldCommit: true
Expensive detail builds: 1
Recorded work events: 1
Recorded job ID: slow
Recorded detail: diagnostic-for-slow
```

### Explanation

**Disabled:** the only recording disables the event, so `isEnabled()` is `false`. Business code runs without generating JFR metadata.

**Fast:** the event is enabled, yet duration does not exceed threshold, so `shouldCommit()` is `false`. `expensiveDetail` **does not** run. This is the key difference between the two guards.

**Slow:** simulated 250 ms duration exceeds the 100 ms threshold. `shouldCommit()` is `true`; code builds `diagnostic-for-slow`, sets fields, and calls `commit()`.

**Counter:** `Expensive detail builds: 1` proves the function ran only once across three operations. This is stable under tested conditions.

**Readback:** `RecordingFile.readAllEvents` also returns other JVM events if present. Therefore the code filters **`demo.WorkEvent`** before counting and calling `getString("jobId")`/`getString("detail")`. Data can persist in files until deleted per lifecycle.

**Exception path note:** this program calls `end()` in `finally`, while commit occurs **after** finally. If business work throws an exception, the method exits before recording the event; that is a deliberate scope limit for focusing on guards. A later section shows recording events on failure.

## 6. Multiple Concurrent Recordings — Minimum Threshold Takes Effect

One JVM can have **multiple JFR recordings running simultaneously**: a continuous APM recording, an investigative recording, or operator-created sessions.

For example:
- Recording A enables `ProbeEvent` **with no threshold**.
- Recording B enables the same `ProbeEvent` with a **5-second** threshold.

`Event.shouldCommit()` uses the **minimum threshold across running recordings** per Java 11 Javadoc. Thus, an event lasting only microseconds can still yield `shouldCommit() == true` when A and B run concurrently.

**Commonly misunderstood detail:** JFR can capture events under an aggregated policy to serve multiple recordings. A file configured with a 5-second threshold **is not guaranteed to contain only events >= 5 seconds** if another recording in the JVM specifies a lower threshold. Empirically, both recording files have been observed to include the short event.

### Example 2 — Comparing Thresholds with One Recording vs Two

Create file **`JfrMultipleRecordingDemo.java`**:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordingFile;

public class JfrMultipleRecordingDemo {
    @Name("demo.MultiThresholdEvent")
    static final class ProbeEvent extends Event {
        String message;
    }

    private static long count(Path file) throws Exception {
        return RecordingFile.readAllEvents(file).stream()
                .filter(e -> e.getEventType().getName()
                        .equals("demo.MultiThresholdEvent"))
                .count();
    }

    public static void main(String[] args) throws Exception {
        Path lowFile = Files.createTempFile("jfr-low-", ".jfr");
        Path highFile = Files.createTempFile("jfr-high-", ".jfr");
        try {
            try (Recording onlyHigh = new Recording()) {
                onlyHigh.enable(ProbeEvent.class)
                        .withThreshold(Duration.ofSeconds(5));
                onlyHigh.start();
                ProbeEvent probe = new ProbeEvent();
                probe.begin();
                probe.end();
                System.out.println("Only high-threshold isEnabled: " +
                        probe.isEnabled());
                System.out.println("Only high-threshold shouldCommit: " +
                        probe.shouldCommit());
                onlyHigh.stop();
            }

            try (Recording low = new Recording();
                 Recording high = new Recording()) {
                low.enable(ProbeEvent.class).withoutThreshold();
                high.enable(ProbeEvent.class)
                        .withThreshold(Duration.ofSeconds(5));
                low.start();
                high.start();

                ProbeEvent event = new ProbeEvent();
                event.begin();
                event.end();
                System.out.println("Two-recording isEnabled: " +
                        event.isEnabled());
                boolean eligible = event.shouldCommit();
                System.out.println("Two-recording shouldCommit: " +
                        eligible);
                if (eligible) {
                    event.message = "short";
                    event.commit();
                }

                low.stop();
                high.stop();
                low.dump(lowFile);
                high.dump(highFile);
            }
            System.out.println("Low-threshold recording events: " +
                    count(lowFile));
            System.out.println("High-threshold recording events: " +
                    count(highFile));
        } finally {
            Files.deleteIfExists(lowFile);
            Files.deleteIfExists(highFile);
        }
    }
}
```

Run:

```sh
javac --release 11 -encoding UTF-8 JfrMultipleRecordingDemo.java
java JfrMultipleRecordingDemo
```

**Verified stdout in test JFR environment:**

```text
Only high-threshold isEnabled: true
Only high-threshold shouldCommit: false
Two-recording isEnabled: true
Two-recording shouldCommit: true
Low-threshold recording events: 1
High-threshold recording events: 1
```

### Interpretation

- With **only one recording** at a 5-second threshold, the instantaneous event is enabled yet **fails duration check**.
- With a second recording having **no threshold**, the minimum threshold is 0: `shouldCommit` becomes true.
- Both files on the tested runtime contained the short custom event, even though B asked for 5 seconds.
- Do not infer that recording B's file will **always** receive 1 event across every JDK/provider/retention policy. The reliable conclusion is that **aggregated settings can cause individual recordings to capture more data than their own settings**, and `shouldCommit` does not decide per-file inclusion.
- To evaluate a single threshold cleanly in QA, track/manage **all concurrent recordings**, not just the single Recording created by the test.

## 7. Running When Business Code Throws: Recording Both Success and Failure

An instrumenter must preserve business semantics:

1. On success, return the normal result.
2. On failure, propagate the original exception to the caller.
3. If JFR is enabled and the event passes the threshold, record `outcome` for both success and failure.
4. Do not compute expensive diagnostics when the event is ineligible.
5. Do not let errors building diagnostics **mask the business error**.

Example 1 skipped failure events because commit sat after `finally`. Example 3 places `shouldCommit`/`commit` inside `finally`.

### Example 3 — Complete Java Program

Create file **`JfrFailurePathDemo.java`**:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Collectors;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordingFile;

public class JfrFailurePathDemo {
    @Name("demo.JobOutcome")
    static final class JobEvent extends Event {
        String outcome;
        String diagnostic;
    }

    private static int builds;

    static void execute(int input) {
        JobEvent event = new JobEvent();
        boolean enabled = event.isEnabled();
        String outcome = "OK";
        if (enabled) {
            event.begin();
        }
        try {
            if (input < 0) {
                throw new IllegalArgumentException("invalid input");
            }
            System.out.println("Business result: " + (input * 2));
        } catch (RuntimeException error) {
            outcome = error.getClass().getSimpleName();
            throw error;
        } finally {
            if (enabled) {
                event.end();
                if (event.shouldCommit()) {
                    event.outcome = outcome;
                    builds++;
                    event.diagnostic = "summary-" + outcome;
                    event.commit();
                }
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("jfr-outcome-", ".jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.enable(JobEvent.class).withoutThreshold()
                        .withoutStackTrace();
                recording.start();
                execute(5);
                try {
                    execute(-1);
                } catch (IllegalArgumentException error) {
                    System.out.println("Caught business failure: " +
                            error.getClass().getSimpleName());
                }
                recording.stop();
                recording.dump(file);
            }
            List<String> outcomes = RecordingFile.readAllEvents(file).stream()
                    .filter(e -> e.getEventType().getName()
                            .equals("demo.JobOutcome"))
                    .map(e -> e.getString("outcome"))
                    .sorted()
                    .collect(Collectors.toList());
            System.out.println("Recorded outcomes: " +
                    String.join(", ", outcomes));
            System.out.println("Diagnostic builds: " + builds);
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

Run:

```sh
javac --release 11 -encoding UTF-8 JfrFailurePathDemo.java
java JfrFailurePathDemo
```

**Verified stdout:**

```text
Business result: 10
Caught business failure: IllegalArgumentException
Recorded outcomes: IllegalArgumentException, OK
Diagnostic builds: 2
```

Here the exception from `execute(-1)` still propagates to `main`; JFR does not swallow it. `finally` produces an event with outcome `IllegalArgumentException` when eligible. Results are **sorted** before printing so output does not depend on event order in the file.

**For production**, instrumentation inside `finally` should be **best-effort**: no blocking I/O, no launching critical tasks, and never throwing new exceptions that obscure the business exception. If a formatter can throw, isolate diagnostic errors; consider precomputed safe summaries rather than serializing large objects. The example deliberately uses simple string concatenation so field construction cannot raise secondary errors.

## 8. What Data Should and Should Not Enter JFR

`jdk.jfr.Event` supports appropriate field types including Java primitives, `String`, `Thread`, and `Class`. `static` and `transient` fields are not recorded; arrays, enums, and arbitrary object references do not become recorded fields as you might expect.

Illustrative example:

```java
@Name("demo.Inventory")
class InventoryEvent extends Event {
    int count;             // Supported primitive.
    long bytes;            // Supported primitive.
    String status;         // Supported String.
    Class<?> handlerType;  // Supported Class.
    Thread currentThread;  // Supported Thread.
    transient Object raw;  // Not stored.
    static int global;     // Not stored.
}
```

This is a class snippet requiring `Name`/`Event` imports.

**Useful and low-cost:** operation types, result counts, status codes, bytes processed, error categories, durations, and organization-approved correlation IDs.

**Avoid or compute conditionally:** large JSON, recursive `toString`, request/response payloads, hex dumps, secondary DB lookups, manually captured stack traces, and string joining over huge lists.

**Never record indiscriminately:** passwords, access tokens, cookies, API keys, sensitive identifiers, raw bodies with PII, or payment details. `.jfr` files can outlive execution and be transferred to other analysis systems; enforce permissions, retention, and redaction policies.

### JFR Is Not a Transaction/Audit Log

- JFR can filter events by threshold.
- Recordings can be disabled, reconfigured, stopped, or bounded by retention.
- JFR does not guarantee an event appears in a specific file when `shouldCommit` is true.
- Never use JFR events to replace regulatory audit records, transaction journals, or guaranteed operational metrics.

Instrumentation exists strictly to **observe**, never to change the correctness of business workflows.

## 9. Cost of `isEnabled` and Placing Guards on Hot Paths

`new WorkEvent()` is still an object creation in Java source even when disabled. The JIT can optimize some paths, yet **zero allocation or zero overhead is not guaranteed**. The larger benefit of `isEnabled` is avoiding:

- building strings solely for observability;
- allocating unused diagnostic objects;
- looking up complex metadata when recording is off;
- gathering deep stacks/extra context unnecessarily;
- consuming CPU/memory on high-frequency requests.

If field creation is very cheap and the event is rare, simple `event.commit()` can suffice. When called millions of times, controlled benchmarks clarify whether `isEnabled`/`shouldCommit`, sampling, or thresholds are warranted.

**Never cache `isEnabled` in a `static final boolean` at startup**, because JFR can be enabled or disabled while the process runs. A stale snapshot would drop events if an operator later starts a recording.

**Do not use `shouldCommit` instead of `isEnabled` at the very start of a duration event.** Only once duration has been measured does it accurately express threshold intent.

### Event Instances and Threads

Each operation should have **its own event instance**. Do not share one instance across multiple threads or requests using `begin/end` like a global counter; event fields hold mutable state. With asynchronous code, clearly define the start/end of the logical operation and where commit safely runs, preventing cross-thread races.

A duration event can span async waiting tasks if you design its lifecycle properly, though aligning timestamps with the right logical operation is the application's responsibility. `isEnabled` remains purely a collection guard, never controlling business scheduling or cancellation.

### Stack Traces and Thresholds

`EventSettings.withoutStackTrace()` reduces stack collection cost when only duration/status matters. However, if incidents require call paths, disabling stacks omits that info. Do not force `withoutStackTrace()` on every event blindly for performance; choose per use case and environment policy.

## 10. Reading `.jfr` Data via the Java 11 API

In the lab:
- `Recording.dump(Path)` writes the file.
- `RecordingFile.readAllEvents(Path)` loads all events into a List.
- `RecordedEvent.getEventType().getName()` gets the event name.
- `RecordedEvent.getDuration()` gets the duration.
- `RecordedEvent.getString("field")` reads a `String` field.

**For large recordings, avoid `readAllEvents`** because it can hold huge datasets in RAM. Read sequentially:

```java
try (RecordingFile reader = new RecordingFile(path)) {
    while (reader.hasMoreEvents()) {
        RecordedEvent event = reader.readEvent();
        if ("demo.WorkEvent".equals(event.getEventType().getName())) {
            // Process one event at a time without holding the full file in memory.
        }
    }
}
```

This is a **snippet inside a method** requiring `Path path`, `RecordingFile`/`RecordedEvent` imports, and `IOException` handling. Per the Javadoc, open `RecordingFile` only on **trusted sources**; never feed untrusted binary files into a privileged process without controls.

### Using the JDK's `jfr` Tool

Saved files can be inspected with:

```sh
jfr print --events demo.WorkEvent work.jfr
```

This command only works when `work.jfr` **actually exists**. The three demos above intentionally delete temp files in `finally`; to practice with `jfr print`, retain the file in a controlled lab directory and delete it manually after inspection. Never store JFR files with sensitive data in a public folder.

## 11. Differences Between JFR, Logging, and Metrics

| Mechanism | Purpose | Notes |
| --- | --- | --- |
| **JFR custom event** | Investigating performance/behavior, duration, thread/stack per settings | Can enable/disable/threshold |
| Application log | Recording operational events and semantic errors | Own log levels, retention, redaction |
| Metric | Counters, gauges, histograms for SLOs/alerts | Manages cardinality and sampling |
| Distributed trace | Following a single request across systems | Context propagation and sampling |

Never use `isEnabled` to decide whether to increment a mandatory business metric; it reflects JFR state, not business configuration. Never treat `shouldCommit` returning `false` as meaning the operation did not run or that fast operations definitely succeeded.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using only `isEnabled` for a thresholded event | Still computes details for too-short events | Use `shouldCommit` after `end` |
| Using `shouldCommit` before `end` | Duration not finalized yet | Finish timing before checking |
| Assigning expensive fields before `end` | Artificially inflates duration | Enrich after `end` |
| Calling `commit` before assigning fields | Recorded fields lack values | Assign before commit |
| Committing only after `try/finally` when errors are needed | Exception path emits no event | Use pattern committing inside `finally` |
| Instrumentation throws a new exception in `finally` | Masks business exception | Use best-effort fault isolation |
| Using guards to skip business code | Behavior changes when JFR toggles | Guards wrap instrumentation only |
| Treating `isEnabled` true as guaranteed recording | Ignores threshold/recording lifecycle | Check file; understand `shouldCommit` |
| Treating `shouldCommit` true as guaranteed in every file | Depends on aggregated settings/retention | Not a per-file guarantee |
| High-threshold recording running alongside low-threshold recording | High-threshold file can contain short events | Understand minimum threshold/shared collection |
| Serializing large DTOs with no recording active | Wasted CPU/memory | Guard with `isEnabled` before formatting |
| Thinking `@Enabled(true)` always records events | Still disabled if no recording runs | Check runtime state |
| Caching `isEnabled` at JVM startup | Misses events when settings change | Check at operation time |
| Creating huge events for every request | Increases overhead and JFR size | Bound field schema/length |
| Putting enums/arrays/DTOs into arbitrary fields | Data not recorded as expected | Use JFR-supported types |
| Putting secrets into diagnostics | Leaks via `.jfr` files | Redact/minimize |
| Reading huge JFR files with `readAllEvents` | OOM/GC overhead | Stream `RecordingFile` event by event |
| Applying `withoutThreshold()` to hot events permanently | Massive event volume | Set appropriate thresholds |

## 13. Practical Exercises

### Exercise 1 — Predict Both Guards

Consider three cases: no recording; recording enabled with 100 ms threshold and 5 ms operation; recording enabled with 100 ms threshold and 200 ms operation. State `isEnabled`/`shouldCommit` and whether expensive JSON is constructed. Why is `isEnabled() == true` insufficient?

### Exercise 2 — Change the Threshold

Run `JfrGuardDemo.java` with the 100 ms threshold and read the counter. Change to `withoutThreshold()`, and predict the event count and detail build count. Note that results can differ if another recording runs concurrently in the JVM.

### Exercise 3 — Inflated Duration

Move `expensiveDetail(jobId)` before `end()`. Predict how duration can increase and why thresholds can give unintended results. Fix back to `end → shouldCommit → enrich → commit`.

### Exercise 4 — Two Recordings

Run `JfrMultipleRecordingDemo.java`. Explain why with only the high-threshold recording `shouldCommit=false`, yet adding a low-threshold recording turns it `true`. Why can the high-threshold file still contain the short event?

### Exercise 5 — Exception Path

Run `JfrFailurePathDemo.java`. Analyze why `IllegalArgumentException` is rethrown while the failure event is still recorded. Design a handling plan if the formatter inside `finally` throws another exception.

### Exercise 6 — Protecting Data

An event class has a field `request.toString()` containing cookies, tokens, and raw bodies. Design a new schema with only operation type, result count, outcome, duration, and an approved correlation ID; which fields must be redacted?

### Exercise 7 — Reading Large Recordings

Rewrite the `demo.WorkEvent` filter using `RecordingFile.hasMoreEvents`/`readEvent` without holding all events in a list. When should `readAllEvents` be used?

### Exercise 8 — Instrumentation Benchmark

Compare three states: JFR off; JFR enabled with high threshold; JFR enabled with low threshold. Measure CPU, allocations, throughput, GC, and file size. Draw conclusions only with sufficient samples and a stable test environment.

### Completion Checklist

- [ ] Distinguish enabled events, events passing thresholds, and events persisted in a file.
- [ ] Know how to use `isEnabled()` as an early guard.
- [ ] Know how to use `shouldCommit()` after `end()` to skip expensive enrichment.
- [ ] Prevent formatters from inflating business duration.
- [ ] Never skip business logic when JFR is disabled.
- [ ] Know `Recording.enable/disable`, `withThreshold/withoutThreshold`, and `withoutStackTrace`.
- [ ] Run the three Java 11 programs and verify stdout.
- [ ] Understand minimum threshold across multiple recordings in one JVM.
- [ ] Preserve business exceptions when recording JFR in `finally`.
- [ ] Avoid sensitive data and oversized JFR files.

## 14. Official Still-Applicable Documentation

1. [Java SE 11 — jdk.jfr.Event](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html): `isEnabled`, `shouldCommit`, `begin`, `end`, `commit`, field types, and minimum threshold.
2. [Java SE 11 — Recording](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html): enabling/disabling events, start/stop/dump recording.
3. [Java SE 11 — EventSettings](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): `withThreshold`, `withoutThreshold`, `withoutStackTrace`.
4. [Java SE 11 — Threshold annotation](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Threshold.html): default `@Threshold("20 ms")`.
5. [Java SE 11 — JFR package](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/package-summary.html): settings and annotations.
6. [Java SE 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading JFR files sequentially or small files with `readAllEvents`.
7. [Java SE 11 — RecordedEvent](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): event type, duration, and field access.
8. [Oracle JFR API Programmer’s Guide — Event Threshold](https://docs.oracle.com/en/java/javase/26/jfapi/event-threshold.html): event capture thresholds and how they operate.
9. [Java SE 25 — Event](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Event.html): confirms the API is maintained on modern LTS JDKs.

**Conclusion:** `isEnabled()` avoids unnecessary timing/enrichment when an event is disabled; `shouldCommit()` after `end()` avoids constructing expensive data for filtered duration events. Place guards correctly, keep business logic independent, handle exceptions and metadata safely, and remember that **multiple concurrent JFR recordings can use the minimum threshold and capture short events together**.