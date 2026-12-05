# Trace producer-consumer

An application event often passes through multiple components before completing: the business flow publishes the event, Spring Modulith records the publication, a listener or externalization adapter processes it after commit, the producer sends a message to a broker, and then the consumer receives it and executes downstream business logic. When a link in this chain is slow or fails, individual service logs alone are rarely enough to explain the whole journey. **Distributed tracing** connects these steps into an observable path, from producer to consumer and downstream services.

For tracing to work end to end, the system must propagate trace context across asynchronous boundaries, attach business identifiers to logs, create spans at the right processing points, and measure operational indicators with metrics. Trace IDs, event IDs, and correlation IDs serve different purposes; using each one properly enables incident investigation without coupling the event contract to observability tools.

## 1. The journey of an event

An event may go through these steps:

~~~text
HTTP request / command
        |
        v
Producer service
        |
        v
Business transaction commits
        |
        v
Spring Modulith publication
        |
        v
Externalization listener / adapter
        |
        v
Kafka producer
        |
        v
Kafka topic and partition
        |
        v
Consumer service
        |
        v
Database update / downstream call
~~~

Each step should emit a span or log with enough context to identify which event and workflow it belongs to. When trace context is present, spans can be displayed as a single trace or connected via span links depending on messaging semantics and how instrumentation is implemented.

A producer-consumer trace may include:

- A span handling the initial request or command.
- A span for the transaction and publishing the application event.
- A span for the post-commit listener or externalization.
- A span for sending the message to the broker.
- A span for receiving and processing the message on the consumer.
- A span for calling the database or downstream service.

Not every step necessarily runs in the same process or the same transaction. A trace reveals execution relationships and latency between steps; it does not create a distributed transaction and does not guarantee exactly-once message delivery.

## 2. Distinguishing trace ID, correlation ID, and event ID

These three identifiers often appear together but answer different questions:

| Identifier | Question it answers | Scope |
|---|---|---|
| **traceId** | Which trace do these technical operations belong to? | A single distributed execution tracked by the tracing system |
| **correlationId** | Which business workflow do these events and operations belong to? | A workflow or business process that may span multiple traces |
| **eventId** | Which exact business event is this? | One event kept stable across publish, retry, redelivery, and replay |
| **causationId** | Which event or action caused the current event? | Causal relationship between events or commands |

A workflow may run for hours or days, outliving the lifetime of a single trace. Therefore, the correlation ID can stay constant across many different traces. The event ID must remain unchanged when the same event is retried or replayed; do not generate a new event ID on each redelivery.

Do not use trace ID as event ID. A trace ID can change on replay, or may not exist if tracing is disabled or sampling drops the trace. Conversely, an event ID must exist independently of the observability system for deduplication and auditing.

An event envelope may contain business metadata:

~~~java
public record EventMetadata(
    UUID eventId,
    String correlationId,
    UUID causationId,
    Instant occurredAt,
    int schemaVersion
) {}
~~~

Metadata can be placed in the payload or message headers depending on the contract. Event ID, correlation ID, and causation ID are data for business correlation; trace context such as traceparent and tracestate is typically carried in transport headers to avoid coupling the domain contract to a specific tracing standard.

## 3. Trace context and W3C Trace Context

Trace context is information that allows the next service to continue the ongoing trace. The W3C Trace Context standard defines common headers:

- **traceparent** contains the version, trace ID, parent span ID, and trace flags.
- **tracestate** carries additional vendor-specific information when present.
- **baggage** carries contextual properties permitted to propagate across services.

An illustrative traceparent looks like:

~~~text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

When the producer sends a message, trace context must be injected into message headers. The consumer extracts context from headers before starting processing so the new span connects to the propagated context.

Do not manually generate a trace ID with a UUID and put it in the traceparent header. Traceparent has a specific structure and semantics; use an OpenTelemetry propagator or framework instrumentation to inject/extract according to the standard.

Baggage should only contain necessary attributes, not tokens, credentials, personal data, or business payloads. Baggage travels across multiple services, which can expand data exposure and increase message size.

## 4. Enabling tracing in Spring Boot and Micrometer

In Spring Boot applications, observability is typically integrated via Micrometer Observation and a tracing bridge such as Micrometer Tracing with OpenTelemetry or Brave. Common required components include:

- Observation API to create observations for application operations.
- Tracing bridge and exporter to create, close, and export spans.
- Context propagation to carry context across executors and asynchronous boundaries.
- Logging integration to inject trace ID and span ID into log correlation.
- Instrumentation for HTTP client/server, database, and messaging appropriate for the stack in use.

Specific dependency names and configurations depend on the versions of Spring Boot, Spring Modulith, Spring Kafka, and the tracing bridge. Keep one consistent tracing implementation in a service and verify dependency management for the deployed version. Do not add multiple bridges at the same time without a clear reason.

Illustrative configuration example for sampling and exporter endpoint:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.10
  otlp:
    tracing:
      endpoint: http://otel-collector:4318/v1/traces
~~~

The configuration above only illustrates choosing a sampling rate and an OTLP endpoint; properties may vary depending on the Spring Boot version and exporter in use. In production, the endpoint should be configured per environment and the exporter requires authentication/TLS suitable for the infrastructure.

A 10% sampling rate means most traces may not be recorded. Metrics must still reflect total traffic; do not infer total event counts from the number of sampled traces.

## 5. Creating spans at the producer

The producer should emit a span for publishing the event or sending the message. The span should describe the operation, destination, and outcome without recording the entire payload.

With Spring Kafka, Micrometer Observation can be enabled on KafkaTemplate to create observations for send operations. Depending on the version, configuration can be done on the KafkaTemplate bean or via Spring Boot properties:

~~~java
@Bean
KafkaTemplate<String, Object> kafkaTemplate(
        ProducerFactory<String, Object> producerFactory) {

    KafkaTemplate<String, Object> template =
        new KafkaTemplate<>(producerFactory);

    template.setObservationEnabled(true);
    return template;
}
~~~

This is an example of the Spring Kafka API in versions that support observation on the template. Check the exact version in use and avoid duplicate configuration if auto-configuration already enables observation.

If sending messages via a custom adapter, you can wrap the send operation in an observation. The observation should cover receiving the asynchronous send result; closing the span immediately after calling send without tracking the future can prevent the trace from reflecting actual broker latency or errors.

~~~java
Observation observation = Observation
    .createNotStarted("event.publish", observationRegistry)
    .lowCardinalityKeyValue("event.type", "StockReserved")
    .lowCardinalityKeyValue("messaging.destination", topic);

observation.observe(() -> publisher.publish(event));
~~~

The snippet above is an example of the Observation API; if the publisher returns a future, use an async-capable observation mechanism or complete the observation when the future finishes. Do not block a thread solely to wait on a future if the API supports an appropriate callback or completion hook.

Low-cardinality attributes such as event type and destination are usually suitable as span attributes. Event ID, order ID, or customer ID have high cardinality; place them in logs or span events when needed for investigation, and do not use them as metric labels.

## 6. Propagating trace context via Kafka headers

A Kafka message is an asynchronous boundary. The producer's trace context needs to be written into headers so the consumer can continue the trace. When Spring Kafka instrumentation is configured properly, injection/extraction is usually handled automatically. Prefer standard instrumentation to avoid implementing duplicate propagation yourself.

If an adapter must inject manually using the OpenTelemetry API, TextMapPropagator can be used. Abbreviated example:

~~~java
private static final TextMapSetter<Headers> SETTER =
    (headers, key, value) ->
        headers.add(key, value.getBytes(StandardCharsets.UTF_8));

void publish(ProducerRecord<String, byte[]> record) {
    TextMapPropagator propagator = GlobalOpenTelemetry
        .getPropagators()
        .getTextMapPropagator();

    propagator.inject(Context.current(), record.headers(), SETTER);
    kafkaProducer.send(record);
}
~~~

This example assumes the OpenTelemetry SDK and Kafka client are configured. Use only one propagation mechanism per send path; if instrumentation already injects headers automatically, do not inject them again in manual code.

On the consumer, extract context from headers before processing:

~~~java
private static final TextMapGetter<Headers> GETTER =
    new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(Headers headers) {
            List<String> keys = new ArrayList<>();
            headers.forEach(header -> keys.add(header.key()));
            return keys;
        }

        @Override
        public String get(Headers headers, String key) {
            Header header = headers.lastHeader(key);
            return header == null
                ? null
                : new String(header.value(), StandardCharsets.UTF_8);
        }
    };

void consume(ConsumerRecord<String, byte[]> record) {
    TextMapPropagator propagator = GlobalOpenTelemetry
        .getPropagators()
        .getTextMapPropagator();

    Context extracted = propagator.extract(
        Context.current(),
        record.headers(),
        GETTER
    );

    try (Scope scope = extracted.makeCurrent()) {
        handler.process(record.value());
    }
}
~~~

This is an example illustrating manual extraction. If Spring Kafka or agent instrumentation already creates a consumer span and extracts context, do not create an extra duplicate consumer span. Inspect actual traces in the backend to verify that the parent or span link is created properly.

## 7. Propagating context across Spring Modulith async listeners

In Spring Modulith, listeners can run after commit and asynchronously. By then, the original request may have finished or the current thread may have changed before the listener executes.

If the executor does not propagate context, the listener's span may become a new trace disconnected from the producer. Context propagation must be configured for the executor used by listeners. With Spring Boot/Micrometer, context-propagation and an appropriate TaskDecorator can help carry observation context across task boundaries; exact configuration depends on version and executor.

A few principles:

- Use an executor that supports context propagation for asynchronous listeners.
- Do not hold onto a request's ThreadLocal across a long period of time.
- If an event is persisted and processed after an application restart, the old ThreadLocal no longer exists; persist correlation/event metadata durably and start a new trace context upon replay.
- On replay, you can start a new trace and link it with the event ID, correlation ID, and source trace if the source metadata was stored.
- Do not assume every publication is processed within the same trace as the initial HTTP request.

Example listener:

~~~java
@Component
class StockReservedListener {

    private final StockProjection projection;

    StockReservedListener(StockProjection projection) {
        this.projection = projection;
    }

    @ApplicationModuleListener
    void on(StockReserved event) {
        projection.apply(event);
    }
}
~~~

Listeners should focus on business processing. Framework tracing instrumentation or an observation around the handling service should manage spans. Avoid manually creating spans in multiple layers for the same operation, which clutters traces with duplicate spans.

## 8. Parent relationships and span links in messaging

In synchronous request-response, the caller service's span is typically the parent of the callee service's span. With messaging, producer and consumer may be separated by a long delay, the consumer may process in batches, or multiple consumers may receive the same event.

Therefore, trace relationships should not always be represented as a simple parent-child tree. Instrumentation can use parent context or span links depending on messaging semantics and the OpenTelemetry messaging conventions version. Span links are useful when a consumer processes multiple messages in a batch or when a task is triggered by multiple events.

The key is that the original trace context must be preserved in message headers and the consumer must create a new span with the appropriate relationship. Do not force every consumer into a direct child span if doing so misrepresents batching or fan-out semantics.

When an event is handled independently by multiple consumer groups, each consumer can form its own processing branch. When inspecting traces, operators need to distinguish producer publish duration from each consumer's completion time; a slow consumer does not mean the producer failed to send.

## 9. Structured logging and log correlation

Traces are more useful when logs contain the corresponding identifiers. A structured log should include these fields:

| Field | Purpose |
|---|---|
| service.name | Service emitting the log |
| trace_id | Links the log to the trace |
| span_id | Identifies the span at log emission time |
| event_id | Identifies the business event |
| correlation_id | Links steps in the workflow |
| causation_id | Identifies the event or command that caused the current event |
| messaging.destination | Topic or destination |
| consumer.group | Consumer group processing the event |
| event.type | Event type |
| attempt | Current processing or retry attempt |

Example JSON log:

~~~json
{
  "level": "INFO",
  "message": "Event consumed",
  "service.name": "order-service",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "event_id": "7f90c6e0-5e1f-4c8c-9a72-2df2c7d74e2a",
  "correlation_id": "checkout-20261125-001",
  "event.type": "StockReserved",
  "messaging.destination": "inventory.stock-reserved.v1"
}
~~~

Do not log entire payloads, tokens, credentials, or personal data merely for search convenience. If payload inspection is needed, use the event ID to access an access-controlled and audited data store.

The trace ID in MDC must be cleaned up after the task finishes. Thread pools reuse threads; if context is not closed properly, a subsequent request's logs may carry the previous request's trace ID. Use the scope/context API with try/finally or auto-closing mechanisms to prevent context leakage across tasks.

## 10. Metrics for producers and consumers

Metrics show trends and system-wide impact; tracing helps investigate a specific execution. Metrics should exist across producer, broker, and consumer:

| Metric | Meaning |
|---|---|
| event_publish_total | Number of times the application requests event publication |
| event_publish_duration | Time taken to send and receive the send result |
| event_publish_failure_total | Number of failed sends |
| event_consume_total | Number of events processed by the consumer |
| event_consume_duration | Time taken to process one event |
| event_consume_failure_total | Number of failed processing attempts |
| event_retry_total | Number of retries |
| event_dead_letter_total | Number of events moved to dead-letter |
| event_publication_incomplete | Number of incomplete publications |
| kafka_consumer_lag | Distance between the consumer and the latest log offset |

Metric names are examples; follow the conventions of Micrometer and the instrumentation in use. Use low-cardinality tags such as event type, destination, consumer group, and outcome. Do not use event ID, trace ID, order ID, or customer ID as tags because an unbounded number of values can drive up memory and backend costs.

Do not use trace sampling as a substitute for metrics. Even if only 10% of requests are traced, metrics must still count 100% of publishes, consumes, and failures.

## 11. Tracking retries and errors across traces

When a consumer handles an error, the trace should record the error type, attempt, and policy action. If retries occur within the same process, you can create a span per attempt or a span event indicating the retry. If a retry is scheduled and runs later, each execution can start a new trace while keeping the event ID and correlation ID to retrieve the full history.

Examples of useful attributes:

- event.type
- event.id when needed for lookup and not used as a metric label
- messaging.destination
- messaging.kafka.partition
- messaging.kafka.offset
- retry.attempt
- error.type
- error.category
- retry.next_attempt_at
- error.policy_action

Do not put exception message text that may contain sensitive data into span attributes. You can record an exception event with the error type and stack trace according to organizational security and log retention policies.

If the Event Publication Registry holds an incomplete publication, dashboards should be able to link the publication ID with the event ID and corresponding trace/logs. The registry tracks event delivery state; tracing records timing and execution relationships. The two sources complement each other rather than replacing each other.

## 12. Sampling and observability costs

Tracing can generate large volumes of data, especially at high event throughput. Sampling helps control cost, but must be chosen according to your goals:

- Head sampling decides at the start of a trace; it is simple and economical, though it can miss traces that only become interesting at the consumer.
- Tail sampling can retain traces based on final outcomes like errors or high latency, but requires collectors to buffer data long enough and have sufficient resources.
- Critical flows can be configured with higher sampling rates per service or operation.

When producer and consumer span multiple services, propagation must preserve sampling flags per standard. Do not alter trace flags on the consumer without a unified policy, as that can break traces or cause unexpected data growth.

Even with low sampling rates, metrics and correlated logs are still needed for overall visibility. For critical events, you can increase sampling by operation type or use tail sampling to prioritize error traces, while controlling cardinality and storage costs.

## 13. Testing producer-consumer tracing

Tests must verify that trace context crosses the right boundaries, not just that logs contain a trace ID:

1. An HTTP request publishes an application event and a producer span is created.
2. Trace context is injected into Kafka headers.
3. The consumer extracts context and creates a span properly linked to the producer.
4. Event ID and correlation ID remain unchanged across producer, broker, and consumer.
5. An asynchronous post-commit listener retains the context or correlation metadata by design.
6. Retries leave attempt traces searchable by event ID.
7. Replays start a new trace while preserving event ID/correlation ID to link business history.
8. Batch or fan-out consumers use appropriate parent/span links.
9. Producer and consumer logs contain trace ID/span ID matching the active span.
10. Metrics count every execution even when traces are sampled.
11. Context is closed after a task completes and does not leak to the next request.
12. Payloads and baggage do not contain secrets or sensitive data.

In integration tests, an in-memory span exporter or OpenTelemetry test tooling can verify spans and parent/link relationships. For Kafka, use an appropriate test broker to confirm headers are genuinely present in the record. Mocking the producer is not sufficient to prove propagation through serializers and the broker.

## 14. Common mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Only logging trace ID on the producer | Consumer cannot continue the trace | Inject trace context into message headers |
| Using event ID as trace ID | Mixes business identity with execution identity | Keep event ID and trace ID separate |
| Async executor does not propagate context | Listener starts disconnected traces | Configure context propagation or persist linking metadata |
| Creating duplicate spans across layers | Traces are noisy and durations are double-counted | Choose one instrumentation owner per operation |
| Closing span before send future finishes | Trace misses broker latency or errors | Complete observation when the async operation finishes |
| Using trace ID as a metric tag | Unbounded cardinality explosion | Use IDs only in traces/logs |
| Swallowing exceptions and logging | Publication may be treated as complete | Propagate errors or intentionally record quarantine state |
| Replay does not preserve event ID | Hard to deduplicate and investigate | Keep event identity stable across replays |

## 15. Implementation checklist

Before rolling producer-consumer tracing out to production, verify:

- Tracing bridge and exporter are configured consistently across services.
- HTTP server/client, Spring Modulith listeners, and Kafka producer/consumer have appropriate instrumentation.
- W3C trace context is injected/extracted via Kafka headers.
- Executors running asynchronous listeners have context propagation configured.
- Event ID, correlation ID, and causation ID are defined with clear semantics.
- Retries and replays preserve event ID; new traces retain business links.
- Span attributes use values with appropriate cardinality.
- Metrics do not contain trace IDs or event IDs as labels.
- Logs include trace ID, span ID, event ID, and correlation ID where needed.
- Sampling, retention, access permissions, and data protection are established.
- Tests cover tracing across producer, broker, consumer, and downstream calls.

Producer-consumer tracing lets operations teams see how an event travels across modules and services, how long it takes, and where it fails. When trace context is properly propagated through message headers, event and correlation identities remain distinct, asynchronous boundaries are instrumented, and traces are combined with logs and metrics, a Spring Modulith application can investigate incidents end to end while keeping the event contract independent of the observability platform.
