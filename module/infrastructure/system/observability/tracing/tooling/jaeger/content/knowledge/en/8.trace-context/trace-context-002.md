# W3C traceparent, tracestate, and Compatibility with Integrated Systems

Distributed tracing only works effectively when services can attach their spans to the same trace. In a request flowing through a gateway, Java services, a message broker, and downstream services, each component must propagate and accept tracing context consistently. W3C Trace Context standardizes how trace identifiers and state information are carried across these boundaries using two main HTTP headers: `traceparent` and `tracestate`.

Jaeger v2 ingests spans that have been instrumented and sent over OTLP. It stores Trace ID, Span ID, parent–child relationships, and span data for querying. Reading `traceparent` from incoming requests, creating child spans, and writing context into outgoing requests are typically handled by the OpenTelemetry SDK, Java agent, framework instrumentation, or propagation library. Therefore, cross-system compatibility depends on the propagator in each service and how proxies, gateways, and message brokers forward metadata.

This lesson explains the W3C Trace Context format, how `traceparent` and `tracestate` change across each hop, how to configure propagators in Java/OpenTelemetry, and approaches for integrating with systems using B3 or legacy Jaeger headers. You will also practice inspecting headers and diagnosing split traces or broken relationships between services.

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of W3C Trace Context in distributed tracing.
- Read and inspect `traceparent`, Trace ID, Parent ID, and trace flags formatting.
- Understand how child context is created when a service receives a request and calls another service.
- Explain the purpose and limits of `tracestate`.
- Distinguish `tracestate` from W3C Baggage.
- Configure the W3C propagator in the OpenTelemetry Java agent or SDK.
- Integrate systems using W3C, B3, or legacy Jaeger formats via appropriate conversion strategies.
- Inspect propagation across HTTP, gRPC, proxies, and message brokers.
- Diagnose fragmented traces, stripped headers, or invalid contexts.

## 1. What Problem Does Trace Context Solve?

A trace represents the execution journey of a request or workflow. Each service creates spans to describe its local operations. For Jaeger to display these spans as a unified trace, services must know which trace the current request belongs to and how the current span relates to the preceding span.

For example, a checkout request flows through these components:

```mermaid
flowchart LR
    A["Client"] --> B["API Gateway"]
    B --> C["Order Service"]
    C --> D["Payment Service"]
    C --> E["Inventory Service"]
    D --> F["Payment Provider"]
```

If the gateway creates a Trace ID but does not propagate context to the Order Service, the Order Service may start a new trace. Jaeger will then display two independent traces instead of one journey. If the Order Service propagates context properly to Payment and Inventory, their spans can be linked into the same trace.

W3C Trace Context defines a vendor-neutral format for transmitting trace identification information over HTTP-based protocols. Instrumentation libraries can read the incoming context, set it as the parent for a new span, and inject the new context into the next call.

W3C Trace Context does not create spans or send spans to Jaeger on its own. It solely transports correlation information. The OpenTelemetry SDK/agent uses this information to construct span relationships; the exporter sends created spans over OTLP; Jaeger stores and queries the data.

## 2. Structure of the traceparent Header

The `traceparent` header carries the format version, Trace ID, Parent ID, and trace flags. For the current version `00`, the structure takes the form:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

General structure:

```text
version-trace-id-parent-id-trace-flags
```

| Component | Length in version 00 | Meaning |
|---|---:|---|
| `version` | 2 hex characters | Trace Context format version |
| `trace-id` | 32 hex characters | 128-bit trace identifier |
| `parent-id` | 16 hex characters | 64-bit parent span identifier |
| `trace-flags` | 2 hex characters | Control flags or trace processing hints |

Hyphens separate the four parts. With version 00, the header is 55 characters long. Hexadecimal characters are transmitted in lowercase per W3C normalization rules.

### Trace ID

The Trace ID is 16 bytes long, represented as 32 hex characters. It identifies the entire trace and must remain unchanged across spans belonging to the same journey.

Example:

```text
4bf92f3577b34da6a3ce929d0e0e4736
```

An all-zero Trace ID is invalid. An SDK starting a new trace must generate a random identifier of full length and avoid the all-zero value. When a service accepts a valid context, it preserves the parent trace's Trace ID and uses it for child spans.

### Parent ID

The Parent ID is 8 bytes long, represented as 16 hex characters. It is the Span ID of the previous operation in the parent–child relationship. An all-zero value is invalid.

When service B receives a request with `traceparent` from service A, B's SDK uses the Parent ID in the header as the remote parent. B then creates a new span with its own Span ID. When B calls service C, B injects a new `traceparent`: the Trace ID stays the same, while the Parent ID is replaced by the Span ID of the active span in B.

Therefore, you should not copy the incoming request's `traceparent` header verbatim to downstream requests after creating a new span. Instrumentation must inject the current span's context so that the trace accurately reflects the parent–child relationship.

### Trace flags

Trace flags is one byte represented by two hex characters. In version 00, the lowest bit (bit 0) is the sampled flag:

| Common value | Meaning of the sampled bit |
|---|---|
| `00` | Sampled bit is 0 |
| `01` | Sampled bit is 1 |

For example, a header ending in `01` indicates that the sampled flag is set. Other bits are reserved for future extensions and should not be assigned custom meanings outside the specification of the Trace Context version in use.

The sampled flag propagates a sampling decision or hint across service boundaries. It is not proof that the span was successfully exported, that the collector received it, or that storage persisted it. A trace with the sampled flag set may still fail to appear in Jaeger if the exporter errors, a processor drops data, or the backend fails to write.

## 3. Validation Rules and traceparent Handling

For version 00, a valid `traceparent` must have the exact structure and length. ID fields must be valid hex and must not be all zeros. Version `ff` is reserved and invalid. If the header is malformed, the receiver must discard the invalid context rather than attempting to guess its meaning.

Several edge cases to watch out for:

- Missing header: the application typically starts a new trace when beginning an instrumented operation.
- Wrong length or non-hex characters: discard that context and start a new trace according to SDK policy.
- All-zero Trace ID or Parent ID: invalid context.
- Multiple conflicting `traceparent` headers: do not pick a value at random; handle according to W3C rules and the propagation library.
- Unsupported version: do not interpret extended fields under version 00 assumptions.
- Header modified or truncated by a proxy: check header size limits and forwarding rules at each hop.

Do not write a custom Trace Context parser in business application code when the OpenTelemetry SDK is available. Custom parsers easily miss malformed header cases, newer versions, or normalization rules.

### Example header inspection

Suppose an incoming request contains:

```http
GET /orders/42 HTTP/1.1
Host: order.internal
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Interpretation:

- Version: `00`.
- Trace ID: `4bf92f3577b34da6a3ce929d0e0e4736`.
- Remote parent Span ID: `00f067aa0ba902b7`.
- Sampled flag: bit 0 is set.

If Order Service creates a new server span, that span has the Trace ID above but a new Span ID. When calling Payment Service, the injected context will carry this new Span ID as the Parent ID.

## 4. Lifecycle of traceparent Across Multiple Services

A request traversing multiple services produces a chain of contexts. Each service receives the previous span's context, creates a local span, and injects the new span's context into the downstream call.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant O as Order Service
    participant P as Payment Service
    C->>G: Request
    Note over G: Create trace T, span G
    G->>O: traceparent(T, span G)
    Note over O: Create span O, parent=G
    O->>P: traceparent(T, span O)
    Note over P: Create span P, parent=O
    P-->>O: Response
    O-->>G: Response
    G-->>C: Response
```

Identifiers change at each hop:

| Hop | Trace ID | Parent ID in outgoing header |
|---|---|---|
| Gateway → Order | Preserves Trace ID T | Gateway's Span ID |
| Order → Payment | Preserves Trace ID T | Order's Span ID |
| Payment → Provider | Preserves Trace ID T | Payment's Span ID |

The Trace ID stays constant. The Parent ID is updated to point to the current span issuing the next call. Each service generates its own Span ID for its operation.

If a service simply forwards a request without instrumentation, it can pass through the existing context. If the service creates a span, the instrumentation library should inject the active context so downstream operations become children of that span.

### Asynchronous relationships

With message queues, the producer injects context into message metadata or message headers. The consumer extracts context from the message before creating the processing span. This correlates producer and consumer via the same Trace ID.

With fan-out, one operation may emit multiple messages. Consumers create independent spans per message. In some workflows, the logical relationship fits a span link better than a simple parent–child tree, especially when a consumer aggregates multiple messages from different traces.

Do not place trace context inside the business payload if the broker supports dedicated metadata/headers. Metadata keeps transport concerns separate from the application data schema.

## 5. Tracestate: Vendor-Specific State Information

The `tracestate` header carries supplementary state information used by tracing vendors or components in the system. It accompanies `traceparent` but does not replace Trace ID, Parent ID, or trace flags.

Example:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: acme=opaquevalue,congo=t61rcWkgMzE
```

Each member has the form `key=value`. The key identifies the vendor or namespace; the value is opaque data per that vendor's convention. A service that does not understand another vendor's member should not arbitrarily interpret or alter its value.

Important W3C rules:

- Total length of the `tracestate` header must not exceed 512 characters.
- The list must contain no more than 32 members.
- Keys within the same list must be unique.
- Values are treated as opaque by vendors that do not own the key.
- When adding or updating members, W3C ordering and formatting rules must be followed.
- When the header is invalid or exceeds limits, implementations handle it per standard rules; do not arbitrarily keep a partial list and assume state integrity.

### Why preserve tracestate?

A system may use multiple tracing backends or vendors during a migration. A vendor may store sampling, routing, or internal state information in its member. When a request passes through a service not using that vendor, the service should still preserve members it does not manage if its implementation supports it and the header remains valid.

If a service strips the entire `tracestate`, the Trace ID can still be stitched properly, but vendor-specific information may be lost. This can affect sampling or compatibility across observability systems.

Do not create arbitrary keys to store business data. Tracestate is meant for tracing state according to vendor conventions; business data belongs in span attributes or W3C Baggage with appropriate safeguards.

## 6. Distinguishing traceparent, tracestate, and baggage

These three concepts often appear together but serve distinct purposes:

| Component | Header | Purpose |
|---|---|---|
| Trace Context | `traceparent` | Identifies trace, parent span, and trace flags |
| Vendor state | `tracestate` | Stores opaque vendor-specific tracing state |
| Baggage | `baggage` | Propagates arbitrary key-value pairs across service boundaries |

Baggage is not part of `traceparent`. Nor is it a place to store Trace IDs or sampling decisions. Baggage can carry correlation information such as tenant tier or processing region, but its values will be transmitted across many services and may be logged. Do not put passwords, tokens, emails, personal data, or sensitive information into baggage without explicit controls.

Tracestate is for tracing vendors; baggage is for application metadata that needs to cross services. If you only need to stitch spans, `traceparent` is the most essential component.

## 7. Configuring the W3C Propagator in OpenTelemetry Java

OpenTelemetry Java supports W3C Trace Context propagation. The Java agent typically uses W3C Trace Context and W3C Baggage as default propagators. You can explicitly specify propagators via environment variables to avoid relying on agent version defaults.

Example:

```bash
export OTEL_PROPAGATORS=tracecontext,baggage
export OTEL_SERVICE_NAME=order-service
export OTEL_TRACES_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector:4317

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar order-service.jar
```

Where:

- `tracecontext` enables the W3C Trace Context propagator.
- `baggage` enables the W3C Baggage propagator.
- `OTEL_EXPORTER_OTLP_*` variables configure span export to Jaeger via OTLP.
- `OTEL_SERVICE_NAME` sets the service identity in the resource.

If you only want to propagate Trace Context, you can configure `OTEL_PROPAGATORS=tracecontext`. Baggage only needs to be enabled when the application actively uses it and has a data governance policy in place.

### Configuration in the Java SDK

When initializing the OpenTelemetry SDK manually, you can set W3C propagators explicitly. Illustrative example:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.baggage.propagation.W3CBaggagePropagator;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.sdk.OpenTelemetrySdk;

TextMapPropagator propagator = TextMapPropagator.composite(
    W3CTraceContextPropagator.getInstance(),
    W3CBaggagePropagator.getInstance()
);

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setPropagators(ContextPropagators.create(propagator))
    .build();
```

This is the propagator configuration portion; a complete application also needs a tracer provider, resource, span processor, and OTLP exporter configured. If the SDK is already initialized via autoconfiguration or framework integration, avoid creating another separate OpenTelemetry instance unexpectedly, as that can cause instrumentations to use different instances.

### Injection and extraction

TextMapPropagator uses a carrier abstraction to read or write metadata on a request. For HTTP, the carrier is typically the header map. Framework or client library instrumentation usually injects/extracts context automatically.

If you must integrate manually, follow this lifecycle:

1. Extract context from the incoming request.
2. Create the server span with the extracted context as parent.
3. Set the span context as the current Context during processing.
4. Before calling downstream, inject the current context into the outgoing request.
5. End the span when the operation completes.

Do not construct the `traceparent` header by concatenating Trace ID and Span ID strings if the SDK can perform injection. The SDK handles generating Span IDs, updating flags, and maintaining valid formatting.

## 8. Compatibility with B3 and Legacy Jaeger Propagation

Not every system uses W3C Trace Context. Some legacy systems use B3 or the traditional Jaeger propagation format.

| Format | Common headers | Characteristics |
|---|---|---|
| W3C Trace Context | `traceparent`, `tracestate` | Vendor-neutral standard, 128-bit Trace ID |
| B3 single header | `b3` | Packs trace ID, span ID, sampling, and parent sampling into one header |
| B3 multi header | `X-B3-TraceId`, `X-B3-SpanId`, `X-B3-Sampled` | Splits fields across multiple headers |
| Legacy Jaeger propagation | `uber-trace-id` | Proprietary format from previous-generation Jaeger |

Jaeger v2 ingests OTLP spans; the OTLP receiver does not automatically translate business request HTTP propagation headers. Translation occurs in the application, OpenTelemetry SDK/agent, gateway, or propagation library placed at the boundary between systems.

### Hybrid system integration strategies

Suppose the API Gateway uses B3 while the new Java service uses W3C. You can choose one of the following approaches:

1. **Translate at the gateway:** the gateway extracts B3, creates or continues context in the SDK, and injects W3C downstream.
2. **Configure a composite propagator:** only when the SDK and distribution in use support the required propagators. Extraction can accept multiple formats; injection can emit one or more formats per policy.
3. **Standardize gradually at system edges:** keep adapters at legacy services, then gradually migrate all traffic to W3C.

Example Java agent configuration using W3C and B3 if the agent distribution bundles the corresponding B3 propagator:

```bash
OTEL_PROPAGATORS=tracecontext,baggage,b3
```

Supported propagator values depend on version and distribution. Check the documentation for your agent/SDK before enabling `b3` or `b3multi`. Do not assume a propagator value is available just because it exists in another OpenTelemetry Collector build or library.

### Avoiding two independent traces

A common pitfall in hybrid systems is a gateway receiving B3 while a downstream service only reads W3C. If the gateway does not translate or inject W3C, the downstream service will start a new trace. Both systems will still have their own traces and may export to the same Jaeger instance, yet they cannot be joined into a single trace.

During migration, verify both extraction and injection directions at every boundary. If a service receives B3 but only emits W3C, downstream services must support W3C. If a service emits both B3 and W3C, ensure both formats carry the same Trace ID and Span ID; otherwise, results may branch or select the wrong parent.

## 9. Testing Propagation with HTTP

You can test an instrumented application by sending a request with pre-built W3C headers. For example:

```bash
curl -v http://localhost:8080/orders/42 \
  -H "traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01" \
  -H "tracestate: acme=opaquevalue"
```

The application needs instrumentation that reads W3C context. Upon receiving a valid header, the server span normally continues the supplied Trace ID. If the endpoint calls downstream, client instrumentation will inject a new context containing the server span's Span ID.

In PowerShell:

```powershell
$headers = @{
    traceparent = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
    tracestate = "acme=opaquevalue"
}
Invoke-WebRequest -Uri "http://localhost:8080/orders/42" -Headers $headers
```

After the request completes, open the Jaeger UI and search for the Trace ID:

```text
4bf92f3577b34da6a3ce929d0e0e4736
```

If the service is instrumented and the sampler permits recording the trace, the trace should appear in Jaeger. If it does not appear, inspect the OTLP exporter, receiver, sampling, and storage pipeline; an HTTP 200 response alone does not prove the trace was stored.

### Inspecting headers at each hop

To identify which service is dropping context, temporarily log at the gateway and services in a test environment:

- Incoming `traceparent` header.
- Trace ID and Span ID of the current span.
- Outgoing `traceparent` header sent downstream.
- Extract/inject results and any parsing errors.

Do not log full baggage or tracestate in production logs if they may contain internal data. For Trace IDs, you can use structured log fields to correlate logs and traces without exposing request data.

## 10. Compatibility Across HTTP, gRPC, Proxies, and Message Brokers

### HTTP

HTTP header names are case-insensitive. Proxies and gateways must preserve or forward `traceparent` and `tracestate` if tracing policy requires it. Check:

- Whether middleware extracts context before creating the server span.
- Whether HTTP client instrumentation injects context before sending the request.
- Whether the proxy has a custom header allowlist or strips headers.
- Whether CORS permits the required headers in browser requests.
- Whether total header size limits cause `tracestate` or baggage to be dropped.

### gRPC

gRPC carries metadata over HTTP/2. Propagators must inject and extract trace context values in metadata according to gRPC and OpenTelemetry library conventions. Check client/server interceptors and proxy configurations to ensure metadata is preserved. Do not manually prefix trace context metadata names with `grpc-`.

### Message brokers

With Kafka, RabbitMQ, or similar brokers, context is propagated via message headers or metadata. The producer injects context before publishing; the consumer extracts context before creating the processing span.

With a batch consumer processing multiple messages from multiple traces, a single consumer span may need links to the source contexts rather than picking a single parent. This design represents multi-source relationships more accurately.

### Proxies and service meshes

A service mesh can create its own spans, inject context, or adjust sampling. If both the proxy and the application are instrumented, understand span relationships and avoid creating unnecessary duplicate spans. Check the mesh's propagation configuration to ensure W3C headers are not overwritten or stripped.

## 11. Security and Trust Boundaries

Trace context is telemetry correlation metadata, not authentication information. Do not use Trace ID, Parent ID, trace flags, or tracestate to grant access permissions.

An external request can send its own `traceparent`. Systems must treat inbound context as untrusted input and enforce appropriate policies at trust boundaries:

- Do not use trace context as proof that the sender is authenticated.
- Do not let external trace flags force the system to store every trace if sampling policy disallows it.
- Enforce header length limits to prevent oversized headers.
- Do not place sensitive data into tracestate or baggage.
- Consider starting a new trace at public boundaries if security policy or tenant isolation requires it.
- Maintain internal correlation via a correlation ID or safe linking mechanism if external context is discarded.

Continuing a Trace ID from an external request helps track journeys across boundaries, but it can also allow senders to supply arbitrary trace IDs. Balance correlation needs with trust and sampling policies.

## 12. Diagnosing Split Traces or Broken Relationships

| Symptom | Possible cause | How to verify |
|---|---|---|
| Each service has a different Trace ID | One hop fails to extract or inject context | Compare inbound/outbound headers at each service |
| Trace ID matches, but span lacks expected parent | Parent ID is not used or instrumentation creates a new root span | Check active Context and server/client instrumentation |
| Trace splits after the gateway | Gateway strips headers or B3/W3C translation is incomplete | Check propagation policy and adapter at the gateway |
| `tracestate` disappears | Middleware strips header, header exceeds limit, or implementation drops state | Compare state on both sides and inspect parser logs |
| Java does not accept context | Incorrect `OTEL_PROPAGATORS` or agent does not instrument framework | Check agent configuration, version, and incoming headers |
| gRPC creates a new trace | Metadata is not injected/extracted or interceptor is missing | Check client/server instrumentation and proxy |
| Consumer does not connect to producer | Message header is not written or extracted | Check producer injection and consumer extraction |
| Trace exists but is not stored | Sampling, exporter, or collector pipeline drops data | Check sampled flag, SDK sampler, receiver, and exporter metrics |
| Two overlapping traces after migration | Composite propagator or adapter emits two inconsistent formats | Compare Trace ID/Span ID between B3 and W3C |

### Investigation workflow

**Step 1 — Capture a test request.** Pick a repeatable endpoint, record the timestamp and initial Trace ID. Use the same request to compare across services.

**Step 2 — Verify headers at the gateway.** Check whether `traceparent` is properly formatted and preserved across middleware/proxies. If the system uses B3, identify which adapter is responsible for translation.

**Step 3 — Check extraction at the receiving service.** Confirm that the OpenTelemetry propagator has W3C Trace Context enabled and server instrumentation uses the extracted context as parent.

**Step 4 — Check injection on the client.** Confirm that outbound requests carry the active Trace ID and a Parent ID equal to the Span ID of the current operation.

**Step 5 — Check the asynchronous path.** If the request goes through a queue, confirm the producer writes context into message metadata and the consumer extracts it before creating spans.

**Step 6 — Check Jaeger.** Search by Trace ID, compare services and timeline. If context is right but spans are missing, investigate sampling, exporters, receivers, and storage.

**Step 7 — Check compatibility.** Compare agent/SDK versions, propagator lists, proxies, and service meshes. Modify one boundary at a time to isolate where context is lost.

## 13. Pre-Integration Compatibility Checklist

- [ ] Services agree on W3C Trace Context or have conversion adapters at boundaries.
- [ ] `traceparent` is extracted before creating the server span.
- [ ] Outbound clients inject the active span's context.
- [ ] Trace ID remains constant throughout the same journey.
- [ ] Parent ID updates to the Span ID of each hop.
- [ ] Malformed headers or all-zero IDs are treated as invalid context.
- [ ] `tracestate` is preserved and updated according to W3C rules.
- [ ] Baggage is not confused with tracestate and contains no sensitive data.
- [ ] Java agent/SDK enables the proper propagators.
- [ ] B3 or legacy Jaeger headers are intentionally supported during migration.
- [ ] HTTP proxies, gRPC metadata, and message brokers preserve context.
- [ ] Sampling policy cannot be arbitrarily controlled by untrusted requests.
- [ ] Test traces are found in Jaeger with expected span relationships.
- [ ] Logs and metrics help pinpoint the first hop that drops context.

## Conclusion

W3C Trace Context establishes a shared convention for propagating Trace ID, parent span, and trace flags across services. `traceparent` maintains the core trace linkage; `tracestate` carries opaque vendor information; baggage serves application metadata under its own policy. For spans to appear as a unified trace in Jaeger, every service must extract incoming context and inject the current span's context downstream. In mixed B3, legacy Jaeger, and W3C environments, explicit propagators or adapters must be configured at each boundary.

## References

- [W3C Trace Context — Recommendation](https://www.w3.org/TR/trace-context/)
- [W3C Baggage — Recommendation](https://www.w3.org/TR/baggage/)
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry Java — Propagators](https://opentelemetry.io/docs/languages/java/instrumentation/)
- [OpenTelemetry Java — Agent Configuration](https://opentelemetry.io/docs/zero-code/java/agent/configuration/)
- [Jaeger v2.23 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
