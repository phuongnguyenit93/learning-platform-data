# Recording Business Events and Analyzing JFR Recordings (Java 11+)

## 1. Objectives and Practice Scenario

An order-processing service needs to answer: within a given time window, how many requests succeeded or failed, how long each operation took, and what the JVM was doing during high-latency intervals? We will create **application-defined JFR events**, save them to a `.jfr` file, read the file to aggregate outcomes, and learn how to inspect a running JVM.

After completing this lesson, you will be able to:
- Design a business event with a meaningful name, category, label, and data fields.
- Emit events on both success and failure paths, measuring the exact processing span.
- Record and read recordings using the `jdk.jfr` / `jdk.jfr.consumer` APIs available since JDK 11.
- Use `jfr`, `jcmd`, and JDK Mission Control (JMC) to inspect and analyze recordings.
- Recognize the performance, security, and reliability boundaries of JFR.

**Prerequisites:** JDK 11 or later (e.g., Java 17/21/25); check `java -version`, `javac -version`, `jfr --help`. Use a full JDK so the command-line tools are available. Examples use only APIs present since JDK 11, requiring no external libraries or legacy mechanisms.

## 2. What Does JFR Store, and When Should You Create a Business Event?

**Java Flight Recorder (JFR)** is an event-recording and diagnostics engine built into the JVM. A recording can capture JVM events such as GC, threads, CPU, and allocations alongside custom application events. Each event has an **event type**, **timestamp**, optional **duration**, **thread**, **stack trace** (if enabled), and custom fields. The binary `.jfr` file is designed for offline analysis; it is not a plain-text log file.

Business example: after processing an order, emit `demo.business.OrderProcessed` with `orderId` (a non-sensitive sample ID), `outcome` = `SUCCESS` or `FAILED`, `amountCents`, and processing duration. Business events answer "what operation occurred and what was its outcome"; JVM events help investigate why a phase may have been slow.

**Distinguishing tools:** JFR is for performance diagnostics and time-correlated event inspection. Logs support message lookup, metrics support continuous monitoring, and distributed tracing connects services; these tools complement one another. Recordings can be disabled, filtered, size-capped, or captured only within a time window, so **JFR event counts must never be treated as a complete transaction ledger or guaranteed audit log**.

Event design conventions:
- Use a stable namespaced name (`demo.business.OrderProcessed`); avoid renaming events/fields arbitrarily because analyzers depend on this schema.
- Record only data needed for diagnostics. Never put passwords, tokens, customer payloads, payment details, or raw PII into recordings.
- Java JFR events support primitive fields, `String`, `Thread`, and `Class`; do not declare `List`, enums, or arbitrary domain objects expecting JFR to serialize them automatically. Convert to simple, length-bounded values.
- Call `event.begin()` before the operation and `event.commit()` afterward to capture duration; for instantaneous events, `commit()` alone suffices. `@StackTrace(false)` is usually appropriate for high-frequency business events; enable stack traces deliberately when diagnosing.

## 3. Complete Hands-on Exercise: Recording, Dumping, and Reading JFR

Create **`BusinessJfrDemo.java`** with all of the following content. The program runs on JDK 11+, records three simulated operations, and then reads only `demo.business.OrderProcessed` events to count successes/failures and sum successful order amounts.

~~~java
import java.nio.file.Path;
import jdk.jfr.Category;
import jdk.jfr.Description;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.StackTrace;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public final class BusinessJfrDemo {
    @Name("demo.business.OrderProcessed")
    @Label("Order processed")
    @Category({"Business", "Orders"})
    @Description("Outcome and latency for an order operation")
    @StackTrace(false)
    static final class OrderProcessed extends Event {
        @Label("Order ID") String orderId;
        @Label("Outcome") String outcome;
        @Label("Amount in cents") long amountCents;
    }

    public static void main(String[] args) throws Exception {
        Path file = Path.of("orders.jfr");
        try (Recording recording = new Recording()) {
            recording.enable(OrderProcessed.class)
                     .withoutThreshold()
                     .withoutStackTrace();
            recording.start();
            process("ORD-001", 15_000, true);
            process("ORD-002", 9_000, false);
            process("ORD-003", 18_000, true);
            recording.stop();
            recording.dump(file);
        }

        int success = 0;
        int failure = 0;
        long successfulAmountCents = 0;
        try (RecordingFile input = new RecordingFile(file)) {
            while (input.hasMoreEvents()) {
                RecordedEvent event = input.readEvent();
                if (!"demo.business.OrderProcessed".equals(
                        event.getEventType().getName())) {
                    continue;
                }
                String outcome = event.getString("outcome");
                if ("SUCCESS".equals(outcome)) {
                    success++;
                    successfulAmountCents += event.getLong("amountCents");
                } else if ("FAILED".equals(outcome)) {
                    failure++;
                }
            }
        }
        System.out.printf(
            "Processed=%d, succeeded=%d, failed=%d, successfulAmountCents=%d%n",
            success + failure, success, failure, successfulAmountCents);
    }

    private static void process(String id, long cents, boolean succeeds)
            throws InterruptedException {
        OrderProcessed event = new OrderProcessed();
        event.orderId = id;
        event.amountCents = cents;
        event.outcome = "FAILED";
        event.begin();
        try {
            Thread.sleep(10);
            if (succeeds) {
                event.outcome = "SUCCESS";
            }
        } finally {
            event.commit();
        }
    }
}
~~~

Run in the directory containing the source file:

~~~bash
javac --release 11 BusinessJfrDemo.java
java BusinessJfrDemo
jfr summary orders.jfr
jfr print --events demo.business.OrderProcessed orders.jfr
~~~

**Exact stdout line printed by the Java program:**

~~~text
Processed=3, succeeded=2, failed=1, successfulAmountCents=33000
~~~

After running, `orders.jfr` exists in the working directory. `jfr summary` shows event type statistics in the file; `jfr print --events demo.business.OrderProcessed orders.jfr` prints details of the three business events. Timestamps, durations, file sizes, and other JVM events depend on the environment, so there is no fixed stdout for the two `jfr` commands.

**Explanation of key points:**
1. `@Name` is the stable identifier for filtering and machine processing; `@Label`, `@Description`, and `@Category` help human readers identify the event in analysis tools.
2. `recording.enable(OrderProcessed.class).withoutThreshold()` enables this event with no duration filter, ensuring all three operations are recorded. `withoutStackTrace()` avoids capturing unnecessary stack traces in the example.
3. `recording.start()` begins capture; `recording.stop()` stops it; `recording.dump(file)` writes the recording to disk. `try-with-resources` closes resources even if an error occurs.
4. `event.begin()` records the start timestamp, and `event.commit()` ends and attempts to record the event. `finally` ensures failed/exception paths are also committed. Defaulting `outcome` to `FAILED` prevents interrupted operations from being miscounted as successes.
5. `RecordingFile` reads **one event at a time** instead of loading the entire file into memory; checking `getEventType().getName()` before calling `getString("outcome")` and `getLong("amountCents")` ensures JVM events do not corrupt the counts.
6. The amount sum adds only the two `SUCCESS` orders: `15_000 + 18_000 = 33_000` cents. This calculation illustrates analysis technique, **not a reliable financial report** sourced from JFR.

In a real application, replace `Thread.sleep(10)` with actual business logic and set `SUCCESS` only after the work genuinely completes under your system's semantics (for example, after transaction commit). For asynchronous processing, redefine measurement boundaries because a single method's duration does not necessarily equal end-to-end business latency.

## 4. Reading and Analyzing Recordings

### 4.1 Selective Event Reading

A `RecordedEvent` exposes:
- `getStartTime()`, `getEndTime()`: timestamps; `getDuration()`: `Duration` measured from `begin` to `end`/`commit`.
- `getEventType().getName()`: declared event type name.
- `getString("outcome")`, `getLong("amountCents")`: custom schema fields; `hasField("fieldName")` is useful when reading files across multiple schema versions.
- `getThread()` and `getStackTrace()`: context if captured in the recording; stack trace may be `null` when disabled.

Example of additional processing **placed inside the `RecordedEvent` read loop**, after filtering by event name:

~~~java
long elapsedMillis = event.getDuration().toMillis();
String outcome = event.getString("outcome");
String orderId = event.getString("orderId");
// Aggregate elapsedMillis by outcome/time window; use orderId only per data policy.
~~~

The snippet above is an **integration fragment**, not a standalone runnable program. For large recordings, iterate via `RecordingFile` and aggregate incrementally; do not default to `RecordingFile.readAllEvents(path)` because it holds all events in memory.

### 4.2 Interpreting Metrics Accurately

| Metric of interest | How to derive from events | Limitations to understand |
| --- | --- | --- |
| Observed operation count | Count `demo.business.OrderProcessed` within the recording window | Reflects only captured events; not the absolute total of orders |
| Observed error count & rate | Count `outcome = FAILED`; divide by total events in the same window | If thresholds or sampling are active, the sample can be biased |
| Average, p95 duration | Read `getDuration()`, group by type/outcome, sort to compute percentiles | With small sample sizes, p95 does not represent real load; duration depends on measurement boundaries |
| Successful amount in sample | Sum `amountCents` for `SUCCESS` | Illustrative only; financial totals must come from the authoritative business datastore |
| Possible causes of slowness | Align business event timelines with GC, CPU, locks, threads, and allocations | Temporal overlap is an investigative lead, not automatic proof of causation |

When computing p95 from `n` durations sorted in ascending order, a common convention is picking element `ceil(0.95 × n)` (1-based); state your percentile convention and time resolution explicitly when comparing across reports. Do not rely on total event counts if the recording had drops or filters.

### 4.3 Using Tools to Inspect and Cross-Check

- `jfr summary orders.jfr`: confirms the file is valid, events were captured, and shows counts per event type.
- `jfr print --events demo.business.OrderProcessed orders.jfr`: lists just the business events, their fields, and durations; `--json` can export data for external analysis tools.
- **JDK Mission Control (JMC)**: open `orders.jfr`, locate the event by name in the Event Browser, inspect histograms/time ranges/threads, and correlate the same time window with enabled JVM events. JMC is a separate tool not bundled with every JDK by default.
- Additional useful JVM events (GC, CPU, thread park, execution samples, etc.) can be enabled depending on goals and settings, but always verify they are **actually present in the file** before drawing conclusions.

## 5. Capturing Data from a Running JVM with `jcmd`

You do not need to modify code to start a JFR recording on a supported JVM; `jcmd` controls the target JVM using process-level permissions. Replace `12345` with the actual PID listed by `jcmd`, then run in sequence:

~~~bash
jcmd
jcmd 12345 JFR.start name=Orders settings=default
jcmd 12345 JFR.check
jcmd 12345 JFR.dump name=Orders filename=orders-live.jfr
jcmd 12345 JFR.stop name=Orders
jfr summary orders-live.jfr
jfr print --events demo.business.OrderProcessed orders-live.jfr
~~~

`JFR.dump` snapshots an active recording to a file without stopping it; `JFR.stop` ends it. Relative paths in `filename` resolve relative to the target JVM's environment, so use an OS-appropriate absolute path to locate the file reliably. Verify read/write permissions, disk space, and retention policies before recording in production.

`settings=default` prioritizes low overhead for continuous/routine observation; `settings=profile` captures finer detail and its overhead should be evaluated under realistic load. To stop automatically, pass `duration=60s` to `JFR.start` and specify an output file appropriately. Available options depend on the running JDK: check locally with `jcmd 12345 help JFR.start`.

## 6. Adding Instrumentation to Real Applications

Service integration should follow three rules:

1. **Attach events to exact business boundaries.** For example, `PaymentAuthorized` should mark `SUCCESS` only when the processor confirms the corresponding outcome, not when sending the request begins. For transactions or queue pipelines, distinguish "received", "processed", and "committed" states.
2. **Preserve the error path.** Instantiate the event, assign the default failure state, call `begin`, execute inside `try`, update to `SUCCESS` on success, and call `commit` inside `finally`. If an error code is needed, use a normalized code; avoid recording exception messages containing sensitive data.
3. **Minimize cost under high load.** Never construct large strings or invoke expensive APIs solely to populate event fields. `event.isEnabled()` checks whether the event is active; `event.shouldCommit()` also evaluates duration thresholds, making it ideal for guarding costly metadata computation after measuring duration. Disable stack traces unless needed; choose emission points and enablement conditions deliberately.

**Duration thresholds (`threshold`):** When investigating only slow operations, you can configure:

~~~java
recording.enable(OrderProcessed.class)
         .withThreshold(java.time.Duration.ofMillis(50));
~~~

This keeps only events whose duration meets the threshold, so fast operations are omitted. **Never compute system-wide error rates or throughput from a threshold-filtered recording.** For statistics covering both successes and failures as in the example, use `withoutThreshold()`.

**Schema management:** Keep event names stable, name fields consistently, and include explicit units such as `amountCents`. When evolving schemas, readers should check `hasField(...)` or versioning to handle older recordings; ensure schema changes do not leak sensitive data. Avoid fields with huge values or high cardinality when they do not aid diagnostics.

**Operational safety:** JFR typically has low overhead, though never zero; adding more events, stack traces, and detail increases cost. Bound recording duration and disk usage, protect `.jfr` files as internal data, restrict read/write access, and purge according to policy. For long-term operational alerting dashboards, emit metrics from an authoritative source rather than assuming JFR always captures every event.

## 7. Self-Check Exercises and Passing Criteria

1. **Run the demo** and confirm exact stdout: `Processed=3, succeeded=2, failed=1, successfulAmountCents=33000`. Verify `orders.jfr` exists.
2. **Inspect the recording** with `jfr summary` and `jfr print --events demo.business.OrderProcessed`. Locate all three business events; inspect `outcome`, `amountCents`, and durations (which vary across runs).
3. **Modify data**: change the `succeeds` argument of `ORD-003` from `true` to `false` and re-run. Expected output: `Processed=3, succeeded=1, failed=2, successfulAmountCents=15000`.
4. **Explore thresholds**: try `withThreshold(Duration.ofMillis(50))` in the demo with `Thread.sleep(10)`. The event count may be 0 if every operation finishes under 50 ms; verify empirically since OS scheduling can introduce jitter. Explain why this setting cannot be used to compute error rates.
5. **Deeper analysis practice**: capture a recording of a running application via `jcmd`, open it in JMC, filter business events over time, and correlate with threads/CPU/GC if those event types are present. Write a conclusion grounded in observed data, clearly noting unverified hypotheses.

**Checklist before marking this lesson complete:** events align with business boundaries; both success and failure are recorded; Java code compiles on JDK 11; the file contains expected event names and fields; the reader filters by exact type; counts and totals match the example; no secrets are recorded; and recording coverage limits are understood.

## 8. Applicable Official Documentation

- [JDK 11 — `jdk.jfr.Event` API](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html)
- [JDK 11 — `Recording` API](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html)
- [JDK 11 — `RecordingFile` API](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html)
- [Dev.java — Configuring JFR](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/configure/)
- [Oracle — `jfr` command reference](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jfr.html)
- [Oracle — JDK Mission Control User Guide](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/jdk-mission-control.html)

The material above relies on the current `jdk.jfr` mechanism and APIs available since Java 11. When working on newer JDKs, consult the documentation for the exact JDK version in use to verify CLI options and configuration overhead.