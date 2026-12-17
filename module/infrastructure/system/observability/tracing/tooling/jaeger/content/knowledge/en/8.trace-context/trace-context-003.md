# Legacy Jaeger Context Propagation Formats and Migration Phases

In distributed systems, a trace maintains cross-service relationships only when every component forwards the request's trace context properly. This context is typically carried in HTTP headers or RPC metadata, containing the trace ID, current span ID, and control flags. Systems using legacy Jaeger clients may propagate context via the proprietary `uber-trace-id` header; others use B3 or W3C Trace Context. When migrating to OpenTelemetry and Jaeger v2, you must identify existing formats, configure compatible propagators, and migrate in phases so traces do not break across services.

Jaeger v2 ingests spans via OTLP, but OTLP is a telemetry export protocol from SDKs or Collectors to the backend. It does not replace application-to-application propagation. A request may carry `traceparent` from service A to B, after which B creates a child span and exports it via OTLP to Jaeger v2. Consequently, switching the backend to Jaeger v2 does not automatically convert propagation headers across all applications. You must address the context propagation layer separately across SDKs, agents, frameworks, and proxies.

## 1. Where Is Trace Context Propagated?

When a service receives a request carrying trace context, instrumentation reads the context from headers or metadata, creates a server span attached to the existing trace, and injects a new context into the outgoing call to the next service. Each injection typically uses the current span's ID as the parent ID on the receiving side. As a result, Jaeger can build the span tree and represent relationships across services.

Typical flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Service A
    participant B as Service B
    participant J as Jaeger v2
    C->>A: Request without trace context
    A->>A: Create trace and server span
    A->>B: Request with trace context
    B->>B: Extract context, create child span
    B->>J: Export span via OTLP
    A->>J: Export span via OTLP
```

Two operations must be distinguished:

- **Extract:** reads headers or metadata from an incoming request, identifying the trace and parent span to establish context in the current process.
- **Inject:** writes the current context into an outgoing request so the next service can continue the trace.

SDKs call this mechanism a propagator. A propagator knows how to read and write a specific format, such as Jaeger, B3, or W3C Trace Context. HTTP client/server instrumentation usually invokes the propagator automatically; if an application uses internal protocols or message brokers, you must ensure context is passed via an appropriate carrier.

The Collector receives spans already created and exported by the SDK. The Collector does not automatically read `uber-trace-id` from business HTTP requests to construct parent–child relationships for applications. Cross-service trace stitching occurs at the moment instrumentation extracts and injects context. Therefore, when a trace splits into multiple trace IDs, inspect propagators at both ends of the request before inspecting Jaeger storage.

## 2. Legacy Jaeger Format: uber-trace-id

Legacy Jaeger client libraries propagate context via an HTTP header named `uber-trace-id`. The header value has the structure:

```text
uber-trace-id: {trace-id}:{span-id}:{parent-span-id}:{flags}
```

Fields are separated by colons:

| Field | Meaning | Characteristics |
|---|---|---|
| `trace-id` | Current trace identifier | Can be 64-bit or 128-bit in hex format, depending on client and configuration |
| `span-id` | Current span identifier | Typically 64-bit in hex format |
| `parent-span-id` | Parent span identifier | May be 0 when the span is a root according to client representation |
| `flags` | Trace status flags | Represented in hex; includes information such as sampled and debug per Jaeger convention |

Illustrative example:

```text
uber-trace-id: 463ac35c9f6413ad:a2fb4a1d1a96d312:0000000000000000:1
```

Trace ID and span ID are hex values, not arbitrary strings. The sampled flag is typically represented in the lowest bit; exact flag meanings must be interpreted according to the client version and implementation. Do not manually alter flags or convert them to booleans by comparing the entire byte against a fixed value without checking the relevant bit.

Legacy Jaeger clients can use 64-bit or 128-bit trace IDs. Some systems store trace IDs as 16 hex characters, while others use 32 characters. When converting to W3C Trace Context, the trace ID must be represented as exactly 32 hex characters (16 bytes); if the source is only 64-bit, the bridge can zero-extend it according to the chosen compatibility rule. All services in the same journey must produce the same logical trace ID representation after conversion.

The `uber-trace-id` header belongs to the legacy Jaeger format. It is neither an OTLP header nor a W3C header name. If a proxy restricts headers via an allowlist, you must permit this header while services still use Jaeger clients. Once all services have migrated to the new propagator, you can stop transmitting the legacy header after confirming no consumers still depend on it.

## 3. B3 Single and Multi Formats

B3 is widely used in the tracing ecosystem, particularly in systems that previously used Zipkin or service meshes with B3 support. B3 has two representations: single-header and multi-header.

### B3 single-header

The single-header format uses the `b3` header with fields separated by hyphens:

```text
b3: {traceId}-{spanId}-{samplingState}-{parentSpanId}
```

Illustrative example:

```text
b3: 463ac35c9f6413ad-a2fb4a1d1a96d312-1
```

Trailing fields may be omitted under B3 rules. Sampling state can represent sampled, not-sampled, or debug according to B3 conventions. When parsing the header, do not assume every request contains all four components.

### B3 multi-header

The multi-header format splits fields across multiple HTTP headers:

| Header | Meaning |
|---|---|
| `X-B3-TraceId` | Trace ID |
| `X-B3-SpanId` | Current Span ID |
| `X-B3-ParentSpanId` | Parent Span ID, if present |
| `X-B3-Sampled` | Sampling state |
| `X-B3-Flags` | Debug flag per B3 conventions |

Example:

```http
X-B3-TraceId: 463ac35c9f6413ad
X-B3-SpanId: a2fb4a1d1a96d312
X-B3-Sampled: 1
```

Do not send B3 single and multi simultaneously with conflicting values. If a system supports both, define the precedence order and behavior when headers are missing or invalid. Some libraries have their own precedence rules; check the propagator version and standardize configuration across services.

B3 and Jaeger `uber-trace-id` can both carry trace ID, span ID, and sampling info, but their structure, encoding rules, and flag representations differ. You cannot simply rename `uber-trace-id` to `b3` and expect the value to be understood properly. You must use a propagator or bridge that translates fields and formats.

## 4. W3C Trace Context: traceparent and tracestate

W3C Trace Context is the standardized format for propagating trace context between services over HTTP. The primary header is `traceparent`, with structure:

```text
traceparent: {version}-{trace-id}-{parent-id}-{trace-flags}
```

With the common current version `00`, the structure has fixed lengths:

| Field | Length | Meaning |
|---|---:|---|
| version | 2 hex characters | Format version |
| trace-id | 32 hex characters | 128-bit Trace ID |
| parent-id | 16 hex characters | Caller's Span ID |
| trace-flags | 2 hex characters | Flags, with the sampled bit in the lowest bit |

Example:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
```

Trace ID and parent ID must not be all zeros. `traceparent` carries the minimal context needed to stitch traces; `tracestate` is an optional header carrying supplementary key-value info from vendors. Do not use `tracestate` in place of `traceparent`: without a valid `traceparent`, OpenTelemetry components generally cannot determine the parent trace from `tracestate` alone.

W3C Trace Context has its own versioning and validation rules. If the header has the wrong length, invalid hex characters, or all-zero IDs, the propagator may ignore the context and start a new trace. Thus, when debugging split traces, inspect the actual header values at each hop rather than merely checking whether the header exists.

The sampling flag in `traceparent` is a bitfield. The sampled bit indicates the sampling decision carried with the trace context; it is not the entire sampling policy and does not replace samplers in the SDK or Collector. Vendors may store extra info in `tracestate`, but you should not invent vendor keys without following W3C rules and corresponding policies.

## 5. Comparing Formats and Compatibility Relationships

| Criterion | Jaeger `uber-trace-id` | B3 | W3C Trace Context |
|---|---|---|---|
| Primary header | `uber-trace-id` | `b3` or `X-B3-*` | `traceparent`, optional `tracestate` |
| Trace ID | 64-bit or 128-bit depending on client | 64-bit or 128-bit | 128-bit |
| Span ID | 64-bit | 64-bit | 64-bit |
| Sampling | Jaeger flags | Sampling state / debug flags | Trace flags |
| Vendor state | Per Jaeger and client format | Per B3 | Standardized `tracestate` |
| Scope | Legacy Jaeger systems | Multiple tracing ecosystems | Cross-system interoperability standard |
| Conversion method | Requires Jaeger propagator or bridge | Requires B3 propagator or bridge | W3C propagator in OpenTelemetry |

These formats share the same goal but are not identical in representation. Conversion must preserve at least the trace ID, current parent span ID, and sampling decision according to an agreed policy. If the source has a 64-bit trace ID, a W3C destination requires 128 bits; the padding rule must be consistent across all services so spans do not split into separate traces.

Not all vendor-specific information maps one-to-one. For instance, Jaeger-specific flags may carry semantics not fully represented in W3C trace flags. The bridge must determine which fields are preserved, which move into vendor state if appropriate, and which cannot be translated. Do not silently convert a debug flag into a sampled flag or vice versa if doing so alters data collection policy.

## 6. Configuring Propagators During Migration

In OpenTelemetry, propagators determine which formats are extracted from incoming requests and injected into outgoing requests. Many SDKs support configuring propagators via the `OTEL_PROPAGATORS` environment variable, though supported values vary by language, SDK, and instrumentation version.

Example configuring W3C Trace Context and Baggage in an OpenTelemetry environment:

```bash
OTEL_PROPAGATORS=tracecontext,baggage
```

If the system still has services that only understand B3, you may need to also enable the B3 propagator when supported by the SDK:

```bash
OTEL_PROPAGATORS=tracecontext,baggage,b3
```

Some implementations support B3 multi-header or Jaeger propagation separately via extension modules. Do not assume `jaeger`, `b3multi`, or composite support exist in every SDK. Check the documentation and supported propagator list of the exact Java Agent, SDK, or framework version running. If the SDK lacks a Jaeger propagator, you need a compatibility bridge at the application layer or a format-aware proxy; simply adding an unsupported name to an environment variable does not create compatibility.

There are two common strategies:

- **Extract multiple formats, inject one standard format:** services accept context from Jaeger, B3, or W3C, but emit only W3C when calling the next service. This suits gradual migration if the SDK supports composite extraction and has clear precedence rules.
- **Extract and inject multiple formats during the compatibility phase:** used when legacy downstreams cannot yet accept W3C. Avoid generating headers with conflicting values, and define how a service selects context if it receives multiple headers.

The end goal should be a single common format, typically W3C Trace Context for new OpenTelemetry services. Maintaining multiple formats long-term increases complexity, makes debugging harder, and easily produces fragmented traces if services select different headers.

## 7. Roadmap for Migrating from Jaeger Clients to OpenTelemetry

Do not migrate all services at once if the system spans multiple teams, languages, and application versions. A phased roadmap helps maintain continuous traces and enables rollback.

### Phase 1: Inventory current formats

Collect a list of services, tracing libraries, client versions, propagation headers, and transports in use. Check HTTP, gRPC, message queues, and asynchronous flows. A single service might use `uber-trace-id` for HTTP while using B3 at the ingress or service mesh layer.

Record where root spans are created, where context is extracted, and where context is injected. Determine whether proxies strip, overwrite, or normalize headers. Without knowing which boundaries use legacy formats, swapping SDKs can break traces without clear signs in application logs.

### Phase 2: Set up OpenTelemetry and Jaeger v2

Deploy Jaeger v2 with a working OTLP receiver and storage pipeline. Configure a pilot application using the OpenTelemetry SDK or Java Agent to send OTLP to Jaeger v2. Verify that traces are stored and queryable in the UI.

At this phase, designate W3C Trace Context as the target format for new applications. Check Resource attributes such as `service.name`, `service.version`, and `deployment.environment.name` to distinguish traces from old and new versions.

### Phase 3: Enable boundary compatibility

Configure services or gateways to extract both legacy formats and W3C during the transition period. When a request enters from a legacy client, the bridge reads `uber-trace-id` or B3, translates it into internal context, and injects W3C when calling new services. Conversely, emit legacy headers only if downstreams do not yet understand W3C.

Explicitly define precedence order when a request carries multiple formats simultaneously. If `traceparent` and `uber-trace-id` contain different trace IDs, do not choose randomly. Log the inconsistency, apply the documented precedence rule, and avoid stitching two contexts into a false trace.

### Phase 4: Migrate service by service

Migrate services in batches to the OpenTelemetry SDK or agent. For each service, verify:

- Context can be extracted from both legacy and new upstreams within the designed compatibility scope.
- The exact format required by downstreams is injected.
- Trace ID does not change across conversion boundaries.
- Span IDs and parent relationships are freshly created properly.
- Sampling is neither upgraded nor downgraded outside policy.
- Traces are exported via OTLP and appear in Jaeger v2.

Roll out in small groups, monitor the rate of complete cross-service traces, and roll back if propagation breaks. Do not test only a single isolated span; run a request across at least two or three services to verify parent–child relationships.

### Phase 5: Retire legacy headers

Once no downstreams depend on `uber-trace-id` or B3, stop injecting legacy headers. Continue monitoring gateway logs and metrics to detect clients still sending legacy formats. Only remove bridges after confirming no services, background jobs, consumers, or proxies remain dependent.

After cutover, document the W3C convention and keep propagation tests as part of integration testing. If you must support an external system still using a legacy format, place the bridge at the integration boundary instead of forcing the entire internal network to keep emitting multiple formats.

## 8. Considerations When Translating Trace ID and Sampling

The logical Trace ID must be preserved during format translation. If a legacy Jaeger client uses a 64-bit trace ID, the bridge must map it to W3C 128-bit using a consistent rule, such as zero-extending the 64-bit portion into the 128-bit field. Do not let different services choose different padding schemes or alter byte order. W3C Trace IDs are represented as 32 hex characters, not Base64.

The current Span ID in a propagation header represents the parent span that the receiving service will link to. When service B receives context from A, B creates a new span with its own span ID and a parent ID pointing to A's span. Do not copy A's span ID as B's span ID; doing so causes duplicate identifiers and breaks trace structure.

Sampling must also be translated deliberately. Jaeger flags, B3 sampling state, and W3C trace flags have different representations. Define how sampled/not-sampled, debug, and special states map. Do not assume every bit in legacy flags equals the W3C sampled bit. If policy involves tail sampling, ensure propagation does not drop the trace ID and the gateway/collector receives enough spans to make decisions.

`tracestate` can hold vendor-specific information, but it is not a place to dump all Jaeger flags indiscriminately. Only retain well-defined information conforming to W3C limits and syntax. If no safe mapping exists, document that vendor-specific metadata is not preserved and evaluate the impact before cutover.

## 9. Testing Propagation Across HTTP and Message Queues

An integration test should initiate a request from the first service, call through a downstream service, and verify that all spans share the same trace ID in Jaeger. You can inspect headers at boundaries using debug logs with sensitive data scrubbed, or with dedicated test instrumentation.

For HTTP, verify:

1. Which header the incoming request carries: `uber-trace-id`, B3, or `traceparent`.
2. Server instrumentation extracts context accurately and creates a server span.
3. HTTP client injects context in the chosen format.
4. Proxies/ingress preserve required headers.
5. Downstream service extracts the correct trace ID and parent ID.
6. Both services export spans via OTLP to Jaeger v2.

For message queues, propagation does not necessarily use HTTP headers. Context is typically injected into message metadata or the messaging framework's carrier. The producer must write context into the message; the consumer extracts it before creating the processing span. If messages are batched or a consumer processes multiple messages, span links may be needed instead of a single parent. Use messaging instrumentation or the appropriate propagation API; do not shove HTTP header fields into the business payload in an uncontrolled way.

When crossing background jobs or schedulers, trace context may need to be stored in job metadata to resume when the worker executes. Distinguish between continuing the existing trace and starting a new trace linked to the source trace. The choice depends on the business model and causal relationship between tasks.

## 10. Diagnosing Fragmented Traces During Migration

| Symptom | Possible cause | What to check |
|---|---|---|
| Each service appears as a separate trace | Upstream and downstream propagators use different formats or extraction failed | Check headers at the boundary and propagator logs |
| Legacy service does not connect to new service | Downstream only reads `uber-trace-id` or B3, while upstream only injects W3C | Enable bridge or configure compatible propagators |
| Trace ID changes at a hop | Inconsistent 64-bit/128-bit mapping or context recreated | Compare trace IDs before/after conversion and check ID padding/byte order |
| Incorrect parent–child spans | Confusing current span ID with parent ID or using wrong carrier | Inspect injected span ID and extracted parent ID |
| Trace sampled differently than expected | Jaeger/B3 flags mapped incorrectly to W3C trace flags | Check sampling rules and SDK sampler |
| Both traceparent and uber-trace-id exist inconsistently | Two headers generated from different contexts or proxy overwrote one | Define precedence, log conflicts, and remove conflicting headers |
| HTTP traces connect but message traces break | Context not injected into message metadata | Check producer/consumer instrumentation and carrier |
| Headers never reach target service | Ingress, proxy, or service mesh filters headers | Check allowlists, rewrites, and header forwarding policies |

To isolate the issue, select a request with a known trace ID and observe it at each hop. Compare incoming headers with the extracted context, then inspect outgoing headers. If the trace ID already changed before OTLP export, the bug is in propagation or instrumentation. If trace ID and span relationships are correct but Jaeger has no data, proceed to check the OTLP exporter, Collector pipeline, sampling, and storage.

Do not log full headers if requests contain tokens or credentials. When logging propagation, keep only needed trace fields and follow data governance policies. Avoid letting trace headers from untrusted clients dictate tenant selection or access permissions; trace context is for telemetry correlation, not authentication.

## 11. Safe Migration Checklist

- Inventory all formats in use: Jaeger `uber-trace-id`, B3 single/multi, and W3C Trace Context.
- Identify propagators and library versions on every service, proxy, and message consumer.
- Choose W3C Trace Context as the standard format for new OpenTelemetry services.
- Set up extraction for legacy formats during the transition phase if supported by the SDK or bridge.
- Standardize precedence rules when requests carry multiple propagation headers.
- Preserve trace ID, generate a new span ID for every span, and maintain accurate parent relationships.
- Map sampling flags deliberately; do not equate debug flags with the sampled flag.
- Test HTTP, gRPC, and message queues across multiple services.
- Verify traces are exported via OTLP, stored in Jaeger v2, and displayed completely in the UI.
- Stop emitting legacy headers only when no downstreams depend on them.
- Remove bridges after metrics and logs confirm no traffic remains on legacy formats.

Jaeger v2 ingests traces via OTLP, while stitching spans across services depends on propagators in applications and intermediary components. Understanding `uber-trace-id`, B3, and W3C Trace Context helps preserve correlation during the transition from legacy Jaeger clients to OpenTelemetry. A migration plan tested at every boundary keeps trace IDs and parent–child relationships consistent, reduces trace fragmentation risk, and ensures Jaeger continues providing a complete view of cross-service requests.
