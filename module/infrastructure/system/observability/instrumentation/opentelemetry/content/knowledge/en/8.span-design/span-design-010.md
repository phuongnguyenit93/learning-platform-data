# Wall-Clock Time and Elapsed Time Measurement

In traces, every span has a start time and an end time. Backends use these two points to compute duration, order operations, and render cross-service execution flows. However, calendar time and elapsed time are two different quantities. Java applications have a system clock for obtaining absolute timestamps and a monotonic clock for measuring elapsed time. Misusing the two clock types can produce wrong timestamps, unstable durations, or confusing traces when services run across multiple machines.

For Java/Spring Boot applications integrating OpenTelemetry, you must understand how the SDK records span timestamps, when to supply start/end times explicitly, how to measure duration with `System.nanoTime()`, and how to handle clock skew across hosts. These principles also apply to metrics and logs, where event timestamps and observation times have distinct meanings.

## 1. Absolute Timestamps vs. Elapsed Time

These two questions sound similar yet require two different clocks:

- **Absolute timestamp:** when did the operation happen on a shared timeline, e.g. `2026-12-05T08:30:00Z`.
- **Elapsed time (duration):** how long did the operation last, e.g. `125 ms`.

Absolute timestamps are typically represented relative to the Unix epoch, i.e., time elapsed since `1970-01-01T00:00:00Z`. Duration is the difference between two clock readings or two timestamps.

```mermaid
flowchart LR
    A[Wall clock: Instant.now()] --> B[Start time]
    C[Wall clock: Instant.now()] --> D[End time]
    B --> E[Absolute timestamp]
    D --> E
    F[Monotonic clock: nanoTime] --> G[Read at start]
    H[Monotonic clock: nanoTime] --> I[Read at end]
    G --> J[Difference between two reads = duration]
    I --> J
```

Timestamps place an event on a timeline. Duration measures the length of the interval between two points. You cannot treat a monotonic clock reading as a UTC timestamp; nor should you rely on a wall clock for stable duration measurements when system clocks are adjusted.

## 2. Wall Clock in Java

A wall clock is the system clock representing the current time of day. Common Java APIs include:

| API | Value | Usage |
|---|---|---|
| `System.currentTimeMillis()` | Milliseconds since Unix epoch | Simple timestamps; resolution depends on OS |
| `Instant.now()` | Current UTC/epoch instant | Representing timestamps with up to nanosecond precision in API |
| `ZonedDateTime.now()` | Timestamp with time zone | Calendar display or timezone-aware logic |

Example:

```java
Instant receivedAt = Instant.now();
long receivedAtMillis = System.currentTimeMillis();

log.info("Request received at {} (epochMillis={})",
    receivedAt, receivedAtMillis);
```

`Instant` is the right choice for representing absolute timestamps in code. It is independent of local time zones; timezone formatting is a separate presentation step. `System.currentTimeMillis()` returns milliseconds, giving lower resolution than the nanoseconds OpenTelemetry can store.

Wall clocks can be adjusted by network time synchronization (NTP), administrative changes, VM configuration changes, or system events. Consequently, two calls to `Instant.now()` do not always yield a reliable difference for performance measurement. If the clock jumps backward, subtracting two wall-clock timestamps can even yield a negative duration.

## 3. Monotonic Clock and System.nanoTime()

`System.nanoTime()` provides a monotonic timer with an arbitrary origin. Its value does not represent a date or time, is not Unix epoch time, and cannot be converted to an `Instant` by treating it as nanoseconds since 1970.

To measure elapsed time, read the clock twice and subtract:

```java
long startedAt = System.nanoTime();
performOperation();
long elapsedNanos = System.nanoTime() - startedAt;
```

This subtraction is the right usage because both values come from the same clock in the same process. `System.nanoTime()` is suited for measuring latency, wait time, processing time, and timeouts. Actual resolution depends on the platform; the word "nano" in the method name does not guarantee physical accuracy to a single nanosecond.

Key rules:

- Only use the difference between two `nanoTime()` readings to compute elapsed time.
- Never write raw `nanoTime()` values into `start_time_unix_nano` or `end_time_unix_nano`.
- Never compare `nanoTime()` values across two processes or two machines.
- Never persist a `nanoTime()` value to use as a reference point after a process restarts.
- When measuring duration, subtract `end - start`; do not convert individual readings into absolute timestamps.

Example measuring an operation in a Spring service:

```java
long startedAt = System.nanoTime();
try {
    paymentGateway.authorize(request);
} finally {
    long elapsedNanos = System.nanoTime() - startedAt;
    log.debug("Payment authorization took {} ns", elapsedNanos);
}
```

If milliseconds are needed for display, convert after computing the difference:

```java
long startedAt = System.nanoTime();
performOperation();
long elapsedNanos = System.nanoTime() - startedAt;
long elapsedMillis = TimeUnit.NANOSECONDS.toMillis(elapsedNanos);
```

Keep nanoseconds or `Duration` during calculations if high precision is needed; round only when displaying or exporting in the chosen unit.

## 4. Span Timestamps in OpenTelemetry

Spans are exported with absolute timestamps in Unix epoch nanoseconds. Span data contains `start_time_unix_nano` and `end_time_unix_nano`; duration is derived from the difference between these two fields.

For most operations, let the SDK record times automatically:

```java
Span span = tracer.spanBuilder("payment.authorize")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    paymentGateway.authorize(request);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

`startSpan()` records the start time using the SDK clock; `end()` records the end time. This fits almost all synchronous spans in an application. There is no need to manually read `System.currentTimeMillis()` or `System.nanoTime()` just to populate timestamps when the SDK already manages the span lifecycle.

The OpenTelemetry SDK must export timestamps in epoch time, while internal elapsed-time measurement can rely on a monotonic clock. Applications should not depend on the SDK's internal clock implementation details; use `startSpan()` and `end()` APIs to let the SDK manage timing normally.

## 5. When Are Explicit Timestamps Needed?

`SpanBuilder.setStartTimestamp(long, TimeUnit)` and `Span.end(long, TimeUnit)` allow supplying explicit absolute timestamps. Only use them when the application has trustworthy timestamps for when the operation actually began or ended, such as processing a previously recorded event.

Example of a worker recording explicit timestamps for actual processing duration:

```java
Instant processingStartedAt = Instant.now();

Span span = tracer.spanBuilder("order.process_event")
    .setSpanKind(SpanKind.CONSUMER)
    .setStartTimestamp(toEpochNanos(processingStartedAt), TimeUnit.NANOSECONDS)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    process(message);
} finally {
    Instant processingFinishedAt = Instant.now();
    span.end(toEpochNanos(processingFinishedAt), TimeUnit.NANOSECONDS);
}
```

This example illustrates the API. In real code, determine accurately which timestamps represent the start and end of the span. Both `processingStartedAt` and `processingFinishedAt` are absolute timestamps from the wall clock; if the goal is measuring stable duration for metrics, use `System.nanoTime()`.

One way to convert an `Instant` to epoch nanoseconds:

```java
static long toEpochNanos(Instant instant) {
    return Math.addExact(
        Math.multiplyExact(instant.getEpochSecond(), 1_000_000_000L),
        instant.getNano());
}
```

`Math.multiplyExact` and `Math.addExact` detect numeric overflow if a timestamp falls outside the `long` nanosecond range. For modern timestamps, this conversion fits well within `long`.

### Do Not Pass nanoTime into Timestamp APIs

The following code is wrong:

```java
long start = System.nanoTime();
Span span = tracer.spanBuilder("order.process")
    .setStartTimestamp(start, TimeUnit.NANOSECONDS)
    .startSpan();
```

`start` is a measurement from the monotonic clock's arbitrary origin, not Unix epoch nanoseconds. When the backend interprets it as an absolute timestamp, the span appears at an invalid point in time. Use `Instant` or let the SDK record timestamps automatically.

### Do Not Set Start Timestamp from Message Creation Time If Measuring Processing Only

If a message was produced at 10:00 and the consumer starts processing it at 10:05, setting the consumer span's start timestamp to 10:00 makes the span appear five minutes long even though the worker actually spent only a few milliseconds processing. If the goal is measuring processing time, start the span when the worker starts processing. Message creation time can be recorded as an event timestamp or appropriate attribute, and the producer context can be linked via parent/link per the messaging model.

## 6. Measuring Duration for Metrics

Span duration helps analyze a specific execution. Aggregated metrics help track time distributions across many executions. For latency, histograms are usually suitable because distributions—such as p50, p95, or p99—can be analyzed depending on backend aggregation.

Example using OpenTelemetry `DoubleHistogram`:

```java
DoubleHistogram paymentDuration = meter
    .histogramBuilder("payment.authorization.duration")
    .setDescription("Time spent authorizing a payment")
    .setUnit("s")
    .build();

long startedAt = System.nanoTime();
try {
    paymentGateway.authorize(request);
} finally {
    long elapsedNanos = System.nanoTime() - startedAt;
    double elapsedSeconds = elapsedNanos / 1_000_000_000.0;
    paymentDuration.record(elapsedSeconds);
}
```

The snippet uses the monotonic clock to measure elapsed time, then converts to seconds to record into a histogram with unit `s`. If using Micrometer `Timer`, you can record a `Duration` directly or use `Timer.Sample` to time an execution block. In both cases, duration must be derived from two points on the same monotonic clock.

Do not use a `Gauge` to record per-request duration; a `Gauge` represents a current value at observation time. A `Counter` is also inappropriate for storing individual operation durations directly. A histogram/timer is better suited for aggregating latency distributions.

Do not add `trace_id` or `span_id` as metric attributes to link a measurement to a trace. Those values have extremely high cardinality. If the pipeline supports it, exemplars can link representative measurements to trace contexts without turning trace IDs into time-series labels.

## 7. Timestamps in Metrics and Logs

Metrics and logs also carry timing information, though their purposes differ slightly from spans.

### Metrics

A metric data point has a timestamp representing when the data point was recorded or when the collection interval ended. Cumulative data forms also have a start timestamp indicating when accumulation began. For histograms or counters, the backend uses timestamps and temporality to interpret data over time intervals.

The SDK and exporters manage metric timestamps per the instrument/reader model. Applications should focus on recording measurements at the right time, with the right unit and right instrument type. If supplying metric timestamps explicitly via low-level APIs, use epoch time as required by the API, never `System.nanoTime()`.

### Logs

The OpenTelemetry Logs Data Model distinguishes:

- `Timestamp`: when the event occurred according to the log-emitting source.
- `ObservedTimestamp`: when the system observed/ingested the log record.

The two times can differ. For instance, a message is created at 10:00, but a consumer receives and logs it at 10:05. `Timestamp` can reflect the event time if the source provides a trustworthy value; `ObservedTimestamp` reflects when the collector or pipeline observed the record. This distinction helps detect transport or processing delays.

With traditional logging frameworks, JSON timestamp fields are typically generated by appenders/encoders. If event time must remain distinct from observed time, configure the logging pipeline or map log records so one timestamp does not overwrite the other.

## 8. Clock Skew Between Services

In distributed systems, each machine has its own wall clock. NTP or time synchronization services keep machines close together, but cannot guarantee absolute identity. This discrepancy is called **clock skew**.

For example, Order Service records calling Payment Service at `10:00:00.120`, while Payment Service's clock runs 80 ms behind, so its server span starts at `10:00:00.040`. The backend might display the server span starting before the client span, even though logically the request was sent before it was received.

Clock skew can cause:

- Child spans having earlier start timestamps than parent spans.
- Two spans appearing to overlap or extend outside the parent's time range.
- Logs from multiple hosts appearing out of order when sorted solely by wall clock.
- Durations inferred from absolute timestamps across two machines failing to accurately reflect network or processing time.

Parent–child relationships are determined by trace/span context, never inferred solely from whichever timestamp is earlier. When a trace shows odd chronological ordering, inspect clock sync and source timestamps before concluding instrumentation relationships are broken.

### Minimizing Clock Skew

In server or Kubernetes environments, ensure:

- Nodes/VMs/container hosts synchronize clocks with NTP or an organization-managed time service.
- Sync health is monitored and alerts fire when drift exceeds operational thresholds.
- Applications never alter the system clock themselves.
- Monotonic clocks are used for intra-process duration measurements.
- Accurate one-way latency is never inferred by subtracting timestamps from two hosts without knowing clock drift.
- Trace context expresses causal relationships; timestamps place activities on a timeline.

Time synchronization improves log/trace ordering and correlation, yet never eliminates clock skew completely. Observability tools may apply skew-adjustment algorithms when rendering traces, but applications still need sensible timestamps and stable clock operations.

## 9. Measuring Duration in Asynchronous Scenarios

For tasks executed through thread pools, measure duration where the work actually runs. Never capture `nanoTime()` on the submitting thread and subtract it against `nanoTime()` in another process; monotonic readings are meaningless across processes. If the task runs within the same JVM, you can measure from when the task begins executing to when it finishes.

```java
executor.execute(() -> {
    long startedAt = System.nanoTime();
    try {
        generateInvoice(orderId);
    } finally {
        long elapsedNanos = System.nanoTime() - startedAt;
        invoiceDuration.record(elapsedNanos / 1_000_000_000.0);
    }
});
```

If you also need to measure queue wait time, record an absolute timestamp at enqueue and when the worker picks up the task, or use a duration measurement mechanism managed within the same process/clock. When enqueue and execution occur on separate machines, do not treat wall-clock differences as exact measurements without accounting for clock skew. You can record enqueue event time and observed/processing time separately to analyze approximate delay.

For message brokers, distinguish at least three intervals:

1. **Creation-to-receipt time:** depends on producer and consumer wall clocks and is affected by clock skew.
2. **Broker dwell time:** can be derived from broker timestamps or message metadata if provided by the broker.
3. **Consumer processing time:** measured with a monotonic clock inside the worker.

Do not merge these three quantities into a single duration without confirming they measure the same interval from the same time source.

## 10. Accuracy, Resolution, and Units

Accuracy, resolution, and unit are three distinct concepts:

- **Accuracy:** how close a measurement is to real time or true value.
- **Resolution:** the smallest step a clock can represent or distinguish.
- **Unit:** how a value is expressed, such as `ns`, `µs`, `ms`, or `s`.

An API accepting nanoseconds does not imply hardware measures accurately to one nanosecond. `System.nanoTime()` uses nanosecond units, yet actual resolution depends on the OS and hardware. Likewise, `Instant` has a nano field while the underlying clock source may update only at microsecond or millisecond granularity.

When exporting duration metrics, pick a consistent unit and declare it accurately. In OpenTelemetry, SI units like `s` are generally convenient for durations. Avoid repeated conversions that lose precision, or recording milliseconds while declaring the unit as seconds.

## 11. Common Timing Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `currentTimeMillis()` to measure latency | Clock may jump; resolution is limited | Use `System.nanoTime()` differences |
| Passing `nanoTime()` into span timestamps | Backend treats reading as epoch and renders wrong dates | Use default SDK timestamps or epoch time from `Instant` |
| Comparing `nanoTime()` across two machines | Result is meaningless because each JVM has its own origin | Subtract only within the same process/clock |
| Using publish time as consumer processing span start | Span includes queue wait time even when targeting processing time | Start span when consumer begins processing; record event time separately |
| Using `Instant` for durations sensitive to clock adjustments | Duration can spike or turn negative | Use monotonic clock for elapsed time |
| Assuming host timestamps are perfectly synchronized | Misinterpreting span/log order | Sync NTP and account for clock skew |
| Confusing `ms` with `s` or `ns` units | Latency off by orders of magnitude | Declare units clearly and verify dashboards |
| Recording per-request duration as a Gauge | Loses distribution and aggregation meaning | Use a Histogram or Timer |

## 12. Process for Inspecting Timing in Traces

When a trace shows abnormal durations or confusing span ordering, check in order:

1. Verify whether spans use default `startSpan()`/`end()` or explicit timestamps.
2. If using explicit timestamps, confirm values are Unix epoch nanoseconds and not `System.nanoTime()`.
3. Check whether start/end truly bracket the measured operation or inadvertently include queue wait time.
4. Confirm metric durations are measured with a monotonic clock and declared units are accurate.
5. Compare host times and check NTP/chrony or platform time-sync services.
6. For logs, distinguish event timestamp from observed timestamp.
7. For messages or background jobs, separate creation time, receipt time, and processing duration into distinct quantities.
8. Inspect parent/span context to verify causality; do not rely solely on timestamp order as proof.

A simple verification test can create a span for an operation with a controlled wait while also recording a histogram duration via `System.nanoTime()`. Compare span duration and histogram values within the same process. Then send requests across two services and verify timestamps fall reasonably within the environment's clock skew bounds. The goal is confirming spans measure the right scope and metrics reflect true elapsed time.

## 13. Design Principles

Use wall clocks or `Instant` to record absolute timestamps, and monotonic clocks like `System.nanoTime()` to measure elapsed time. For normal spans, let the OpenTelemetry SDK manage start/end timestamps. Supply explicit timestamps only when you have reliable epoch times for the operation; never pass `nanoTime()` values into timestamp APIs. For latency metrics, measure duration with a monotonic clock and record into histograms/timers with consistent units.

In multi-service systems, clock synchronization improves timestamp comparability, while trace context remains the authoritative record of causality. Separating event time, processing time, and observed time lets Java/Spring Boot applications measure duration accurately, explain latency, and diagnose traces without confusing wall-clock time with elapsed time measurements.
