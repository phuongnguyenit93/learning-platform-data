# Reading Traces Across Message Queues Using Parent–Child Relationships or Span Links

When a service sends a message to Kafka, RabbitMQ, Amazon SQS, or another message broker, the producer's work and the consumer's work typically happen in two different processes, at two different times, and even in two different traces. If only HTTP or RPC is instrumented, Jaeger may show a trace ending at the publish step without connecting to downstream message processing.

To preserve that relationship, the producer must attach trace context to message metadata. The consumer reads this metadata, restores the context, and creates a span for receiving or processing the message. Depending on the processing model, the consumer span can be a child of the producer span or linked to the producer span via a **span link**. OpenTelemetry recommends links as the default correlation mechanism for messaging because a single consumer may process multiple messages concurrently while a span itself can have only one parent.

Jaeger v2 ingests traces via OTLP and stores spans along with their relationships. Jaeger does not automatically read headers inside Kafka or message brokers to reconstruct relationships. Propagating and extracting context must be performed by the application, SDK, or messaging instrumentation.

## 1. Path of Trace Context Through a Message Broker

A typical asynchronous flow consists of these steps:

1. The producer receives a request or input event and creates a span for sending the message.
2. The producer injects the current trace context into message headers or metadata.
3. The broker stores and delivers the message. Intermediaries must keep tracing metadata attached to the message intact.
4. The consumer receives the message and extracts trace context from the headers.
5. The consumer creates a span for processing the message, using the extracted context as its parent or adding a link to that context.
6. The SDK exports spans via OTLP to Jaeger or the OpenTelemetry Collector; Jaeger stores and enables trace querying.

~~~text
HTTP request
    |
    v
Producer service
    |
    | span: publish orders
    | inject traceparent / tracestate
    v
Message broker (Kafka / RabbitMQ / SQS)
    |
    | preserve message headers
    v
Consumer service
    |
    | extract message context
    | span: process orders
    | parent or link to producer
    v
OTLP receiver -> Jaeger v2 -> Trace storage -> Jaeger UI
~~~

Context must be attached to the message itself. Sending an HTTP request from a producer to a broker with trace context does not mean the consumer will automatically receive that request's context. The consumer might poll the broker in a separate request, be invoked via a broker callback, or receive the message after multiple hops. Therefore, tracing metadata must travel with the message through storage, retries, and delivery.

## 2. Which Context Needs to Be Propagated?

OpenTelemetry uses propagators to encode and decode context into key/value pairs that can travel with messages. With W3C Trace Context, the common fields are:

| Field | Meaning |
| --- | --- |
| **traceparent** | Format version, trace ID, parent span ID, and trace flags |
| **tracestate** | Supplementary state data from participating tracing systems |
| **baggage** | Optional key/value metadata propagated across the processing flow |

**traceparent** tells the consumer which trace and span the message originated from. **tracestate** holds vendor-specific info if present. **baggage** can pass business info needed by downstream components, but should not replace span attributes and must not contain tokens, passwords, personal data, or sensitive info.

Do not invent a custom header containing only a trace ID and expect Jaeger to stitch the trace. Restoring context requires trace ID, span ID, flags, and related fields per the propagator format. Use the same propagator in both producer and consumer to avoid mismatches in header names or encoding.

Brokers typically provide dedicated metadata areas:

| System | Place to carry context |
| --- | --- |
| Apache Kafka | Record headers |
| RabbitMQ / AMQP | Message properties or headers |
| Amazon SQS | Message attributes |
| Google Cloud Pub/Sub | Message attributes |
| Azure Service Bus | Application properties |

API names and metadata size limits differ across brokers. When using a client library, check how headers are written and read for your exact client version; do not embed trace context inside the business payload when the broker already offers a dedicated metadata area.

## 3. Creating Spans on the Producer Side

For a single message, the message-sending span can also serve as the message's creation context. The producer creates a span with kind **PRODUCER**, sets that span as the current context, and injects context into headers before publishing.

The Java example below uses a **Map<String, String>** as an intermediate carrier to illustrate the OpenTelemetry API. In production applications, replace the map with headers or message properties from Kafka, RabbitMQ, SQS, or the respective SDK.

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.context.propagation.TextMapSetter;
import io.opentelemetry.api.OpenTelemetry;

import java.util.HashMap;
import java.util.Map;

final class MessageTracing {
    private static final TextMapSetter<Map<String, String>> SETTER =
        (carrier, key, value) -> carrier.put(key, value);

    static void publishOrder(
        OpenTelemetry openTelemetry,
        Tracer tracer,
        Broker broker,
        String orderId
    ) throws Exception {
        TextMapPropagator propagator =
            openTelemetry.getPropagators().getTextMapPropagator();

        Map<String, String> headers = new HashMap<>();
        Span sendSpan = tracer.spanBuilder("send orders")
            .setSpanKind(SpanKind.PRODUCER)
            .startSpan();

        try (Scope scope = sendSpan.makeCurrent()) {
            sendSpan.setAttribute("messaging.destination.name", "orders");
            sendSpan.setAttribute("order.id", orderId);

            // Inject the current producer span into message metadata.
            propagator.inject(Context.current(), headers, SETTER);

            broker.publish(
                "orders",
                new Message(orderId, headers)
            );
        } catch (Exception exception) {
            sendSpan.recordException(exception);
            sendSpan.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            sendSpan.end();
        }
    }
}
~~~

**Broker** and **Message** in the snippet are illustrative interface types representing application adapters, not built-in OpenTelemetry classes. The key part is the sequence: create the producer span, make it current, inject into metadata, and only then send the message. If you inject before creating the send span, the message may carry the parent span's context instead of the send span's.

In the consumer example, **Message** is likewise an illustrative data type; **handleOrder** represents application business logic. When adapting to Kafka or RabbitMQ, the adapter must read the record/message's actual headers and expose them as a carrier usable by the propagator.

When sending multiple messages in a batch, each message may need its own creation context. Instrumentation can create a **create** span per message, inject its context into each message, then create a **send** span for the batch operation and link the send span to the creation spans. Using a single shared send span as context for all messages lets consumers trace back only to one shared point rather than distinguishing individual messages.

## 4. Extracting Context and Creating Spans on the Consumer Side

The consumer uses the same propagator to extract context from message metadata. For processing a single message, there are two ways to represent the relationship:

- **Parent-child:** the processing span sets the message creation context as its parent. This can suit single-message processing when there is no other active context to preserve.
- **Span link:** the processing span preserves the consumer's active context as parent (if any) and adds a link to the message creation context. This is the recommended default in OpenTelemetry semantic conventions.

Java example extracting context and creating a consumer span with a link:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.api.OpenTelemetry;

import java.util.Map;

final class OrderConsumerTracing {
    private static final TextMapGetter<Map<String, String>> GETTER =
        new TextMapGetter<>() {
            @Override
            public Iterable<String> keys(Map<String, String> carrier) {
                return carrier == null ? java.util.List.of() : carrier.keySet();
            }

            @Override
            public String get(Map<String, String> carrier, String key) {
                return carrier == null ? null : carrier.get(key);
            }
        };

    static void process(
        OpenTelemetry openTelemetry,
        Tracer tracer,
        Message message
    ) {
        TextMapPropagator propagator =
            openTelemetry.getPropagators().getTextMapPropagator();

        Context messageContext = propagator.extract(
            Context.root(),
            message.headers(),
            GETTER
        );
        SpanContext creationContext =
            Span.fromContext(messageContext).getSpanContext();

        var builder = tracer.spanBuilder("process orders")
            .setSpanKind(SpanKind.CONSUMER)
            .setAttribute("messaging.destination.name", "orders")
            .setAttribute("messaging.message.id", message.id());

        if (creationContext.isValid()) {
            builder.addLink(
                creationContext,
                Attributes.of(
                    AttributeKey.stringKey("messaging.message.id"),
                    message.id()
                )
            );
        }

        // Preserve an active callback/request span as the parent, if present.
        Span processSpan = builder.startSpan();
        try (Scope scope = processSpan.makeCurrent()) {
            handleOrder(message);
        } catch (RuntimeException exception) {
            processSpan.recordException(exception);
            processSpan.setAttribute("error.type", exception.getClass().getName());
            processSpan.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            processSpan.end();
        }
    }
}
~~~

In this example, **Context.root()** is used as the base context when extracting to avoid accidentally mixing message context with the running thread's context. The consumer span is created afterward without calling **setParent**; therefore OpenTelemetry uses the active context at span creation time as parent. If the callback is executing inside an HTTP span or another span, that relationship is preserved while the link shows which message triggered the processing work.

If an application processes exactly one message in a standalone worker with no ambient context to preserve, you can choose parent–child directly:

~~~java
Span processSpan = tracer.spanBuilder("process orders")
    .setSpanKind(SpanKind.CONSUMER)
    .setParent(messageContext)
    .addLink(creationContext)
    .startSpan();
~~~

Only use this pattern when the processing model and instrumentation explicitly establish the message creation context as the consumer span's parent. The link is still recorded to explicitly represent the message creation context per messaging conventions. Do not mechanically set message context as parent if the consumer executes within an important active request, callback, or workflow context.

## 5. When to Use Parent–Child vs. Span Links

Parent–child represents a direct hierarchical relationship. Every span has at most one parent, making this relationship fit a single message and a single processing branch with a clear origin. Producer and consumer share the same trace ID when the consumer uses creation context as parent.

A span link represents a causal relationship without forcing two spans into the same parent–child tree. A link can point to a span in another trace. A single consumer span can carry multiple links to multiple message producers while retaining its active context as parent.

| Scenario | Suitable relationship | Reason |
| --- | --- | --- |
| Single message processed in a standalone worker with no other parent | Can use parent–child | One origin and one processing operation |
| Consumer receives a message inside an HTTP server span callback | Keep HTTP span as parent and link to producer | Preserves both the request triggering the callback and the message causing the work |
| Consumer polls or processes a batch of multiple messages | Span links to each creation context | A single span cannot have multiple parents |
| One message processed by multiple independent consumers | Link or parent depending on single-message model | Avoids forcing consumer branches into a single timeline |
| Fan-in from multiple queues or producers | Span links | One aggregating operation has multiple input causes |
| Scheduled or long-delayed work | Span link is usually appropriate | Causal link exists without stretching a single parent–child trace |

Per messaging semantic conventions, process/receive spans should link to the creation context of every message they process. Only in the single-message case may a process span select the creation context as parent. If processing occurs under another active span, the default is to retain the active span as parent and link to the message context.

~~~text
Single message:

Producer span
     |
     | parent-child (optional)
     v
Consumer process span

Batch or ambient context:

HTTP / worker span ------ parent ------> Consumer batch span
                                             ^       ^
                                             |       |
                                       link to A   link to B
                                             |       |
                                       Producer A Producer B
~~~

Parent–child generally makes reading a simple trace straightforward within one trace view. Links describe more complex dependency graphs and can connect distinct traces. Avoid creating one giant span just to force every message under a long-lived trace; pick a structure that accurately reflects work boundaries and processing durations.

## 6. Handling Batches and Multiple Messages

A single Kafka poll or broker batch fetch can return multiple messages. Each message has its own creation context, yet the poll or batch operation has only one span. Therefore, the consumer creates one span for the batch and adds links to every valid message context.

Condensed example:

~~~java
var builder = tracer.spanBuilder("process orders batch")
    .setSpanKind(SpanKind.CONSUMER);

for (Message message : messages) {
    Context extracted = propagator.extract(
        Context.root(),
        message.headers(),
        GETTER
    );
    SpanContext messageContext =
        Span.fromContext(extracted).getSpanContext();

    if (messageContext.isValid()) {
        builder.addLink(
            messageContext,
            Attributes.of(
                AttributeKey.stringKey("messaging.message.id"),
                message.id()
            )
        );
    }
}

Span batchSpan = builder.startSpan();
try (Scope scope = batchSpan.makeCurrent()) {
    for (Message message : messages) {
        processOne(message);
    }
} finally {
    batchSpan.end();
}
~~~

Span links can carry attributes to identify related messages, such as message ID or partition/offset. Include only necessary attributes on links; do not copy payloads or sensitive data. Some translation paths or legacy Jaeger APIs may not preserve all link attributes; keep IDs needed for searching on the consumer span's own attributes as well. For large batches, link counts also increase span size, so impose bounds and consider batch sizing relative to processing capacity.

If each message in the batch has its own dedicated processing span, you can create one process span per message and link each span to its respective creation context. This increases detail at the cost of higher span volume. Choose the model based on diagnostic requirements, telemetry cost, and client library instrumentation capabilities.

## 7. Messaging Attributes That Help Read Traces

Beyond trace context, producer/consumer spans need attributes describing the messaging system and operation. Attribute names depend on semantic conventions and instrumentation versions; current messaging conventions may differ from legacy instrumentation attribute names.

Commonly useful attributes:

| Attribute | Example | Meaning |
| --- | --- | --- |
| **messaging.system.name** | kafka, rabbitmq, aws.sqs | Messaging system |
| **messaging.destination.name** | orders, payments | Queue or topic |
| **messaging.operation.name** | send, process, receive | Specific operation name |
| **messaging.operation.type** | send, process, receive | Operation category |
| **messaging.message.id** | msg-8f21 | Message identifier |
| **messaging.consumer.group.name** | order-workers | Consumer group |
| **messaging.destination.partition.id** | 4 | Partition if the system uses partitions |

Messaging operations are commonly modeled with distinct spans. **create** and **send** normally use kind **PRODUCER**; **receive** in pull models uses kind **CLIENT**; **process** in callbacks or handlers uses kind **CONSUMER**; **settle** for ack/nack uses kind **CLIENT**. Separating receive from process distinguishes time spent fetching messages from the broker from time spent executing business logic.

For Kafka, you can include system details such as topic, partition, offset, or consumer group per Kafka-specific semantic conventions. For RabbitMQ, exchange, routing key, and queue info can be useful. Record only values with diagnostic meaning; avoid using payloads, message contents, or personal identifiers as span names.

Messaging semantic conventions may evolve across instrumentation versions. Older versions emit attribute names like **messaging.system**; newer conventions may use **messaging.system.name**. When upgrading OpenTelemetry instrumentation, check which semantic convention version is emitted and configure transformations if querying systems depend on older names.

## 8. Retries, Redelivery, and Dead-Letter Queues

Message brokers may redeliver the same message after timeouts, consumer failures, or lost acknowledgments. Processing attempts need to be distinguished as separate executions while still preserving linkage to the original creation context.

One way to represent this:

- The producer creates the message and injects context once into message metadata.
- Each consumer processing attempt creates a new process span and links to the same message creation context.
- If the consumer retries internally, create separate spans or events per attempt to distinguish timing and outcome.
- When moving a message to a dead-letter queue, create a span for the forwarding operation and preserve the original context in the new message's metadata.

Do not overwrite the original trace context with a retry attempt's context unintentionally. If middleware creates a new retry span, it can mint a fresh context for forwarding while adding a link to the original context to retain both relationships. This separates the original trigger from retry or dead-letter actions.

When analyzing, check:

1. Did the producer span finish successfully or with an error when publishing?
2. Did the broker accept the message and preserve metadata?
3. Did the consumer extract valid trace context?
4. How many process spans were created for the same message ID?
5. Which attempt failed, which succeeded, and was the message moved to a dead-letter queue?
6. Did trace context remain intact after retries or queue transfers?

If the broker mints a new message on redelivery or dead-letter transfer, the message ID may change. Add non-sensitive business attributes or correlation IDs to aid investigation, without replacing trace context with a homegrown correlation ID.

## 9. Sampling and Broken Traces

Propagating context properly does not guarantee every span will appear in Jaeger. Head-based sampling may drop a trace right when the producer starts; trace flags carried in **traceparent** let downstream SDKs apply the corresponding sampling decision. If the producer does not record the trace, the consumer can continue the context yet Jaeger will still lack spans from the start of the flow.

When using span links across different traces, each trace's sampling decision can be independent. A link does not automatically force Jaeger to store the source or target trace. If requirements demand retaining error traces or critical message types, design SDK/Collector sampling accordingly and ensure the pipeline keeps enough data for tail sampling.

When the producer trace exists but the consumer trace is missing:

- Verify whether the consumer actually received the message.
- Verify whether the broker preserved the `traceparent` header.
- Verify whether the consumer uses the same propagator format as the producer.
- Check sampling flags and sampler configurations on both services.
- Check the consumer's OTLP exporter, and receivers/processors in the Jaeger/Collector pipeline.
- Verify whether the consumer span is created before processing or after context was already lost.

When the consumer span exists but fails to link to the producer, check span links in exported data and the extracted trace ID/span ID. If producer and consumer are instrumented with different SDKs or messaging libraries, verify both sides use compatible propagation mechanisms.

## 10. Reading Parents and Links in Jaeger

Jaeger v2 uses OpenTelemetry terminology for trace data. In the UI, open a trace and select a span to inspect attributes, events, Resource, and Links if the span declared any. A link can reference a span belonging to a different trace ID, so a link does not imply two spans reside in the same trace tree.

Jaeger has a historical reference model inherited from OpenTracing. When translating data, OpenTelemetry span links are represented as span references with the **FOLLOWS_FROM** relationship in the legacy Jaeger model. The Jaeger v2 UI uses the OpenTelemetry label **Links**; legacy APIs or storage may still surface reference terminology.

When reading a trace:

1. Open the producer trace and locate the message-sending span, destination, message ID, and publish timestamp.
2. Open the consumer trace or processing span and inspect its parent.
3. Check Links to find the trace ID/span ID of the message creation context.
4. Compare timestamps between the producer, message receipt, and process span to estimate broker queue wait time.
5. For batches, confirm the consumer span carries multiple links to the input messages.
6. For retries, compare process spans by message ID and attempt attributes if recorded by the application.

If the UI does not display links as expected, inspect OTLP payloads or Query API responses to check whether links were created and preserved through the pipeline. Processors may filter spans or transform data; exporters and storage must also support the trace model in use.

## 11. Diagnosing Common Propagation Errors

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Producer trace does not connect to consumer | Context was not injected into message | Inspect headers/metadata after publishing |
| Consumer starts a new trace with a different trace ID | Consumer failed to extract message context or created span without using extracted context | Check propagator, getter, and SpanBuilder initialization |
| Consumer span has the wrong parent | Thread's active context was mistakenly used as parent | Extract from `Context.root()` and choose parent/link per processing model |
| Batch links to only one producer | One parent or single shared context used for the entire batch | Create links to each message's creation context |
| Trace breaks after retry | Middleware drops headers or creates a new message omitting old metadata | Inspect headers on retry and dead-letter messages |
| Trace exists but consumer span is missing | Consumer did not process message, sampling dropped span, or exporter failed | Check consumer logs, sampler, OTLP exporter, and Collector |
| Links disappear after Collector | Processor filters spans/links or data gets transformed | Compare spans before/after pipeline and check exporter/storage |
| Duplicate producer/consumer spans appear | Auto-instrumentation and manual instrumentation both create spans for one operation | Assign responsibility to one instrumentation layer or configure exclusions |

When using the OpenTelemetry Java Agent, verify that the Kafka/RabbitMQ library in use has supported instrumentation and a compatible client version. If auto-instrumentation already injects/extracts context, do not add a second manual layer without verifying behavior, or you risk creating duplicate spans or overwriting headers.

## 12. Hands-On Exercise

Create two Java applications: **order-producer** and **order-consumer**. The producer receives an HTTP request, creates a span sending a message to the **orders** topic, and injects trace context into message headers. The consumer receives the message, extracts context, and creates a processing span. Use Jaeger v2 or the OpenTelemetry Collector to ingest traces over OTLP.

Run these scenarios:

1. Send a message and configure the consumer to use the message creation context as parent. Confirm producer and consumer reside in the same trace.
2. Switch the consumer to create a span keeping the active parent and adding a link to the producer. Confirm the link points to the message's creation context.
3. Send a batch of multiple messages with distinct creation contexts. Create one consumer batch span and add links to each message context.
4. Send a message inside an HTTP callback or workflow that already has an active span. Preserve the ambient span as parent and add a link to the message.
5. Simulate a consumer failure followed by a retry. Observe the process spans, message ID, and links back to the producer.
6. Route a message to a dead-letter queue and verify whether trace context is preserved in metadata.
7. Disable propagation on the consumer, then compare traces before and after to recognize signs of lost context.

The expected outcome is being able to explain why messages must carry their own trace context, inject/extract using the OpenTelemetry Java API, choose parent–child or span links according to the processing model, read batches and retries in Jaeger, and pinpoint the stage where producer–consumer correlation breaks.

## 13. References

- [OpenTelemetry – Semantic conventions for messaging spans](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/): context propagation, producer/consumer spans, links, and batching.
- [OpenTelemetry – Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/): how context is propagated across process and service boundaries.
- [W3C – Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` and `tracestate` formats used in propagation.
- [OpenTelemetry Java – TextMapPropagator](https://github.com/open-telemetry/opentelemetry-java/blob/main/context/src/main/java/io/opentelemetry/context/propagation/TextMapPropagator.java): API for injecting/extracting context into carriers.
- [OpenTelemetry – Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): SpanContext, parent, span links, and SpanBuilder.
- [Jaeger v2.23 – Terminology](https://www.jaegertracing.io/docs/2.23/architecture/terminology/): how Jaeger maps OpenTelemetry Links and Resource.
- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): sending OTLP traces and viewing data in the Jaeger UI.
