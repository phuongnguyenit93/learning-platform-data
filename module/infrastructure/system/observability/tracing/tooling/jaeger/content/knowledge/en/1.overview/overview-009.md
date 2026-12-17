# Learning Path from Local Environment to Operating Jaeger

## Goals and Expected Outcomes

Jaeger v2 is a distributed tracing backend built on the OpenTelemetry Collector. A complete setup requires multiple coordinated parts: applications create spans using the OpenTelemetry SDK and send traces via OTLP, pipelines ingest and process data, storage persists traces, and Jaeger Query and UI enable searching and analysis. In real deployments, operations teams also manage sampling, capacity, security, availability, and cases where data is lost in transit.

This lesson outlines a progressive path from a local machine to Kubernetes. Each stage defines goals, hands-on exercises, and completion criteria so learners know when they are ready to advance.

Upon completion, you will be able to:

- Emit meaningful traces from an application and send them via OTLP to Jaeger v2.
- Read traces, spans, resource attributes, parent-child relationships, and span links.
- Explain the roles of receivers, processors, exporters, storage, and query in a pipeline.
- Design sampling and storage appropriate for development or production environments.
- Deploy Jaeger v2 components in Kubernetes and verify operation.
- Isolate root causes when spans do not appear, traces are incomplete, or queries are slow.

## The Architectural Picture to Grasp

Start by understanding a trace's journey. Applications use SDKs or instrumentation to create spans. OTLP transmits spans to a receiver. The pipeline runs processors in configured order and forwards data to a storage exporter. Jaeger Query reads stored data and serves the API for the UI.

```mermaid
flowchart LR
    A[Application and OpenTelemetry SDK] -->|OTLP gRPC or HTTP| B[Jaeger v2 receiver]
    B --> C[Processors]
    C --> D[Storage exporter]
    D --> E[(Trace storage)]
    E --> F[Jaeger Query API]
    F --> G[Jaeger UI]
```

Jaeger v2 uses the OpenTelemetry Collector component and pipeline model. These roles are logical boundaries; in small environments they can run inside one process, while larger environments can separate collector, query, and storage into distinct workloads depending on the chosen architecture. Separating processes does not alter the principle that data must pass through these stages.

Common default ports include OTLP gRPC `4317`, OTLP HTTP `4318`, and Jaeger query UI `16686`. Verify actual ports from deployment configurations, as they may be customized or bound only to specific interfaces.

## Stage 0 — Building Foundational Knowledge

Before running Jaeger, understand the concepts you will see in the UI and payloads:

| Concept | Meaning During Investigation |
|---|---|
| Trace | A single execution or processing journey being traced |
| Trace ID | Trace identifier used to correlate spans belonging to the same trace |
| Span | An operation with start time, end time, and metadata |
| Span ID | Identifier of a single span within a trace |
| Parent span ID | Indicates which span directly created the current span |
| Span link | Link to another span's context, even across different traces |
| Resource attributes | Describes the service and environment generating telemetry, e.g. `service.name` |
| Span attributes | Describes the operation, e.g. HTTP method, route, or messaging destination |
| Event | Timestamped occurrence inside a span's lifecycle |
| Status | Operation outcome, which can indicate an error |

You also need to understand context propagation. W3C Trace Context passes trace context over HTTP headers or message metadata so services continue the same trace. With message brokers, ensure context is injected into every message and extracted at the consumer. Baggage can carry metadata across services, though size must be controlled and sensitive data kept out of it.

**Entry check:** be able to explain why one HTTP request can create multiple spans, why `service.name` must be stable, and why a span without a parent can still be a valid root span.

## Stage 1 — Running Jaeger v2 on a Local Machine

### Goal

Set up a test environment that can start and stop quickly, send traces from a local application, and inspect results in the Jaeger UI. At this step, prioritize verifying the OTLP flow works before optimizing configuration.

### Prerequisites

- Docker or a compatible container runtime.
- A small application with an OpenTelemetry SDK or auto-instrumentation.
- A Jaeger v2 distribution and matching sample configuration for that exact version.
- A localhost port for OTLP and a port for the Jaeger UI.

Choose a specific Jaeger v2 version and pin the version or image digest in the learning environment. Avoid floating tags in reproducible labs, as bundled components and configurations can change across releases.

### Launching and Sending the First Trace

Start Jaeger v2 with an appropriate local configuration. Learning setups can use memory storage to reduce required components. This storage type normally loses data on process restart, making it suitable only for short-lived testing.

Set OTLP environment variables for the application if the SDK supports env-var configuration:

```bash
export OTEL_SERVICE_NAME=checkout
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=local,service.version=0.1.0
```

For OTLP/HTTP, the generic endpoint is normally the receiver's base address; the exporter appends the appropriate signal path automatically. If configuring a traces-specific endpoint, use the exact endpoint form required by your SDK. For OTLP/gRPC, use the gRPC endpoint and matching protocol instead of sending HTTP/protobuf to the gRPC port.

Create an easily recognizable processing flow, such as `GET /checkout` calling `inventory`, then `payment`. Create spans for inbound requests, each service call, and data access operations. Attach `service.name`, version, and environment to the resource; attach route, method, and operation outcome to span attributes. Intentionally trigger an error case in the test environment to observe status and events.

### Verification

1. Open the Jaeger UI at the configured address and port.
2. Select service `checkout`, set a time range covering the test call, and search traces.
3. Open a trace and inspect Trace ID, duration, parent span, and child spans.
4. Select a span to view attributes, events, status, and resource information.
5. Trigger the request again with an error case and verify the span reflects the error on the right operation.
6. Restart Jaeger to observe local storage behavior; with memory storage, test data is typically not preserved.

**Completion criteria:** ability to reproduce a known trace, locate it in the UI, and explain at least one parent-child edge alongside an error span.

## Stage 2 — Understanding and Configuring the Jaeger v2 Pipeline

Once the local flow works, shift focus to the pipeline. A traces pipeline typically comprises:

- **Receiver:** ingests data, such as OTLP over gRPC or HTTP.
- **Processor:** handles data prior to export—for example, memory limiting, batching, adding or editing attributes, filtering, and sampling.
- **Exporter:** sends spans to a storage backend or another supported telemetry destination.
- **Extension:** provides auxiliary services such as health checks or storage querying depending on configuration.

The snippet below shows only pipeline component wiring; a working config also requires declaring receivers, processors, exporters, storage extensions, and query extensions matching your Jaeger v2 version.

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

Processor order matters. Memory limiter is usually placed early to reduce the risk of exhausting process memory; batch processor typically groups data before export to lower overhead. Processors enriching or normalizing attributes must run before steps that depend on those attributes. Misplaced filters can drop spans you still expect to store.

Read sample configurations for your exact version to confirm component names, configuration fields, and bundled storage backends. Do not copy a config file from an older Jaeger version or another OpenTelemetry Collector distribution without verifying those components exist in the running Jaeger v2 binary.

### Hands-On Pipeline Modifications

1. Start with an OTLP receiver and local storage.
2. Add the batch processor, restart, and verify traces still appear.
3. Add the memory limiter using supported settings; observe collector logs and metrics.
4. Try a processor that adds a resource attribute for environment or cluster.
5. Test a filter in an isolated environment, send two distinct groups of spans, and confirm the filtered group no longer reaches storage.
6. If the distribution includes a debug exporter, use it in the learning environment to inspect spans at a point in the pipeline.

Change only one configuration group at a time. Save before/after configs, startup logs, sent trace counts, and queried trace counts. This helps distinguish receiver, processor, and exporter issues.

**Completion criteria:** ability to point out which component ingests, transforms, and stores spans; ability to check component configuration errors and verify data after each change.

## Stage 3 — Reading Traces and Analyzing Service Relationships

Once data is flowing, learn to ask questions from traces rather than merely looking at timelines.

### Reading a Trace Systematically

1. Identify the service and operation starting the request.
2. Read span ordering, parent-child links, and individual operation durations.
3. Locate spans with large durations or unusual waits; determine whether it is internal processing time or time waiting on a dependency.
4. Inspect status, exception events, and attributes to identify error causes.
5. Follow spans crossing into other services to see which dependency contributes most to latency.
6. Inspect links when an operation has multiple causal sources, such as a consumer processing a batch of messages or a fan-in workflow.

A long span does not automatically prove that service has a problem. It may encompass network wait, queuing, lock contention, or dependency latency. Compare durations against child spans and execution context before concluding.

### Standardizing Metadata

`service.name` is the foundational attribute for grouping data by service. Pick stable, meaningful names consistent across replicas. Place version, deployment environment, namespace, or cluster into appropriate resource attributes. Avoid using pod IDs, request IDs, or user IDs as `service.name`, as they fragment search results.

Span attributes should help answer operational questions. For HTTP, consider method, normalized route, status code, and server/client span kind. For messaging, record system, destination, and message attributes following semantic conventions. Avoid recording URLs with query strings containing tokens, request payloads, personal information, or secrets.

### Analyzing Service Relationships

Jaeger supports searching traces by service, operation, time, and metadata filters supported by storage/query. Use real traces to confirm which service calls which, which dependency sits on the critical path, and where errors originate. If your deployment includes components generating service dependency graphs or span-derived metrics, use them for macro trends; verify conclusions with sample traces because aggregated graphs do not explain every single request.

Do not use traces as a substitute for metrics. Metrics track error rates, throughput, latency percentiles, and SLOs over time. Logs add detailed event context. Traces explain the path of a single operation across components. Correlate all three telemetry signals via trace ID and standardized correlation metadata.

**Hands-on lab:** create three services `frontend`, `catalog`, and `inventory`. Send a successful request, a slow request, and a failing request. Locate the corresponding traces, pinpoint the failing service and the dependency dominating latency. Document evidence from span attributes, status, and timeline.

## Stage 4 — Designing Sampling and Storage

### Sampling

If every span is kept, high traffic can inflate network, CPU, memory, and storage costs. Sampling controls the percentage of recorded data while keeping enough samples to investigate failures and assess reliability.

| Approach | Decision Point | Strengths | Limitations to Understand |
|---|---|---|---|
| Head sampling at SDK | When span or trace begins | Cuts data right at source; simple and saves downstream resources | Does not yet know the final request outcome when deciding |
| Parent-based sampling | Based on parent's decision, paired with root sampler | Keeps better consistency across services in the same trace | Requires proper propagation and aligned sampler settings |
| Tail sampling at Collector | After Collector observes spans of the trace | Can prioritize error traces, slow traces, or post-execution conditions | Consumes memory, adds decision latency, and requires Trace-ID routing to the same decision node |

In local setups, start with 100% sampling for easier learning and verification. Moving to production, pick rates based on traffic, budget, and investigative goals. A parent-based sampler paired with a probabilistic root sampler is a common choice to keep decisions consistent across services. When tail sampling is needed, check that the processor is included in your distribution, and plan memory limits, decision wait windows, and Trace-ID-based routing.

Span links connecting traces do not mean a tail sampler automatically keeps or drops all linked traces as a unit. If investigations depend on multiple linked traces, design explicit policies and verify behavior with test data.

### Storage

Memory storage is useful for local development, but does not persist across restarts and is unsuitable for production retention. When selecting a storage backend, evaluate:

- Write and query throughput at peak traffic.
- Data durability, replication, backups, and recovery procedures.
- Retention, deletion policies, and storage cost by volume.
- Query latency over common time ranges and filters.
- Scalability, upgradeability, and compatibility with your Jaeger v2 version.
- Connection security, authentication, authorization, and secret management.

Jaeger v2 uses storage components configured in the pipeline. Verify which backends and extensions are present in your deployed distribution, then benchmark write and query loads using realistic data. Never assume a backend present in another Collector distribution is also bundled inside the Jaeger binary.

**Completion criteria:** ability to explain trade-offs between head and tail sampling, pick a storage policy matching requirements, and prove trace data remains queryable after workload restarts.

## Stage 5 — Deploying Jaeger v2 on Kubernetes

### Architecture Sketch

In Kubernetes, applications typically send OTLP to an OpenTelemetry Collector agent or gateway, which forwards data to Jaeger v2. Applications can send directly to Jaeger if scale and operational needs permit. Choose storage based on durability and query load; never treat ephemeral container filesystems as long-term trace storage.

```mermaid
flowchart TB
    subgraph Cluster[Kubernetes cluster]
      A[Application workloads] -->|OTLP| B[Collector agent or gateway]
      B -->|OTLP| C[Jaeger v2 ingest pipeline]
      C --> D[Storage exporter]
      E[Jaeger Query and UI] --> F[(Storage backend)]
      D --> F
    end
    U[Operator] -->|Queries via internal ingress or port-forward| E
```

The diagram shows one logical deployment topology. Deployment, Service, and replica counts depend on traffic, how Jaeger v2 components are split, and the chosen storage backend. Read sample configurations and deployment guides for your exact version before translating into manifests or Helm values.

### Deployment Steps

1. Create a dedicated telemetry namespace and assign service accounts with least privilege.
2. Configure Jaeger v2 via ConfigMaps or a suitable config management tool; keep passwords, tokens, and certificates in Secrets or a secret manager.
3. Create internal Services for the OTLP receiver and Query API. Expose only genuinely required ports.
4. Point applications or Collector gateways to stable in-cluster Service DNS names.
5. Connect a persistent storage backend; verify TLS, authentication, network policies, and access permissions.
6. Set readiness/liveness probes on endpoints supported by your deployed version. Set resource requests/limits and verify behavior at memory limits.
7. Configure replicas, disruption budgets, and autoscaling based on real load. For stateful pipelines or tail sampling, check affinity and trace distribution rules before scaling replicas.
8. Place the UI behind internal access controls or authentication. Do not expose query endpoints publicly without access control.
9. Run a smoke test from an application pod, then verify the trace appears in the UI.

### What Must Be Confirmed Before Production

- Services send to the right OTLP endpoint, protocol, and TLS mode.
- Service discovery, DNS, NetworkPolicies, and firewalls permit required traffic.
- Jaeger collectors have sufficient CPU, memory, and export throughput for peak traffic.
- Storage has capacity, replication, backups, retention, and alerting.
- Query API enforces access control and query resource limits.
- Sampling configuration retains enough error and critical traces to meet operational goals.
- Configuration changes can be rolled back; version upgrades have been tested on staging.

**Completion criteria:** in-cluster applications emit traces over OTLP, operators locate traces in Jaeger, storage retains data across pod lifecycles, and access controls work as intended.

## Stage 6 — Operations and Diagnosing Data Loss

When traces do not appear, trace the data path stage by stage. Avoid starting by tweaking the UI or raising sampling before knowing where data is lost.

| Stage | Symptom | Priority Checks |
|---|---|---|
| Instrumentation | Missing spans or missing service | Is SDK initialized, does sampler drop spans, is `service.name` right |
| SDK exporter | Spans exist in process yet never leave | Endpoint, protocol, TLS, timeout, retries, batch queue, and flush on shutdown |
| Network | Export timeout or connection refused | DNS, Service, port, NetworkPolicy, firewall, and certificates |
| Receiver | Collector receives no data | Is receiver bound to the right interface, protocol, and port; inspect receiver logs and metrics |
| Processor | Some spans vanish | Filters, sampling, memory limiter, transforms, and dropped-data counters |
| Exporter | Pipeline accepts spans yet fails to write | Backend endpoint, credentials, retry queue, timeouts, and export errors |
| Storage | Writes appear successful yet traces are not found | Index or tenant, retention, write failures, clocks, and query conditions |
| Query/UI | Traces exist in storage yet search results are empty or slow | Time range, service filter, permissions, query latency, and backend health |

### Repeatable Investigation Workflow

1. Record the request timestamp, service, environment, and Trace ID if logged by the application.
2. Check SDK exporter logs and metrics to confirm spans were created and sent.
3. Check Collector/Jaeger receiver metrics, accepted spans, and decode or protocol errors.
4. Check processors for dropped spans, sampling, or memory limits trimming data.
5. Check exporter queues, retries, timeouts, and storage write errors.
6. Query directly by Trace ID or matching service/time range; confirm backend holds data.
7. If data exists yet the UI fails to show it, check the Query API, permissions, and filters.
8. After fixing, send a clearly identifiable test trace and re-verify the entire path.

### Operational Metrics and Signals to Monitor

Monitor collector CPU, memory, restarts, and saturation; accepted spans, exported spans, export errors, retries, queue size, dropped data, and pipeline latency. Monitor storage write latency, query latency, disk capacity, backend errors, and data age. Exact metric names depend on version and component, so inspect the telemetry endpoint and docs of your running build rather than assuming identical metric names everywhere.

Set alerts around meaningful trends and thresholds grounded in real traffic—for example: continuously growing queues, sustained export failures, non-zero dropped spans, storage nearing full, or query latency exceeding targets. A single CPU alert rarely proves trace loss; correlate with signals at downstream stages.

### Incident Drill

In staging, generate a periodic test trace with a recognizable service and operation. Then simulate safe failure modes one by one: misconfigured endpoint, blocked OTLP port, a filter dropping a span group, and temporarily unavailable storage backend. For each scenario, record:

- The first stage detecting the error.
- Logs and metrics confirming the failure.
- Whether data was lost, delayed, or merely unqueryable.
- Remediation steps and how new data was verified flowing again.

Never run destructive storage operations or delete production data for drills. Fault injection tests must stay confined to recoverable environments.

## Capstone Project — From Local Machine to Cluster

Build a small three-service system and complete these milestones:

| Milestone | Task | Deliverable Evidence |
|---|---|---|
| 1. Local | Run Jaeger v2, instrument three services, send OTLP | Successful trace showing all services |
| 2. Analysis | Generate a slow request and a failing request; read timeline and metadata | Notes pinpointing the failing span and bottleneck dependency |
| 3. Pipeline | Add processors and verify impact step by step | Versioned configs with test logs/metrics |
| 4. Sampling | Compare 100% sampling vs. a data-saving policy | Results on retained trace rate and error-finding coverage |
| 5. Storage | Switch to a persistent backend supported by Jaeger v2 | Traces remain queryable after workload restarts |
| 6. Kubernetes | Deploy receiver, query, and storage connectivity in cluster | Smoke test from application pod and UI verification |
| 7. Operations | Simulate an ingestion failure and trace through the pipeline | Runbook with symptoms, evidence, fix, and verification |

Consider the project complete only when someone else can reproduce the deployment from saved configs, send a test trace, and follow the runbook to pinpoint the failing stage. Record Jaeger version, SDK versions, pipeline config, storage backend, sampling policy, and load assumptions for repeatability.

## Suggested Study Schedule

For learners with basic HTTP and container familiarity, the path can span six sessions. Adjust pacing based on experience and application complexity.

| Session | Focus | Outcome |
|---|---|---|
| 1 | Trace/span concepts and local run | Find first trace |
| 2 | Instrumentation, propagation, and trace reading | Analyze cross-service request |
| 3 | Jaeger v2 pipelines and processors | Explain ingestion path |
| 4 | Sampling, storage, and querying | Pick policy suited to test load |
| 5 | Kubernetes and security | Deploy staging environment |
| 6 | Metrics, incidents, and runbooks | Diagnose a controlled ingest fault |

## Principles Before Going to Production

- Pin Jaeger, SDK, and configuration versions; test upgrades on staging first.
- Standardize `service.name`, resource attributes, and context propagation across services.
- Keep sampling consistent per trace and test tail sampling behavior when scaling collectors.
- Use persistent storage with clear retention, backups, and capacity alerts.
- Secure OTLP and Query APIs with TLS, authentication, authorization, and network policies.
- Monitor accepted, exported, and dropped spans, queues, backend errors, and query latency.
- Keep secrets, tokens, and personal data out of span attributes, events, and baggage.
- Maintain synthetic test traces and runbooks to verify the end-to-end data path after every change.

## References

- [Jaeger v2 Documentation](https://www.jaegertracing.io/docs/2.23/) — overview of architecture, configuration, deployment, and Jaeger v2 operations.
- [Jaeger v2 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/) — collector, query, and storage components.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — component and pipeline configuration by release.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/) — instrumentation, SDK, context propagation, and OTLP.
- [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/) — receivers, processors, exporters, extensions, and pipelines.
- [OpenTelemetry Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/) — trace, span, context, links, and sampling APIs.
