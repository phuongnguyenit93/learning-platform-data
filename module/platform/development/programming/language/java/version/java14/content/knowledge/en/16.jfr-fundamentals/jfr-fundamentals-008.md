# Correlating JFR Observations with Application Metrics

## 1. Goal: Moving from Two Data Sources to a Testable Hypothesis

**Java Flight Recorder (JFR)** records JVM events and can also record developer-defined business events. Meanwhile, applications typically already have **metrics** (request counts, error counts, latency), logs, and sometimes distributed tracing. When an application slows down, looking only at JFR or only at an application dashboard easily leads to unfounded conclusions.

Example: A dashboard reports **p95 latency increasing** at the same time JFR shows many GC events. That is a **temporal correlation**, not sufficient proof that GC is the cause. You must verify the same instance, same time window, same set of requests, and actual GC impact before concluding.

This lesson explains how to:
- Identify **what JFR observes**, what the application measures, and why the two sources do not necessarily have matching record counts.
- Align **time, instance, operation, deployment version**, and—when needed—an operation's correlation key.
- Correlate **throughput, error rate, and p50/p95/p99 latency** with JFR **CPU, GC, allocation, blocking, thread, and I/O** signals.
- Use a **custom JFR event** to link application context with JVM events when default telemetry lacks sufficient context.
- Avoid confusing **exact measurements, threshold-filtered events, sampled data, and causal hypotheses**.
- Build a Java 17+ example producing both application metrics and a `.jfr` file, then verify alignment using standard APIs.

**Currency:** JFR (module `jdk.jfr`) is an official tool that existed prior to Java 14 and remains supported on modern JDKs. This lesson uses only APIs and CLI tools applicable in **Java 17+**, without outdated JFR activation flags or legacy licensing mechanisms. Actual deployment details depend on the JVM, event configuration, and production environment.

## 2. Two Observation Sources Answer Two Different Sets of Questions

### 2.1. Metrics collected by the application

Metrics commonly found in application telemetry:

| Metric | Question it can answer | Scope |
| --- | --- | --- |
| **Request count** | How many requests were processed? | Service, endpoint/operation, instance, time window |
| **Throughput / RPS** | What is the serving rate in requests/second? | Total requests divided by measurement duration |
| **Error count / error rate** | How many requests failed? | Must define failure: 5xx, exceptions, timeouts, business outcomes? |
| **Latency p50/p95/p99** | Within what duration did 50%, 95%, 99% of requests complete? | Must know start/end boundaries, window, and histogram method |
| **In-flight requests** | How many requests are currently being processed? | Point in time or measurement window |
| **Queue length, DB pool, retries** | Where is the application waiting? | Business components or external dependencies |

These metrics describe **user-visible or business-visible behavior**. A request can be slow due to GC, CPU, locks, network, database, queues, or external systems. Metrics usually tell you a problem **is happening**, without always pinpointing which code or JVM resource caused it.

### 2.2. Data from JFR

JFR records typed **events** with timestamps and accompanying fields. Depending on recording settings, examples may include:

| JFR event / observation group | Helps investigate | Notes |
| --- | --- | --- |
| `jdk.CPULoad` | CPU load observed by the JVM at points in time | Periodic CPU measurement, not % CPU for a single endpoint |
| `jdk.ExecutionSample` | Samples of executing stacks | **Sampling**, not an exhaustive count of all calls |
| `jdk.GarbageCollection`, `jdk.GCPhasePause` | When GC occurred and significant pause phases | GC events do not prove which requests were slowed |
| `jdk.ObjectAllocationSample` | Object allocation samples and associated stacks | **Sample**, not a full list of every allocation |
| `jdk.JavaMonitorEnter` | Thread blocked trying to enter a monitor | May be filtered by a duration threshold |
| `jdk.ThreadPark`, `jdk.JavaMonitorWait` | Thread parked/waiting or waiting on a monitor | Waiting can be normal behavior, not automatically a bug |
| `jdk.SocketRead`, `jdk.SocketWrite` | Socket I/O activity and wait/completion duration | Consider thresholds, stacks, and relevant dependencies |
| **Custom Event** defined by the app | Operation duration, outcome, correlation key | Present only if instrumented and enabled/recorded |

Event names, fields, and availability depend on **JDK version, recording configuration, thresholds, sampling, and runtime execution**. Do not assume every `.jfr` file contains every event in this table. Check `jfr summary`, `jfr metadata`, and the source configuration before analyzing.

### 2.3. Distinguishing "observed" from "inferred"

- JFR shows a **GC pause** at the same time p95 rises: *temporal overlap*.
- JFR shows **blocked threads** during the same window queues grow: *sign of synchronization bottleneck*.
- JFR shows **long socket reads** during the same window latency rises: *possible I/O wait*.
- Tracing shows a specific request traversing a slow DB step, and a JFR custom event for that step is also long: *more direct evidence within the same operation scope*.

Never infer that **any interval without JFR events means the CPU was busy working**. Events may have been disabled, filtered, sampled out, or lacked corresponding instrumentation.

## 3. Choosing the Right Keys for Correlation

To make two sources comparable, first establish **a common unit of analysis**.

| Attribute / key | Application metrics | JFR | How to use |
| --- | --- | --- | --- |
| **Time** | Timestamp, time window, time-series charts | `getStartTime()`, `getEndTime()`, `getDuration()` | Place both sources on the same timeline |
| **Process / instance** | `service`, `instance`, host/container/pod | Recording captured from a **specific JVM** | Never mix JVM A with metrics from JVM B |
| **Operation** | Low-cardinality route/handler/job name | Custom event with operation field if instrumented | Group identical work types |
| **Outcome** | `OK`, `ERROR`, timeout... | Custom event with outcome if instrumented | Compare success and failure paths |
| **Correlation key** | Log/trace with request ID or span ID | Custom event with app-supplied ID field | Link an event to a single request when needed |
| **Deployment** | App version, config, feature flags | Collected concurrently; usually added from environment metadata | Avoid mixing pre- and post-change behavior |

**Do not put `requestId` into time-series metric labels.** `requestId` almost always has very high cardinality and can overload the metrics backend. Metrics should stick to **stable, low-cardinality** dimensions such as `operation`, `outcome`, and `instance` where appropriate. When per-request linkage is needed, use **logs, trace/span IDs, or custom JFR events** with controlled size, rate, and access permissions.

In the classroom example below, keys `lab-01`/`lab-02`/`lab-03` are purely synthetic data to illustrate joining records, **not a recommendation to write user identifiers or secrets into JFR**.

## 4. Synchronizing Time Before Comparing

### 4.1. Wall-clock time for window alignment, monotonic time for measuring duration

An application can record:

~~~java
java.time.Instant startedAt = java.time.Instant.now();
long beginNanos = System.nanoTime();
// Perform work...
long elapsedNanos = System.nanoTime() - beginNanos;
~~~

This is an **illustrative snippet** for use inside a method. The two values solve two distinct problems:

- `Instant.now()`: a **wall-clock** timestamp to place events on a calendar timeline and align with JFR/logs/tracing.
- `System.nanoTime()`: a **monotonic relative clock** suited for measuring elapsed time within the same JVM. Never interpret a raw `nanoTime` value as a UTC date/time.

JFR `RecordedEvent` provides `getStartTime()`, `getEndTime()`, and `getDuration()`. To correlate events, use these `Instant` / `Duration` types rather than parsing local time strings from console output.

If the two sources originate on **different machines**, synchronize system clocks (e.g., via NTP) and account for clock skew. If clock synchronization is unreliable, compare only **wider time windows** rather than claiming millisecond-exact alignment between two events.

### 4.2. Time zones and windows

For example, metrics might be stored in UTC while the JFR viewer displays the analyst's local time zone. Comparing `"10:00"` strings directly across both tools can be off by hours. Convert timestamps to a **common UTC / `Instant` reference** before selecting windows.

Recommended steps:

1. Identify from when to when metrics report an anomaly.
2. Normalize start/end timestamps, `ms` or `ns` units, time zones, and clock skew.
3. Extract JFR events only from the **exact JVM** and **exact window**.
4. Compare against metrics for that same instance or matching instance group.
5. Include windows **before**, **during**, and **after** the anomaly to establish a baseline.

A long-running request can start near the end of window A and finish in window B. Clarify whether metrics bucket latency by **start time or completion time**, and inspect both `startTime` and `endTime` on JFR events. Ignoring window bucketing can create discrepancies even when both sources are accurate.

## 5. Not All Counts and Latencies Are Directly Comparable

### 5.1. Request count differs from JFR event count

A single request may produce:
- Zero custom events if the event is disabled.
- One custom event spanning the entire request.
- Multiple events (DB, cache, external calls, processing phases) within the same request.
- Independent JVM events such as GC, allocation samples, or socket reads.

Thus **`requests = 10_000` does not imply `JFR events = 10_000`**. Only in tightly controlled cases like Section 9's example (one custom event per call, no filtering, recording covering the full duration) should counts match.

### 5.2. Percentiles and event durations are not the same

**p95 latency** is the threshold value below which roughly 95% of observations fall, depending on the metrics system's histogram/quantile algorithm. It is **not the sum** of JFR durations.

Take a synthetic dataset in `ms`:

~~~text
10, 20, 30, 40, 100
~~~

Using the **nearest-rank** method with 5 items, the p95 rank is `ceil(0.95 * 5) = 5`, so p95 is **100 ms**, whereas the mean is **40 ms**. Tools can choose different quantile algorithms, so agree on definitions before comparing dashboards.

A JFR event may record the `duration` of **a GC pause, monitor block, socket read, or custom request phase**. Those durations measure specific segments, may **overlap**, or may not span the entire request. Do not sum them arbitrarily to "compute p95."

### 5.3. Thresholds and sampling

Many JFR events are recorded conditionally:
- **Threshold**: events shorter than the threshold may not be stored.
- **Sampling**: only sampled stacks/allocations are recorded per configuration, not all occurrences.
- **Enabled settings**: an event type may be completely disabled.
- **Recording limits**: retention window, max age/size, and system conditions can evict needed data from the file.

Therefore, **not seeing an event does not mean the activity never happened**. Before drawing conclusions, check sample counts, thresholds, whether the recording covered the incident, and the JFR event type involved.

## 6. A Workflow for Correlating JFR with Application Metrics

### Step 1 — Ask a specific question

Instead of "Is anything weird in JFR?", start with:

> "During the 10-minute window when p95 for operation LOOKUP rose, which JVM was affected, and did the increased processing time coincide mainly with GC, CPU, blocking, or I/O?"

This defines the **target metric**, window selection, and candidate events to inspect.

### Step 2 — Lock down the context

Record `service`, `instance`, PID/JVM, `deployment version`, start/end timestamps, environment, and workload. In multi-replica deployments, an aggregated dashboard can mask a single unhealthy replica. If you do not yet know which instance is affected, break down metrics per instance first.

### Step 3 — Compare baseline vs. anomaly window

Choose a **baseline** window with roughly similar load and an **incident** window. Compare:
- RPS, error rate, p50/p95/p99.
- Operation mix, payload sizes, pool and queue metrics.
- JVM process CPU, heap usage, GC, allocation, threads.
- Any deployments, configuration changes, or traffic-mix shifts?

Avoid comparing 5 baseline requests against 50,000 incident requests and blaming p99 solely on the JVM.

### Step 4 — Capture or open a recording from the right instance

For a running JVM, `jcmd` provides `JFR.start`, `JFR.check`, `JFR.dump`, and `JFR.stop`. The following is an **illustrative diagnostic command sequence**, where PID `12345` is merely an example: replace it with the actual JVM PID from `jcmd -l`.

~~~bash
jcmd -l
jcmd 12345 JFR.start name=incident settings=profile duration=2m filename=incident.jfr
jcmd 12345 JFR.check
jfr summary incident.jfr
jfr print --events jdk.GarbageCollection,jdk.CPULoad incident.jfr
~~~

Wait for the recording file to complete before running `jfr summary`. To export a file while a recording is still running, use `JFR.dump` with the appropriate name and path. `settings=profile` collects more diagnostic detail than default; assess overhead, permissions, retention, and operational policy before enabling it in production. Never enable all events/stack traces at maximum frequency indefinitely.

**Command notes:** `jcmd` requires appropriate attach permissions on the target host/JVM; `jfr` operates on `.jfr` files. `jfr print --events ...` prints only events present in the recording; if no rows appear, check `jfr summary`, event names, and settings before concluding.

### Step 5 — Overlay timelines and test hypotheses

Place **p95 latency, error rate, and RPS** charts alongside JFR events filtered to the exact instance and time window. Check:
- Did **GC pauses** occur right when certain requests became abnormally slow?
- When latency spiked, was **process CPU** high alongside execution samples in a specific method group?
- Were there many **monitor enter/blocking** or `ThreadPark` events on critical threads?
- Did long **socket read/write** events coincide with external timeout errors?
- Did custom events for the specific operation start before and end after those phenomena?

If a correlation appears, confirm it using stack traces, spans, logs, profiles, load tests, or controlled experiments; **never assert causality solely from temporal coincidence**.

### Step 6 — State conclusions with confidence levels

A solid technical conclusion should document:
- **Observed facts:** e.g., "p95 increased from 120 ms to 420 ms on instance X."
- **Aligned JVM signals:** e.g., "JFR shows GC pauses within the same minute."
- **Alternative explanations:** request-mix shift, DB, downstream services, CPU contention.
- **Next verification:** filter requests at the exact timestamp, inspect the timeline, and verify once GC is tuned.

Do not conclude "GC added 300 ms to every request" from a single 150 ms GC event or a per-minute chart.

## 7. Custom JFR Events to Bridge Application Data and the JVM

When you need to know whether a GC pause or blocking event fell inside a **specific operation**, you can define a custom event:

~~~java
import jdk.jfr.Event;
import jdk.jfr.Name;

@Name("edu.demo.RequestWork")
class RequestWork extends Event {
    String operation;
    String correlationKey;
    String outcome;
}
~~~

This is a **standalone type definition example** that should be placed in an appropriate class when integrated. JFR events can carry primitive fields and supported reference types such as `String`. Do not arbitrarily declare complex objects, arrays, or collections as event fields expecting JFR to serialize them automatically.

A typical instrumentation path:

~~~java
RequestWork event = new RequestWork();
event.operation = "LOOKUP";
event.correlationKey = "lab-01"; // Synthetic ID in the lab exercise.
event.begin();
try {
    // Handle operation.
} finally {
    event.outcome = "OK";
    event.commit();
}
~~~

This is an **illustrative snippet**, and real outcomes must be set appropriately in your application's `catch`/`finally` blocks. `begin()` marks the start time, and `commit()` ends the duration (if `end()` was not called yet) and submits the event per settings. You can call `end()` explicitly if you want to close the measurement interval before doing other work.

In high-throughput production code:
- Use stable event and field names without embedding PII, tokens, or sensitive payloads.
- Add only fields that genuinely aid analysis: operation, outcome, business category, controlled correlation key.
- Consider `Event.isEnabled()` and `Event.shouldCommit()` before computing expensive fields.
- Set **thresholds, stack traces, and sampling strategies** aligned with your goal; intentionally skip short events if appropriate.
- Do not turn JFR into your primary metrics/tracing system: it is a complementary diagnostic source with its own cost and recording lifecycle.

## 8. Diagram of Correlating a Single Request

~~~text
APPLICATION                               JVM / JFR
-----------                               ---------
Receive request ID: lab-02
  | Record timestamp + operation
  | Start JFR custom event     -------->  event.begin()
  | Process; wait CPU/GC/I/O   -------->  JFR records JVM events if enabled
  | Record outcome=ERROR, timer --------> event.commit()
  | Increment requests/errors metrics
  v
Metrics aggregated by operation/time
  |
  +-- log/trace (ID, operation, outcome, duration)
  |
  +-- custom JFR event (ID, operation, outcome, startTime, duration)
                   |
                   v
        Match exact JVM + time window + ID
                   |
                   v
         Compare; test hypotheses
~~~

**Important caveat:** Even when a custom JFR event shares the same ID as a log/trace, it does not automatically prove the request experienced a particular GC pause. To analyze temporal relationships, verify whether the **request's start/end interval** and the **JVM event interval** actually overlap, on the exact JVM and exact thread when available. Overlapping within a JVM-wide window is only a signal, not proof of causation.

## 9. Complete Java 17+ Program: Joining Custom JFR Events with Simulated Metrics

This example uses an in-memory `List<AppMetric>` to simulate application metrics. It is **not a production metrics backend** (no Prometheus, OpenTelemetry, or real log files), yet it verifies joining both sides using simple data. The program:

1. Starts a `Recording` enabling only custom event `edu.demo.RequestWork` with `Duration.ZERO` threshold.
2. Runs three simulated operations using `Thread.sleep` for duration: two `LOOKUP` operations and one `UPDATE`.
3. Records each operation as an **AppMetric** with correlation key, operation, outcome, timestamp, and duration measured via `System.nanoTime()`.
4. Records **one custom JFR event** per operation, writing `correlation-demo.jfr`.
5. Reads the file back using `RecordingFile.readAllEvents` to verify matching keys, operation/outcome, timestamps, and event counts.

**Filename: `JfrMetricsCorrelationDemo.java`**

~~~java
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class JfrMetricsCorrelationDemo {
    @Name("edu.demo.RequestWork")
    @Label("Request Work")
    @Category({"Demo", "Application"})
    static class RequestWork extends Event {
        @Label("Operation")
        String operation;
        @Label("Correlation Key")
        String correlationKey;
        @Label("Outcome")
        String outcome;
    }

    record AppMetric(String key, String operation, String outcome,
                     Instant startedAt, long elapsedNanos) {}

    static AppMetric runRequest(String key, String operation, boolean fail)
            throws InterruptedException {
        String outcome = fail ? "ERROR" : "OK";
        Instant startedAt = Instant.now();
        long beganNanos = System.nanoTime();
        RequestWork event = new RequestWork();
        event.correlationKey = key;
        event.operation = operation;
        event.begin();
        try {
            Thread.sleep(fail ? 25 : 15);
        } finally {
            event.outcome = outcome;
            event.commit();
        }
        return new AppMetric(key, operation, outcome,
                startedAt, System.nanoTime() - beganNanos);
    }

    public static void main(String[] args) throws Exception {
        Path output = Path.of(args.length > 0 ? args[0] : "correlation-demo.jfr");
        List<AppMetric> app = new ArrayList<>();
        try (Recording recording = new Recording()) {
            recording.setName("lesson-correlation");
            recording.enable(RequestWork.class)
                     .withThreshold(Duration.ZERO).withoutStackTrace();
            recording.start();
            app.add(runRequest("lab-01", "LOOKUP", false));
            app.add(runRequest("lab-02", "LOOKUP", true));
            app.add(runRequest("lab-03", "UPDATE", false));
            recording.stop();
            recording.dump(output);
        }

        Map<String, AppMetric> byKey = new HashMap<>();
        for (AppMetric m : app) {
            byKey.put(m.key(), m);
        }

        int jfrCount = 0;
        int joined = 0;
        boolean attributesMatch = true;
        boolean timesMatch = true;
        boolean durationsPresent = true;
        for (RecordedEvent event : RecordingFile.readAllEvents(output)) {
            if (!event.getEventType().getName().equals("edu.demo.RequestWork")) {
                continue;
            }
            jfrCount++;
            AppMetric m = byKey.get(event.getString("correlationKey"));
            if (m == null) {
                attributesMatch = false;
                timesMatch = false;
                continue;
            }
            joined++;
            attributesMatch &= m.operation().equals(event.getString("operation"));
            attributesMatch &= m.outcome().equals(event.getString("outcome"));
            timesMatch &= !event.getStartTime().isBefore(m.startedAt().minusSeconds(5));
            timesMatch &= !event.getStartTime().isAfter(m.startedAt().plusSeconds(5));
            durationsPresent &= !event.getDuration().isNegative();
        }

        System.out.println("App requests: " + app.size());
        System.out.println("App errors: " + app.stream()
                .filter(m -> m.outcome().equals("ERROR")).count());
        System.out.println("LOOKUP requests: " + app.stream()
                .filter(m -> m.operation().equals("LOOKUP")).count());
        System.out.println("App durations positive: " + app.stream()
                .allMatch(m -> m.elapsedNanos() > 0));
        System.out.println("JFR custom events: " + jfrCount);
        System.out.println("Joined by correlation key: " + joined);
        System.out.println("Operation/outcome agree: " + attributesMatch);
        System.out.println("Timestamps aligned: " + timesMatch);
        System.out.println("JFR durations nonnegative: " + durationsPresent);
        System.out.println("Recording created: " + Files.isRegularFile(output));
    }
}
~~~

### 9.1. Running the test

Requires **JDK 17 or later** with the `jdk.jfr` module and bundled JDK tools. Run inside the directory containing the source file:

~~~bash
javac -encoding UTF-8 --release 17 JfrMetricsCorrelationDemo.java
java JfrMetricsCorrelationDemo correlation-demo.jfr
jfr summary correlation-demo.jfr
jfr print --events edu.demo.RequestWork correlation-demo.jfr
~~~

**Verified 10-line stdout of the program on a JDK supporting JFR:**

~~~text
App requests: 3
App errors: 1
LOOKUP requests: 2
App durations positive: true
JFR custom events: 3
Joined by correlation key: 3
Operation/outcome agree: true
Timestamps aligned: true
JFR durations nonnegative: true
Recording created: true
~~~

Next, `jfr summary` lists event statistics in the recording; in the verified run, there is a line for `edu.demo.RequestWork` with **Count = 3**. `jfr print --events edu.demo.RequestWork` filters events of that name and displays the `operation`, `correlationKey`, and `outcome` fields corresponding to the three runs.

**Distinguish clearly:** Counts of **other JFR event types** in the recording and exact `startTime`/`duration` values vary by JVM and run; only the invariant-checking stdout above is designed to be deterministic. Do not use this example to extrapolate general JVM event counts or exact timings on another machine.

### 9.2. Why did three events join with three metrics?

In the example, each `runRequest(...)` call:
- Receives a unique synthetic key from `lab-01`, `lab-02`, `lab-03`.
- Assigns the key and operation to `RequestWork`.
- Calls `event.begin()` before the operation and `event.commit()` in `finally`.
- Returns an `AppMetric` record with the same key and outcome.
- Runs under a recording enabling that event class with threshold zero, ensuring those events **qualify to be recorded** rather than being dropped by a positive threshold.

After recording, `byKey.get(event.getString("correlationKey"))` looks up the matching metric. Both `operation` and `outcome` are cross-checked to guard against "same ID, different business work." The ±5-second tolerance in the example is a **wide check window for the lab exercise**, not a timing precision promise or a recommended production tolerance.

### 9.3. Do not strictly equate durations across both sides

The application measures `elapsedNanos` starting right **before creating the event**, whereas `RequestWork` begins at `event.begin()` and ends at `event.commit()`. The two pairs of measurement boundaries do not coincide identically, and emitting an event also incurs overhead. Therefore the example only checks that durations are **positive / non-negative**, without asserting nanosecond equality.

When analyzing production latency:
- Precisely define the start/end points of **request SLAs** and **custom JFR events**.
- If measuring the entire request in both places, use consistent logical boundaries.
- Compare distributions/deltas over windows with enough samples rather than comparing isolated `nanoseconds`.
- When measuring individual **phases**, do not expect the sum of phase durations to equal 100% of wall-clock latency if there is overlap, queuing, or uninstrumented overhead.

### 9.4. Why not put the entire request list into metric labels?

The app uses `List<AppMetric>` for convenience over **three items**, whereas real systems store **counts and histograms** per operation/status/window. High-cardinality correlation keys like `requestId` belong in **logs/traces or bounded custom events**, not metric labels.

In production, never retain an unbounded list of requests in heap just to calculate counts or p95. Use proper metrics/tracing systems with retention, sampling, and data protection policies.

### 9.5. Note on the `fail` example

In the demo, `fail == true` is used to **set `outcome = ERROR`** and simulate a request treated as failed; it **does not throw an actual exception**. Hence `App errors: 1` reflects the **outcome label in test data**, not a JVM exception count.

In real applications, outcomes should reflect the service's business contract (HTTP status, timeout, validation error, exception, etc.) and be recorded consistently across metrics, logs/traces, and custom JFR events.

## 10. For Large JFR Files: Read Sequentially

`RecordingFile.readAllEvents(path)` is convenient for small examples because it loads a list of events into memory. For large recordings, Oracle explicitly notes that this API **is not intended for large files**. Use `RecordingFile` sequentially event by event:

~~~java
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;
import java.nio.file.Path;

public final class JfrStreamExample {
    public static void main(String[] args) throws Exception {
        try (RecordingFile file =
                     new RecordingFile(Path.of("correlation-demo.jfr"))) {
            while (file.hasMoreEvents()) {
                RecordedEvent event = file.readEvent();
                if ("edu.demo.RequestWork".equals(
                        event.getEventType().getName())) {
                    System.out.println(event.getString("operation"));
                }
            }
        }
    }
}
~~~

This is a **second standalone program**; save it as `JfrStreamExample.java` and run it after the main demo generates `correlation-demo.jfr`. It prints three operation lines in the order events were read for that demo, though in general recordings, order and counts depend on capture timing. You do not need to load every event into RAM just to filter one event type or maintain counters per time window.

Read JFR files only from **trusted sources** and respect access permissions: files can contain method names, stack traces, paths, hosts, threads, and sensitive metadata depending on configuration.

## 11. Practical Case Study: p95 Latency Increases

Suppose a system shows **illustrative** data (not measurements from a real system):

| Metric on the same instance | 10-minute baseline | 10-minute anomaly window |
| --- | ---: | ---: |
| RPS | 70 | 72 |
| Error rate | 0.2% | 2.0% |
| p50 latency | 35 ms | 40 ms |
| p95 latency | 120 ms | 420 ms |
| p99 latency | 200 ms | 800 ms |

JFR observations on the same JVM during the anomaly window show several GC pauses and more threads waiting longer on I/O than during baseline.

**Correct reasoning:**

1. **p50 mostly flat, p95/p99 sharply up:** the issue is concentrated in the distribution tail, not necessarily slowing every request.
2. **RPS nearly unchanged:** reduces the likelihood that raw request volume alone caused it, though workload mix or payload sizes could still have changed.
3. **Error rate up:** could relate to timeouts or downstream issues; check error codes and operations.
4. **Coinciding GC pauses:** a valid hypothesis to test, but compare pause durations, involved threads, and number of affected requests.
5. **Prolonged socket events:** an alternative hypothesis is slow I/O dependencies; check downstream traces, logs, and metrics.

**Do not conclude:** "p95 increased by 300 ms because of GC" merely because a 150 ms GC pause occurred in the same minute. GC duration, frequency, overlap with requests, and latency outside the JVM must be quantified and compared.

**Stronger evidence:** Pick several slow requests identified via traces/logs, inspect concurrent custom JFR events/operations, compare against GC/blocked/socket events occurring inside those exact request intervals, and repeat across multiple requests and windows. In multi-instance systems, analyze only the JFR recording from the instance that actually handled those requests.

## 12. Common Correlation Pitfalls

| Pitfall | Why is it wrong? | Better practice |
| --- | --- | --- |
| Comparing `request count` directly to `jdk.ExecutionSample` count | ExecutionSample is a stack sample, not one event per request | Use request metrics for throughput; sampling for CPU hotspots |
| Seeing no `SocketRead` and concluding no I/O occurred | Event may be disabled/filtered/thresholded, or I/O took another path | Check JFR settings, thresholds, and traces/logs |
| Comparing service-wide p95 to one JVM's JFR recording | Both sources do not cover the same instance set | Slice metrics per instance or collect corresponding JFR recordings |
| Matching local time strings from two machines in different time zones | Easy to misalign by hours | Normalize timestamps to UTC/`Instant` |
| Mixing per-minute RPS with single-request durations without understanding denominators | One is an aggregate, the other an individual observation | Align window, population, and units |
| Taking many `ThreadPark` events as proof of a bug | Thread parking can be normal scheduler coordination | Check stacks, thread roles, durations, and SLA impact |
| Summing all GC/socket/monitor durations into request latency | Intervals can overlap or belong to other requests | Build per-request/phase timelines and find intersections |
| Putting `requestId` in metric labels | Cardinality explosion | Put keys in traces/logs or bounded custom events |
| Comparing `nanoTime()` across two JVMs | `nanoTime` values are not a shared epoch timestamp | Use synchronized wall-clock time to align timelines |
| Assuming custom events are always recorded regardless of threshold | JFR applies enabled/threshold/sampling/retention settings | Inspect config and verify presence in `jfr summary` |
| Using `readAllEvents` on huge files | Loads all events into RAM | Iterate sequentially with `RecordingFile` |
| Putting emails, tokens, or payloads into JFR events | Risks leaking sensitive data via recordings | Record minimal fields without sensitive content |
| Assuming two rising charts confirm causation | Correlation does not prove causality | Inspect stacks/traces, run controlled tests, compare baseline |
| Running dense recordings indefinitely in production | Can create heavy overhead and large files | Bound duration, size, thresholds, permissions, and retention |

## 13. Designing a Minimal Correlation Dashboard

An effective diagnostic dashboard can be organized into three layers:

**Application layer (SLO):**
- RPS, error count/rate, p50/p95/p99 latency by service/operation.
- Queue depth, active requests, retries, or dependency latency where available.
- Metrics tagged by exact instance or filterable by instance/deployment.

**JVM/JFR layer:**
- Process CPU, heap/GC activity, allocation signals.
- Thread blocking, park/wait, socket operations, execution samples if available.
- A JFR timeline traceable back to stack traces and event details.

**Correlation layer:**
- Identical UTC window, instance, and deployment.
- Markers for deployments, traffic surges, and dependency incidents.
- Custom events or traces/logs to connect slow requests to JVM operations when needed.

Note that JFR does not itself provide a **time-series metrics dashboard** like a monitoring system. You can open recordings in **JDK Mission Control (JMC)** or process them with `jfr`/APIs, then compare against your metrics system. Export/import workflows, permissions, and tool versions must be managed separately by your project.

## 14. Practice Exercises

### Exercise 1 — Choosing the right comparison

Metrics report `LOOKUP p95 = 350 ms` over one minute, while `jfr summary` reports `jdk.ExecutionSample` has 200 events. Can we conclude `200` of the LOOKUP requests were slow?

**Answer:** No. `jdk.ExecutionSample` is an **execution sample**, not a request-counting event. You need request counts, latency distributions, and traces/custom events actually tied to LOOKUP.

### Exercise 2 — Finding reasons for event count mismatch

The app logs 10,000 requests in 10 minutes, while the recording only has 200 custom events. List at least four explanations.

**Suggested answer:**
1. JFR recorded for only **part** of the 10 minutes.
2. The recording came from **one replica**, whereas metrics aggregated multiple replicas.
3. Custom events were filtered by a **threshold** or disabled during part of the window.
4. Only a subset of operations were instrumented, or requests were **sampled**.
5. The recording was trimmed by retention/`maxAge`/`maxSize`, or clock skew existed between the two sources.

Do not call it "9,800 lost requests" without checking how collection was configured.

### Exercise 3 — Joining IDs and comparing operations

Suppose:
- App metric/log: `lab-02, LOOKUP, ERROR, 25 ms`.
- Custom JFR event: `lab-02, LOOKUP, ERROR, duration≈24 ms`.
- A GC event occurred in the same 1-minute window.

**Question:** What firm conclusion is justified?

**Answer:** Both the custom JFR record and app record share the same key, operation, outcome, and closely matching duration, so **they likely correspond to the same operation**, provided the key is unique within the collection scope. You cannot yet conclude GC was the cause; inspect **start/end times**, the exact JVM, temporal overlap, and additional evidence.

### Exercise 4 — Distinguishing timestamp and duration

~~~java
Instant now = Instant.now();
long before = System.nanoTime();
// Work...
long elapsed = System.nanoTime() - before;
~~~

**Question:** Should you use `now` or `before` to place the event on a dashboard's UTC timeline?

**Answer:** `now` is a wall-clock timestamp convertible to UTC. `before` is only a relative monotonic counter within the JVM, suitable for computing duration inside the same process rather than a shared cross-machine clock.

### Exercise 5 — Modifying the demo to test a mismatch

In `JfrMetricsCorrelationDemo`, change `event.outcome` to `"UNKNOWN"` for `lab-02` only, while keeping `AppMetric` as `ERROR`. Predict which output changes.

**Answer:** `Operation/outcome agree: false`. `Joined by correlation key` remains `3` because the key did not change, demonstrating that **joining on the same key does not guarantee data across both sides is fully consistent**.

### Exercise 6 — Why doesn't p95 equal "longest GC pause"?

Suppose p95 request latency is 420 ms and the longest recorded GC pause is 150 ms. Can you conclude GC accounts for 150/420 of p95?

**Answer:** No. p95 is a **distribution statistic across many requests**, whereas the longest GC pause is a **single JVM event**. They do not share the same measurement unit or population. You must align individual request intervals with GC pauses and affected distributions before estimating contribution.

## 15. Checklist Before Concluding an Incident

- [ ] Identify the **target metric** (p95, errors, throughput, etc.) and its exact definition.
- [ ] Compare the same **service, instance/JVM, deployment, and operation**.
- [ ] Align timestamps in the same time zone, assess clock skew, and define clear baseline/incident windows.
- [ ] Distinguish **wall-clock timestamps** from elapsed times measured with `System.nanoTime()`.
- [ ] Inspect **JFR event types, configuration, thresholds, sampling, and retention**.
- [ ] Never substitute `ExecutionSample` / `ObjectAllocationSample` counts for request counts.
- [ ] Never substitute aggregate percentiles for individual event durations.
- [ ] Ensure traces/logs/custom events exist when tying JVM signals to a specific request.
- [ ] Check evidence against the hypothesis, not only evidence supporting it.
- [ ] Collect recordings in compliance with access controls, sensitive-data rules, storage limits, and overhead policies.

## 16. Key Takeaways

1. **Application metrics** show user/business impact; **JFR** shows JVM phenomena and instrumented custom events.
2. Accurate correlation requires aligning **time windows, process/instance, operation, and population**. For individual requests, a **controlled correlation key** can be added.
3. **Count ≠ sampled event count; p95 ≠ sum of durations.** Understand thresholds and sampling before interpreting numbers.
4. `Instant` places events on a timeline; `System.nanoTime()` measures elapsed time within the same JVM.
5. `jdk.jfr.Event` and `RecordingFile` support application-event correlation; `jfr summary`/`print` and `jcmd` are the current CLI tools.
6. A valid conclusion is an **evidence-backed hypothesis**, not "two charts went up together so A caused B."

**Official Documentation (Still Applicable):**
- [Oracle Java SE 17 — Flight Recorder API, creating and recording custom events](https://docs.oracle.com/en/java/javase/17/jfapi/creating-and-recording-your-first-event.html).
- [Oracle Java SE 17 — `jdk.jfr.Event`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Event.html).
- [Oracle Java SE 17 — `jdk.jfr.Recording`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Recording.html).
- [Oracle Java SE 17 — `RecordingFile`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html).
- [Oracle Java SE 17 — `jfr` command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jfr.html), including `summary`, `print`, and event filtering.
- [Oracle Java SE 17 — `jcmd` command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html), including `JFR.start`, `JFR.dump`, `JFR.stop`.
- [Oracle Java SE 17 — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/17/troubleshoot/troubleshoot-performance-issues-using-jfr.html).