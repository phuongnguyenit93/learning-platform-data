# Injecting and Extracting Context Across Boundaries

## Learning Objectives

After this lesson, learners can:

- Explain why trace context must be propagated across HTTP, RPC, and messaging boundaries.
- Distinguish between inject/extract and span creation or telemetry export.
- Describe the roles of `TextMapPropagator`, `TextMapSetter`, and `TextMapGetter` in OpenTelemetry Java.
- Apply W3C Trace Context (`traceparent`, `tracestate`) and W3C Baggage appropriately.
- Integrate automatic propagation using the Java agent or perform it manually via the OpenTelemetry API.
- Control trust boundaries, baggage data, and sampling when receiving context from external systems.
- Test cross-service traces and diagnose propagation failures.

## Background

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context. When a request travels from `orders-api` to `inventory-api`, the two processes must share trace identification so spans in both services appear in the same trace.

Within a single process, OpenTelemetry uses `Context` to hold the current span and related values. When a request crosses a process boundary, Context does not travel across network calls automatically. The application must serialize the required context into a carrier, such as HTTP headers or message headers. The receiver reads the carrier and restores the context. These two operations are called **inject** and **extract**, respectively.

Propagation only transfers metadata that links work together. It does not send collected spans to a backend, nor does it automatically create new spans. Instrumentation or application code remains responsible for creating spans in each service; exporters and the Collector are responsible for transporting telemetry to storage.

## 1. Why are inject and extract needed?

Suppose `web-api` receives a request, calls `orders-api`, and then `orders-api` calls `inventory-api`. Each service runs in its own process. Without propagating trace context, each service may start an independent trace. Operators would see isolated telemetry fragments and have to manually infer that they belong to the same request.

When propagation works:

1. `web-api` has a current span and injects that span's context into the outgoing HTTP request.
2. `orders-api` extracts the context from HTTP headers.
3. Server instrumentation in `orders-api` creates a span based on the extracted context.
4. When `orders-api` calls `inventory-api`, client instrumentation injects the context of its current span.
5. `inventory-api` extracts the context and creates a span continuing the trace.

The trace ID is preserved across services; each span still gets its own span ID. As a result, the backend can display spans with parent-child relationships or links.

```mermaid
sequenceDiagram
    participant A as web-api
    participant B as orders-api
    participant C as inventory-api
    A->>B: HTTP request + traceparent
    Note over B: Extract context, create server span
    B->>C: HTTP request + updated traceparent
    Note over C: Extract context, create server span
    C-->>B: HTTP response
    B-->>A: HTTP response
```

The header at each step carries the context of the corresponding sending span. The trace ID remains unchanged, while the parent span ID updates whenever a new span is created.

## 2. Carrier and TextMapPropagator

### 2.1. What is a carrier?

A carrier is the container holding propagation data as it crosses a boundary. A carrier is usually a key-value structure:

- HTTP request/response headers.
- Message headers in Kafka, RabbitMQ, or JMS.
- gRPC metadata.
- A map or framework-provided object.

A carrier does not have to be a `Map<String, String>`. OpenTelemetry does not need to know the details of how a framework stores headers; it interacts with the carrier through getters and setters provided by the application or instrumentation.

### 2.2. TextMapSetter and TextMapGetter

In OpenTelemetry Java:

- `TextMapSetter<C>` writes a key-value pair into a carrier of type `C` during injection.
- `TextMapGetter<C>` reads values and lists keys from a carrier of type `C` during extraction.
- `TextMapPropagator` coordinates injection/extraction according to a propagation format.

A propagator can handle trace context, baggage, or a combination of multiple formats. Applications should use the propagator configured by the SDK/agent rather than parsing headers with custom logic.

### 2.3. General inject/extract flow

```text
Sender                                  Receiver
------                                  --------
Context.current()                       Incoming carrier
       |                                      |
       v                                      v
TextMapPropagator.inject(...)          TextMapPropagator.extract(...)
       |                                      |
       v                                      v
Carrier headers/message metadata        Extracted Context
       |                                      |
       v                                      v
Send request/message                    Create server/consumer span
```

Inject reads the current context and writes the fields to propagate into the carrier. Extract reads the carrier and returns a new Context; to use that context as current, the application must activate it via a Scope or pass it as the parent when creating a span.

## 3. W3C Trace Context

W3C Trace Context is the standard format for propagating trace information over HTTP and other carriers. The two main headers are:

| Header | Role |
|---|---|
| `traceparent` | Carries the trace ID, parent span ID, and trace flags. |
| `tracestate` | Carries extended state used by vendors or tracing systems in W3C format. |

### 3.1. Structure of `traceparent`

A version `00` `traceparent` value has the form:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Components:

1. `00`: header format version.
2. `4bf92f3577b34da6a3ce929d0e0e4736`: 32-hex-character trace ID.
3. `00f067aa0ba902b7`: 16-hex-character parent span ID.
4. `01`: trace flags; the sampled bit is represented in this flags byte.

Trace ID and span ID must not be all zeros. The header must conform to W3C formatting and validation rules. Do not manually concatenate strings or replace parent span IDs; let the propagator handle it.

### 3.2. `tracestate`

`tracestate` allows vendors to propagate additional state via members that follow W3C naming and size rules. Typical applications do not need to create or modify `tracestate`. Preserve it across boundaries when supported by the propagator, and do not use it to pass arbitrary business data.

### 3.3. Trace flags and sampling

Trace flags include the sampled bit to indicate the sampling decision propagated in the trace context. With a parent-based sampler, the decision from the remote parent can affect whether child spans are recorded. Therefore, externally received context can influence the volume of telemetry recorded.

Do not treat the sampled flag as a security mechanism or proof that a request is trusted. Sampling policies must be designed according to trust boundaries and operational requirements. Tail sampling in the Collector can make decisions based on the entire trace after receiving all spans, though the architecture must still ensure spans of the same trace reach the right processing unit.

## 4. W3C Baggage

Baggage is a set of key-value pairs that can be propagated alongside trace context across service boundaries. It is suitable for small metadata that needs to travel with a request across multiple services, such as an allowed classification group or a workflow version code.

Example header:

```http
baggage: tenant-tier=gold,workflow=checkout-v2
```

Baggage differs from span attributes:

| Baggage | Span attributes |
|---|---|
| Injected/extracted across boundaries if supported by the propagator. | Attached to a specific span in telemetry. |
| Follows the request/context and can be read by multiple services. | Describes a single span or operation. |
| Can increase header size and is sent to downstream services. | Exported with the span depending on sampling and processors. |
| Requires controlling keys/values, trust, and privacy. | Requires controlling cardinality, size, and sensitive data. |

Baggage does not automatically become a span attribute in every configuration. If a baggage member must be recorded on a span, use explicit instrumentation or a configured span processor and select only safe keys.

### 4.1. Do not use Baggage to store secrets

Baggage can pass through multiple services, proxies, gateways, and intermediate logs. Do not place passwords, access tokens, session cookies, emails, phone numbers, or personal payloads into baggage. Do not use baggage to make authorization decisions or replace authentication.

Limit the number of keys, value size, and total header size. Allow only agreed-upon keys; filter or strip untrusted baggage at ingress if needed.

## 5. Configuring propagators in OpenTelemetry Java

OpenTelemetry Java provides propagators for W3C Trace Context and W3C Baggage. They can be combined using a composite propagator.

Example explicit configuration when building the SDK manually:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.baggage.propagation.W3CBaggagePropagator;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.sdk.OpenTelemetrySdk;

ContextPropagators propagators = ContextPropagators.create(
    TextMapPropagator.composite(
        W3CTraceContextPropagator.getInstance(),
        W3CBaggagePropagator.getInstance()));

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setPropagators(propagators)
    // Configure tracer, meter and logger providers here.
    .build();
```

This snippet illustrates attaching a composite propagator to the SDK; the application must configure providers and exporters according to the environment. The Java agent or SDK autoconfigure may already configure default propagators. Before overriding them, check the current configuration and the list of propagators supported by your version.

With the Java agent, the propagator list can be configured via `OTEL_PROPAGATORS` in supported versions. Common values include `tracecontext`, `baggage`, and `b3`; defaults and specific support should be verified against your agent version. Enable only the formats needed to interoperate with surrounding systems.

## 6. Manual injection into an HTTP request

In applications using the Java agent or supported HTTP instrumentation, inject/extract typically happens automatically. When integrating an uninstrumented transport or HTTP client, you can use `TextMapPropagator`.

Example with a `Map<String, String>` carrier:

```java
Map<String, String> headers = new HashMap<>();

TextMapSetter<Map<String, String>> setter = Map::put;

TextMapPropagator propagator = openTelemetry.getPropagators()
    .getTextMapPropagator();

propagator.inject(Context.current(), headers, setter);

httpClient.send(request.withHeaders(headers));
```

This example assumes `openTelemetry` and `httpClient` are already configured, and `request.withHeaders(...)` is an illustrative HTTP client API. In real applications, the setter must write into the client's actual header collection. Inject context while the current client span is active so downstream receives the right parent span.

### 6.1. Creating the client span before injecting

If the trace should represent the outgoing HTTP call, the client span should be created and activated before injecting. Then `Context.current()` holds the client span; the downstream server span can become a child of the client span.

```java
Span clientSpan = tracer.spanBuilder("GET inventory-api/items/{sku}")
    .setSpanKind(SpanKind.CLIENT)
    .startSpan();

try (Scope scope = clientSpan.makeCurrent()) {
    Map<String, String> headers = new HashMap<>();
    propagator.inject(Context.current(), headers, Map::put);
    return httpClient.get(inventoryUrl, headers);
} catch (RuntimeException error) {
    clientSpan.recordException(error);
    clientSpan.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    clientSpan.end();
}
```

This is a simplified example; in production, use built-in HTTP client instrumentation if the library is supported, because that instrumentation also handles span names, semantic conventions, status, and protocol errors.

## 7. Extracting from an HTTP request in the receiving service

The receiving side uses a getter to read headers and calls `extract`. Using `Map<String, String>` as the carrier again:

```java
TextMapGetter<Map<String, String>> getter = new TextMapGetter<>() {
    @Override
    public Iterable<String> keys(Map<String, String> carrier) {
        return carrier.keySet();
    }

    @Override
    public String get(Map<String, String> carrier, String key) {
        return carrier.get(key);
    }
};

Context extracted = propagator.extract(Context.root(), headers, getter);

Span serverSpan = tracer.spanBuilder("POST /orders")
    .setSpanKind(SpanKind.SERVER)
    .setParent(extracted)
    .startSpan();

try (Scope scope = serverSpan.makeCurrent()) {
    return orderService.submit(request);
} finally {
    serverSpan.end();
}
```

In real server frameworks, instrumentation typically extracts context and creates the server span automatically. The example above demonstrates the principle for a custom-built transport; do not add a manual server span if the agent or framework already creates one for the same request.

`Context.root()` serves as the base context for extraction. If the application has a valid base context that must be retained, pass that context by design; do not use the current context of another request as the base for a new request.

## 8. Propagation over messaging

HTTP headers are not the only carrier. With Kafka, RabbitMQ, or JMS, trace context is usually stored in message headers.

### 8.1. Producer inject

Before sending a message, producer instrumentation or application code injects context into message headers. The context should be the current context of the producer span.

```java
Map<String, String> messageHeaders = new HashMap<>();
propagator.inject(Context.current(), messageHeaders, Map::put);
messageBroker.publish("orders.created", payload, messageHeaders);
```

`messageBroker.publish(...)` is an illustrative API. With real brokers, the setter must convert key-value pairs into the broker's header format; some brokers use byte arrays instead of String.

### 8.2. Consumer extract

The consumer reads headers, extracts context, and then creates the consumer/process span. If broker instrumentation already does this, do not create a second consumer span.

```java
Context messageContext = propagator.extract(
    Context.root(), messageHeaders, messageHeaderGetter);

Span consumerSpan = tracer.spanBuilder("orders.created process")
    .setSpanKind(SpanKind.CONSUMER)
    .setParent(messageContext)
    .startSpan();

try (Scope scope = consumerSpan.makeCurrent()) {
    orderHandler.handle(payload);
} finally {
    consumerSpan.end();
}
```

This is the single-message, single-parent-context model. When processing a batch containing multiple messages from different traces, a span cannot have multiple parents. In that case, create a batch-processing span with links to the source `SpanContext`s.

### 8.3. Retries and dead-letter queues

When a message is retried or moved to a dead-letter queue, decide which context continues to propagate. You can keep the original processing trace context and add spans/events describing the retry, or start a new trace with a link to the original context if the work has decoupled. Do not overwrite trace headers with unknown data, and avoid letting retries build an unreadable, unbounded parent chain.

## 9. Propagation over RPC and Java frameworks

For gRPC, RPC metadata acts as the carrier. gRPC instrumentation can automatically inject/extract W3C Trace Context or the configured propagator. If implementing interceptors manually, use `TextMapPropagator` with getters/setters matching metadata and avoid parsing `traceparent` by hand.

For Spring Boot:

- Spring MVC and HTTP clients can be supported automatically by the Java agent or Spring instrumentation.
- WebClient/WebFlux requires propagation compatible with the reactive context and instrumentation version.
- Kafka, RabbitMQ, and JMS require instrumentation matching the broker/client version or custom propagation adapters.
- `@Async`, executors, and `CompletableFuture` are in-process boundaries; they require in-process context propagation. Do not inject HTTP headers for a task that merely switches threads within the same JVM.

Check the list of supported instrumentations for your Java agent and framework before writing manual adapters. Some libraries have specialized hook APIs and do not use the same carrier abstraction as HTTP.

## 10. Baggage in Java

OpenTelemetry Java provides the Baggage API to create and read key-value pairs attached to Context.

Example creating baggage:

```java
Baggage baggage = Baggage.builder()
    .put("workflow", "checkout-v2")
    .put("tenant-tier", "gold")
    .build();

Context contextWithBaggage = baggage.storeInContext(Context.current());

try (Scope scope = contextWithBaggage.makeCurrent()) {
    callDownstreamService();
}
```

When the W3C Baggage propagator is configured, injecting the current context can put permitted baggage members into the `baggage` header. In the receiving service, extraction restores baggage into the context.

### 10.1. Reading baggage

```java
Baggage baggage = Baggage.current();
String workflow = baggage.getEntryValue("workflow");
```

The value may not exist; handle `null` or use an appropriate default. Do not assume every request carries baggage or that every upstream caller is trusted.

### 10.2. Baggage is not free internal metadata

On every inject, baggage can be sent downstream. Large baggage increases header size, affects proxies, and may exceed gateway limits. Propagate only useful keys, enforce size limits, and avoid copying all request metadata into baggage.

Do not use baggage to propagate authentication info, access permissions, or personal data. If baggage arrives from the internet or an untrusted tenant, filter/allow-list it before forwarding.

## 11. Trust boundaries and propagation security

Trace headers and baggage are input data from other systems. They are useful for observability but must not be treated as a source of authentication.

Principles:

- Do not use trace ID, sampled flag, or baggage to grant access permissions.
- Define which ingresses are allowed to retain a remote parent and which ingresses must start a new trace or apply separate policies.
- Restrict baggage keys via an allow-list; remove disallowed keys before forwarding.
- Do not write tokens, cookies, emails, phone numbers, or sensitive payloads into baggage.
- Limit header size and handle malformed headers safely.
- Avoid letting arbitrary clients force sampling rates via trace flags; configure samplers to match trust boundaries.
- Do not log full headers containing credentials or sensitive data.

Standard propagators validate syntax and ignore invalid contexts according to implementation behavior. However, syntax validation does not mean the data comes from a trusted source. Trust policies must be enforced at the gateway, middleware, or instrumentation layer.

## 12. Sampling and propagation

Trace context contains trace flags, including the sampled bit. When downstream receives context, a parent-based sampler can follow the parent's decision. This keeps services within the same trace more consistent.

A few points to keep in mind:

- If upstream does not sample a trace, a downstream parent-based sampler typically does not record child spans under that policy.
- If upstream samples, downstream can continue recording spans so the trace is not broken.
- Head sampling decides early, typically based on the context and attributes available at the start.
- Tail sampling decides after the Collector observes the trace; it requires gathering all spans of the same trace and configuring appropriate resources.
- Baggage should not be used as an arbitrary mechanism to override sampling policies.

In systems with multiple trust domains, decide whether to accept the remote sampled flag. This policy depends on the gateway and cost/investigation requirements; external clients should not by default have the power to force the system to record full traces.

## 13. Common propagation errors

| Symptom | Possible cause | How to check |
|---|---|---|
| Each service has a different trace ID | Header not injected, stripped by proxy, or receiver failed to extract. | Check `traceparent` on outgoing and incoming requests. |
| Same trace ID but wrong parent-child | Injected before client span became current or stale context used. | Check timing of client span creation/activation and parent span ID. |
| Downstream has no spans | Instrumentation not enabled, sampler dropped, or request never reached service. | Check agent logs, sampler, server instrumentation, and exporter. |
| Baggage does not appear | `baggage` propagator not enabled, key filtered, or carrier dropped header. | Check `OTEL_PROPAGATORS`, headers, and allow-list configuration. |
| HTTP 431 or request rejected | Headers too large, often due to baggage or excess metadata. | Measure header size; reduce keys/values and cap baggage. |
| Trace broken across messaging | Producer did not inject or consumer did not extract message headers. | Check broker header encoding and instrumentation version. |
| Trace split after gRPC | Metadata propagation not configured or interceptor did not run. | Check gRPC metadata and client/server interceptors. |
| Unusual spike in trace volume | Remote sampled flag trusted too broadly or sampler misconfigured. | Check trust boundaries and parent-based sampling policy. |

## 14. Testing inject/extract in Java

Tests should verify that data is written into the carrier and context is accurately restored on the receiving side.

### 14.1. Unit test with a Map carrier

A basic test can:

1. Create a span and activate it as current.
2. Inject context into `Map<String, String>` using a setter.
3. Verify `traceparent` is present and validly formatted.
4. Extract the map into `Context.root()` using a getter.
5. Create a new span with the extracted context as parent.
6. Verify the trace ID is preserved and the parent span ID equals the injected span ID.

Do not validate `traceparent` strings by writing a custom parser in production code. In tests, you can assert header presence and verify the post-extract context via the OpenTelemetry API.

### 14.2. HTTP integration test

Run two test services. Send a request through service A to service B and verify:

- Service A's server span and client span share the same trace ID.
- Service B's server span has the matching trace ID.
- Service B's parent span ID references service A's client span when the instrumentation model uses that parent-child relationship.
- The `service.name` Resource differs per service while the trace ID is preserved end-to-end.

### 14.3. Messaging integration test

Send a message with trace context in headers; the consumer extracts and creates a processing span. Verify trace ID, parent, or links according to the chosen model. Verify retry and dead-letter flows do not unexpectedly drop or overwrite context.

### 14.4. Trust boundary testing

Send baggage containing both allowed and disallowed keys. Verify ingress only forwards keys on the allow-list. Test malformed `traceparent`, oversized baggage, and headers with invalid data; the application must handle them safely and not log secrets.

## 15. Implementation workflow for Java/Spring Boot

1. **Inventory boundaries.** List HTTP, RPC, messaging, and other transports the request traverses.
2. **Select propagators.** Use W3C Trace Context and enable baggage only when specifically needed; add other formats only when required by integrating systems.
3. **Identify instrumentation owner.** Check whether the Java agent or framework already handles inject/extract automatically.
4. **Add manual code where needed.** Use `TextMapPropagator` with carrier-appropriate getters/setters; do not parse headers manually.
5. **Design baggage policy.** Allow-list keys, limit sizes, and exclude sensitive data.
6. **Design trust and sampling.** Decide how to handle remote parents and sampled flags at ingress.
7. **Test across services.** Verify trace ID, parent span ID, links, and per-service Resources.
8. **Monitor operations.** Watch header sizes, propagation failures, sampling rates, and the exporter/Collector pipeline.

## 16. Common misconceptions

- **Inject sends spans to the backend.** Inject only writes context metadata into a carrier; exporters send telemetry.
- **Extract creates a server span automatically.** Extract only returns a Context; instrumentation or application code creates spans from that context.
- **Traceparent is all of telemetry.** It only carries trace ID, parent span ID, and flags; it contains no span attributes or events.
- **Baggage is the same as span attributes.** Baggage is propagated across boundaries; span attributes describe a specific span.
- **Baggage is a safe place to send tenant/user secrets.** Baggage can be forwarded to many services and is not an authenticated channel.
- **Every HTTP client needs manual inject code.** The Java agent or framework instrumentation usually handles this for supported libraries.
- **Context propagation in executors and over HTTP are the same thing.** Executors need in-process context wrapping; HTTP needs inject/extract via a carrier.
- **Remote sampled flags are always trustworthy.** Sampling decisions from remote contexts must be evaluated against trust boundaries.

## 17. Self-assessment checklist

- [ ] I can explain inject, extract, and carrier.
- [ ] I know the roles of `TextMapPropagator`, `TextMapSetter`, and `TextMapGetter`.
- [ ] I understand the structure and role of `traceparent` and `tracestate`.
- [ ] I can distinguish W3C Baggage from span attributes.
- [ ] I know the Java agent can automate propagation for supported instrumentation.
- [ ] I can inject/extract manually with an appropriate carrier when needed.
- [ ] HTTP, RPC, and messaging all propagate context via proper metadata.
- [ ] I restrict baggage keys, size, and sensitive data.
- [ ] I have a trust policy for remote parents and sampled flags.
- [ ] I test trace IDs, parent span IDs, and links across multiple services.

## Conclusion

Inject and extract connect tracing context across process boundaries. `TextMapPropagator` uses a setter to write context into a carrier on the sending side and a getter to restore context on the receiving side. W3C Trace Context carries the trace ID, parent span ID, and flags; W3C Baggage propagates small, permitted metadata. In Java/Spring Boot, the Java agent typically handles propagation automatically for supported libraries, while `TextMapPropagator` helps integrate custom transports. Separate propagation from span creation and telemetry export, while controlling trust boundaries, baggage, sampling, and header sizes. When inject/extract is tested end-to-end, traces can follow requests across HTTP, RPC, and messaging to support system-wide diagnostics.
