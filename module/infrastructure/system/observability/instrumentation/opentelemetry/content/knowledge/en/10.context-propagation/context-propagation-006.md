# Context Propagation Over HTTP, gRPC, and Message Attributes

## Learning Objectives

After this lesson, learners can:

- Explain how OpenTelemetry propagates trace context across process boundaries using propagators and carriers.
- Describe how W3C Trace Context is propagated in HTTP headers.
- Distinguish HTTP headers from gRPC metadata and apply the same inject/extract model.
- Propagate context through message headers or metadata attributes of a message broker.
- Configure `TextMapPropagator` in a Java/Spring Boot application and write adapters for custom carriers.
- Distinguish parent context from span links when processing single messages, fan-out, or batches.
- Test cross-service propagation and protect the system from untrusted baggage or context.

## 1. Why must context be propagated across service boundaries?

In a single-process application, OpenTelemetry Context can be activated on a thread so libraries create child spans and write logs with the corresponding trace ID. However, when one service calls another over HTTP or gRPC, or sends a message via a broker, the work crosses a JVM boundary. Context in the sending process's memory does not automatically appear in the receiving process.

Without propagating context, each service may create its own trace. The backend still receives spans, but it becomes hard to tell they belong to the same business request. When context is propagated properly, the receiving service can continue the trace started in the sending service, establishing parent-child or link relationships according to the processing model.

Example of an order-creation request:

~~~text
Client
  |
  v
order-service
  |  HTTP: traceparent / tracestate
  v
inventory-service
  |  gRPC metadata
  v
warehouse-service
  |
  |  message headers
  v
shipment-worker
~~~

Each communication boundary must transfer part of the context from one process to another. For HTTP and gRPC, context is normally placed in headers or metadata. For message brokers, context is normally placed in headers or message attributes so the consumer can read it upon receiving the message.

## 2. Concepts: propagator, carrier, inject, and extract

OpenTelemetry decouples context formatting logic from the transport medium. Consequently, the same propagator can work with HTTP headers, gRPC metadata, or message headers through the appropriate adapter.

Key concepts:

- **Context:** the current in-process context, typically holding the active span and other context values.
- **Propagator:** the component that encodes data to propagate into a carrier and decodes it on the receiving side.
- **Carrier:** the structure containing fields sent across a boundary, such as HTTP headers, gRPC Metadata, or message headers.
- **Inject:** reading information from Context and writing it into the carrier before sending.
- **Extract:** reading fields from the carrier on the receiving side and creating a Context for further processing.
- **TextMapSetter:** an adapter allowing the propagator to write a key-value pair into a carrier.
- **TextMapGetter:** an adapter allowing the propagator to read key-value pairs from a carrier.

General flow:

~~~text
Sending process                                 Receiving process

Context.current()                               Received carrier
      |                                               |
      v                                               v
Propagator.inject(context, carrier)       Propagator.extract(base, carrier)
      |                                               |
      v                                               v
HTTP headers / gRPC metadata / message headers  Restored Context
      |                                               |
      +--------------- network / broker --------------+
                                                      |
                                                      v
                                              Create processing span
~~~

Injection is typically performed in the sending process right before dispatching the request or message. Extraction is performed in the receiving process before creating the processing span. If automatic instrumentation already performs both steps, do not manually inject or extract the same context again.

## 3. W3C Trace Context

W3C Trace Context is the standard format for propagating trace information across compatible systems. The two primary headers are:

| Header | Role |
|---|---|
| `traceparent` | Carries trace ID, parent span ID, and trace flags |
| `tracestate` | Carries additional state information per conventions of systems participating in the trace |

An illustrative `traceparent` value:

~~~text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

This value consists of version, trace ID, parent ID, and trace flags. Typical applications should not split strings or construct headers manually. Use the W3C Trace Context propagator to validate formatting, inject, and extract per the specification.

The trace ID identifies the trace across services; the parent span ID points to the parent span on the sending side; trace flags carry information such as the sampled decision. `tracestate` allows systems to attach vendor-specific data in a standard format. Do not add arbitrary custom data to `tracestate` unless it conforms to W3C rules.

### 3.1. What is Baggage?

Baggage is a set of key-value pairs that can be propagated alongside context across multiple services. It can carry metadata for cross-service processing, such as a partition code or processing tier, if policy permits.

Baggage differs from span attributes:

- Span attributes are attached to a specific span and exported in the trace.
- Baggage is propagated across service boundaries and can continue flowing through multiple components.

Do not place tokens, passwords, session cookies, payment details, or sensitive personal data into baggage. Propagate only allowlisted, small keys with a clear purpose. If a consumer does not need a baggage field, avoid forwarding that field.

## 4. Propagating context over HTTP

HTTP typically uses request headers as the carrier. With W3C Trace Context, the propagator writes headers such as `traceparent` and `tracestate`; if a baggage propagator is configured, the `baggage` header may also be used.

In Java/Spring Boot applications, the Java agent or compatible HTTP instrumentation normally injects context into HTTP client calls and extracts context at the HTTP server automatically. This is the preferred option because instrumentation understands the request lifecycle, creates spans, and propagates context in sync with those spans.

Manual propagation is only needed when using an uninstrumented HTTP client/server, a custom HTTP stack, or a custom carrier.

### 4.1. Injecting context into HTTP headers

Example using a Map as an illustrative carrier:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapSetter;
import java.util.HashMap;
import java.util.Map;

public class HttpHeaderPropagation {
    private static final TextMapSetter<Map<String, String>> SETTER =
        (carrier, key, value) -> carrier.put(key, value);

    public Map<String, String> createOutgoingHeaders(
            OpenTelemetry openTelemetry) {
        Map<String, String> headers = new HashMap<>();
        openTelemetry.getPropagators()
            .getTextMapPropagator()
            .inject(Context.current(), headers, SETTER);
        return headers;
    }
}
~~~

In real calls, the generated headers must be attached to the HTTP request before sending. Map is only an illustrative carrier; a specific HTTP client may use `HttpHeaders`, a builder, or another header API.

Injection must run while the sending operation's Context is active. If a dedicated client span is needed, create that span, activate it with a Scope, and then inject the current Context so the receiving request links to the proper client span.

### 4.2. Extracting context from HTTP headers

On the receiving side, `TextMapGetter` reads the headers. The example below uses a Map with case-insensitive lookup:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import java.util.Map;

public class HttpContextExtraction {
    private static final TextMapGetter<Map<String, String>> GETTER =
        new TextMapGetter<>() {
            @Override
            public Iterable<String> keys(Map<String, String> carrier) {
                return carrier.keySet();
            }

            @Override
            public String get(Map<String, String> carrier, String key) {
                return carrier.entrySet().stream()
                    .filter(entry -> entry.getKey().equalsIgnoreCase(key))
                    .map(Map.Entry::getValue)
                    .findFirst()
                    .orElse(null);
            }
        };

    public Context extract(
            OpenTelemetry openTelemetry,
            Map<String, String> incomingHeaders) {
        return openTelemetry.getPropagators()
            .getTextMapPropagator()
            .extract(Context.root(), incomingHeaders, GETTER);
    }
}
~~~

`Context.root()` is used as the base Context to avoid accidentally inheriting unrelated context from the request-handling thread. After extraction, server instrumentation or span-creation code can use the returned Context as the parent.

In instrumented Spring MVC or WebFlux applications, server instrumentation usually performs extraction before invoking the controller. Do not extract again in business code unless there is an independent communication boundary to handle.

### 4.3. Creating a server span from the extracted Context

Example illustrating a server handler managing instrumentation manually:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

public void handle(Context extractedContext) {
    Span serverSpan = tracer.spanBuilder("GET /inventory")
        .setSpanKind(SpanKind.SERVER)
        .setParent(extractedContext)
        .startSpan();

    try (Scope scope = serverSpan.makeCurrent()) {
        loadInventory();
    } finally {
        serverSpan.end();
    }
}
~~~

In real systems, HTTP span names and attributes must follow HTTP semantic conventions, such as normalized route, method, and response status. This snippet only illustrates where the extracted Context is applied.

### 4.4. HTTP-specific considerations

- HTTP header names are case-insensitive; the getter should handle this according to the carrier.
- Do not overwrite or delete unrelated business headers when injecting trace context.
- Do not manually edit `traceparent` to change trace IDs or sampled flags.
- Avoid putting full URLs with query strings into span attributes if queries may contain tokens or personal data.
- Verify that proxies, API gateways, and load balancers preserve required propagation headers.
- Limit header size; do not use baggage to carry large payloads.

## 5. Propagating context over gRPC metadata

gRPC runs over HTTP/2 and uses metadata to transmit fields accompanying an RPC. In terms of propagation, gRPC metadata acts as a carrier similar to HTTP headers. W3C Trace Context can still use keys like `traceparent` and `tracestate`; there is no need for a separate trace ID format for gRPC.

With the OpenTelemetry Java agent or compatible gRPC instrumentation, client and server interceptors usually inject/extract context automatically. If instrumenting gRPC manually or using an unsupported stack, you can build `TextMapSetter` and `TextMapGetter` adapters for `io.grpc.Metadata`.

### 5.1. Adapter for Metadata

The example below illustrates reading and writing ASCII fields of W3C Trace Context:

~~~java
import io.grpc.Metadata;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapSetter;

public final class GrpcMetadataCarrier {
    private GrpcMetadataCarrier() {}

    public static final TextMapSetter<Metadata> SETTER =
        (carrier, key, value) -> {
            Metadata.Key<String> metadataKey =
                Metadata.Key.of(key, Metadata.ASCII_STRING_MARSHALLER);
            carrier.put(metadataKey, value);
        };

    public static final TextMapGetter<Metadata> GETTER =
        new TextMapGetter<>() {
            @Override
            public Iterable<String> keys(Metadata carrier) {
                return carrier.keys();
            }

            @Override
            public String get(Metadata carrier, String key) {
                Metadata.Key<String> metadataKey =
                    Metadata.Key.of(key, Metadata.ASCII_STRING_MARSHALLER);
                return carrier.get(metadataKey);
            }
        };
}
~~~

W3C Trace Context uses ASCII text values, matching ASCII metadata keys/values. gRPC metadata keys must follow gRPC naming rules; do not use protocol-reserved keys. Binary metadata keys ending in `-bin` require a separate binary marshaller and must not be handled as text-map fields.

### 5.2. Injecting in a gRPC client

Before invoking the RPC, create `Metadata` and inject the current Context:

~~~java
Metadata outgoingMetadata = new Metadata();

openTelemetry.getPropagators()
    .getTextMapPropagator()
    .inject(Context.current(), outgoingMetadata, GrpcMetadataCarrier.SETTER);
~~~

The metadata must then be attached to the RPC using a `ClientInterceptor` or gRPC's metadata attachment mechanism. The snippet only performs injection; it does not automatically attach metadata to the stub call.

If a client span exists, activate the client span before injecting. The propagated Context will then carry the client span as the parent context for the server span on the receiving side.

### 5.3. Extracting in a gRPC server

A `ServerInterceptor` can read incoming metadata, extract Context, and activate it for the scope of the handler invocation:

~~~java
Context extractedContext = openTelemetry.getPropagators()
    .getTextMapPropagator()
    .extract(
        Context.root(),
        incomingMetadata,
        GrpcMetadataCarrier.GETTER
    );
~~~

Server instrumentation must use the extracted Context to create the server span or place the Context into the RPC processing scope. Once the server span is active, downstream calls from the handler can continue the same trace.

### 5.4. Notes when using gRPC

- Place metadata propagation in an appropriate interceptor to avoid duplicating code in every RPC method.
- Verify client and server interceptors run in the right order relative to authentication or retry interceptors.
- Do not use metadata to pass large business payloads; protobuf messages remain the place for RPC data.
- Do not mix authentication tokens with baggage; credentials need separate security mechanisms.
- Check metadata size limits in gRPC and intermediate infrastructure.
- When using retries, decide whether each attempt gets its own span or there is only one overall span, so traces accurately reflect call attempts.

## 6. Propagating context via message headers and message attributes

With message brokers, producers and consumers do not necessarily run concurrently. Context must be stored alongside the message so the consumer can restore it upon receiving the message later.

Common carriers:

- Kafka headers.
- AMQP message properties or headers.
- RabbitMQ headers.
- JMS message properties.
- Message attributes or metadata in cloud messaging services.

Avoid placing `traceparent` inside the business payload when the broker provides dedicated headers or metadata. Headers separate observability data from the business data schema and let consumers read context without decoding the payload.

### 6.1. Producer injecting context into a message

Example using a Map as message headers:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.context.propagation.TextMapSetter;
import java.util.HashMap;
import java.util.Map;

public class OrderPublisher {
    private static final TextMapSetter<Map<String, String>> SETTER =
        Map::put;

    private final Tracer tracer;
    private final TextMapPropagator propagator;
    private final MessageSender sender;

    public void publish(OrderEvent event) {
        Span producerSpan = tracer.spanBuilder("orders publish")
            .setSpanKind(SpanKind.PRODUCER)
            .startSpan();

        try (Scope scope = producerSpan.makeCurrent()) {
            Map<String, String> headers = new HashMap<>();
            propagator.inject(Context.current(), headers, SETTER);
            sender.send(event, headers);
        } finally {
            producerSpan.end();
        }
    }
}
~~~

In this example, `MessageSender` and `OrderEvent` are application types; `MessageSender` is an adapter that sends the message and preserves headers. `TextMapPropagator` should be obtained from the OpenTelemetry SDK or injected into the publisher via dependency injection. When the producer span is the current Context, inject writes the publish operation's context into the headers.

With Kafka, the actual adapter can use Kafka `Headers`; with AMQP, the adapter can write into message properties. Preserve text values verbatim—do not convert `traceparent` to a numeric type or alter casing inside values.

### 6.2. Consumer extracting context from a message

When a consumer receives a message, extract from headers before creating the processing span:

~~~java
Context extractedContext = propagator.extract(
    Context.root(),
    message.headers(),
    MESSAGE_GETTER
);

Span processSpan = tracer.spanBuilder("orders process")
    .setSpanKind(SpanKind.CONSUMER)
    .setParent(extractedContext)
    .startSpan();

try (Scope scope = processSpan.makeCurrent()) {
    processOrder(message.payload());
} finally {
    processSpan.end();
}
~~~

`message`, `MESSAGE_GETTER`, and `processOrder` are illustrative components. The getter must read propagation fields from the broker's specific header type. Using `Context.root()` as the base prevents accidentally attaching the message to a reused worker thread's Context.

For a single message, the extracted producer Context can be used as the parent according to the instrumentation model in use. Some messaging conventions or asynchronous processing models prefer representing the relationship with a span link. Follow semantic conventions and your broker instrumentation's version, especially when consumers process messages in batches.

### 6.3. Message headers do not replace the message schema

Trace context is observability metadata. It does not replace event ID, schema version, partition key, correlation ID, or business data of the message. If the application requires a correlation ID for business purposes, define it separately and do not treat it as equivalent to trace ID.

Messages may be stored for a long time, replayed, or delivered across multiple consumers. Therefore, propagation headers must be compatible with the message lifecycle and must not contain ephemeral data unsuitable for storage.

## 7. Single messages, fan-out, and batch processing

Parent and link models should accurately reflect the relationship between message production and processing operations.

### 7.1. Processing a single message

When a consumer processes an individual message, the producer's Context can be used as the parent of the processing span if that aligns with messaging semantic conventions and the instrumentation model in use. This creates a clear cross-process relationship between producer and consumer.

Some asynchronous pipelines choose span links to represent the relationship without forcing the consumer span to become a direct child of the producer span. Links are also useful when work is triggered from multiple sources or needs to preserve an independent trace.

### 7.2. Processing multiple messages in a batch

A consumer may receive multiple messages and process them within a single batch span. Each message can originate from a different trace. You should not arbitrarily pick one message as the sole parent for the entire batch, as that misrepresents the relationships of the remaining messages.

For batches, you can create a new processing span and add links to each message's `SpanContext`:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanBuilder;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

SpanBuilder builder = tracer.spanBuilder("orders process batch")
    .setSpanKind(SpanKind.CONSUMER)
    .setNoParent();

for (Message message : messages) {
    Context messageContext = propagator.extract(
        Context.root(),
        message.headers(),
        MESSAGE_GETTER
    );

    SpanContext producerContext =
        Span.fromContext(messageContext).getSpanContext();

    if (producerContext.isValid()) {
        builder.addLink(producerContext);
    }
}

Span batchSpan = builder.startSpan();
try (Scope scope = batchSpan.makeCurrent()) {
    processBatch(messages);
} finally {
    batchSpan.end();
}
~~~

This example uses span links to represent multiple context sources. In real implementations, handle link count limits, invalid message data, and broker-specific conventions. If batches are very large, consider a link limit or an appropriate linking strategy so traces do not become overly heavy.

### 7.3. Fan-out and fan-in

A single message may spawn multiple downstream tasks (fan-out), or one operation may aggregate results from multiple messages (fan-in). When there are multiple parent sources, span links usually express the relationship better than choosing a single parent.

Distinguish clearly:

- Parent represents a tree relationship with a single parent span.
- Link represents a relationship with one or more other spans without altering the current span's parent-child tree.

Choose parent or link based on the operation's semantics and instrumentation conventions, not merely what is easiest to implement.

## 8. Configuring propagators in Java/Spring Boot

OpenTelemetry Java typically uses W3C Trace Context and Baggage propagators. They can be configured via environment variable:

~~~bash
OTEL_PROPAGATORS=tracecontext,baggage
~~~

With programmatic SDK configuration, propagators can be combined:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.api.baggage.propagation.W3CBaggagePropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.sdk.OpenTelemetrySdk;

TextMapPropagator propagator = TextMapPropagator.composite(
    W3CTraceContextPropagator.getInstance(),
    W3CBaggagePropagator.getInstance()
);

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setPropagators(ContextPropagators.create(propagator))
    .build();
~~~

This snippet illustrates only the propagator configuration; the application must also add appropriate tracer provider, meter provider, logger provider, and exporters. If the Java agent or Spring Boot starter already configures propagators, adjust them through that integration's mechanism rather than creating a second SDK.

In a Spring Boot application, inject `OpenTelemetry` or `TextMapPropagator` into HTTP, gRPC, or message broker adapters that require manual propagation. Do not create a new propagator per request; a propagator can be shared because it holds no per-message state.

## 9. Automatic instrumentation vs. manual propagation

The Java agent and library instrumentation can automatically perform inject/extract at supported boundaries. This reduces errors from forgetting to propagate context or implementing carriers incorrectly.

| Boundary | What instrumentation can automate | When manual code is needed |
|---|---|---|
| HTTP client/server | Creates spans and injects/extracts headers | Custom HTTP stack or unsupported library |
| gRPC client/server | Interceptor instrumentation propagates metadata | Custom-configured gRPC or uninstrumented custom interceptor |
| Kafka producer/consumer | Broker instrumentation can inject/extract message headers | Unsupported broker/client version or custom adapter |
| AMQP/JMS | Depends on library and instrumentation version | Custom message carrier or missing instrumentation |

Do not perform propagation twice. If the agent already injects `traceparent`, manual code must not inject it again or alter header values. Two instrumentation layers creating spans can also result in duplicate spans or confusing trace trees.

Before writing a manual adapter:

1. Identify the library and version in use.
2. Check whether the Java agent or starter instruments that library.
3. Inspect actual traces to determine whether headers are already injected/extracted.
4. Add only the missing pieces.
5. Verify there are no duplicate headers, duplicate spans, or wrong parents.

## 10. Trust boundaries and data safety

Trace context arriving from external requests or messages may have been created by another system. Do not assume all values are trustworthy by default.

Common risks:

- Clients can send forged `traceparent` headers or trace flags requesting sampling, inflating telemetry volume.
- Baggage can contain personal data, tokens, or oversized values.
- Proxies can add, strip, or modify headers.
- Long-lived messages can retain baggage that is no longer appropriate for the current consumer.
- A context from another tenant could leak relationships or metadata if the system shares a backend improperly.

Mitigations:

- Accept only permitted propagators that conform to standard formats.
- Do not trust baggage from external sources; filter via an allowlist and enforce size limits.
- Never use trace IDs as an authentication or authorization mechanism.
- Establish trust boundary policies for context arriving from the internet, other tenants, or shared brokers.
- When an external parent context is untrusted, start a new trace and keep an association to the incoming context via a span link if appropriate.
- Do not write tokens, passwords, or sensitive personal data into propagation headers.
- Check proxy and gateway configurations to preserve required headers without opening the door to arbitrary headers.

Sampling flags in `traceparent` are hints within the trace context, not authorization grants. The receiving system must still apply its own sampling policy and resource protections.

## 11. Error handling and invalid contexts

Not every carrier holds a valid trace context. Headers may be absent, malformed, truncated, or from an incompatible version.

During extraction:

- If there is no valid `traceparent`, the propagator returns a Context without a valid remote span context; the application can start a new trace.
- If `tracestate` is invalid, the propagator applies W3C rules and business logic should not attempt to fix the string manually.
- If baggage is invalid or exceeds limits, handle it according to propagator rules and application policy.
- Do not fail a business request simply because trace context is invalid, unless the application has a specific requirement regarding that metadata.

Do not log full headers on propagation errors. Headers may contain authentication credentials or sensitive data. Log only the error category and diagnostic field name while masking content.

## 12. Testing cross-service propagation

An end-to-end test should traverse at least one HTTP or gRPC call and a message broker if the architecture uses one.

Testing workflow:

1. Send a request to `order-service` and confirm a server span is created.
2. Call `inventory-service` over HTTP; verify the trace ID on the receiving server span matches the sending trace ID.
3. Call `warehouse-service` over gRPC; verify metadata carries `traceparent` and the server span continues the context properly.
4. Publish a message; verify message headers contain propagation fields.
5. Consume the message; verify the processing span uses parent or link per the chosen convention.
6. Process a batch containing messages from multiple traces; confirm the batch span has links to valid contexts.
7. Send a request without `traceparent`; verify the receiving service still processes business logic and starts a new trace if sampled.
8. Send baggage not on the allowlist; verify it is neither forwarded nor saved into telemetry.
9. Inspect traces in the backend to verify there are no duplicate spans from manual and auto instrumentation running together.

### 12.1. Warning signs to watch for

| Symptom | Possible cause | What to check |
|---|---|---|
| Each service has a different trace ID | Headers not injected or extracted | Check propagator, carrier, and interceptors |
| Server span unexpectedly becomes a root | Context not extracted or not used as parent | Check extraction timing and `setParent` |
| Two client spans for the same request | Auto instrumentation and manual code both create spans | Check agent and custom adapters |
| HTTP works but gRPC breaks trace | Metadata interceptor missing or ordered wrongly | Check client/server interceptors |
| Producer has trace but consumer does not | Message headers not preserved or getter reads wrongly | Check broker header mapping |
| Batch has a single parent unrepresentative of other messages | Arbitrarily picked one message as parent | Use links for multiple context sources |
| Trace linked to an unrelated request | Used worker thread's Context instead of `Context.root()` during extraction | Check base context |
| Baggage appears unexpectedly | Propagator allows overly broad propagation | Apply allowlist and filtering |

## 13. Design principles for carriers and adapters

A carrier adapter is the glue between the propagator and the communication library. Good adapters stay simple and do nothing beyond reading/writing propagation fields.

- Do not alter the format of values produced by the propagator.
- Read keys according to carrier rules: HTTP is case-insensitive; gRPC metadata requires valid keys; message headers may allow multiple values.
- When writing, avoid creating multiple conflicting values for the same propagation key.
- Do not delete headers or message attributes outside the adapter's ownership.
- Handle null carriers and missing values per the API contract.
- Do not log carrier values when they may contain baggage or sensitive metadata.
- Use a tested, reusable adapter rather than writing inline inject/extract logic in every handler.

For brokers with multi-valued headers, clearly define the read rule when a key appears multiple times. W3C Trace Context fields have specific formatting rules; do not arbitrarily join values with commas.

## 14. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating spans without injecting context | Receiving service starts a separate trace | Inject via carrier before sending |
| Injecting root Context instead of client/producer span Context | Receiving span links to wrong parent | Activate sending span then inject current Context |
| Extracting after creating the server span | Server span fails to link to remote parent | Extract before creating the span |
| Using worker's `Context.current()` as base when extracting a message | Message links to an unrelated request | Use `Context.root()` as base |
| Manually parsing `traceparent` | Wrong format or ignores W3C rules | Use the W3C propagator |
| Using HTTP headers for large business payloads | Bloats header size and risks transport failure | Keep payloads in the body or message schema |
| Writing trace context into payload despite broker having headers | Mixes telemetry with business contract | Use message headers/attributes |
| Picking one message as parent of an entire batch | Loses relationships to remaining messages | Use span links for multiple sources |
| Enabling both auto and manual propagation redundantly | Duplicate spans or headers | Verify existing instrumentation |
| Trusting baggage from external sources | Leakage or propagation of unsafe data | Allowlist, limit, and filter |

## 15. Applying these principles in Java/Spring Boot

For HTTP and gRPC, prefer the Java agent or supported library instrumentation to create spans and propagate context automatically. For message brokers, check instrumentation by client and broker version; if manual implementation is needed, use `TextMapPropagator` with `TextMapGetter`/`TextMapSetter` for headers or metadata.

On the sending side, inject the Context of the active sending operation. On the receiving side, extract from the carrier before creating the processing span. For message batches or fan-in, use span links to represent multiple context sources rather than picking an unrepresentative parent. Use `Context.root()` when extracting carriers from independent requests or messages to avoid inheriting unrelated thread context.

Finally, verify traces end-to-end across the entire path. Inspect trace IDs, parent span IDs, links, headers, and metadata at every boundary while controlling baggage, carrier size, and trust boundaries. When adapters follow consistent conventions, Java/Spring Boot telemetry can correlate synchronous requests and asynchronous work across HTTP, gRPC, and message brokers.

## References

- [W3C Trace Context](https://www.w3.org/TR/trace-context/)
- [W3C Baggage](https://www.w3.org/TR/baggage/)
- [OpenTelemetry Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry Propagators specification](https://opentelemetry.io/docs/specs/otel/context/api-propagators/)
- [OpenTelemetry Messaging Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/messaging/)

## Conclusion

Cross-service context propagation relies on the same propagator-and-carrier model: inject Context into HTTP headers, gRPC metadata, or message headers on the sending side; extract before creating the processing span on the receiving side. W3C Trace Context provides the standard format for `traceparent` and `tracestate`, while Baggage should carry only small, permitted metadata. The Java agent and compatible instrumentation typically perform propagation automatically; manual code should be restricted to unsupported carriers. When processing message batches or fan-in, span links represent multiple context sources cleanly. Designing parents, links, adapters, and trust boundaries properly ensures traces connect accurately across HTTP, gRPC, and message brokers.
