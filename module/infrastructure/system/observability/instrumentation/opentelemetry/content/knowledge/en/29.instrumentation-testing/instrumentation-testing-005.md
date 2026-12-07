# Testing Context Propagation Across HTTP, RPC, and Messaging

Trace context enables services to link spans into a single trace throughout a request. When a Java/Spring Boot application calls an HTTP API, performs an RPC, or sends a message through a broker, context must be injected into protocol metadata and extracted on the receiving side. If one hop fails to transmit `traceparent` properly or context is lost across thread transitions, the trace can split into disconnected fragments even though every service still creates its own spans.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Java/Spring Boot applications use OpenTelemetry to trace requests across services. This lesson covers testing propagation over HTTP, gRPC/RPC, and messaging; verifying parent-child links, baggage, and sampling flags; testing asynchronous boundaries, message batches, retries, and dead-letter flows; and distinguishing propagation failures from instrumentation or sampling issues.

## 1. How does context propagation connect spans?

A trace consists of multiple spans sharing a `trace_id`. Each span has its own `span_id` and may reference a parent span. When service A calls service B, the client span in A is typically the parent of the server span in B. Service B then creates child spans for database, RPC, or internal work.

```mermaid
flowchart LR
    A[Service A: SERVER span] --> B[Service A: CLIENT span]
    B -->|trace context in headers| C[Service B: SERVER span]
    C --> D[Service B: INTERNAL span]
    C --> E[Service B: CLIENT span]
    E -->|trace context in headers| F[Service C: SERVER span]
```

Propagation does not send the entire span over the network. It carries the information needed for the next service to continue the trace, typically consisting of the trace ID, caller's span ID, trace flags, and tracestate. The receiving service uses that context as the parent when starting a new span.

If context is not propagated, the receiving service usually starts a new root trace. If context is replaced by another trace, the backend displays separate traces instead of a unified request flow.

## 2. W3C Trace Context and Baggage

W3C Trace Context is the standard propagation format. The two primary HTTP headers are:

| Header | Purpose |
|---|---|
| `traceparent` | Carries version, trace ID, parent span ID, and trace flags |
| `tracestate` | Carries vendor-specific tracing state in W3C format |

A conceptual `traceparent` looks like:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Where:

- `00` is the version.
- The next 32 characters are the trace ID.
- The next 16 characters are the parent span ID.
- `01` in trace flags indicates the sampled flag is enabled.

When service B creates its server span, B's new span ID becomes the parent span ID forwarded to service C. The trace ID stays constant throughout the trace.

**Baggage** is a set of key/value pairs propagated alongside context. It can carry classification metadata such as tenant tier or rollout cohort if permitted by policy. Baggage does not replace span attributes and should not contain passwords, tokens, emails, or personal data. Every hop receiving baggage must treat it as untrusted input requiring validation.

## 3. Configuring propagators in OpenTelemetry Java

The Java SDK uses `ContextPropagators` and `TextMapPropagator` to inject/extract context across each protocol's carrier. For W3C Trace Context and Baggage, configure them as follows:

```java
ContextPropagators propagators = ContextPropagators.create(
    TextMapPropagator.composite(
        W3CTraceContextPropagator.getInstance(),
        W3CBaggagePropagator.getInstance()
    )
);

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setPropagators(propagators)
    .build();
```

This example illustrates propagator configuration; `tracerProvider` and `meterProvider` are created according to the application's SDK setup. With the Java agent or Spring Boot starter, propagators are usually configured via autoconfigure and environment/property settings. Check the effective configuration, such as `OTEL_PROPAGATORS`, rather than instantiating a separate SDK unused by the application.

Do not manually parse or concatenate `traceparent` strings in business code. Use OpenTelemetry's propagators to handle validation, versioning, and formatting rules.

## 4. HTTP: injecting context on the client and extracting on the server

Automatic HTTP instrumentation typically handles propagation for supported libraries. If the application uses a custom HTTP client or transport not covered by auto-instrumentation, inject context into headers before sending and extract it on the server.

### 4.1. Injecting context into HTTP headers

Example using `Map<String, String>` as the carrier:

```java
private static final TextMapSetter<Map<String, String>> HEADER_SETTER =
    (carrier, key, value) -> carrier.put(key, value);

void callRemoteService(HttpRequest request) {
    Map<String, String> headers = new HashMap<>();

    TextMapPropagator propagator =
        openTelemetry.getPropagators().getTextMapPropagator();
    propagator.inject(Context.current(), headers, HEADER_SETTER);

    sendRequest(request, headers);
}
```

In this example, `Context.current()` holds the active span at the caller. The propagator writes the appropriate headers into the carrier. Real HTTP clients can use `HttpRequest.Builder.header(...)`, an Apache HttpClient interceptor, an OkHttp interceptor, or a Spring `ClientHttpRequestInterceptor` to write headers onto the request.

### 4.2. Extracting context on the server

The server reads headers and creates a span using the extracted context:

```java
private static final TextMapGetter<Map<String, String>> HEADER_GETTER =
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

void handleRequest(Map<String, String> headers) {
    TextMapPropagator propagator =
        openTelemetry.getPropagators().getTextMapPropagator();
    Context parent = propagator.extract(Context.root(), headers, HEADER_GETTER);

    Span span = tracer.spanBuilder("POST /orders/{orderId}")
        .setParent(parent)
        .setSpanKind(SpanKind.SERVER)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        processOrder();
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}
```

The carrier getter must handle keys according to protocol rules. HTTP header names are case-insensitive; if using a custom `Map`, normalize keys or use a case-insensitive map. With an already auto-instrumented server framework, do not manually create another server span for the same request, as that causes duplicate spans. The snippet above is for custom transports or to illustrate the mechanism.

If no valid context is present, the propagator returns a context without a remote span parent; the server span becomes a root per builder configuration. Never fabricate a parent from an unvalidated trace ID or from query parameters.

## 5. Testing HTTP propagation

A propagation test should verify trace/span relationships, not merely that a header exists.

Testing steps:

1. Create a parent span in service A and make it current.
2. Inject context into a simulated headers carrier.
3. Verify the carrier contains a valid `traceparent`.
4. Extract context from the carrier on service B's side.
5. Create a server span with the extracted context.
6. End both spans and read data from the in-memory exporter.
7. Verify both spans share the same trace ID and the server span's parent span ID equals the injected client/parent span ID.

Inject/extract example:

```java
Map<String, String> headers = new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
TextMapPropagator propagator = openTelemetry.getPropagators().getTextMapPropagator();

try (Scope ignored = parentSpan.makeCurrent()) {
    propagator.inject(Context.current(), headers, HEADER_SETTER);
}

Context extracted = propagator.extract(Context.root(), headers, HEADER_GETTER);
SpanContext remote = Span.fromContext(extracted).getSpanContext();

assertTrue(remote.isValid());
assertEquals(parentSpan.getSpanContext().getTraceId(), remote.getTraceId());
assertEquals(parentSpan.getSpanContext().getSpanId(), remote.getSpanId());
```

This checks the propagator directly. Full integration tests also need to run through real HTTP client/server instrumentation to prove interceptors/filters attach to the right carrier. Use an in-memory exporter or test instrumentation to verify `SpanData` and parent-child relationships.

## 6. Essential HTTP test cases

| Case | Expected outcome |
|---|---|
| Valid `traceparent` present | Server span continues trace ID and references remote parent |
| Missing `traceparent` | Server starts a new trace per active sampler |
| Malformed `traceparent` | Request does not crash; invalid context is ignored per propagator |
| `tracestate` present | Valid state is extracted and propagated per W3C rules |
| Allowlisted baggage present | Key/value is forwarded to receiving service |
| Baggage contains disallowed key | Ingress policy strips or ignores that key |
| Proxy forwards request | Required propagation headers still reach upstream |
| HTTP request retries | Each attempt has clear span/context behavior; no random parent |
| Async HTTP client | Caller context is preserved across callbacks/completion stages |

Also test proxies stripping headers, changing casing, or enforcing size limits. Do not assume every gateway forwards all headers.

## 7. RPC/gRPC: propagation via metadata

gRPC typically carries context in request metadata. OpenTelemetry Java gRPC instrumentation can automatically inject/extract context via client/server interceptors. For custom RPC frameworks, use `TextMapPropagator` and a metadata carrier.

Skeleton example using gRPC `Metadata`:

```java
private static final TextMapSetter<Metadata> METADATA_SETTER =
    (carrier, key, value) -> {
        Metadata.Key<String> metadataKey = Metadata.Key.of(
            key.toLowerCase(Locale.ROOT),
            Metadata.ASCII_STRING_MARSHALLER
        );
        carrier.put(metadataKey, value);
    };

private static final TextMapGetter<Metadata> METADATA_GETTER =
    new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(Metadata carrier) {
            return carrier.keys();
        }

        @Override
        public String get(Metadata carrier, String key) {
            Metadata.Key<String> metadataKey = Metadata.Key.of(
                key.toLowerCase(Locale.ROOT),
                Metadata.ASCII_STRING_MARSHALLER
            );
            return carrier.get(metadataKey);
        }
    };
```

The client interceptor injects context into metadata before calling the RPC. The server interceptor extracts metadata and sets the context as parent for the server span. Verify metadata key formats, ASCII/binary metadata rules, and gRPC metadata size limits. W3C headers like `traceparent`, `tracestate`, and `baggage` are text metadata; do not convert them into binary metadata.

### 7.1. Client and server spans

For a typical RPC:

- The client creates a `SpanKind.CLIENT` span in the calling service.
- The client injects current context into RPC metadata.
- The server extracts context and creates a `SpanKind.SERVER` span.
- The server span becomes the parent of server-side internal/database spans.

If both sides are already covered by gRPC auto-instrumentation, do not add manual interceptors again if they produce duplicate spans or inject/extract twice. Inspect traces with an in-memory exporter or backend to confirm there is only one client/server span pair per RPC.

### 7.2. RPC streaming

For client/server streaming or bidirectional streaming, context is typically established when opening the RPC stream. Individual messages within the stream do not necessarily need a new trace or header injection per message. If each message is an independent unit of work, clearly define message-level spans/links and avoid creating excessive spans for tiny chunks with no operational value.

Test cancellation, deadline exceeded, and stream retries. The span ends when the RPC lifecycle finishes, not merely when the method opening the stream returns.

## 8. Testing RPC propagation

RPC tests should run through real interceptors with an in-process gRPC server/channel or equivalent test transport:

1. Create a server and channel in the same test process.
2. Register client/server tracing interceptors.
3. Start a parent span before invoking the stub.
4. Make the RPC call and have the server create a child span.
5. Collect `SpanData` via an in-memory exporter.
6. Verify client/server spans share the same trace ID.
7. Verify the server span's parent ID points to the client span ID.
8. Test errors, deadlines, cancellation, and metadata propagation.

If a test only calls the propagator against a `Metadata` object, it only verifies serialization/extraction. It does not prove interceptors are wired properly into the application's channel/server.

## 9. Messaging: context travels in message headers/properties

Message brokers such as Kafka, RabbitMQ, or JMS do not carry context in HTTP headers. Context is written into message metadata/headers when the producer sends, then the consumer reads metadata and extracts context before processing.

```mermaid
flowchart TD
    A[Producer operation span] --> B[Inject trace context into message headers]
    B --> C[Broker stores message]
    C --> D[Consumer extracts context]
    D --> E[Consumer/process span]
    E --> F[Downstream operation]
```

The message body should hold business data. Trace context belongs in message headers/properties so telemetry metadata is not mixed into business schemas and payload contracts remain unchanged.

### 9.1. Producer side

Before publishing, the producer creates an appropriate span, injects current context into message headers, and sends the message:

```java
Map<String, String> headers = new HashMap<>();
TextMapPropagator propagator = openTelemetry.getPropagators().getTextMapPropagator();

Span producerSpan = tracer.spanBuilder("orders publish")
    .setSpanKind(SpanKind.PRODUCER)
    .startSpan();

try (Scope scope = producerSpan.makeCurrent()) {
    propagator.inject(Context.current(), headers, HEADER_SETTER);
    broker.send(new Message(payload, headers));
} catch (RuntimeException error) {
    producerSpan.recordException(error);
    producerSpan.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    producerSpan.end();
}
```

This snippet is a conceptual example. In Kafka, RabbitMQ, or JMS, replace `Map` with the corresponding header API and ensure injection occurs before the message is serialized/sent.

### 9.2. Consumer side

The consumer extracts context from headers and creates a span for receiving/processing:

```java
Context parent = propagator.extract(
    Context.root(),
    message.headers(),
    HEADER_GETTER
);

Span consumerSpan = tracer.spanBuilder("orders process")
    .setParent(parent)
    .setSpanKind(SpanKind.CONSUMER)
    .startSpan();

try (Scope scope = consumerSpan.makeCurrent()) {
    process(message.body());
} catch (RuntimeException error) {
    consumerSpan.recordException(error);
    consumerSpan.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    consumerSpan.end();
}
```

If the broker client is already auto-instrumented, the consumer span and context extraction may already be generated automatically. Do not add a manual consumer span for the same processing operation if it creates two spans with the same role.

## 10. Message batches and span links

A consumer may receive multiple messages in a batch. Each message can carry context from a different trace. Picking one message as the parent for the entire batch will misattribute the remaining messages' relationships.

For a batch containing multiple independent trace contexts, an appropriate representation is to start a new processing span and add links to the source span contexts:

```java
SpanBuilder builder = tracer.spanBuilder("orders batch process")
    .setNoParent()
    .setSpanKind(SpanKind.CONSUMER);

for (Message message : batch) {
    Context extracted = propagator.extract(
        Context.root(), message.headers(), HEADER_GETTER
    );
    SpanContext source = Span.fromContext(extracted).getSpanContext();
    if (source.isValid()) {
        builder.addLink(source);
    }
}

Span batchSpan = builder.startSpan();
try (Scope scope = batchSpan.makeCurrent()) {
    processBatch(batch);
} finally {
    batchSpan.end();
}
```

Links express the relationship between the batch operation and the message traces without pretending the whole batch shares a single parent. For a single message, parent-child may fit; for batches, fan-in, or fan-out, choose semantics matching the processing model and active semantic conventions.

## 11. Testing messaging propagation

Tests must verify both the header carrier and broker lifecycle:

1. Producer creates a span and injects context into message headers.
2. Serialize the message in the broker client's real format.
3. Send through a test broker or appropriate embedded/in-memory broker.
4. Consumer receives the message and extracts context from headers after deserialization.
5. Consumer creates a processing span or span links.
6. Verify trace ID, parent ID, or links in `SpanData`.
7. Verify headers are not stripped by serializers, middleware, or broker plugins.

Important cases:

- Messages with valid context headers.
- Legacy messages without propagation headers.
- Corrupted headers or unsupported header value types.
- Consumer receiving a batch spanning multiple trace IDs.
- Message retries or redelivery.
- Messages routed to a dead-letter queue (DLQ).
- Producer and consumer running in separate processes.
- Consumer processing a message asynchronously after the receive callback finishes.

For retries/redelivery, deciding whether to create a span per attempt or keep one long operation span must reflect broker and consumer semantics. Do not overwrite a message's original context with an unrelated context when re-publishing.

## 12. Context propagation across asynchronous boundaries

Even when headers are injected/extracted properly, context can still be lost inside a process when work switches threads. Java's `Context.current()` is bound to the current execution context; do not assume every executor or callback transfers context automatically.

You can capture context and wrap the task:

```java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    Span span = tracer.spanBuilder("async task")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();
    try (Scope scope = span.makeCurrent()) {
        performAsyncWork();
    } finally {
        span.end();
    }
}));
```

With `CompletableFuture`, custom executors, `@Async`, or Reactor, use instrumentation/context integration compatible with the framework. Never store a request's `Context` in a singleton field; concurrent requests can overwrite each other's context or leak context across users.

### 12.1. Testing context leakage

Test two concurrent requests with different trace IDs. Each async task must continue the exact trace of the request that spawned it. If task A appears under trace B, context may be stored in mutable shared state or not attached/detached properly.

Also test thread reuse in pools: when a task finishes, it must restore the previous context. Use `try (Scope scope = context.makeCurrent())` so the scope closes even if an exception occurs.

## 13. Sampling and trace flags across protocols

W3C `traceparent` carries trace flags, where the sampled bit serves as a signal to downstream services. With parent-based sampling, the parent's decision can determine whether child spans are created/exported.

Verify:

- Client and server use compatible propagators.
- Sampled flag is preserved across inject/extract.
- SDK sampler does not accidentally start a new trace or ignore the parent.
- Tail sampling in the Collector receives all spans and uses trace-aware routing.
- Message consumers handle sampled/unsampled traces according to the intended policy.

Trace flags are not a security mechanism and do not guarantee the backend stores the trace. If SDK head sampling drops a trace, spans may not be exported. If Collector tail sampling drops a trace after receiving it, the receiver may have accepted the spans yet the backend still has no final trace.

Do not force the sampled flag to `01` just to make traces show up. Sampling must be governed by samplers/policies accounting for throughput and cost.

## 14. Baggage propagation and trust boundaries

Baggage can propagate across HTTP, RPC, and message headers. Any hop may receive key/value pairs from a client or service that is not fully trusted.

Principles:

- Propagate only allowlisted keys.
- Never put passwords, tokens, cookies, emails, or personal data into baggage.
- Limit total baggage size and entry count.
- Strip or sanitize baggage at ingress if arriving from external clients.
- Do not use baggage as an authorization or tenant isolation mechanism.
- Do not automatically copy all baggage entries into span/metric attributes.

If a gateway receives baggage from the Internet, it should inspect and filter it before forwarding to internal services. Collector redaction cannot stop baggage that has already traversed services ahead of the Collector.

## 15. Testing propagation in Java with an in-memory exporter

In tests, use `InMemorySpanExporter` to collect finished spans and verify relationships. Setup skeleton:

```java
InMemorySpanExporter exporter = InMemorySpanExporter.create();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .addSpanProcessor(SimpleSpanProcessor.create(exporter))
    .setSampler(Sampler.alwaysOn())
    .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setPropagators(ContextPropagators.create(
        TextMapPropagator.composite(
            W3CTraceContextPropagator.getInstance(),
            W3CBaggagePropagator.getInstance()
        )
    ))
    .build();
```

Testing exporter classes normally reside in the OpenTelemetry SDK testing artifact; use them only in test scope. If testing metrics concurrently, create a separate `MeterProvider`/test reader or attach the appropriate provider to the SDK builder.

After running requests, read `exporter.getFinishedSpanItems()` and verify:

- Parent and child share the same trace ID.
- Child's `parentSpanId` matches the parent's span ID.
- Span kind matches client/server/producer/consumer.
- Required baggage or attributes are present without forbidden data.
- No duplicate spans exist due to auto-instrumentation and manual instrumentation both firing.

## 16. Protocol test matrix

| Protocol/flow | Injection point | Extraction point | Evidence to verify |
|---|---|---|---|
| HTTP client → server | Request headers | Server request headers | Client/server spans share trace ID; parent ID is accurate |
| gRPC client → server | RPC metadata | Server metadata | Interceptors run and metadata is preserved |
| Producer → broker → consumer | Message headers/properties | Consumer message headers/properties | Context survives serialize/deserialize |
| Batch consumer | Each message header | Extract per message | Consumer span has links to each source context |
| In-process async task | Capture current `Context` | Wrap/attach task | Task continues right trace, no cross-request leak |
| Retry/DLQ | Original context in message | Consumer/re-publisher | Attempt/retry relationship is clearly represented |

Each protocol should have unit tests for the propagator carrier and integration tests over the real transport. Unit tests prove inject/extract; integration tests prove interceptors, middleware, broker headers, and runtime configuration are wired properly.

## 17. Troubleshooting broken traces

| Symptom | Possible cause | Fix |
|---|---|---|
| Each service creates a different trace ID | Header stripped or missing inject/extract | Check `traceparent` at each hop |
| Server span is root | No valid context or server does not extract | Check middleware/interceptors and carrier getter |
| HTTP works but gRPC breaks | Missing metadata interceptor or wrong key | Check client/server interceptors and gRPC metadata |
| Producer and consumer have separate traces | Context missing from message headers or lost in serialization | Check message carrier and broker integration |
| Batch trace has wrong parent | Picked one message as parent for multiple sources | Use links for multiple source contexts |
| Async spans do not belong to request | Context not transferred across executor/reactive boundary | Use compatible Context wrapping/instrumentation |
| Trace has ID but missing in backend | Sampling or export pipeline dropped trace | Check SDK sampler and Collector tail sampling |
| Baggage does not reach downstream | Propagator disabled or ingress policy stripped key | Check propagators and allowlist |
| Duplicate client/server spans | Auto-instrumentation and manual spans both trace one operation | Choose one instrumentation mechanism per boundary |
| Context mixed across requests | Context stored in shared mutable state or scope unclosed | Check scope lifecycle and concurrency tests |
| Header has `traceparent` but wrong parent | Injected from a context other than current request | Check capture/inject timing and parent context |

## 18. End-to-end testing procedure

1. Choose one reproducible HTTP request, one RPC call, and one message flow.
2. Verify `ContextPropagators` contains W3C Trace Context and baggage per policy.
3. Start a parent span and record trace ID/span ID in the test.
4. Check carrier headers/metadata/message properties after injection.
5. Check that headers/metadata survive proxies, RPC interceptors, or broker serialize/deserialize.
6. Extract context at the receiving service and start the server/consumer span.
7. Verify trace ID, parent span ID, or span links in exported `SpanData`.
8. Test missing/malformed headers, sampled/unsampled contexts, and disallowed baggage.
9. Test async executors, concurrent requests, retries, batches, and DLQs.
10. Confirm sampling policies do not drop data unexpectedly.
11. Run integration tests with Collector/staging backend to verify traces are actually exported.
12. Verify there are no duplicate spans and no sensitive data leaked in baggage/headers.

## 19. Key takeaways

- Propagation transfers trace context via headers/metadata; it does not send whole spans over the network.
- W3C `traceparent` holds trace ID, caller span ID, and trace flags; `tracestate` carries vendor state.
- Use `TextMapPropagator` for inject/extract rather than manually parsing `traceparent`.
- HTTP uses headers, gRPC/RPC uses metadata, and messaging uses message headers/properties.
- Client/server and producer/consumer spans need proper parent/context; multi-source batches usually fit span links.
- Async executor/reactive boundaries must preserve `Context` properly and close `Scope` after execution.
- Sampling flags do not guarantee backend storage; test both SDK and Collector sampling.
- Baggage needs an allowlist, size limits, and filtering at trust boundaries.
- Unit tests on propagators are not enough; add integration tests over real HTTP/RPC/brokers.
- Use an in-memory exporter to verify trace ID, parent ID, span kind, and absence of duplicate spans.
- Test retries, redelivery, batches, and DLQs because they alter producer-consumer relationships.
- Do not create manual spans that duplicate active auto-instrumentation.
