# Resources, Instrumentation Scope, and Span Origin

In Jaeger v2, trace data quality depends on how applications create spans and attach identifying metadata to them. Jaeger ingests, processes, stores, and provides querying over traces; it does not automatically infer every service, application version, or library that created each operation. That information comes from the OpenTelemetry SDK, instrumentation, and telemetry processing components along the path.

This lesson distinguishes three layers that frequently appear together in a trace:

- **Resource** describes the entity emitting telemetry, such as a service instance, process, container, or pod.
- **Instrumentation scope** describes the software unit creating telemetry, usually an instrumentation library, package, or module.
- **Span** records a specific operation that occurred in the application or library.

Understanding these three layers helps keep service naming consistent, distinguish replicas, locate the exact source generating spans, and troubleshoot missing or fragmented traces.

## 1. Where Resource, Scope, and Span Fit in the Jaeger v2 Flow

A request may cross multiple services. Each service or library creates spans using the OpenTelemetry Tracing API. The SDK attaches Resource and instrumentation scope to spans, applies sampling, runs span processors, and sends data over OTLP. Jaeger v2 receives data at its OTLP receiver and passes traces through a configured pipeline for processing, storage, and querying.

~~~mermaid
flowchart LR
    A["Request, message, or job"] --> B["Application and instrumentation"]
    B --> C["Tracer and OpenTelemetry SDK"]
    C --> D["Resource + InstrumentationScope + Span"]
    D --> E["Sampling, SpanProcessor, OTLP Exporter"]
    E --> F["Jaeger v2 OTLP Receiver"]
    F --> G["Trace pipeline processors"]
    G --> H["Jaeger storage exporter"]
    H --> I["Storage backend"]
    I --> J["Query API and Jaeger UI"]
~~~

Jaeger v2 is built on the OpenTelemetry Collector platform and can act as collector, query, ingester, or all-in-one depending on deployment configuration. In the trace ingestion pipeline, receivers accept data, processors can batch or enrich data, and exporters forward spans to storage. A separate OpenTelemetry Collector can be placed in front of Jaeger to collect or process telemetry before forwarding. [Jaeger v2 Architecture documentation](https://www.jaegertracing.io/docs/2.2/architecture/).

Distinguish two actions:

1. **Span creation** happens in the application or instrumentation library. The span describes the observed operation.
2. **Span ingestion and storage** happen in Jaeger or the Collector. The backend cannot reconstruct a span that was never emitted by instrumentation or was dropped before export.

A trace is a collection of spans sharing a TraceId with causal relationships expressed via ParentSpanId or links. A trace is not a single record sent in one OTLP request; spans of the same trace can arrive across different batches, resources, and instrumentation scopes. [OpenTelemetry trace data model](https://opentelemetry.io/docs/specs/otel/trace/data-model/).

## 2. Resource: The Entity Emitting Telemetry

A Resource is a set of attributes identifying the entity for which telemetry is generated. In tracing, a Resource typically represents a service instance, process, container, pod, host, or cloud environment. Many spans can share one Resource because they are emitted from the same running application entity.

For example, a deployment has three replicas of the **checkout-api** service. All three replicas belong to the same service, yet each replica is a distinct instance:

| Attribute | Example | Meaning |
|---|---|---|
| **service.name** | **checkout-api** | Logical name of the service |
| **service.namespace** | **commerce** | Logical group containing the service |
| **service.version** | **2026.12.0** | Running service version |
| **service.instance.id** | **pod-uid-7f3a...** | Identifier of a specific instance |
| **deployment.environment.name** | **production** | Deployment environment |
| **k8s.cluster.name** | **prod-ap-southeast-1** | Kubernetes cluster |
| **k8s.namespace.name** | **commerce-prod** | Kubernetes namespace |
| **k8s.pod.name** | **checkout-api-7f3a** | Pod running the application |
| **telemetry.sdk.language** | **java** | OpenTelemetry SDK language |
| **telemetry.sdk.version** | **1.x** | SDK version |

### 2.1. Attributes Identifying the Service

**service.name** is the most important attribute for identifying the service emitting telemetry. This value must remain stable across replicas of the same service. For example, all pods of **checkout-api** should use **service.name=checkout-api**, rather than naming them per pod such as **checkout-api-7f3a** or **checkout-api-7f3b**.

If no service name is configured, the SDK may use a fallback such as **unknown_service** or **unknown_service:<process>**. Those values make data hard to group and obscure service lookup in Jaeger. Set a clear name via SDK configuration or the **OTEL_SERVICE_NAME** environment variable.

**service.namespace** groups logically related services, such as **commerce**, **identity**, or **platform**. It is not synonymous with **k8s.namespace.name**. One is the system's logical namespace; the other is the deployment namespace in Kubernetes. The two values may match, though they do not have to.

**service.version** helps compare latency or errors across release versions. **service.instance.id** distinguishes instances of the same service. According to semantic conventions, **service.name** stays identical across horizontal replicas; **service.instance.id** must uniquely identify each instance within the same **service.namespace** and **service.name** pair. [Service semantic conventions](https://opentelemetry.io/docs/specs/semconv/resource/service/).

### 2.2. Choosing the Right Attribute for the Right Scope

Resource holds information that is relatively stable over the lifecycle of the running application entity. Data that changes per request or operation should go into span attributes or span events.

For example:

- **service.name=checkout-api** is a Resource attribute.
- **service.instance.id** and **k8s.pod.name** are Resource attributes.
- **http.request.method**, **http.route**, and **db.system.name** describe operations and typically belong on spans.
- **order.id**, **user.id**, or request IDs, if truly needed for investigation, must be weighed carefully for cardinality and privacy; do not place them in a Resource shared by all spans.

Do not put tokens, passwords, session secrets, or sensitive personal data into Resource or span attributes. Very high-cardinality attributes can also increase storage, indexing, and query costs.

## 3. Instrumentation Scope: The Software Unit Creating Telemetry

Instrumentation scope is the logical unit of software to which telemetry is associated. Scope usually represents an instrumentation library, framework, package, class, or module. A scope is typically identified by a tuple of values:

- **name**: name of the software unit, clear enough to distinguish the telemetry source.
- **version**: version of the library or software unit, if available.
- **schema_url**: URL describing the telemetry schema the scope follows, if applicable.
- **attributes**: additional scope attributes, if needed.

In OpenTelemetry, an application obtains a Tracer from a TracerProvider using a scope name. Spans created from that Tracer carry the same instrumentation scope. For instrumentation libraries, the library's own name and version are usually appropriate. For instrumentation written in application code, a package or business module name such as **com.acme.checkout** works well. [Instrumentation scope concept](https://opentelemetry.io/docs/concepts/instrumentation-scope/).

### 3.1. How Does Scope Differ from Resource?

One service can emit spans from multiple scopes. For example, **checkout-api** might generate:

- HTTP server spans from web framework instrumentation.
- Database query spans from JDBC or driver instrumentation.
- Business spans from a tracer created by the development team.

These spans can share the **checkout-api** Resource while having different scopes because they come from different libraries or modules.

| Data Layer | Question Answered | Example |
|---|---|---|
| Resource | Which running entity emitted the telemetry? | **checkout-api**, instance **pod-7f3a** |
| Instrumentation scope | Which software unit created the telemetry? | **io.opentelemetry.jdbc**, **com.acme.checkout** |
| Span | Which operation was observed? | **SELECT orders**, **POST /checkout** |

Do not use the instrumentation scope name as a substitute for **service.name**. An HTTP library can be used by many services; scope identifies that library, whereas Resource identifies the service running it.

### 3.2. When Should You Pay Attention to Scope?

Scope is helpful when investigating differences between instrumentation sources. For instance, the same service has HTTP spans and database spans; if latency spikes only in spans produced by database instrumentation, identifying the scope narrows down the relevant library or version.

When creating your own tracers, choose meaningful, stable names. Avoid dynamically generating scope names per request, user, or pod. When possible, provide a version as well to compare changes across instrumentation upgrades.

## 4. Span Origin and Span Structure

A span represents an operation in an application or library. Instrumentation invokes the Tracing API when the operation starts, updates the span during execution, and ends the span when the operation finishes. A span records that the operation occurred; it does not control application execution logic.

Common span origins include:

- **Inbound server instrumentation**: records incoming requests to an HTTP or RPC server.
- **Outbound client instrumentation**: records requests the application sends to external services or systems.
- **Database instrumentation**: records queries or operations against a database.
- **Messaging instrumentation**: records publishing, receiving, or processing messages.
- **Frameworks and libraries**: automatically create spans when corresponding instrumentation is enabled.
- **Manual instrumentation**: developers create spans for business steps that automatic instrumentation cannot describe clearly enough.

A span typically contains the following fields:

| Field | Role |
|---|---|
| **TraceId** | Identifier of the trace the span belongs to |
| **SpanId** | Unique identifier of the span within the trace |
| **ParentSpanId** | Parent span, if any |
| **Name** | Operation name, e.g., **POST /checkout** |
| **Kind** | Span's role in communication |
| **StartTimestamp**, **EndTimestamp** | Start and end timestamps |
| **Attributes** | Attributes describing the operation |
| **Events** | Timestamped events occurring during the operation |
| **Links** | Relationships to other spans outside the parent-child model |
| **Status** | Result status, such as **Error** |

### 4.1. SpanKind Describes the Operation's Role

Main SpanKind values:

- **SERVER**: handles an incoming external request, e.g., an API receiving **POST /checkout**.
- **CLIENT**: sends a request to another system, e.g., **checkout-api** calling **payment-api**.
- **PRODUCER**: creates or sends a message for asynchronous processing.
- **CONSUMER**: receives or processes a message.
- **INTERNAL**: internal operation not directly representing an incoming or outgoing request across an external boundary.

Do not use one span to represent two roles simultaneously. For example, when **checkout-api** receives a request and then calls **payment-api**, a SERVER span describes the incoming request to **checkout-api**; a separate CLIENT span describes the outgoing call to **payment-api**.

### 4.2. Parent-Child Relationships and Context Propagation

Spans in the same trace share a TraceId. A child span stores ParentSpanId pointing to its parent span's SpanId. When a request crosses a service boundary, context propagation passes the current TraceId and SpanId over the protocol, typically via W3C Trace Context using the **traceparent** header. The downstream service reads this context to create child or appropriately related spans.

If each service creates a new root span without propagating context, Jaeger may display separate isolated traces instead of a single end-to-end distributed trace. For asynchronous processing or fan-out, links can represent causal relationships that do not fit a single-parent model.

Span names should express the type of operation rather than per-request variable identifiers. For example, **GET /orders/{orderId}** is much easier to group and analyze than **GET /orders/982173**, while the order ID if needed can be a controlled span attribute.

## 5. How Are Resource and Scope Packaged in OTLP?

In the OTLP trace model, data is organized in the logical hierarchy **ResourceSpans → ScopeSpans → Span**:

~~~text
ResourceSpans
├── Resource
│   ├── service.name = "checkout-api"
│   ├── service.namespace = "commerce"
│   ├── service.version = "2026.12.0"
│   └── service.instance.id = "pod-7f3a"
└── ScopeSpans
    ├── InstrumentationScope
    │   ├── name = "com.acme.checkout"
    │   └── version = "3.4.1"
    └── Spans
        ├── Span: POST /checkout
        │   ├── trace_id
        │   ├── span_id
        │   ├── parent_span_id
        │   ├── kind = SERVER
        │   └── attributes
        └── Span: calculate-total
            ├── trace_id
            ├── span_id
            ├── parent_span_id
            ├── kind = INTERNAL
            └── attributes
~~~

This is a conceptual diagram illustrating how data is grouped, not a literal OTLP JSON payload you can send directly. A ResourceSpans groups spans sharing a Resource; inside, there can be multiple ScopeSpans. Each ScopeSpans groups spans created from the same instrumentation scope.

Grouping by Resource and scope is independent of whether spans belong to the same trace. One OTLP request can carry spans from multiple traces; conversely, spans of a single trace can be sent across multiple requests, Resources, and scopes. The backend reconstructs traces using TraceId, SpanId, ParentSpanId, and links, not OTLP batch boundaries.

This has a practical implication: a trace traversing **checkout-api**, **inventory-api**, and **payment-api** will have a corresponding Resource for each service. Each service can emit spans from multiple instrumentation scopes. Jaeger uses trace relationships to stitch together the request journey, while Resource and scope provide context showing where each span originated.

## 6. Configuring Resource When Sending Traces to Jaeger v2

For OpenTelemetry SDKs supporting configuration via environment variables, you can set the service name, metadata, and OTLP endpoint as follows:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2026.12.0,deployment.environment.name=production
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc:4318
~~~

In this example, the application sends traces via OTLP HTTP/protobuf to Jaeger v2's receiver on port 4318. If using OTLP gRPC, protocol and endpoint settings must match the listening receiver, typically port 4317. DNS names, ports, TLS, and network paths must match your actual deployment environment.

### 6.1. Adding Instance Information in Kubernetes

In Kubernetes, you can use the Downward API to supply pod information to a container. The example below assumes one pod runs one service instance:

~~~yaml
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
    value: checkout-api
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: service.namespace=commerce,service.version=2026.12.0,service.instance.id=$(POD_UID),k8s.namespace.name=$(POD_NAMESPACE),k8s.pod.name=$(POD_NAME)
~~~

Kubernetes expands previously declared variables inside `env` values, so place POD_NAME, POD_UID, and POD_NAMESPACE before OTEL_RESOURCE_ATTRIBUTES. If a pod runs multiple processes or multiple containers emitting telemetry for the same service, ensure **service.instance.id** distinguishes instances appropriately for that deployment; do not share a single ID across independent processes by default.

Additional Kubernetes metadata can be collected via a resource detector or the Kubernetes Attributes Processor in the Collector. When using the processor, ensure the Collector has permission to read Kubernetes metadata and can accurately associate telemetry with the source pod. Do not assign **service.instance.id** in the Collector if the Collector cannot reliably determine which instance emitted the span.

### 6.2. Role of the Jaeger v2 Pipeline

Typical trace processing flow:

1. Application creates spans and attaches Resource and scope via the OpenTelemetry SDK.
2. SDK applies samplers and span processors; only retained and exported spans proceed.
3. OTLP exporter sends spans to the Jaeger v2 OTLP receiver or an upstream Collector.
4. Trace pipeline executes configured processors, such as batching, memory limiter, or tail sampling if applicable.
5. Jaeger storage exporter writes spans to the storage backend.
6. Query service reads data so the Jaeger UI can display traces.

Receiver, processor, and exporter names must exist in the Jaeger distribution in use and be declared in the corresponding pipeline. For production deployments, account for peak traffic, storage throughput, and buffering mechanisms. Jaeger v2 documentation describes options for writing directly to storage or using Kafka as a buffer when decoupling collector and ingester. [Jaeger v2 architecture and deployment options](https://www.jaegertracing.io/docs/2.2/architecture/).

## 7. Analyzing a Trace in Jaeger

Suppose an order placement request passes through three services:

1. **frontend-api** receives the request and creates a SERVER span.
2. **frontend-api** calls **checkout-api**, creating a CLIENT span.
3. **checkout-api** receives the request and creates a SERVER span, then creates an INTERNAL span to calculate the order total.
4. **checkout-api** calls **inventory-api** and **payment-api**, each with a corresponding CLIENT span.
5. Both downstream services create SERVER spans when receiving requests.

When reading a trace in Jaeger, follow three questions:

- **Which service performed the operation?** Read Resource, especially **service.name**, **service.namespace**, **service.version**, and **service.instance.id**.
- **Which software component created the span?** Check instrumentation scope name and version if present in the data.
- **Which operation occurred and how long did it take?** Read span name, kind, timestamps, attributes, events, status, and parent-child relationships.

For example, multiple spans of **checkout-api** may come from the same service instance yet have different scopes. If HTTP spans are slow, compare them with database or business spans in the same trace to pinpoint where latency increased. If an instrumentation version produces spans missing attributes, the scope version helps isolate changes after a library upgrade.

Do not infer the service from the span name or scope name. An **execute** span can appear in multiple services and libraries; Resource provides the context identifying the service emitting telemetry.

## 8. Diagnosing Missing Data or Misgrouping

Check in order from span creation to querying. This helps determine whether data was lost in the SDK, OTLP transport, pipeline, or storage.

| Symptom | Where to Check | Remediation |
|---|---|---|
| Service displays as **unknown_service** | **OTEL_SERVICE_NAME**, Resource created by SDK | Set a stable **service.name** and restart the workload |
| Each pod appears as a separate service | Whether **service.name** contains pod name or dynamic ID | Use the same **service.name** for all replicas; move replica IDs to **service.instance.id** and **k8s.pod.name** |
| Cannot distinguish replicas | **service.instance.id**, **k8s.pod.name** | Add unique instance IDs; inspect each pod's Resource |
| Unclear which library created the span | Instrumentation scope name/version | Configure tracers with clear names; update instrumentation to emit scope |
| Trace split into multiple traces | **traceparent**, client/server context propagation, messaging propagator | Enable proper instrumentation and check context inject/extract at every boundary |
| No spans appear at all | Instrumentation, sampler, exporter, endpoint, receiver, and traces pipeline | Check SDK, OTLP protocol/port, receiver, processors, exporter, and storage in sequence |
| Trace has only partial spans | SDK head sampling, Collector tail sampling, export errors, or overloaded storage | Check sampling policies, send errors, queues, and storage write capacity |

Key points to keep in mind during investigation:

- **SDK sampling happens early.** Spans dropped by the sampler before export will not appear in Jaeger. The Collector cannot recover unsent spans.
- **Tail sampling requires complete data to decide.** When configuring tail sampling in the Collector, account for grouping spans of the same trace, wait timeouts, and behavior under Collector overload.
- **Protocol and port must match.** OTLP/gRPC typically uses 4317; OTLP HTTP typically uses 4318. Sending HTTP to a gRPC-only receiver or vice versa causes ingestion errors.
- **The pipeline must connect receiver, processors, and exporter.** Having a listening receiver does not mean the traces pipeline is configured to write data to storage.
- **Storage and query are separate stages.** A receiver may have accepted spans while the UI cannot query them if the exporter fails writes, storage is unavailable, or the search time range does not match.
- **Scope does not replace instrumentation.** Having a clear scope name does not guarantee every operation has a span; verify that instrumentation actually creates spans for the operations you want to observe.

When confirming the Collector received spans, you can use a debug exporter in a test environment or enable logging per Jaeger v2 configuration. Enable this only in a scoped, temporary manner because span data can contain sensitive info; do not log sensitive payloads into operational logs.

## 9. Implementation Principles

- Use a stable **service.name** across all replicas of the same service.
- Provide **service.version** and environment details to compare across releases.
- Use **service.instance.id** to distinguish instances; keep **service.namespace** distinct from **k8s.namespace.name**.
- Put only relatively stable information in Resource; put per-request data in span attributes or events.
- Use clear instrumentation scope names with versions where possible.
- Create spans for meaningful operations; use SpanKind accurately and propagate context across service boundaries.
- Avoid span names with variable IDs and avoid high-cardinality attributes without a clear diagnostic need.
- Control sensitive data before exporting and before enabling debug logging.
- Check sampling, OTLP receiver, pipeline, and storage when traces are missing.

## 10. Practical Checklist

Before treating a trace as having sufficient context for analysis, verify:

- [ ] Services have a stable and recognizable **service.name**.
- [ ] Replicas have an appropriate **service.instance.id**.
- [ ] Resource contains needed version and environment information.
- [ ] **service.namespace** is not confused with Kubernetes namespace.
- [ ] Instrumentation scope identifies the library or module creating spans.
- [ ] Spans have clear operation names, valid SpanKind, and valid timestamps.
- [ ] Context is propagated across synchronous or asynchronous calls.
- [ ] SDK sampler and exporter operate according to intended policies.
- [ ] OTLP protocol, endpoint, and Jaeger v2 receiver match.
- [ ] The trace pipeline has an exporter capable of writing to the storage backend.

## References

- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.2/architecture/)
- [OpenTelemetry — Resources](https://opentelemetry.io/docs/concepts/resources/)
- [OpenTelemetry — Service semantic conventions](https://opentelemetry.io/docs/specs/semconv/resource/service/)
- [OpenTelemetry — Instrumentation scope](https://opentelemetry.io/docs/concepts/instrumentation-scope/)
- [OpenTelemetry — Traces data model](https://opentelemetry.io/docs/specs/otel/trace/data-model/)
