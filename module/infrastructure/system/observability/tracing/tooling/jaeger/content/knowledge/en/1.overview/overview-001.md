# What Jaeger Is and How It Solves Distributed System Observability

Jaeger is an open-source platform for collecting, storing, searching, and visualizing **distributed traces**. A trace records the path of a request across multiple components, such as API gateways, microservices, message queues, and databases. This enables operations teams to identify where a request is slow, which service originated an error, and which components participated in a transaction.

Jaeger v2 continues to serve as a tracing backend while being built on the OpenTelemetry Collector framework. The Jaeger v2 distribution combines OpenTelemetry receivers, processors, exporters, and connectors with Jaeger-specific components to write traces to storage and provide the query API and UI. Applications are typically instrumented with the OpenTelemetry SDK and send data to Jaeger over OTLP.

Jaeger focuses on **traces**. It does not replace log or metric collection systems. When traces are combined with logs and metrics, each signal answers a different part of an operational question: metrics show what is abnormal across the system, logs provide detailed events and messages, and traces show how a specific request traveled through the system.

## The Observability Problem in Distributed Systems

In a monolithic application, a request usually runs within a single process, so inspecting logs or measuring processing time in one place can be enough to find the root cause. In a microservice architecture, the same request may pass through many independent services. Each service has its own logs, metrics, deployment lifecycle, and sometimes its own owning team.

For example, a user places an order and the system processes it in sequence:

1. **api-gateway** receives the HTTP request.
2. **order-service** validates the order and creates a record.
3. **inventory-service** reserves stock in inventory.
4. **payment-service** calls the payment gateway.
5. **notification-service** sends a notification via a queue.

If the order placement page takes 2 seconds, aggregate metrics can show increased latency, but they cannot tell which call caused that latency. Logs from individual services can also be difficult to correlate without a shared correlation ID. Distributed tracing solves this problem by tying related operations together under the same trace ID and recording the timing, causal relationships, and outcome of each operation.

In Jaeger, operators can open a request's trace, view spans along a timeline, identify which call took too long, which span reported an error, and which service called which service. This shortens the path from a system-level symptom to an operation-level cause.

## Data Model: Trace and Span

Jaeger v2 uses the OpenTelemetry trace data model. Key concepts include:

| Concept | Meaning |
| --- | --- |
| **Trace** | The full path or execution graph of a request across the system. A trace shares a common trace ID. |
| **Span** | A unit of work with an operation name, start time, duration, and status. A trace consists of multiple spans. |
| **Span context** | Identifying information for a span and trace, including the trace ID, span ID, and trace flags that must be propagated to the next service. |
| **Parent-child** | The causal relationship between a calling span and a called span. A child span typically describes an operation in a downstream service. |
| **Attribute** | Typed key-value pairs describing the request, service, resource, or span outcome. |
| **Event** | An occurrence at a point in time during a span's lifecycle, such as a retry or a business milestone. |
| **Link** | Associates a span with another span without necessarily creating a parent-child relationship, useful for asynchronous processing and fan-in/fan-out. |
| **Resource** | Describes the entity producing telemetry, typically including **service.name**, service version, environment, or workload metadata. |
| **Status** | The outcome of a span, typically indicating whether the operation succeeded or failed; this helps filter and analyze error traces. |

The trace ID ties together spans belonging to the same processing flow. The span ID identifies each individual span. When one service calls another, the OpenTelemetry SDK propagates span context across the transport protocol. For HTTP, the common approach is W3C Trace Context via the **traceparent** header and optionally **tracestate**. The receiving service continues the current trace by creating a child span instead of starting an unrelated trace.

A trace can be viewed as a tree of spans in a simple call flow, but the full model is a directed acyclic graph because span links can represent relationships between asynchronous tasks. Child span durations can also overlap; you should not sum all span durations to infer the parent request's total duration.

Example trace of a checkout operation:

~~~text
Trace: POST /checkout
trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
|
+-- api-gateway: POST /checkout             220 ms
    |
    +-- order-service: create-order         205 ms
        |
        +-- inventory-service: reserve      120 ms
        |
        +-- payment-service: charge          80 ms  ERROR
        |
        +-- database: INSERT orders          15 ms
~~~

In the Jaeger UI, a trace is typically displayed as a Gantt-style timeline. Viewers can select a span to inspect its attributes, events, error status, start time, and duration. If the **payment-service: charge** span reports an error, operators can drill down into attributes such as HTTP status code, error type, peer name, or a sanitized transaction ID to determine the cause.

## Jaeger v2 Architecture and Processing Flow

Jaeger v2 can run as a single binary configured by role. The key architectural difference is that Jaeger v2 is based on the OpenTelemetry Collector: telemetry ingestion and processing pipelines follow the receiver → processor → exporter structure, and connectors can link pipelines together.

~~~mermaid
flowchart LR
    A["Application + OpenTelemetry SDK"] -->|"OTLP gRPC :4317 or HTTP :4318"| B["Receiver"]
    B --> C["Processor"]
    C --> D["Jaeger Storage Exporter"]
    D --> E[("Trace storage")]
    E --> F["Jaeger Query Extension"]
    F --> G["Jaeger UI and Query API"]
    C -. "Optional: Kafka exporter" .-> H[("Kafka")]
    H --> I["Ingester"]
    I --> E
~~~

### Pipeline Components

- **Receiver** ingests traces from applications or an intermediary system. OTLP is the recommended protocol when instrumenting with OpenTelemetry. Jaeger v2 may also include receivers for legacy Jaeger formats, Zipkin, or Kafka depending on the distribution and configuration.
- **Processor** processes spans before writing. **batch** groups data to reduce write operations; **memory_limiter** applies back-pressure when the collector is low on memory; **attributes** can add, rename, or delete attributes; **filter** drops data based on conditions and can leave a trace missing spans; **tail_sampling** decides whether to keep a trace after observing its spans.
- **Exporter** sends data to a destination. **jaeger_storage_exporter** writes spans to a backend registered in the Jaeger Storage Extension. Other exporters, such as Kafka or OTLP, can be used in extended pipelines.
- **Connector** joins pipelines together. For example, **spanmetrics** generates metrics from spans for Service Performance Monitoring.
- **Jaeger Storage Extension** declares trace storage backends and provides shared storage configuration for both write and read components.
- **Jaeger Query Extension** runs the query API and Jaeger UI. It references the exact trace backend declared in the storage extension.

Jaeger v2 uses a YAML configuration file in the OpenTelemetry Collector format. The binary can be started with **jaeger --config config.yaml**. Environment variables can be referenced inside YAML, but Jaeger v2 does not read environment configuration in direct compatibility with Jaeger v1's environment variable mechanism. The **OTEL_*** variables can still control OpenTelemetry SDK behavior inside applications.

### Deployment Roles

| Role | Responsibility |
| --- | --- |
| **collector** | Receives traces from applications, runs the pipeline, and writes spans to storage. |
| **query** | Provides the API and Jaeger UI to search, read, and visualize traces. |
| **ingester** | Reads spans from Kafka and writes them to storage; typically used in a collector–Kafka–ingester architecture. |
| **all-in-one** | Runs collector and query in the same process, typically used for development or testing. |
| **agent** | Forwards data from a host or sidecar. Jaeger can configure this role, though the standard OpenTelemetry Collector is often a better fit if logs and metrics also need to be collected. |

With scalable external storage, collector and query can run as separate groups to scale replicas independently, separate write load from read load, and apply different network or security policies. An all-in-one configuration using in-memory storage is suitable for demos; data is lost when the process restarts. The Badger backend can serve small-to-medium workloads on a single instance, but cannot scale horizontally like a distributed backend.

### Direct Storage vs. via Kafka

In the direct model, the collector writes traces straight to storage. This model has fewer components and is easier to operate, but storage must handle both average and peak traffic. In-memory queues only smooth out short spikes; if storage persistently writes slower than the ingestion rate, the collector queue can fill up and drop data.

In the Kafka model, the collector exports spans to Kafka, and the ingester then reads from Kafka and writes to storage. Kafka provides a durable buffer, decoupling ingestion time from storage write time and allowing ingesters to scale independently. Consumer offsets, retries, queues, and failed record handling still must be properly designed to achieve the desired data guarantees.

## Example Jaeger v2 Configuration for a Test Environment

The example below illustrates a simple OTLP pipeline using in-memory storage for testing. It shows the relationship between the receiver, exporter, storage extension, and query extension:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      traces_mem:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: traces_mem
    grpc:
      endpoint: 0.0.0.0:16685
    http:
      endpoint: 0.0.0.0:16686

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: traces_mem

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

In this configuration, applications send traces via OTLP; the receiver accepts spans; the processor prepares the data; the exporter writes to the **traces_mem** backend; and the query extension reads from the same backend and serves the UI. Common ports are **4317** for OTLP gRPC, **4318** for OTLP HTTP, **16685** for query gRPC, and **16686** for query HTTP/UI. Ports can vary depending on configuration and deployment environment.

**This is a demo configuration, not a production configuration.** In-memory storage does not persist across restarts. In real deployments, choose a backend that matches traffic, capacity, search capabilities, retention policies, and recovery requirements. You must also consider exporter and storage write acknowledgment semantics: a pipeline can only guarantee a span is persisted when the backend honestly reports the write result and intermediate components do not acknowledge success before that result is known. For instance, the standard **batch** processor can acknowledge data before downstream write operations finish. For strict durability requirements, omit this processor from the traces pipeline; use **jaeger_storage_exporter** queue configuration with **wait_for_result: true**, an appropriate synchronous write mode on the backend, and queue-internal batching following the durability configuration pattern for the running version.

## How Jaeger Helps Analyze Traces and Service Relationships

### Finding Bottlenecks and Error Causes

With traces available, operators can:

1. Filter by service, operation, time, duration, error status, or indexed attributes.
2. Open a slow or failed trace and inspect the sequence of spans.
3. Identify spans on the critical path, spans waiting on downstream services, or spans with abnormal durations.
4. Compare normal traces with failed traces to spot differences in dependencies, HTTP/RPC statuses, retries, or database queries.
5. Use the trace ID to correlate logs across services, provided applications write the trace ID into logs.

Traces only show data that was instrumented and collected. If a service does not create spans, fails to propagate context, or has its traces dropped by sampling, Jaeger cannot reconstruct the missing information on its own.

### Understanding Service Relationships

Client/server spans and context propagated across services reveal which service calls which. The Jaeger UI can display these relationships as a dependency graph. The graph helps identify a service called by many components, a shared dependency, or a call chain capable of causing cascading failures.

The dependency graph should not be interpreted as a complete architecture diagram or proof that every edge occurs within the same single request. The classic system graph represents observed single-hop relationships between services; it does not necessarily represent a single transitive dependency chain. With in-memory storage, Jaeger can compute the graph from stored traces. With distributed storage like Elasticsearch or OpenSearch, an appropriate dependency analysis mechanism/job is required to generate graph data; the Dependencies page may be empty if this step has not been configured.

### Monitoring Service Performance

Jaeger Service Performance Monitoring (SPM), displayed in the **Monitor** tab, aggregates spans into RED metrics:

- **Request rate**: requests over time.
- **Error rate**: ratio or count of failed requests.
- **Duration**: latency distribution, commonly inspected at percentiles such as P50, P75, and P95.

SPM helps surface services or operations with abnormal traffic, errors, or latency before operators know which exact trace to open. Depending on the backend, SPM can use the Span Metrics Connector to generate metrics and send them to a PromQL-compatible metric store, or query data directly from Elasticsearch/OpenSearch under supported configurations. SPM must be configured; enabling the Jaeger UI alone does not automatically generate full metric data.

## Sampling: Controlling How Many Traces to Store

A high-traffic system can generate millions of spans per minute. Storing every trace increases CPU, network, memory, and storage costs. Sampling decides which traces are recorded in full.

### Head-Based Sampling

Head-based sampling makes its decision at the start of a trace, typically inside the OpenTelemetry SDK. For example, a probabilistic sampler of **0.1** keeps roughly 10% of traces. Jaeger supports remote sampling: the SDK fetches centralized policies from Jaeger, where probabilities or traces-per-second rate limits can be configured per service and operation. Centralized policies allow changing sampling rates without redeploying every application.

The advantage of head sampling is immediate cost reduction at the application and over the network. The drawback is that the decision is made before knowing whether the trace will fail or be slow. If a trace is dropped at the head, the backend cannot recover its spans.

### Tail-Based Sampling

Tail-based sampling waits until all spans of a trace have been received before deciding whether to keep or drop it. The **tail_sampling** processor in the pipeline can prioritize traces with error spans, high durations, or those belonging to services requiring close observation.

This approach fits when you want to keep nearly all error traces while reducing normal traces. In exchange, the collector must receive and temporarily buffer data before deciding, consuming more memory and processing capacity. Spans of the same trace must be routed to the same collector/tail-sampling group; distributed deployments typically require trace-ID-based routing. If the SDK already dropped a trace via head sampling, tail sampling cannot see that trace.

### Choosing a Policy

| Need | Common Approach |
| --- | --- |
| Reduce load immediately at the application | Head sampling with an appropriate probability. |
| Manage rates centrally per service/operation | Remote sampling. |
| Prioritize error or slow traces | Tail sampling. |
| Adjust probability with traffic to hit a target traces/sec | Adaptive sampling, when a sampling store and required components are configured. |

No single sampling rate fits every service. You can use a lower rate for health endpoints or high-volume requests while keeping a higher rate for critical business flows. During incident investigation, sampling can be temporarily increased in a controlled manner, while monitoring collector and storage load.

## Deploying Jaeger v2 on Kubernetes

A common deployment model includes the following layers:

1. **Applications in Pods** instrumented with the OpenTelemetry SDK. The SDK sets **service.name**, creates spans for inbound/outbound requests, and propagates W3C trace context across calls.
2. **OpenTelemetry Collector** running as a DaemonSet, sidecar, or gateway Deployment to receive OTLP, enrich Kubernetes metadata, handle sampling, and forward traces. The standard Collector is especially useful when a single agent needs to collect traces, metrics, and logs.
3. **Jaeger collector** receives traces over OTLP, runs the Jaeger v2 pipeline, and writes to storage. For systems needing a durable buffer, Kafka and an ingester can be added.
4. **Jaeger query** reads from the same storage backend and serves the API/UI to operators. Collector and query can scale independently when using a suitable external storage backend.
5. **Trace storage** is deployed and operated according to capacity, search performance, retention, backup, and recovery requirements.

Example application environment variables when sending OTLP gRPC to an OpenTelemetry Collector in the **observability** namespace:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability.svc.cluster.local:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

If using OTLP HTTP/protobuf, the endpoint typically points to port **4318** and the protocol is **http/protobuf**. Ensure the corresponding receiver is enabled and the Kubernetes Service points to the right Pod/port. When sending directly to Jaeger, replace the collector hostname with the Jaeger collector Service.

Key operational considerations:

- Place the Jaeger v2 YAML file into a ConfigMap or appropriate configuration management mechanism; place credentials and certificates into Secrets.
- Open the correct OTLP ports between applications/collectors and Jaeger; restrict access to the query UI with an Ingress, reverse proxy, or appropriate authentication layer.
- Configure readiness/liveness probes, resource requests/limits, autoscaling, and anti-affinity according to actual load.
- Use a persistent storage backend for production; do not rely on all-in-one in-memory storage to retain traces across restarts.
- Monitor queues, retries, refused spans, exporter errors, Kafka consumer lag, and storage write latency.
- Ensure the **traceparent** header is preserved across ingress, service mesh, gateways, and HTTP/RPC calls. For queues or async tasks, propagate context in message metadata and use span links when the relationship is not directly parent-child.
- Use the Kubernetes Attributes processor when namespace, Pod, node, or workload metadata needs to be attached to resources/spans; control the collector's RBAC permissions.

Jaeger v2 can be managed on Kubernetes using the OpenTelemetry Operator or the Helm chart for Jaeger v2. Verify chart/operator versions and configuration compatibility with the Jaeger version being deployed.

## Diagnosing Missing or Incomplete Traces

When a trace cannot be found in Jaeger, inspect the entire data path sequentially rather than looking only at the UI:

| Symptom | What to Check |
| --- | --- |
| No traces from a service | Whether the SDK is initialized; whether **service.name** is correct; whether the sampler drops traces; whether the exporter is configured and flushed on shutdown; whether endpoint, DNS, port, TLS, and auth are correct. |
| Traces exist, but each service becomes a separate trace | Check W3C **traceparent** or the corresponding propagation mechanism; confirm gateways, proxies, and clients do not strip headers; check whether instrumentation code continues the current context. |
| Trace has only partial spans | Check the SDK sampler, filter processor, tail sampling, exporter errors, full queues, memory limiter, and trace-ID-based span routing. Also check whether all services are instrumented. |
| Collector receives data, but storage has no traces | Read collector logs and exporter errors; check write permissions, capacity, backend limits, retries, queues, and storage health. For pipelines requiring durability, check which component acknowledges before storage finishes writing. |
| Trace is stored, but cannot be found in the UI | Check the search time range, service/operation name, attribute filters, retention/indexing, query extension storage config, and whether query points to the same backend that collector writes to. |
| Dependencies tab is empty | Check whether traces have sufficient service/span relationships; verify whether the backend computes graphs directly or requires a Spark/Flink job to generate dependency data. |
| Spans have confusing chronological order | Check clock synchronization across nodes/containers. Jaeger query can adjust clock skew based on span relationships, though adjustment can shift displayed positions and is flagged in the UI. |

A practical verification workflow:

1. Generate a test request with a deterministic trace ID and confirm the SDK creates a span at the first service.
2. Check the **traceparent** header at each hop; compare the trace ID before and after gateways or message brokers.
3. Verify whether the collector receiver accepts spans, then inspect logs and internal metrics for failed requests, dropped spans, full queues, or increasing retries.
4. Temporarily use a debug exporter or a test environment with high sampling to confirm whether spans pass through processors or are dropped by filters/sampling.
5. Inspect exporter, storage write errors, Kafka lag if present, and the storage configuration used by the query extension.
6. Search directly by trace ID in the Jaeger UI/API while verifying the time range and retention.

In particular, scaling up collector replicas alone will not fix data loss if the root cause is storage not keeping up with writes. Locate the bottleneck where queues actually build up or writes are rejected. For zero-span-loss requirements, end-to-end guarantees must be designed: storage reports write errors, the pipeline waits for that result, the receiver returns retryable errors, and the client has sufficient retries/buffering. Kafka can provide a durable buffer, though offsets, retries, and failed record handling still need proper configuration.

## Best Practices for Instrumentation and Operations

- Set a stable, meaningful **service.name** that stays consistent across deployments. Use resource attributes to distinguish environment, namespace, and version.
- Instrument both inbound requests and outbound calls, databases, and message consumers/producers so traces capture all key hops.
- Normalize operation names to route templates, such as **/orders/{orderId}**, instead of recording URLs containing per-user IDs.
- Choose attributes with diagnostic value such as HTTP/RPC status, database system, peer service, and error type. Avoid putting passwords, tokens, personal data, or sensitive payloads in spans.
- Limit very high-cardinality attributes such as user ID, session ID, or full URLs; they increase indexing and query costs.
- Propagate trace context across HTTP/RPC and message brokers. For async work, use links when relating multiple traces or multiple producers to a single consumer.
- Design sampling around service criticality, traffic volume, and investigation goals. Monitor the impact of sampling on observability.
- Set retention and storage limits based on investigation needs, data regulations, and budget. Protect the Jaeger UI/API via internal networking, TLS, and authentication at the query server or reverse proxy.
- Combine traces with logs and metrics. Log the trace ID/span ID to pivot from spans to logs; use metrics for trend alerting and traces for request-level analysis.

## When to Use Jaeger

Jaeger is a good fit when you need to observe request paths across microservices, pinpoint per-dependency latency, investigate distributed errors, inspect service call relationships, and manage trace costs through sampling. Jaeger v2 integrates particularly well with the OpenTelemetry ecosystem because applications can instrument with standard SDKs and send traces via OTLP.

Jaeger does not auto-instrument applications and cannot recover lost context on its own. Result quality depends on span creation, propagation, sampling, pipeline, storage, and retention. Nor does it replace log/metric systems; these data sources need to be linked together within an overall observability workflow.

## References

- [Jaeger v2 – Introduction](https://www.jaegertracing.io/docs/2.23/)
- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2 – Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/)
- [Jaeger v2 – Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/architecture/spm/)
- [Jaeger v2 – Deploying on Kubernetes](https://www.jaegertracing.io/docs/2.23/deployment/kubernetes/)
- [Jaeger v2 – Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/)
- [OpenTelemetry – Trace API and SDK](https://opentelemetry.io/docs/)
