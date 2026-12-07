# Proxies, API Gateways, and Boundaries That Can Lose Context

In Java/Spring Boot systems, a request often traverses several network layers before reaching the application: CDN, load balancer, reverse proxy, API gateway, service mesh sidecar, and finally the HTTP server. Each layer can forward requests, create its own spans, alter headers, or terminate a trust domain. If even one hop strips or improperly overwrites trace context, a trace can fragment into multiple pieces or parent-child relationships can stop reflecting the actual request flow.

W3C Trace Context uses `traceparent` and `tracestate` to propagate tracing information over HTTP. Proxies must handle these headers as end-to-end metadata under clear policies. If a proxy simply forwards requests, it normally preserves valid headers. If a gateway is instrumented and creates a span of its own, it must extract inbound context and then inject outbound context corresponding to its current span. At internet edges or between trust domains, the system must also decide whether to continue externally supplied trace context or start a new trace.

## 1. Intermediate layers in a request

A typical flow may consist of:

```mermaid
flowchart LR
    U[Client] --> C[CDN / Edge]
    C --> L[Load balancer]
    L --> G[API gateway]
    G --> M[Service mesh sidecar]
    M --> A[Spring Boot service]
    A --> D[Downstream service]
```

Each layer can perform one or more roles:

| Layer | Network role | Potential tracing role |
|---|---|---|
| CDN / edge proxy | TLS termination, caching, request filtering | Forward headers only or create an edge request span |
| Load balancer | Upstream selection, health checks | Typically forwards only; some systems emit their own telemetry |
| API gateway | Authentication, routing, rate limiting, request transformation | Create server span for inbound request and client span for outbound request |
| Service mesh sidecar | Proxies traffic between services | May emit spans or network metrics if configured |
| Spring Boot application | Business processing | Java agent or instrumentation creates server/client/database spans |

Not every hop needs to create a span. Pure pass-through proxies can simply preserve context so downstream applications continue the trace. If a proxy is instrumented, its spans should represent meaningful operations with accurate parent-child relationships.

## 2. Two ways proxies handle context

### Pass-through forwarding

The proxy receives a request, preserves valid trace headers, and forwards the request upstream without creating a span representing the proxy operation. In this case:

- `traceparent` is forwarded with its received value.
- Valid `tracestate` is preserved within W3C limits and rules.
- The proxy does not generate new trace IDs or parent span IDs.
- The upstream service extracts context and creates a child span from the remote parent.

Pass-through works well when the proxy does not need to appear as a distinct operation in traces. It requires accurate header forwarding configuration and ensuring metadata is not accidentally stripped by allowlists or rewrite rules.

### Terminating and creating a new span at the gateway

An instrumented gateway normally creates a server span for the inbound request. When the gateway calls upstream, it creates a client span or uses outbound instrumentation, makes that span current, and injects a new context into the outgoing request.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant A as checkout-api
    C->>G: Request + traceparent (parent C1)
    Note over G: Extract C1, create server span G1
    G->>A: Request + traceparent (parent G2)
    Note over G: G2 is the gateway's client span
    Note over A: Extract G2, create server span A1
    A-->>G: Response
    G-->>C: Response
```

The trace ID stays the same if the gateway continues the current trace. The outbound parent ID changes to the span ID of the gateway making the call. Therefore, do not copy the inbound header verbatim onto the outbound request after creating gateway spans; doing so bypasses the gateway spans in the trace relationship.

If a gateway creates only a server span without a client span when calling upstream, it can still inject the context of its current server span. However, a dedicated client span helps separate internal gateway processing time from upstream call latency and better aligns with the client/server instrumentation model.

## 3. `traceparent` and `tracestate` must be treated as end-to-end headers

`traceparent` carries version, trace ID, parent span ID, and trace flags. `tracestate` carries vendor-specific entries per W3C rules. These are metadata meant to travel with the request to the next service, not hop-by-hop headers controlling the connection between two adjacent proxies.

A proxy can lose context when it:

- Forwards only allowlisted headers without adding `traceparent` and `tracestate`.
- Strips unrecognized headers during request normalization.
- Creates a new header with an empty or default value, overwriting the inbound value.
- Merges multiple `traceparent` values into an invalid string.
- Drops `tracestate` due to size limits without an appropriate policy.
- Translates a request to a new protocol or adapter while forgetting to map metadata.

HTTP header names are case-insensitive. Proxies may normalize header name casing, but must preserve values and semantics. `traceparent` must be handled by a W3C-compliant parser; never join duplicate values manually or edit ID fields via string manipulation.

For version `00`, a valid `traceparent` header has four fields. Conflicting values, all-zero trace/parent IDs, wrong lengths, or wrong formatting can cause receivers to ignore the context. When a gateway creates a new span, let the OpenTelemetry propagator generate the outbound header rather than manually editing the parent ID string.

`tracestate` has limits on entry count and total length. When a gateway updates its own vendor entry, that entry moves to the front of the list; valid entries from other vendors should be preserved when possible. If truncation is needed due to limits, follow specification rules instead of dropping the whole header by default.

## 4. Header allowlists, rewrites, and normalization

Many gateways forward only an allowlisted set of headers. This is a reasonable measure for data control, yet the allowlist must include the observability headers permitted by the architecture:

| Header | Purpose | Required handling |
|---|---|---|
| `traceparent` | Carries trace ID, parent span ID, and flags | Preserve valid value or let propagator generate a new one after creating gateway span |
| `tracestate` | Vendor-specific state | Preserve and update per W3C; respect limits |
| `baggage` | Key-value metadata allowed across services | Forward only per allowlist and data policy; cap size |

Not every system needs to forward baggage. If a gateway disallows baggage, ensure that is an intentional policy and accept that this metadata will not be present downstream. `baggage` is not a place for credentials or personal data.

When configuring proxies:

- Check both inbound and outbound directions; accepting a header does not guarantee it is forwarded.
- Inspect remove, rename, overwrite rules, and header size limits.
- Avoid creating duplicate copies of `traceparent` or `tracestate`.
- If the proxy translates HTTP/1.1 to HTTP/2 or gRPC, map metadata properly to the target transport.
- Ensure middleware that overwrites request headers does not wipe headers injected later by instrumentation.
- Clearly define which component owns inject/extract so multiple layers do not overwrite context.

When a browser calls a cross-origin API, CORS preflight must also allow clients to send the required tracing headers, such as `traceparent` and `tracestate`; if Baggage is used, decide whether to allow `baggage`. CORS configuration must restrict origins and headers per application requirements rather than opening indiscriminately just to make telemetry work.

## 5. Trust boundaries: continue trace or start a new trace?

Tracing headers can be crafted by external clients. Trace IDs and sampled flags are not authentication proof. At public ingresses, organizations must decide whether to trust client-supplied trace context.

Two common policies:

**Continue inbound context:** the gateway extracts `traceparent` and continues the client-initiated trace. This is useful when clients belong to the same observability domain or cross-boundary tracing is explicitly required. Ensure samplers do not allow clients to force recording all traffic via the sampled flag.

**Start a new trace at the trust boundary:** the gateway ignores or sanitizes inbound context per policy, starts a new root trace, and injects the new context downstream. This isolates internal traces from externally controlled metadata. If linking to external traces is still needed for investigation, keep a controlled association via span links or permitted correlation metadata rather than trusting the full inbound context.

The choice depends on architecture—no single option fits all systems. Align policies across the gateway, service mesh, and applications so layers do not independently decide to continue or restart traces.

Never use trace ID, `tracestate`, baggage, or the sampled flag to decide access rights, user identity, billing, or request validity. These fields serve observability only and can come from untrusted sources.

## 6. Sampling at ingress and proxies

If a gateway trusts the parent sampled flag from uncontrolled clients, clients can deliberately send requests with the sampled flag on to inflate retained trace volume. Conversely, if the gateway always drops inbound context or applies inconsistent samplers, traces can break apart.

With the OpenTelemetry SDK, the `ParentBased` sampler typically inherits the parent's sampling decision; the root sampler decides for root traces. At ingress, configure the root sampler and remote parent policy to align with trust boundaries. Custom samplers can handle remote parents per organizational rules. If decisions must depend on final request outcomes, tail sampling at the Collector is an option, though the Collector must receive all related spans and route spans of the same trace to the same processing unit.

Pure pass-through proxies should not modify the sampled bit. Instrumented gateways must let the SDK/propagator make the decision and build the outbound header. Never alter the sampled bit by manually editing the `traceparent` string.

## 7. Service mesh and the risk of duplicate instrumentation

A service mesh typically runs a sidecar or proxy alongside each workload. Some meshes emit telemetry for network requests; at the same time, a Spring Boot application may use the OpenTelemetry Java agent to instrument its HTTP server and client.

If both the sidecar and application create spans for the same boundary without a clear design, traces can exhibit duplicate spans or confusing parent-child trees. Decide which layer creates spans for each operation:

- Sidecars can focus on network-layer latency and errors.
- Applications can focus on business, framework, and database spans.
- If both emit spans, define how context passes between them and inspect real traces to ensure no loops or wrong parents occur.

Never assume sidecars automatically share the same SDK or backend as the application. Sidecars may export separate telemetry using a different format or pipeline. Check your deployed mesh's trace context propagation and backend configuration.

## 8. HTTP, gRPC, and message brokers across proxies

W3C Trace Context is typically carried via HTTP headers. When bridging protocols, the adapter layer must map context to the corresponding carrier:

| Transport | Where context is carried | What to check |
|---|---|---|
| HTTP/1.1 or HTTP/2 | Request headers | Whether `traceparent`, `tracestate` are forwarded without duplicates |
| gRPC | Metadata | Whether client/server instrumentation injects/extracts compatible metadata |
| Message broker | Message headers/properties | Producer injects, consumer extracts; broker does not drop custom metadata |
| Async worker | In-process context or message metadata | Context propagated across executor; does not rely on old thread |

For batch consumers receiving messages from multiple traces, do not force every context into one parent. The batch-processing span can use links to the source contexts. When messages pass through a broker or bridge, check producer, broker connector, and consumer; headers can be lost at any layer.

## 9. How to pinpoint which hop loses context

Do not inspect only the final backend. Pick a sample request and observe headers at each boundary:

1. **Client before sending:** confirm `traceparent` was injected with a valid trace ID.
2. **Ingress proxy:** confirm the incoming header is present and neither duplicated nor rewritten.
3. **Egress proxy:** confirm the header is preserved if pass-through, or regenerated from the active span if the gateway is instrumented.
4. **Spring Boot app receiving request:** verify the server span has the expected trace ID and corresponding parent span ID.
5. **App calling downstream:** check the client span and outbound headers; parent ID must be the span issuing the call.
6. **Collector/backend:** only after confirming context and spans were created, inspect the exporter, Collector pipeline, and sampling if data still fails to appear.

Do not log full production request headers for diagnostics. Log selectively—presence status, format validity, and required IDs per data policy; avoid logging baggage or auth headers.

### Symptom and cause table

| Symptom | Suspected point | Next check |
|---|---|---|
| Trace ID changes right after API gateway | Gateway starts a new trace or fails to extract inbound | Verify trust policy and gateway server span |
| Trace ID preserved yet parent ID points wrongly | Gateway forwards old header after creating new span | Check client span and outbound injection timing |
| Context lost at a specific proxy | Header allowlist, rewrite, or size limit | Compare inbound/outbound headers at that proxy |
| `traceparent` has two values | Middleware or proxy appends instead of replacing properly | Check duplicate header rules and receiver parser |
| HTTP traces work yet gRPC traces break | Metadata not injected/extracted on gRPC transport | Check client/server interceptors |
| Trace has duplicate sidecar and app spans | Two layers instrumenting the same boundary | Define span ownership and check mesh/agent config |
| Only some traces missing while context is right | Sampling or export error | Check sampled flag, sampler, exporter, and Collector |

## 10. Example OpenTelemetry Java configuration and operation

With the Java agent or SDK autoconfigure, W3C Trace Context is typically enabled via propagator configuration:

```bash
OTEL_PROPAGATORS=tracecontext
```

If baggage is needed and permitted by policy, use:

```bash
OTEL_PROPAGATORS=tracecontext,baggage
```

For a Spring Boot gateway configuring the SDK manually, use `W3CTraceContextPropagator` and let HTTP instrumentation handle inject/extract. Example propagator initialization:

```java
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.sdk.OpenTelemetrySdk;

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
        .setPropagators(ContextPropagators.create(
                W3CTraceContextPropagator.getInstance()))
        .build();
```

This is only the propagator configuration. A real application also needs a tracer provider, sampler, span processor, exporter, and SDK lifecycle management. If the Java agent or Spring Boot starter already owns the SDK, configure through that integration instead of creating a competing global SDK.

For proxies, exact settings depend on the product used. Whether using Nginx, Envoy, an ingress controller, an API gateway, or a service mesh, reviews should answer:

- Which tracing headers are accepted and forwarded?
- Which component creates spans for inbound and outbound requests?
- When a gateway span exists, which span supplies the context for outbound headers?
- Is there a separate policy for requests arriving from the Internet?
- How are duplicate, malformed, and oversized headers handled?
- Is baggage permitted across this boundary?
- Is there duplicate instrumentation between the sidecar and the application?

## Implementation Checklist

- [ ] Map all hops from client to application and downstream services.
- [ ] Determine whether each proxy is pass-through or instrumented to create spans.
- [ ] Preserve valid `traceparent` and `tracestate` across allowlists, rewrites, and protocol translations.
- [ ] If a gateway creates spans, inject outbound context from the active span rather than forwarding stale inbound headers.
- [ ] Handle duplicate/malformed headers using W3C-compliant libraries.
- [ ] Set a clear trust policy for context arriving from the Internet or untrusted domains.
- [ ] Configure sampling at ingress so you do not blindly rely on external sampled flags.
- [ ] Forward baggage only with an allowlist, size limits, and data policy.
- [ ] Check CORS preflight if browser clients must send cross-origin tracing headers.
- [ ] Clarify instrumentation ownership among gateway, sidecar, and Java agent.
- [ ] Verify trace IDs and parent IDs at every hop before investigating the backend.

Proxies and gateways are critical boundaries for context propagation. Pass-through proxies must preserve valid metadata; instrumented gateways must extract, create spans, and inject new context from their active spans. At ingress, trust and sampling policies determine whether to continue external context or start an internal trace. When headers are verified at each hop and responsibilities are clearly divided across gateway, mesh, and application, cross-service Java/Spring Boot traces are far less likely to break and more accurately reflect execution flow.
