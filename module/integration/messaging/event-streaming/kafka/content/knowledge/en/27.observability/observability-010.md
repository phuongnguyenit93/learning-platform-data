# Propagating Trace Context via Headers and Correlating Async Traces

In an event streaming system, a single request often traverses multiple services and continues processing after several milliseconds, minutes, or longer. An HTTP request finishing does not mean the work is done: the producer writes an event to Kafka, the consumer receives the event, calls a database or another service, and may emit new events. If each service starts an independent trace, operations teams struggle to trace the full journey of a business operation.

Trace context propagation solves this by carrying trace linkage information in message headers. Producers inject context into Kafka records; consumers extract context and create linked spans; if processing continues on another thread or via a retry topic, the application propagates context per the chosen policy. For asynchronous flows with multiple input sources, span links connect traces without forcing a single span to have multiple parents.

## 1. Traces, Spans, and Context

A distributed trace describes the journey of a unit of work across multiple components. A trace consists of spans; each span represents an operation with start/end times, attributes, events, and error status.

| Concept | Meaning | Example |
|---|---|---|
| Trace | The entire journey of a business operation | Creating an order and sending payment notification |
| Trace ID | Unique identifier of a trace | 32 hex characters per W3C Trace Context |
| Span | A single operation within a trace | Sending a record, processing a message, writing to database |
| Span ID | Identifier of a single span | 16 hex characters per W3C Trace Context |
| Parent span | The span that directly created the current span | Consumer span is a child of the producer span |
| Span link | Associates a span with another span context without forming a parent-child relationship | Batch consumer receiving multiple messages |
| Trace context | Information needed to continue or link a trace | `traceparent`, `tracestate` |
| Baggage | Business metadata propagated alongside context | tenant tier or region, if permitted |

A trace can span multiple processes and hosts. Context is the data transmitted between processes so the tracing backend knows how new spans relate to existing spans.

~~~mermaid
flowchart LR
    A[HTTP request span] --> B[Producer span]
    B --> C[(Kafka topic)]
    C --> D[Consumer span]
    D --> E[Database span]
    D --> F[HTTP client span]
    F --> G[Downstream service span]
~~~

In a simple parent-child model, the consumer span continues the producer span's trace. Each service creates its own span for its operation; never share a single span object across multiple processes.

## 2. Why Does Kafka Need Context Propagation via Headers?

Kafka stores and distributes messages asynchronously. Producers and consumers do not hold a single HTTP connection throughout processing. A message can sit in a topic before a consumer reads it, be retried, replayed, or routed through another pipeline.

Without context propagation:

- The producer trace ends right after sending the record.
- The consumer starts a brand-new trace with no link to the originating request.
- Downstream services start isolated traces.
- Investigating a slow or failed request requires manually searching and stitching logs by event ID.

With context propagation:

- The producer attaches trace context to Kafka headers.
- The consumer reads headers and creates a span linked to the producer.
- Downstream calls continue the trace context.
- The trace backend displays the journey across producer, broker boundary, consumer, and downstream services.

Headers are suitable for carrying transport metadata such as trace context. Payloads should still carry business data and event IDs per contract. Do not embed trace context inside business schemas unless there is an explicit compatibility requirement.

## 3. W3C Trace Context: `traceparent` and `tracestate`

W3C Trace Context defines how context is propagated between systems. The two primary headers are `traceparent` and `tracestate`.

### `traceparent`

Common format for version `00`:

~~~text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Components:

| Part | Length | Meaning |
|---|---:|---|
| version | 2 hex chars | Format version |
| trace-id | 32 hex chars | Trace identifier; must not be all zeros |
| parent-id | 16 hex chars | Parent span ID; must not be all zeros |
| trace-flags | 2 hex chars | Trace flags; lowest bit currently indicates sampled |

Common flag values:

- `00`: sampled flag is not set.
- `01`: sampled flag is set.

Do not construct `traceparent` manually by arbitrary string concatenation. Use an OpenTelemetry propagator to validate, inject, and extract the exact format while handling versions/flags properly.

### `tracestate`

`tracestate` carries vendor-specific information alongside trace context, such as tracing vendor or sampling system data. It does not replace `traceparent`. Applications should usually preserve `tracestate` when forwarding unless the propagator requires updating it.

### `baggage`

Baggage is a key/value list propagated across services. For example:

~~~text
baggage: tenant-tier=gold,region=ap-southeast
~~~

Baggage is not an ACL, authentication token, or trusted data source. Include only non-sensitive attributes with bounded size that are permitted across service boundaries. Never propagate passwords, access tokens, emails, phone numbers, payment details, or personal data.

## 4. How Kafka Headers Store Trace Context

A Kafka record has a key, value, timestamp, and headers. Each header has a String key and a byte-array value. OpenTelemetry `TextMapPropagator` interacts with a carrier via a setter/getter; the application maps that carrier to Kafka `Headers`.

Common headers:

| Header | Content |
|---|---|
| `traceparent` | Trace ID, parent span ID, and trace flags |
| `tracestate` | Vendor-specific trace state |
| `baggage` | Permitted metadata propagation |

W3C header names are lowercase. Use one consistent canonical form when writing to Kafka.

### Do Not Use the Kafka Key to Carry Trace ID

The Kafka key governs partitioning/compaction semantics and is typically an entity ID such as `orderId` or `customerId`. A trace ID is observability metadata. Changing the key to a trace ID can alter partition distribution, break per-aggregate ordering, and degrade log compaction.

Keep trace context in headers; keep business keys in the record key; keep event IDs in the business payload/header per contract.

### Headers Can Be Lost or Duplicated

Kafka `Headers` allows multiple headers with the same name. When injecting, avoid leaving multiple differing `traceparent` entries on the same record. The setter should remove old values before adding a new one, or the application must enforce clear canonical header rules.

Some connectors, SMTs, bridges, or intermediate apps may construct new records and copy only a subset of headers. Test actual pipelines to verify `traceparent`, `tracestate`, and `baggage` are preserved accurately. Never assume every integration preserves headers automatically.

## 5. OpenTelemetry Propagation in Java

OpenTelemetry provides `TextMapPropagator` to inject/extract context into a carrier. Kafka `Headers` acts as a custom carrier; we define `TextMapSetter` and `TextMapGetter`.

~~~java
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapSetter;
import org.apache.kafka.common.header.Header;
import org.apache.kafka.common.header.Headers;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

public final class KafkaTraceHeaders {

    private KafkaTraceHeaders() {}

    public static final TextMapSetter<Headers> SETTER =
        (headers, key, value) -> {
            if (headers == null || value == null) {
                return;
            }
            headers.remove(key);
            headers.add(
                key,
                value.getBytes(StandardCharsets.UTF_8)
            );
        };

    public static final TextMapGetter<Headers> GETTER =
        new TextMapGetter<>() {
            @Override
            public Iterable<String> keys(Headers headers) {
                if (headers == null) {
                    return List.of();
                }
                return Arrays.stream(headers.toArray())
                    .map(Header::key)
                    .distinct()
                    .collect(Collectors.toList());
            }

            @Override
            public String get(Headers headers, String key) {
                if (headers == null || key == null) {
                    return null;
                }
                Header header = headers.lastHeader(key);
                if (header == null || header.value() == null) {
                    return null;
                }
                return new String(
                    header.value(),
                    StandardCharsets.UTF_8
                );
            }
        };
}
~~~

The snippet uses `List`, so `java.util.List` must be imported. The getter reads the last header if duplicate headers exist; the setter removes existing entries before adding the new value. This rule is merely consistent carrier handling within the application; best practice is avoiding duplicate headers from the start.

Obtain the propagator from OpenTelemetry:

~~~java
TextMapPropagator propagator =
    GlobalOpenTelemetry.getPropagators()
        .getTextMapPropagator();
~~~

The SDK/agent must be configured with the W3C Trace Context propagator. If using a composite propagator, it can inject/extract `traceparent`, `tracestate`, and `baggage`.

## 6. Injecting Context When Publishing with `KafkaProducer`

The producer span represents the message send operation. Before calling `send()`, inject the current context into record headers so consumers can continue the trace.

~~~java
public void publish(
        KafkaProducer<String, OrderEvent> producer,
        OrderEvent event) {

    Span span = tracer.spanBuilder("orders publish")
        .setSpanKind(SpanKind.PRODUCER)
        .startSpan();

    ProducerRecord<String, OrderEvent> record =
        new ProducerRecord<>(
            "orders.events",
            event.orderId(),
            event
        );

    try {
        try (Scope scope = span.makeCurrent()) {
            propagator.inject(
                Context.current(),
                record.headers(),
                KafkaTraceHeaders.SETTER
            );
        }

        producer.send(record, (metadata, error) -> {
            if (error != null) {
                span.recordException(error);
                span.setStatus(StatusCode.ERROR);
            }
            span.end();
        });
    }
    catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        span.end();
        throw error;
    }
}
~~~

This example assumes `tracer` and `propagator` are injected from the OpenTelemetry SDK. The producer span ends inside the callback when sending completes; if `send()` throws synchronously, the catch block ends the span. Do not end the span immediately after `send()` if you want to capture the asynchronous callback result.

In production apps, handle callback exceptions, timeouts, and producer shutdown properly. With transactions, spans should reflect commit/abort outcomes per application semantics rather than just the `send()` call time.

### Which Context to Inject?

Usually inject `Context.current()` while the producer span is active. The propagator uses the active span to build `traceparent`. If injected before starting the producer span, the consumer becomes a sibling of the producer rather than a child of the producer. Both models can be valid depending on tracing conventions, but pick one consistently.

## 7. Extracting Context When Consuming

The consumer extracts context from record headers and starts a consumer/process span whose parent is the propagated context.

~~~java
public void handle(ConsumerRecord<String, OrderEvent> record) {
    Context extracted = propagator.extract(
        Context.root(),
        record.headers(),
        KafkaTraceHeaders.GETTER
    );

    Span span = tracer.spanBuilder("orders process")
        .setParent(extracted)
        .setSpanKind(SpanKind.CONSUMER)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        orderService.process(record.value());
    }
    catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    }
    finally {
        span.end();
    }
}
~~~

If the record lacks a valid `traceparent`, the propagator returns a context without a valid remote parent; the new span starts a new trace. Never synthesize a trace ID from an event ID.

The consumer span should carry helpful attributes such as messaging system, destination name, consumer group, partition, offset, and operation. Follow OpenTelemetry messaging semantic conventions compatible with your deployed instrumentation/version; never attach payloads or personal data as span attributes.

## 8. Producer Spans, Consumer Spans, and Process Spans

A messaging pipeline typically involves several kinds of operations:

| Span | Typical SpanKind | Purpose |
|---|---|---|
| Publish message | `PRODUCER` | Records sending a record to Kafka |
| Receive/process message | `CONSUMER` | Records consumer receiving and processing a record |
| Database query | `CLIENT` or DB instrumentation span | Records downstream query |
| HTTP call | `CLIENT` | Records request to another service |
| Retry publish | `PRODUCER` | Records emitting record to a retry topic |
| Retry processing | `CONSUMER` | Records subsequent processing attempt |

Span names and attributes should follow semantic conventions. Avoid overly granular spans for every line of code or field if they do not aid diagnosis.

### Avoid Creating Duplicate Spans

A Java agent or instrumentation library may automatically create producer/consumer spans for Kafka clients. If you simultaneously create manual spans for the same operation, traces will display two overlapping spans.

Pick one approach:

- Use the OpenTelemetry Java agent or automatic instrumentation library.
- Use Micrometer Observation/Spring Kafka instrumentation.
- Inject/extract and create spans manually when custom behavior is needed.

If combining approaches, define clearly which spans are agent-created and which are application-created. You might only need manual propagation for a special integration rather than recreating all producer/consumer spans.

## 9. Propagating Context Across Threads or Executors

OpenTelemetry `Context` is typically bound to the current execution scope. When handing work off to a thread pool, the new thread does not automatically inherit the submitting thread's `ThreadLocal` context.

Incorrect example:

~~~java
executor.execute(() -> {
    // Context.current() may be root or an unrelated context.
    processOrder();
});
~~~

Capture context before submitting and wrap the task:

~~~java
Context captured = Context.current();

executor.execute(
    captured.wrap(() -> {
        processOrder();
    })
);
~~~

`Context.wrap()` activates the captured context while the task runs and restores the previous context when it finishes. This ensures downstream spans become proper children of the current span.

### Keep Spans Alive Until Async Tasks Finish

If a listener creates a consumer span, submits a task, and ends the span immediately when the listener returns, the span will not cover actual processing time. For async processing, end the span when the work completes.

~~~java
public void handleAsync(ConsumerRecord<String, OrderEvent> record) {
    Context extracted = propagator.extract(
        Context.root(),
        record.headers(),
        KafkaTraceHeaders.GETTER
    );

    Span span = tracer.spanBuilder("orders async process")
        .setParent(extracted)
        .setSpanKind(SpanKind.CONSUMER)
        .startSpan();

    Context taskContext = extracted.with(span);

    executor.execute(taskContext.wrap(() -> {
        try {
            orderService.process(record.value());
        }
        catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR);
        }
        finally {
            span.end();
        }
    }));
}
~~~

This is a tracing example and does not depict full acknowledgment/offset semantics. If the consumer uses manual acknowledgment, acknowledge only after the async task succeeds. If the process stops beforehand, the record must be replayed; side effects must be idempotent.

Never leave a `Scope` open on the listener thread and attempt to close it on another executor thread. A `Scope` must be opened and closed in the same execution context; pass `Context` via `wrap` or open a new scope inside the task.

## 10. Reactive Pipelines and Context Propagation

Reactive pipelines can switch threads at every operator. `ThreadLocal` is not a reliable context store across schedulers. When using Reactor, use compatible instrumentation/context propagation or Reactor `Context` to carry trace context across operators.

Principles:

- Use OpenTelemetry instrumentation supporting Reactor if using the agent.
- Never assume `Context.current()` is identical across callbacks without propagation.
- Capture context before subscribing/dispatching work.
- Test across scheduler switches.
- Ensure spans end on completion, error, and cancellation.

If a subscription is canceled without closing the span, the tracing backend will show dangling spans or skewed durations. If multiple subscriptions share one `Span` object, data gets mixed; each execution requires a clear span lifecycle.

## 11. Fan-Out: One Message Spawning Multiple Tasks

A consumer can receive one event and emit multiple downstream events:

~~~mermaid
flowchart TD
    A[orders.events] --> B[Consumer process span]
    B --> C[Inventory update span]
    B --> D[Payment request span]
    B --> E[Notification publish span]
~~~

Downstream spans can be children of the consumer process span. When publishing each output message, the corresponding producer span injects the current context so downstream consumers continue the trace accurately.

If fan-out executes in parallel:

- Capture the same parent context before submitting tasks.
- Create a separate span per task.
- Never share mutable `Span`/`Scope` unsafely across threads.
- End each span when its task finishes.
- Track errors per branch independently.

One branch failing does not necessarily mean other branches failed. Traces show relationships, while retry/compensation remains business logic.

## 12. Fan-In and Span Links

Fan-in happens when a consumer aggregates multiple messages from multiple traces into a single output. In a parent-child model, a span can have only one parent. Do not arbitrarily pick one message as the sole parent when the work genuinely depends on many messages.

Span links represent relationships to multiple span contexts:

~~~mermaid
flowchart LR
    A[Trace A: event 1] --> D[Batch aggregation span]
    B[Trace B: event 2] --> D
    C[Trace C: event 3] --> D
    D --> E[Aggregated output event]
~~~

Example creating a batch span with links:

~~~java
SpanBuilder builder = tracer.spanBuilder("orders batch process")
    .setSpanKind(SpanKind.CONSUMER)
    .setNoParent();

for (ConsumerRecord<String, OrderEvent> record : batch) {
    Context extracted = propagator.extract(
        Context.root(),
        record.headers(),
        KafkaTraceHeaders.GETTER
    );

    SpanContext remoteSpan =
        Span.fromContext(extracted).getSpanContext();

    if (remoteSpan.isValid()) {
        builder.addLink(remoteSpan);
    }
}

Span batchSpan = builder.startSpan();
try (Scope scope = batchSpan.makeCurrent()) {
    batchProcessor.process(batch);
}
finally {
    batchSpan.end();
}
~~~

Span links fit batches, aggregations, scheduled jobs, or coalescing processes. If each record in a batch is processed independently, creating a separate consumer span per record may be clearer.

Avoid attaching tens of thousands of links to a single span for huge batches. Cap links, split batches, or store the event ID list in a separate audit system.

## 13. Retries and Dead-Letter Topics

Retries create new processing attempts for the same unit of work. Two trace-linking strategies are common:

### Keep the Same Trace Across Short Retries

For fast retries, keep the original trace context across retry topics or redeliveries. Subsequent consumer attempts continue the same trace, letting you inspect all attempts within one trace.

### Start a New Trace and Link to the Prior Attempt

For long-delayed retries—such as waiting hours—keeping one trace open too long hurts readability and can exceed tracing backend retention. Start a new trace for the retry attempt and add a span link pointing back to the previous attempt's context. Preserve event ID/original trace ID in metadata for investigation.

~~~mermaid
flowchart LR
    A[Original consumer span] --> B[Retry publish span]
    B --> C[(retry topic)]
    C --> D[New retry trace]
    A -. span link .-> D
    D --> E[Retry process span]
    E --> F[DLT if retries exhausted]
~~~

No single policy fits every system. The choice depends on retry delays, trace retention, searchability, and business linking requirements.

### DLT Should Preserve Trace Context

When routing records to a DLT, preserve:

- `traceparent`/`tracestate` or link metadata per policy.
- Event ID and original topic/partition/offset.
- Retry attempt/delivery count.
- Exception type and failure timestamp.
- Business correlation ID if applicable.

Do not place long stack traces or sensitive payloads into baggage. DLT consumers can start a new span linked to the original trace for investigation without keeping the original trace open indefinitely.

## 14. Kafka Streams and Trace Headers

Kafka Streams consumes from source topics and may produce output records to sink topics. Trace context should be preserved or updated deliberately as the topology processes records.

With the Processor API, headers can be read from the record/context and attached to output records. When using DSL transformations, check the API/version semantics to see how headers are retained or modified.

Principles:

- Preserve trace context when an output directly results from a single input event.
- When an output depends on multiple input events, consider span links.
- When the topology generates scheduled events or has no input parent, start a new trace.
- Never replace business keys just to propagate a trace ID.
- Test header propagation across repartition topics, stateful operations, and sink topics.

Repartition and changelog topics are internal Kafka Streams resources. Never assume headers survive every internal transformation or version; verify with integration tests on your exact Kafka Streams version.

## 15. Kafka Connect and Debezium

Kafka Connect source connectors can produce records from database transaction logs; sink connectors deliver records to target systems. Trace context may originate in the source application before database writes, yet CDC connectors do not automatically know the business transaction's trace context.

With the Outbox pattern:

- The application writes event IDs and required metadata into the outbox row.
- To preserve trace context, store `traceparent`/`tracestate` in explicit outbox columns/metadata with a clear contract.
- Debezium/EventRouter can route outbox records; configure and verify header transformations.
- Consumers extract context from Kafka headers once properly propagated.

Do not assume Debezium automatically reconstructs an HTTP request's trace context from database transaction logs alone. If the application does not persist context in the outbox, CDC connectors cannot infer which parent span initiated the transaction.

SMTs can rename topics, unwrap payloads, or copy fields to headers. Verify transform chains so `traceparent`/`tracestate` are not stripped unintentionally. When promoting trace context from payload columns into Kafka headers, standardize encoding and safeguard data.

## 16. Spring Kafka and Micrometer Observation

Spring Kafka supports observation on `KafkaTemplate` and listener containers in compatible versions. With observation enabled and a tracing bridge configured, Micrometer can create observations/spans and propagate context per the integration.

Example Spring Boot configuration:

~~~yaml
spring:
  kafka:
    template:
      observation-enabled: true
    listener:
      observation-enabled: true

management:
  tracing:
    sampling:
      probability: 0.10
~~~

Exact properties and propagation capabilities depend on Spring Boot/Spring Kafka/Micrometer versions. Check your version's documentation and verify `traceparent` actually appears in Kafka headers. Enabling observation does not guarantee custom executors, callbacks, or non-Spring integrations retain context automatically.

### When Is Manual Propagation Needed?

- A custom `KafkaProducer`/`KafkaConsumer` bypassing Spring instrumentation.
- A bridge or retry pipeline that strips headers.
- A batch operation requiring span links.
- An executor/reactive callback needing explicit context propagation.
- An outbox/CDC pipeline restoring persisted context from a database.

If Spring Kafka already injects/extracts automatically, do not inject a second time in manual code. Avoid duplicate `traceparent` headers and duplicate spans.

## 17. Automatic Instrumentation with OpenTelemetry Java Agent

The OpenTelemetry Java Agent can instrument Kafka clients and many common frameworks. When using the agent:

- Configure the OTLP exporter/collector.
- Select propagators, typically `tracecontext` and `baggage`.
- Verify producer/consumer spans are created.
- Verify headers contain `traceparent`/`tracestate`.
- Verify context flows across executors/reactive frameworks.
- Avoid creating manual spans duplicating automatic spans.

Illustrative environment variables:

~~~bash
OTEL_SERVICE_NAME=orders-service
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_PROPAGATORS=tracecontext,baggage
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

Environment variables must match the OpenTelemetry Java Agent/SDK version. The agent must be loaded via the appropriate startup flag; merely declaring environment variables does not attach the agent to the JVM.

### Choosing Agent vs. Manual Instrumentation

| Approach | Best When | Notes |
|---|---|---|
| Java agent | You want automatic instrumentation for Kafka clients, HTTP, DB, and frameworks | Must manage version, exporter, and duplicate instrumentation |
| Micrometer Observation | Spring apps aligning with Spring's observation/tracing ecosystem | Requires compatible bridge/exporter |
| Manual OpenTelemetry API | Special flows, fan-in, custom carriers, or async boundaries | More code to manage span lifecycles and propagation |

You can combine the agent with manual spans for business operations, provided business spans are distinguished from automatically instrumented transport spans.

## 18. Sampling and Broken Traces

Sampling decides which traces/spans are recorded and exported. W3C `traceparent` carries trace flags, though actual sampling policies reside in SDKs/collectors/backends.

- Parent-based samplers typically respect the upstream sampled decision.
- Trace ID ratio samplers select traces by percentage.
- Collector tail sampling can retain traces based on errors/latency if the collector receives all spans.

If the producer is unsampled, the consumer may skip exporting spans under a parent-based policy. This does not necessarily mean propagation failed; it can simply reflect the sampling decision.

In long-running async pipelines, tail sampling needs sufficient wait buffers for late-arriving spans. If a trace spans hours, collectors/backends may close the trace before retry spans arrive. Choose retry trace strategies and retention accordingly.

### Distinguishing Missing Spans from Missing Context

| Symptom | Possible Cause |
|---|---|
| Consumer span has a new trace ID | Header missing, failed extraction, or context reset |
| Consumer span shares trace ID without parent | Instrumentation started a root span or used a span link |
| Producer span appears twice | Both agent and manual instrumentation created spans |
| Trace lacks consumer span | Sampling, consumer not running, export error, or span not created |
| Async span sits outside trace | Context not captured/wrapped across threads |
| Trace duration abnormally long | Span never ended or async completion omitted closing span |

Inspect headers first, then extracted context, span parent/links, sampling, and exporter status.

## 19. Baggage, Privacy, and Trust Boundaries

Baggage helps propagate non-sensitive metadata, yet it travels across services and can surface in trace backends or logs.

Never put into baggage:

- Passwords, API keys, OAuth tokens, or session cookies.
- Emails, phone numbers, addresses, or personal identifiers.
- Card data, payment details, or business payloads.
- Values supplied by untrusted clients used for authorization decisions.

Limit key/value count, length, and hop count. Strip unnecessary baggage across trust boundaries. Never let baggage drive tenant authorization, security routing, or access control.

Trace context can also be forged by any producer permitted to write to a topic. Never use trace IDs or baggage to authenticate event origins. Use Kafka authentication/ACLs, signatures, or event provenance checks when source verification is required.

## 20. Trace Context vs. Business Correlation IDs

Trace IDs serve technical observability; event IDs/correlation IDs serve business tracking. They complement each other without replacing one another.

| ID | Lifecycle | Purpose |
|---|---|---|
| Trace ID | One distributed trace | Groups technical spans |
| Span ID | One operation | Identifies a span and parent relationship |
| Event ID | One business event | Deduplication, audit, and replay |
| Correlation ID | A potentially long-running business process | Finds related events |
| Aggregate ID | One entity/aggregate | Keying, ordering, and state transitions |

A single business workflow can generate many traces over multiple days while keeping one correlation ID. A single trace can process many events in a fan-in pipeline. Never use a trace ID as the unique key in an outbox or idempotency store.

## 21. Testing Propagation

Test carriers, context, async boundaries, and Kafka integration separately.

### Unit Test Inject/Extract

~~~java
Headers headers = new RecordHeaders();

Span span = tracer.spanBuilder("test producer").startSpan();
try (Scope scope = span.makeCurrent()) {
    propagator.inject(
        Context.current(),
        headers,
        KafkaTraceHeaders.SETTER
    );
}

Context extracted = propagator.extract(
    Context.root(),
    headers,
    KafkaTraceHeaders.GETTER
);

SpanContext extractedSpan =
    Span.fromContext(extracted).getSpanContext();

assertTrue(extractedSpan.isValid());
assertEquals(span.getSpanContext().getTraceId(),
             extractedSpan.getTraceId());
span.end();
~~~

Tests should verify that the trace ID is preserved, the parent span ID matches, and the sampled flag is retained per propagator rules.

### Testing Async Boundaries

- Start a parent span.
- Capture context and submit an executor task.
- Start a child span inside the task.
- Assert the child's parent span ID points to the parent span.
- Assert spans end on completion, error, and cancellation.
- Run concurrent tasks to detect context leakage across threads.

### Integration Testing with Kafka

1. Publish a record from a known trace.
2. Consume the record and verify headers contain `traceparent`.
3. Extract context and start the consumer span.
4. Publish to a second topic and verify the trace continues.
5. Trigger retry/DLT and verify policy compliance (keeping the trace vs. starting a linked trace).
6. Run through Kafka Streams repartition and sink steps.
7. Run through Kafka Connect/SMTs if the pipeline uses Connect.
8. Inspect the trace backend to confirm accurate parent-child/link graphs.

Do not check only for a trace ID in logs. Verify actual parent/link edges and raw headers on records.

## 22. Troubleshooting

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Producer and consumer have different trace IDs | Producer did not inject or consumer did not extract | Check `traceparent` in record headers |
| Duplicate `traceparent` headers | Setter adds without removing old header, or multiple instrumentations inject | Pick one propagator/instrumentation and canonicalize headers |
| Consumer span is a root span | Invalid context or code calls `setNoParent` | Check propagator, getter, and parent setting |
| Async span has no parent | Context not captured across executor/reactive scheduler | Use `Context.wrap` or compatible instrumentation |
| Trace has duplicate spans | Java agent and manual instrumentation both create transport spans | Disable one layer or limit manual spans to business ops |
| Trace missing baggage | Baggage propagator disabled or integration strips headers | Configure composite propagator and inspect headers |
| Kafka Streams drops trace | Repartition/processor/output strips headers | Test headers through each topology node and handle explicitly |
| Connect/Debezium loses context | Source didn't save context or SMT drops headers | Store metadata in outbox and verify transform chain |
| Retries appear as new traces | Retry policy starts root traces or uses links | Decide explicitly between continuing traces vs. linked new traces |
| Trace missing spans despite valid headers | Sampling or exporter/backend drops | Check trace flags, samplers, collectors, and export errors |
| Abnormally long span duration | Span not ended after async completion | End span in completion/error/cancel paths |
| Trace backend contains sensitive data | Baggage/attributes carry disallowed fields | Filter baggage/attributes and enforce retention/access policies |

## 23. Implementation Checklist

- Standardize on W3C Trace Context as the cross-service propagation format.
- Configure OpenTelemetry propagators for `tracecontext` and `baggage` if needed.
- Inject trace context into Kafka headers before publishing.
- Extract context from headers before creating consumer/process spans.
- Keep business keys and event IDs independent of trace IDs.
- Avoid duplicate `traceparent`/`tracestate` headers.
- Use `Context.wrap` when dispatching work across executors/threads.
- End spans when async work truly completes.
- Use span links for batch/fan-in across multiple parent contexts.
- Define trace policies for retries, delayed retries, and DLT.
- Verify headers across Kafka Streams, Connect, and SMTs.
- Deliberately choose agent, Micrometer Observation, or manual instrumentation.
- Avoid duplicate spans across automatic and manual instrumentation.
- Configure sampling and tail sampling appropriate for async durations.
- Never place secrets, PII, or authorization claims in baggage.
- Monitor missing context, duplicate spans, export errors, and span durations.
- Test propagation across producer, broker, consumer, executor, and retry pipelines.

## 24. Common Misconceptions

- **Kafka links traces automatically:** Kafka stores headers; producer/consumer instrumentation must inject and extract context.
- **Trace ID belongs in the Kafka key:** keys govern partitioning; trace IDs are observability metadata.
- **Presence of `traceparent` proves authentication:** trace context does not verify sender identity.
- **Baggage is for tokens or permissions:** baggage is neither a credential nor an authorization policy.
- **Consumers share the exact same span as producers:** each process creates its own span linked by context.
- **Thread pools inherit context automatically:** explicit context propagation is required across executor/reactive boundaries.
- **One parent fits an entire batch:** multi-trace batches should use span links or per-record spans.
- **Retries must always keep the original trace open:** long-delayed retries may start a new trace linked back to the prior one.
- **Agents and manual spans always complement each other:** they can generate duplicate producer/consumer spans.
- **Headers survive every connector/SMT unchanged:** verify each integration and transformation individually.
- **Trace ID replaces event ID:** trace ID is for debugging; event ID is for idempotency and auditing.
- **Missing spans prove propagation failed:** sampling or exporter issues can also omit spans.

Propagating trace context through Kafka headers connects asynchronous journeys across producers, consumers, and downstream services. W3C `traceparent`/`tracestate` carry trace relationships, while baggage should carry only non-sensitive metadata. OpenTelemetry injects/extracts context at message boundaries, `Context.wrap` carries context across threads, and span links model multi-source fan-in. For reliable traces, standardize instrumentation, preserve headers across retries/Streams/Connect, close spans properly across their lifecycles, and keep trace IDs separate from business event IDs.
