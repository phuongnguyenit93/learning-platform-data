# Traces, Spans, Trace IDs, Span IDs, and Parent-Child Relationships

In a distributed system, a request often traverses multiple processes and services before completing. For example, an order request might travel from the API gateway to the order service, call the inventory service, write data to a database, and send a message to the payment service. Logs from individual services show what happened locally, but it is often difficult to piece them together into a unified end-to-end story. Distributed tracing solves that problem by linking related operations into the same trace.

Jaeger v2 is a trace observability backend that can ingest data from OpenTelemetry via OTLP, store it, and provide querying and visualization capabilities. Jaeger v2 uses an architecture based on the OpenTelemetry Collector: data passes through receivers, processors, and exporters according to a configured pipeline before reaching the storage backend. Understanding traces, spans, IDs, and parent-child relationships helps you read the waterfall in Jaeger, identify slow processing segments, and determine why a trace is missing.

## 1. What Is a Trace?

A **trace** is a collection of spans describing the execution path of a request or job across system components. A trace has a `trace_id` used to identify the entire journey. Spans within the same trace share the same `trace_id`, even if they are created in different services, processes, or hosts.

A trace typically has:

- A root span, representing the starting point of the measured journey.
- Multiple child spans, representing operations such as HTTP handling, RPC calls, database queries, or sending/receiving messages.
- Timing, status, attributes, and events for each span.
- Parent-child relationships or links between causally related spans.

A trace does not necessarily represent the entire business lifecycle. Trace scope depends on how the application creates spans and propagates context. An independently running background task may start a new trace; an asynchronous task may continue the current trace or use span links to represent its relationship to the work that triggered it.

For example, an order creation request might produce the following trace:

```text
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736

API Gateway                 POST /orders
  Order Service             create-order
    Inventory Service       reserve-stock
      Database              UPDATE inventory
    Payment Service         authorize-payment
      Payment Provider      POST /authorize
```

The lines above represent spans belonging to the same trace. They can start and end at different times, and some child operations can run in parallel.

## 2. Spans and Span Components

A **span** is a unit of measurement for an operation with a start time, an end time, and an execution context. A span can represent an incoming server request, a client call, a SQL query, an internal processing step, or a message send/receive operation.

An OpenTelemetry span typically contains the following key fields:

| Field | Meaning | How to Use During Analysis |
|---|---|---|
| `trace_id` | Shared ID of the trace containing the span | Stitch spans together into a single journey |
| `span_id` | ID of the current span | Identify the specific operation |
| `parent_span_id` | ID of the parent span; the root span has no parent | Build the call hierarchy and span tree |
| `name` | Operation name, e.g., `GET /orders/{id}` | Filter by operation and read the waterfall |
| `kind` | Span kind such as `SERVER`, `CLIENT`, `INTERNAL`, `PRODUCER`, `CONSUMER` | Understand the operation's role in communication |
| `start_time` and `end_time` | Start and end timestamps | Calculate duration and execution order |
| `status` | Outcome, typically `UNSET`, `OK`, or `ERROR` | Find failing operations |
| `attributes` | Key/value pairs describing the span | Filter by HTTP route, status code, DB system, etc. |
| `events` | Timestamped events occurring within the span | Inspect notable milestones such as exceptions or message events |
| `links` | References to other span contexts | Represent non-parent-child causal relationships |

Span duration is typically calculated as `end_time - start_time`. In the Jaeger UI, each span generally appears as a bar on the waterfall chart. A long bar indicates an operation taking significant time; the bar's position shows when the operation occurred relative to other spans.

`attributes` describe the span, while `events` mark an occurrence at a specific point in time within the span. For example, an HTTP handling span might carry `http.request.method=GET`, `http.route=/orders/{id}`, and `http.response.status_code=500`; an event might record that an exception occurred. Sensitive data such as tokens, passwords, or personally identifiable content should not be placed in attributes or events.

`service.name` is typically declared at the resource level to identify the service generating the span. A resource can also contain `service.namespace`, `service.version`, `deployment.environment.name`, `k8s.namespace.name`, and other environment attributes. If `service.name` is missing or varies arbitrarily across instances, grouping and comparing services in Jaeger becomes difficult to do accurately.

## 3. Trace ID and Span ID

`trace_id` and `span_id` are two identifiers with different scopes:

- **Trace ID** identifies a trace. In the W3C Trace Context format commonly used with OpenTelemetry, a trace ID is 16 bytes long, typically represented as 32 hexadecimal characters.
- **Span ID** identifies a span within a trace. A span ID is 8 bytes long, typically represented as 16 hexadecimal characters.
- Spans belonging to the same trace share one trace ID, while each span has its own span ID.
- A child span stores its parent span's ID in the `parent_span_id` field. The root span has no parent span ID.

Example of a `traceparent` header in W3C Trace Context:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

The header has four parts separated by hyphens:

| Part | Example | Meaning |
|---|---|---|
| Version | `00` | Trace Context format version |
| Trace ID | `4bf92f3577b34da6a3ce929d0e0e4736` | Trace being propagated |
| Parent ID | `00f067aa0ba902b7` | Span ID of the calling or remote parent span |
| Trace flags | `01` | Bit flags; the least significant bit indicates sampled state |

When a service receives a request with `traceparent`, the instrumentation library extracts the context from the header and creates a new server span. The new server span uses the received trace ID and sets its parent span ID to the remote span ID from the header. When the server calls the next service, that call's client span becomes the parent context propagated onward. As a result, independent services can create spans while still connecting them into the same trace.

Trace IDs and span IDs are technical identifiers, not storage for business data. Do not encode emails, account numbers, or user information into IDs, and do not reuse a single ID across independent operations. Let the SDK generate IDs using an appropriate random mechanism. Also avoid using trace IDs as high-cardinality metric labels: every request can generate a new ID, causing the number of time series to grow rapidly.

## 4. Parent-Child Relationships Between Spans

Parent-child relationships describe how one operation creates or invokes another within the same execution context. If span A calls service B and instrumentation creates span B within A's context, span B is a child of A. Span A holds the parent role via its span ID; span B references the parent via `parent_span_id`.

Example of a structured trace:

```text
order-api: POST /orders                 [root]
├── order-service: create-order
│   ├── inventory-service: reserve      [CLIENT/SERVER]
│   │   └── inventory-db: update-stock
│   └── payment-service: authorize      [CLIENT/SERVER]
└── notification: publish-order-created
```

This diagram illustrates the conceptual structure; in an actual trace, the client and server spans at the two ends of a call are typically two separate spans, potentially in two different services. They are linked via context propagated over the protocol. When reading a trace, inspect both the caller-side (`CLIENT`) and receiver-side (`SERVER`) spans to distinguish network wait time, server processing time, and time spent in downstream dependencies.

Parent-child relationships help answer questions such as:

- Which operation initiated a call chain?
- Which spans are direct children of a slow span?
- Is time spent in the current service, in a downstream call, or in the database?
- Where did an error first occur, and how did it propagate back up to parent spans?

Not every causal relationship fits the parent-child model. For asynchronous processing, fan-in/fan-out, batches, or work triggered from multiple sources, a **span link** may be more appropriate. A link references another span context without turning the referenced span into a parent. Therefore, do not force every relationship between tasks into a single tree.

## 5. Propagating Trace Context Across Services

A trace remains continuous only when components properly propagate and extract context. OpenTelemetry provides a propagation mechanism; W3C Trace Context is the standard format for HTTP. For HTTP, applications typically inject `traceparent` and optionally `tracestate` into outgoing requests. On the receiving side, instrumentation extracts these headers before creating the handling span.

In systems using multiple protocols:

- HTTP typically propagates context via headers.
- gRPC propagates context via metadata.
- Message queue systems must inject context into message headers when publishing and extract it when consuming.
- For scheduled or independently triggered tasks, decide explicitly whether to start a new trace or link to the trace that triggered the task.

W3C Baggage is a mechanism for propagating key/value pairs alongside context, but baggage is different from trace IDs and does not replace span attributes. Propagate only truly necessary values, limit size, and avoid putting sensitive data into baggage.

If a service is not instrumented or fails to extract context, the trace can break into multiple separate traces. If a service creates a new trace for every internal request, Jaeger cannot reconstruct the cross-service journey even if every service successfully sends spans. When investigating, check propagation on both sides of service boundaries, especially at proxies, gateways, message brokers, and background workers.

## 6. How Data Flows Through Jaeger v2

Applications typically use an OpenTelemetry SDK to create spans and an exporter to send them to an OTLP endpoint. Jaeger v2 is built on the OpenTelemetry Collector architecture, so the trace path is configured as a pipeline. Conceptually, a pipeline has the following parts:

1. **Receiver** ingests data, typically OTLP over gRPC or HTTP.
2. **Processor** processes data before exporting, such as batching, memory limiting, modifying attributes, or sampling.
3. **Exporter** forwards traces to the storage backend configured for Jaeger.
4. **Storage** retains traces according to the system's retention policy and duration.
5. **Query/UI** searches traces, reads span details, and displays relationships between services.

```mermaid
flowchart LR
    A[Application and OpenTelemetry SDK] -->|OTLP| B[Jaeger v2 Receiver]
    B --> C[Processors]
    C --> D[Storage Exporter]
    D --> E[(Trace storage)]
    E --> F[Query service]
    F --> G[Jaeger UI]
```

Default OTLP endpoints typically use port `4317` for gRPC and `4318` for HTTP, though endpoint, protocol, TLS, and path can vary by deployment configuration. Ensure the SDK sends to the exact protocol and endpoint that the receiver is listening on. Storage and query components must be configured consistently with the deployed Jaeger v2 version and storage backend.

A pipeline receiving spans does not automatically mean the spans have been stored and are queryable. The receiver may accept data while a processor drops spans; the exporter may fail to write; storage may run out of space or apply retention; or query may point to the wrong backend. When checking, monitor metrics and logs at each stage instead of only checking the Jaeger process status.

## 7. Reading Traces in the Jaeger UI

When opening a trace, read from the root span down to child spans and compare duration, status, span kind, and attributes. A systematic analysis approach:

1. Look up the trace by trace ID if you already have the ID from logs, response headers, or error reports. If you do not have an ID, search by service, operation, time range, duration, or relevant tags.
2. Identify the root span and the operation representing the request under investigation.
3. Look for unusually long spans, spans with `ERROR` status, or large time gaps between operations.
4. Open notable spans to inspect `service.name`, span kind, attributes, events, and error details.
5. Follow parent-child relationships to locate the slow dependency; compare client spans with their corresponding server spans.
6. Check the service graph to identify service dependencies and frequent call paths.

For example, if the `POST /orders` span takes 2 seconds and the child span `authorize-payment` accounts for 1.7 seconds, drill down into the payment service spans. If a client span waits a long time while the receiving server span is short, investigate the network, queues, or wait time before the request reached the server. If the server span itself is long, inspect its child spans and events to determine which internal processing step or dependency consumed the time.

The service graph depends on span data and how instrumentation describes service relationships. Consistent `service.name` values and properly created client/server spans make the graph meaningful. A missing edge in the graph does not prove two services do not communicate; one side may lack instrumentation, spans may be sampled out, or propagation may be broken.

## 8. Sampling and Its Impact on Traces

Sampling decides which traces are retained to reduce bandwidth, CPU, memory, and storage costs. Two common approaches are:

- **Head sampling** makes an early decision when the trace starts, typically based on probability or rules. This saves resources in later stages, but may drop a trace before knowing whether the request fails or is slow.
- **Tail sampling** waits to receive a portion of the trace data before deciding based on attributes such as errors, duration, or service. This retains interesting traces better, but requires memory, wait time, and proper span routing.

With head sampling, the sampled decision is typically propagated in trace flags so downstream services follow the same decision. If each service samples independently, a trace may end up with only disconnected spans. Configuring parent-based sampling lets child spans inherit the parent context's decision where appropriate.

Tail sampling needs to route spans of the same trace to the same sampler within the decision wait window. When running multiple collector replicas, inconsistent routing can send spans of one trace to different replicas; each replica sees only part of the trace and makes an under-informed decision. Use trace-ID-consistent routing or a centralized architecture sized for your load and fault-tolerance needs.

When a trace cannot be found, verify sampling before concluding the system is not sending data. An unsampled trace will not appear in storage even when the application is functioning normally. Conversely, if a trace is present but missing certain spans, check propagation, inconsistent sampling, exporter errors, or data loss in the collector.

## 9. Deployment and Operations in Kubernetes

In Kubernetes, applications typically send OTLP to a Service pointing to a Jaeger v2 collector or collector gateway. The endpoint should use stable internal DNS, such as the Service name within the namespace, rather than a mutable Pod IP address. Instrumentation configuration should provide at minimum the service name and deployment environment so traces can be filtered and grouped properly.

Key checks during deployment:

- Set a stable `service.name` for each service; add namespace, version, and environment when helpful.
- Configure OTLP endpoint, protocol, TLS, and authentication consistently between applications and the receiver.
- Open only required ports between workloads and collectors; verify NetworkPolicy, service discovery, and DNS.
- Provision adequate CPU, memory, and queue limits for the collector. Monitor queues, retries, dropped spans, and export errors.
- Choose an appropriate collector topology: a DaemonSet can collect close to workloads; a gateway Deployment is convenient for centralization, processing, and routing. A system can combine both.
- Configure storage with appropriate durability, capacity, and retention. Do not rely on ephemeral Pod filesystems for data that must survive Pod replacement.
- For tail sampling, design routing so spans of the same trace reach the right sampler; test during replica scaling and Pod restarts.
- Monitor the health of receivers, processors, exporters, query, and storage separately. A collector ready to accept requests does not mean storage is writing successfully.

In development environments, a simple configuration may suffice to verify the OTLP flow. In production, validate load capacity, endpoint security, retention policies, backups, and UI access controls according to organizational operational requirements.

## 10. Diagnosing Missing Traces or Spans

Determine the scope of the issue first: the entire trace does not appear, the trace exists but is missing spans, or the trace has all spans but cannot be found via queries. Each case leads to a different line of investigation.

| Symptom | Possible Cause | Next Check |
|---|---|---|
| Trace not found | SDK not exporting, wrong endpoint, receiver not listening, trace sampled out | Check SDK config, OTLP endpoint, receiver logs, and sampling decision |
| Trace split into multiple traces | Context not injected/extracted or headers stripped by proxy | Inspect `traceparent` at each hop and instrumentation on both sides |
| Trace exists but missing spans from one service | Service uninstrumented, spans dropped, exporter error, or inconsistent sampling | Check SDK, collector metrics/logs, and sampling decisions |
| Spans appear but service/operation is hard to filter | Missing or unstable `service.name`, or span name contains dynamic values | Standardize resource attributes and use stable operation names |
| Span has error status but lacks details | Status/event/exception not recorded or insufficient attributes | Inspect instrumentation and exception recording |
| Collector receives data but Jaeger cannot query it | Exporter error, storage unavailable, misconfigured backend, or retention | Check exporter, storage health, query config, and retention period |
| Tail-sampled trace is incomplete | Spans of the same trace hit different sampler replicas or sampler out of memory | Check trace-ID routing, decision wait, memory limits, and load |
| Timing order across services is confusing | Node clocks skewed or span timestamps recorded improperly | Check time synchronization and instrumentation timestamps |

Practical troubleshooting should work from the outside in:

1. Confirm the application creates spans and the SDK has an exporter configured.
2. Check application and collector logs for connection, TLS, authentication, timeout, or retry errors.
3. Verify the receiver accepts requests; then check whether processors drop data due to sampling, memory limiter, or filters.
4. Verify the exporter writes successfully to storage and that storage has capacity, connectivity, and write permissions.
5. Verify the query service reads from the right backend, time range, and filter conditions.
6. If spans are missing only in one segment, check context propagation and sampling between the two services at either end of that segment.

Do not rely solely on a single trace ID to draw every conclusion. Correlate traces with logs containing trace ID/span ID, metrics for received and exported spans, and collector error logs. This correlation distinguishes instrumentation bugs, transport data loss, storage errors, and sampling limits.

## 11. Best Practices

- Use compatible OpenTelemetry SDKs and propagators across services; standardize on a context propagation format.
- Set stable, meaningful `service.name` and operation names. Avoid putting user IDs or unique request values into span names.
- Create spans for operations with diagnostic value; avoid creating excessive tiny spans that add overhead and noise when reading traces.
- Use appropriate span kinds to distinguish server, client, producer, consumer, and internal processing.
- Record status and exceptions properly; add selective attributes to support filtering and analysis.
- Use span links for asynchronous or causal relationships that do not fit a parent-child tree.
- Design sampling around operational goals. Verify sampling decisions across services and ensure tail samplers receive all spans of each trace.
- Monitor dropped spans, queues, retries, exporter errors, and storage health; set alerts before prolonged data loss occurs.
- Configure retention and access controls. Traces can contain sensitive information if instrumentation collects data too broadly.
- Include trace IDs in correlated logs to jump from a log error to the corresponding trace in Jaeger.

## 12. Summary

A trace represents an execution journey across services; a span is an operation with timing, status, and descriptive data. Trace IDs group spans belonging to the same journey, span IDs identify individual operations, and `parent_span_id` captures parent-child relationships. Context propagation keeps services continuing the same trace; span links represent non-parent-child causal relationships.

In Jaeger v2, traces are ingested through an OpenTelemetry Collector-based pipeline, processed, and exported to storage so the query service and UI can search and display them. When analyzing a trace, follow the span tree, compare durations and statuses, check sampling, and verify each stage of receiver–processor–exporter–storage. In Kubernetes, OTLP endpoints, service identity, routing, collector resources, and persistent storage all directly affect end-to-end request visibility.
