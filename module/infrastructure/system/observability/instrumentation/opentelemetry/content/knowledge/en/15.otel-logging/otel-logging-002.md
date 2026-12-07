# Timestamp and Observed Timestamp

A log record can be created at one moment and only seen by the observability system later. This often happens when an application writes logs through an asynchronous queue, an agent batches logs, the Collector reads an old log file, or a pipeline is congested. OpenTelemetry distinguishes two timestamps so both the time the event occurred and the time the collection system observed it are preserved: **Timestamp** and **ObservedTimestamp**.

`Timestamp` describes when the log event actually occurred according to the emitting source. `ObservedTimestamp` describes when the collection system observed the log record. The two values may be close, but they do not have to be identical. Keeping both accurate helps investigate delayed logs, order events, and measure pipeline latency without distorting business event time.

## 1. Two Timestamps Have Different Meanings

| Field | Meaning | Example |
|---|---|---|
| `Timestamp` | Time when the event was recorded as having occurred | Application finished processing payment at 10:00:00.120 |
| `ObservedTimestamp` | Time when the collection component saw the log record | Collector read the log line at 10:00:03.450 |

For example, an application emits a log when payment completes at 10:00:00.120. Logback puts the record into an asynchronous appender; the queue slows down and the Collector only reads the record more than three seconds later. In that case:

- `Timestamp` remains 10:00:00.120, because that is when the payment event occurred.
- `ObservedTimestamp` is 10:00:03.450, because that is when the pipeline observed the record.

If `Timestamp` is replaced with the time the Collector read the file, dashboards will show the payment event occurring later than it actually did. If only `Timestamp` is kept, information about waiting time during collection may be lost. The two fields complement each other.

```mermaid
sequenceDiagram
    participant A as Spring Boot application
    participant Q as Async appender / queue
    participant C as Collector
    participant B as Log backend
    A->>A: Event occurs, Timestamp = t1
    A->>Q: Write log record
    Note over Q: Record waits in queue
    Q->>C: Record forwarded to Collector
    Note over C: ObservedTimestamp = t2
    C->>B: Export log with both timestamps
```

## 2. Timestamp Is Event Time

`Timestamp` answers the question: “When did the event described in the log occur?” This value usually comes from the application or from a parsed timestamp in the original log.

Examples:

- When was an order created?
- When did a transaction transition to the `FAILED` state?
- When did a request start or finish?
- When did a batch job record a checkpoint?

For application logs, event time is usually taken from the system clock where the event occurs. For legacy log files, event time can be extracted from the timestamp embedded in each log line. For delayed messages, event time can be when the producer created the event, while the consumer processes it later.

Do not automatically replace the source timestamp with the time the log is flushed or exported. Flushing can occur after the event due to buffering, batching, or backpressure. If you need flush/ingest time to measure the pipeline, keep it in `ObservedTimestamp` or a suitable separate telemetry field.

## 3. ObservedTimestamp Is Observation Time

`ObservedTimestamp` answers the question: “When did the collection system see the log record?” The observation point depends on the log's path:

- For logs sent directly via the OpenTelemetry Logs SDK, observation time is usually recorded when the SDK receives/emits the log record.
- For log files tailed by the Collector, observation time is usually when the receiver reads the record from the file.
- For logs passing through an agent or queue, observation time can reflect when the corresponding collection component received the record.

Because pipelines have multiple tiers, clearly identify which component generates the observed timestamp in the actual deployment. Do not assume it is always the time the backend stores the data or the time a query sees the log.

Observed time is especially useful when investigating:

- Logs delayed due to queues or asynchronous appenders.
- Log files re-read after a Collector restart.
- Data replayed or backfilled from storage.
- Congested pipelines, retries, or overly large batches.
- Events from multiple hosts arriving at the backend out of event-time order.

## 4. Which Timestamp Is Used When Timestamp Is Missing?

In the OpenTelemetry log data model, both fields may be absent if not provided by the source. When `Timestamp` is absent, `ObservedTimestamp` is the recommended fallback for displaying and ordering logs. Therefore, collection systems should provide an observed timestamp when the time of receiving the record can be determined.

Practical rules:

1. If the source knows the event time, keep it in `Timestamp`.
2. Record `ObservedTimestamp` at the collection point where observation time can be clearly determined.
3. If event time is unknown, do not fabricate a historical timestamp; use observed time as the display reference.
4. Do not write the same value into both fields just to fill space if the two timestamps actually differ.
5. When converting from legacy log formats, parse the source timestamp if the timezone and format are clear; if parsing fails, keep the log content and use observation time according to the receiver's capability.

Some backends may display only one primary timestamp. Typically, event timestamp takes precedence if present; otherwise, observed timestamp is used as a fallback. Exact display behavior still depends on the backend and ingest configuration.

## 5. Time Format and Precision

In the OpenTelemetry Log Data Model, both timestamp fields are represented in Unix epoch nanoseconds: the number of nanoseconds since `1970-01-01T00:00:00Z`. This is a numeric representation, not a time string with a timezone.

In Java, `java.time.Instant` is the appropriate type to represent an absolute point in time:

```java
Instant eventTime = Instant.now();
long epochSeconds = eventTime.getEpochSecond();
int nanoAdjustment = eventTime.getNano();
```

`Instant` stores seconds and a nanosecond adjustment, avoiding timezone ambiguity. If converting to a string for reading or debugging, use ISO-8601 with a `Z` suffix or an explicit offset. Example:

```text
2026-12-05T08:15:30.123456789Z
```

Do not confuse epoch milliseconds with epoch nanoseconds. A millisecond value interpreted as nanoseconds pushes the time back near 1970; conversely, multiplying nanoseconds by another million can cause overflow. Use SDK conversion APIs with explicit units and check the units at the OTLP boundary.

Nanosecond representation precision does not mean the OS or hardware clock is truly accurate to the nanosecond. Clock resolution and synchronization error can be much larger.

## 6. Setting Event Timestamp in the Java Logs API

When application code creates a log record directly via the OpenTelemetry Logs API, a known event timestamp can be set using the API of the version in use. Illustrative example with `Instant`:

```java
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.logs.Severity;
import io.opentelemetry.api.common.AttributeKey;

import java.time.Instant;
import java.util.concurrent.TimeUnit;

public void recordPaymentCompleted(
        Logger logger,
        Instant paymentCompletedAt,
        String paymentId) {

    logger.logRecordBuilder()
            .setTimestamp(paymentCompletedAt.toEpochMilli(), TimeUnit.MILLISECONDS)
            .setSeverity(Severity.INFO)
            .setBody("Payment completed")
            .setAttribute(
                    AttributeKey.stringKey("payment.id"), paymentId)
            .emit();
}
```

The example uses `setTimestamp` to provide the event time. Overload names and the ability to set observed timestamp directly may depend on the Logs API version; in many pipelines, the SDK or receiver is responsible for recording observation time. Check the API of the dependency you are using instead of setting timestamps by mutating the OTLP payload after emission.

In applications using SLF4J/Logback/Log4j, an OpenTelemetry log bridge or appender can convert framework logs into OpenTelemetry LogRecords. In that case, the timestamp is usually taken from the logging event's timestamp. If using an asynchronous appender, verify whether the timestamp is captured when the logging event is created or when the appender processes the record; proper design must preserve the original event time.

## 7. Log Files, Agents, and the Collector

A common scenario is a Spring Boot application writing JSON logs to a file and the Collector using the `filelog` receiver to read them. Each line can contain a timestamp generated by the application:

```json
{
  "timestamp": "2026-12-05T08:15:30.123Z",
  "level": "INFO",
  "message": "Payment completed",
  "payment_id": "p-123"
}
```

The receiver/parser can convert the `timestamp` field into the log record's `Timestamp`. The time the Collector reads the log line is used as `ObservedTimestamp` depending on the receiver's capabilities and configuration. If the Collector restarts and reads old lines, the two timestamps may be minutes or hours apart.

When configuring parsing:

- Explicitly declare which field is the event timestamp.
- Declare the timezone if the source string has no offset; avoid assuming all logs are UTC.
- Preserve the source timestamp when parsing succeeds.
- Check behavior when the timestamp is missing or malformed.
- Do not parse a business field like `created_at` as the log timestamp if it is not the time of the event being logged.

Not every receiver or parser automatically maps the time field properly. Verify pipeline configuration with a test record whose event time is earlier than the current time.

## 8. Delayed Logs and Event Ordering

The order in which logs arrive at the backend is not necessarily the order in which events occurred. Common causes include:

- An async appender buffers logs in a queue before writing or sending.
- A thread pool processes callbacks in varying orders.
- The Collector batches and retries when the exporter/backend is slow.
- The `filelog` receiver re-reads old content after a restart.
- A message broker delivers messages late or consumers process in parallel.
- Clocks between machines are out of sync.

Therefore, when building a timeline, event time is usually the primary reference for understanding business sequence. Observed time helps identify which records arrived late. If you sort only by observed time, a replayed old log may appear as the newest event even though the business event happened earlier.

For multiple events with the same timestamp or low clock resolution, timestamps are not enough to infer absolute causal order. Use trace/span context, sequence numbers, or appropriate business metadata to determine relationships when needed. Do not rely on log line order in the backend as the sole proof of execution order.

## 9. Clock Skew and Measuring Collection Delay

You can compute the approximate difference between observed time and event time:

\[
\text{observation delay} = \text{ObservedTimestamp} - \text{Timestamp}
\]

For example, if event time is 10:00:00.120 and observed time is 10:00:03.450, the difference is about 3.33 seconds. This may be the time the record sat in an appender/queue or pipeline before being observed.

However, subtraction is only meaningful when the clocks generating the two timestamps are sufficiently synchronized. If the application runs on a machine whose clock is 2 seconds ahead of the Collector, the result can be negative even though the log did not actually arrive before it happened. If the Collector and application use NTP/PTP with significant drift, inspect clock offset before concluding the pipeline has an issue.

Notes:

- Synchronize clocks across nodes using NTP or PTP according to system operational standards.
- Measure duration within the same process using a monotonic clock such as `System.nanoTime()`, not by taking the difference of two wall-clock timestamps as an exact duration measurement.
- Do not use `ObservedTimestamp - Timestamp` as business latency if the two timestamps belong to different clocks or observation points.
- Monitor ingest delay distribution by source and by Collector to detect queues/backpressure.

## 10. Log Timestamps and Trace Timestamps

A log record can carry a trace ID and span ID to correlate with a trace. However, a log's timestamp and a span's start/end times are different pieces of information:

- A span has a start time and operation duration.
- Log `Timestamp` records the time of a specific event within the operation.
- Log `ObservedTimestamp` records when the pipeline observed the log.

For example, span `payment.authorize` lasts 500 ms. Inside the span, there is a log `authorization.requested` at the start and a log `authorization.approved` near the end. If the second log is held in an appender queue for one second, `Timestamp` still falls within the span interval, whereas `ObservedTimestamp` may fall after the span has ended.

Do not overwrite log timestamps with span start time or span end time. Keep each event's own timestamp and use trace context to link the record to the corresponding span.

## 11. Timestamps in the Collector and Backend

A pipeline can include receivers, processors, and exporters. A processor can parse timestamps from body/attributes, normalize, or modify timestamps according to configuration. Every modification should have a clear purpose:

- Parse the timestamp from the original log when it is a reliable event time.
- Normalize timezone and format to an absolute point in time.
- Keep observed timestamp to analyze collection time.
- Avoid processors accidentally replacing event timestamp with batch processing time.
- Avoid writing timestamps into a string attribute and letting the backend mistake it for the primary timestamp.

The backend may display `Timestamp` if present, or use `ObservedTimestamp` when event timestamp does not exist. Some backends also store a separate ingestion timestamp. Do not assume the backend's ingestion timestamp is `ObservedTimestamp` in OpenTelemetry; check the specific mapping.

## 12. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Using Collector read time as event time | Historical events appear as if they just happened | Parse and preserve the original timestamp in `Timestamp` |
| Dropping `ObservedTimestamp` | Hard to detect delayed logs or congested pipelines | Record observation time at the collection point |
| Assigning the same value to both fields despite queue delay | Loses information about collection latency | Keep event time and observation time independent |
| Confusing milliseconds with nanoseconds | Logs appear at the wrong time, often near epoch or far future | Use unit-explicit APIs and inspect the payload |
| Parsing timestamps without timezone using Collector host timezone | Same log can be interpreted differently across environments | Define source timezone or require an explicit offset |
| Ordering logs solely by observed time | Replays and batching scramble event order | Prefer event time; use trace/sequence to establish relationships |
| Clock skew between application and Collector | Negative or inaccurate observation delay | Sync clocks and evaluate drift before computing delay |
| Processor overwrites event timestamp | Loss of original business timestamp | Review transforms and inspect records before/after processors |
| Assuming backend ingest time is ObservedTimestamp | Misinterpreting pipeline measurement point | Check receiver, Collector, and backend mapping |

## 13. Testing Timestamp and ObservedTimestamp

A useful test should create a log record whose event time differs from collection time:

1. Create a record with a fixed `Timestamp` in the past, e.g., 5 seconds before now.
2. Send the record through the Logs SDK or a test receiver.
3. Verify `ObservedTimestamp` is assigned at the observation point per the pipeline.
4. Check that both fields are preserved through processors and the OTLP exporter.
5. Verify the backend displays by event time when present, while still allowing observation time queries if needed.
6. Repeat with missing, malformed, and non-UTC timezone offset timestamps.
7. Test out-of-order logs and old file replay scenarios.

Do not just check the formatted time string in the UI. If possible, inspect the OTLP LogRecord before and after the Collector to see exactly which processor modifies timestamp fields.

## Implementation Checklist

- [ ] `Timestamp` represents when the event actually occurred.
- [ ] `ObservedTimestamp` represents when the collection component saw the record.
- [ ] Source timestamps are preserved when parsing log files or bridging logging frameworks.
- [ ] When event time is missing, observed time is used as the display fallback per the data model.
- [ ] Unix epoch nanoseconds are used with the right units at the OTLP boundary.
- [ ] `Instant` or ISO-8601 format with explicit timezone is used in Java/log sources.
- [ ] Observed time is not confused with backend ingestion time if the pipeline defines them differently.
- [ ] Timezones and clock synchronization across nodes are controlled.
- [ ] Causal order is not inferred solely from timestamps or ingest order.
- [ ] Processors are verified not to overwrite event timestamps unintentionally.
- [ ] Delayed logs, replays, missing timestamps, and malformed timestamps are tested.

`Timestamp` preserves the business time of an event; `ObservedTimestamp` shows when the collection pipeline saw the record. When both are stored accurately, Java/Spring Boot applications can display timelines by event time while simultaneously measuring observation delay. This is especially important with asynchronous logging, Collector file tailing, batching/replay, and distributed systems with multiple clocks.
