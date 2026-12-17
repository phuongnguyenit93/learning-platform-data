# Writing Custom JFR Events for Business Operations Requiring Measurement

Java Flight Recorder (JFR) provides built-in events describing JVM activities such as garbage collection, allocation, thread scheduling, monitor contention, compilation, and I/O. However, built-in events typically do not know where a specific application business operation begins, when it ends, how many items it processed, or how it failed.

**Custom JFR events** allow an application to emit business-semantic events directly inside the JVM process. Instead of seeing only a chain of method calls, operators can observe how long an order took to process, queue wait latency, downstream call outcomes, or payload byte sizes. These events can be recorded on the same timeline as GC, CPU, thread, and runtime events to correlate application performance with JVM behavior.

A good custom event answers a specific investigation question, has a stable name and schema, carries low recording cost, contains no sensitive data, and is enabled only when needed. This lesson walks through defining events via the JFR API, measuring duration and instant events, configuring recordings, reading `.jfr` files, handling high-frequency events, and designing instrumentation for business operations.

## 1. When Are Custom JFR Events Needed?

Built-in events show what the JVM is doing. Custom events add context that only the application understands.

For example, JFR can show:

- A thread spending significant time in a socket read.
- Monitor contention inside a class.
- G1 performing remark or evacuation.
- Certain methods consuming CPU in execution samples.
- Allocation rate climbing over a time span.

Yet only application events can state clearly:

- How long a checkout request took from receipt to response.
- How long the request waited in a queue.
- Whether a payment service call succeeded, timed out, or was rejected.
- How many records a batch processed.
- How many entries a cache refresh read and updated.

Custom events bridge two worlds: business occurrences and runtime activity.

### 1.1. Examples of Questions to Measure

| Operational Question | Useful Event or Field |
|---|---|
| Why did checkout p99 increase? | Duration event for checkout and `outcome` |
| Are queues slowing requests down? | `queueWaitNanos` |
| Which downstream service times out most often? | `dependency`, `outcome`, `errorCode` |
| Do large payloads slow processing? | `payloadBytes`, `duration` |
| Do large batches increase GC pressure? | `itemCount`, `duration`, allocation/GC events |
| Do retries increase latency? | `attempt`, `outcome`, `dependency` |

Do not create custom events merely to duplicate information already present in JFR. First identify a question that built-in events and application metrics cannot yet answer.

## 2. How JFR Events Work

A JFR event is a record with metadata and fields. An event can be:

- **Duration event:** has a start and end time, suited for measuring an extended operation.
- **Instant event:** records an occurrence at a single point in time without needing `begin`/`end`.
- **Periodic event:** emitted periodically; typically used for periodic state sampling rather than a single business operation.

Applications define custom events via a class extending `jdk.jfr.Event`. Annotations supply names, labels, categories, descriptions, and metadata for analysis tools.

An event is recorded when the active recording enables that event and code invokes `commit`. For a duration event, the application calls `begin`, performs the work, calls `end`, and then calls `commit`. JFR automatically records timestamps, duration, and thread information according to the event mechanism.

### 2.1. Duration Event Lifecycle

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Event as Custom JFR Event
    participant JFR as JFR Recording
    App->>Event: Create event and check isEnabled()
    App->>Event: begin()
    App->>App: Execute business operation
    App->>Event: Set outcome and fields
    App->>Event: end()
    App->>Event: shouldCommit()
    alt Event meets recording criteria
        Event->>JFR: commit()
        JFR-->>Event: Store event in recording
    else No need to record
        Event-->>App: Skip commit
    end
~~~

An event class is not a regular logger. JFR stores data in a recording format with metadata, timestamps, and structured fields, enabling filtering and timeline correlation in JDK Mission Control or command-line tools.

## 3. Defining a Custom Event Class

Suppose we need to measure a checkout operation. The event will record:

- Operation name.
- Success/failure outcome.
- Item count.
- Queue wait time.
- Payload size.

An event class:

~~~java
package com.example.observability;

import jdk.jfr.Category;
import jdk.jfr.DataAmount;
import jdk.jfr.Description;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.StackTrace;
import jdk.jfr.Timespan;

@Name("com.example.checkout.Operation")
@Label("Checkout operation")
@Category({"Application", "Checkout"})
@Description("Measures one checkout operation.")
@StackTrace(false)
public final class CheckoutOperationEvent extends Event {

    @Label("Operation")
    public String operation;

    @Label("Outcome")
    public String outcome;

    @Label("Item count")
    public int itemCount;

    @Label("Queue wait")
    @Timespan(Timespan.NANOSECONDS)
    public long queueWaitNanos;

    @Label("Payload size")
    @DataAmount(DataAmount.BYTES)
    public long payloadBytes;
}
~~~

### 3.1. Key Annotations

| Annotation | Meaning |
|---|---|
| `@Name` | Stable technical name of the event in recordings |
| `@Label` | Human-friendly label displayed in tools |
| `@Category` | Event grouping so analysts can locate it easily |
| `@Description` | Description of the event's purpose |
| `@StackTrace` | Enables or disables stack traces by default |
| `@Timespan` | Unit of a field representing a time span |
| `@DataAmount` | Unit of a field representing data volume |
| `@Unsigned` | Marks a numeric field with unsigned semantics |
| `@Threshold` | Default duration threshold for the event |

Event names should use reverse-domain notation, such as `com.example.checkout.Operation`. Technical names should remain stable across application versions; labels can change to improve display.

### 3.2. Choosing Useful Fields

Prefer fields of simple types such as primitives and `String` with clear meanings:

- `outcome`: `success`, `timeout`, `rejected`, or `error`.
- `dependency`: normalized downstream service name.
- `itemCount`: number of elements.
- `payloadBytes`: data size.
- `retryCount`: number of retries.
- `queueWaitNanos`: queue wait duration.

Use unit annotations when a field represents a duration or data amount. This lets analysis tools display and compare units accurately.

Do not pass entire request objects, entity graphs, or exception objects into events. Record only the values needed to explain performance.

### 3.3. Keeping Event Names and Schemas Stable

A recording may be analyzed months after release. If the same event name changes field meanings, historical data becomes difficult to compare.

Maintain:
- Unchanged event names when semantics stay the same.
- Fields with clear names and units.
- Enum/category values from a bounded value set.
- Updated event descriptions when semantics evolve.
- Compatible schema changes, avoiding silent unit or meaning shifts.

If an event genuinely shifts to different semantics, consider a new event name rather than reusing the old name for a different operation type.

## 4. Measuring a Business Operation with a Duration Event

Example instrumentation for checkout:

~~~java
static Receipt checkout(Request request) throws Exception {
    CheckoutOperationEvent event = new CheckoutOperationEvent();
    boolean enabled = event.isEnabled();

    if (enabled) {
        event.operation = "checkout";
        event.itemCount = request.itemCount();
        event.queueWaitNanos = request.queueWaitNanos();
        event.payloadBytes = request.payloadBytes();
        event.outcome = "unknown";
        event.begin();
    }

    try {
        Receipt receipt = checkoutService.process(request);

        if (enabled) {
            event.outcome = "success";
        }
        return receipt;
    } catch (Exception ex) {
        if (enabled) {
            event.outcome = classifyFailure(ex);
        }
        throw ex;
    } finally {
        if (enabled) {
            event.end();
            if (event.shouldCommit()) {
                event.commit();
            }
        }
    }
}
~~~

Key points:

1. Create an event per business execution.
2. Call `isEnabled()` before computing fields or running expensive instrumentation.
3. Call `begin()` right before the work to be measured.
4. Record `outcome` on both success and failure branches.
5. Call `end()` inside `finally` so the event still captures duration when code throws an exception.
6. Call `shouldCommit()` after `end()`; if the recording does not need the event or duration does not meet the threshold, skip `commit`.
7. Never swallow business exceptions merely because JFR is recording.

The example uses `classifyFailure` to map exceptions to stable codes such as `timeout`, `validation`, or `downstream-error`. Do not record raw exception messages if they can contain URLs, SQL, tokens, or user data.

### 4.1. `isEnabled()` and `shouldCommit()` Differ

- `isEnabled()` indicates whether the event is currently enabled in a recording. Use it to avoid computing fields or calling expensive helpers when the event will not be recorded.
- `shouldCommit()` checks whether the finished event should be committed, considering recording state and criteria such as duration threshold.
- `shouldCommit()` must be called after `end()` for duration events so duration has already been calculated.

If the event is disabled, there is no need for `begin`/`end`/`commit`. If the event is enabled but duration is shorter than the threshold, the event can be skipped at `shouldCommit`.

### 4.2. Why Must `end()` Be in `finally`?

If `end()` is called only on the success path, failed requests produce no duration events. The recording might then show healthy latencies while missing timeouts or downstream failures — often the very cases most needing investigation.

Use `finally` to ensure the event ends whether the method exits normally or via exception. Set `outcome` before exiting so the event describes the result.

## 5. Instant Events for a Business Point in Time

Not everything needs a duration. Some occurrences only need a point-in-time timestamp, such as:

- A cache is invalidated.
- A circuit breaker transitions to `OPEN`.
- A batch starts.
- A retry is scheduled.
- A message is rejected.

Example:

~~~java
@Name("com.example.checkout.RetryScheduled")
@Label("Checkout retry scheduled")
@Category({"Application", "Checkout"})
public final class RetryScheduledEvent extends Event {
    @Label("Dependency")
    public String dependency;

    @Label("Attempt")
    public int attempt;

    @Label("Delay")
    @Timespan(Timespan.MILLISECONDS)
    public long delayMillis;
}
~~~

Emitting an instant event:

~~~java
RetryScheduledEvent event = new RetryScheduledEvent();

if (event.isEnabled()) {
    event.dependency = "payment-provider";
    event.attempt = attempt;
    event.delayMillis = delay.toMillis();
    event.commit();
}
~~~

Instant events do not need `begin()` and `end()`. The timestamp is recorded at `commit`. If retry wait time must be measured, record a separate duration event or store scheduled and execution timestamps across events sharing a correlation key.

## 6. Recording Events per Request Stage

A request can pass through multiple stages:

~~~text
Received
   |
   v
Queue wait
   |
   v
Validation
   |
   v
Database
   |
   v
Downstream API
   |
   v
Response
~~~

You can emit an overall event for the request and child events for key dependencies. However, do not instrument every tiny method. Pick operationally meaningful boundaries:

- Request accepted / request completed.
- Queue wait.
- Database operation.
- Downstream call.
- Batch processing.
- Retry or fallback.

### 6.1. Overall Events and Child Events

The overall event answers end-to-end time. Child events identify which part consumed time. When analyzing, you can compare:

| Event | Duration |
|---|---:|
| Request | 420 ms |
| Queue wait | 80 ms |
| Database | 40 ms |
| Payment API | 250 ms |
| Serialization | 15 ms |

These numbers are illustrative only. Do not mechanically sum child event durations if operations run in parallel or measurement windows overlap. Under concurrency, the sum of child times can exceed overall request duration.

### 6.2. Correlation IDs

If overall events must be joined with child events, you can record a correlation ID designed for diagnostics. Use short values containing no sensitive identifying data.

Do not put raw customer IDs, emails, access tokens, or session cookies into JFR. If a correlation ID can link to a user, apply corresponding data protection policies and retention periods.

For very high-cardinality workloads, consider recording correlation IDs only in sampled recordings or short-lived investigation recordings. A `String` field unique to every request can bloat recordings and complicate analysis.

## 7. Measuring Queue Wait and Business Time Accurately

A duration event measures from `begin()` to `end()`. To separate queue wait from processing time, capture monotonic timestamps separately.

~~~java
long enqueuedAt = System.nanoTime();

// After the worker picks up the task:
long startedAt = System.nanoTime();
long queueWaitNanos = startedAt - enqueuedAt;

CheckoutOperationEvent event = new CheckoutOperationEvent();
if (event.isEnabled()) {
    event.queueWaitNanos = queueWaitNanos;
    event.begin();
}

try {
    processTask();
    if (event.isEnabled()) {
        event.outcome = "success";
    }
} finally {
    if (event.isEnabled()) {
        event.end();
        if (event.shouldCommit()) {
            event.commit();
        }
    }
}
~~~

`System.nanoTime()` suits measuring elapsed time because it is immune to wall-clock adjustments. Do not use `System.currentTimeMillis()` to subtract durations requiring precision and monotonicity.

If a task is handed off across threads, pass the timestamp or queue-wait value with the task payload; do not rely on a `ThreadLocal` on the submitting thread to be read by the processing thread.

## 8. Recording via the API

JFR provides `Recording` so applications can enable events and save recordings. Example running a bounded measurement scenario:

~~~java
import java.nio.file.Path;
import java.time.Duration;
import jdk.jfr.Recording;

try (Recording recording = new Recording()) {
    recording.setName("checkout-diagnosis");

    recording.enable(CheckoutOperationEvent.class)
        .withThreshold(Duration.ofMillis(10))
        .withoutStackTrace();

    recording.enable(RetryScheduledEvent.class);

    recording.start();

    try {
        runRepresentativeWorkload();
    } finally {
        recording.stop();
    }

    recording.dump(Path.of("checkout-diagnosis.jfr"));
}
~~~

In this example:

- `Recording` creates an independent recording.
- `enable(Class)` enables a custom event.
- `withThreshold` sets the duration threshold for duration events.
- `withoutStackTrace` avoids collecting stack traces when unnecessary.
- `start()` starts recording.
- `stop()` stops recording.
- `dump(Path)` exports the stopped JFR file.

The `Recording` API suits diagnostic tools, test harnesses, or application-controlled profiling modes. For long-running services, usually manage recordings via JFR/JMX/`jcmd` or deployment config rather than creating a new recording per request.

### 8.1. Configuring Stack Traces Intentionally

Stack traces help locate call sites but enlarge recordings and can add overhead. Custom events can disable stack traces by default with `@StackTrace(false)` and re-enable them per recording when needed:

~~~java
recording.enable(CheckoutOperationEvent.class)
    .withThreshold(Duration.ofMillis(10))
    .withStackTrace();
~~~

Enable stack traces only for events needing call-site attribution. If an event fires tens of thousands of times per second, capturing stack traces on every event can produce massive files.

### 8.2. Recordings with Thresholds

Thresholds suit duration events when you care only about operations slower than a mark. For instance, a 10 ms threshold drops events shorter than the threshold from the recording under that setting.

Thresholds do not make instrumentation completely free: code still checks the event, measures time, and calls `end`/`shouldCommit`. To reduce cost, guard expensive field calculations with `isEnabled()` and avoid creating unnecessary events inside hot loops.

## 9. Enabling Custom Events via a JFC Configuration File

When controlling JFR externally, you can enable custom events in a JFR configuration file (`.jfc`). Inside the config file, each event has settings such as `enabled`, `threshold`, and `stackTrace`.

Example fragment for the checkout event:

~~~xml
<event name="com.example.checkout.Operation">
  <setting name="enabled">true</setting>
  <setting name="threshold">10 ms</setting>
  <setting name="stackTrace">false</setting>
</event>
~~~

This is a fragment to place inside a complete JFC configuration structure, not a standalone `.jfc` file. The event name must match the `@Name` value on the class exactly.

Once the configuration is ready, start a recording on the running process:

~~~shell
jcmd <pid> JFR.start name=checkout settings=/path/to/checkout.jfc duration=120s filename=checkout.jfr
~~~

Check the recording:

~~~shell
jcmd <pid> JFR.check
~~~

Depending on JDK and deployment, minor syntax differences may apply. Consult process help if needed:

~~~shell
jcmd <pid> help JFR.start
~~~

If the custom event does not appear in the file, check the event name, the `enabled` setting, whether the recording used the right JFC file, and whether code invoked `commit`.

## 10. Reading and Filtering Custom Events

Once you have a recording file, use JDK tools:

~~~shell
jfr summary checkout.jfr
jfr metadata checkout.jfr
~~~

Summary shows event types and counts. Metadata shows the recorded schemas, fields, and annotations.

Print custom events:

~~~shell
jfr print --events com.example.checkout.Operation checkout.jfr
~~~

You can filter additional related built-in events:

~~~shell
jfr print --events com.example.checkout.Operation,jdk.GarbageCollection,jdk.JavaMonitorEnter checkout.jfr
~~~

Use JDK Mission Control (JMC) to inspect timelines, histograms, threads, stack traces, and correlations across events. Custom events with clear labels/categories are easier to locate in the UI.

### 10.1. Checking Whether Events Were Actually Recorded

If an event does not appear:

1. Verify code executed the branch creating the event.
2. Verify `isEnabled()` returned `true` during the recording.
3. Verify the custom event was enabled in `Recording` or the JFC file.
4. Verify duration exceeded the threshold.
5. Verify code called `end()` and `commit()`.
6. Verify the recording was started and not stopped before the operation.
7. Verify the event name in the `jfr print` command is spelled accurately.
8. Verify the event class is present in the running runtime/module and the right version is loaded.

An event dropped by a threshold is not proof instrumentation failed to run. Compare summary and settings to distinguish disabled events from events not meeting recording criteria.

## 11. Using JFR Streaming for Near-Real-Time Observation

JFR Event Streaming was added in JDK 14. `RecordingStream` lets an application receive events as the recording produces them, fitting monitoring agents or diagnostic services.

Conceptual example:

~~~java
import jdk.jfr.consumer.RecordingStream;
import java.time.Duration;

try (RecordingStream stream = new RecordingStream()) {
    stream.enable("com.example.checkout.Operation")
        .withThreshold(Duration.ofMillis(10));

    stream.onEvent("com.example.checkout.Operation", event -> {
        String outcome = event.getString("outcome");
        long duration = event.getDuration().toNanos();
        System.out.println(outcome + " " + duration);
    });

    stream.start();
}
~~~

`start()` runs the stream synchronously and holds the calling thread for the streaming lifecycle. Applications that need to continue other work can use `startAsync()` and manage `close`/shutdown explicitly.

Do not perform heavy or blocking work inside an event callback. Slow callbacks can stall event consumption or build up a backlog. Typically, transfer needed data to a bounded queue and process it on a dedicated worker.

## 12. Designing Low-Overhead Custom Events

Event instrumentation carries overhead. Cost includes allocating the event object, checking state, capturing timestamps, writing fields, evaluating thresholds, and committing into the recording.

Principles:

- Emit events only at valuable business boundaries.
- Call `isEnabled()` before expensive field computations.
- Use primitives or short `String`s with clear semantics.
- Do not serialize entire objects or payloads to populate event fields.
- Do not record stack traces unless needed.
- Use thresholds on duration events to focus on slow operations.
- Do not emit events inside tight hot loops without justification.
- For very high frequency, consider sampling or application-layer aggregation.
- Measure overhead with events enabled vs. disabled on a representative workload.

### 12.1. Avoiding Overly Granular Events

One event per field read or per batch item can generate millions of events. Recordings grow rapidly, analysis becomes difficult, and instrumentation cost can perturb the very workload being measured.

Instead of emitting per item, emit one event for the batch with `itemCount`, `duration`, `failureCount`, and `payloadBytes`. If investigating an individual item is required, enable a short sampled recording with a bounded correlation ID.

### 12.2. Avoiding Unnecessary Field Computation

Bad example:

~~~java
event.payloadSummary = serializeEntireRequest(request);
~~~

Serializing a request can burn CPU, allocate temporary objects, and inadvertently log sensitive data. Instead record `payloadBytes`, a normalized `contentType`, or a bounded request type.

Use `isEnabled()` to skip computing fields when no recording enables the event. If an event is enabled yet a threshold filters out most occurrences, also consider whether expensive fields can be computed only after `shouldCommit()`.

## 13. Cardinality, Sensitive Data, and Recording Security

A JFR file can contain rich internal information: event fields, thread names, class names, stack traces, URLs, or correlation identifiers. Recordings must be treated as controlled diagnostic artifacts.

Do not record:
- Passwords, access tokens, API keys, or cookies.
- Raw authorization headers.
- Emails, phone numbers, or personally identifiable information.
- Request/response bodies.
- SQL containing user-supplied literals.
- Raw exception messages if they can contain sensitive data.
- Tenant/customer names unnecessary for investigation.

Do record:
- Normalized dependency names.
- Outcome codes from a finite set.
- HTTP status classes or error categories.
- Payload sizes.
- Retry counts.
- Correlation IDs permitted by security policy.

### 13.1. High-Cardinality Fields

Fields such as request IDs can differ on every event. They help link related events, yet increase data diversity and can make recordings harder to aggregate.

Use correlation IDs only when an investigation requires linking events. Do not use user IDs or order IDs as default aggregation dimensions. Set recording retention periods, restrict access permissions, and delete files per organizational policy.

## 14. Custom Events in Java Modules

The JFR API resides in module `jdk.jfr`. If an application uses the Java module system and directly references `Event`, `Recording`, or annotations, declare the dependency:

~~~java
module com.example.application {
    requires jdk.jfr;
}
~~~

If the application runs on the classpath, the module is resolved via standard runtime rules and no `module-info` is required just to import the API.

With build tools, the JDK compiler must use a JDK containing the `jdk.jfr` module. Do not confuse the built-in JFR API with a third-party library requiring a separate Maven dependency.

## 15. Events for Asynchronous Operations

An operation can start on one thread, be queued, and complete on another thread. In that scenario, do not assume a single event object begun on one thread and ended on another will accurately reflect the intended business relationship.

An easier-to-analyze pattern emits separate events:

- `OperationSubmitted`: records submission time and correlation key.
- `OperationStarted`: records when a worker begins.
- `OperationCompleted`: records outcome and processing time.
- `QueueWait`: can record a separate duration measured via monotonic timestamps.

Each event records an authorized correlation key and bounded fields. During analysis, join events by key rather than relying on thread identity.

When a duration event runs within a single thread, `begin`/`end` is usually the simplest choice. For workflows spanning multiple threads, design an explicit schema and check how analysis tools display the thread of each event.

## 16. Combining Custom Events with Built-In Events

Custom events explain business semantics; built-in events show what the JVM and system were doing during the same window.

Example when checkout duration increases:

1. Custom event shows duration and outcome.
2. `jdk.GarbageCollection` shows whether a GC cycle coincided.
3. `jdk.JavaMonitorEnter` can reveal monitor contention.
4. Execution samples show CPU-consuming code paths.
5. Socket/I/O events help check downstream waits.
6. Thread CPU load and OS metrics distinguish CPU saturation from I/O waits.

Not every event is enabled in default profiles. Check JFR metadata and recording settings before concluding a corresponding event did not occur.

### 16.1. Interpretation Example

Suppose the custom event records checkout p99 at 900 ms. In the same window:

- Max GC pause was only 4 ms.
- The payment API call event shows a 760 ms duration.
- Threads consumed minimal CPU while waiting.
- No significant monitor contention occurred.

This evidence points investigation toward payment API/network wait rather than GC. If the payment API event is short while checkout is long and `queueWaitNanos` is high, inspect worker saturation or queue depth.

These numbers only illustrate how events combine. Always cross-check timestamps, durations, and event semantics; intervals can overlap.

## 17. Workflow for Implementing Custom JFR Events

1. **State the measurement question:** identify the operation or stage to explain.
2. **Choose boundaries:** duration event for operations; instant event for states or milestone markers.
3. **Name the event:** use a stable reverse-domain name.
4. **Design schema:** pick primitive/`String` fields, units, and meaningful categories.
5. **Audit data:** exclude PII, secrets, raw payloads, and unnecessary dimensions.
6. **Write the event class:** extend `Event` and add metadata annotations.
7. **Instrument code:** use `isEnabled()`, `begin`/`end`, `outcome`, and `shouldCommit()` in the proper order.
8. **Enable events:** via the `Recording` API or a JFC configuration.
9. **Capture a short recording:** use a representative workload and sensible thresholds.
10. **Read the recording:** `jfr summary`, `metadata`, `print`, or JDK Mission Control.
11. **Correlate built-in events:** GC, threads, CPU, monitors, and I/O.
12. **Measure overhead:** compare throughput, latency, CPU, and file size with events on vs. off.
13. **Roll out with controls:** bound duration, size, access permissions, and retention.
14. **Maintain schema:** keep semantics stable and document changes across app versions.

## 18. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Custom events automatically appear in every recording | Events must be enabled in recording settings and committed by code |
| `isEnabled()` is the same as `shouldCommit()` | `isEnabled` checks if enabled; `shouldCommit` checks if the completed event should be recorded |
| `shouldCommit()` is called before `end()` | For duration events, call after `end()` so duration is finalized |
| Event duration automatically measures the entire request | Duration covers only the interval between `begin()` and `end()` |
| Instant events require `begin`/`end` | Instant events can set fields and call `commit()` directly |
| Thresholds make instrumentation free | Thresholds filter commits; code still pays measurement and field-prep costs |
| Stack traces are always required | Stack traces increase size and overhead; enable only when call sites are needed |
| Recording the full request improves investigation | Payloads and object graphs raise overhead, cardinality, and data-exposure risk |
| Event classes replace built-in events | Custom events add business semantics and should be paired with built-in events |
| One duration event fits multi-threaded workflows | Async workflows typically require separate events and a correlation key |
| JFR is only for JVM engineers | Applications can define business events for operations and latency investigation |
| Missing custom events mean code never ran | Events may be disabled, filtered by threshold, or recorded with wrong settings |

## 19. Key Takeaways

- Custom JFR events add business semantics to the runtime timeline.
- Extend `jdk.jfr.Event` and use `@Name`, `@Label`, `@Category`, and `@Description` to define metadata.
- Duration events use `begin()`, `end()`, and `commit()`; instant events can commit directly.
- Use `isEnabled()` before expensive field computations; call `shouldCommit()` after `end()`.
- Use `@Timespan` and `@DataAmount` to describe field units.
- Enable custom events via the `Recording` API or JFC configuration; never assume default profiles enable custom events.
- Thresholds filter duration events but do not eliminate all instrumentation overhead.
- Enable stack traces only when call-site attribution is needed.
- Design bounded fields, stable schemas, and exclude secrets/PII/raw payloads.
- For asynchronous workflows, use separate events and a controlled correlation key.
- Pair custom events with GC, thread, CPU, monitor, and I/O events to explain root causes.
- Measure overhead, recording size, and latency before broad rollout.

When you need to explain a slow business operation, emit an event at a meaningful boundary recording duration, outcome, and a few quantitative fields. A small schema, intentionally enabled and paired with built-in JFR events, typically provides better evidence than large volumes of fragmented logs while keeping recording cost and data risk under control.

## References

- JEP 328 — Flight Recorder: https://openjdk.org/jeps/328
- JEP 349 — JFR Event Streaming: https://openjdk.org/jeps/349
- JDK Flight Recorder API, package jdk.jfr: https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/package-summary.html
- Recording API: https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/Recording.html
- Event API: https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/Event.html
- jcmd command reference: https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html
- JDK Mission Control: https://www.oracle.com/java/technologies/jdk-mission-control.html
