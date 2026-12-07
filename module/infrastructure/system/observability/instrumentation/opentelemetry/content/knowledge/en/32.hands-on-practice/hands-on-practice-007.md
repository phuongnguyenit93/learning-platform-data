# Designing Trace Relationships for Messaging and Batch Processing

An HTTP request can finish before its downstream work completes. An application may publish a message to a broker, a consumer may process that message seconds or hours later, and another consumer may group multiple messages into a batch. If you only create a span for the HTTP request without propagating trace context through messages, the trace breaks at the messaging boundary. If a batch contains multiple messages yet the consumer arbitrarily picks one message as its parent, the causal relationships of the remaining messages are lost.

This hands-on lab builds a tracing model for an asynchronous ordering flow: the API receives requests and publishes messages, and a worker consumes either a single message or a batch, processes each item, and acknowledges results. We will inject and extract W3C Trace Context in message headers, use a remote parent for single-message processing, use span links for batches with multiple sources, and test these relationships with the OpenTelemetry Java SDK.

The goal is to design traces that accurately reflect causality. Parent-child is appropriate when an operation has a single clear parent; links are appropriate when an operation depends on multiple distinct spans or when a trace should not span across long message wait intervals.

## Practice Scenario

We build the flow:

1. `order-api` receives `POST /orders`.
2. The API creates a `PRODUCER` span for publishing `order.created`.
3. The producer injects trace context into message headers before sending to the broker.
4. `order-worker` receives the message.
5. When processing one message at a time, the consumer extracts context and creates a `CONSUMER` span with the producer span as its remote parent.
6. When the broker delivers a batch containing multiple messages, the consumer creates a batch `CONSUMER` span with no single parent and adds links to each message's producer `SpanContext`.
7. Per-item processing operations can be child spans of the batch span.
8. The consumer records the outcome and acknowledges or retries according to broker semantics.

~~~mermaid
flowchart TD
    A["HTTP POST /orders"] --> B["SERVER span"]
    B --> C["PRODUCER span: publish"]
    C --> D["Broker message headers"]
    D --> E["Single-message consumer"]
    D --> F["Batch consumer"]
    E --> G["CONSUMER span with remote parent"]
    F --> H["Batch CONSUMER span"]
    D -. "producer SpanContext" .-> H
    H --> I["Per-message processing spans"]
    G --> J["Acknowledge / retry"]
    I --> J
~~~

In this example, the broker can be Kafka, RabbitMQ, or another messaging system. The code uses `Map<String, String>` as the carrier to focus on propagation; in a real deployment, replace this carrier with the broker's message headers/metadata while keeping the same inject/extract principles.

## Preparing the Java Project

The example uses the OpenTelemetry API/SDK and `InMemorySpanExporter` to inspect spans in tests. Manage all OpenTelemetry artifacts with the same BOM and choose versions compatible with your project's JDK and Spring Boot version.

Illustrative Maven dependencies:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.opentelemetry</groupId>
      <artifactId>opentelemetry-bom</artifactId>
      <version>1.x.y</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-sdk</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-sdk-testing</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

`1.x.y` is a placeholder and must be replaced with the chosen version. If the application already uses the Java Agent or a Spring Boot starter that owns the OpenTelemetry SDK, do not manually create a second SDK/provider in production. Test harnesses may create an isolated SDK to verify manual instrumentation, whereas real agent testing requires running a separate JVM and collecting OTLP at a test receiver.

In Spring Boot, inject `OpenTelemetry` or `Tracer` via application configuration. Do not create a new `OpenTelemetrySdk` on every request. The SDK/provider is a shared component across the JVM lifecycle.

## Message and Carrier Model

Define a minimal message. This example uses a Java record (Java 16+); on older JDKs, replace the record with a DTO having corresponding constructor and accessors:

~~~java
record AppMessage(
    String id,
    String type,
    byte[] payload,
    Map<String, String> headers
) {}
~~~

`id` is the message identifier assigned by the broker or producer. Do not put payloads or credentials into trace context. Headers hold the required propagation fields, typically `traceparent` and optionally `tracestate`; baggage should only be forwarded if the application has an explicit allowlist.

Create getter/setter for the `Map` carrier:

~~~java
static final TextMapSetter<Map<String, String>> HEADER_SETTER =
    (carrier, key, value) -> carrier.put(key, value);

static final TextMapGetter<Map<String, String>> HEADER_GETTER =
    new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(Map<String, String> carrier) {
            return carrier.keySet();
        }

        @Override
        public String get(Map<String, String> carrier, String key) {
            return carrier.get(key);
        }
    };
~~~

Obtain the propagator configured in the SDK:

~~~java
TextMapPropagator propagator =
    openTelemetry.getPropagators().getTextMapPropagator();
~~~

In production, configure W3C Trace Context consistently across participating services. Do not copy all HTTP headers into messages blindly. Inject only permitted propagation fields; never forward `Authorization`, cookies, session tokens, or unrelated internal headers.

### Mapping Carriers to Spring Kafka

With Kafka, the actual carrier is `org.apache.kafka.common.header.Headers`. The setter adds UTF-8 values to headers; the getter reads the last header for a key. W3C `traceparent` and `tracestate` are single keys in the message:

~~~java
static final TextMapSetter<Headers> KAFKA_SETTER =
    (headers, key, value) ->
        headers.add(key, value.getBytes(StandardCharsets.UTF_8));

static final TextMapGetter<Headers> KAFKA_GETTER =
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
~~~

The producer injects into the `ProducerRecord` headers before sending:

~~~java
ProducerRecord<String, byte[]> record =
    new ProducerRecord<>("orders", orderId, payload);

propagator.inject(Context.current(), record.headers(), KAFKA_SETTER);
kafkaTemplate.send(record);
~~~

In production code, place the injection inside the producer span after calling `makeCurrent`. If `send` returns a `CompletableFuture` or uses a callback, end the producer span when the send completes, not immediately after the send call.

A single-record listener can extract directly:

~~~java
@KafkaListener(topics = "orders", groupId = "orders-worker-single")
void onOne(ConsumerRecord<String, byte[]> record) {
    Context extracted = propagator.extract(
        Context.root(), record.headers(), KAFKA_GETTER
    );
    processOneWithContext(extracted, record.value());
}
~~~

For a batch listener, configure the listener container factory with `setBatchListener(true)` and receive `List<ConsumerRecord<String, byte[]>>`. Extract context from each record and add valid `SpanContext`s as links on the batch span following the pattern in step 3. In the lab, you can run both a single listener and a batch listener under separate consumer groups for comparison; production must choose groups/modes per actual topology to avoid unintentionally processing the same message twice.

## Step 1: Creating a Producer Span and Injecting Context

The producer span wraps the message send operation. This span typically has kind `PRODUCER` and is a child of the current span if publishing originates from an HTTP request or another operation.

~~~java
void publishOrderCreated(
        Tracer tracer,
        TextMapPropagator propagator,
        Broker broker,
        String orderId) {

    Span span = tracer.spanBuilder("publish order.created")
        .setSpanKind(SpanKind.PRODUCER)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        Map<String, String> headers = new HashMap<>();
        propagator.inject(Context.current(), headers, HEADER_SETTER);

        AppMessage message = new AppMessage(
            UUID.randomUUID().toString(),
            "order.created",
            serialize(orderId),
            headers
        );

        broker.publish("orders", message);
        span.setAttribute("messaging.destination.name", "orders");
        span.setAttribute("messaging.operation.name", "publish");
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR, "message publish failed");
        throw error;
    } finally {
        span.end();
    }
}
~~~

`Broker` and `serialize` are abstractions for this lab. In a real application, await send completion according to client semantics. If the publish API returns a future/callback, do not end the span right after registering the callback; end it when the send succeeds or fails. When the callback runs on another thread, restore necessary context inside the callback without keeping `Scope` open on the original thread.

You can attach semantic attributes such as messaging system, destination, operation name/type, and message ID if defined by the active semantic convention version and permitted by data policy. Messaging attribute names have changed across semantic convention releases; verify the convention version used by your instrumentation. `message.id` can be useful in traces, but should never become a metric label.

### Inspecting Headers After Publish

After injecting, verify:

- `traceparent` exists and follows the W3C format.
- Its Trace ID matches the producer span's Trace ID.
- The Parent ID in the header matches the producer's Span ID.
- `tracestate` contains only policy-permitted contents.
- Baggage contains no tokens, PII, or unvalidated values.

Do not hardcode Trace ID/Span ID in tests. Retrieve IDs from the span created during that test run.

## Step 2: Consumer Processing a Single Message

For a single message with a clear producer context, the consumer extracts the context and uses it as a remote parent. The consumer span typically has kind `CONSUMER`.

~~~java
void consumeOne(
        Tracer tracer,
        TextMapPropagator propagator,
        AppMessage message) {

    Context extracted = propagator.extract(
        Context.root(),
        message.headers(),
        HEADER_GETTER
    );

    Span span = tracer.spanBuilder("process order.created")
        .setSpanKind(SpanKind.CONSUMER)
        .setParent(extracted)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("messaging.destination.name", "orders");
        span.setAttribute("messaging.operation.name", "process");
        processOrder(message);
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR, "message processing failed");
        throw error;
    } finally {
        span.end();
    }
}
~~~

Expected outcome:

- Consumer and producer share the same Trace ID.
- The consumer's Parent Span ID equals the producer's Span ID.
- The consumer span has kind `CONSUMER`.
- Processing errors are recorded per policy; the message is acknowledged only after meeting success conditions.

If a message lacks valid trace context, `extract` returns a context with no valid remote span. The consumer must still process the message normally and can start a new root span. Do not reject a message solely because trace headers are missing or malformed, unless the application enforces a dedicated security protocol requiring that header.

## Step 3: Consumer Receiving a Batch from Multiple Producers

A batch can contain messages created by many independent requests or traces. There is no single producer span that serves as the accurate parent for the entire batch.

If you pick the first message's context as the parent, the trace inaccurately implies that all other messages originated from the first producer. The remaining producers lose direct causal linkage to the consumer operation.

For batches, use a batch consumer span and add links to each producer `SpanContext`:

~~~java
void consumeBatch(
        Tracer tracer,
        TextMapPropagator propagator,
        List<AppMessage> messages) {

    List<SpanContext> producerContexts = messages.stream()
        .map(message -> propagator.extract(
            Context.root(),
            message.headers(),
            HEADER_GETTER
        ))
        .map(context -> Span.fromContext(context).getSpanContext())
        .filter(SpanContext::isValid)
        .collect(Collectors.toList());

    SpanBuilder builder = tracer.spanBuilder("process orders batch")
        .setSpanKind(SpanKind.CONSUMER)
        .setNoParent()
        .setAttribute("messaging.destination.name", "orders")
        .setAttribute("messaging.operation.name", "process")
        .setAttribute("messaging.batch.message_count", (long) messages.size());

    producerContexts.forEach(builder::addLink);

    Span batchSpan = builder.startSpan();
    try (Scope scope = batchSpan.makeCurrent()) {
        for (AppMessage message : messages) {
            processOrder(message);
        }
    } catch (RuntimeException error) {
        batchSpan.recordException(error);
        batchSpan.setStatus(StatusCode.ERROR, "batch processing failed");
        throw error;
    } finally {
        batchSpan.end();
    }
}
~~~

Key points:

- Extract each message from `Context.root()` so you do not accidentally use the polling thread's current context as the parent.
- Add links only from valid `SpanContext`s.
- Call `setNoParent()` so the batch span does not adopt one message as its sole parent.
- Add links before `startSpan()`.
- Keep batch sizes within designed bounds; do not create a single span with tens of thousands of links.

`messaging.batch.message_count` illustrates the attribute for the number of messages in a batch. Final key names should follow your system's semantic conventions version; if the convention does not define that key, use a custom attribute in the application's namespace.

### When Batches Are Large

Span links also have limits. The SDK enforces span limits on retained links; when a batch exceeds the limit, some links may be dropped. Choose one of these strategies:

1. Cap batch size at the broker/listener so the maximum number of links stays within budget.
2. Create a batch span describing the poll/flush and child spans per message; each child span links to its corresponding producer context.
3. Split the batch into smaller groups, each with its own span and links to the producers in that group.

Do not silently keep only the first message's link. If sampling or link capping is necessary, document the policy explicitly and test actual link counts in `SpanData`.

## Step 4: Creating Child Spans for Individual Messages in a Batch

The batch span describes the overall operation; child spans describe per-item outcomes. This is helpful when one message in a batch fails while others succeed.

~~~java
void processBatchItems(
        Tracer tracer,
        List<AppMessage> messages) {

    Span batch = tracer.spanBuilder("process orders batch")
        .setSpanKind(SpanKind.CONSUMER)
        .setNoParent()
        .startSpan();

    try (Scope scope = batch.makeCurrent()) {
        for (AppMessage message : messages) {
            Span item = tracer.spanBuilder("process order item")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();
            try (Scope itemScope = item.makeCurrent()) {
                item.setAttribute("app.message.type", message.type());
                processOrder(message);
            } catch (RuntimeException error) {
                item.recordException(error);
                item.setStatus(StatusCode.ERROR, "item processing failed");
                // Batch policy determines whether to continue or stop.
            } finally {
                item.end();
            }
        }
    } finally {
        batch.end();
    }
}
~~~

This snippet illustrates parent-child spans inside a batch. If you need to trace back to the specific producer for each item, create each item span with a link to its corresponding producer `SpanContext`, or use a dedicated message-processing span with a remote parent if messages are processed independently. Do not create two equivalent consumer spans for the same processing execution just to have both a parent and a link.

If a batch fails partially, determine the batch span's status according to the business contract: whether the batch is considered failed overall or only failed items are retried. Record success/failure counts using low-cardinality attributes; do not turn full message IDs into metric dimensions.

## Step 5: Retries and Redelivery

A message may be redelivered due to consumer crashes, timeouts, negative acknowledgements, or broker redelivery. Each processing attempt is a new operation with its own duration and outcome.

An understandable model:

- The producer span describes the initial publish.
- Consumer attempt spans describe each processing attempt.
- Retry/backoff does not require keeping a span open for the entire wait interval.
- Each attempt can use the remote producer context as its parent if you want all attempts to appear as branches of the original message.
- Or start a new trace per attempt and add links to the producer context or prior attempt if wait times are long or trace boundaries should remain separate.

Record attempt numbers as integer attributes in traces when needed for investigation; keep values bounded and standardized. Do not use message ID or attempt ID as metric labels.

Do not create a span stretching across hours while a message sits in a retry queue. That creates overly long traces, holds unnecessary state, and obscures broker wait time versus actual processing time.

## Step 6: Testing Parent and Link Relationships

In unit tests, use `InMemorySpanExporter` to capture finished spans:

~~~java
InMemorySpanExporter exporter = InMemorySpanExporter.create();
SdkTracerProvider provider = SdkTracerProvider.builder()
    .addSpanProcessor(SimpleSpanProcessor.create(exporter))
    .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(provider)
    .setPropagators(ContextPropagators.create(
        W3CTraceContextPropagator.getInstance()
    ))
    .build();

Tracer tracer = openTelemetry.getTracer("orders.messaging.test");
TextMapPropagator propagator =
    openTelemetry.getPropagators().getTextMapPropagator();
~~~

Close the provider and exporter in `@AfterEach`/`finally` to release resources. In small tests, `SimpleSpanProcessor` exports immediately when a span ends; production normally uses `BatchSpanProcessor`.

### Testing Producer and Single Consumer

Create a producer span, inject context into message headers, then invoke `consumeOne`. Retrieve both `SpanData` objects by name and verify:

~~~java
assertEquals(
    producerData.getSpanContext().getTraceId(),
    consumerData.getSpanContext().getTraceId()
);
assertEquals(
    producerData.getSpanContext().getSpanId(),
    consumerData.getParentSpanContext().getSpanId()
);
assertEquals(SpanKind.PRODUCER, producerData.getKind());
assertEquals(SpanKind.CONSUMER, consumerData.getKind());
~~~

Do not compare Span IDs against fixed literals. Look up spans by name/kind or hold the `SpanContext` from the test operation itself.

### Testing the Batch Consumer

Create three messages with three distinct producer spans, inject each context into headers, and invoke `consumeBatch`. Verify the batch span has no single parent and its links contain all producer contexts:

~~~java
assertFalse(batchData.getParentSpanContext().isValid());
assertEquals(3, batchData.getLinks().size());

Set<String> linkedSpanIds = batchData.getLinks().stream()
    .map(link -> link.getSpanContext().getSpanId())
    .collect(Collectors.toSet());

assertTrue(linkedSpanIds.contains(producerA.getSpanId()));
assertTrue(linkedSpanIds.contains(producerB.getSpanId()));
assertTrue(linkedSpanIds.contains(producerC.getSpanId()));
~~~

This test assumes the batch is smaller than the span link limit and every message carries a valid producer context. Add tests for missing headers, malformed `traceparent`, empty batches, and batches exceeding the link limit.

## Step 7: Testing Propagation in Integration Tests

Unit tests with a `Map` carrier only verify the propagator. Integration tests must run actual producers and consumers through a broker or test broker:

1. Start the test broker and Collector/test OTLP receiver if export verification is needed.
2. Run `order-api` with the target environment's Java Agent/SDK configuration.
3. Send an HTTP request that produces a message.
4. Wait for producer send completion and consumer message processing.
5. Collect spans at the test receiver or test backend.
6. Verify `server → producer → single consumer` has the proper parent chain.
7. Send multiple independent requests and let the consumer receive a batch.
8. Verify the batch span links to the producer spans rather than adopting a fake parent from the first message.
9. Trigger redelivery and confirm each attempt gets its own span.
10. Stop applications gracefully so exporters finish flushing before ending the test.

If the Java Agent already instruments the Kafka/RabbitMQ client or Spring messaging listener, inspect automatic spans before adding manual instrumentation. You may only need to add business spans or links at batch boundaries; do not recreate publish/receive/process spans already owned by the agent.

## Step 8: Handling Per-Message Errors and Acknowledgements

A batch can yield mixed outcomes. Trace design must help distinguish:

| Outcome | Item Span | Batch Span | Broker Action |
|---|---|---|---|
| All succeed | Item spans succeed | Completes normally | Acknowledge batch |
| One item fails, retried individually | Failed item records exception/error | Batch reflects partial failure per policy | Retry or requeue failed item |
| One item fails, batch rolls back | Failed item records exception/error | Batch ERROR | Do not acknowledge batch |
| Invalid message, sent to DLQ | Item records classified error | Batch reflects outcome per policy | Publish to DLQ and acknowledge per workflow |

Do not mark the entire batch successful if an element went unprocessed and the broker will retry. Conversely, if a single item failure does not fail the batch under system semantics, do not mechanically set the batch span to `ERROR`; record item and batch outcomes clearly.

Spans only observe operations; they do not govern transaction commits or acknowledgements. Acking must follow broker semantics and application transaction boundaries.

## Step 9: Attributes and Data to Retain

For producer, consumer, and batch spans, select useful, stable attributes:

| Group | Example | Notes |
|---|---|---|
| Messaging system | `messaging.system` | Standardized value per convention |
| Destination | `messaging.destination.name` | Topic/queue name |
| Operation | `messaging.operation.name` | `publish`, `process`, or operation per convention version |
| Batch size | `messaging.batch.message_count` | Message count, not a list of IDs |
| Consumer group | `messaging.consumer.group.name` | If applicable and supported by convention |
| Message ID | `messaging.message.id` or convention key | Only if permitted by policy; never as a metric label |
| Retry attempt | `app.messaging.retry.attempt` | Custom bounded integer attribute |

Verify key names and values against your system's semantic conventions version. Do not mix old and new keys without a migration plan.

Do not record:

- Full message payloads.
- Access tokens, cookies, API keys, or secrets.
- Emails, phone numbers, or unnecessary personal data.
- Uninspected full sets of broker headers.
- Message IDs in metric dimensions or span names.

For metrics, use bounded dimensions such as destination, operation, outcome, and consumer group if the number of groups is controlled. Use trace links to represent causality rather than creating a metric series per message.

## Step 10: Inspecting Results in the Backend

After testing, open traces and verify the topology:

**Single-message case**

- The HTTP server span is an ancestor of the producer span.
- The consumer span uses the producer span as its remote parent.
- A single Trace ID runs continuously across the trace.

**Batch case**

- Producer spans may belong to different Trace IDs.
- The batch consumer span links to every valid producer `SpanContext`.
- The batch span does not adopt any single producer as its parent.
- Per-message child spans can show granular processing inside the batch.

Backends may display links in a separate area from the parent-child tree. If the UI does not show links, check whether the OTLP receiver/exporter and backend preserve span links; inspect `SpanData` before export to separate instrumentation bugs from display limitations.

## Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Consumer starts a new trace ID for a single message | Header not injected/forwarded or extractor misreads carrier | Check `traceparent`, getter, and broker header mapping |
| Consumer parent is a poll loop span | Extracted using current context or code didn't set parent explicitly | Extract from `Context.root()` and set remote parent |
| Batch span attaches to the first message | Used one extracted context as parent for the whole batch | Create batch span with `setNoParent()` and `addLink` for each producer |
| Batch span has no links | Links added after `startSpan()` or contexts invalid | Extract first, filter valid `SpanContext`s, and add links before starting |
| Only some links appear | Batch exceeded span link limit or headers missing | Check SDK `SpanLimits`, batch size, and dropped links |
| Trace breaks on retry | Retry worker drops context or message headers mutated | Preserve original context or link explicitly to each attempt |
| Publish span ends too early | Span ended right after registering async send | End span when send future/callback completes |
| Duplicate producer/consumer spans | Java Agent and custom instrumentation both instrument | Pick one owner for messaging operations |
| Batch reports success despite item error | Batch status does not reflect partial failure | Define batch contract and record per-item outcomes |
| Trace payload contains sensitive data | Body recorded or all headers forwarded | Redact at source; allowlist baggage and attributes |
| Backend does not show links | Backend/UI lacks support or pipeline strips links | Inspect `SpanData` before export, then check OTLP/backend |

## Acceptance Criteria

- Producer span has kind `PRODUCER` and covers the publish operation.
- Context is injected into message headers before sending.
- Single-message consumer extracts context and uses the proper remote parent.
- Batch consumer does not choose one message as the parent for the entire batch.
- Batch span links to all valid producer contexts within configured limits.
- Links are added before the span starts.
- Batch size and link limits are designed, measured, and tested.
- Retries/redeliveries have separate operation spans with clear relationships to the original message.
- Exceptions, partial failures, and acknowledgements reflect business semantics accurately.
- Java Agent and manual instrumentation do not create duplicate spans.
- No payloads, secrets, or PII are recorded in attributes or baggage.
- Metrics use only dimensions with controlled cardinality.
- Unit tests verify parent IDs and linked `SpanContext`s; integration tests verify broker propagation.

## References

- OpenTelemetry messaging semantic conventions: https://opentelemetry.io/docs/specs/semconv/messaging/
- OpenTelemetry Java instrumentation: https://opentelemetry.io/docs/languages/java/instrumentation/
- OpenTelemetry context propagation: https://opentelemetry.io/docs/concepts/context-propagation/
- OpenTelemetry trace API and links: https://opentelemetry.io/docs/specs/otel/trace/api/

This practice establishes two clear relationship models: when a single message has one primary causal source, the consumer uses a remote parent; when a batch has multiple sources, the batch span uses links to preserve every relationship without assigning an inaccurate parent. Combining producer/consumer spans, batch links, retry attempts, and `SpanData` tests ensures traces accurately reflect both asynchronous flows and batch processing in Java/Spring Boot systems.
