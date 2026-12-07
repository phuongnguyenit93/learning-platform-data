# ContextPropagators and TextMapPropagator

In a Java/Spring Boot application, a request typically traverses multiple components: an HTTP server receiving the request, a business service calling an HTTP client, a message producer sending an event, and a consumer processing the event in another process. Each process has its own memory and execution context. Without propagating contextual information across these boundaries, traces can be split into multiple fragments, logs cannot be correlated with spans, and business baggage fails to reach the services that need it.

OpenTelemetry Java uses **propagators** to encode information from `Context` into protocol metadata and restore that information on the receiving side. `ContextPropagators` is the container holding the propagators used by an `OpenTelemetry` instance. `TextMapPropagator` defines how to inject and extract context through a key-value carrier, such as HTTP headers or message headers.

A propagator neither creates spans nor sends telemetry to the Collector. It propagates context so that instrumentation on the receiving side can create spans with the appropriate relationships. Exporting spans, metrics, and logs remains the responsibility of the SDK exporters and their respective pipelines.

## 1. What problem does context propagation solve?

Suppose `order-service` receives `POST /orders` and then calls `payment-service`. On the Order Service side, instrumentation creates a server span and a client span. If the context is injected into the HTTP request, Payment Service can extract it and create a server span belonging to the same trace. The spans share the same `trace_id`, while each span has its own `span_id`.

```mermaid
sequenceDiagram
    participant Client
    participant Order as Order Service
    participant Payment as Payment Service
    Client->>Order: POST /orders
    Note over Order: SERVER span
    Order->>Payment: HTTP request + trace headers
    Note over Order: CLIENT span
    Note over Payment: Extract context, create SERVER span
    Payment-->>Order: HTTP response
    Order-->>Client: Response
```

Without propagation, Payment Service may create a new root span. Operators will see two separate traces even though both operations belong to the same business request. When propagation works, context crosses service boundaries and preserves the parent–child relationship.

Propagation also applies to messaging and asynchronous tasks. A producer can inject context into message headers; a consumer extracts context when receiving the message. For a batch consumer receiving multiple messages from different traces, links may be more appropriate than choosing a single message as the parent. Propagating context and choosing between a parent or links are two related but distinct decisions.

## 2. ContextPropagators and TextMapPropagator

The two APIs have different roles:

| API | Responsibility | Usage |
|---|---|---|
| `ContextPropagators` | Holds the propagators configured for an `OpenTelemetry` instance | Retrieve the active propagator via `getTextMapPropagator()` |
| `TextMapPropagator` | Defines how to write and read context from a key-value carrier | Call `inject()` on the sending side and `extract()` on the receiving side |
| `TextMapSetter<C>` | Provides the operation to write a field into a carrier of type `C` | Write header name and value into HTTP/message headers |
| `TextMapGetter<C>` | Provides operations to read a field and list keys from a carrier of type `C` | Read received metadata to restore context |

`ContextPropagators` is obtained from `OpenTelemetry.getPropagators()`. From there, the application retrieves the `TextMapPropagator` used for text-map carriers:

```java
TextMapPropagator propagator = openTelemetry
    .getPropagators()
    .getTextMapPropagator();
```

Typically, applications do not need to call these APIs directly for HTTP or messaging libraries already supported by the Java Agent/Spring instrumentation. Instrumentation handles injection and extraction automatically. Direct API usage is useful when integrating a custom transport, a custom carrier, or a library that lacks corresponding instrumentation.

## 3. Two core operations: inject and extract

`inject()` takes information from a `Context` and writes the required fields into the carrier. This is the operation on the sending side, before the request or message leaves the process.

`extract()` reads fields from the carrier and creates a `Context` containing the restored information. This is the operation on the receiving side, before creating a processing span or invoking logic that needs to inherit the context.

```java
TextMapPropagator propagator = openTelemetry
    .getPropagators()
    .getTextMapPropagator();

// Sending side
propagator.inject(Context.current(), carrier, setter);

// Receiving side
Context extracted = propagator.extract(Context.current(), carrier, getter);
```

`Context.current()` on the sending side typically holds the current span. On the receiving side, the context returned from `extract()` is used as the parent context for the server/consumer span or made current within the processing scope. `extract()` neither creates a span automatically nor makes the new context current; the application or instrumentation must perform span creation and manage `Scope`.

Standard propagators typically ignore missing or invalid headers according to the specification rules. Applications should not manually parse `traceparent` strings when a standard propagator is available.

## 4. Carrier and TextMapSetter

A carrier is the structure that holds protocol metadata. For HTTP, the carrier is usually request headers; for Kafka or other message brokers, the carrier is message headers. For a custom transport, the carrier may be a `Map<String, String>` or another key-value structure.

`TextMapSetter<C>` defines how the propagator writes a key-value pair into the carrier. For example, with a map:

```java
TextMapSetter<Map<String, String>> setter = (carrier, key, value) -> {
    if (carrier != null) {
        carrier.put(key, value);
    }
};
```

For an HTTP client, the setter calls the request builder's API to add or replace a header. For a message producer, the setter writes into message headers in the data type required by the broker. Do not write into the business payload body just to propagate trace context when the protocol already provides a dedicated metadata area.

## 5. TextMapGetter reading context from a carrier

`TextMapGetter<C>` provides two operations: `keys()` lists the existing field names, and `get()` reads the value by field name. For example, with a map:

```java
TextMapGetter<Map<String, String>> getter =
    new TextMapGetter<Map<String, String>>() {
        @Override
        public Iterable<String> keys(Map<String, String> carrier) {
            return carrier == null
                ? Collections.emptyList()
                : carrier.keySet();
        }

        @Override
        public String get(Map<String, String> carrier, String key) {
            if (carrier == null || key == null) {
                return null;
            }
            for (Map.Entry<String, String> entry : carrier.entrySet()) {
                if (entry.getKey().equalsIgnoreCase(key)) {
                    return entry.getValue();
                }
            }
            return null;
        }
    };
```

The example performs case-insensitive key lookup to match how HTTP headers are normally handled. Real carriers may expose their own API for reading headers; use that API and ensure `keys()` and `get()` observe the same set of fields.

## 6. Example of inject and extract with a Map

The following snippet illustrates a round-trip on a map carrier. In a real application, the map can be replaced with HTTP headers or message headers:

```java
Map<String, String> headers = new HashMap<>();

TextMapPropagator propagator = openTelemetry
    .getPropagators()
    .getTextMapPropagator();

// Send: read the current context and write metadata into the carrier.
propagator.inject(Context.current(), headers, setter);

// Receive: restore context from metadata.
Context extracted = propagator.extract(Context.root(), headers, getter);

Span serverSpan = tracer.spanBuilder("message.handle")
    .setParent(extracted)
    .setSpanKind(SpanKind.CONSUMER)
    .startSpan();

try (Scope scope = serverSpan.makeCurrent()) {
    handleMessage(message);
} finally {
    serverSpan.end();
}
```

In the example, `Context.root()` creates a clean base context for extraction. For frameworks that already manage context or when other context values must be preserved, use the appropriate base context according to your architecture. With automatic HTTP server instrumentation, there is no need to extract and create a server span again manually.

If you need to inspect the carrier after injection, you can check the keys produced by the propagator via `fields()`:

```java
Collection<String> fields = propagator.fields();
```

`fields()` indicates the field names that the propagator may write. Do not assume every propagator writes the same set of headers; the list depends on the standard and configuration in use.

## 7. W3C Trace Context

W3C Trace Context is the standard format for propagating trace identifiers over HTTP and protocols with similar metadata. The two main headers are `traceparent` and `tracestate`.

`traceparent` contains the format version, trace ID, parent ID, and trace flags. For example:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
```

In this example, the trace ID identifies the trace across services; the parent ID is the span ID of the sending operation; and trace flags contain flags such as sampled. `tracestate` is reserved for additional vendor-ecosystem information and may be absent.

OpenTelemetry Java provides `W3CTraceContextPropagator` to handle this specification:

```java
TextMapPropagator traceContextPropagator =
    W3CTraceContextPropagator.getInstance();
```

The propagator is responsible for formatting, validating, and restoring trace context according to the specification. Do not generate trace IDs or parent IDs manually to fill in missing headers. If a header is invalid, the receiving side must treat it as a context without a valid parent according to instrumentation policy.

## 8. W3C Baggage

Trace Context propagates trace identification and span relationships. **Baggage** propagates application-selected key-value pairs across service boundaries. For example, an application may propagate a workflow name or processing tier so downstream components can apply appropriate business policies.

OpenTelemetry Java provides `W3CBaggagePropagator`:

```java
TextMapPropagator baggagePropagator =
    W3CBaggagePropagator.getInstance();
```

Baggage is stored in the OpenTelemetry `Context` and injected/extracted via the `baggage` header. Baggage values do not automatically become span attributes, log fields, or metric attributes. To use a value in a span or log, the application must read it from context and explicitly write it to the appropriate signal.

Example of setting baggage in context:

```java
Baggage baggage = Baggage.current().toBuilder()
    .put("workflow.name", "checkout")
    .put("tenant.tier", "standard")
    .build();

try (Scope scope = baggage.storeInContext(Context.current()).makeCurrent()) {
    callDownstreamService();
}
```

This snippet illustrates storing baggage into the current context within a scope. When a propagator supporting W3C Baggage is configured, eligible values are propagated through the carrier upon injection. Only propagate values that are necessary and permitted to be shared across services.

Do not put access tokens, passwords, payment information, emails, personal data, or secrets into baggage. Headers can traverse multiple services, proxies, and logging systems. Baggage is neither a secure channel, an authentication mechanism, nor a trusted source for authorization. Limit size and entry count; filter or strip untrusted values at the trust boundary.

## 9. Combining multiple propagators

An application often needs to propagate both trace context and baggage. `TextMapPropagator.composite(...)` combines multiple propagators into a single composite propagator; `ContextPropagators.create(...)` installs that propagator on an `OpenTelemetry` instance.

```java
TextMapPropagator composite = TextMapPropagator.composite(
    W3CTraceContextPropagator.getInstance(),
    W3CBaggagePropagator.getInstance());

ContextPropagators propagators = ContextPropagators.create(composite);

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setPropagators(propagators)
    .build();
```

This example focuses on propagator configuration; a complete application also needs to configure a tracer provider, meter provider, Resource, and exporters. When a composite propagator is used, a single `inject()` or `extract()` call invokes the configured component propagators.

With SDK autoconfigure or the Java Agent, the list of propagators can be configured via the `OTEL_PROPAGATORS` property if supported by the integration and version in use. Common standard values include `tracecontext` and `baggage`. When using automatic mechanisms, check the defaults for your exact agent/starter version instead of instantiating a standalone propagator that the SDK does not use.

Do not configure two competing propagators that write the same header with different semantics. If you must support a legacy format during a migration period, clearly define precedence, conflict handling, and a deprecation deadline for the legacy format.

## 10. Integrating with HTTP in Java/Spring Boot

For HTTP libraries supported by the OpenTelemetry Java Agent or Spring instrumentation, injection and extraction are usually performed automatically. For example, client instrumentation reads the current context and writes trace headers into the request; server instrumentation reads headers and creates a server span with the remote parent.

If you need to integrate a custom HTTP client, you can inject before sending:

```java
Map<String, String> headers = new HashMap<>();
propagator.inject(Context.current(), headers, setter);

headers.forEach(requestBuilder::header);
```

On the receiving side, the framework or adapter reads headers into a carrier and extracts before creating the processing span. In Spring MVC/WebFlux, prefer instrumentation compatible with the framework to avoid creating duplicate server spans or forgetting to restore context across the request lifecycle.

Do not propagate trace context using query parameters or URL paths. Header metadata is more appropriate and avoids exposing trace IDs in access log URLs, cache keys, or browser history. If a gateway strips standard headers, configure the gateway to preserve the required headers and review its trust policy.

## 11. Integrating with messaging and custom carriers

With Kafka or other message brokers, the producer injects context into message headers before publishing. The consumer reads headers and extracts context before processing. The carrier API names depend on the client; the principle remains providing an appropriate `TextMapSetter` and `TextMapGetter`.

```java
TextMapSetter<Map<String, byte[]>> messageSetter = (carrier, key, value) ->
    carrier.put(key, value.getBytes(StandardCharsets.UTF_8));

TextMapGetter<Map<String, byte[]>> messageGetter =
    new TextMapGetter<Map<String, byte[]>>() {
        @Override
        public Iterable<String> keys(Map<String, byte[]> carrier) {
            return carrier.keySet();
        }

        @Override
        public String get(Map<String, byte[]> carrier, String key) {
            byte[] value = carrier.get(key);
            return value == null
                ? null
                : new String(value, StandardCharsets.UTF_8);
        }
    };
```

The map in the example simulates message headers with byte array values. Real broker APIs may support multiple headers with the same name or custom header types; the adapter must read the right value according to broker rules. Follow size limits and encoding rules. If messaging instrumentation already supports the client in use, let instrumentation manage propagation rather than adding a second layer of inject/extract.

For custom carriers, ensure the getter reads the exact values written by the setter, preserves the required fields, and handles repeated or missing headers according to transport conventions. Do not serialize the entire `Context` object into a message; only propagate the fields defined by the propagator.

## 12. Context propagation is not span links

Propagation transfers context via a carrier so the receiving side can continue or restore context. Span links record a reference relationship between the current span and one or more other `SpanContext`s. The two mechanisms often appear together but solve different problems.

| Scenario | Typically appropriate design |
|---|---|
| Synchronous HTTP request from Order to Payment | Inject/extract context so the server span continues the trace with a remote parent |
| Consumer processing a single message in a continuous flow | Propagate message context and create a span with the appropriate parent |
| Consumer processing a batch from multiple traces | Extract each message context, create a batch span, and add links to the sources |
| Independent background job needing to trace back to the scheduling request | Store the source context in an appropriate format and add a link to the job's root span |

Do not use links to hide inject/extract failures in a synchronous HTTP call that requires a parent–child relationship. Conversely, do not force a batch from multiple sources into a single parent just because a carrier can hold headers. Identify the causal model accurately before choosing how to create spans.

## 13. Trust boundaries and metadata protection

Trace headers and baggage often arrive from outside the process. An untrusted client can send a forged `traceparent`, oversized baggage, or values crafted to put pressure on logs and backends. Propagators handle standard formatting, but they do not turn incoming metadata into authenticated data.

At system boundaries, consider:

- Accepting only the required propagation headers from authorized sources.
- Stripping or overwriting untrusted metadata if security policy requires starting a new trace at the trust boundary.
- Limiting total header size and the number of baggage entries.
- Never using baggage as a basis for authentication, authorization, or selecting an authorized tenant.
- Never placing secrets or personal data into trace headers.
- Avoiding logging entire raw headers into access logs.
- Preserving trace context and baggage across gateways only when the trust policy allows it.

If a gateway starts a new trace at a trust boundary, it can record an association with the incoming context according to observability policy, while avoiding trusting arbitrary client-supplied trace IDs. This decision belongs to system security and tracing design, not a single universal setting for every application.

## 14. Common errors

| Symptom | Possible cause | How to check |
|---|---|---|
| Downstream creates a new trace | Client did not inject or server did not extract | Check `traceparent` at each hop and verify enabled instrumentation |
| Trace ID present but baggage missing | Baggage propagator not configured or key not in context | Check the composite propagator and `Baggage.current()` |
| Header does not appear | Carrier setter not invoked properly or request built before injection | Check injection order and client header API |
| Extract returns an invalid context | Header missing, malformed, or stripped by gateway | Check actual received values and standard propagator |
| Duplicate traces | Both agent and manual code inject/extract or create spans | Check automatic instrumentation before adding manual code |
| Context lost after thread switch | Task not wrapped or framework does not propagate context | Check executor/reactive context and corresponding instrumentation |
| Baggage does not reach target service | Propagator missing from configuration or middleware strips header | Check `OTEL_PROPAGATORS`, carrier fields, and gateway |
| Header too large | Baggage contains too many entries or long values | Limit entries, size, and propagation scope |
| Trace from external client is improperly trusted | Trust boundary not defined | Review extract policy, trace restart, and metadata filtering |

## 15. Testing inject/extract

A round-trip test confirms that the propagator writes to and reads from the carrier properly:

1. Create a test SDK configured with `W3CTraceContextPropagator` and `W3CBaggagePropagator`.
2. Create a span and make it current within a scope.
3. Put a non-sensitive baggage entry into the context.
4. Call `inject()` into a map or mock carrier.
5. Verify the expected fields appear in the carrier according to the propagator's `fields()`.
6. Call `extract()` from the carrier into a new context.
7. Verify the restored `SpanContext` has the same trace ID, span ID, and expected flags.
8. Verify the baggage key/value is restored accurately.
9. Test missing headers, malformed headers, mixed-case keys, and baggage exceeding limits.

In addition to unit tests, run integration tests over an actual HTTP client/server or message broker. Verify that middleware and gateways preserve headers, the receiving span has the appropriate parent, and context is restored throughout the entire lifecycle. If using the Java Agent, test against the exact agent version and libraries deployed in production because automatic behavior depends on supported instrumentation.

## 16. Diagnosing propagation in production

When a trace breaks between two services, you can trace the propagation path step by step:

1. Identify the client or producer span in the sending service.
2. Check which propagator is configured in the `OpenTelemetry` instance and whether the carrier was injected before sending.
3. Check whether gateways, proxies, or brokers preserve trace headers.
4. Check whether the receiving side extracts with the same standard and creates a span using the extracted context.
5. Confirm the receiving span has the matching trace ID and parent span ID.
6. If the trace continues but baggage is missing, check the baggage propagator separately and inspect the values in context.
7. If the failure only occurs in async callbacks or thread pools, check context propagation across thread boundaries.
8. If data comes from an untrusted external client, review the trust boundary policy.

Do not only check whether the `traceparent` header exists on the first request. Check at every hop, because an intermediate proxy or adapter can strip headers mid-flight. For messaging, verify the header is written onto the actual published message and that the consumer reads the exact message received.

## 17. Design principles

`ContextPropagators` defines the propagators used by an OpenTelemetry instance; `TextMapPropagator` provides the inject/extract API over a key-value carrier; `TextMapSetter` and `TextMapGetter` bridge that API to HTTP headers, message headers, or custom carriers. Use standard W3C propagators for trace context and baggage where appropriate, combine them into a unified configuration, and let automatic instrumentation handle supported libraries.

When integrating a custom transport, inject on the sending side and extract on the receiving side before creating spans. Preserve context across thread/asynchronous boundaries using compatible mechanisms, distinguish propagation from span links, and apply trust policies to external metadata. This enables traces and baggage to flow across Java/Spring Boot services while preserving execution relationships and bounding propagated data.
