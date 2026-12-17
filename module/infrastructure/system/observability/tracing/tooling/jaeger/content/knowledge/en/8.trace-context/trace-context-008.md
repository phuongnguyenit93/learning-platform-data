# Baggage, Span Attributes, and What Data Appears in Jaeger

When a request traverses multiple services, systems need to propagate certain contextual details so components know which execution flow the request belongs to. OpenTelemetry provides **trace context** to preserve relationships between spans and **baggage** to propagate small key-value pairs across service boundaries. Additionally, each span can carry **attributes**, **events**, status, and metadata describing the operation.

These three concepts are related but not synonymous:

- **Trace context** identifies the trace and current span, enabling downstream services to continue the same trace.
- **Baggage** carries metadata in context so downstream components can read and use it.
- **Span attributes** are data recorded directly onto a span, making them eligible to be stored and displayed in Jaeger.

A common point of confusion is that baggage does not automatically become a span attribute. Propagating baggage over HTTP does not mean those values will show up in the Jaeger UI. If you need to observe a baggage value in a trace, the application or instrumentation must selectively read and record it as a span attribute. Jaeger v2 stores and queries traces; what actually appears depends on the data the SDK sends, whether processors retain it, and which fields backend storage indexes for querying.

## Distinguishing Trace Context, Baggage, and Span Attributes

| Concept | Purpose | Scope | Automatically appears in Jaeger? |
| --- | --- | --- | --- |
| **Trace context** | Propagates trace ID, span ID, and tracing flags to connect spans | Across calls and processes | Trace ID, span ID, and span relationships are stored with the trace; headers are not necessarily displayed as attributes |
| **Baggage** | Propagates small metadata for downstream services to consume | Follows context across service boundaries | Not automatically; appears only if explicitly written as a span attribute or other span data |
| **Span attributes** | Describes a specific operation, request, dependency, and outcome | Attached directly to a single span | Yes, if the span is exported and the attribute is not stripped before storage |
| **Resource attributes** | Describes the service or workload producing telemetry | Shared across spans emitted by that resource | Can appear as service/process metadata or span resource |
| **Span events** | Records timestamped milestones within a span's lifecycle | Attached to one span at a specific point in time | Yes, if the event is exported and retained |

For example, a request might carry trace context and baggage like this:

~~~text
HTTP request
  traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
  tracestate: vendor=value
  baggage: tenant.tier=gold,experiment.variant=B
~~~

When a service receives the request, the OpenTelemetry propagator reads these headers to restore context. The new server span inherits the trace ID and sets its newly created span ID as the parent context for subsequent operations. Baggage can be read within the service to select execution branches or attach permitted attributes to spans. Without an explicit attribute-recording step, Jaeger still receives the trace but will not necessarily show the baggage values.

## W3C Trace Context: traceparent and tracestate

W3C Trace Context is the standard specification for propagating tracing information over HTTP. The two core headers are **traceparent** and **tracestate**.

### The traceparent header

The traceparent header contains four parts:

~~~text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
             |  |                                |                |
             |  trace-id                        parent-id        trace-flags
             version
~~~

- **version** specifies the header format version.
- **trace-id** identifies the trace across the entire processing flow.
- **parent-id** is the span ID of the operation that issued the current call.
- **trace-flags** contains flags such as sampled to represent the tracing decision propagated in context.

A receiving service should not mint a new trace ID when an incoming request already carries valid context. OpenTelemetry instrumentation extracts context and creates a new span with the appropriate parent–child relationship. If a gateway strips headers or a service uses an incompatible propagator, downstream services may start a different trace and Jaeger will display disconnected traces.

### The tracestate header

**tracestate** carries vendor-specific information accompanying trace context. It can be used by tracing systems to exchange supplementary state per vendor conventions. Do not use tracestate in place of trace ID, span ID, or baggage. Typical applications should not manually craft or edit tracestate; let the propagator manage it and enforce specification rules.

## Baggage: Metadata Propagated Across Services

Baggage is a collection of key-value pairs attached to OpenTelemetry context. When the propagator supports W3C Baggage, these values can be injected into the HTTP **baggage** header and extracted on the receiving service. Baggage is useful when small metadata needs to flow across multiple services without always appearing in business method signatures of every call.

For example, a request might carry:

~~~http
baggage: tenant.tier=gold,experiment.variant=B
~~~

Downstream services can read **tenant.tier** to select a service policy or read **experiment.variant** to identify an experiment branch. These values follow the request context. If an asynchronous task creates a fresh context or fails to inject/extract baggage, metadata may not reach the worker.

### How does baggage differ from span attributes?

Baggage is propagated metadata; span attributes are data written onto a span. Baggage can travel across multiple services without ever being recorded into the trace. Conversely, a span attribute is bound solely to the span where it is set; it does not automatically propagate to the next service.

| Scenario | Baggage | Span attribute |
| --- | --- | --- |
| Downstream service needs to read metadata | Suitable because it propagates with context | Does not automatically travel to other services |
| Want to view the value in Jaeger span details | Must be selectively copied to a span attribute | Displayed if stored |
| Want to avoid recording metadata into traces | Can propagate in context only | Do not use an attribute for that value |
| Need to search traces by value | Baggage alone is not searchable in Jaeger | Can be used as a search filter if the backend indexes that field |

Do not copy all baggage onto every span. Baggage can cross many services and produce large headers; copying everything to every span rapidly inflates trace size, storage cost, and data exposure risk. Record only allowlisted keys that have operational value and bounded cardinality.

### Setting and reading baggage in Java

With the OpenTelemetry Java API, you can derive baggage from the current context and activate it within a scope:

~~~java
import io.opentelemetry.api.baggage.Baggage;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

Baggage baggage = Baggage.current()
    .toBuilder()
    .put("tenant.tier", "gold")
    .put("experiment.variant", "B")
    .build();

try (Scope baggageScope =
         baggage.storeInContext(Context.current()).makeCurrent()) {
    // Instrumented calls inside this scope can propagate baggage
    // if W3C Baggage is enabled in the propagator.
    checkoutService.process();
}
~~~

Scope guarantees baggage remains active only within the designated block; exiting the scope restores the prior context. Never store baggage in static mutable fields or self-managed `ThreadLocal`s, as concurrent requests will leak context across threads.

To read baggage in a downstream service:

~~~java
String tenantTier = Baggage.current().getEntryValue("tenant.tier");
if (tenantTier != null) {
    // Use the validated value for appropriate business decisions.
}
~~~

Baggage is input arriving from an upstream request or service. Never treat baggage values as authenticated identity or access rights. If using it to select tenants, enforce authorization, or determine pricing, verify the value against an authoritative application source.

### Enabling W3C baggage propagation

With the OpenTelemetry Java agent, specify propagators explicitly:

~~~bash
OTEL_PROPAGATORS=tracecontext,baggage
~~~

With a manually initialized SDK, configure context propagators with both W3C Trace Context and W3C Baggage:

~~~java
import io.opentelemetry.api.baggage.propagation.W3CBaggagePropagator;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.context.propagation.TextMapPropagator;

ContextPropagators propagators = ContextPropagators.create(
    TextMapPropagator.composite(
        W3CTraceContextPropagator.getInstance(),
        W3CBaggagePropagator.getInstance()
    )
);

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setPropagators(propagators)
    .build();
~~~

This configuration is for an application-managed SDK. If a framework starter or the Java agent manages the global SDK, configure propagators through that component's mechanism instead of instantiating an extra SDK.

## Span Attributes: Data Recorded Directly Into the Trace

Span attributes are typed key-value pairs describing a specific operation. They are the primary data source enabling operators to understand what a span did, which dependencies it called, how it turned out, and under what conditions the request executed.

For example, an HTTP span might contain:

~~~text
Span: HTTP GET /orders/{orderId}
  http.request.method = "GET"
  http.route = "/orders/{orderId}"
  server.address = "orders-api"
  http.response.status_code = 200
  service.name = "orders-api"
  deployment.environment.name = "production"
~~~

Actual attribute names should follow the OpenTelemetry Semantic Conventions matching your instrumentation version. Do not invent custom names for standard attributes when a semantic convention already fits. Current HTTP conventions use keys like **http.request.method**, **http.response.status_code**, **url.path**, **http.route**, or **server.address** depending on span kind and context.

### Resource attributes vs. span attributes

Resource attributes describe the entity producing telemetry, such as a service, container, Pod, or environment. They are typically attached to all spans emitted by that resource.

Example resource:

~~~text
service.name = "checkout-api"
service.version = "1.4.2"
deployment.environment.name = "production"
k8s.namespace.name = "commerce"
k8s.pod.name = "checkout-api-7c9d8f6d7b-x2abc"
~~~

Span attributes describe a specific operation or request:

~~~text
http.request.method = "POST"
http.route = "/checkout"
http.response.status_code = 503
error.type = "upstream_timeout"
retry.count = 2
~~~

In Jaeger, resource/service metadata identifies workloads and distinguishes environments or versions. Span attributes clarify details of a single operation. Never use resource attributes for per-request values like request ID, trace ID, or user ID.

### Semantic conventions

OpenTelemetry Semantic Conventions standardize attribute names for HTTP, databases, RPC, messaging, exceptions, and many other operations. Using consistent conventions lets the Jaeger UI, queries, dashboards, and other telemetry systems interpret data uniformly.

Common attribute groups:

| Group | Example attributes | Meaning |
| --- | --- | --- |
| Service/resource | **service.name**, **service.version**, **deployment.environment.name** | Identifies service, version, and environment |
| HTTP | **http.request.method**, **http.response.status_code**, **http.route** | Request method, outcome, and route |
| Network | **server.address**, **server.port**, **network.peer.address** | Network endpoint or peer involved |
| Database | **db.system.name**, **db.operation.name**, **db.namespace** | Database system, operation, and namespace |
| RPC | **rpc.system**, **rpc.method**, **rpc.response.status_code** | RPC protocol and operation |
| Messaging | **messaging.system**, **messaging.destination.name**, **messaging.operation.type** | Broker, destination, and message operation |
| Error | **error.type**, **exception.type** | Error or exception type |

Attribute names may evolve between older and newer semantic convention versions. Consult the documentation for the instrumentation version deployed in your application; avoid mixing old and new names arbitrarily within the same system.

## Events, Status, Links, and Trace Structure

Beyond attributes, spans carry other important fields:

- **Name** describes the operation, e.g., **POST /checkout** or **inventory.reserve**.
- **Kind** indicates the span's role: INTERNAL, SERVER, CLIENT, PRODUCER, or CONSUMER.
- **Start/end time** marks start and end timestamps; duration is derived from these two timestamps.
- **Status** indicates whether the span succeeded, errored, or remains unset. On failure, the SDK can set ERROR and record an exception event.
- **Events** record timestamped milestones within a span, such as exceptions, retries, or business steps.
- **Links** connect a span to other spans/contexts without enforcing a parent–child relationship, useful for async processing or fan-in/fan-out.

Example creating an event and marking an error with OpenTelemetry Java:

~~~java
Span span = tracer.spanBuilder("payment.charge").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.addEvent("payment.request.sent");
    paymentClient.charge();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR, "payment request failed");
    throw exception;
} finally {
    span.end();
}
~~~

Events can appear in the span detail view in Jaeger. An event is not a standalone log record: it is bound to a span's lifecycle with a timestamp and attributes. When you need to store full log payloads or lengthy stack traces, use a logging backend and correlate logs via trace ID/span ID.

## What Data Actually Appears in the Jaeger UI?

The Jaeger UI displays trace data that Jaeger Query reads from storage. Commonly visible areas include:

| UI area | Data that can appear | Source |
| --- | --- | --- |
| Service list | Service names | Resource attribute **service.name** and stored span data |
| Operation list | Operation/span names and span kinds | Span name, kind, and indexed data |
| Trace search results | Trace ID, timestamp, duration, span count, service/operation, and selected tags | Traces/spans in storage and fields indexed by the backend |
| Timeline | Span order, parent–child hierarchy, start time, duration | Trace ID, span ID, parent span ID, and timestamps |
| Span details | Span name/kind, status, attributes, events, links, and resource/process metadata | Exported and persisted span data |
| Dependency graph | Service-to-service call relationships | Client/server spans and dependency data supported by backend/jobs |

Not every attribute automatically becomes an indexed search field. Filtering by tag depends on storage backend, index configuration, and Jaeger version. An attribute may appear when inspecting span details yet not appear in search filter dropdowns. Distinguish between **stored**, **displayed**, and **indexed for search**.

### Does baggage appear in Jaeger?

Normally, baggage is only propagated in context. Unless the application records baggage as a span attribute or event, Jaeger has none of that data to display. For example:

~~~text
HTTP request:
  traceparent: ...
  baggage: tenant.tier=gold

Exported span:
  name = "checkout.process"
  attributes:
    http.request.method = "POST"
    service.name = "checkout-api"
~~~

Here, downstream services can read **tenant.tier=gold**, yet Jaeger only sees fields actually present on the span. If you want to see tier in the trace, the application can write an allowlisted attribute:

~~~java
String tier = Baggage.current().getEntryValue("tenant.tier");
if (tier != null) {
    span.setAttribute("tenant.tier", tier);
}
~~~

Once the span is exported and stored, the **tenant.tier** attribute can appear in span details. It is searchable by tag only if the storage/query backend supports indexing that attribute.

## Choosing Which Data to Record on Spans

Do not record every available piece of data onto spans. Every attribute increases trace size and can raise storage/indexing costs. Pick data that answers operational questions:

- What operation is the request performing?
- Which service or dependency was called?
- What was the HTTP/RPC/database outcome?
- Were there retries, timeouts, or exceptions?
- Which environment, version, or processing branch did the request belong to?

Examples of useful attributes:

~~~text
service.name = "checkout-api"
http.request.method = "POST"
http.route = "/checkout"
http.response.status_code = 503
payment.provider = "provider-a"
retry.count = 2
experiment.variant = "B"
~~~

Keep route names templated such as **/orders/{orderId}** instead of URLs containing specific IDs. Use bounded-cardinality values for frequently searched attributes. For unique IDs, record them only when there is a clear investigative need, and consider structured metadata or links to external systems.

### Data that should never go into baggage or spans

Do not propagate or record sensitive values such as:

- Access tokens, session cookies, API keys, passwords, or private keys.
- Payment card numbers, personally identifiable information, or credentials.
- Full request/response bodies containing user data.
- Confidential tenant secrets or internal data unnecessary for operations.

Baggage can be forwarded through many services and across trust boundaries if a request invokes external systems. A service receiving untrusted baggage might also log or record those values onto spans. Therefore, allowlist specific keys across service boundaries, enforce size caps, and avoid using baggage as a general business data store.

### Cardinality and indexing costs

Cardinality is the number of distinct values an attribute can take. **service.name** typically has low, stable cardinality; **user.id**, **request.id**, **trace.id**, or URLs with embedded IDs can have very high cardinality.

Indexing too many high-cardinality attributes can cause backends to consume excessive memory, storage, and query time. Prioritize indexing fields commonly used for filtering such as service, operation, status, environment, or select business attributes with finite value sets. Index additional fields only after measuring impact and validating the use case.

## Copying Baggage into Span Attributes Safely

If you want to use baggage for metadata propagation while recording only a subset into Jaeger, use an allowlist. For example, copy only **tenant.tier** and **experiment.variant**, ignoring all other keys:

~~~java
Span span = tracer.spanBuilder("checkout.process").startSpan();
try (Scope scope = span.makeCurrent()) {
    Baggage baggage = Baggage.current();

    String tenantTier = baggage.getEntryValue("tenant.tier");
    if (tenantTier != null) {
        span.setAttribute("tenant.tier", tenantTier);
    }

    String variant = baggage.getEntryValue("experiment.variant");
    if (variant != null) {
        span.setAttribute("experiment.variant", variant);
    }

    checkoutService.process();
} finally {
    span.end();
}
~~~

This illustrates selective copying on a single span. To apply this uniformly across services, you can build a shared helper or instrumentation, while ensuring allowlisting, value validation, and length limits. Do not blindly copy all baggage onto every span.

Another option is using an OpenTelemetry Collector processor to add, rename, or delete span attributes based on policy. Processors operate solely on received span data; they cannot recover baggage if the application never injected it or the collector never received that header/context. Verify which components are included in your running distribution and configure processing ahead of the Jaeger exporter.

## Context Propagation Across HTTP, RPC, and Message Brokers

### HTTP

With HTTP client/server instrumentation, OpenTelemetry typically injects **traceparent**, **tracestate**, and **baggage** automatically when the corresponding propagators are enabled. If writing custom middleware, use the `TextMapPropagator` API to inject/extract rather than assembling headers manually.

Proxies and gateways must preserve required tracing headers. If you need to strip baggage from external clients for security reasons, establish a trust boundary: extract trace context per policy, filter baggage, and re-inject only permitted keys before calling internal services.

### RPC

With gRPC, metadata carries trace context and baggage. Enable instrumentation/interceptors on both client and server, and ensure proxies do not strip metadata. Metadata names and encoding are managed by the propagator.

### Message brokers

Producers must inject context into message headers before publishing; consumers extract context before creating processing spans. For messages processed long after publishing, baggage reflects metadata at publish time; consider whether the values remain valid when the consumer runs.

If a consumer aggregates multiple messages from different traces, use span links to connect the multiple source contexts. Do not merge differing baggage values into one value without clear business rules.

### Asynchronous tasks and thread pools

Context on the current thread does not automatically appear in newly spawned threads. For executors or async callbacks, use context task wrapping or corresponding instrumentation to propagate context. Propagating only a trace ID via a separate variable without full span context can cause inconsistent parent relationships and missing baggage.

## Diagnosing Missing Baggage or Attributes

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Downstream cannot read baggage | Baggage propagator disabled or header stripped by proxy | Check **OTEL_PROPAGATORS**, outbound/inbound baggage headers, and middleware |
| Trace is continuous but baggage is missing | Trace context is propagated, baggage propagator is unconfigured | Enable W3C Baggage in SDK/agent and check receiver/client settings |
| Baggage reaches downstream but is absent in Jaeger | Baggage was not copied into span attributes/events | Inspect span creation code and actually exported attributes |
| Attribute exists on span but is not searchable | Backend does not index that field or query lacks support | Open span details, check storage/index mapping and tag search support |
| Attribute disappears after Collector | Processor deletes, filters, or limits attributes | Check pipeline order, transform/filter processors, and exporter |
| Some spans have baggage while others lack it | Code copies baggage only on certain spans or context is lost across async boundary | Inspect scopes, executors, callbacks, and span creation points |
| Baggage header too large or request rejected | Too many key/values or overly long values | Limit entry count/size and propagate only essential keys |
| Untrusted baggage values appear | Clients can send their own baggage headers | Validate/allowlist values at the trust boundary before use |

Verification workflow:

1. Issue a test request with a non-sensitive baggage key/value, e.g., **tenant.tier=gold**.
2. Verify the sending application places baggage into context before calling downstream.
3. Inspect the baggage header on the outbound request and inbound request at the receiving service.
4. Confirm the receiving service reads the value via **Baggage.current()**.
5. If visibility in Jaeger is desired, verify the code writes the value as a span attribute.
6. Search the trace by service and time range, then open span details to confirm the attribute was stored.
7. If the attribute is absent, inspect processors, exporters, storage, and index/query configuration.

Trace context and baggage are two independent data layers. If the trace ID connects properly yet baggage does not arrive, investigate the baggage propagator. If baggage reaches the service yet does not appear in Jaeger, investigate the span attribute recording step. If the attribute is recorded on the span yet is unsearchable, investigate storage indexing capabilities.

## Best Practices

- Use W3C Trace Context to propagate trace ID and parent span context across services.
- Enable W3C Baggage only when there is a clear need to propagate small metadata via context.
- Treat baggage as potentially untrusted input; validate values before using them in critical decisions.
- Propagate only necessary keys and cap baggage size.
- Never put tokens, cookies, personally identifiable information, or secrets into baggage.
- Copy only allowlisted baggage onto span attributes when a specific observability use case exists.
- Follow OpenTelemetry Semantic Conventions for HTTP, database, RPC, and messaging attributes.
- Put **service.name**, version, and environment in resource attributes; put request-specific data in span attributes.
- Prefer low-cardinality attributes for searching; avoid indexing unique IDs without clear justification.
- Use events for important milestones within a span and a logging backend for detailed log payloads.
- Verify whether an attribute is stored, displayed, and indexed; these are three distinct capabilities.
- Inspect processors and storage because data can be dropped or remain unindexed before appearing in Jaeger.

## References

- [OpenTelemetry – Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry – Baggage](https://opentelemetry.io/docs/concepts/signals/baggage/)
- [OpenTelemetry Java – API](https://opentelemetry.io/docs/languages/java/api/)
- [OpenTelemetry Java – Instrumentation](https://opentelemetry.io/docs/languages/java/instrumentation/)
- [W3C – Trace Context](https://www.w3.org/TR/trace-context/)
- [W3C – Baggage](https://www.w3.org/TR/baggage/)
- [OpenTelemetry – Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/)
- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
