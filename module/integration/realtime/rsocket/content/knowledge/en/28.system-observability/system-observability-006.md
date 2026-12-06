# Propagating Correlation IDs and Trace Context via Metadata

In distributed systems, a user request may travel through an HTTP gateway, multiple Spring Boot services, and one or more RSocket connections. When errors or unusual latency occur, logs from individual services are rarely enough to tell which operations belong to the same request. Distributed tracing solves this by tying spans into a shared trace and propagating trace context across service boundaries.

RSocket carries data and metadata separately. Metadata can hold routes, security credentials, or tracing context. With Spring `RSocketRequester`, an application can embed trace context into a metadata entry inside Composite Metadata and decode that entry on the responder. This lesson focuses on propagating W3C Trace Context and correlation IDs over RSocket, wiring them into Micrometer Tracing, and preventing context loss during reactive execution.

## 1. Correlation ID, Trace ID, Span ID, and Baggage

These concepts are related but not interchangeable:

| Concept | Meaning | Scope |
| --- | --- | --- |
| Correlation ID | Identifier used by an application or gateway to find related logs and events. | Follows business or request contract. |
| Trace ID | Identifier for an entire distributed trace. | Shared across all services participating in the trace. |
| Span ID | Identifier for a specific operation, such as a single RSocket call. | Unique per span within the trace. |
| Parent span ID | The caller-side span that initiated the current operation. | Links parent and child spans. |
| Baggage | Contextual attributes propagated alongside a trace, such as tenant tier or business region. | Only fields explicitly permitted to propagate. |
| Trace state | Vendor-specific extension data for tracing systems. | Travels alongside W3C Trace Context. |

Example of a request crossing three services:

~~~text
HTTP Gateway
  traceId = T-100
  spanId  = S-01
       |
       | RSocket request + trace context
       v
Order Service
  traceId = T-100
  spanId  = S-02
  parent  = S-01
       |
       | RSocket request + trace context
       v
Inventory Service
  traceId = T-100
  spanId  = S-03
  parent  = S-02
~~~

The Trace ID stays constant across the trace. Each service creates its own span and sets the caller's span as its parent. This enables the tracing system to reconstruct the tree or timeline of the entire execution flow.

A correlation ID may match a business identifier or be generated separately. Do not place an arbitrary correlation ID directly into the trace ID field if it does not conform to the tracing system's format and rules. If you need to search by both, log both the correlation ID and the trace ID.

## 2. W3C Trace Context

W3C Trace Context standardizes how trace information is transmitted across protocols. The two primary fields are:

- `traceparent`: contains version, trace ID, parent ID, and trace flags.
- `tracestate`: contains vendor-specific extension data, preserved or updated per W3C rules.

Example:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor-a=opaque-value
~~~

For version `00`, `traceparent` has the structure:

| Component | Length | Purpose |
| --- | --- | --- |
| Version | 2 hex chars | Format version. |
| Trace ID | 32 hex chars | Trace identifier; must not be all zeros. |
| Parent ID | 16 hex chars | Span ID of the calling operation; must not be all zeros. |
| Trace flags | 2 hex chars | Trace flags; the sampled bit is commonly used. |

Trace context is not authentication data. Never use a trace ID to grant permissions, identify a user, or serve as an idempotency key. Callers can send malformed trace headers or intentionally alter values; tracing implementations must validate syntax and apply their own sampling policies.

## 3. RSocket Metadata and Where to Place Trace Context

An RSocket message consists of data and metadata. Metadata can be encoded with multiple independent MIME types. Using Composite Metadata, a single metadata payload can hold multiple entries, for example:

| Metadata Entry | MIME Type | Purpose |
| --- | --- | --- |
| Route | `message/x.rsocket.routing.v0` | Selects the handler on the responder. |
| Authentication | `message/x.rsocket.authentication.v0` | Carries credentials per the authentication extension. |
| Tracing | Per extension or application MIME type | Carries trace context. |
| Correlation | Application MIME type | Carries an application-specific correlation ID. |

Spring `RSocketRequester.Builder` uses Composite Metadata by default. Thus, routing and one or more additional metadata entries can coexist on a single request.

Trace context usually belongs to each interaction, so attach it to the metadata of the respective REQUEST_RESPONSE, REQUEST_STREAM, REQUEST_CHANNEL, or REQUEST_FNF. Do not place the trace context of a specific request into SETUP and reuse it for all requests on the connection.

SETUP and METADATA_PUSH are connection-scoped. They suit connection initialization or shared connection updates, not the parent span of individual interactions. A single RSocket connection can serve many concurrent requests with different trace IDs.

## 4. Which Standard Tracing Metadata Extension Does RSocket Have?

RSocket defines a tracing metadata extension compatible with Zipkin B3:

<code>message/x.rsocket.tracing-zipkin.v0</code>

RSocket Java provides `TracingMetadata` and `TracingMetadataCodec` to encode/decode this format at the protocol API level. This is the RSocket extension's B3 format, not the W3C `traceparent` format.

There are two implementation paths:

1. If all components in your system standardize on the RSocket B3 tracing extension, use the matching MIME type and B3 codec.
2. If your system uses W3C Trace Context with Micrometer or OpenTelemetry, transmit the W3C fields via an agreed metadata entry and configure encoders/decoders on both sides.

Do not place W3C `traceparent` data inside the Zipkin B3 MIME type. The two formats have different structures. Likewise, do not assume `MetadataExtractor` automatically decodes every tracing extension; Spring supports routing out of the box, whereas custom metadata requires registering a corresponding decoder or extractor.

## 5. Configuring Micrometer Tracing in Spring Boot

Spring Boot Actuator integrates Micrometer Tracing and supports tracers such as OpenTelemetry or OpenZipkin Brave. The tracer creates spans, the propagator encodes/decodes trace context, and the exporter sends spans to a backend such as an OTLP collector or Zipkin.

Illustrative YAML configuration:

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
    propagation:
      type: W3C
    baggage:
      remote-fields:
        - tenant-tier
      correlation:
        fields:
          - tenant-tier

spring:
  reactor:
    context-propagation: auto
~~~

Explanation:

- `management.tracing.propagation.type: W3C` selects W3C as the produced and consumed propagation format.
- `sampling.probability: 1.0` is helpful in learning or test environments to see every trace easily. Avoid enabling 100% by default in high-traffic production.
- `baggage.remote-fields` lists fields allowed to propagate across service boundaries.
- `baggage.correlation.fields` exposes selected baggage to the logging context so logs can display them.
- `spring.reactor.context-propagation: auto` enables automatic context restoration for Reactor operators when corresponding accessors are registered.

Your Spring Boot version and tracer bridge determine which dependencies/exporters are needed. Use Spring Boot dependency management to select compatible Micrometer Tracing starters and exporters rather than manually mixing Micrometer or OpenTelemetry versions.

Spring Boot can automatically propagate tracing across instrumented clients such as Boot-configured `WebClient.Builder` or `RestClient.Builder`. Do not assume this automatically means every `RSocketRequester` call carries W3C trace context. For RSocket, verify the active instrumentation or implement explicit metadata propagation as shown next.

## 6. Defining a Metadata Carrier for W3C

To pass W3C context through Spring RSocket, define a metadata type with a clear schema. Example using JSON:

~~~java
public record TraceContextMetadata(
    Map<String, String> fields
) {}
~~~

Define an application-specific MIME type:

~~~java
public final class TraceMetadataTypes {

    public static final MimeType TRACE_CONTEXT =
        MimeType.valueOf("application/vnd.example.trace-context+json");

    private TraceMetadataTypes() {
    }
}
~~~

The MIME type `application/vnd.example.trace-context+json` is an application-defined example, not a well-known RSocket MIME type. Client and server must agree on the MIME type, JSON schema, and size limits.

Do not change the default metadata MIME type to this custom MIME type if you still need routing metadata. Keep Composite Metadata so route and trace context are encoded as two independent entries.

## 7. Extracting Current Trace Context and Sending from the Requester

Micrometer `Propagator` can inject context into any carrier. A Map is a simple carrier for serializing W3C fields into JSON metadata:

~~~java
@Component
public class RSocketTraceMetadataFactory {

    private final Tracer tracer;
    private final Propagator propagator;

    public RSocketTraceMetadataFactory(
            Tracer tracer,
            Propagator propagator) {
        this.tracer = tracer;
        this.propagator = propagator;
    }

    public <T> Mono<T> withClientSpan(
            String operation,
            Function<TraceContextMetadata, Mono<T>> exchange) {

        return Mono.defer(() -> {
            Span clientSpan = tracer.nextSpan()
                .name(operation)
                .kind(Span.Kind.CLIENT)
                .start();

            Map<String, String> fields = new LinkedHashMap<>();
            propagator.inject(
                clientSpan.context(),
                fields,
                (carrier, key, value) -> carrier.put(key, value)
            );

            TraceContextMetadata metadata =
                new TraceContextMetadata(Map.copyOf(fields));

            return Mono.defer(() -> exchange.apply(metadata))
                .doOnError(clientSpan::error)
                .doFinally(signal -> clientSpan.end());
        });
    }
}
~~~

The factory creates a new client span for each interaction, using the current span as parent if context has been restored in Reactor. Because the span is created inside `Mono.defer`, the parent is read at subscription time; the Context Propagation configuration in section 10 restores context inside Reactor callbacks. If your application disables context propagation or lacks the required accessors, test parent spans carefully to avoid inadvertently starting new root traces. The propagator decides which fields to inject based on the configured propagation format. With W3C, fields may include `traceparent`, `tracestate`, and enabled/permitted baggage.

Attach metadata on each request:

~~~java
Mono<OrderView> getOrder(
        RSocketRequester requester,
        RSocketTraceMetadataFactory traceMetadata,
        UUID orderId) {

    return traceMetadata.withClientSpan("orders.get", context -> {
        RSocketRequester.RequestSpec request = requester
            .route("orders.get")
            .data(new GetOrder(orderId));

        if (!context.fields().isEmpty()) {
            request = request.metadata(
                context,
                TraceMetadataTypes.TRACE_CONTEXT
            );
        }

        return request.retrieveMono(OrderView.class);
    });
}
~~~

This example assumes the requester's `RSocketStrategies` includes a JSON encoder. The client span is created per subscription, injected into metadata, and ended when the interaction completes, errors, or cancels. If no current parent span exists, the tracer starts a new trace.

Never store a prior request's trace metadata or span in a field on a singleton requester or shared connection, because concurrent requests may belong to different traces. For `Flux`, implement an equivalent wrapper using `Flux.defer(...)`, `doOnError(...)`, and `doFinally(...)`.

## 8. Registering the Metadata Decoder on the Responder

Spring `MetadataExtractor` converts serialized metadata into name/value pairs accessible via `@Header` in `@MessageMapping`. Register the custom MIME type and its target Java type.

~~~java
@Configuration
public class RSocketMetadataConfiguration {

    @Bean
    RSocketStrategies rsocketStrategies() {
        return RSocketStrategies.builder()
            .encoders(encoders ->
                encoders.add(new Jackson2JsonEncoder()))
            .decoders(decoders ->
                decoders.add(new Jackson2JsonDecoder()))
            .metadataExtractorRegistry(registry ->
                registry.metadataToExtract(
                    TraceMetadataTypes.TRACE_CONTEXT,
                    TraceContextMetadata.class,
                    "traceContext"
                )
            )
            .build();
    }
}
~~~

In Spring Boot, you can customize auto-configured strategies using the customizer mechanism appropriate for your Boot version. The example above shows encoders, decoders, and the metadata extractor in one builder; if replacing the default bean, retain all business codecs the application needs.

Once registered, handlers can receive the metadata:

~~~java
@Controller
public class OrderRSocketController {

    private final OrderService orderService;
    private final RemoteTraceSpanFactory spanFactory;

    public OrderRSocketController(
            OrderService orderService,
            RemoteTraceSpanFactory spanFactory) {
        this.orderService = orderService;
        this.spanFactory = spanFactory;
    }

    @MessageMapping("orders.get")
    Mono<OrderView> getOrder(
            GetOrder request,
            @Header(name = "traceContext", required = false)
            TraceContextMetadata metadata) {

        return spanFactory.withRemoteParent(
            "orders.get",
            metadata,
            () -> orderService.findById(request.orderId())
        );
    }
}
~~~

Here `RemoteTraceSpanFactory` is an application adapter responsible for extracting the parent context, creating the server span, and managing its lifecycle in the reactive pipeline. The next section covers key details for implementing this adapter; controllers should not parse `traceparent` strings directly.

## 9. Creating a Server Span from Received Metadata

Micrometer `Propagator.extract(...)` reads the carrier and returns a `Span.Builder` populated with the parent context if the data is valid. Create a new span from that builder:

~~~java
Span createServerSpan(
        TraceContextMetadata metadata,
        String operationName) {

    if (metadata == null || metadata.fields().isEmpty()) {
        return tracer.nextSpan()
            .name(operationName)
            .kind(Span.Kind.SERVER)
            .start();
    }

    Span.Builder parent = propagator.extract(
        metadata.fields(),
        (carrier, key) -> carrier.get(key)
    );

    return parent
        .name(operationName)
        .kind(Span.Kind.SERVER)
        .start();
}
~~~

This handles creating a span from a remote parent. When a request has valid metadata, the trace ID is preserved and the server span gets a new span ID. If metadata is missing or invalid, the propagator/tracer starts a new trace or empty context depending on the implementation.

A reactive adapter must ensure:

1. The span is created when subscription begins, avoiding creating spans when a publisher is declared without ever being subscribed to.
2. The span ends when the publisher completes, errors, or cancels.
3. Exceptions are recorded on the span before ending it.
4. Current span/MDC is properly restored inside reactive callbacks that emit logs.
5. Concurrent subscriptions do not share spans or mutable baggage.

Basic lifecycle example:

~~~java
Mono<OrderView> withRemoteParent(
        String operation,
        TraceContextMetadata metadata,
        Supplier<Mono<OrderView>> action) {

    return Mono.defer(() -> {
        Span span = createServerSpan(metadata, operation);

        return Mono.defer(action)
            .doOnError(span::error)
            .doFinally(signal -> span.end());
    });
}
~~~

This snippet illustrates creating a span per subscription, recording errors, and always ending the span. For logs inside the pipeline to see the current span, the adapter must also integrate with the application's Observation/Reactor Context. Do not open a `Tracer.SpanInScope` while building the publisher and close it immediately after returning the `Mono`; operators may execute later on different threads.

## 10. Preserving Trace Context Across Reactor and Thread Switches

Micrometer Tracing typically uses `ThreadLocal` to supply the current span to imperative code and logging MDC. Reactor can switch execution across threads, so `ThreadLocal` does not automatically follow a publisher through every operator.

Spring Boot integrates Micrometer Context Propagation. The property:

~~~yaml
spring:
  reactor:
    context-propagation: auto
~~~

automatically restores context values with registered accessors when Reactor operators run. For custom executors or `@Async`, configure `ContextPropagatingTaskDecorator` or an equivalent mechanism so context is not lost on thread hops.

Guidelines when writing adapters:

- Use Reactor Context as the source of truth for context inside reactive pipelines.
- Use Micrometer Context Propagation or compatible tracing instrumentation to restore current span during callbacks.
- Open `ThreadLocal` scopes only within a synchronous callback block and close them immediately afterward.
- Never share `SpanInScope` across threads or keep it open across the entire lifetime of a Flux.
- Create child spans per interaction; never bind the same span object to concurrent requests.

For example, if you only need to log inside a synchronous callback controlled by the application, open the scope right in that callback:

~~~java
doOnNext(order -> {
    try (Tracer.SpanInScope scope = tracer.withSpan(span)) {
        log.debug("Order loaded: {}", order.id());
    }
})
~~~

The scope applies only to that synchronous logging block. It does not automatically populate the span for upstream or downstream operators. Test log correlation after `publishOn`, `subscribeOn`, and executor boundaries.

## 11. Propagating a Custom Correlation ID via Metadata

An application may require a contract-specific correlation ID, such as a ticket ID from an HTTP caller or a business workflow ID. A correlation ID does not have to be the trace ID.

Create a separate metadata record:

~~~java
public record CorrelationMetadata(String correlationId) {}

public final class CorrelationMetadataTypes {
    public static final MimeType CORRELATION =
        MimeType.valueOf("application/vnd.example.correlation+json");

    private CorrelationMetadataTypes() {
    }
}
~~~

Send both trace context and correlation metadata:

~~~java
RSocketRequester.RequestSpec request = requester
    .route("orders.get")
    .metadata(traceMetadata, TraceMetadataTypes.TRACE_CONTEXT)
    .metadata(
        new CorrelationMetadata(correlationId),
        CorrelationMetadataTypes.CORRELATION
    )
    .data(new GetOrder(orderId));

return request.retrieveMono(OrderView.class);
~~~

Both metadata entries have distinct MIME types and coexist in Composite Metadata. On the responder, register both types with `MetadataExtractor` and read them via their respective `@Header` annotations.

If the correlation ID is generated or accepted at a gateway, validate its format and cap its length. Never use caller-supplied values directly as metric tags because the value set may be unbounded. If no correlation ID is present, the gateway can generate a UUID or use a validated business ID per system rules.

## 12. Baggage: Controlled Propagation of Business Context

Baggage consists of fields carried alongside a trace to give downstream services extra context. Examples:

- Tenant tier: `standard` or `premium`.
- Region: `ap-southeast`.
- Business channel: `mobile` or `partner`.

Baggage can be created via Micrometer `Tracer` and propagated if W3C propagation and remote fields are configured. Example:

~~~java
try (BaggageInScope baggage =
        tracer.createBaggageInScope("tenant-tier", "premium")) {
    return orderService.process(command);
}
~~~

In reactive code, do not assume the imperative scope above survives thread switches. Use Reactor Context / Context Propagation to restore context at execution time.

Configure a baggage allowlist:

~~~yaml
management:
  tracing:
    baggage:
      remote-fields:
        - tenant-tier
        - business-region
      correlation:
        fields:
          - tenant-tier
~~~

Propagate only fields genuinely needed by downstream services. Never put passwords, access tokens, emails, phone numbers, addresses, or personal data into baggage. Baggage can traverse multiple services and appear in logs or trace backends.

Do not use `tracestate` to store arbitrary business attributes. Under W3C, `tracestate` is meant for tracing-vendor extension data; baggage is more suitable for application attributes permitted to propagate.

## 13. Correlation IDs in Logs

Spring Boot with Micrometer Tracing can populate `traceId` and `spanId` in MDC. Logs can include both for querying:

~~~text
2026-11-22T10:15:31.120Z INFO
[traceId=4bf92f3577b34da6a3ce929d0e0e4736 spanId=00f067aa0ba902b7]
OrderService - Loading order 42
~~~

If your application uses a separate correlation ID, add that field to the log pattern or MDC using an accessor with a clear lifecycle. Always clear/restore values when the scope ends so subsequent requests reusing the thread do not inherit stale context.

A useful log event typically includes:

| Field | Purpose |
| --- | --- |
| service.name | Identifies the service emitting the log. |
| traceId | Locates the entire trace. |
| spanId | Locates a specific operation. |
| correlationId | Searches by application contract or ticket. |
| route | Identifies which RSocket interaction was called. |
| interactionModel | Distinguishes request-response, stream, channel, or FNF. |
| outcome | Success, error, timeout, or cancellation. |

Do not log raw payloads or full metadata if they may contain sensitive information.

## 14. Sampling and Cardinality

Tracing produces significantly more data than metrics. Sampling controls storage and export costs:

- Use high sampling probability in local/test environments to inspect propagation easily.
- Choose sampling rates appropriate for production traffic and organizational observability policies.
- Respect trace flags, while preventing external callers from arbitrarily forcing the system to record every trace.
- For critical errors, consider tail-based sampling at the collector if your architecture supports it.

Never add trace ID, span ID, correlation ID, or user ID as metric labels. These high-cardinality values rapidly multiply time series. Keep them in logs and traces; metrics should use bounded-value tags such as route template, interaction model, status, or service name.

## 15. Security and Metadata Limits

Trace context links requests together, yet it can also be abused or leak information:

- Validate traceparent syntax, cap metadata length, and reject oversized payloads.
- Never trust a trace ID or correlation ID as user identity.
- Never use baggage to transmit credentials or personal data.
- Permit only allowlisted baggage fields.
- Do not echo all received metadata back into logs or HTTP responses.
- Enforce sampling policies at trusted services, especially at public ingress boundaries.
- Use TLS for RSocket TCP and WSS for WebSocket when traffic crosses untrusted networks.
- Consider stripping or restarting trace context at trust boundaries if external traces must not link into internal systems.

Trace context is not a secret and should not contain sensitive data. `tracestate` can also carry vendor details; restrict what is permitted to propagate externally.

## 16. Testing Trace Propagation over RSocket

Tests should confirm that trace ID is preserved, a new span ID is generated, and metadata from concurrent requests is never mixed:

| Test Case | Execution | Expected Result |
| --- | --- | --- |
| Parent span present | Create span on requester and call RSocket route | Metadata contains valid traceparent. |
| Server receives metadata | Send request with TraceContextMetadata | Extractor binds typed `traceContext` header. |
| Parent-child relationship | Responder creates server span from metadata | Trace ID preserved; new span ID created with caller span as parent. |
| No current span | Call RSocket from task with no tracing context | Request does not send empty metadata; responder starts a new trace or follows policy. |
| Invalid metadata | Send malformed-length traceparent or all-zero ID | Propagator ignores invalid context; business request does not crash outside policy. |
| Two concurrent requests | Send two interactions from different traces on one connection | Metadata and spans do not bleed between requests. |
| Thread switch | Use `publishOn` or an executor | Log/span context is restored when context propagation is configured. |
| Baggage allowlist | Send allowed and disallowed fields | Only configured fields propagate. |
| Sampling | Run with low/high probability | Traces export per sampler policy without altering routes or business payloads. |
| Separate correlation ID | Send two distinct correlation IDs | Logs for each interaction retain the right correlation ID. |

You can use Micrometer's test tracer or an in-memory exporter to assert spans and parent relationships. For RSocket integration tests, use real client/server endpoints to verify metadata across encoders, Composite Metadata, MetadataExtractor, and handlers.

## 17. Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Trace stops at requester | Trace metadata not sent or instrumentation lacks RSocket support. | Check request metadata and Propagator setup. |
| Server starts a new trace instead of child span | Extractor did not receive traceparent or metadata MIME type mismatched. | Verify Composite Metadata, decoder, and header name. |
| Route is not invoked after adding trace metadata | Builder changed metadata MIME type away from Composite Metadata. | Keep default Composite Metadata MIME type. |
| Logs missing traceId after publishOn | ThreadLocal was not restored inside reactive callbacks. | Configure Context Propagation and test accessors. |
| Trace from request A appears on request B | Metadata/span stored in a shared field or mutable singleton. | Create carriers/spans per subscription/request. |
| Baggage fails to reach target service | Field missing from remote-fields or incompatible propagation format. | Configure allowlist and verify Propagator.fields(). |
| Trace ID shows up in metric labels | High-cardinality identifier used as a tag. | Move to logs/traces and keep metric tags low-cardinality. |
| Tracing extension incompatible with W3C | traceparent sent under Zipkin B3 MIME type. | Use the proper B3 codec or a custom MIME type for W3C. |

## 18. Implementation Checklist

- [ ] Select a consistent propagation format, e.g., W3C or B3.
- [ ] Distinguish correlation ID, trace ID, span ID, and baggage.
- [ ] Preserve Composite Metadata so routing and tracing entries coexist.
- [ ] Propagate trace context per interaction; do not use SETUP as parent for every request.
- [ ] If using W3C over Spring RSocket, register a custom MIME type and decoder.
- [ ] Use Micrometer Propagator to inject/extract rather than hand-parsing traceparent.
- [ ] Create a new span on the responder and preserve the parent context properly.
- [ ] End spans on complete, error, or cancel.
- [ ] Configure Reactor Context Propagation for callbacks executing across threads.
- [ ] Propagate only allowlisted baggage free of sensitive data.
- [ ] Never use trace ID or correlation ID as metric labels.
- [ ] Test concurrent requests, thread switches, invalid metadata, and sampling.

## 19. Key Takeaways

- Correlation IDs support searching logs by application contract; trace IDs and span IDs power distributed tracing.
- W3C Trace Context uses `traceparent` and `tracestate`; baggage carries permitted application attributes.
- RSocket Composite Metadata allows routing, authentication, tracing, and application metadata to coexist.
- RSocket defines a Zipkin B3-compatible tracing metadata extension, which differs from W3C Trace Context.
- For W3C over Spring RSocket, configure an explicit metadata MIME type and decoder unless specialized instrumentation is present.
- Propagate trace context in per-interaction metadata; a shared connection can serve many concurrent traces.
- Use Micrometer `Propagator` to inject/extract carriers and create server spans from remote parent context.
- Reactor Context Propagation restores context across thread hops; never hold a ThreadLocal scope across an entire publisher.
- Baggage requires an allowlist, size limits, and no credentials or personal data.
- Keep trace ID and span ID in logs/traces rather than high-cardinality metric labels.

## References

- [W3C — Trace Context Recommendation](https://www.w3.org/TR/trace-context/)
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
- [Spring Boot — Observability and Context Propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Spring Framework — RSocket and Composite Metadata](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Micrometer Tracing — Propagator API](https://docs.micrometer.io/tracing/reference/api.html)
- [Micrometer Context Propagation — Purpose](https://docs.micrometer.io/context-propagation/reference/purpose.html)
- [RSocket Java — TracingMetadataCodec API](https://javadoc.io/doc/io.rsocket/rsocket-core/latest/io/rsocket/metadata/TracingMetadataCodec.html)
- [RSocket — Protocol Extensions](https://github.com/rsocket/rsocket)
