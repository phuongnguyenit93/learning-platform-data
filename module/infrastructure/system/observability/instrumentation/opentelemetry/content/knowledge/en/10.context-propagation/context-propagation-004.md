# W3C Trace Context: traceparent and tracestate

In a multi-service architecture, an HTTP request may travel from an API gateway to a Spring Boot application and then call a payment or inventory service. Each process creates its own spans, yet operators need to view them as parts of the same trace. W3C Trace Context defines how to propagate trace identifiers and parent span information across process boundaries using HTTP headers.

The two core headers are `traceparent` and `tracestate`. `traceparent` carries the trace ID, parent span ID, and trace flags so the receiving service can continue the trace. `tracestate` carries additional key-value state from participating tracing systems. OpenTelemetry uses propagators to inject and extract these two headers; application code should not manually construct or parse the header strings.

## 1. Role of W3C Trace Context

W3C Trace Context is a language- and vendor-neutral standard. It enables Java, Go, .NET, or services on other platforms to exchange trace context in a single common format.

When service A sends a request to service B:

1. Service A has an active span in its OpenTelemetry `Context`.
2. The propagator injects trace information into the outgoing request headers.
3. Service B extracts the headers and restores the remote `SpanContext`.
4. The new server span in B uses A's span as its parent, keeping the same trace ID.
5. When B calls service C, the header is injected with B's current span as the new parent ID.

```mermaid
sequenceDiagram
    participant A as checkout-api
    participant B as payment-api
    participant C as inventory-api
    A->>B: HTTP + traceparent (trace T, parent A1)
    Note over B: Extract A1, create server span B1
    B->>C: HTTP + traceparent (trace T, parent B1)
    Note over C: Extract B1, create server span C1
    C-->>B: Response
    B-->>A: Response
```

The trace ID stays the same within a single trace; the parent span ID changes according to the span making the next call. Therefore, `traceparent` is not a static request ID copied verbatim across every hop.

## 2. Structure of the `traceparent` header

In the current version `00`, `traceparent` has four hyphen-separated fields:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

| Field | Length | Meaning |
|---|---:|---|
| `version` | 2 hex characters | Trace Context format version; e.g., `00` |
| `trace-id` | 32 hex characters | 16-byte trace identifier |
| `parent-id` | 16 hex characters | 8-byte span ID of the span at the previous hop |
| `trace-flags` | 2 hex characters | Trace control flags; the lowest bit currently represents the sampled flag |

A version `00` header is 55 characters long, excluding the header name and HTTP separator. ID fields are represented in lowercase hexadecimal. An all-zero trace ID or all-zero parent ID is invalid; they cannot represent a real trace or span.

### Trace ID and parent span ID

- **Trace ID** identifies the entire trace, typically remaining constant as a request traverses multiple services.
- **Parent span ID** identifies the span that made the call or sent the message to the current process.

When B receives the header from A, `parent-id` in the header is A's remote span ID. B creates a new span with its own ID and a parent relationship pointing to A's span. When B calls C, the propagator uses B's current span as the parent ID in the new header.

### Trace flags and the sampled bit

`trace-flags` is a bit field. In the current version, the least significant bit (bit 0) is the sampled flag:

- `00`: sampled flag is not set.
- `01`: sampled flag is set.

The remaining bits are reserved for future extensions; applications should not assign custom meanings to them or overwrite them with non-standard logic. The sampled flag propagates the sampling decision in the trace context so services can coordinate. It is not proof that all spans were successfully stored in the backend: exporters or the Collector can still fail, and policies at each trust boundary may require control.

With the OpenTelemetry SDK, the `ParentBased` sampler typically uses the parent's sampled state to decide for child spans. This prevents each service from sampling independently and fragmenting the trace. The sampling rate for the root trace is determined by the root sampler.

## 3. What is the `tracestate` header used for?

`tracestate` is an optional header carrying a list of key-value entries defined by participating tracing systems. It supplements the trace context with vendor-specific information, such as internal state used for coordination across observability systems.

Illustrative example:

```text
tracestate: vendorA=opaque-value,vendorB=other-state
```

Unlike `traceparent`, `tracestate` does not contain the trace ID or parent span ID. It does not replace `traceparent`, nor is it a place to store arbitrary business metadata. If you need to propagate permitted business data across services, consider W3C Baggage with an allowlist and dedicated security policy.

Important rules:

- Each entry has the form `key=value`; the list is comma-separated.
- Entry order is significant; the most recently updated entry is placed at the front of the list.
- The list must not exceed 32 entries and the total length must not exceed 512 characters per the specification limits.
- Each vendor should only write or update entries it owns; upon updating, that entry is moved to the front.
- When forwarding, components should preserve entries they do not own if valid and within limits; trailing entries may be dropped when necessary to meet limits.

Values in `tracestate` may be opaque strings understood only by the owning vendor. Intermediate services should not interpret, alter, or unnecessarily discard another vendor's data.

## 4. Relationship between `traceparent` and `tracestate`

`traceparent` is the foundation for linking spans across processes. `tracestate` carries optional information for tracing systems that need coordination.

| Scenario | `traceparent` | `tracestate` |
|---|---|---|
| Starting a new trace | Generates a new trace ID and span ID | Usually absent if no vendor state exists yet |
| Receiving a request with a valid trace | Uses the remote trace ID and parent ID to establish parent relationship | Reads valid list if present |
| Sending a request to the next service | Keeps trace ID, replaces parent ID with current span, emits appropriate trace flags | Preserves valid entries, updates own vendor entry if needed |
| No vendor-specific features used | Still required for trace propagation | May be omitted |

If `traceparent` is invalid, the receiver must ignore the invalid trace context; an accompanying `tracestate` cannot be used to recover the trace either. If `traceparent` is valid but `tracestate` is invalid, the receiver may continue the trace according to `traceparent` and discard the invalid `tracestate`.

## 5. Validation and handling invalid headers

Trace context arrives over the network and can be missing, malformed, duplicated, or altered by proxies. Receivers should use a standards-compliant propagator rather than trusting any header string.

For version `00`, common conditions that render `traceparent` invalid include:

- Missing fields or wrong number of delimiters.
- Version has the wrong length or is not valid lowercase hexadecimal.
- Trace ID is not 32 characters or is all zeros.
- Parent ID is not 16 characters or is all zeros.
- Trace flags is not two hexadecimal characters.
- Version `00` header contains disallowed trailing extensions.
- Multiple conflicting `traceparent` values or improperly combined headers.

When `traceparent` is invalid, the service should start a new trace according to instrumentation policy rather than guessing IDs or attaching to an unknown parent. For future versions, parsers must follow W3C compatibility rules: do not assume all versions share the same extension layout and do not alter unrecognized fields.

HTTP headers are case-insensitive in field names. HTTP libraries may normalize header names; what matters is preserving the values accurately and preventing proxies from introducing conflicting duplicates. Do not log all headers indiscriminately because requests may carry sensitive metadata in other headers.

## 6. Configuring W3C propagator in OpenTelemetry Java

OpenTelemetry Java provides `W3CTraceContextPropagator` to handle `traceparent` and `tracestate`. When configuring the SDK manually, register the propagator as follows:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.sdk.OpenTelemetrySdk;

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
        .setPropagators(ContextPropagators.create(
                W3CTraceContextPropagator.getInstance()))
        .build();
```

This snippet only demonstrates registering the propagator. Production applications must also configure a tracer provider, sampler, span processor, and exporter, as well as manage the SDK lifecycle. If the Java agent or Spring Boot starter already initializes the SDK, configure the propagator through that integration instead of registering a second global SDK.

With the Java agent or SDK autoconfigure, propagators can be selected via an environment variable:

```bash
OTEL_PROPAGATORS=tracecontext
```

If the application also needs to propagate W3C Baggage, configure `tracecontext,baggage`. Baggage and Trace Context are two separate formats, even though they are commonly injected/extracted by the same composite propagator.

## 7. Inject and extract via an HTTP carrier

Propagators work with an abstract carrier through `TextMapSetter` and `TextMapGetter`. In HTTP, the carrier is typically request headers. The example below uses `Map<String, String>` to illustrate how the API works; real applications should use adapters matching their HTTP client/server.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.context.propagation.TextMapSetter;

import java.util.HashMap;
import java.util.Map;

public final class TraceHeaders {
    private static final TextMapSetter<Map<String, String>> SETTER =
            (carrier, key, value) -> carrier.put(key, value);

    private static final TextMapGetter<Map<String, String>> GETTER =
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

    public static Map<String, String> inject(
            OpenTelemetry openTelemetry, Context context) {
        TextMapPropagator propagator = openTelemetry.getPropagators()
                .getTextMapPropagator();
        Map<String, String> headers = new HashMap<>();
        propagator.inject(context, headers, SETTER);
        return headers;
    }

    public static Context extract(
            OpenTelemetry openTelemetry, Map<String, String> headers) {
        TextMapPropagator propagator = openTelemetry.getPropagators()
                .getTextMapPropagator();
        return propagator.extract(Context.current(), headers, GETTER);
    }
}
```

On the client side, call `inject` with the current Context after the client span has been made current. The outgoing `traceparent` then carries the client span as parent ID. On the server side, call `extract` before creating the server span; the new span must use the extracted Context as its parent. Built-in HTTP instrumentation usually handles these steps automatically, so do not add manual inject/extract if the agent or framework instrumentation already does it.

## 8. Creating a server span from extracted context

Example showing how to use context from an incoming request to create a server span:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

Context remoteContext = TraceHeaders.extract(openTelemetry, requestHeaders);
Span serverSpan = tracer.spanBuilder("POST /orders")
        .setSpanKind(SpanKind.SERVER)
        .setParent(remoteContext)
        .startSpan();

try (Scope scope = serverSpan.makeCurrent()) {
    handleOrderRequest();
} finally {
    serverSpan.end();
}
```

`setParent(remoteContext)` sets the parent explicitly. If you create a span after making `remoteContext` current, the API can also pick up the parent from the current Context. Use whichever approach fits your processing structure; avoid accidentally combining two different parent sources.

In Spring MVC/WebFlux, servlet containers, or HTTP server instrumentation, the server span is usually created automatically. The manual example is meant to explain the extract-parent boundary; avoid creating an extra manual server span around an already instrumented request.

## 9. Proxies, gateways, and trust boundaries

API gateways, reverse proxies, service meshes, or load balancers can forward requests across processes. To avoid breaking traces, these components must preserve `traceparent` and `tracestate` according to W3C policy or perform propagation via their own instrumentation.

Scenarios to note:

- Pass-through HTTP proxy: preserves valid headers, avoids creating conflicting duplicates, and does not strip `tracestate` unnecessarily.
- Instrumented gateway: creates a span for the gateway operation and injects a new context where the parent ID is the gateway span.
- Gateway terminating a trust domain: may apply a policy to sanitize or reinitialize trace context to avoid trusting metadata sent by external clients.
- Header lost at a hop: the next service may start a new trace, splitting the trace into multiple parts.

Trace context is observability metadata, not authentication data. Do not use trace ID, sampled flag, or `tracestate` to grant permissions, identify users, or authorize transactions. At public ingresses, consider sampling policies so external clients cannot force the system to record all traffic by setting the sampled flag themselves. Trusting the parent sampled flag or applying a root policy must be determined by sampler configuration and trust boundaries.

## 10. Protecting data in trace context

`traceparent` primarily holds random IDs and flags; `tracestate` may hold vendor-specific data. Even so, these headers can still reveal information about the observability platform or request path. You should:

- Never embed tokens, passwords, emails, payment details, or personal data in `tracestate`.
- Never use `tracestate` in place of Baggage or business headers.
- Respect `tracestate` entry count and length limits per the specification.
- Never trust client-supplied header values as verified data.
- Only forward or log necessary metadata across trust boundaries.
- Consider sanitizing context at ingress if the system should not preserve externally supplied state.

If you need to propagate safe business metadata, define a dedicated schema and allowlist, enforce size limits, validate values upon receipt, and keep secrets out of headers.

## 11. Diagnosing propagation failures

| Symptom | Possible cause | How to check |
|---|---|---|
| Each service has a different trace ID | Header not injected/extracted or stripped by proxy | Check `traceparent` at each hop and configured propagator |
| Trace ID matches but parent-child is wrong | Header injected before client span became current or extracted at wrong time | Check span creation order, `makeCurrent()`, and inject/extract |
| `tracestate` missing in downstream service | Header filtered, malformed, or list exceeded limits | Check headers after each proxy and limit rules |
| No spans in backend despite sampled flag on `traceparent` | SDK/exporter/Collector failure or another sampler/processor intervened | Check span recording, exporter logs, and Collector pipeline |
| Traces from the Internet generate excessive data | Ingress trusts sampled flag from untrusted source | Check root sampler and trust boundary policy |
| Trace splits after gateway | Gateway did not inject new context or headers were not forwarded | Check gateway instrumentation and outbound headers |

When diagnosing, pick a specific request and inspect `traceparent` at every boundary: before sending, after the proxy, when the server receives it, and when the server calls the next service. The trace ID should stay constant within the trace; the parent ID changes with the span issuing the request. Only after verifying propagation should you inspect the sampler, exporter, and Collector if spans still do not appear.

## Implementation Checklist

- [ ] Use the W3C Trace Context propagator for `traceparent` and `tracestate`.
- [ ] Understand the version, trace ID, parent ID, and trace flags of `traceparent`.
- [ ] Preserve the trace ID across hops and use the current span as parent ID on injection.
- [ ] Use parent-based sampling when inheriting decisions from the parent is desired.
- [ ] Handle invalid headers via a standard propagator rather than guessing IDs.
- [ ] Preserve valid `tracestate` entries from other vendors and respect list limits.
- [ ] Configure gateways/proxies to forward or re-inject context according to their role.
- [ ] Do not use trace context as an authentication mechanism or a carrier for sensitive data.
- [ ] Avoid manual inject/extract when the Java agent or framework instrumentation already handles it.
- [ ] Verify propagation at each hop before investigating exporters and backends.

`traceparent` establishes cross-service correlation using trace ID, parent span ID, and trace flags. `tracestate` adds tracing-system-specific state while maintaining interoperability under a shared standard. When OpenTelemetry Java uses the W3C propagator and gateways forward headers properly, spans from multiple Java/Spring Boot services can be stitched into a consistent, easily diagnosable trace.
