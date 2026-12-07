# Direct-to-Backend Export vs. Exporting via the Collector

When integrating OpenTelemetry into a Java/Spring Boot application, after the SDK or Java Agent produces traces, metrics, and logs, the system needs to deliver those signals to storage and analysis systems. There are two common topologies: applications export directly to a backend supporting the OpenTelemetry Protocol (OTLP), or applications send data to an OpenTelemetry Collector which forwards it to backends. Both approaches can use the same API, SDK, instrumentation, and OTLP format; the difference lies in where telemetry is received, processed, and managed.

This architectural choice affects application configuration, security, resilience during backend disruptions, vendor portability, operational cost, and how telemetry policies are enforced across multiple services. For a multi-service Java/Spring Boot system, evaluate the number of emitters, backend types, centralized processing requirements, and Collector operational capacity before deciding.

## Two Ways to Export Telemetry

**Direct export** means the exporter inside the SDK or Java Agent sends telemetry straight to a backend endpoint. The backend must accept the protocol and signals the application emits. The path has fewer intermediate components and is easy to start with for a single service or simple backend.

~~~mermaid
flowchart LR
    A["Java / Spring Boot Application"] --> B["OpenTelemetry SDK / Java Agent"]
    B -->|"OTLP"| C["Telemetry Backend"]
    C --> D["Queries and Dashboards"]
~~~

**Export via Collector** means applications send OTLP to the Collector. The Collector receives data, runs configured processors, and forwards via exporters to one or more backends. The Collector provides a centralized control point for telemetry flows.

~~~mermaid
flowchart LR
    A["Java / Spring Boot Application"] --> B["OpenTelemetry SDK / Java Agent"]
    B -->|"OTLP"| C["OpenTelemetry Collector"]
    C --> D["Trace backend"]
    C --> E["Metrics backend"]
    C --> F["Logs backend"]
    D --> G["Queries and Dashboards"]
    E --> G
    F --> G
~~~

In both diagrams, the OpenTelemetry SDK or Agent remains the component creating and exporting data from the application. The Collector does not replace in-app instrumentation; it receives generated data and performs processing, routing, or transformation per configuration.

## Direct Export to Backend

With direct export, the application configures the backend endpoint. If the backend supports OTLP/gRPC, the SDK can send over gRPC; if it supports OTLP/HTTP, the SDK can send over HTTP with protobuf format. Consult backend documentation for exact endpoints, protocols, supported signal types, authentication methods, and ingest limits.

Example configuring the Java Agent to send traces and metrics directly to an OTLP/gRPC endpoint:

~~~bash
OTEL_SERVICE_NAME=checkout-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.3.0,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=https://telemetry-backend.example:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
~~~

The address in the example is illustrative; replace it with the real address provided by the backend. If using OTLP/HTTP, configure the corresponding HTTP protocol and endpoint:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://telemetry-backend.example
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
~~~

With OTLP/HTTP, when using a shared endpoint, the SDK constructs per-signal paths such as `/v1/traces`, `/v1/metrics`, and `/v1/logs`. If configuring a separate endpoint for a single signal, supply the full URL following SDK and backend rules. Do not assume all backends use identical paths or support all three signals.

Direct export has fewer network hops and relatively simple configuration. However, every application must know the backend endpoint, protocol, and authentication credentials. When switching backends, adding another destination, or applying data filtering rules, configuration changes may be needed across many services. Backends must also allow connections from application networks, which may conflict with organizational network policies.

The SDK usually includes batching and asynchronous sending, but its ability to buffer data when an application process stops or a backend loses connectivity is limited. Application exporter configuration does not inherently provide a shared persistent queue across the system. If the backend temporarily stops accepting data, some telemetry may be delayed or lost once finite buffers and retry windows are exhausted.

## Exporting via OpenTelemetry Collector

When exporting via the Collector, applications simply send OTLP to the nearest Collector or a centrally managed gateway endpoint. The Collector can run as an agent beside applications, a host daemon, or a shared gateway for multiple applications.

Main Collector components:

- **Receiver:** opens endpoints and ingests data, such as OTLP over gRPC or HTTP.
- **Processor:** processes data before sending, such as batching, memory limiting, attribute filtering, attribute enrichment, data transformation, or tail sampling.
- **Exporter:** sends data to a backend or downstream ingestion system.
- **Extension:** adds operational features such as health checks, authentication, or storage for queues, depending on the Collector distribution.
- **Pipeline:** connects receivers, processors, and exporters for each signal: traces, metrics, or logs.

Example Collector configuration receiving OTLP and sending three signals to separate backends:

~~~yaml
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

exporters:
  otlp/traces:
    endpoint: trace-backend:4317
    tls:
      insecure: true
  otlp/metrics:
    endpoint: metrics-backend:4317
    tls:
      insecure: true
  otlp/logs:
    endpoint: logs-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs]
~~~

This is an illustrative configuration for a test environment. Backends must genuinely support OTLP/gRPC at the corresponding endpoints, and the Collector distribution must include the declared receivers, processors, and exporters. In production, configure proper TLS and authentication; never use `insecure: true` on connections traversing untrusted networks.

Java/Spring Boot applications now point to the Collector instead of the backend:

~~~bash
OTEL_SERVICE_NAME=checkout-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.3.0,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
~~~

The Collector can normalize attributes, strip sensitive fields, limit data, split traces/metrics/logs across separate backends, or send the same signal to multiple destinations if configured. When changing backends, operations teams can swap exporters in the Collector without updating endpoints across individual applications. This reduces distributed configuration and helps platform teams manage consistent telemetry policies.

The Collector can also retry and utilize sending queues. If persistent queues are enabled with a suitable storage component, queued data can survive certain Collector restarts. However, durability depends on queue configuration, storage, disk space, retry policies, and the backend's ability to resume ingestion. In-memory batches or queues do not guarantee data preservation across process or host failures. The Collector is also not a long-term storage backend: data must ultimately reach a system capable of storing, indexing, and querying it.

## Collector Deployment Patterns

Two common patterns exist and can be combined within the same system.

| Pattern | Placement and Scope | Best Suited When |
|---|---|---|
| Agent | Collector runs close to apps, such as a pod sidecar or node daemon; receives telemetry from workloads on the same host or cluster | Needing to reduce app-to-gateway connections, collect additional host/node telemetry, or perform initial processing near the source |
| Gateway | A Collector pool running as an independent service; multiple apps or agents send data to this pool | Needing centralized routing, credential management, load distribution, tail sampling, or multi-backend export |

~~~mermaid
flowchart TB
    subgraph Workloads["Workloads"]
      A["order-service"] --> CA["Collector agent"]
      B["inventory-service"] --> CB["Collector agent"]
      C["payment-service"] --> CC["Collector agent"]
    end
    CA --> G["Collector gateway"]
    CB --> G
    CC --> G
    G --> T["Trace backend"]
    G --> M["Metrics backend"]
    G --> L["Logs backend"]
~~~

Agents can forward telemetry to a gateway so the gateway enforces centralized policies. For tail sampling, spans of the same trace must be routed to the same sampling processor; therefore, design trace-ID-based routing or load balancing while budgeting memory and wait windows for late-arriving spans. If spans of a single trace hit different gateways, sampling decisions may lack data and yield inconsistent results.

Centralized gateways must be deployed with redundancy, monitoring, and scaling under load. A single Collector introduces a new point of failure and bottleneck. With multiple replicas, verify connection distribution, trace affinity when tail sampling, failure handling when a replica drops, and each replica's queue configuration.

## Comparing Direct Export vs. via Collector

| Criterion | Direct Export | Export via Collector |
|---|---|---|
| Network hops | Fewer; applications connect to backend | Adds a hop to Collector before backend |
| App configuration | Each app knows backend endpoint and credentials | Apps mainly know the Collector OTLP endpoint |
| Switching backends | May require config updates across many apps | Usually only swap exporters in the Collector |
| Centralized processing | Limited to backend and SDK capabilities | Can apply shared processors, routing, and policies |
| Multi-destination send | Apps must configure multiple exporters or mechanisms | Collector can fan out via pipelines and exporters |
| Network security | Apps need direct network access to backend | Backend can restrict ingress to accept only from Collector |
| Queuing and retries | Primarily relies on in-app exporters and buffers | Can manage retries, sending queues, and persistent storage in Collector |
| Operational components | Fewer components to operate | Must deploy, upgrade, scale, and monitor the Collector |
| Tail sampling and transforms | Capabilities at SDK or backend vary by product | Can run in Collector with proper pipelines and resources |

The Collector introduces an additional dependency, so availability must be factored in. If applications cannot reach the Collector, in-app exporters still have finite buffers and retries. Placing a Collector in between does not automatically make telemetry lossless. Define acceptable loss thresholds, expected backend outage durations, queue capacities, retry policies, and full-queue behavior.

## Choosing an Architecture Based on Needs

Direct export often makes sense when application counts are small, there is a single OTLP-capable backend, endpoints are securely reachable from apps, complex filtering or routing is unnecessary, and teams want minimal operational components. It can also be a good fit for initial experiments or an isolated service.

Exporting via the Collector fits better when there are multiple services, multiple backends, or centralized management requirements. Common indicators include:

- Backends sit in a private network and should not accept connections from every workload.
- Needing to swap backends, switch vendors, or route telemetry to multiple destinations without modifying individual applications.
- Needing to filter sensitive data, normalize resource attributes, cap cardinality, or enforce uniform sampling policies.
- Needing tail sampling to retain error or high-latency traces after observing multiple spans.
- Needing to centralize credentials, TLS, retries, queues, routing, and cost controls.
- Needing to ingest telemetry from diverse workloads beyond Java/Spring Boot.

Not every system needs both agents and gateways from day one. You can start with a redundant Collector gateway, then add agents when host-level collection or reducing direct workload connections is needed. Base decisions on real operational requirements and team capacity, as every new tier requires resources, upgrades, and monitoring.

## Example Applied to an Order System

Suppose `order-service`, `inventory-service`, and `payment-service` all run Spring Boot. Initially, all three export traces and metrics directly to the same OTLP backend. This is simple to deploy, but when operations wants to send traces to one system, metrics to another, and strip attributes containing sensitive data, configurations must change across every service or rely on backend capabilities.

Moving to a Collector, all three applications send OTLP to the Collector endpoint. The Collector receives traces, metrics, and logs, applies `memory_limiter` and `batch`, filters prohibited attributes, and routes each signal to its matching backend. If needing to retain error or slow traces, the gateway can run tail sampling once spans of the same trace are properly grouped.

Operators monitor Collector health, ingest/export throughput, export errors, queue depth, and CPU/memory usage. During backend maintenance, queues and retries absorb part of the disruption within configured limits. Once the backend recovers, the Collector drains remaining queued data. If an outage exceeds queue capacity or storage fills up, data loss can still occur; alerts must surface this condition early.

## Migrating from Direct Export to the Collector

Migration should proceed incrementally to compare data and minimize observability gaps:

1. **Audit backends and workloads:** confirm which signals the backend currently receives, active OTLP endpoints, and whether `service.name` and resource attributes are consistent.
2. **Deploy a staging Collector:** enable OTLP receivers, required pipelines, exporters to the existing backend, and health checks. Configure TLS/auth matching the environment.
3. **Switch a canary workload:** point one service's endpoint to the Collector while keeping service identity, instrumentation, and initial sampling unchanged for comparison.
4. **Cross-check data:** verify trace, metric, and log counts, attributes, trace context, ingest latency, export errors, and dashboards. Account for differences caused by sampling or batching.
5. **Expand by service group:** update remaining workloads in waves, monitoring the Collector and backend after each wave.
6. **Enable centralized policies:** once the transport path is stable, add filtering, transformations, tail sampling, fan-out, or persistent queues; change one policy group at a time to easily isolate causes if data diverges.
7. **Clean up legacy config:** remove unused endpoints and credentials from applications, and update operational runbooks and incident procedures.

During migration, avoid letting the same application send duplicate signals both directly and via the Collector for extended periods, as backends may record duplicate data, inflate costs, and skew metrics. If parallel runs are necessary for comparison, time-box them and clearly distinguish data sources.

## Security, Reliability, and Operations

Both direct paths and Collector paths require TLS, authentication, authorization, and network controls. With a Collector, backend credentials can be centralized at the gateway tier so applications do not hold secrets for multiple target systems. However, the Collector's OTLP ingest endpoint also requires authentication and source restrictions; never leave receivers publicly exposed without protection.

Telemetry can contain URLs, request attributes, user information, or business data. Define which data is allowed to be exported, strip or mask sensitive fields before data leaves trust boundaries, and restrict backend access. Avoid using user IDs, order IDs, or high-variance values as metric labels since they create high cardinality and raise storage costs.

When running the Collector, monitor at a minimum:

- Receiver ingestion rate and exporter success rate.
- Retry counts, send errors, dropped item counts, and queue status.
- CPU, memory, disk usage, and open connection counts.
- End-to-end latency from application emission until queryable in the backend.
- Health of receivers, processors, exporters, and health check endpoints.

Size batches, memory limits, queue capacities, and retries based on measured traffic. Queues that are too small fill up during backend disruptions; queues that are too large can exhaust memory or disk. If using persistent queues, monitor storage free space, write permissions, data lifecycle, and behavior upon complete node loss. Set alerts for the Collector and test scenarios where backends slow down or stop accepting traffic.

## Pre-Production Checklist

- Confirm backends support OTLP and matching protocols/endpoints per signal.
- Standardize `service.name`, `service.namespace`, `service.version`, and deployment environment.
- Verify traces, metrics, and logs flow through the right pipelines and are queryable in the backend.
- With the Collector, verify receivers, processors, and exporters exist in the deployed distribution.
- Configure TLS, authentication, authorization, and access restrictions for both application and Collector endpoints.
- Set sampling, sensitive data filtering, cardinality caps, and retention per requirements.
- Define behavior when backends or Collectors lose connectivity, including retries, queues, capacity, and alerting.
- Deploy Collectors with redundancy and load-appropriate scaling; verify trace routing if using tail sampling.
- Run canary checks, compare data, and update operational procedures before migrating all workloads.

Direct export keeps architecture lean and easy to start when applications can securely reach a single OTLP backend. Exporting via the Collector adds a flow management layer, enabling standardization, filtering, routing, sampling, and centralized delivery management. The right choice depends on service counts, security requirements, backend counts, telemetry processing complexity, and infrastructure operational capacity. Regardless of the choice, verify the entire path from application exporters to queryable data in the backend.
