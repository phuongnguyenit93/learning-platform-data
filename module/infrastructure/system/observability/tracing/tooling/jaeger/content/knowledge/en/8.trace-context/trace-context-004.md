# Propagating Context Across HTTP Clients, Servers, and Intermediary Proxies

## Objectives

A trace can describe a journey across multiple services only when components properly propagate trace context across network boundaries. In HTTP, the client sends a request carrying tracing context; the server extracts that context to create the request-handling span; if the server calls another service, HTTP client instrumentation injects a new context into the outgoing request. Proxies or API gateways sitting between services also affect the path of these headers.

Jaeger v2 receives and stores spans via OTLP, then provides search and trace analysis capabilities. Jaeger does not inject Trace IDs into HTTP requests, nor does it rewrite headers across proxies. Context propagation happens within applications, OpenTelemetry instrumentation, Micrometer Tracing, or proxies with tracing integration.

After this lesson, you will be able to:

- Explain how `traceparent`, `tracestate`, and `baggage` are transmitted over HTTP.
- Distinguish extracting context on the server from injecting context on the client.
- Configure Spring Boot/Micrometer or OpenTelemetry Java for automatic propagation.
- Verify whether proxies, gateways, and load balancers preserve or properly update trace headers.
- Identify broken traces, unintended root spans, or duplicate spans.
- Design secure propagation across trust boundaries and handle retries.

## Context Flow Through an HTTP Request

Suppose a browser calls `checkout-service`, which calls `inventory-service` through a reverse proxy. Context is propagated in the following steps:

```mermaid
sequenceDiagram
    participant U as HTTP client
    participant C as checkout-service
    participant P as Reverse proxy
    participant I as inventory-service
    U->>C: Request + traceparent
    Note over C: Extract context, create server span
    C->>P: Request + client span's traceparent
    Note over P: Forward header or create span if instrumented
    P->>I: Request + trace context
    Note over I: Extract context, create server span
    I-->>P: HTTP response
    P-->>C: HTTP response
    C-->>U: HTTP response
```

When `checkout-service` receives a request, HTTP server instrumentation reads context from headers and creates a server span. When the service calls `inventory-service`, HTTP client instrumentation creates a child client span and injects the client span's context into the outgoing request. The destination service extracts the context and creates the next child server span. Spans share the same Trace ID and proper parent–child relationships, enabling Jaeger to display a continuous trace.

If the reverse proxy merely forwards HTTP without tracing instrumentation, it typically does not create a new span. The proxy must forward propagation headers intact so the backend can extract context. If the proxy has tracing instrumentation, it can create a server span for the incoming request and a client span for the outgoing request; in that case, it must inject the client span's context upstream.

## W3C Trace Context: Core Headers

W3C Trace Context is the standard propagation format in OpenTelemetry. The two primary headers are `traceparent` and `tracestate`.

### `traceparent`

`traceparent` carries minimal identification and sampling state. The `00` version format has the structure:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
│  │                                │                └─ trace-flags
│  │                                └────────────────── parent-id
│  └─────────────────────────────────────────────────── trace-id
└────────────────────────────────────────────────────── version
```

| Field | Size in version `00` | Meaning |
|---|---:|---|
| Version | 2 hex characters | Header format version |
| Trace ID | 32 hex characters | 16-byte trace identifier, must not be all zeros |
| Parent ID | 16 hex characters | Span ID of the operation issuing the request, 8 bytes, must not be all zeros |
| Trace flags | 2 hex characters | Flags such as sampled in the lowest bit |

For example, `01` in the flags field indicates the sampled bit is set. This is a propagation hint regarding the trace's sampling decision, not a guarantee that Jaeger has stored the trace. Collectors, downstream samplers, export failures, or storage issues can still prevent the trace from appearing.

Whenever a service makes an outbound request, it must send a `traceparent` representing the current span on the sending side. Therefore, the parent ID on a downstream request is normally the Span ID of the newly created client span, not always the Span ID of the initial server span.

### `tracestate`

`tracestate` carries additional information intended for compatible tracing vendors or systems. It travels alongside `traceparent` to preserve metadata from systems participating in trace propagation. Applications and proxies should preserve valid entries they do not own while adhering to W3C limits and formatting rules.

Do not use `tracestate` as a store for arbitrary business data, tokens, user info, or large payloads. It is size-limited propagation metadata that may pass through many services.

### `baggage`

OpenTelemetry defines W3C Baggage to propagate arbitrary key-value pairs via context. For example:

```http
baggage: tenant-tier=gold,region=ap-southeast-1
```

Baggage differs from `traceparent`: it does not identify traces or spans, but carries metadata that needs to traverse services. The SDK can read baggage and write certain values into span attributes depending on instrumentation configuration. Sending baggage does not mean Jaeger automatically displays all those values; inspect instrumentation and attribute recording policies.

Include only minimal necessary data in baggage. Do not transmit passwords, access tokens, session IDs, email addresses, personal data, or sensitive information. Baggage can be forwarded to many services and systems outside the initial trust boundary. Limit entry counts, key/value lengths, and total header size.

## Extracting Context in the HTTP Server

HTTP server instrumentation performs two main tasks:

1. Read propagation headers from the incoming request.
2. Use the extracted context as the remote parent for the new server span.

With W3C Trace Context, the server reads `traceparent` and `tracestate`. If baggage propagation is enabled, it also reads the `baggage` header. The server should not parse header strings manually via splitting or regex; use OpenTelemetry's propagator, which handles formatting, versions, invalid values, and standard rules.

In Spring Boot, Micrometer Tracing/OpenTelemetry auto-configuration typically integrates with servlet or reactive web instrumentation. When a request arrives, the server span is created and placed in the current context during request processing. Child operations created during this time can use the current context as their parent.

If an application constructs the OpenTelemetry SDK manually, configure appropriate `ContextPropagators`, such as a composite W3C Trace Context and W3C Baggage propagator. If the propagator is missing or inconsistently configured, requests will still execute normally, but traces at the destination service may start with a new Trace ID.

### When headers are invalid or missing

If a request lacks `traceparent`, the server normally creates a new root trace according to its sampler. If the header is invalid, the propagator should not trust or use malformed identifiers; the server treats it as having no valid remote parent and creates a new context per SDK behavior. Specific behavior for future versions or extended headers follows the W3C specification and implementation in use.

Do not attempt to repair a malformed header by guessing the Trace ID or Parent ID. Log a diagnostic message at an appropriate level, discard the invalid header, and let the SDK create a fresh context.

## Injecting Context in the HTTP Client

HTTP client instrumentation takes the current context, creates a client span, and injects that span's context into the outbound request. With W3C, the request gets `traceparent`; `tracestate` and `baggage` are propagated if present in context and supported by the propagator.

In Spring Boot, use auto-configured builders to preserve instrumentation:

```java
@Service
public class InventoryClient {

    private final RestClient client;

    public InventoryClient(RestClient.Builder builder) {
        this.client = builder
                .baseUrl("http://inventory-service")
                .build();
    }

    public InventoryItem find(String sku) {
        return client.get()
                .uri("/items/{sku}", sku)
                .retrieve()
                .body(InventoryItem.class);
    }
}
```

Spring-managed builders can attach Observation and tracing instrumentation. If you construct a `RestClient` manually with an unconfigured builder or use an uninstrumented HTTP client, outbound requests may lack client spans and propagation headers. In that case, add the corresponding instrumentation or configure the builder per framework guidance.

When using the OpenTelemetry Java API directly, the same principle applies: create a span within the current context, make that context current while sending the request, and use `TextMapPropagator.inject` with the HTTP client's carrier. Do not hard-code Trace ID/Span ID into headers because each request requires its own context and the SDK must manage parent relationships.

## Proxies and API Gateways in the Middle

Proxies can operate in two different ways.

### Pass-through proxy

A reverse proxy without tracing instrumentation does not need to create spans. It must forward the propagation headers sent by the client—specifically `traceparent`, `tracestate`, and `baggage`—to upstream services. Check header allowlists, denylists, header normalization, and security middleware configurations, as some gateways permit only explicitly declared headers.

Basic Nginx example forwarding request headers by default:

```nginx
location / {
    proxy_pass http://application_backend;
    proxy_pass_request_headers on;
    proxy_set_header Host $host;
}
```

`proxy_pass_request_headers` defaults to `on`; the example emphasizes that the proxy must not disable request header forwarding if upstream services are to receive propagation headers. If a custom header allowlist is configured, explicitly add `traceparent`, `tracestate`, and `baggage` per policy. Check rewrite or header-removal rules on both ingress and egress.

### Instrumented proxy

An instrumented proxy or gateway extracts context from the incoming request and creates a server span or equivalent span. When the proxy calls upstream, it creates an outbound client span and injects that span's context. When the backend extracts it, its span relates to the proxy's span, allowing the trace to show both gateway processing time and the upstream call.

In this scenario, the proxy must not simply copy the old incoming `traceparent` to the outbound request after creating a client span. Keeping the old parent ID attaches the upstream span directly under the operation before the proxy, bypassing the proxy's client span. Instrumentation must inject the new context corresponding to the outbound span.

### Checking headers modified by proxies

When a trace breaks at the gateway, check in order:

1. Does `traceparent` reach the proxy from the client?
2. Does the proxy strip, replace, or regenerate the header?
3. If the proxy is instrumented, does it create a span and inject outbound context?
4. Does the header reach upstream after passing through auth middleware, rewrites, and routing?
5. Does upstream extract the context and create a server span in the same Trace ID?

Do not log full baggage or sensitive headers in production. When diagnostics are required, log sanitized Trace ID/Span ID or only non-sensitive metadata in compliance with system data policies.

## Trust Boundaries and Context Security

Trace headers are client-supplied data and can be spoofed. A public-facing service should not blindly trust every `traceparent`, `tracestate`, or baggage from the Internet. A sender could attempt to attach requests to bogus traces, manipulate the sampled flag, or inject large metadata to consume resources.

Key principles:

- Define trust boundaries: public gateways can strip or replace context arriving from untrusted sources before creating internal context.
- If you need to retain linkage to an external trace, consider starting a new internal trace and using a span link to reference the external context instead of blindly inheriting it.
- Limit the size and count of baggage entries; allowlist only permitted keys.
- Never use baggage for authorization, tenant authentication, or passing secrets.
- Do not let clients arbitrarily dictate system sampling policy solely via trace flags.
- Ensure proxies do not log sensitive headers in access logs or error logs.
- Use TLS between clients, proxies, and services when data crosses untrusted networks.

The sampling flag in `traceparent` is part of the propagation protocol, not proof that a request is trustworthy or must be stored. Samplers in each system must still enforce organizational operational policies.

## Retries, Redirects, and Multiple Upstream Calls

An HTTP request can trigger multiple outbound attempts due to retries, redirects, or failovers. Each attempt is a separate network execution and may warrant its own client span to reflect latency, status, and errors per attempt. HTTP client instrumentation usually manages span lifecycles per request/attempt; verify the behavior of the library in use.

When a proxy retries upstream, if the proxy has tracing instrumentation, each attempt should be clearly represented in the trace. Each attempt's context should be injected per its corresponding client span. If the proxy merely forwards headers without creating spans, it may forward the same context per its implementation policy; the trace then will not show individual attempt details at the proxy.

Redirects to a different origin require evaluating header policies. Do not automatically send baggage or sensitive metadata to a domain outside the same trust boundary. HTTP clients and proxies should enforce header security policies upon cross-origin redirects.

## Verifying Propagation with an HTTP Example

A request can carry illustrative headers:

```http
GET /orders/123 HTTP/1.1
Host: checkout.example.internal
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor-a=value1
baggage: tenant-tier=gold,region=ap-southeast-1
```

This is structurally valid illustrative data, not values to hard-code into applications. When `checkout-service` receives the request, it creates a server span with the extracted Trace ID and a new Span ID. When calling `inventory-service`, it creates a new client span and injects `traceparent` with the same Trace ID and a new parent ID. `inventory-service` creates a server span as a child of that client span.

To verify in a local environment:

1. Start Jaeger v2 with the OTLP receiver and Query UI.
2. Instrument `checkout-service` and `inventory-service` with Micrometer Tracing/OpenTelemetry.
3. Set W3C propagation format on both services.
4. Send a request through the reverse proxy to checkout.
5. Use test tools or controlled logging to confirm the proxy forwards propagation headers.
6. Search for the `checkout-service` trace in Jaeger.
7. Verify that the checkout server span, the inventory client call span, and the inventory server span share the same Trace ID and correct parent relationships.
8. Try stripping `traceparent` at the proxy in the local environment and observe upstream starting a new trace.
9. Restore forwarding and confirm the trace becomes seamless again.

Do not compare Trace ID alone. Inspect Parent Span ID and Span ID of each operation to verify that parent–child relationships accurately reflect the call flow.

## Diagnosing Broken Trace Errors

| Symptom | Common cause | How to verify |
|---|---|---|
| Each service has a different Trace ID | Server fails to extract context or client fails to inject | Check `traceparent`, propagators, and client/server instrumentation |
| Trace has frontend but lacks downstream services | Proxy strips headers, outbound client lacks instrumentation, or call uses another client | Inspect headers on both sides of proxy and HTTP client config |
| Downstream span is a root span | `traceparent` is missing/invalid or context is not made current | Check incoming headers and current context before span creation |
| Downstream span has wrong parent | Proxy forwards old `traceparent` after creating its own span | Let instrumentation inject the outbound client span's context |
| Duplicate spans for one HTTP request | Both Java agent and framework instrumentation create spans | Check auto-instrumentation mechanisms and tracer providers |
| Trace ID is continuous but proxy span is missing | Proxy only forwards headers and lacks tracing instrumentation | This may be expected behavior; instrument proxy if visibility into it is needed |
| Baggage disappears | Propagator disabled, proxy filters headers, or middleware removes it | Check baggage propagator and header allowlists |
| Baggage or trace headers too large | Too many key/values or duplicated headers | Limit entries/sizes and drop unnecessary metadata |
| Untrusted external trace inherited | Gateway trusts context from public clients | Establish trust boundaries and root/link policies at gateway |

Isolation workflow:

1. Pick a specific request and record the Trace ID at client, proxy, and target service.
2. Inspect `traceparent` right before and after each proxy boundary.
3. Identify which components create new spans and which merely forward headers.
4. Verify propagators configured on both client and server.
5. Check whether the HTTP client library is instrumented and uses the current context.
6. Inspect proxy header policies, retries, redirects, and auth middleware.
7. Search the trace in Jaeger by the exact Trace ID, then compare Span IDs and Parent Span IDs.

If the OTLP receiver does not receive spans, troubleshoot the export path separately; propagation may be working properly while data fails to reach Jaeger due to exporter, network, sampling, or storage errors.

## Implementation Checklist

- [ ] Client and server agree on W3C Trace Context or the chosen propagation format.
- [ ] HTTP server extracts context before creating the server span.
- [ ] HTTP client creates a client span and injects that span's context.
- [ ] Uninstrumented proxies preserve required propagation headers.
- [ ] Instrumented proxies inject new outbound context instead of copying the old parent.
- [ ] `traceparent`, `tracestate`, and `baggage` headers are handled per allowlists and size limits.
- [ ] Redirects and retries do not leak baggage to origins outside the trust boundary.
- [ ] Gateway enforces policies for trace context supplied by untrusted clients.
- [ ] Baggage and trace flags are never used for authentication or authorization.
- [ ] Traces are verified in Jaeger via Trace ID, Span ID, and Parent Span ID.
- [ ] Application logs and proxy access logs do not expose sensitive data in headers.

## Key Takeaways

HTTP servers extract context from incoming requests; HTTP clients inject the outbound span's context; uninstrumented proxies must forward propagation headers; instrumented proxies must inject new context for upstream calls. `traceparent` links traces and spans, `tracestate` preserves vendor metadata, and `baggage` propagates optional metadata. Inspect both headers and Span ID/Parent Span ID relationships, and establish clear trust boundaries before inheriting context from external clients.

## References

- [W3C Trace Context](https://www.w3.org/TR/trace-context/) — `traceparent`, `tracestate` formats and propagation rules.
- [W3C Baggage](https://www.w3.org/TR/baggage/) — baggage propagation format and limits.
- [OpenTelemetry Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — injecting/extracting context across service boundaries.
- [OpenTelemetry Propagators Specification](https://opentelemetry.io/docs/specs/otel/context/api-propagators/) — TextMapPropagator, composite propagators, and propagation API.
- [Spring Boot Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html) — Micrometer Tracing, propagation, and HTTP client instrumentation.
- [Jaeger v2 Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/) — ingesting traces via OTLP and querying in Jaeger.
