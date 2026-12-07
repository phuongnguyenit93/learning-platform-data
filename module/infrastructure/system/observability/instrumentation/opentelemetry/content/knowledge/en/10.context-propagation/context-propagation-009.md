# Choosing Compatible Propagators When Integrating Legacy Systems

A modern Java/Spring Boot application may use W3C Trace Context, while a legacy service still propagates traces using B3 or custom headers from an earlier tracing platform. If the two sides do not understand the same format, traces split at the integration boundary: the new service generates a different trace ID, or downstream requests fail to receive the parent context.

OpenTelemetry uses **propagators** to read context from incoming request metadata and write context into outgoing request metadata. When connecting to legacy systems, choose a compatible format at the boundary and standardize internal flows inside the system. W3C Trace Context is usually the right choice for new communication; B3, Jaeger, or AWS X-Ray may be required when a legacy dependency cannot yet be upgraded.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, selecting propagators must ensure that trace IDs, parent spans, and sampling flags are preserved accurately across HTTP or message brokers while avoiding emitting conflicting formats or propagating sensitive metadata.

## 1. What does a propagator do?

A propagator moves `Context` across process boundaries. Over HTTP, it reads and writes headers; over message brokers, it reads and writes message metadata/headers. Propagators do not create business spans automatically and do not replace HTTP client/server instrumentation.

Two main operations:

- **Extract:** reads trace context from the incoming request's carrier and creates a `Context` containing the remote parent.
- **Inject:** takes the current context and writes trace information into the outgoing request's carrier.

```mermaid
flowchart LR
    A[Legacy service] -->|B3 headers| B[Compatibility boundary]
    B -->|Extract B3| C[OpenTelemetry Context]
    C -->|Inject W3C| D[Spring Boot service]
    D -->|traceparent / tracestate| E[Modern downstream]
```

In this example, the compatibility layer understands the B3 format on input and forwards trace context using W3C. Newer services do not need to carry B3 logic throughout their codebase; they use W3C consistently past the translation boundary.

## 2. Common formats

| Format | Common headers | Characteristics |
|---|---|---|
| W3C Trace Context | `traceparent`, `tracestate` | W3C standard; suitable as the default format for modern systems |
| W3C Baggage | `baggage` | Propagates supplementary context metadata, separate from `traceparent` |
| B3 single-header | `b3` | Packs trace ID, span ID, and sampling state into a single header |
| B3 multi-header | `X-B3-TraceId`, `X-B3-SpanId`, `X-B3-Sampled`, `X-B3-Flags` | Represents B3 across multiple separate headers |
| Jaeger | `uber-trace-id` | Propagation format from the legacy Jaeger ecosystem |
| AWS X-Ray | `X-Amzn-Trace-Id` | Trace header format of AWS X-Ray |

Not every OpenTelemetry Java distribution bundles all propagators. W3C Trace Context and Baggage are common baseline choices; B3, Jaeger, X-Ray, or other formats may require separate extensions or modules. Check the list of supported propagators and configuration names for the exact Java Agent/SDK version running in your environment.

## 3. W3C Trace Context as the default format

W3C Trace Context propagates trace relationships via `traceparent` and can carry vendor state via `tracestate`.

`traceparent` has the general form:

```text
version-trace-id-parent-id-trace-flags
```

Example:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Where:

- `version` specifies the header format version.
- `trace-id` identifies the trace and remains constant across services along the same journey.
- `parent-id` is the span ID of the immediately preceding outgoing request activity.
- `trace-flags` holds flags such as the sampled flag.

When a service receives a request, server instrumentation extracts the context and creates a server span as a child of the remote parent. When that service calls downstream, client instrumentation injects a new context with the client span's ID as the next parent ID. Thus, the trace ID remains unchanged while the parent span ID changes at each hop.

For new services, enable `tracecontext` and enable `baggage` only if the application truly needs to propagate baggage:

```bash
OTEL_PROPAGATORS=tracecontext,baggage
```

Equivalent via JVM system property:

```bash
-Dotel.propagators=tracecontext,baggage
```

## 4. When is B3 needed?

B3 commonly appears in systems that already use Zipkin or older tracing libraries. Some services send B3 single-header (`b3`), while others send B3 multi-header (`X-B3-*`). These are two representations of the same format family, yet the propagator configuration must match the exact representation your peer sends and expects.

Common configurations in Java Agent/SDK versions that support B3:

```bash
# B3 single-header
OTEL_PROPAGATORS=b3

# Or B3 multi-header
OTEL_PROPAGATORS=b3multi
```

Do not set both values arbitrarily. Confirm whether the peer uses `b3` or the `X-B3-*` group, then verify the exact propagator name supported in your release. If a gateway must support both styles, use an adapter or intentional composite configuration and specify how to handle cases where both appear.

## 5. Jaeger and AWS X-Ray in legacy systems

Some systems may still pass Jaeger's `uber-trace-id` or AWS X-Ray's `X-Amzn-Trace-Id`. Their respective propagators allow OpenTelemetry to read or write the format required by legacy peers.

Example configurations seen in distributions supporting these extensions:

```bash
OTEL_PROPAGATORS=jaeger
```

Or:

```bash
OTEL_PROPAGATORS=xray
```

Exact names and availability depend on your Java Agent/SDK distribution. If a propagator is missing from the runtime, do not swap in `tracecontext` and assume legacy headers will be understood. Add the corresponding extension or translate at a gateway.

Avoid keeping multiple legacy formats around indefinitely simply because a system once used them. Document which peer requires which format, who owns the integration, and a plan to retire it once the service upgrades.

## 6. Choosing a compatibility strategy

Three deployment patterns are common:

| Strategy | How it works | When it fits | Risks to manage |
|---|---|---|---|
| Single common format | All services use W3C Trace Context | New or synchronously upgraded systems | Legacy services that do not understand W3C headers can break traces |
| Gateway translation | Gateway extracts legacy format and injects W3C into the internal network | Systems with a clear legacy boundary | Gateway must preserve trace ID, sampling semantics, and handle header errors |
| Temporary dual-read/dual-write | A boundary reads or emits multiple formats during migration | Service-by-service migration | Conflicting headers, larger request sizes, and unclear source of truth |

Prefer standardizing at a compatibility boundary. Once translated, internal services use one primary format. Maintain dual-write only for a time-bounded migration window with measurements and clear exit criteria.

## 7. Avoiding conflicts when multiple header types are present

A single request might carry both `traceparent` and B3 headers. This can occur during gateway dual-write or when both legacy and modern clients attach headers. If two formats contain different trace IDs or parent span IDs, the receiving service cannot guess which header is authoritative.

Never allow multiple propagators to compete without rules. Decide upfront:

1. Which header takes precedence at each boundary.
2. Whether falling back to another format is allowed if the preferred header is invalid.
3. If two headers are valid yet differ, pick one source per trust configuration and record a diagnostic event; never stitch fields from two different traces together.
4. Which format is injected downstream.
5. When legacy headers will be retired.

A composite propagator can extract or inject multiple formats depending on configuration and order. It does not replace a business conflict-resolution policy. When dual-reading, test W3C-only, B3-only, both matching, both differing, and one malformed header.

## 8. Example translating inbound B3 to outbound W3C

A compatibility adapter can read B3 from a legacy request and emit W3C to modern services. The snippet below illustrates extraction and injection with B3 multi-header. In Spring Boot applications, this logic usually lives in a gateway filter or boundary middleware rather than scattered across service methods.

```java
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapSetter;
import io.opentelemetry.extension.trace.propagation.B3Propagator;

import java.util.Map;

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

TextMapSetter<Map<String, String>> setter =
        (carrier, key, value) -> carrier.put(key, value);

Context extracted = B3Propagator.injectingMultiHeaders()
        .extract(Context.root(), legacyHeaders, getter);

Map<String, String> downstreamHeaders = new java.util.HashMap<>();
W3CTraceContextPropagator.getInstance()
        .inject(extracted, downstreamHeaders, setter);
```

This example assumes a compatible `opentelemetry-extension-trace-propagators` dependency is present and `legacyHeaders` holds the legacy request's headers. In production code, validate that the extracted `SpanContext` is valid before deciding to forward; if invalid, apply a policy to start a new trace or reject the header per gateway requirements. Never take the trace ID from B3 and the parent span ID from W3C to synthesize a new context.

Once the SDK is configured with standard propagators, HTTP client instrumentation can inject W3C automatically. The adapter only needs to handle the legacy format on receipt. Avoid manually injecting W3C again if HTTP instrumentation already does it, as that can duplicate or overwrite headers.

## 9. Composite propagators and dual-write

If a transition phase requires emitting both W3C and B3, OpenTelemetry Java lets you combine multiple `TextMapPropagator` instances:

```java
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.extension.trace.propagation.B3Propagator;

TextMapPropagator dualFormat = TextMapPropagator.composite(
        W3CTraceContextPropagator.getInstance(),
        B3Propagator.injectingMultiHeaders());

ContextPropagators propagators = ContextPropagators.create(dualFormat);
```

A composite propagator can inject both formats onto the same carrier. When using it for extraction, understand and test the order and combined behavior of the component propagators for your API version. If two incoming formats contain different trace contexts, do not rely on composite order as an implicit precedence policy.

Dual-write increases header size and can create inconsistent trace sources if a proxy modifies only one format. Enable it only when a peer needs it, monitor legacy traffic share, and set a concrete retirement milestone.

## 10. Baggage is not trace context

W3C Baggage propagates supplementary metadata via the `baggage` header. It does not determine trace ID or parent span ID. Baggage can be helpful when downstream needs small contextual hints such as an encoded tenant group or processing flow type, but it should not carry sensitive data.

Never place into baggage:

- Access tokens, session IDs, cookies, or API keys.
- Emails, phone numbers, payment details, or personal data.
- Request payloads or large values.
- Very high-cardinality values unless required for observability goals.

Baggage can propagate across many services and leave the original trust domain. Allow only keys on an explicit list, cap size, and strip disallowed keys at the gateway. Never confuse the presence of a `baggage` header with properly propagated trace context.

## 11. Trust boundaries and sampling flags

Trace headers are observability metadata, not an authentication mechanism. An external client can craft `traceparent`, B3, or baggage headers on its own. Never use trace IDs to grant permissions, identify users, or authorize a security transaction.

External sampling flags also need evaluation against trust boundaries. If an untrusted source can force the sampled flag on, it can inflate retained traces and telemetry costs. For public traffic, a gateway may need to normalize or override sampling policies for remote parents via SDK/Collector configuration. Do not arbitrarily alter the trace ID if request correlation is still needed; separate sampling trust decisions from keeping trace identity.

When receiving headers:

1. Validate format and length against the standard.
2. Never trust baggage or trace metadata as authentication data.
3. Explicitly choose permitted header sources at boundaries.
4. Set sampling policies appropriate to internal versus external sources.
5. Avoid logging raw headers because they may carry sensitive or uncontrolled metadata.

## 12. HTTP and messaging need the same strategy

For HTTP, propagators operate on headers. For message brokers, propagators operate on message properties or headers. Producers inject context on publish; consumers extract context before processing. Align formats across both types of boundaries.

If HTTP uses W3C while a message producer writes only B3, traces can break when work moves from a request onto a queue. You can use an adapter at the producer/consumer or configure identical propagators on both sides. For batch consumers receiving messages from multiple traces, consider span links rather than choosing a single message as parent.

For message headers, verify the broker does not strip or mutate headers like `traceparent`, `tracestate`, `b3`, or `uber-trace-id`. Check header size limits and how the client library serializes metadata.

## 13. Migration workflow from B3 to W3C

A controlled migration path may include these steps:

1. **Map peers:** identify which services emit/consume W3C, B3 single, B3 multi, Jaeger, or X-Ray.
2. **Choose internal format:** standardize on W3C Trace Context for new services and internal communication behind the gateway.
3. **Place adapters at the edge:** extract legacy formats from old peers and inject W3C toward modern services.
4. **Selective dual-write:** emit legacy formats only for peers not yet upgraded; document deadlines and owners.
5. **Verify interoperability:** compare trace ID, parent span ID, and sampled flag at every hop.
6. **Measure legacy usage:** track the share of requests still carrying legacy headers and identify unmigrated services.
7. **Retire legacy:** turn off dual-write, then turn off dual-read once no peers require legacy formats.
8. **Post-migration validation:** verify traces across HTTP and messaging, and confirm baggage and sampling policies remain intact.

Do not let dual-format mode persist indefinitely. Every extra format widens the compatibility surface and the number of test scenarios required.

## 14. Propagator testing matrix

| Input | Receiving propagator | Expected output | Check |
|---|---|---|---|
| Valid `traceparent` only | W3C | New W3C `traceparent` with the same trace ID | Parent span ID updates to the sending span |
| B3 single only | B3 single | W3C at the normalization boundary | Trace ID and sampling semantics preserved |
| B3 multi only | B3 multi | W3C at the normalization boundary | `X-B3-*` fields read accurately |
| `uber-trace-id` only | Jaeger extension | W3C at the normalization boundary | Trace ID and parent translated properly |
| `X-Amzn-Trace-Id` only | X-Ray extension | W3C if adapter supported | Check mapping and sampled state |
| Both W3C and B3, matching | Chosen dual-read policy | Single unified context | No duplicate spans or traces created |
| Both W3C and B3, differing | Explicit conflict policy | Choose source per trust boundary or reject | Never merge fields from two traces |
| Malformed header | Standard-compliant extractor | New context or policy fallback | Never breaks business request unexpectedly |
| No trace header | No remote parent | Creates new root span | New trace ID generated at the service |

For every case, inspect trace ID, parent span ID, sampled flag, and `tracestate` if present. Checking only that the trace ID matches is insufficient to prove the parent-child relationship is correct.

## 15. Diagnosing propagation failures

| Symptom | Possible cause | How to check |
|---|---|---|
| Trace splits at legacy service | Service understands only B3 or Jaeger | Identify headers the peer actually accepts and configure adapter |
| Service misses parent | Propagator not enabled or header stripped by proxy | Check `OTEL_PROPAGATORS`, gateway, and message metadata |
| Trace ID right but parent span wrong | Injected wrong context or header overwritten | Check current span at injection time |
| Two formats carry different trace IDs | Dual-write or client sent conflicting headers | Apply precedence rule and inspect gateway |
| B3 propagator not found | Extension absent from distribution | Add compatible dependency/agent extension or translate at gateway |
| Traces over-sampled | Sampled flag trusted from untrusted source | Check remote parent sampling policy |
| Baggage lost or too large | Proxy filters headers or metadata exceeds limit | Check allowlist, size, and broker config |

When investigating, start with a single request and collect headers at every boundary you are permitted to inspect. Compare trace ID and parent span ID before and after the gateway. Do not check only application configuration: proxies, service meshes, API gateways, and broker clients can all strip or alter metadata.

## 16. Propagator selection checklist for Java/Spring Boot systems

- W3C Trace Context is chosen as the default format for new services.
- Each legacy system has its format and header style explicitly documented.
- B3 single and B3 multi are distinguished; never assume they share the same configuration.
- Jaeger or X-Ray is enabled only when a peer truly needs it and the runtime includes the corresponding extension.
- Extract/inject is placed at the appropriate HTTP or messaging boundaries.
- Clear rules exist when multiple formats appear simultaneously and conflict.
- Composite/dual-write is used only during a time-bounded compatibility phase.
- Trace ID, parent span ID, and sampled flag are verified across multiple hops.
- Baggage has an allowlist, size limit, and contains no sensitive data.
- Trace headers are never used as an authentication or authorization mechanism.
- Sampling policies account for trust boundaries of remote parents.
- A plan exists to measure and retire legacy formats after migration.

For `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, the typical strategy is to standardize internally on W3C Trace Context, translate legacy formats at a gateway or adapter, and enable dual-read/dual-write only for as long as needed. This structure keeps traces continuous across Java/Spring Boot services while allowing controlled integration with systems that cannot upgrade immediately.
