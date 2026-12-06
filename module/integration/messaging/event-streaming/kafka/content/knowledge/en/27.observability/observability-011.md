# Designing Structured Logs and Event Correlation IDs

In the **KAFKA** module, learners build event streaming systems with Apache Kafka, understanding topics, partitions, offsets, producers, consumer groups, replication, and KRaft; implementing Java/Spring Kafka event flows with retries, ordering, and transactions; integrating Kafka Connect/Streams; and monitoring, tuning, and recovering clusters. This lesson guides designing structured logs and correlation identifiers to trace an event across producers, Kafka brokers, consumers, retries, dead-letter topics (DLT), and downstream systems.

In an event streaming system, producers and consumers typically run in different processes, hosts, or services. A log line containing only free-text messages like "publish success" or "processing failed" is insufficient to connect activities together. You need a unified log schema, stable event identifiers, and conventions for passing context in Kafka record headers. When designed well, operators can follow `eventId`, `correlationId`, `traceId`, and record coordinates to pinpoint where an event started, which services it traversed, and where it failed.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why free-text logs are hard to search and correlate in distributed systems.
- Design a JSON log schema with stable, versioned fields.
- Distinguish `eventId`, `correlationId`, `traceId`, `spanId`, `requestId`, and Kafka record keys.
- Choose where to generate correlation IDs and how to propagate them through event flows.
- Use Kafka headers to carry correlation IDs and trace context.
- Log producer activity alongside topic, partition, and offset from `RecordMetadata`.
- Log consumer activity alongside topic, partition, offset, group, and event ID.
- Use MDC in Java/Spring to attach context to logs automatically.
- Handle MDC correctly across listener threads, async callbacks, executors, and batch listeners.
- Correlate logs across retries, retry topics, and DLTs without losing original metadata.
- Protect logs from PII, secrets, header injection, and oversized payloads.
- Combine structured logs, metrics, and distributed tracing.
- Design queries, dashboards, alerts, and end-to-end correlation tests.

## 2. Why Do We Need Structured Logs?

Traditional text logs record information as a sentence:

~~~text
2026-11-20 10:15:31 INFO OrderService Published order ORD-1001
2026-11-20 10:15:32 INFO PaymentConsumer Received order ORD-1001
2026-11-20 10:15:33 ERROR InventoryConsumer Failed to reserve stock
~~~

Human readers can understand the text, yet log systems struggle to answer questions consistently:

- Do log lines from the same business flow share a common identifier?
- Which topic, partition, and offset was the record published to?
- Which consumer processed the record?
- Is this the first attempt or the third retry?
- Did the error happen before or after calling the database?
- Which original record produced this DLT entry?
- Can all activity for one event ID be filtered without searching free-text message bodies?

Structured logging emits logs as fields with stable types and names, typically in JSON:

~~~json
{
  "@timestamp": "2026-11-20T10:15:31.125Z",
  "severity": "INFO",
  "service.name": "orders-api",
  "service.version": "1.8.2",
  "event.name": "kafka.producer.send",
  "event.id": "evt-7f81a9",
  "correlation.id": "corr-order-1001",
  "trace.id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span.id": "00f067aa0ba902b7",
  "kafka.topic": "orders",
  "kafka.partition": 2,
  "kafka.offset": 18420,
  "outcome": "success"
}
~~~

Log platforms can filter by field, group by service, count errors by event type, or join logs sharing a correlation ID. Searching no longer depends on how a text sentence was phrased.

### 2.1. Structured Logging Does Not Mean Logging Everything

Structured logging standardizes how operational events are recorded. It does not mean every request or every Kafka record must dump its entire payload.

Log sufficient metadata for diagnosis:

- Operation type.
- Service and version.
- Event ID / correlation ID.
- Kafka topic, partition, and offset once known.
- Timestamp, outcome, and duration.
- Error type and sanitized error details.

Business payloads, personal identifiers, tokens, and credentials require separate policies. In many systems, logs include only classified or pseudonymized business identifiers.

## 3. Distinguishing Identifiers

Each ID serves a distinct purpose. Using one ID for everything loses semantics or complicates investigations.

| ID | Scope | Purpose | Example |
|---|---|---|---|
| `eventId` | One logical event | Uniquely identifies an event; stays stable across retries/replays | `evt-7f81a9` |
| `correlationId` | One business flow | Links multiple events/requests in a single business operation | `corr-order-1001` |
| `traceId` | One distributed trace | Links spans within a trace | `4bf92f...` |
| `spanId` | One operation in a trace | Identifies a specific processing step | `00f067aa0ba902b7` |
| `requestId` | One request to a service/API | Finds logs within that request's scope | `req-82a1` |
| Kafka key | Record routing | Chooses partition and supports per-key ordering | `order-1001` |
| topic/partition/offset | Record position in log | Locates an appended Kafka record | `orders/2/18420` |

### 3.1. `eventId`

`eventId` identifies a single specific event. If an event is retried or republished, preserve `eventId` so downstream systems recognize the same logical event.

Example:

~~~text
OrderCreated event:
  eventId = evt-7f81a9

Retry attempt 1:
  eventId = evt-7f81a9

Retry attempt 2:
  eventId = evt-7f81a9
~~~

`eventId` supports idempotency, deduplication, and duplicate investigation. Never use a Kafka offset as `eventId`, because an offset is scoped to a single partition of a single topic and changes when a record is republished.

### 3.2. `correlationId`

`correlationId` connects operations belonging to the same business workflow, even when the workflow spans multiple events or services.

For example, a checkout request may emit:

~~~text
CheckoutRequested
  -> OrderCreated
  -> PaymentRequested
  -> PaymentAuthorized
  -> InventoryReserved
  -> OrderConfirmed
~~~

Each event has its own `eventId` while sharing `correlationId` to query the entire checkout journey.

If an inbound request already carries a correlation ID from a trusted gateway, the service can reuse it after validation. Otherwise, the first service generates a new ID. Never blindly trust headers sent by public Internet clients: validate length, allowed characters, and format to prevent arbitrary values from polluting logs.

### 3.3. `traceId` and `spanId`

`traceId` belongs to distributed tracing, commonly following W3C Trace Context. Each operation is represented by a span with its own `spanId`.

- `traceId` links spans within the same trace.
- `spanId` identifies one span.
- Parent span or span link captures relationships between steps.
- Trace context can be propagated via Kafka headers.

A trace can finish while the business `correlationId` continues across retries minutes or hours later. Thus, `correlationId` and `traceId` should not be treated as identical.

For asynchronous retries or events processed after long delays, you can start a new trace/span and attach a span link back to the original context per your tracing policy. `correlationId` remains unchanged for business lookup.

### 3.4. Kafka Key Is Not Correlation ID

The Kafka key typically determines partition routing. Records sharing a key route to the same partition, preserving append order within that partition.

Do not default to using `correlationId` as the Kafka key. One `correlationId` might span many event types or create hot partitions if a single workflow emits high volume. Choose keys based on ordering requirements, load balance, and data semantics.

## 4. Designing a JSON Log Schema

A unified log schema lets different services emit compatible records.

Suggested schema example:

| Field | Type | Meaning |
|---|---|---|
| `@timestamp` | string UTC ISO-8601 | Timestamp when the log entry was emitted |
| `severity` | string | `DEBUG`, `INFO`, `WARN`, `ERROR` |
| `service.name` | string | Service name |
| `service.version` | string | Application version |
| `deployment.environment` | string | `local`, `dev`, `staging`, `production` |
| `logger` | string | Logger/class emitting the log |
| `thread.name` | string | Executing thread |
| `event.name` | string | Operational event name |
| `event.id` | string | Business event ID |
| `correlation.id` | string | Business flow correlation ID |
| `trace.id` | string | Distributed trace ID |
| `span.id` | string | Current span ID |
| `request.id` | string | Request ID if present |
| `kafka.topic` | string | Topic |
| `kafka.partition` | integer | Partition |
| `kafka.offset` | integer | Offset |
| `kafka.consumer.group` | string | Consumer group |
| `kafka.client.id` | string | Kafka client ID |
| `kafka.key_hash` | string | Key hash if correlation is needed without exposing raw key |
| `operation.duration_ms` | number | Processing duration |
| `outcome` | string | `success`, `failure`, `skipped`, `retried` |
| `error.type` | string | Exception class/type |
| `error.message` | string | Sanitized error message |
| `retry.attempt` | integer | Current attempt number |
| `code` | string | Error code or business outcome code |

Field names are application conventions; they can map to OpenTelemetry Logs or your log platform's schema. Pick one consistent naming convention rather than mixing `correlationId`, `correlation_id`, and `requestCorrelation` across services.

### 4.1. Versioning the Log Schema

When evolving the schema, include a version field or manage schemas via a central contract.

Example:

~~~json
{
  "log.schema.version": 1,
  "@timestamp": "2026-11-20T10:15:31.125Z",
  "severity": "INFO",
  "service.name": "orders-api",
  "event.name": "order.created",
  "event.id": "evt-7f81a9",
  "correlation.id": "corr-order-1001"
}
~~~

Never change the meaning of an existing field without a migration plan. For example, `correlation.id` must always hold the business correlation ID—never sometimes a trace ID and other times a request ID.

### 4.2. Required vs. Optional Fields

Not every log line has Kafka metadata. Logs before producer send do not have offsets yet; logs at an HTTP entry point may not have an `eventId` yet.

Fields can be grouped as:

- Baseline fields: timestamp, severity, `service.name`, `event.name`.
- Correlation fields: `event.id`, `correlation.id`, `trace.id`, `span.id`, `request.id`.
- Kafka fields: topic, partition, offset, group, `client.id`.
- Outcome fields: outcome, duration, error.
- Retry fields: `retry.attempt`, original topic/partition/offset.

Unknown fields should be omitted or set to `null` per schema policy; never substitute fake placeholder values such as offset `0`.

## 5. Generating and Propagating Correlation IDs

Two common ways to generate a correlation ID:

1. Generate at the API gateway or entry service when a business flow starts.
2. Generate at the first service if the inbound request lacks a trusted ID.

IDs can use random UUIDs or another opaque format. Never embed email addresses, phone numbers, access tokens, or personal data inside correlation IDs.

### 5.1. Propagation Rules

- Keep `correlationId` stable across events belonging to the same business flow.
- Generate a new `eventId` for each new logical event.
- Do not generate a new `correlationId` when retrying the same event.
- Propagate trace context via the dedicated tracing standard.
- Handle duplicate headers and define deterministic selection rules.
- Enforce header length and valid character limits.
- Never use `correlationId` for authentication or authorization.

### 5.2. Kafka Record Headers

Kafka records support headers as key/byte-value pairs. Applications can carry correlation IDs and trace context in headers without altering business payloads.

Example header convention:

| Header | Content |
|---|---|
| `x-correlation-id` | Business correlation ID |
| `x-event-id` | Event ID |
| `traceparent` | W3C trace context |
| `tracestate` | W3C vendor trace state if present |
| `x-request-id` | API request ID if needed |
| `x-schema-version` | Event contract version if used by the application |

Header names are system conventions. Before defining custom handling for `traceparent` or `tracestate`, inspect active instrumentation to avoid overwriting or duplicating headers.

### 5.3. Producer Attaching Headers

Java Kafka Producer example:

~~~java
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.header.Headers;

import java.nio.charset.StandardCharsets;

public class OrderEventPublisher {

    public ProducerRecord<String, String> createRecord(
            String topic,
            String key,
            String payload,
            String eventId,
            String correlationId) {

        ProducerRecord<String, String> record =
            new ProducerRecord<>(topic, key, payload);

        Headers headers = record.headers();

        headers.add(
            "x-event-id",
            eventId.getBytes(StandardCharsets.UTF_8)
        );

        headers.add(
            "x-correlation-id",
            correlationId.getBytes(StandardCharsets.UTF_8)
        );

        return record;
    }
}
~~~

When using OpenTelemetry instrumentation, let instrumentation inject `traceparent`/`tracestate` through its compatible mechanism. Never craft random `traceparent` values manually, since the format encodes W3C trace ID, parent span ID, and trace flags.

## 6. Reading Correlation IDs in Consumers

Consumers receive Kafka records along with headers. Handle missing, null, duplicate, or invalid header values gracefully.

Example header reader helper:

~~~java
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.common.header.Header;

import java.nio.charset.StandardCharsets;

public final class KafkaHeaderReader {

    private KafkaHeaderReader() {
    }

    public static String readLast(
            ConsumerRecord<?, ?> record,
            String name) {

        Header header = record.headers().lastHeader(name);

        if (header == null || header.value() == null) {
            return null;
        }

        return new String(
            header.value(),
            StandardCharsets.UTF_8
        );
    }
}
~~~

Kafka headers can contain multiple entries with the same key. The example above selects the last header. Your system must standardize its duplicate-header policy: reject the record, take first/last value, or log an error—never leave each consumer to pick ad hoc behavior.

### 6.1. Fallback When Headers Are Missing

If correlation ID is missing:

- Generate a new ID at the boundary if starting a new flow.
- If the consumer processes an existing event, use `eventId` as a local investigation key while explicitly flagging that the original correlation ID was missing.
- Increment a missing-header metric.
- Never substitute an empty string or shared fallback like `unknown`, which lumps unrelated records into a false single flow in queries.

If `eventId` is also missing, record a contract violation and apply your validation/retry/DLT policy.

## 7. Producer Logging: From `send()` to Broker Acknowledgment

Producers can log two milestones:

1. Initiating the record send.
2. Receiving send success or failure outcome.

Before broker acknowledgment, the producer does not know the final offset. Upon success, the callback receives `RecordMetadata` containing topic, partition, offset, and timestamp.

### 7.1. Producer Callback

Java Producer API example:

~~~java
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;

public class ProducerLoggingExample {

    public void send(
            KafkaProducer<String, String> producer,
            ProducerRecord<String, String> record,
            String eventId,
            String correlationId) {

        producer.send(record, (RecordMetadata metadata, Exception error) -> {
            if (error != null) {
                // Log eventId/correlationId with error type.
                // Do not log full payloads or secrets.
                logFailure(eventId, correlationId, error);
                return;
            }

            logSuccess(
                eventId,
                correlationId,
                metadata.topic(),
                metadata.partition(),
                metadata.offset(),
                metadata.timestamp()
            );
        });
    }

    private void logFailure(
            String eventId,
            String correlationId,
            Exception error) {
        // Replace with the application's structured logger.
    }

    private void logSuccess(
            String eventId,
            String correlationId,
            String topic,
            int partition,
            long offset,
            long timestamp) {
        // Replace with the application's structured logger.
    }
}
~~~

This snippet illustrates where to log; implement `logSuccess`/`logFailure` with your project's JSON logger.

### 7.2. Avoid Ambiguous Duplicate Event Names

A producer may log "send started", its callback log "send completed", and the framework log retries. Use distinct `event.name` values:

- `kafka.producer.send.started`
- `kafka.producer.send.acknowledged`
- `kafka.producer.send.failed`

Avoid reusing a generic "sent" message for both initiating a send and receiving broker acknowledgment.

### 7.3. Measuring Send Duration

Measure duration from the `send()` call until callback completion. If the producer retries internally, this duration includes multiple attempts. Document clearly that this is application-observed send duration, not isolated broker processing time.

## 8. Consumer Logging: Receive, Process, and Complete

Consumers must log record location and business outcome. A "received" log does not mean processing finished or offsets committed.

Distinguish these milestones:

- Record polled.
- Processing started.
- Business operation completed.
- Offset committed or transaction finished.
- Record retried, recovered, or sent to DLT.

### 8.1. `ConsumerRecord` Metadata

Record metadata includes:

- topic.
- partition.
- offset.
- timestamp.
- key.
- headers.

Consumer group and `client.id` are consumer/application properties, not fields on `ConsumerRecord`. Inject them into logs from configuration context or instrumentation.

### 8.2. Spring Kafka Listener

Example listener receiving `ConsumerRecord`:

~~~java
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {

    @KafkaListener(
        topics = "orders",
        groupId = "order-projection"
    )
    public void consume(ConsumerRecord<String, String> record) {
        String eventId =
            KafkaHeaderReader.readLast(record, "x-event-id");

        String correlationId =
            KafkaHeaderReader.readLast(record, "x-correlation-id");

        logReceived(
            eventId,
            correlationId,
            record.topic(),
            record.partition(),
            record.offset()
        );

        processOrder(record.value());

        logProcessed(
            eventId,
            correlationId,
            record.topic(),
            record.partition(),
            record.offset()
        );
    }

    private void processOrder(String payload) {
        // Validate and run business logic.
    }

    private void logReceived(
            String eventId,
            String correlationId,
            String topic,
            int partition,
            long offset) {
        // Emit JSON log with metadata.
    }

    private void logProcessed(
            String eventId,
            String correlationId,
            String topic,
            int partition,
            long offset) {
        // Emit JSON log after business processing succeeds.
    }
}
~~~

If `processOrder` throws an exception, the processed log is skipped. Spring Kafka's error handler can retry or route the record to a DLT; retry/recovery logs must retain `eventId`, `correlationId`, and original record coordinates.

### 8.3. Received Is Not Committed

A consumer can poll and process a record without having committed the offset yet. If the process crashes before commit, the record can be re-read. Therefore:

- `received`: consumer received the record.
- `processed`: business handler completed per application logic.
- `committed`: offset committed per consumer semantics.

Never use one generic "success" log for all three milestones. To verify exactly-once or transactional guarantees, correlate logs with transaction/commit behavior and downstream state.

## 9. Using MDC to Attach Context Automatically

SLF4J/Logback's MDC (Mapped Diagnostic Context) stores per-thread fields so loggers include them automatically on every log event.

Example:

~~~java
import org.slf4j.MDC;

public void processWithMdc(
        String eventId,
        String correlationId,
        Runnable action) {

    String previousEventId = MDC.get("event.id");
    String previousCorrelationId = MDC.get("correlation.id");

    try {
        MDC.remove("event.id");
        MDC.remove("correlation.id");

        if (eventId != null) {
            MDC.put("event.id", eventId);
        }

        if (correlationId != null) {
            MDC.put("correlation.id", correlationId);
        }

        action.run();

    } finally {
        if (previousEventId == null) {
            MDC.remove("event.id");
        } else {
            MDC.put("event.id", previousEventId);
        }

        if (previousCorrelationId == null) {
            MDC.remove("correlation.id");
        } else {
            MDC.put("correlation.id", previousCorrelationId);
        }
    }
}
~~~

Use `finally` to clean up context. Kafka listener threads are reused across many records; failing to clear MDC causes subsequent records to inherit IDs from earlier ones.

### 9.1. MDC Is Thread-Local

MDC does not propagate automatically across threads in arbitrary executors or callbacks. When processing asynchronously:

1. Capture MDC context before submitting the task.
2. Restore that context on the worker thread.
3. Restore the worker thread's prior context when done.
4. Clean up or restore in `finally`.

Never treat MDC as global state. With reactive pipelines or virtual threads, verify the context propagation mechanism supported by your framework and version.

### 9.2. Filters/Interceptors for Spring Kafka

You can populate MDC in a shared boundary layer such as a `RecordInterceptor` or listener wrapper to avoid boilerplate in every listener. When adopting this pattern, verify:

- Single-record and batch listeners.
- Exceptions thrown before or after listener invocation.
- Retry and DLT listeners.
- Async listeners or handoffs to executors.
- Context cleanup when listeners throw exceptions.

Do not hold a single MDC across all records in a batch if each record has a distinct `eventId`/`correlationId`. Batch logging can log a batch ID and count, then log individual failed records per policy.

## 10. Configuring JSON Logging in Java/Spring

A common approach uses a Logback encoder to emit JSON logs. Dependency names and detailed settings depend on Spring Boot/Logback/encoder versions; choose versions compatible with your project's dependency tree.

Example Logback configuration:

~~~xml
<configuration>
    <appender name="JSON_CONSOLE"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder class="net.logstash.logback.encoder.LogstashEncoder">
            <includeMdcKeyName>event.id</includeMdcKeyName>
            <includeMdcKeyName>correlation.id</includeMdcKeyName>
            <includeMdcKeyName>trace.id</includeMdcKeyName>
            <includeMdcKeyName>span.id</includeMdcKeyName>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="JSON_CONSOLE"/>
    </root>
</configuration>
~~~

This illustrates forwarding MDC keys into JSON. If using an OpenTelemetry Logback appender or Spring Boot's built-in structured logging, pick one primary pipeline and avoid emitting duplicate log lines.

### 10.1. Example Dependency

In Gradle, add an encoder compatible with your Logback version:

~~~groovy
dependencies {
    implementation("net.logstash.logback:logstash-logback-encoder:<compatible-version>")
}
~~~

Never leave placeholder versions in production builds. Pin a version verified against your Spring Boot and Logback versions.

### 10.2. Log Levels and Volume

- `ERROR`: failed operations requiring attention or investigation.
- `WARN`: anomalous data, retries, fallbacks, or recoverable conditions.
- `INFO`: key business/operational milestones—not every record under high throughput.
- `DEBUG`: diagnostic details in bounded environments or time windows.
- `TRACE`: enable only under tight control when strictly needed.

Do not emit an `INFO` log for every record on topics processing millions of messages per minute. Use metrics for counts/throughput, sampling for verbose logs, and per-event logging only where investigation demands it.

## 11. Propagating Trace Context Across Kafka

Correlation IDs serve business flow queries; trace context serves distributed tracing. With OpenTelemetry or a tracing framework, producers typically inject trace context into Kafka headers and consumers extract it to establish span relationships.

Under W3C Trace Context, common headers are:

- `traceparent`.
- `tracestate`.

Baggage can carry extra metadata, but bound field count, size, and permitted data. Never put PII or secrets into baggage.

### 11.1. Producer and Consumer Spans

Illustrative flow:

~~~mermaid
flowchart LR
    A[HTTP request span] --> B[Producer send span]
    B --> K[(Kafka topic)]
    K --> C[Consumer process span]
    C --> D[Database span]
    C --> E[Downstream publish span]
~~~

Instrumentation can generate producer/consumer spans automatically. If creating spans manually, follow the semantic conventions of your OpenTelemetry version to avoid duplicate spans or broken parent/link edges.

### 11.2. Fan-Out and Fan-In

One event can trigger multiple independent consumers. Each branch gets its own spans while sharing the correlation ID. When multiple branches converge, traces can use span links rather than forcing an artificial single-parent chain.

Correlation ID still allows querying the whole business flow even when branches run concurrently or traces are sampled out.

### 11.3. Trace Sampling and Log Correlation

A trace might not be exported due to sampling or exporter failures. Logs containing `traceId` remain searchable, though the backend is not guaranteed to hold every corresponding span.

Do not depend solely on the trace backend. Keep `eventId`/`correlationId` in structured logs and Kafka headers to maintain an independent correlation trail.

## 12. Retries, Retry Topics, and DLT

Retries produce multiple processing attempts for one event. If each retry generates a new `eventId` or `correlationId`, connecting attempts becomes difficult and downstream systems may mistake retries for new events.

Recommended conventions:

- Keep `eventId` identical for the same logical event.
- Keep `correlationId` identical for the same business flow.
- Record `retry.attempt` separately.
- Record original topic, partition, and offset.
- Record the current retry topic or DLT name.
- Record `error.type` and sanitized exception class.
- Trace context may continue or start a linked new trace per retry policy.

### 12.1. Retry Log

JSON example:

~~~json
{
  "@timestamp": "2026-11-20T10:18:00.100Z",
  "severity": "WARN",
  "service.name": "inventory-consumer",
  "event.name": "kafka.consumer.retry",
  "event.id": "evt-7f81a9",
  "correlation.id": "corr-order-1001",
  "kafka.topic": "orders",
  "kafka.partition": 2,
  "kafka.offset": 18420,
  "retry.attempt": 2,
  "outcome": "retry_scheduled",
  "error.type": "InventoryUnavailableException"
}
~~~

Avoid logging full stack traces at `ERROR` on every retry in continuous retry loops, which can flood log storage. Log `WARN` with sampling/rate limits and `ERROR` when retries are exhausted or routed to DLT.

### 12.2. DLT Must Preserve Original Metadata

When a record is published to a DLT, the new topic/partition/offset points to the DLT entry. To find the original record, preserve source metadata in headers or the envelope.

Fields to include:

- `original.topic`.
- `original.partition`.
- `original.offset`.
- `original.timestamp`.
- `event.id`.
- `correlation.id`.
- `retry.attempt`.
- `error.type`.
- Redacted `error.message`.
- `failed.at` or DLT insertion timestamp.

Frameworks may add exception/original-record headers automatically. Check `DeadLetterPublishingRecoverer` or your DLT handler settings to avoid duplicating headers or accidentally leaking secrets into the DLT.

### 12.3. DLT Logs and Replay Operations

When an operator replays a DLT record:

- Preserve `eventId` for idempotency.
- Preserve `correlationId` to maintain business flow linkage.
- Record `replay.request.id` and actor.
- Record source DLT topic/partition/offset.
- Record target topic and publish outcome.
- Never alter event payloads silently.
- If payload modification is required, record transformation/version details and emit an audit event.

Replay is an operational action with side effects, so give it dedicated audit logs rather than logging it like ordinary consumption.

## 13. End-to-End Correlation

An event journey can be traced across multiple ID and metadata layers.

~~~mermaid
sequenceDiagram
    participant API as Orders API
    participant K as Kafka
    participant P as Payment Consumer
    participant I as Inventory Consumer
    participant D as DLT

    API->>API: Create eventId and correlationId
    API->>K: Publish OrderCreated + headers
    K-->>API: topic/partition/offset ACK
    K->>P: Deliver record
    P->>P: Log received and process
    P->>K: Publish PaymentRequested
    K->>I: Deliver record
    I->>I: Process, retry on failure
    I->>D: Publish after retries exhausted
    Note over API,D: eventId and correlationId connect the business flow
~~~

Example investigation steps:

1. Search `correlation.id = "corr-order-1001"`.
2. Inspect `event.id` values chronologically.
3. Filter by `service.name` to identify the failing service.
4. Use `trace.id` to open the distributed trace if available.
5. Use `kafka.topic` + `partition` + `offset` to locate the record.
6. Inspect `retry.attempt` and DLT metadata if the event failed.
7. Cross-reference request ID or business order ID where permitted.

Do not sort all logs globally by Kafka offset, because offsets are only comparable within a single partition. Across multiple partitions/services, use timestamps, trace/span edges, and business event sequences.

## 14. Protecting Logs and Correlation Metadata

Logs and Kafka headers can carry input from external clients or producers. Never treat headers as trusted input.

### 14.1. Avoid Logging Sensitive Data

Never log:

- Passwords or SASL JAAS configs.
- OAuth access/refresh tokens.
- Private keys or certificate secrets.
- Authorization headers or cookies.
- Full PII payloads without explicit justification and safeguards.
- Payment details or identifiers beyond operational necessity.

If customer ID matching is needed, consider HMAC or protected tokenization rather than plain hashes vulnerable to dictionary reversal.

### 14.2. Preventing Log Injection

Headers can contain newlines, tabs, or huge strings. Before logging:

- Enforce length limits.
- Validate encoding.
- Strip or escape control characters.
- Use a proper JSON encoder instead of manual string concatenation.
- Never allow headers to overwrite system fields such as `service.name` or `severity`.
- Handle duplicate headers per policy.

Never use unvalidated correlation IDs as logger names, metric labels, or filenames.

### 14.3. Limiting Cardinality

`eventId`, `correlationId`, and `traceId` have very high cardinality. They work well in log/trace search, yet are unsuitable as metric labels where unbounded series drive up backend costs.

Metrics should use bounded labels such as `service`, `topic`, `outcome`, and normalized `error.type`. Keep individual IDs in logs or traces.

### 14.4. Access Control and Retention

Logs can still reveal sensitive context even without full payloads. Enforce:

- RBAC on log search and export.
- Retention aligned with purpose and data policies.
- Encryption in transit and at rest.
- Auditing on searches/exports involving sensitive data.
- Application-side redaction prior to emission.
- Access controls on DLT and retry topics.

## 15. Logging in Kafka Streams

Kafka Streams processes records through topologies that can re-key, aggregate, join, and write internal topics. Preserve event/correlation context across transformations wherever meaningful.

Recommendations:

- Log at input boundaries when receiving events.
- Log at output boundaries when publishing results.
- Carry `eventId`/`correlationId` in payloads or headers per contract.
- Propagate trace context per instrumentation or processor policy.
- Avoid logging every stateless `map`/`filter` step at `INFO`.
- For aggregations, log keys/aggregate windows and results using sampling.
- On record errors, log topic/partition/offset and exception class.
- For repartitions, use topology descriptions and metrics rather than logging every internal record.

An aggregate can summarize many input events. If per-event lineage is required, build dedicated event lineage or audit records; source `eventId` values cannot all be inferred from the final aggregate alone.

## 16. Logging in Kafka Connect

Kafka Connect workers and connectors emit their own logs. When tracing a record through source/sink connectors, correlate:

- Connector name.
- Task ID.
- Worker ID.
- Source system or sink destination.
- Kafka topic/partition/offset if available.
- Event ID/correlation ID in record/headers if preserved by the connector.
- Error class, retry state, and DLQ metadata if configured.

Not every connector/plugin preserves headers or metadata identically. Verify actual converters, SMTs, connector behavior, and DLQ configuration.

REST API calls managing connectors must audit actor, action, connector name, redacted before/after config, and request ID. Worker logs are only one piece of evidence; correlate them with the audit gateway or management plane.

## 17. Choosing Log Levels, Sampling, and Metrics

Structured logs do not replace metrics. Each signal answers different questions:

| Signal | Best Suited Questions |
|---|---|
| Log | Which specific event failed and what metadata was involved? |
| Metric | How are error rates, throughput, latency, and backlog trending? |
| Trace | Which services/spans did a request/event traverse and how long did each take? |
| Audit | Who performed administrative actions or accessed sensitive data? |

### 17.1. When to Log Every Record?

Logging every record works in labs or low-volume flows. At high throughput, CPU, network, storage, and indexing costs become prohibitive.

Balanced strategy:

- `INFO` for major business milestones.
- `WARN` for retries or anomalous data.
- `ERROR` for terminal processing failures.
- Time-bounded `DEBUG` for targeted investigation.
- Percentage sampling for verbose logs.
- Metrics for throughput, retry counts, and error rates.

If sampling logs, never treat sampled logs as proof that every record was processed. For audit compliance, build a dedicated recording mechanism with appropriate durability and retention.

### 17.2. Recommended Metrics

- `kafka_producer_send_total` by outcome.
- `kafka_producer_send_duration_ms` histogram.
- `kafka_consumer_process_total` by outcome.
- `kafka_consumer_process_duration_ms` histogram.
- `kafka_consumer_retry_total` by normalized error class.
- `kafka_consumer_dlt_total` by topic/error category.
- `kafka_correlation_header_missing_total`.
- `kafka_event_duplicate_total` if deduplicating.
- `kafka_event_processing_lag_ms`.
- `kafka_log_dropped_total` if the logging pipeline can drop events.

Do not put `eventId`/`correlationId` in labels. Use cardinality-bounded labels such as `topic`, `service`, `outcome`, and `error_category`.

## 18. Log Queries and Dashboards

An operational dashboard should include:

1. Producer send success/failure by service and topic.
2. Consumer process success/failure by group.
3. Retry and DLT counts by error type.
4. Processing duration p50/p95/p99.
5. Event-time lag or end-to-end age under a consistent definition.
6. Records missing `eventId`/`correlationId`.
7. Top services generating errors.
8. Log ingestion delay and dropped log events.
9. Trace links or correlation search links from log entries.

Pseudo-query examples in log query syntax:

~~~text
correlation.id = "corr-order-1001"
AND deployment.environment = "production"
~~~

Find failed events:

~~~text
event.name = "kafka.consumer.process"
AND outcome = "failure"
AND kafka.topic = "orders"
~~~

Find retries exceeding threshold:

~~~text
event.name = "kafka.consumer.retry"
AND retry.attempt >= 3
~~~

Actual syntax depends on Elasticsearch, OpenSearch, Loki, Splunk, or your chosen platform. Ensure field names and types stay consistent across all services.

## 19. Testing End-to-End Correlation

Do not test only the header-reader helper. Test the entire journey of an event.

### 19.1. Unit Tests

Verify:

- Valid header values.
- Missing headers.
- Null header values.
- Duplicate header keys.
- Invalid encoding.
- Oversized values.
- Control characters.
- MDC cleanup after both success and exceptions.

### 19.2. Integration Tests

A test suite can:

1. Create an event with known `eventId` and `correlationId`.
2. Publish via `KafkaTemplate`.
3. Consume the record and log metadata.
4. Emit a downstream event.
5. Intentionally inject an error to trigger retries.
6. Route the record to DLT.
7. Verify `eventId`/`correlationId` are preserved.
8. Verify original topic/partition/offset remain traceable.
9. Verify logs omit sensitive payloads/secrets.
10. Verify retry/DLT metrics increment accurately.

With Testcontainers or a test Kafka broker, assert real metadata from `RecordMetadata` and `ConsumerRecord`. Isolated unit tests cannot cover serialization, header propagation, and listener lifecycles end-to-end.

### 19.3. Testing Async Context

Write an executor test confirming MDC is neither lost nor leaked across tasks on reused threads. After each task, assert the thread retains no stale `eventId`/`correlationId`.

For reactive pipelines, test context propagation according to your library and instrumentation; traditional thread-local MDC does not automatically map to reactive context.

## 20. Troubleshooting

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Cannot link producer and consumer logs for an event | Headers not injected or consumer not reading them | Inspect `ProducerRecord` headers and `ConsumerRecord` |
| `correlationId` changes on retry | Retry code generates a new ID | Preserve original `correlationId` and `eventId` |
| `eventId` duplicated across new events | ID derived from `orderId` or key | Generate a unique `eventId` per logical event |
| Unrelated events grouped under one correlation | Defaulting to `unknown` or empty string | Generate ID at boundary and validate headers |
| Previous record's MDC appears on next record | Missing MDC cleanup in `finally` | Always restore/remove context |
| MDC lost in async callback | Thread-local not propagated across executor | Capture and restore context |
| Producer logs lack offset | Logged before acknowledgment callback | Log metadata after send completion |
| Consumer logs success yet record re-reads | Conflated processed with committed | Separate processing logs from offset commit logs |
| DLT record cannot trace back to original | Original topic/partition/offset omitted | Preserve original metadata in headers |
| JSON log parsing errors | Unescaped payload or encoding issues | Use a JSON encoder and validate schema |
| Log volume spikes | `INFO` on every record or noisy retry logs | Apply sampling, rate limits, and metrics |
| Traces disconnected across Kafka | Instrumentation not injecting/extracting context | Check trace headers and agent/framework config |
| Trace missing while correlation exists | Sampling or exporter dropped trace | Search via correlation/event ID and logs |
| Headers contain sensitive data | Producer placed tokens/PII in headers | Redact, allowlist, and fix event contracts |
| Slow queries | Unindexed fields or inconsistent schemas | Standardize field mappings and retention |

## 21. Production Checklist

Before enabling structured logging and correlation in production, verify:

1. Shared JSON log schema defined across services?
2. Schema version field and stable naming convention established?
3. Unique `eventId` per logical event?
4. Stable `correlationId` preserved across retries and downstream events?
5. `traceId`/`spanId` aligned with the tracing framework?
6. Kafka keys chosen for ordering/partitioning rather than defaulting to `correlationId`?
7. Header conventions documented?
8. Policies defined for missing, duplicate, null, and oversized headers?
9. Producer logs capture `RecordMetadata` after acknowledgment?
10. Consumer logs capture topic, partition, offset, and group?
11. Received, processed, and committed logged distinctly?
12. MDC cleaned up in `finally`?
13. Async callbacks/executors propagate context?
14. Retries/DLT preserve `eventId`, `correlationId`, and original location?
15. Logs redact PII, tokens, passwords, and private keys?
16. Log injection protections and field length limits enforced?
17. High-cardinality IDs kept out of metric labels?
18. Sampling/rate limiting configured for high-throughput logs?
19. Log pipeline enforces retention, RBAC, and encryption?
20. Integration tests cover producer, consumer, retry, and DLT end-to-end?

## 22. Hands-On Exercises

### Exercise 1: Designing a Log Schema

1. Pick an `OrderCreated` flow.
2. Define baseline, business, and Kafka metadata fields.
3. Produce JSON logs for producer send started and acknowledged.
4. Produce JSON logs for consumer received and processed.
5. Add a schema version field.
6. Explain why full payloads are omitted.

### Exercise 2: Propagating Correlation IDs via Kafka Headers

1. Generate `correlationId` at a REST entry point.
2. Generate a new `eventId` for `OrderCreated`.
3. Attach `x-correlation-id` and `x-event-id` to `ProducerRecord`.
4. Read headers in the consumer.
5. Publish `PaymentRequested` while keeping `correlationId`.
6. Verify the downstream event receives a new `eventId`.

### Exercise 3: Using MDC in Spring Kafka

1. Write a helper to set/remove MDC.
2. Invoke the helper inside a listener.
3. Configure a JSON encoder.
4. Trigger an exception inside the listener.
5. Verify MDC is cleaned up.
6. Process two consecutive records on the same listener thread and verify zero context leakage.

### Exercise 4: Correlating Retries and DLT

1. Configure retries on a consumer.
2. Send a failing event with `eventId`/`correlationId`.
3. Log `retry.attempt`.
4. Let the event exhaust retries and route to DLT.
5. Inspect original topic/partition/offset.
6. Replay the event while preserving `eventId`/`correlationId`.
7. Log actor and `replay.request.id`.

### Exercise 5: Linking Traces and Logs

1. Enable appropriate OpenTelemetry instrumentation.
2. Propagate trace context in Kafka headers.
3. Extract context in the consumer.
4. Emit logs containing `traceId`/`spanId`/`correlationId`.
5. Search logs by `correlationId`.
6. Open the trace by `traceId`.
7. Test sampling and explain why logs remain searchable when a trace is not exported.

### Exercise 6: Log Security Checks

1. Send a header with an oversized string and newline characters.
2. Send a payload with a mock token.
3. Inspect log output.
4. Add length limits, escaping, and redaction.
5. Verify metric labels exclude `eventId`/`correlationId`.
6. Verify access control and retention on the log backend.

## 23. Self-Check Questions

1. Why is structured logging easier to query than free-text logs?
2. How do `eventId` and `correlationId` differ?
3. What are `traceId` and `spanId` used for?
4. Why is a Kafka offset not an `eventId`?
5. What role does the Kafka key play, and why should `correlationId` not be used as the key by default?
6. When should a `correlationId` be generated?
7. Why should client-supplied correlation headers not be trusted unconditionally?
8. What metadata can Kafka record headers carry?
9. Why does the producer know the offset only after acknowledgment?
10. What metadata does `ConsumerRecord` provide for logging?
11. How do received, processed, and committed differ?
12. What is MDC and why must it be cleaned up in `finally`?
13. Why can MDC be lost inside async callbacks?
14. How should retries preserve `eventId` and `correlationId`?
15. Why does DLT need original topic/partition/offset?
16. How does trace context differ from business correlation?
17. Why should `eventId` not be used as a metric label?
18. Which fields should never be logged?
19. How can Kafka Streams aggregates preserve event lineage?
20. What should be tested to confirm end-to-end correlation?

## Conclusion

Structured logging provides a stable field schema for querying and analyzing service activity. `eventId` identifies a logical event, `correlationId` ties together a business flow, `traceId`/`spanId` link distributed traces, and topic/partition/offset pinpoint records in the Kafka log. These identifiers complement each other and should never replace one another.

Kafka headers provide the right channel to pass correlation IDs and trace context between producers and consumers. Producers should log `RecordMetadata` after acknowledgment; consumers should log record position alongside event ID, correlation ID, and processing outcome. In Spring Kafka, MDC attaches context to logs automatically, provided it is cleaned up and propagated cleanly across async boundaries.

Retries and DLTs must preserve `eventId`, `correlationId`, and source coordinates for debugging and replay. Logs must be safeguarded against secrets, PII, header injection, and unnecessary cardinality. Combining structured logs, metrics, distributed traces, and audits enables operations to follow an event from creation to completion or failure.

## Key Terms

| Term | Meaning |
|---|---|
| Structured logging | Emitting logs as structured fields, typically in JSON format. |
| Log schema | Contract defining field names, data types, and naming conventions for logs. |
| `eventId` | Unique ID identifying one logical event. |
| `correlationId` | ID connecting multiple requests/events belonging to one business flow. |
| `traceId` | ID connecting spans within a distributed trace. |
| `spanId` | ID of a single operation within a distributed trace. |
| `requestId` | ID of an API request or inbound operation. |
| Kafka key | Key used for partitioning and key-based processing semantics. |
| `RecordMetadata` | Metadata returned to the producer after Kafka acknowledges a record send. |
| `ConsumerRecord` | Record read by a consumer, containing topic, partition, offset, timestamp, and headers. |
| Kafka headers | List of key/byte-value metadata pairs attached to a record. |
| MDC | Mapped Diagnostic Context, storing thread-local fields for loggers to include in log events. |
| `traceparent` | W3C header carrying trace ID, parent span ID, and trace flags. |
| `tracestate` | W3C header carrying vendor-specific trace context. |
| Retry | Mechanism to reprocess an event upon recoverable errors. |
| DLT | Dead-letter topic storing records that failed processing after retry/recovery policies. |
| Original record metadata | Topic, partition, offset, and timestamp of the source record before routing to retry/DLT. |
| Cardinality | Count of distinct values for a field/label; excessive cardinality inflates metrics backend cost. |
| Sampling | Selecting a subset of logs/traces to record or export to manage cost. |
| Redaction | Removing or masking sensitive data before writing logs. |
