# Role of Dependency Aggregation Tools and Version Compatibility Checks

Jaeger displays traces of individual requests, while a service dependency map helps visualize communication relationships across multiple services over a time period. To build that big-picture view, the system needs to aggregate span data into service edges, measure traffic and errors across edges, and ensure telemetry emitters, Collector, Jaeger, storage, and visualization tools are compatible with one another.

No single tool handles all of these tasks alone. Jaeger focuses on storing and querying traces; OpenTelemetry Collector can aggregate service graphs and span metrics; Prometheus stores aggregated metrics; Grafana visualizes relationships and indicators; Kiali provides topology views from service meshes such as Istio. Each tool uses a distinct data source and has its own limitations. It is essential to understand the source generating a dependency graph to avoid treating a map with missing edges as proof that services do not communicate.

This lesson belongs to module **OBSERVABILITY_TRACING_TOOLING_JAEGER**. It covers the role of dependency aggregation tools, how to combine Jaeger with OpenTelemetry Collector and metrics platforms, how to check version compatibility, as well as the diagnostic workflow when a service graph is missing or shows incorrect relationships.

## 1. Traces, Dependency Graphs, and Service Graphs Answer Different Questions

A trace describes a single specific execution. It has a TraceId, spans, parent-child relationships, durations, and error data. A dependency graph aggregates many interactions to represent which service calls which service over a time period.

For example, a checkout flow may produce many different traces:

~~~text
checkout-api
  -> inventory-service
  -> pricing-service
  -> payment-service
  -> order-db
~~~

From many traces, an aggregation tool can create edges:

- checkout-api → inventory-service
- checkout-api → pricing-service
- checkout-api → payment-service
- checkout-api → order-db

On each edge, request count, error count, and latency distribution can be aggregated. This map shows the communication structure observed in the selected time period; it does not describe every possible relationship existing in source code or network configuration.

| View | Primary Data | Question |
|---|---|---|
| Trace | Spans of a request or operation | Why was a specific request slow or failing? |
| Service dependency graph | Edges between services inferred from telemetry | Which service is calling which service? |
| Service graph metrics | Request count, error count, latency by service pair | What is the traffic volume and quality between two services? |
| Service mesh topology | Proxies, workloads, routes, and policies in the mesh | Where is traffic routed and under which policies? |
| Source/config dependency | Declarations in code, deployments, or service catalog | What dependencies is the system expected to have? |

Do not confuse an observed dependency graph with a declared dependency graph. A service may exist in the architecture yet have no traffic during the viewed time range. An edge may disappear due to sampling, missing instrumentation, or unpaired spans, even while network connectivity remains active.

## 2. Role of Each Tool

### 2.1. Jaeger v2: Trace Investigation and Span Querying

Jaeger v2 ingests traces via OTLP, runs processing pipelines, stores data, and provides querying through Jaeger UI. Operators use Jaeger to:

- Search traces by service, operation, and time.
- Open spans to inspect attributes, events, status, and Resource.
- Read parent-child relationships between operations.
- Pinpoint the dependency causing errors or high latency in a request.
- Cross-reference service name, version, instance, and environment.

Jaeger is where individual traces are investigated in detail. A service graph might indicate `payment-service` has an elevated error rate, while a trace reveals the specific request failed on a span calling the payment gateway or querying the database.

Distinguish Jaeger's trace querying function from service graph metrics generation. Jaeger UI or dependency storage only displays dependency data when the deployment version and configuration provide an appropriate data source. Do not assume every span sent to Jaeger will automatically produce a complete service graph.

### 2.2. OpenTelemetry Collector Servicegraph Connector

The servicegraph connector in OpenTelemetry Collector Contrib aggregates spans to generate metrics about relationships between services. The connector pairs matching spans, usually based on client/server pairs sharing a trace, and emits metrics representing edges between services.

Categories of information that can be aggregated include:

- Request count between source service and target service.
- Failed request count.
- Communication latency histograms.
- Additional dimensions configured and supported by the connector version.

The servicegraph connector is a tool for generating service graph metrics. It does not replace a trace backend and does not by itself provide full span details for investigation. Metrics are exported to a metrics system such as Prometheus, and can then be visualized with Grafana.

The connector typically resides in the Collector Contrib distribution. Do not assume the Jaeger v2 image bundles every Contrib connector. If the Jaeger binary does not package `servicegraph`, run a separate Collector Contrib in front of Jaeger.

### 2.3. Span Metrics Connector

The span metrics connector aggregates metrics from spans, typically along dimensions such as service, operation, span kind, and status. It is useful for producing RED (Rate, Errors, Duration) metrics per operation.

Key differences:

- **Servicegraph connector** builds inter-service relationships from communication spans.
- **Spanmetrics connector** aggregates statistics by span/operation.
- Both can produce metrics from a trace pipeline, yet do not share the same purpose or schema.

If you only need to know how many requests `checkout-api` handles and which operation's latency increased, span metrics may suffice. If you need to see `checkout-api` calling `payment-service` or `inventory-service`, you need a service graph or another dependency source.

### 2.4. Prometheus and Grafana

Prometheus scrapes and stores metrics exported by the Collector. Grafana queries metrics to build dashboards, charts, tables, or Node Graphs.

A service graph dashboard can depict:

- Nodes as services.
- Edges as calling relationships between two services.
- Edge thickness or labels representing request rate.
- Color or labels representing error rate or latency.
- Filters by namespace, cluster, environment, or time range.

Grafana does not automatically infer service relationships simply from having a Jaeger datasource. It requires a metrics/service graph source and corresponding queries. Rendering a Node Graph depends on the query schema and panel configuration.

### 2.5. Kiali and Service Mesh

Kiali provides topology views for service meshes like Istio, including workloads, services, traffic, health, and policies. It is useful for inspecting traffic passing through proxies, mTLS, routes, or workloads in the mesh.

Kiali and Jaeger complement each other:

- Kiali answers questions about topology and traffic at the mesh layer.
- Jaeger answers questions about timing and span relationships inside individual requests.
- Collector `servicegraph` generates dependency metrics from traces, which can build graphs independently of a service mesh.

Kiali is not a trace storage backend, and a mesh-derived service graph does not necessarily match a dependency graph inferred from spans. A request may be routed or retried by proxies differently from the function-call model shown by traces.

### 2.6. Legacy Tools and Dependency Aggregation

Some earlier-generation Jaeger deployments use external jobs, such as the Spark dependency job, to aggregate traces into dependency records for the UI. That is an approach tied to the legacy Jaeger ecosystem. When operating Jaeger v2, verify version-specific documentation, storage interfaces, and supported dependency pipelines before reusing old jobs or schemas.

Do not take a Jaeger v1 dependency job configuration and apply it directly to Jaeger v2. Component names, storage APIs, configurations, and deployment methods may differ.

## 3. What Data Is Needed to Aggregate Service Relationships?

A service graph is only accurate when telemetry contains enough information to identify the source service, target service, and communication relationship.

### 3.1. SpanKind and Client/Server Relationships

For an HTTP call from `checkout-api` to `payment-service`, instrumentation usually creates:

- A CLIENT span in `checkout-api`.
- A SERVER span in `payment-service`.

Both spans need to be linked by TraceId and context propagation. The client span describes the outbound call; the server span describes the incoming request. The connector can pair them to create the edge `checkout-api → payment-service`.

If the server span is missing, the client span can still show an outbound call, though the connector may lack enough information to form a complete pair. If the client span is missing, the server span may appear without identifying the caller.

### 3.2. `service.name` Must Be Stable

The **service.name** resource attribute is a key identifier for grouping spans by service. Multiple replicas of the same service should use the same `service.name`; instances are distinguished using **service.instance.id**, pod name, or corresponding metadata.

For example:

~~~text
Resource of pod A:
  service.name = checkout-api
  service.instance.id = checkout-api-7f8d9c-a

Resource of pod B:
  service.name = checkout-api
  service.instance.id = checkout-api-7f8d9c-b
~~~

If `service.name` is derived from the pod name, the graph may create a separate node per replica. Topology then becomes fragmented and hard to read.

### 3.3. Peer-Identifying Attributes

The client span needs information to identify the destination, such as **server.address**, **server.port**, or peer attributes per Semantic Conventions and instrumentation version. The server span needs a Resource identifying the service processing the request.

Do not rely on a single custom attribute if services use different key names. Standardize semantic conventions and verify the list of peer attributes supported by the running `servicegraph` connector version.

### 3.4. Context Propagation

Trace context must be propagated across HTTP, gRPC, or message brokers. If the target service starts a new trace because it cannot extract context, the connector may fail to pair client/server as expected.

Check **traceparent**, W3C Trace Context, or the corresponding propagator across boundaries. Do not manually concatenate TraceIds in business code.

### 3.5. Sampling and Incomplete Traces

If SDK head sampling drops a trace, the connector never receives those spans. If only one side of a call is exported, the service graph may miss edges or lose partial metrics. Tail sampling can also drop traces before or after the connector receives spans, depending on pipeline ordering.

If the goal is for service graph metrics to reflect traffic close to total volume, consider placing the `servicegraph` connector in a processing branch prior to the tail-sampling decision or using a separate telemetry pipeline. This increases the number of spans the Collector must process. Real request counts cannot be inferred from sampled trace metrics without knowing the sampling probability and sampling policy.

## 4. Reference Architecture: Jaeger, Collector, Prometheus, and Grafana

An architecture can send the same trace data to Jaeger for investigation and to the `servicegraph` connector for metrics aggregation:

~~~mermaid
flowchart LR
    A["Application SDKs"] -->|"OTLP"| C["OpenTelemetry Collector Contrib"]
    subgraph C["Collector pipeline"]
        R["OTLP receiver"]
        B["Batch / enrichment"]
        SG["Servicegraph connector"]
        EX["OTLP exporter"]
        PM["Prometheus exporter"]
        R --> B
        B --> SG
        B --> EX
        SG --> PM
    end
    EX -->|"OTLP"| J["Jaeger v2"]
    PM -->|"Scrape"| P["Prometheus"]
    P --> G["Grafana service graph"]
    J --> Q["Jaeger UI / trace analysis"]
~~~

In actual deployments, a connector is a pipeline component and its configuration is declared as an exporter of the traces pipeline and a receiver of the metrics pipeline. Verify the exact schema for the running Collector Contrib version.

### 4.1. Illustrative Collector Configuration

The example below illustrates pipeline structure. Verify components, exporter names, and `servicegraph` options against the exact Collector Contrib version before applying:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

connectors:
  servicegraph:
    metrics_flush_interval: 15s
    store:
      ttl: 2s
      max_items: 1000

exporters:
  otlp/jaeger:
    endpoint: jaeger.observability.svc.cluster.local:4317
    tls:
      insecure: true

  prometheus:
    endpoint: 0.0.0.0:8889

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/jaeger, servicegraph]

    metrics:
      receivers: [servicegraph]
      exporters: [prometheus]
~~~

Explanation:

- OTLP receiver ingests spans from applications.
- Batch processor batches spans before forwarding.
- Jaeger exporter sends traces to Jaeger v2.
- Servicegraph connector analyzes communication spans and emits metrics.
- Prometheus exporter opens an endpoint for Prometheus to scrape metrics.

**store.ttl** and **store.max_items** control retention time and capacity limits for span pairs waiting to be matched. Values that are too low can prevent late-arriving spans from being paired; values that are too high or large can increase memory usage. Tune based on delay between client/server spans, trace rate, and Collector resources.

This configuration is a starter example, not a complete production configuration. It does not yet include TLS/mTLS, authentication, memory limiter, retry, persistent queue, Kubernetes metadata enrichment, or tail sampling. In production, add those components per requirements and operational capacity. Do not use **insecure: true** for connections over untrusted networks.

### 4.2. Prometheus Scrape Configuration

Prometheus needs to scrape the metrics endpoint exposed by the Collector. Example scrape configuration:

~~~yaml
scrape_configs:
  - job_name: otel-servicegraph
    static_configs:
      - targets:
          - otel-collector.observability.svc.cluster.local:8889
~~~

In Kubernetes, ServiceMonitor or PodMonitor can be used if Prometheus Operator is deployed. When using ServiceMonitor, ensure Service selectors, port names, namespace selectors, and RBAC match Prometheus Operator configuration.

### 4.3. Using Grafana to Build the Graph

After Prometheus scrapes successfully:

1. Add the Prometheus datasource in Grafana.
2. Inspect metrics emitted by the `servicegraph` connector.
3. Identify labels representing the client service and server service.
4. Select request count, error count, or latency histogram metrics.
5. Use a Node Graph panel or corresponding dashboard to visualize nodes and edges.
6. Add filters for cluster, namespace, environment, and time range.
7. Cross-reference suspicious edges with traces in Jaeger.

Metric names and labels can change across connector versions or configurations. Do not copy dashboard queries from another version without checking actual metrics at the Prometheus endpoint.

## 5. When to Use servicegraph, spanmetrics, Jaeger UI, or Kiali?

| Need | Suitable Tool | Why |
|---|---|---|
| View a specific request across services | Jaeger UI | Has TraceId, span tree, events, attributes, and status |
| Create service-to-service edges from traces | Servicegraph connector | Pairs communication spans and aggregates relationships |
| Count requests, errors, and latency by operation | Spanmetrics connector | Aggregates metrics from spans by dimension |
| Dashboards and metric alerting | Prometheus + Grafana | Stores time series, queries, and visualizes |
| View traffic, routes, and policies in Istio | Kiali | Uses service mesh telemetry and topology |
| Check declared dependencies | Service catalog, manifests, code, or architecture diagrams | Shows intended relationships, even without traffic |
| Read legacy Jaeger dependency workflow | Version-matched legacy docs | Only use when deployment still relies on older mechanisms |

An effective investigation workflow usually combines graphs and traces:

1. Use the graph to find edges with elevated error rate or latency.
2. Select the source/target service pair and time period.
3. Open Jaeger and search for related traces in the same time period.
4. Identify the client/server spans and failing operation.
5. Compare Resources to see which version or replica is affected.
6. Cross-reference metrics and logs to determine prevalence.

Graphs help narrow scope; traces explain individual requests. Do not use graph metrics as a substitute for detailed span data.

## 6. Checking Version Compatibility Layer by Layer

An observability system typically consists of multiple components with independent release cycles. Jaeger v2 accepting OTLP does not mean every Collector, connector, SDK, storage, and dashboard version is automatically compatible.

### 6.1. Jaeger v2 and Configuration

Verify:

- Whether running Jaeger v2 or an older Jaeger v1 deployment.
- Actual image and binary versions.
- Configuration file structure for the exact release.
- Which receivers, processors, exporters, and extensions exist in the Jaeger distribution.
- Storage backends supported by that release.
- Whether Query/UI and dependency capabilities are enabled.

Do not copy Jaeger v1 flags, YAML, or component names into Jaeger v2 without checking the migration guide. Jaeger v2 is based on the OpenTelemetry Collector, but that does not equate to a full Collector Contrib build.

### 6.2. OpenTelemetry Collector and Connectors

Verify:

- Whether using Collector core, contrib, or a custom distribution.
- Whether `servicegraph` and `spanmetrics` connectors are packaged in the binary.
- Whether component names and configuration schemas match the release.
- Whether receivers/exporters in use are supported.
- Whether the metrics exporter and Prometheus scrape endpoint work.
- Whether pipeline ordering aligns with sampling and enrichment.

A syntactically valid configuration can still fail to start if the binary lacks a component. Verify the distribution's component list or startup logs, then validate the configuration using the validation tool provided by that exact Collector version if available.

### 6.3. OpenTelemetry SDK, Agent, and Semantic Conventions

Applications may use a Java agent, Spring Boot starter, or direct SDK. Verify:

- SDK/agent/starter version.
- OTLP exporter and protocol.
- W3C Trace Context or enabled propagators.
- Semantic Conventions emitted by instrumentation.
- Resource attribute names such as `service.name` and `service.version`.
- Whether client/server instrumentation creates required span kinds and peer attributes.

An older SDK may emit attributes under older conventions; a newer connector may expect different keys or peer identification methods. When upgrading, read migration notes and inspect real traces before changing dashboard queries.

### 6.4. Storage Backend and Query

Jaeger storage can use different backends depending on deployment and release. Check the compatibility matrix of the exact Jaeger version with Elasticsearch, OpenSearch, Cassandra, or the chosen backend.

Points to confirm:

- Backend version is supported by the Jaeger release.
- Index/template or schema migrations have been applied.
- Authentication and TLS are compatible.
- Retention/TTL does not delete data before the analysis timeframe.
- Query extension can read the written data properly.
- Dependency data, if used, is written to the storage and query path used by the UI.

Do not upgrade the storage backend independently while ignoring Jaeger compatibility requirements. Back up before migration and test restore in a staging environment.

### 6.5. Kubernetes, Helm Chart, and Operator

Verify independently:

- Kubernetes cluster version.
- Helm chart version.
- Jaeger image version.
- Operator version if used.
- CRD schema and API version.
- ConfigMap/Secret structure.
- Service ports, ingress, NetworkPolicy, and security context.

The Helm chart version and application image version are two different things. A new chart can change default values or resource names; a new image can require a new config schema. Do not look solely at image tags to conclude deployment compatibility.

### 6.6. Grafana, Prometheus, and Dashboards

Verify:

- Prometheus version and scrape configuration.
- Grafana version and Node Graph panel capabilities.
- Metric names and labels emitted by the connector.
- Whether dashboard queries match the running metrics schema.
- Whether recording rules and alert rules reference renamed labels.

A dashboard failing to render edges may be due to wrong query labels or unscraped metrics, not necessarily trace ingestion failure.

## 7. Version Check Workflow Before Upgrading

Create a deployed version matrix and update it on every release:

| Component | Information to Record | How to Verify |
|---|---|---|
| Jaeger | Image tag/digest, binary version | Deployment manifest, container image metadata, startup logs |
| Collector | Distribution, version, component list | Image tag, startup logs, CLI component listing |
| SDK/agent | Version and language | Dependency tree, agent startup logs |
| Storage | Engine and version | Deployment/database metadata |
| Kubernetes | Cluster version | `kubectl version` |
| Helm | Chart version and app version | `helm list`, `helm show chart` |
| Prometheus | Version, scrape jobs | Runtime info and targets page |
| Grafana | Version, datasources, and dashboards | UI/About or deployment metadata |

Execution steps:

1. Record current versions and image digests of each component.
2. Read release notes and compatibility notes of the target version.
3. Check breaking changes for config, storage schema, semantic conventions, and connectors.
4. Update the staging environment with the same configuration and representative data.
5. Send a test workload involving at least two services and multiple requests.
6. Confirm Jaeger finds traces, `servicegraph` connector produces metrics, and Prometheus scrapes successfully.
7. Verify dashboards, labels, error rates, and latency.
8. Test rollout, restarts, and reverting to the old configuration.
9. Promote to production only after having a rollback plan and confirming no unexpected data loss.

### 7.1. Commonly Used Inspection Commands

In container environments:

~~~bash
docker image inspect cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
docker image inspect otel/opentelemetry-collector-contrib:0.120.0
~~~

In Kubernetes:

~~~bash
kubectl version
kubectl get deployments -n observability -o wide
kubectl get pods -n observability -o wide
kubectl describe deployment jaeger -n observability
kubectl describe deployment otel-collector -n observability
~~~

With Helm:

~~~bash
helm list -n observability
helm get values otel-collector -n observability
helm show chart open-telemetry/opentelemetry-collector
~~~

For Java applications, inspect the dependency tree with Maven or Gradle to determine the actual resolved versions of OpenTelemetry SDK and instrumentation. Do not look only at versions declared in build files; dependency management can override final versions.

These commands only gather deployment info. Compatibility conclusions must rely on release notes, versioned docs, and integration tests; compatibility cannot be determined solely from all pods being Running.

## 8. Diagnosing Missing or Incorrect Service Graphs

| Symptom | Possible Cause | How to Check |
|---|---|---|
| No service nodes | Missing spans, wrong `service.name`, or metrics not scraped | Check Resource, Collector receiver, and Prometheus targets |
| Nodes exist but edges are missing | Missing client/server spans or pairing failed | Check SpanKind, TraceId, and peer attributes |
| Edges have strange service names | Inconsistent `service.name` or wrong peer metadata | Compare Resource and client destination attributes |
| Request count lower than actual | Head sampling, missing spans, or connector drops | Check sampling rate, accepted/refused spans, and connector metrics |
| Abnormal edge latency | Late-arriving spans, clock skew, or mismatched client/server pair | Check timestamps, context, and clock synchronization |
| Edges appear then disappear | Mismatched time range, flush interval, or store TTL | Check dashboard time range and connector configuration |
| Metrics exist but Grafana does not draw graph | Queries or labels do not match panel schema | Check Prometheus queries and Node Graph fields |
| Jaeger has traces but graph has no edges | Servicegraph connector did not receive spans or metrics pipeline failed | Check connector and metrics exporter |
| Kiali has edges but no traces exist | Mesh telemetry exists, but tracing is off or sampling drops traces | Check Istio tracing, propagation, and SDK/exporter |
| Graph empty after upgrade | Component dropped from distribution or config schema changed | Check startup logs, component list, and release notes |

### 8.1. Checking Data Stage by Stage

When an edge `checkout-api → payment-service` disappears, walk the chain:

1. Does `checkout-api` create a CLIENT span?
2. Does the CLIENT span have the right `service.name` and peer/destination attribute?
3. Does `payment-service` create a SERVER span?
4. Is trace context propagated and extracted properly?
5. Does sampling retain spans on both sides?
6. Does the Collector receive both spans?
7. Does the servicegraph connector pair them and emit metrics?
8. Does Prometheus scrape the metrics?
9. Do Grafana queries read the right labels?

If Jaeger still has complete traces yet the graph misses edges, focus on the connector, metrics pipeline, and dashboards. If Jaeger is also missing spans, go back to SDK instrumentation, context propagation, sampling, and OTLP export.

### 8.2. Checking Timing and Span Pairing

The service graph connector usually needs to pair client/server spans by trace context. Clock skew between hosts or pods can make timelines confusing; late-arriving spans or missing one side also affect pairing results.

Synchronize node clocks using platform time mechanisms, monitor timestamps, and review **store.ttl** against actual latency distributions. A TTL that is too short misses pairing opportunities; a TTL that is too long increases items waiting in memory.

### 8.3. Checking Sampling and Figures

If head sampling keeps 10% of traces, service graph metrics generated from those traces do not automatically represent 100% of traffic. If sampling policies differ by service or route, edges between services may be reduced unevenly.

Tail sampling prioritizing error or slow traces also creates biased metrics if the connector only sees the trace subset selected by outcome. For system-wide request rates and error rates, prefer directly instrumented metrics or service graphs built from data with a known sampling policy. Do not multiply by a single sampling factor on data where trace retention policies vary by condition.

## 9. Practice: Building and Verifying a Service Dependency Graph

### Step 1: Standardize Service Identity

Configure stable `service.name` for at least two services, e.g., `checkout-api` and `payment-service`. Set `service.version` and `deployment.environment.name` so versions and environments can be distinguished.

### Step 2: Enable Instrumentation on Both Sides

Ensure `checkout-api` creates a CLIENT span when calling `payment-service` and `payment-service` creates a SERVER span when receiving requests. Verify W3C Trace Context is injected/extracted.

### Step 3: Send Traces Through the Collector

Configure the OTLP receiver and traces pipeline. If using the servicegraph connector, confirm the Collector Contrib image includes the connector and the traces pipeline exports to the connector.

### Step 4: Export Traces to Jaeger

Add an OTLP exporter to Jaeger v2. Open Jaeger UI and confirm traces have both client and server spans. If a trace misses one side, do not evaluate the graph yet.

### Step 5: Export Service Graph Metrics

Connect the `servicegraph` connector to the metrics pipeline and Prometheus exporter. Confirm the metrics endpoint returns data; then check that Prometheus targets are UP.

### Step 6: Build the Graph in Grafana

Create a Node Graph panel from `servicegraph` metrics. Verify nodes, source/destination labels, request rate, and error/latency metrics. Only use queries matching the actual schema of the connector.

### Step 7: Cross-Reference Graph with Traces

Select an edge on the graph, note source/target services and time range, then open traces in Jaeger. Confirm corresponding client/server spans and examine which span contributes latency or errors.

### Step 8: Upgrade Testing

In staging, upgrade one component at a time according to compatibility notes. After each upgrade, check startup logs, component availability, trace ingestion, metrics, and dashboards. Keep old image digests and configurations for rollback.

## 10. Operational and Change Management Principles

- Record versions of Jaeger, Collector distribution, connectors, SDKs, storage, Prometheus, Grafana, and Helm charts.
- Pin image tags and digests in production; avoid using **latest**.
- Verify the Collector's component list before deploying configurations with new connectors.
- Version-control configurations and review schema changes before rollout.
- Standardize `service.name`, `service.version`, and Resource attributes.
- Ensure consistent client/server instrumentation and context propagation.
- Track sampling policies to interpret service graph metrics accurately.
- Do not use graphs to replace detailed trace investigation.
- Do not treat Kiali graphs, `servicegraph` metrics, and Jaeger dependency data as the same source.
- Test compatibility in staging and prepare rollback before upgrading.
- Verify storage retention and backups when changing Jaeger or backends.
- Monitor connector buffers, dropped spans, Prometheus scrape errors, and query/dashboard failures.

## 11. Completion Checklist

- [ ] Distinguished traces, dependency graphs, and service graph metrics.
- [ ] Understood the roles of Jaeger v2, servicegraph connector, and spanmetrics connector.
- [ ] Understood the roles of Prometheus/Grafana and Kiali.
- [ ] Did not confuse trace-based service graphs with service mesh topology.
- [ ] `service.name` is stable across replicas.
- [ ] Client/server spans have proper SpanKind and context propagation.
- [ ] Peer attributes match the servicegraph connector version.
- [ ] Confirmed the connector exists in the Collector distribution.
- [ ] Traces pipeline sends data to both Jaeger and the servicegraph connector.
- [ ] Metrics pipeline exports metrics to Prometheus.
- [ ] Grafana queries match labels and Node Graph schema.
- [ ] Evaluated the impact of head/tail sampling on graph metrics.
- [ ] Checked TTL, buffers, and late-arriving spans.
- [ ] Recorded versions of Jaeger, Collector, SDKs, storage, and dashboards.
- [ ] Checked release notes and compatibility notes before upgrading.
- [ ] Tested end-to-end in staging and prepared rollback.
- [ ] Cross-referenced suspicious graph edges with detailed traces in Jaeger.

## References

- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry Collector Contrib — Service Graph Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/servicegraphconnector)
- [OpenTelemetry Collector Contrib — Span Metrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector)
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/)
- [OpenTelemetry — Trace Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Grafana — Node Graph visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/node-graph/)
- [Kiali — Documentation](https://kiali.io/docs/)
