# Split Traces Due to Lost Context or Different Propagator Configurations

A request passing through multiple services only forms a continuous trace when every service propagates and restores the trace context properly. If one service fails to inject context into an outgoing request, the receiving service fails to extract headers, or two services use incompatible propagators, the downstream service may start a new trace with a different Trace ID. In Jaeger, this typically appears as multiple separate traces: the first trace ends at one service, while the next trace begins with another root span.

Jaeger v2 ingests spans via OpenTelemetry/OTLP, stores them, and displays relationships between spans. Jaeger does not merge two traces with different Trace IDs, nor can it recover parent context lost before spans were sent to the backend. Consequently, you must investigate at service boundaries: whether headers or metadata are injected, whether the transport preserves them, whether the receiving SDK uses a matching propagator, and whether context survives across threads, coroutines, queues, or callbacks.

This guide explains how to recognize split traces, distinguish propagation failures from sampling or export loss, inspect W3C Trace Context and B3, handle HTTP/gRPC/message brokers, standardize SDK configuration, and verify results in Jaeger.

## 1. Trace Context and the Role of Propagators

A trace is assembled from multiple spans. Each span has a Trace ID, Span ID, and optionally a Parent Span ID. Spans in the same trace share a Trace ID; parent-child relationships are represented via Parent Span ID. When one service calls another, the caller's client span is typically the parent of the callee's server span.

Trace context is the state that must cross process boundaries so the next service continues the current trace. Propagators are responsible for:

- **Inject**: serialize the current context into transport headers or metadata.
- **Extract**: read headers/metadata from incoming requests and restore context.
- **Propagate**: preserve Trace ID, parent span, trace flags, and related state as context flows across multiple services.

OpenTelemetry separates the span creation API from context propagation mechanisms. An SDK can create spans accurately yet traces still split if propagators are unconfigured or the transport drops headers. Jaeger v2 ingests spans already created by the SDK; it does not replace propagators inside applications.

~~~mermaid
sequenceDiagram
    participant A as Service A
    participant P as Propagator A
    participant H as HTTP/gRPC headers
    participant Q as Propagator B
    participant B as Service B
    A->>A: Create client span
    A->>P: Inject current context
    P->>H: Write traceparent / tracestate
    H->>Q: Forward headers over network
    Q->>B: Extract remote context
    B->>B: Create server span with parent
    B-->>A: Response
~~~

If injection, forwarding, or extraction fails, Service B has no valid remote parent. The SDK may start a new root span, splitting the trace.

## 2. Recognizing Split Traces in Jaeger

Open the trace in the Jaeger UI and check for these signs:

- A business request appears as two or more distinct Trace IDs.
- The first trace ends at a client span calling downstream, with no matching server span.
- The second trace starts with a root server span at the downstream service.
- Timestamps and operations of the two traces align closely, yet lack a parent-child link.
- A service appears as a root across many traces even though it is normally called by an upstream service.
- Spans share the same business request correlation ID but have different Trace IDs.

Example:

~~~text
Trace A: 4bf92f3577b34da6a3ce929d0e0e4736
  checkout-api
    └── HTTP POST payment-api   (client span)

Trace B: 9a4f2c8e1d7345a6b8c9012d34567890
  payment-api                   (root server span)
    └── database query
~~~

If two spans belong to the same request yet carry different Trace IDs, check propagation first. If the Trace ID is the same yet a few spans are missing, the cause may be sampling, exporter failures, queue drops, storage indexing delay, or retention—not necessarily a propagator issue.

### 2.1. Fields to Cross-Check

| Field | What to verify | Anomaly indicator |
| --- | --- | --- |
| Trace ID | Is it identical between upstream and downstream? | Changes right at a service boundary |
| Span ID | Is each span's ID unique? | Unexpected duplicates or invalid values |
| Parent Span ID | Does the server span point to the expected client span? | Empty parent or pointing to the wrong span |
| Trace flags | Is the sampled flag propagated consistently? | Upstream and downstream make different sampling decisions |
| Span kind | Are client/server or producer/consumer kinds reasonable? | Missing span on one side of a call |
| Start/end time | Do the two spans align with request timing? | Unusually large gaps or clock skew |
| Links | Are asynchronous relationships represented by span links? | Trying to find parent-child for a fan-in/fan-out relationship |

Trace ID is the fastest indicator of a split trace. Parent Span ID pinpoints the exact broken link. Span links represent causal relationships that are not necessarily parent-child, especially in message processing and batches.

## 3. Distinguishing Lost Context from Lost Spans

Not every incomplete trace is caused by propagators. Before changing configs, classify the phenomenon:

| Phenomenon | Trace ID | Parent relationship | Cause to investigate |
| --- | --- | --- | --- |
| Trace split in two | Different | Cannot be linked | Stripped headers, bad extract, incompatible propagators, context lost across async boundary |
| Missing middle spans | Same across remaining spans | Has gaps | Sampling, SDK not creating spans, exporter/collector drops, storage visibility |
| Trace exists but missing downstream service | Upstream has Trace ID; downstream has no spans | No server span | Downstream uninstrumented, request never arrived, receiver sampling/export error |
| Span appears unexpectedly as root | May be a new Trace ID | Empty Parent ID | Extract found no context or instrumentation started span outside active context |
| Multiple spans share Trace ID but unordered | Same | Parent may be valid | Clock skew, incomplete spans, late ingest, or UI displaying partial data |

Sampling does not normally invent a new Trace ID for the same request; it decides which spans/traces are recorded or exported. With parent-based sampling, the downstream SDK can inherit the sampled flag from the remote parent. If context is lost, downstream may treat the request as a root and apply a different root sampling policy, changing both the Trace ID and the sampling decision.

A Collector filter or exporter drop can also make spans disappear after context was already propagated properly. Therefore, check Trace IDs in the SDK and log correlation before blaming propagators.

## 4. W3C Trace Context

W3C Trace Context is the standard format for propagating context over HTTP. The primary header is `traceparent`; `tracestate` carries supplemental vendor-specific data. `baggage` is a separate header under W3C Baggage, not part of `traceparent`.

Example:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
baggage: tenant=team-a,request-class=interactive
~~~

Structure of `traceparent` version `00`:

~~~text
version-trace-id-parent-id-trace-flags
00     - 4bf92f3577b34da6a3ce929d0e0e4736
       - 00f067aa0ba902b7
       - 01
~~~

| Part | Length | Meaning |
| --- | ---: | --- |
| `version` | 2 hex chars | Format version |
| `trace-id` | 32 hex chars | 16-byte Trace ID, must not be all zeros |
| `parent-id` | 16 hex chars | 8-byte Span ID of the propagating span, must not be all zeros |
| `trace-flags` | 2 hex chars | Trace flags; sampled bit is the least significant bit |

The trailing `01` in the example indicates the sampled bit is set. `00` typically indicates the sampled bit is unset. Do not interpret the entire flags byte as a single boolean; other bits have meaning per the standard version and implementation.

Headers can be stripped by proxies, API gateways, or middleware if absent from forwarded header allowlists. When that happens, the downstream service cannot extract the remote parent even though upstream created a client span.

### 4.1. Common W3C Issues

- Gateway forwards only a subset of headers and drops `traceparent` or `tracestate`.
- Application constructs HTTP requests manually without instrumentation or calling `inject`.
- Middleware creates a new span without making it the current span before injecting.
- Receiving service lacks the W3C propagator or is configured to extract only B3.
- Header is rewritten, concatenated with multiple values, or malformed.
- A library dispatches requests on a background thread without carrying current execution context.
- Context is overwritten with an empty context inside a framework adapter.

Inspect headers on both sides of a proxy. Do not check only the client request; confirm the header actually reaches the server and is extracted by the SDK.

## 5. B3 Propagation and Legacy Format Systems

Some service meshes or legacy instrumentations use B3 propagation. B3 has two main forms:

**B3 multi-header**

~~~http
X-B3-TraceId: 4bf92f3577b34da6a3ce929d0e0e4736
X-B3-SpanId: 00f067aa0ba902b7
X-B3-ParentSpanId: 00f067aa0ba902b7
X-B3-Sampled: 1
~~~

**B3 single-header**

~~~http
b3: 4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-1
~~~

B3 can represent 64-bit or 128-bit Trace IDs depending on configuration and implementation. Header names, ID lengths, and sampling representation must conform to the B3 specification and the library in use.

If Service A injects B3 while Service B extracts only W3C, B will not find the remote context. Conversely, Service A sending only W3C while Service B understands only B3 produces the same symptom. A proxy may forward W3C while stripping `X-B3-*` headers, or vice versa.

Do not enable multiple formats haphazardly. If a transition phase is needed, configure a composite propagator explicitly and test behavior when a request carries both W3C and B3 simultaneously. When both formats carry different Trace IDs or parent IDs, outcomes depend on propagator order and implementation. The end goal should be a single common standard, usually W3C Trace Context, once all services and gateways support it.

## 6. Standardizing Propagators Across Services

Propagators must be configured consistently across applications participating in the same trace. In OpenTelemetry SDKs, many languages support the `OTEL_PROPAGATORS` environment variable. A common value is `tracecontext,baggage`; B3 options depend on the SDK and installed propagator packages.

Example environment configuration:

~~~bash
OTEL_PROPAGATORS=tracecontext,baggage
~~~

Do not assume this variable is supported or shares the exact same propagator list in every SDK version. Check the SDK documentation for your language and version, as well as the instrumentation libraries loaded in the process. Some SDKs allow setting the global propagator in code; code configuration can override or replace default configuration.

### 6.1. Compatibility Matrix

| Service | Inject | Extract | Expected result |
| --- | --- | --- | --- |
| API Gateway | W3C | W3C | Preserves Trace ID from client and creates proper server/client spans |
| `checkout-api` | W3C | W3C | Calls `payment-api` with the same Trace ID |
| `payment-api` | W3C | W3C | Server span has `checkout-api`'s client span as parent |
| `legacy-service` | B3 during migration | W3C + B3 if SDK supports | Reads legacy context; requires testing precedence format |
| message consumer | W3C via message metadata | W3C from metadata | Consumer span links to producer context or uses span link |

In real deployments, record the SDK version, instrumentation library, inject format, extract formats, proxy behavior, and transport for each service. Do not rely on a single global environment variable record if one service uses framework- or agent-specific overrides.

### 6.2. Avoiding One-Way Mismatches

A propagator has two directions: inject and extract. A service might extract W3C yet inject B3; the next service extracting only W3C will break the trace. Inspect both directions for every service—not just configured values, but what the process actually loaded.

If using a composite propagator, verify the list and order. Do not let a library overwrite the global propagator after the application has already initialized other instrumentation. Initialization order of the SDK, auto-instrumentation agent, and framework middleware must be deterministic.

## 7. Propagating Context Over HTTP and gRPC

### 7.1. HTTP Client and Server

For HTTP, client instrumentation usually injects context into request headers and server instrumentation extracts from incoming headers. If using auto-instrumentation, confirm the framework adapter is enabled and requests flow through the instrumented library.

For custom HTTP clients or uninstrumented libraries, call inject before sending requests. On the server side, extract context before starting the handling span or let server instrumentation do so. Do not start a new server span in an empty context when a valid remote context exists.

Illustrative pseudocode using the OpenTelemetry propagation API:

~~~python
from opentelemetry import propagate

headers = {}
propagate.inject(headers)

# Send HTTP request using client library.
response = http_client.post(
    "https://payment.internal/charge",
    headers=headers,
    json=payload,
)
~~~

On the receiving side, HTTP instrumentation usually extracts automatically. If the application manages transport manually, extract context from the carrier and start the span under that context:

~~~python
from opentelemetry import propagate, trace

remote_context = propagate.extract(request.headers)

with tracer.start_as_current_span(
    "handle-payment",
    context=remote_context,
):
    handle_payment()
~~~

The example illustrates the Python API; exact header access and context passing depend on the framework. Do not call `extract` a second time if auto-instrumentation has already started a server span in the right context, as that can cause mis-nested spans or double instrumentation.

### 7.2. gRPC Metadata

gRPC propagates context via metadata. Client/server instrumentation must support injecting/extracting the corresponding metadata keys. When using custom interceptors, verify that:

- Client interceptors inject before dispatching the RPC.
- Server interceptors extract before starting the server span.
- Metadata is not stripped by proxies or service meshes.
- Keys follow gRPC metadata rules, typically lowercase.
- Context is preserved across callbacks and async completion handlers.

Do not assume HTTP header middleware automatically applies to all gRPC clients/servers. Check instrumentation specific to gRPC and your runtime version.

## 8. Propagating Context Through Queues and Async Work

Traces often break at message brokers because HTTP instrumentation does not automatically carry context through messages. Producers must inject context into message headers or metadata; consumers must extract it before processing messages.

~~~mermaid
sequenceDiagram
    participant P as Producer service
    participant K as Message broker
    participant C as Consumer service
    P->>P: Create producer span
    P->>P: Inject trace context into message headers
    P->>K: Publish message
    K->>C: Deliver message + headers
    C->>C: Extract context
    C->>C: Create consumer span
~~~

Conceptual metadata example:

~~~json
{
  "headers": {
    "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
    "tracestate": "vendor=value"
  },
  "payload": {
    "event": "payment-requested"
  }
}
~~~

Key principles:

- Inject context per message, not merely on the broker connection.
- Consumers must extract from the message currently being processed, not reuse context from a previous message.
- On retries, decide whether a retry continues the same trace or creates a new span/trace linked to the prior attempt.
- For batches containing messages from multiple traces, do not arbitrarily pick one message as parent for the entire batch; use span links to represent multiple source relationships if instrumentation supports it.
- With fan-out, each consumer can have its own span connected to the producer context or linked to the source span.
- Do not serialize entire execution contexts or internal objects into messages; propagate only standardized propagation fields.

For background jobs, schedulers, or workflow engines, persist trace context alongside job metadata if linking traces across time. Bound retention for context metadata and avoid putting sensitive baggage into messages.

## 9. Context Lost in Threads, Coroutines, and Callbacks

Even when HTTP headers are intact, a trace can still split if the application loses context inside a process before sending downstream requests.

Common scenarios:

- Spawning a new thread without propagating context.
- Using executors or thread pools without context propagation wrappers.
- Switching to coroutines/tasks where the framework lacks OpenTelemetry context integration.
- Invoking callbacks after the parent span has already ended.
- Scheduling background tasks in an empty context.
- Storing context in a shared global variable across requests, causing trace mixing.
- Manually creating a span without making it the current span before downstream calls.

Use your SDK or framework's context propagation mechanism instead of storing Trace IDs in global variables. For thread pools, inspect wrappers/interceptors that capture context on submit and restore context on execution. For async runtimes, use official integrations or framework context-aware APIs.

Do not keep a span open longer than the request lifecycle just to wait for a background job if it does not fit the business design. For deferred work, start a dedicated span and connect it to the source context via parent or span link as appropriate.

## 10. Proxies, Ingresses, and Service Meshes Can Strip Headers

Reverse proxies, ingress controllers, API gateways, and service meshes often enforce allowlists or header transformations. A config forwarding only specific headers can accidentally drop `traceparent`, `tracestate`, `baggage`, `b3`, or `X-B3-*`.

Check:

1. Headers on the request before leaving Service A.
2. Headers at the ingress/proxy upon arrival.
3. Headers after the proxy forwards to Service B.
4. Headers that Service B's middleware/SDK actually extracts.
5. Whether headers are stripped or rewritten by authentication, routing, or header normalization.

When using Envoy or an ingress, inspect header forwarding/allowlist configs and proxy tracing integration. If the proxy creates its own span, confirm it injects context downstream rather than starting an independent trace. Avoid having both proxy and application inject conflicting formats.

### 10.1. Protecting Trust Boundaries

Do not trust trace context sent by Internet clients as an authenticated identity. Trace context links observability data, not authorization. At public edges, you may need policies to start a fresh trace, limit baggage, or strip untrusted vendor-specific `tracestate`, depending on security requirements and cross-boundary trace correlation needs.

If context is intentionally reset at a trust boundary, a split trace is intended behavior. Document that policy and use span links or safe correlation IDs if investigative correlation is needed. Do not strip headers accidentally via proxy defaults.

## 11. Baggage and `tracestate` Do Not Replace `traceparent`

Three types of information are frequently confused:

| Header | Role | Determines Trace ID / parent? |
| --- | --- | --- |
| `traceparent` | Trace ID, parent span ID, and trace flags | Yes |
| `tracestate` | Vendor-specific state accompanying the trace | Does not determine Trace ID on its own |
| `baggage` | Key-value attributes propagated across services | No |

If `baggage` is lost, the trace remains continuous though missing business attributes. If `tracestate` is lost, vendor-specific sampling or tracing behavior may change, yet Trace ID and parent are still determined by `traceparent`. If `traceparent` is lost or fails to parse, trace linking breaks directly.

Baggage can be forwarded across many services and inadvertently leak sensitive data. Include only non-sensitive values, enforce size limits, and restrict allowed keys. Never put tokens, sessions, emails, or personal data in baggage.

## 12. Sampling Can Make Traces Look Split

Sampling should be analyzed after confirming context propagation. With head sampling, the SDK decides early whether to record/export spans. A parent-based sampler typically inherits the sampling decision from the remote parent when context is extracted successfully.

If Service B fails to extract parent context, it may start a root span and apply its root sampler. Possible outcomes include:

- Service A keeps the trace while Service B does not.
- Service A drops the trace while Service B keeps a new root trace.
- Services use different sampling policies, yielding uneven span counts.

Compare `trace_flags` in `traceparent`, SDK sampler configs, and span export metrics. If the Trace ID matches yet spans are missing, check sampling/export/storage. If the Trace ID changes starting at a service boundary, check extract/inject first.

Collector-side filtering or tail sampling can also drop spans/traces. With distributed tail sampling, ensure spans of the same trace reach the right sampler instance or use an architecture supporting state/affinity. Do not mistake a dropped trace for a trace split into two Trace IDs.

## 13. Boundary-by-Boundary Diagnostic Procedure

Perform this on a reproducible request using test data:

1. **Select a request**: record a non-sensitive business request ID, timestamp, and service path.
2. **Open the upstream trace in Jaeger**: note Trace ID, client Span ID, span kind, and timestamps.
3. **Check log correlation**: compare Trace ID/Span ID in structured logs of sender and receiver services.
4. **Inspect the outbound carrier**: confirm `traceparent` or B3 is injected before the request/message leaves the service.
5. **Inspect transport**: compare headers before and after ingress, proxy, service mesh, or broker.
6. **Inspect the inbound carrier**: confirm the receiving service sees the exact values without parse errors.
7. **Inspect the SDK**: confirm propagators are initialized, extract formats match, and the server span has a remote parent.
8. **Inspect async boundaries**: if the trace breaks within the same service, check threads, coroutines, executors, callbacks, and queues.
9. **Inspect sampling**: compare sampled flags, sampler policies, and dropped/export metrics.
10. **Inspect collector/storage**: confirm spans are received by the OTLP receiver, processed by the pipeline, and written by the exporter.
11. **Repeat after fixing**: run the same request path and confirm a single Trace ID flows across the expected services.

Do not log full headers or baggage in production. When observing propagation is needed, log only filtered trace context fields, protect outputs, and use test requests.

## 14. Example Testing W3C Over HTTP

You can craft a test request with a valid `traceparent` to test whether server instrumentation extracts context. Example using `curl`:

~~~bash
curl -v \
  -H 'traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01' \
  -H 'tracestate: vendor=value' \
  https://service-b.example.internal/test
~~~

This is a test in staging or a test endpoint. Server instrumentation should create a server span with the supplied Trace ID and corresponding remote parent. Do not reuse the same fake Trace ID for production traffic; test trace contexts should be identifiable and bounded.

When testing two services:

- Send a request to Service A.
- Confirm A creates a server span in the test trace.
- Confirm the outbound request from A carries `traceparent` with the same Trace ID and parent ID updated to the active Span ID.
- Confirm Service B extracts context and creates a server span with the same Trace ID.
- Open Jaeger and verify the client/server relationship.

Do not expect B's server span to have `Parent Span ID` equal to A's root Span ID if A created a client span. The parent of B's server span is normally the client span A injected; that is the expected relationship.

## 15. Root-Cause and Remediation Matrix

| Symptom | Possible cause | Action |
| --- | --- | --- |
| Downstream always starts a new Trace ID | Missing header or extract does not support format | Check inject/extract and propagators |
| Header present at client but lost after ingress | Proxy allowlist or rewrite | Allow forwarding required headers; check request direction |
| W3C upstream, B3 downstream | Incompatible propagators | Standardize on W3C or configure tested composite propagator |
| HTTP continuous but queue consumer splits | Context not serialized into message metadata | Inject on publish and extract on consume |
| Trace breaks inside the same service | Context lost across threads/coroutines/callbacks | Use SDK/framework context propagation integrations |
| Same Trace ID but missing spans | Sampling, exporter, queue, or storage | Check sampled flag, drop/export metrics, and storage |
| Server span has empty parent | Extract failed or span started in empty context | Check carrier and instrumentation ordering |
| Trace ID intact but baggage lost | Baggage propagator or filter policy | Check `baggage` separately; do not confuse with `traceparent` |
| Trace breaks at public boundary | Intentional context reset policy | Confirm security policy and use safe business correlation if needed |
| Two conflicting header sets present | Multiple propagators injecting or proxy rewrite | Pick one primary standard and remove conflicting values |

## 16. Prevention Checklist

- [ ] Services participating in traces agree on a propagation format, preferring W3C Trace Context when supported across the ecosystem.
- [ ] Both inject and extract are configured, not just one direction.
- [ ] SDK, instrumentation agent, and framework integration versions are compatible.
- [ ] HTTP/gRPC middleware forwards metadata properly.
- [ ] Ingress, gateways, and service meshes do not accidentally strip trace headers.
- [ ] Message producers inject context per message and consumers extract from the right message.
- [ ] Threads, coroutines, executors, and callbacks preserve execution context.
- [ ] B3 is retained only during a controlled transition period.
- [ ] No conflicting W3C/B3 headers exist on the same request.
- [ ] Sampling policies and trace flags are checked alongside propagation.
- [ ] Collector/exporter/storage metrics are used to separate drops from lost context.
- [ ] Baggage contains no credentials or sensitive data.
- [ ] Smoke tests confirm Trace ID and Parent Span ID flow across services.
- [ ] Context reset policies at trust boundaries are clearly documented.

## 17. Key Principles

Continuous traces depend on end-to-end context propagation, not merely all services sending spans to the same Jaeger backend. Check Trace ID first, then Parent Span ID, headers/metadata at each boundary, and propagator configs at both ends. If the Trace ID matches yet spans are missing, pivot investigation toward sampling, exporters, collectors, or storage.

W3C Trace Context provides a standard format for carrying Trace ID, parent span, and flags; B3 may be needed in legacy systems but should be transitioned in a controlled manner. For HTTP/gRPC, check middleware and proxies; for message brokers, inject/extract context on every message; for async tasks, preserve context across execution boundaries. Once these steps are verified, Jaeger v2 displays the trace relationships created by your applications, and operations teams can pinpoint exactly where context was lost.
