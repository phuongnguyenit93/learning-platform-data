# Measuring Message Sending, Receiving, and Processing

In Java/Spring Boot applications, messages often travel through a broker such as Kafka, RabbitMQ, or a JMS system. A request might produce a message in the checkout service, the message sits in a queue for some time, and then a consumer processes it in another service. To diagnose the entire flow, three distinct phases must be measured: **sending**, **receiving**, and **processing** messages.

OpenTelemetry provides the Tracing API, Context Propagation, and Metrics API to instrument these operations. A producer span describes sending the message; consumer spans describe receiving or processing it; trace context is injected into message headers on the sending side and extracted on the receiving side. Metrics add message counts, processing duration, and error rates. Designed properly, traces connect steps across services without manually embedding Trace IDs inside business payloads.

## 1. Three Phases of the Message Lifecycle

A message typically passes through the following phases:

~~~text
Producer service
    |
    | 1. send / publish
    v
Message broker
    |
    | 2. receive / poll
    v
Consumer service
    |
    | 3. process / handle
    v
Business operation
    |
    | 4. acknowledge / reject
    v
Broker
~~~

| Phase | Meaning | What to Observe |
|---|---|---|
| Send / publish | Producer sends message to destination | Send duration, broker acknowledgment result, destination |
| Receive / poll | Consumer fetches messages from broker | Number of messages received, batch size, wait or poll duration |
| Process / handle | Application executes work from payload | Processing duration, business outcome, exceptions |
| Settle / acknowledge | Consumer confirms, rejects, or requests redelivery | Ack/nack result, retries, and dead-lettering |

It is essential to separate the time a message spends in the broker from the time a consumer spends processing it. A message may be received quickly yet wait a long time before the handler runs; conversely, a handler may run slowly even when the broker delivers immediately. Merging these durations into a single metric obscures whether the bottleneck lies in the queue or the application.

### 1.1. Send Is Not Equal to Process

The producer usually only knows that the broker accepted or acknowledged the send operation. That does not prove the consumer processed it successfully. The consumer may run in another service, execute many seconds later, or retry multiple times.

Therefore, producer spans and consumer spans have independent lifecycles. They are linked via trace context carried in message headers. Do not keep the producer span open until the consumer finishes; the two operations can be separated by significant time and run in different processes.

### 1.2. Receive and Process Are Also Different Operations

With polling consumers, a single poll may return multiple messages. A receive span can describe fetching data from the broker or executing the poll. A process span describes the actual work performed on a single message or a batch.

If you only need to measure handler duration, create a process span around the handler. If you need to diagnose broker behavior, polling, and queue delivery, observe the receive operation separately according to client instrumentation capabilities.

## 2. Messaging Semantic Conventions

OpenTelemetry Semantic Conventions define common attributes so backends interpret telemetry uniformly across messaging systems. Exact attribute names can vary with the convention and instrumentation version in use; keep a single consistent convention set across your pipeline.

Common attributes:

| Attribute | Meaning | Example |
|---|---|---|
| `messaging.system` | Messaging system | `kafka`, `rabbitmq`, `jms` |
| `messaging.destination.name` | Queue, topic, or destination | `orders` |
| `messaging.operation.name` | Specific client operation name | `send`, `publish`, `poll` |
| `messaging.operation.type` | Operation category per convention | `send`, `receive`, `process`, `settle` |
| `messaging.consumer.group.name` | Consumer group | `checkout-workers` |
| `messaging.message.id` | Message identifier if available | ID assigned by broker or producer |
| `messaging.batch.message_count` | Number of messages in batch | `20` |

`messaging.system` and `messaging.destination.name` enable comparing traces across libraries. Do not use dynamic topic or queue names generated per request. If destinations are created per tenant or ID, consider normalization and data policies before emitting them into telemetry.

### 2.1. Naming Spans by Operation and Destination

Span names should indicate the operation and where the message is sent or processed, for example:

- `send orders`
- `receive orders`
- `process orders`
- `settle orders`

Exact naming must follow the Semantic Conventions version in use. The `messaging.operation.name` and `messaging.operation.type` attributes provide machine-readable semantics; do not rely solely on span names for classification.

### 2.2. SpanKind for Producer and Consumer

OpenTelemetry provides span kinds tailored to messaging:

- `SpanKind.PRODUCER`: message sending operation.
- `SpanKind.CONSUMER`: message receiving or processing operation.
- `SpanKind.INTERNAL`: other internal work within the service not directly representing a messaging operation.

Select SpanKind according to the operation's role. Do not assign `CLIENT` to every broker call if messaging semantic conventions require a producer or consumer span.

## 3. Propagating Trace Context Through Message Headers

HTTP typically passes trace context via `traceparent` and `tracestate` headers. In messaging, the producer must inject context into message headers and the consumer must extract context upon receipt.

OpenTelemetry uses `TextMapPropagator` for this. Retrieving the propagator from the configured `OpenTelemetry` instance spares the application from manually parsing `traceparent` strings.

~~~text
Producer
  |
  | Context.current()
  |    |
  |    +-- create producer span
  |    |
  |    +-- inject trace context
  v
Message headers
  |
  | traceparent / tracestate
  v
Broker
  |
  v
Consumer
  |
  | extract trace context
  |    |
  |    +-- create consumer/process span
  v
Cross-service linked trace
~~~

### 3.1. What Is a Carrier?

A carrier is the structure a propagator uses to read or write key-value pairs. In messaging, the carrier is typically message headers or broker metadata.

Examples in this lesson use `Map<String, String>` for simplicity. For Kafka, RabbitMQ, JMS, or a specific client, implement `TextMapSetter` and `TextMapGetter` matching the actual header types.

~~~java
import io.opentelemetry.context.propagation.TextMapSetter;
import io.opentelemetry.context.propagation.TextMapGetter;

import java.util.Collections;
import java.util.Map;

private static final TextMapSetter<Map<String, String>> SETTER =
    (carrier, key, value) -> carrier.put(key, value);

private static final TextMapGetter<Map<String, String>> GETTER =
    new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(Map<String, String> carrier) {
            return carrier == null
                ? Collections.emptyList()
                : carrier.keySet();
        }

        @Override
        public String get(Map<String, String> carrier, String key) {
            return carrier == null ? null : carrier.get(key);
        }
    };
~~~

The setter writes propagation fields into the carrier; the getter reads them from the carrier. The carrier must be created and attached to the message before sending. If the broker imposes header size limits or type restrictions, follow the broker's rules.

### 3.2. Using the Configured Propagator

Obtain the propagator from the same `OpenTelemetry` instance used to create spans:

~~~java
TextMapPropagator propagator =
    openTelemetry.getPropagators().getTextMapPropagator();
~~~

In systems using W3C Trace Context, the propagator must support `traceparent` and `tracestate`. Baggage can be propagated if configured and needed by the application, but never put secrets or personal data into baggage.

Do not invent custom trace headers like `x-my-trace-id` to replace standard propagation. If legacy headers exist, plan an explicit transition and avoid creating two conflicting context sources.

## 4. Instrumenting Message Sending

A producer span wraps the message send operation. The span should carry destination, messaging system, and operation type. Before sending, inject the Context containing the producer span into message headers so the consumer can continue the trace.

The example below assumes the sender returns a `CompletionStage`, meaning the broker confirms the send asynchronously:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapPropagator;

import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CompletionStage;

public class OrderPublisher {
    private final Tracer tracer;
    private final TextMapPropagator propagator;
    private final MessageSender sender;

    public OrderPublisher(
        OpenTelemetry openTelemetry,
        MessageSender sender
    ) {
        this.tracer = openTelemetry.getTracer("com.example.orders");
        this.propagator =
            openTelemetry.getPropagators().getTextMapPropagator();
        this.sender = sender;
    }

    public CompletionStage<SendResult> publish(Order order) {
        Map<String, String> headers = new HashMap<>();

        Span span = tracer.spanBuilder("send orders")
            .setSpanKind(SpanKind.PRODUCER)
            .setAttribute("messaging.system", "kafka")
            .setAttribute("messaging.destination.name", "orders")
            .setAttribute("messaging.operation.name", "send")
            .setAttribute("messaging.operation.type", "send")
            .startSpan();

        Context sendContext = Context.current().with(span);
        CompletionStage<SendResult> completion;

        try (Scope scope = sendContext.makeCurrent()) {
            propagator.inject(sendContext, headers, SETTER);
            completion = sender.send(order, headers);
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Message send failed");
            span.end();
            throw error;
        }

        return completion.whenComplete((result, error) -> {
            try (Scope scope = sendContext.makeCurrent()) {
                if (error != null) {
                    span.recordException(error);
                    span.setStatus(StatusCode.ERROR, "Broker send failed");
                }
            } finally {
                span.end();
            }
        });
    }
}
~~~

`MessageSender`, `Order`, and `SendResult` are illustrative types for a messaging client adapter. In a real application, replace them with the broker's producer API types.

Key steps:

1. Create a producer span with `SpanKind.PRODUCER`.
2. Set stable messaging attributes.
3. Create a Context containing the producer span.
4. Inject Context into message headers before sending.
5. Keep the span open until the async send finishes.
6. Record exception and `ERROR` status if the broker reports failure.
7. End the span exactly once when the send operation finishes.

### 4.1. Why Inject the Producer Span's Context?

If Context is injected before creating the producer span, the consumer receives the parent span's context instead of the send span. Injecting `sendContext` links the consumer process span to the specific send operation.

The producer span should end when the send is acknowledged or fails per the client's contract. Do not keep the span open until the consumer processes the message, since the consumer may run much later or retry.

### 4.2. Synchronous Message Sending

With a synchronous send API, you can end the span right after the send call returns or throws an exception, provided returning genuinely indicates the outcome of the send operation:

~~~java
Span span = tracer.spanBuilder("send orders")
    .setSpanKind(SpanKind.PRODUCER)
    .startSpan();

Context sendContext = Context.current().with(span);

try (Scope scope = sendContext.makeCurrent()) {
    propagator.inject(sendContext, headers, SETTER);
    sender.sendAndWait(order, headers);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR, "Message send failed");
    throw error;
} finally {
    span.end();
}
~~~

If the API merely confirms the message was placed into a local buffer and the broker ack arrives later, the span should track the broker's completion callback or future rather than measuring only the function call.

## 5. Instrumenting Message Receiving and Processing

Consumers typically have two moments worth observing:

- Receiving or polling messages from the broker.
- Starting payload processing inside the application handler.

For a single message, the consumer extracts trace context from headers and creates a process span whose parent is the extracted context.

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapPropagator;

public class OrderConsumer {
    private final Tracer tracer;
    private final TextMapPropagator propagator;
    private final OrderHandler handler;

    public OrderConsumer(
        OpenTelemetry openTelemetry,
        OrderHandler handler
    ) {
        this.tracer = openTelemetry.getTracer("com.example.orders");
        this.propagator =
            openTelemetry.getPropagators().getTextMapPropagator();
        this.handler = handler;
    }

    public void process(Message<Order> message) {
        Context extracted = propagator.extract(
            Context.root(),
            message.headers(),
            GETTER
        );

        Span span = tracer.spanBuilder("process orders")
            .setSpanKind(SpanKind.CONSUMER)
            .setParent(extracted)
            .setAttribute("messaging.system", "kafka")
            .setAttribute("messaging.destination.name", "orders")
            .setAttribute("messaging.operation.name", "process")
            .setAttribute("messaging.operation.type", "process")
            .setAttribute("messaging.message.id", message.id())
            .setAttribute("messaging.consumer.group.name", "checkout-workers")
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            handler.handle(message.payload());
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Message processing failed");
            throw error;
        } finally {
            span.end();
        }
    }
}
~~~

`Message<Order>` and `OrderHandler` are illustrative types. Real consumer adapters read headers and payloads from the broker's message object.

### 5.1. Extracting from Context.root()

Consumers frequently run on reused worker threads. Using `Context.root()` as the base context prevents accidentally inheriting an unrelated span left on that thread. The propagator then reads trace context from message headers.

If the message carries no valid trace context, the process span becomes a root span per `SpanBuilder` behavior with an invalid parent context. Never fabricate a fake Trace ID to fill the gap.

### 5.2. Keeping Context Active While the Handler Runs

Making the process span current via `makeCurrent()` ensures child spans, logs, and downstream calls inherit the right trace context.

When the handler invokes a database or HTTP client, auto instrumentation can create child spans. When the handler logs, logging integration can attach the process span's Trace ID and Span ID to log records.

The Scope must be closed after the handler finishes. For asynchronous processing, propagate Context to callbacks or end the span at the terminal stage; do not end the span right after registering the callback.

### 5.3. Creating a Receive Span Around Poll Operations

For polling consumers, you can create a receive span around the message-fetching call. This span measures how long the client waits for and receives data from the broker; payload handling is instrumented with separate process spans after polling completes.

~~~java
public List<Message<Order>> poll(Duration timeout) {
    Span span = tracer.spanBuilder("receive orders")
        .setSpanKind(SpanKind.CONSUMER)
        .setAttribute("messaging.system", "kafka")
        .setAttribute("messaging.destination.name", "orders")
        .setAttribute("messaging.operation.name", "poll")
        .setAttribute("messaging.operation.type", "receive")
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        List<Message<Order>> messages = receiver.poll(timeout);
        span.setAttribute("messaging.batch.message_count", messages.size());
        return messages;
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR, "Message receive failed");
        throw error;
    } finally {
        span.end();
    }
}
~~~

This snippet illustrates a poll API adapter. Process messages after the method returns so the receive span does not cover handler execution time. If broker instrumentation already creates a receive span for the same poll call, reuse that existing span and avoid adding another span with the same boundary.

## 6. Distinguishing Receive, Process, and Settle

Not all messaging clients expose identical receiving APIs. Some invoke a callback per incoming message; some poll in batches; some automatically ack after the handler finishes.

| Operation | When to Create a Span | Notes |
|---|---|---|
| `receive` | Wraps message fetch or poll operation | May return a batch or zero messages |
| `process` | Wraps payload-processing handler | Usually where business processing duration is measured |
| `settle` | Wraps ack, nack, or reject if separate visibility is needed | Can affect retries and redelivery |
| `send` | Wraps producer message send operation | Ends according to client send/ack result |

If receive is a long poll, the span can include broker wait time. This reflects the nature of receiving; do not treat it as business processing time.

If the framework automatically creates receive/process spans, do not add extra spans around the exact same boundaries just to duplicate data. Instead, add business spans around domain steps inside the handler.

## 7. Processing Messages in Batches

A single poll may return multiple messages originating from different producer traces. In that case, do not arbitrarily choose the first message's Context as the parent for the whole batch. The batch processing span can use **Span Links** to reference each message's producer span context.

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.SpanBuilder;
import io.opentelemetry.context.Context;

import java.util.ArrayList;
import java.util.List;

public void processBatch(List<Message<Order>> messages) {
    List<SpanContext> producerContexts = new ArrayList<>();

    for (Message<Order> message : messages) {
        Context extracted = propagator.extract(
            Context.root(),
            message.headers(),
            GETTER
        );

        SpanContext producerContext =
            Span.fromContext(extracted).getSpanContext();

        if (producerContext.isValid()) {
            producerContexts.add(producerContext);
        }
    }

    SpanBuilder builder = tracer.spanBuilder("process orders batch")
        .setSpanKind(SpanKind.CONSUMER)
        .setNoParent()
        .setAttribute("messaging.system", "kafka")
        .setAttribute("messaging.destination.name", "orders")
        .setAttribute("messaging.operation.name", "process")
        .setAttribute("messaging.operation.type", "process")
        .setAttribute("messaging.batch.message_count", messages.size());

    for (SpanContext producerContext : producerContexts) {
        builder.addLink(producerContext);
    }

    Span span = builder.startSpan();

    try (Scope scope = span.makeCurrent()) {
        for (Message<Order> message : messages) {
            handler.handle(message.payload());
        }
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR, "Batch processing failed");
        throw error;
    } finally {
        span.end();
    }
}
~~~

Span Links represent relationships to multiple producer contexts without forcing unrelated traces into a single parent-child tree. This is the appropriate choice for multi-source batches.

If you need to know which individual message in a batch failed, you can create a separate process span per message or record attributes/events at an appropriate level. A single batch span only reports the overall batch outcome.

### 7.1. When to Use Parent-Child vs. Links?

| Scenario | Suitable Model |
|---|---|
| A single message processed independently | Process span has parent from the message's context |
| A batch shares a single common producer context | Parent-child may be used if semantics and conventions fit |
| A batch contains messages from multiple traces | Use links to the producer contexts |
| Consumer processes messages on its own schedule without valid context | Create a root span for that processing run |
| Retrying the same message | Create a span for the new attempt; retain association with original context per propagation policy |

Links express relationships when a span depends on multiple traces or when parent-child fails to reflect the processing model. Do not attach millions of links to one span; bound batch sizes and linked contexts within SDK/backend limits.

## 8. Measuring Messaging Metrics

Tracing explains an individual send or processing execution. Metrics reveal system-wide trends: messages sent, messages processed, error rates, and processing duration.

Counters and Histograms can be created via the Metrics API:

~~~java
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;

public class MessagingMetrics {
    private final LongCounter sent;
    private final LongCounter received;
    private final LongCounter processed;
    private final LongCounter failed;
    private final DoubleHistogram sendDuration;
    private final DoubleHistogram receiveDuration;
    private final DoubleHistogram processingDuration;

    public MessagingMetrics(Meter meter) {
        sent = meter.counterBuilder("app.messaging.messages.sent")
            .setDescription("Number of messages sent by the application")
            .setUnit("{message}")
            .build();

        received = meter.counterBuilder("app.messaging.messages.received")
            .setDescription("Number of messages received by the application")
            .setUnit("{message}")
            .build();

        processed = meter.counterBuilder("app.messaging.messages.processed")
            .setDescription("Number of messages processed by the application")
            .setUnit("{message}")
            .build();

        failed = meter.counterBuilder("app.messaging.messages.failed")
            .setDescription("Number of message processing failures")
            .setUnit("{message}")
            .build();

        sendDuration = meter.histogramBuilder("app.messaging.send.duration")
            .setDescription("Message send duration")
            .setUnit("s")
            .build();

        receiveDuration = meter.histogramBuilder("app.messaging.receive.duration")
            .setDescription("Message receive or poll duration")
            .setUnit("s")
            .build();

        processingDuration = meter
            .histogramBuilder("app.messaging.process.duration")
            .setDescription("Message processing duration")
            .setUnit("s")
            .build();
    }

    public void recordSent(
        String system,
        String destination,
        long messageCount,
        double durationSeconds
    ) {
        Attributes dimensions = attributes(system, destination);
        sent.add(messageCount, dimensions);
        sendDuration.record(durationSeconds, dimensions);
    }

    public void recordReceived(
        String system,
        String destination,
        long messageCount,
        double pollDurationSeconds
    ) {
        Attributes dimensions = attributes(system, destination);
        received.add(messageCount, dimensions);
        receiveDuration.record(pollDurationSeconds, dimensions);
    }

    public void recordProcessed(
        String system,
        String destination,
        double durationSeconds
    ) {
        Attributes dimensions = attributes(system, destination);
        processed.add(1, dimensions);
        processingDuration.record(durationSeconds, dimensions);
    }

    public void recordFailed(
        String system,
        String destination,
        double durationSeconds
    ) {
        Attributes dimensions = attributes(system, destination);
        failed.add(1, dimensions);
        processingDuration.record(durationSeconds, dimensions);
    }

    private Attributes attributes(String system, String destination) {
        return Attributes.of(
            AttributeKey.stringKey("messaging.system"), system,
            AttributeKey.stringKey("messaging.destination.name"), destination
        );
    }
}
~~~

Metric names in the example are custom application metrics. If instrumentation or Semantic Conventions already supply equivalent standard metrics, prefer reusing them instead of creating duplicate metrics.

### 8.1. Measuring Duration at the Right Time

Measure processing duration using a monotonic clock such as `System.nanoTime()`:

~~~java
long startedAt = System.nanoTime();

try {
    handler.handle(message.payload());
    metrics.recordProcessed(
        "kafka",
        "orders",
        (System.nanoTime() - startedAt) / 1_000_000_000.0
    );
} catch (RuntimeException error) {
    metrics.recordFailed(
        "kafka",
        "orders",
        (System.nanoTime() - startedAt) / 1_000_000_000.0
    );
    throw error;
}
~~~

This example records duration for both successful and failed executions. If you want a histogram reflecting only successes, use a separate instrument or filter by a low-cardinality outcome attribute so data interpretation stays unambiguous.

For a poll returning a batch, `recordReceived()` accepts `messageCount` equal to the actual number of messages in the batch and records one sample into `receiveDuration` for the poll duration. For sending, `recordSent()` accepts the number of successfully sent messages and records duration per the producer API's confirmation result. If a single send call transmits multiple messages, pass the actual message count rather than counting API invocations alone.

### 8.2. Choosing Low-Cardinality Metric Dimensions

Use stable dimensions:

- `messaging.system`: `kafka`, `rabbitmq`, `jms`.
- `messaging.destination.name`: bounded set of topic/queue names.
- `messaging.operation.type`: `send`, `receive`, `process`.
- `messaging.consumer.group.name`: stable consumer group.
- `error.type`: normalized error category when classification is needed.

Never use message IDs, correlation IDs, user IDs, order IDs, or trace IDs as metric attributes. These values are nearly unique per message and can generate massive numbers of time series. Use traces/logs to investigate individual messages.

### 8.3. Measuring Queue Delay and Processing Duration Separately

If a message carries a creation or broker timestamp, you can measure the elapsed time from when the message was created/enqueued until the consumer starts processing it. Depending on system definitions, this is queue delay or delivery lag.

Processing duration measures from when the handler starts until it finishes. Together, these two metrics distinguish:

- Queue delay rising, processing duration stable: consumers may lack capacity or the broker is building a backlog.
- Queue delay stable, processing duration rising: handler logic or downstream dependencies are slowing down.
- Both rising: increased load or multi-layer degradation.

Only compare cross-machine timestamps when clocks are sufficiently synchronized. If timestamps are unreliable, prefer broker-provided lag metrics or monotonic measurements within the same process.

## 9. Retries, Redelivery, and Dead-Letter

A message may be delivered multiple times if the consumer fails, an ack times out, or the broker performs retries. Each handling pass is an attempt with its own duration and outcome.

You can record attributes or events identifying the attempt per convention/client metadata support. Do not put unbounded attempt numbers or message IDs into metric dimensions. In traces, `messaging.message.id` and attempt metadata may be recorded when helpful and allowed by data policies.

During retries:

- Create a new span for the new processing attempt.
- Record the exception and outcome of each attempt.
- Maintain message context propagation according to broker semantics.
- Distinguish transient failures from final failures leading to dead-lettering.
- Avoid keeping one span open across multiple retries separated by long intervals.

If the broker creates a new message for retry or dead-lettering, context propagation must be injected/extracted as supported by the broker/client. Never assume retried messages always preserve headers untouched.

## 10. Combining Messaging Spans with Business Spans

A consumer process span can enclose multiple business steps. If the handler has major stages, create child `INTERNAL` spans:

~~~text
process orders (CONSUMER)
    |
    +-- order.validate (INTERNAL)
    |
    +-- inventory.reserve (INTERNAL)
    |
    +-- payment.authorize (INTERNAL)
    |
    +-- order.persist (INTERNAL)
~~~

Technical spans such as JDBC or HTTP client calls sit beneath their corresponding business spans. The trace then shows both how the message was handled and which dependency slowed each step.

Do not create manual producer/consumer spans if the Java Agent or broker instrumentation already creates accurate spans for the same operation. Inspect span name, SpanKind, instrumentation scope, and parent relationships to verify where existing spans originate.

## 11. Security and Data Constraints

Message headers travel through the broker and may be persisted, replicated, or forwarded across multiple services. Inject only the configured propagation fields needed. Never use baggage to carry credentials, tokens, emails, or personal data.

Payloads and headers should not be logged or stored verbatim in spans. When message diagnostics are needed, prefer bounded metadata such as destination, operation, batch size, and outcome category.

Keep in mind:

- Do not put sensitive payloads into span attributes or logs.
- Do not use message IDs as metric labels.
- Do not write tokens or authorization metadata into custom headers.
- Bound the size and count of attributes/events.
- Maintain sampling and retention policies appropriate for trace data.
- Enforce proper access controls on log and trace backends.

Trace context is correlation metadata, not a message authentication mechanism. Consumers must still verify sender identity and payload validity using the broker's and application's security controls.

## 12. Testing Send, Receive, and Process Instrumentation

Tests should verify both trace context and business outcomes. Use SDK test exporters or a test broker to inspect emitted data.

Cases to test:

1. Producer creates a span with `SpanKind.PRODUCER`.
2. Message headers contain trace context after injection.
3. Consumer extracts the exact Trace ID and creates a process span.
4. Process span has the right parent or link matching the producer context.
5. Exceptions produce an exception event and `ERROR` status on the span.
6. Spans end once sending or handling completes.
7. Batches with multiple producer contexts use links rather than picking an arbitrary parent.
8. Sent/processed/failed metrics increment accurately.
9. Processing duration records both success and failure paths as defined.
10. Retries and redeliveries produce distinguishable attempt spans.

### 12.1. Verifying Propagation Through a Broker

An integration test can send a message through a test broker:

~~~text
Test producer
   |
   | inject trace context
   v
Test broker
   |
   | preserve headers
   v
Test consumer
   |
   | extract context
   v
In-memory span exporter
   |
   v
Assert trace_id and parent/link relationship
~~~

Tests must verify the broker neither drops nor alters propagation headers. If headers are renamed, type-converted, or stripped by middleware, the consumer will fail to link the trace.

### 12.2. Testing Error Paths and Ack

Test broker send rejections, handler exceptions, ack failures, and message redeliveries. Ensure each span represents the exact phase where failure occurred. If the handler succeeds yet ack fails, the process span may succeed while the settle operation fails; do not collapse both outcomes into a single ambiguous status.

## 13. Common Pitfalls

| Symptom | Possible Cause | Fix |
|---|---|---|
| Producer and consumer appear in different traces | Trace context not injected or extracted | Inspect propagator and message headers |
| Consumer has Trace ID but wrong parent | Context injected before creating producer span or extracted from wrong carrier | Inject producer span's Context and verify parent |
| Consumer logs lack Span ID | Process span not made current | Use Scope around handler |
| Send span ends too early | Async send API, yet span ended when function returned | End inside completion callback |
| Send span stays open very long | Waiting for consumer processing instead of broker send ack | Scope send boundary to producer API |
| Batch trace has an arbitrary parent | Picked context of first message | Use Span Links for multiple producer contexts |
| Processing duration is inflated | Includes queue wait time | Separate queue delay from handler duration |
| Messages counted multiple times | Retries/redeliveries not distinguished | Define whether metric counts sends, deliveries, or processings |
| Trace breaks after retry | Broker or app strips propagation headers | Check retry and dead-letter rules |
| Metric time series grow rapidly | Message ID or correlation ID used as attribute | Use only low-cardinality dimensions |
| Duplicate producer/consumer spans | Auto instrumentation and custom instrumentation wrap same operation | Pick one layer to own the operation span |
| Sampled flag set but trace missing | Exporter, Collector, or backend not storing traces | Inspect the full trace pipeline |

## 14. Messaging Instrumentation Checklist

- [ ] Identify broker, client library, and message consumption model in use.
- [ ] Distinguish send, receive, process, and settle.
- [ ] Use `SpanKind.PRODUCER` for send and `SpanKind.CONSUMER` for receive/process.
- [ ] Set `messaging.system`, `messaging.destination.name`, and operation attributes per convention.
- [ ] Inject trace context into message headers before sending.
- [ ] Extract trace context from headers upon receipt.
- [ ] Use extracted Context as parent when processing a single message.
- [ ] Use Span Links when a batch connects to multiple producer traces.
- [ ] Keep producer span open until the send operation completes per API.
- [ ] Keep process span open until the handler completes.
- [ ] Measure sent, processed, failed, and processing duration using metrics.
- [ ] Never put message ID or trace ID into metric attributes.
- [ ] Measure queue delay separately from processing duration.
- [ ] Distinguish retries, redeliveries, acks, and dead-letters.
- [ ] Verify propagation, parent/link relationships, and status on real traces.
- [ ] Avoid duplicate spans alongside auto instrumentation.
- [ ] Never record payloads or secrets in telemetry.

## Conclusion

Measuring message sending, receiving, and processing requires cleanly separating producer operations, consumer receives, and message processing. Producer spans describe sending and inject trace context into headers; consumers extract context to create process spans or attach links when handling batches from multiple traces. Metrics add counts, error rates, and processing duration, while queue delay must be measured separately to spot backlogs. By following messaging semantic conventions, maintaining proper Context, and avoiding duplicate spans with automatic instrumentation, traces capture message journeys across brokers and Java/Spring Boot services.
