# Tracing Requests Across Multiple Replicas and Services

## Why Connect Distributed Traces?

In Kubernetes, a single request typically passes through multiple components before returning a response: an Ingress or Gateway, a Service, an API Pod, a business logic Pod, a database, a cache, or a message broker. Every time a request reaches a Service, scheduling and kube-proxy/dataplane routing may send the connection to a different Pod. Replicas can run on different nodes and be replaced throughout the system's lifecycle.

When users report a slow or failing request, per-Pod logs alone are rarely enough to reconstruct the full journey. A request might hit `orders-api` on Pod A, call `inventory-api` on Pod C, publish a message to a queue, and then be processed by `fulfillment-worker` on Pod B. If each service generates an independent tracking ID, operations teams cannot tell those events belong to the same transaction.

**Distributed tracing** connects related operations into a single trace. A trace consists of multiple spans; each span describes a unit of work over a time interval—such as receiving an HTTP request, calling another service, querying a database, or processing a message. Spans share the same Trace ID and carry parent-child relationships or links, letting operators see the path taken and time spent at every step.

Trace correlation does not require requests to always land on the same replica. What must persist end-to-end is passing trace context from one component to the next while each service creates a new span for its own work. The tracing backend stitches spans together by Trace ID to reconstruct the journey.

## Trace, Span, and Context

Three foundational concepts:

- **Trace:** the complete journey of a request or logical workflow across multiple services and processes. A trace has a unique Trace ID spanning that journey.
- **Span:** a unit of work with a start time, end time, name, attributes, status, and relationships to other spans. Each span has its own Span ID.
- **Trace context:** information propagated across process boundaries so the next service can continue the active trace. Context typically includes Trace ID, parent Span ID, and sampling flags, optionally alongside state/baggage.

A span typically contains:

| Field | Meaning |
|---|---|
| Trace ID | Trace identifier used to group spans from the same journey |
| Span ID | Identifier of the current span |
| Parent Span ID | The parent span that triggered this work; root spans have no parent |
| Name | Operation name, e.g., `GET /orders/{orderId}` or `SELECT orders` |
| Start/End time | Start and completion timestamps of the span |
| Attributes | Properties such as HTTP method, route, status code, service, or database operation |
| Events | Timestamped occurrences inside the span, e.g., exceptions or processing milestones |
| Status | Span outcome, typically unset, ok, or error per tracing API |
| Links | References to other span contexts, useful for fan-in or asynchronous processing |

For example, an order creation request might produce these spans:

| Span | Service/instance | Parent | Illustrative duration |
|---|---|---|---:|
| `POST /orders` | `orders-api` / Pod A | Root | 420 ms |
| `validate order` | `orders-api` / Pod A | `POST /orders` | 12 ms |
| `GET /inventory/{sku}` | `inventory-api` / Pod C | `POST /orders` | 85 ms |
| `INSERT order` | Database client inside `orders-api` | `POST /orders` | 24 ms |
| `publish order.created` | `orders-api` / Pod A | `POST /orders` | 8 ms |
| `consume order.created` | `fulfillment-worker` / Pod B | Linked or parent per messaging model | 190 ms |

These figures illustrate relationships between operations, not a simple arithmetic sum. Child spans can execute concurrently, spans can include network wait time, and message processing may occur after the HTTP request has finished.

## What Enables Traces to Span Multiple Replicas?

A Kubernetes Service distributes connections across eligible endpoints; it does not automatically stitch trace relationships between requests. One request reaching Pod A may forward to Pod C, while the next request to the same service is handled by Pod D. As long as each HTTP/gRPC call carries trace context, Pod C and Pod D create spans belonging to the right trace.

The tracing backend does not require replicas to share trace memory. Each process emits its spans through an SDK/exporter to a collector or backend. Spans sharing a Trace ID are assembled at the backend even when emitted from different Pods and nodes.

For this to work reliably:

1. Every service is instrumented to create spans for inbound and outbound operations.
2. Context is injected into requests/messages before leaving the process.
3. Receiving services extract context from headers or metadata and create child spans.
4. Replicas use compatible propagator configurations.
5. Spans from all Pods export to the same tracing system or queryable unified backends.
6. Resource attributes distinguish service, namespace, environment, and instance.

If a service fails to propagate context, the trace splits into disconnected traces. If a service propagates context but a proxy strips the headers, the chain breaks at the proxy boundary. If spans are sent to separate backends or dropped, the trace will show gaps even while the application keeps running.

## W3C Trace Context: Common Propagation Format

W3C Trace Context defines HTTP context propagation using primary headers:

- `traceparent`: contains version, Trace ID, Parent ID, and trace flags.
- `tracestate`: carries vendor-specific tracing state when interoperating across systems.

A version `00` `traceparent` value looks like:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Parts are hyphen-delimited:

| Part | Example | Meaning |
|---|---|---|
| Version | `00` | Trace Context format version |
| Trace ID | `4bf92f3577b34da6a3ce929d0e0e4736` | 16 bytes represented as 32 hex characters |
| Parent ID | `00f067aa0ba902b7` | 8 bytes represented as 16 hex characters; Span ID of the caller operation |
| Trace flags | `01` | Bit flags; the sampled flag is encoded in this byte |

This example header indicates the request continues an existing trace. The receiving service must not reuse Parent ID as its own Span ID; it generates a new Span ID and sets its Parent ID to the incoming remote span.

`tracestate` is optional and lets tracing vendors pass extra metadata. Applications should not modify it manually unless following propagator rules. `baggage` is a separate header for propagating approved key/value business context pairs; it does not replace `traceparent`.

## Injecting and Extracting Trace Context

Two core propagation operations:

- **Inject:** writes active context into a carrier, such as HTTP headers or message headers, before sending.
- **Extract:** reads context from a carrier upon receiving a request/message and places it into the execution context so subsequent spans inherit the relationship.

Illustrative pseudocode:

```text
# Service A is processing an active span
outgoing_headers = {}
propagator.inject(current_context, outgoing_headers)
http_client.send(url, headers=outgoing_headers)

# Service B receives the request
remote_context = propagator.extract(incoming_headers)
with tracer.start_span("handle request", parent=remote_context):
    handle_business_logic()
```

In real applications, OpenTelemetry instrumentation for HTTP clients/servers or gRPC handles most inject/extract steps automatically when the SDK, propagators, and instrumentation are configured properly. If writing custom middleware, use the library's context API rather than hand-crafting Trace ID strings or setting Parent IDs manually.

Do not generate a fresh Trace ID in every service when valid incoming context already exists. Nor should Trace ID be treated as an authentication credential, session token, or proof of caller trust. Trace context is observability metadata; it may come from external clients and must be treated as untrusted input.

## Connecting Traces Across HTTP and gRPC

### HTTP Between Services

Over HTTP, client instrumentation creates a client span, injects context into headers, and sends the request. Server instrumentation extracts headers and starts a server span parented to the remote span. Internal server operations can spawn child spans.

Example request chain:

```text
Browser / API client
  -> Ingress / Gateway
  -> orders-api Pod A
  -> inventory-api Pod C
  -> pricing-api Pod D
```

The Gateway may generate its own span for receiving and forwarding requests. If the Gateway or service mesh already instruments tracing, align propagation configuration to avoid creating two unrelated root chains or duplicate spans for the same hop. Verify proxies preserve `traceparent`/`tracestate` when forwarding requests.

Do not name spans after full URLs containing order IDs or user IDs. Use route templates like `GET /orders/{orderId}` to prevent high cardinality and data leakage. Specific IDs can be added as attributes only when truly necessary, privacy-reviewed, and covered by proper retention policies.

### gRPC

gRPC carries metadata alongside RPCs. OpenTelemetry instrumentation maps trace context into metadata so clients and servers continue the same trace. With custom interceptors, ensure proper metadata injection/extraction and propagate context across goroutines, callbacks, or async tasks.

A common mistake is spawning a new goroutine without passing execution context. Spans inside that goroutine become orphaned roots or lose parent-child links. Pass context explicitly through framework APIs and do not hold request context longer than the task's lifetime.

## Connecting Traces Across Queues and Asynchronous Processing

Not all work happens inside a synchronous HTTP call chain. An API might publish a message and return immediately; a worker consumes the message seconds or minutes later. Trace context must travel with the message to link producer and consumer.

Basic pattern:

1. Producer starts a span for the publish operation.
2. Producer injects trace context into message headers/attributes in a supported format.
3. Broker stores the message along with its metadata.
4. Consumer extracts context upon receiving the message.
5. Consumer starts a span for processing the message.
6. Consumer records the result, acknowledges, or retries; these actions appear as appropriate spans/events/attributes.

```mermaid
sequenceDiagram
    participant API as orders-api Pod A
    participant Q as Message broker
    participant W as fulfillment-worker Pod B
    API->>API: Start publish span
    API->>Q: Publish message + trace context
    Q-->>W: Deliver message + headers
    W->>W: Extract context, start process span
    W->>W: Process order and persist result
    W-->>Q: Acknowledge message
```

For message headers, use OpenTelemetry or messaging instrumentation inject/extract mechanisms. Do not store only a plain-text Trace ID while discarding Parent ID and flags; missing full context prevents reconstructing accurate span relationships.

### Retries and Redelivery

Messages can be redelivered after consumer crashes, timeouts, or missed acknowledgments. Each processing attempt should be observable as a separate try. You can start a span per delivery attempt with attributes for retry count, message operation, and outcome. Do not keep one span open for hours while a message sits in a queue; producer and consumer spans are separate and linked via context or span links.

If a consumer receives the same message repeatedly, the trace may contain multiple attempts. Use message IDs or protected business keys to correlate them, without placing sensitive data in attributes. Tracing does not replace consumer idempotency and does not guarantee exactly-once processing.

### Fan-Out and Fan-In

A request can invoke multiple services in parallel (fan-out). Child spans share the same parent and Trace ID, exposing the slowest branch. When multiple messages or upstream contexts merge into a batch (fan-in), a single span cannot have multiple parents in a strict tree. You can start a span with a primary parent and attach **span links** to the other contexts, depending on work semantics.

For batch consumers, span links represent how one aggregated execution relates to multiple originating messages. Do not arbitrarily pick one message as the sole parent if doing so misrepresents the relationship; use links per your instrumentation's tracing model.

## Propagating Context Across Replicas and Service Meshes

A Kubernetes Service can have many endpoints. Each new request may land on a different replica; trace context travels with the request regardless of Pod name.

Components to verify:

- **Ingress/Gateway:** accepts and forwards `traceparent`, `tracestate`, or matching metadata?
- **Service mesh sidecar/ambient proxy:** creates spans and propagates context without duplicating application instrumentation?
- **Service clients:** HTTP/gRPC clients have instrumentation or propagation middleware?
- **Replicas:** all images/versions share the same propagator and exporter configuration?
- **Collector:** receives spans from all namespaces/nodes and exports to the same backend?
- **Backend:** queries full traces by Trace ID and permits access across involved tenants/namespaces?

When scaling a service from two to twenty replicas, replicas do not need a shared trace store. Each replica emits its own spans to the telemetry pipeline. The backend merges them by Trace ID and timestamps/parent relationships. What matters is avoiding dropped context and excessive span drops from overloaded queues, exporters, or collectors.

### Naming Services and Instances Properly

Resource attributes distinguish logical services from running replicas:

| Attribute | Example | Purpose |
|---|---|---|
| `service.name` | `orders-api` | Stable logical name of the service |
| `service.namespace` | `commerce` | Service group or domain |
| `service.instance.id` | Pod UID | Distinguishes a specific instance |
| `deployment.environment.name` | `production` | Distinguishes environments |
| `k8s.namespace.name` | `production` | Kubernetes namespace |
| `k8s.pod.name` | `orders-api-7c9d...` | Pod emitting telemetry |
| `k8s.node.name` | `worker-zone-a-03` | Node running the workload |

`service.name` should remain stable across replicas and rollouts; never set it to the Pod name, or every Pod appears as a separate service. Pod UID or a unique instance identifier belongs in `service.instance.id`.

## Configuring OpenTelemetry in Kubernetes Workloads

OpenTelemetry comprises the in-app API/SDK and telemetry ingestion/forwarding components. The SDK generates spans, manages context, and exports data. The Collector receives, processes through pipelines, and forwards to the tracing backend. Using a Collector decouples backend endpoints, batching, retries, filtering, and security from individual applications.

Example environment variable configuration for an application:

```yaml
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
  - name: OTEL_SERVICE_NAME
    value: orders-api
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://otel-collector.observability.svc.cluster.local:4318
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: http/protobuf
  - name: OTEL_PROPAGATORS
    value: tracecontext,baggage
  - name: OTEL_TRACES_SAMPLER
    value: parentbased_traceidratio
  - name: OTEL_TRACES_SAMPLER_ARG
    value: "0.10"
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: service.namespace=commerce,deployment.environment.name=production,k8s.namespace.name=$(POD_NAMESPACE),k8s.pod.name=$(POD_NAME),service.instance.id=$(POD_UID)
```

This is an illustrative `env` block to place into a container spec. The application still requires an OpenTelemetry SDK and language/framework instrumentation; setting environment variables alone does not produce spans if the application lacks instrumentation or a compatible agent.

Port `4318` in the example is OTLP over HTTP. If using OTLP/gRPC, port `4317` and matching protocol settings are typically used. Endpoint, TLS, and authentication must match the actual Collector Service. Never send production telemetry over unencrypted HTTP across untrusted networks.

## OpenTelemetry Collector in the Cluster

The Collector can be deployed in two patterns:

- **Agent:** runs as a DaemonSet on each node, or as a sidecar/gateway depending on architecture. Applications send telemetry to the local Collector; the agent handles batching and forwarding.
- **Gateway:** runs as a centralized Deployment/Service. Multiple agents or applications send telemetry to the gateway for processing, filtering, and export to backends.

Some setups combine agents and gateways. Agents reduce per-node endpoint configuration; gateways centralize authentication, tail sampling, routing, and exporting. Plan capacity, high availability, and buffering so the Collector does not become a point of telemetry loss.

Example minimal OTLP pipeline:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp:
    endpoint: tracing-backend.observability.svc.cluster.local:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
```

This is a minimal configuration illustrating the pipeline flow. `tls.insecure: true` is only appropriate for testing or strictly controlled internal networks; production requires server-verified TLS and may need authentication extensions/headers depending on the backend. Verify your OpenTelemetry Collector version and distribution because available exporters/processors change across releases.

Collectors need resource requests/limits, proper readiness/liveness probes, HPA or capacity planning when running as a gateway, and dashboards tracking accepted/refused spans, export failures, queue sizes, memory limiter hits, and retries. If the Collector drops spans under load, traces will miss spans even though applications emitted them.

## Sampling: Balancing Cost and Investigability

Recording every span for every request can generate massive telemetry volume. Sampling selects a subset of traces to keep. Two common approaches:

- **Head-based sampling:** decides at the start of the trace, typically using a ratio or attributes present when the request begins. Downstream services inherit the sampling decision via trace flags when using a parent-based sampler.
- **Tail-based sampling:** decides after the Collector observes most or all spans of a trace, allowing errors or slow traces to be retained while dropping routine traces. This requires memory, wait windows, and consistent routing by Trace ID.

For example, `parentbased_traceidratio` at `0.10` samples roughly 10% of root traces based on Trace ID; child spans honor the parent's decision. Configure this consistently across services. If one service samples independently, traces end up partial.

Tail sampling shines when you want to keep error or high-latency traces without storing all traffic. However, every span of a trace must reach the same tail-sampling decision point within the configured window. When scaling Collector gateways across multiple replicas, configure Trace-ID-based routing or load balancing so all spans of a trace hit the same collector; otherwise, different collectors make conflicting decisions and fragment traces.

Sampling must not hide errors. Monitor actual sampling rates, dropped span counts, and trace coverage. Critical transactions may need dedicated policies, though avoid sampling rules based on sensitive data or high-cardinality attributes.

## Combining Traces with Logs and Metrics

Traces explain which operations a request went through and how long each step took. Logs provide detailed point-in-time messages. Metrics show aggregate trends over time and detect anomalies.

To pivot from traces to logs:

- Write `trace_id` and `span_id` into structured logs whenever an active context exists.
- Use consistent ID formatting across all services and collectors.
- Include service name, environment, Pod/instance, and timestamp.
- Never log tokens, authorization headers, passwords, raw payloads, or unnecessary PII.
- In the backend, configure links from spans to logs using trace/span IDs.

To pivot from metrics to traces:

- Track request rate, error rate, latency histograms, and saturation by service/route.
- Use exemplars if your metrics stack/backend supports linking metric samples to Trace IDs.
- Jump from metrics to a representative trace for an anomalous time range or latency bucket.
- Never use Trace ID or Span ID as metric labels, as unbounded values explode cardinality and costs.

A good convention for span and metric naming is using route templates or stable operation names—such as `GET /orders/{orderId}` instead of `GET /orders/948203`—so every order does not generate a distinct operation or time series.

## Propagating Trace Context Across Trust Boundaries

Trace context is input that can originate from external clients or third-party systems. Never use it for identity, authorization, or authentication. Baggage can propagate across many services, so placing emails, access tokens, customer secrets, or sensitive details in baggage spreads them across logs and telemetry backends.

Safeguards:

- Only propagate allowlisted baggage keys with a clear observability purpose.
- Never put credentials, session tokens, API keys, or sensitive request payloads into baggage or span attributes.
- Cap header sizes and baggage item counts.
- At public Internet ingress, consider stripping or normalizing untrusted baggage; you can still start a fresh internal root span and attach external context as a link if needed.
- Protect OTLP endpoints with network policies, TLS, and appropriate authentication.
- Restrict trace backend access by tenant/namespace and data policy.
- Align retention and sampling with privacy, compliance, and cost requirements.

Never trust `tracestate` or baggage for routing decisions, tenant authorization, or business entitlements. Those decisions belong strictly to dedicated authentication and authorization systems.

## Diagnosing Broken Traces or Missing Spans

When the backend shows only part of a trace, investigate at boundaries where context can be lost:

| Symptom | Possible cause | What to check |
|---|---|---|
| Every service has a different Trace ID | Missing inject/extract, mismatched propagators, or stripped headers | Inspect `traceparent` on inbound/outbound requests and instrumentation |
| Trace stops at Ingress/Gateway | Proxy drops headers or starts a new trace improperly | Check propagation config and gateway spans |
| Only some replicas appear | Some images lack the SDK/agent or have different exporter config | Compare versions, env vars, resource attributes, and logs by Pod UID |
| Spans exist without a parent | Context not attached to execution context or async task | Check threads/goroutines/callbacks and context propagation |
| Queue trace disconnects producer and consumer | Message headers missing context or consumer fails to extract | Check inject/extract on broker headers and messaging instrumentation |
| Trace randomly misses spans | Inconsistent sampling, Collector drops, or full exporter queues | Check sampled flags, Collector metrics, retries, and drop counters |
| Trace has spans with nonsensical timing | Node clock skew or bad timestamps | Check NTP/chrony and host clocks |
| Duplicate spans for the same request | Overlapping instrumentation across app, agent, and service mesh | Check auto-instrumentation, middleware, and proxy config |
| Trace missing from backend | Exporter endpoint/auth/TLS error or written to wrong tenant | Check exporter logs, Collector pipelines, and backend tenant |

### Hop-by-Hop Verification Procedure

1. Send a test request with a known Trace ID or `traceparent`.
2. Confirm ingress/gateway receives the header and starts or continues the trace properly.
3. Confirm the receiving Pod emits a server span with the expected Trace ID.
4. Confirm outbound requests carry an updated `traceparent` whose Parent ID matches the client span.
5. Confirm the downstream service extracts context and starts a child server span.
6. If a queue is involved, inspect message metadata and the consumer span.
7. Verify the Collector receives spans without refusing/dropping them and exports cleanly.
8. Search the backend by Trace ID; cross-check service name, instance ID, timestamps, and sampling.

Do not inspect logs from only one Pod. A trace may cross multiple namespaces, nodes, or service accounts. Filter spans and logs by Trace ID and use Pod UID/instance attributes to identify exact replicas.

## Example: Testing Propagation Across Two Replicas

Suppose `orders-api` runs three replicas and calls `inventory-api` running two replicas. One request hits `orders-api` Pod A and calls `inventory-api` Pod C. The next request is routed by the Service to Pod B and calls `inventory-api` Pod D. The two independent requests get distinct Trace IDs, while within each request all spans share that request's Trace ID.

Test scenario:

1. Send a request with a valid `traceparent` to the Gateway.
2. Confirm Gateway and `orders-api` spans share the same Trace ID.
3. Confirm the `orders-api` client span's parent links back to its server span.
4. Confirm the `inventory-api` server span shares the Trace ID and has the calling client span as its parent.
5. Repeat multiple times so requests hit different replicas.
6. Confirm `service.name` stays consistent while `service.instance.id` and `k8s.pod.name` distinguish Pods.
7. Trigger a controlled error in `inventory-api` and confirm span status/error events pinpoint the failing hop.

The tracing backend might display a waterfall like:

```text
Trace 4bf92f...e4736
orders-api Pod A     [---------- POST /orders ----------]
  validate           [--]
  inventory-api C       [----- GET /inventory/{sku} -----]
  database query                [--]
  publish event                    [-]
fulfillment-worker B                     [------ process message ------]
```

In this example, the worker may process the message after the HTTP request finishes. Consequently, the trace UI may show a wide time span or an asynchronous branch; that does not mean the HTTP connection stayed open the entire time.

## Why Traces Become Hard to Read

- **Unstable span names:** using URLs with IDs, full SQL statements, or dynamic message names impedes grouping and raises cardinality.
- **Missing resource attributes:** inability to tell which service, environment, namespace, or replica emitted a span.
- **Duplicate instrumentation:** auto-instrumentation and manual middleware both emitting spans for one operation.
- **Lost context in background tasks:** offloading tasks to thread pools or goroutines without passing context.
- **Overly long traces:** keeping one span open across hours of queue wait time degrades readability; split producer/consumer spans and link via context/links.
- **Inconsistent sampling:** one service keeps spans while another drops child spans.
- **Clock skew:** unsynchronized node clocks scramble waterfall ordering or durations.
- **Overloaded Collectors:** full queues, memory limiter drops, export retries, or network failures causing missing spans.
- **Oversized baggage:** bloated headers get rejected by proxies or leak unnecessary data across services.

## Distributed Tracing Implementation Checklist

| Item | Criteria to meet |
|---|---|
| Instrumentation | Inbound/outbound HTTP, gRPC, and messaging emit proper spans |
| Propagation | W3C Trace Context or unified standard is injected/extracted across services |
| Async context | Threads, goroutines, callbacks, and queue consumers preserve context or span links |
| Naming | Stable `service.name`; low-cardinality span names |
| Resource attributes | Environment, namespace, Pod, and instance identity present |
| Export | SDK exports OTLP to Collector; exporter errors are monitored |
| Collector | Memory limits, batching, retries/queues, HA, and capacity configured |
| Sampling | Parent-based or tail sampling designed consistently |
| Logs | Structured logs include `trace_id`/`span_id` without leaking secrets |
| Metrics | Exemplars linked where supported; Trace ID never used as metric label |
| Security | TLS/auth, network restrictions, baggage allowlist, and backend RBAC |
| Validation | Tested across multiple replicas, services, retries, and queues |

## Workflow for Onboarding Tracing to a New Service

1. Choose a stable `service.name` and required resource attributes.
2. Install the OpenTelemetry SDK/agent and framework instrumentation.
3. Configure shared propagators, preferring W3C Trace Context when supported across services.
4. Enable server/client spans for HTTP or gRPC and verify headers/metadata.
5. For queues, inject context into messages and extract in consumers; choose parent/links appropriately for batches/fan-in.
6. Configure the OTLP exporter targeting the cluster Collector.
7. Verify TLS, authentication, network policies, memory limits, and Collector batch/export queues.
8. Pick an initial sampling rate and tune based on traffic and investigative needs.
9. Add `trace_id`/`span_id` to structured logs and exemplars if metrics support them.
10. Test a trace across multiple replicas and dependencies before enabling for all traffic.
11. Monitor accepted spans, export failures, drops, sampling rates, and storage costs.

## Common Misconceptions

- **Service routing automatically stitches traces:** Kubernetes Services only route connections; applications/proxies must propagate trace context.
- **Replicas need shared trace memory:** each replica exports its own spans; the backend stitches them by Trace ID.
- **Passing only Trace ID is enough:** full context is needed to maintain parent relationships, flags, and propagation state.
- **Trace ID is an authentication credential:** trace context never proves caller identity or permissions.
- **A complete trace means every log was saved:** tracing, logging, and metrics are distinct signals; sampling and retention can still leave gaps.
- **Job queues must keep spans open until processed:** separate producer and consumer spans and use context/links for asynchronous relationships.
- **Storing Trace ID as a metric label is convenient:** cardinality explodes rapidly and can overwhelm the metrics system.
- **Collectors never drop traces:** Collectors have bounded queues, memory limits, and exporters; overload or network issues can drop telemetry.

## Self-Check Questions

- How does a trace differ from a span? Why does one trace contain spans from multiple Pods?
- What are Trace ID, Span ID, and Parent Span ID used for?
- What components does `traceparent` contain?
- When during an HTTP request do context injection and extraction occur?
- Why can a request continue the same trace even when a Service routes it to a different replica?
- How should trace context be passed across a message queue?
- During message fan-in, how do span links represent relationships?
- How does head-based sampling differ from tail-based sampling?
- Why should `service.name` be stable while `service.instance.id` distinguishes individual Pods?
- How do you link traces with structured logs without inflating metric cardinality?
- When a trace breaks at a Gateway, which headers or instrumentation should you check?
- Why must credentials or PII never be placed in baggage?

Correlating request traces across multiple replicas and services relies on preserving trace context across every processing boundary. W3C Trace Context provides a standard propagation format; the OpenTelemetry SDK creates spans and injects/extracts context; the Collector ingests and ships telemetry to the backend. When properly configured across HTTP, gRPC, queues, retries, and fan-out, operations teams can trace a journey across Pods regardless of which replica served each hop, while linking traces with logs and metrics to pinpoint the exact failing or slow segment.
