# Direct SDK Export vs. Exporting via OpenTelemetry Collector

Jaeger v2 ingests traces via OTLP. Applications can send telemetry directly from the OpenTelemetry SDK to Jaeger's OTLP receiver, or send it first to an OpenTelemetry Collector, which then forwards traces to Jaeger. Both approaches use the same OpenTelemetry data model; the difference lies in where intermediate processing happens, how pipelines are managed, buffering capability, and the degree of centralized control.

Direct export keeps the architecture lean and eliminates a network hop. Exporting via a Collector adds an independent ingestion tier for batching, memory limiting, retries, Resource enrichment, sampling, or data routing. The right choice depends on system scale, operational requirements, and whether adding another component in the telemetry path is acceptable.

This lesson belongs to the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module: Jaeger v2 is a distributed tracing backend that receives traces via OpenTelemetry/OTLP and manages ingestion, processing, storage, and query pipelines. This lesson focuses on the two models for getting traces from applications into Jaeger and how to choose, configure, and monitor them.

## 1. Two Trace Ingestion Models

### 1.1. Direct Export from SDK to Jaeger

In the direct model, the OpenTelemetry SDK in each application exports spans over OTLP to the Jaeger receiver. Jaeger v2 ingests spans in its traces pipeline, executes configured processors, and writes data to storage.

~~~mermaid
flowchart LR
    A["Service A<br/>OpenTelemetry SDK"] -->|"OTLP"| J
    B["Service B<br/>OpenTelemetry SDK"] -->|"OTLP"| J
    C["Service C<br/>OpenTelemetry SDK"] -->|"OTLP"| J
    subgraph J["Jaeger v2"]
        R["OTLP receiver"]
        P["Traces processors"]
        E["Storage exporter"]
        S[("Trace storage")]
        Q["Query API / UI"]
        R --> P --> E --> S --> Q
    end
~~~

This flow involves minimal components:

1. The application creates spans and attaches Resource and instrumentation scope.
2. The SDK applies local samplers and span processors.
3. The OTLP exporter sends spans directly to Jaeger.
4. Jaeger runs its trace ingestion pipeline and writes to storage.
5. The Query service serves the Jaeger UI.

This model is convenient for local development, demos, testing, or small systems with few services and a single trace ingestion point. Ensure every application knows the Jaeger endpoint and maintains consistent exporter, protocol, TLS, and sampling configurations.

### 1.2. Exporting via OpenTelemetry Collector

In the Collector model, the SDK sends OTLP to a Collector. The Collector receives, processes, and forwards data to Jaeger:

~~~mermaid
flowchart LR
    A["Service A<br/>OpenTelemetry SDK"] -->|"OTLP"| C
    B["Service B<br/>OpenTelemetry SDK"] -->|"OTLP"| C
    D["Service C<br/>OpenTelemetry SDK"] -->|"OTLP"| C
    subgraph C["OpenTelemetry Collector"]
        R["OTLP receiver"]
        P["Memory limiter / batch / sampling"]
        X["OTLP exporter"]
        R --> P --> X
    end
    C -->|"OTLP"| J
    subgraph J["Jaeger v2"]
        JR["OTLP receiver"]
        JP["Trace pipeline"]
        ST[("Storage")]
        UI["Query API / UI"]
        JR --> JP --> ST --> UI
    end
~~~

This flow introduces an extra hop:

1. The SDK creates spans and sends them to the Collector endpoint.
2. The Collector ingests OTLP via its receiver.
3. Processors handle batching, memory limiting, metadata enrichment, or sampling per configuration.
4. The Collector's exporter sends traces to Jaeger's OTLP receiver.
5. Jaeger further processes and stores traces according to its own pipeline.

The Collector does not replace Jaeger. The Collector is a general-purpose telemetry collection and processing layer; Jaeger is the trace storage and query backend. The Collector can forward data to one or more OTLP-compatible backends, while Jaeger handles storing and visualizing traces.

Jaeger v2 itself is built on the OpenTelemetry Collector. Therefore, "sending via a Collector" in this article refers to an independent Collector placed in front of Jaeger as a dedicated collection tier; it is not Jaeger's internal receiver. [Jaeger v2 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/).

## 2. Comparing the Two Models

| Criterion | SDK Direct to Jaeger | SDK via Collector |
|---|---|---|
| Network hops | Fewer | Adds one hop from app to Collector |
| App configuration | Every app needs Jaeger's endpoint | Apps only need the Collector endpoint |
| Pipeline management | Mostly in SDK and Jaeger | Adds a centralized pipeline at the Collector |
| Batching and memory limits | Handled by SDK and Jaeger pipeline | Collector can batch and limit memory before Jaeger |
| Retries on temporary Jaeger failure | Depends on exporter/SDK queue | Collector can retry and use a sending queue |
| Metadata enrichment | Done in SDK or Jaeger pipeline | Can use Collector resource detection and processors |
| Tail sampling | Can be placed in a suitable Collector pipeline | Collector is the standard place to gather spans and decide |
| Multiple backends | Each SDK must configure separate exporters | Collector can fan out to multiple exporters |
| Operations | Fewer components, easy to start | Additional component requiring monitoring and capacity management |
| Best suited for | Local, demos, small systems | Many services, multi-cluster setups, centralized policies, high traffic |

No single choice fits every system. If you only need to send traces from one application to Jaeger in a development environment, direct export is usually sufficient. If you run many services and want to modify sampling or backend endpoints without redeploying every application, the Collector provides a centralized control point.

Note that a Collector does not automatically guarantee zero data loss. If the Collector runs out of memory, fills its queues, gets killed, or if storage remains unavailable longer than the retry window, traces can still be dropped. The effectiveness of a Collector depends on proper configuration of queues, retries, persistent storage, resources, and monitoring.

## 3. Model A: Configuring Direct SDK Export

By default, Jaeger v2 opens OTLP/gRPC on port 4317 and OTLP/HTTP on port 4318 when using the standard all-in-one startup configuration. Actual ports and receivers must match the deployed Jaeger configuration.

### 3.1. Sending via OTLP/HTTP

Example with the application and Jaeger running on the same Docker network:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4318
OTEL_TRACES_EXPORTER=otlp
~~~

With OTLP/HTTP, the SDK uses the default signal path, usually **/v1/traces**, when configuring the shared endpoint via OTEL_EXPORTER_OTLP_ENDPOINT. Some SDKs support a dedicated trace endpoint via OTEL_EXPORTER_OTLP_TRACES_ENDPOINT; when doing so, follow that SDK's URL construction rules.

### 3.2. Sending via OTLP/gRPC

Example:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4317
OTEL_TRACES_EXPORTER=otlp
~~~

Some SDKs accept gRPC endpoints without a scheme or represent TLS settings separately. Refer to your language SDK's documentation. Do not pass an HTTP endpoint to a gRPC exporter or vice versa.

### 3.3. Sending from Kubernetes

If Jaeger runs in the observability namespace and is exposed via a Service named jaeger, applications can use internal DNS:

~~~yaml
env:
  - name: OTEL_SERVICE_NAME
    value: checkout-api
  - name: OTEL_TRACES_EXPORTER
    value: otlp
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: http/protobuf
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://jaeger.observability.svc.cluster.local:4318
~~~

The advantage is that applications send directly to the Jaeger Service. The drawback is that every application must know Jaeger's endpoint and be reconfigured whenever endpoints or topologies change. If Jaeger has only a single receiver endpoint, ingestion load from all services concentrates there as well.

## 4. Model B: Placing a Collector Between the SDK and Jaeger

In this model, applications only need to know the Collector address. The Collector handles forwarding telemetry to Jaeger.

### 4.1. Minimal OTLP Pipeline Configuration

The Collector configuration file can use an OTLP receiver, memory limiter, batch processor, and OTLP exporter:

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
    spike_limit_mib: 128
  batch:
    timeout: 1s
    send_batch_size: 1024

exporters:
  otlp/jaeger:
    endpoint: jaeger.observability.svc.cluster.local:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/jaeger]
~~~

Purpose of each section:

- **receivers.otlp:** opens OTLP/gRPC and OTLP/HTTP ports for applications to send traces.
- **memory_limiter:** monitors memory usage and refuses data as usage nears the limit to prevent Collector OOM.
- **batch:** groups spans into batches before export, reducing request counts and communication overhead.
- **otlp/jaeger:** exports spans over OTLP/gRPC to the Jaeger receiver.
- **service.pipelines.traces:** wires the receiver, processors, and exporter into the trace pipeline.

Each component must exist in the Collector distribution in use. If running OpenTelemetry Collector core instead of contrib or a custom distribution, confirm that the required exporters, processors, and receivers are included. Memory values in the example are illustrative; adjust them to container limits and actual load.

### 4.2. Configuring Applications to Send to the Collector

When the application runs in the same cluster and the Collector has a Service named otel-collector in the observability namespace:

~~~yaml
env:
  - name: OTEL_SERVICE_NAME
    value: checkout-api
  - name: OTEL_TRACES_EXPORTER
    value: otlp
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: grpc
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://otel-collector.observability.svc.cluster.local:4317
~~~

If the Collector and application run in the same pod, the application can send to localhost:4317 when the Collector receiver binds to loopback or an appropriate address in the pod network namespace. If the Collector runs as a DaemonSet, applications can send to the node-local endpoint exposed by the cluster network model. Do not use localhost to point to a Collector Deployment running in a separate pod.

### 4.3. Example Deployment and Service for the Collector

Simple Kubernetes example for a gateway Collector:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: otel-collector
  namespace: observability
spec:
  replicas: 2
  selector:
    matchLabels:
      app: otel-collector
  template:
    metadata:
      labels:
        app: otel-collector
    spec:
      containers:
        - name: collector
          image: otel/opentelemetry-collector-contrib:0.120.0
          args:
            - --config=/etc/otelcol/config.yaml
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: otlp-http
              containerPort: 4318
          volumeMounts:
            - name: config
              mountPath: /etc/otelcol
              readOnly: true
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 768Mi
      volumes:
        - name: config
          configMap:
            name: otel-collector-config
---
apiVersion: v1
kind: Service
metadata:
  name: otel-collector
  namespace: observability
spec:
  type: ClusterIP
  selector:
    app: otel-collector
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: otlp-grpc
    - name: otlp-http
      port: 4318
      targetPort: otlp-http
~~~

This example assumes ConfigMap **otel-collector-config** already holds the **config.yaml** file with the pipeline shown earlier. Pin the image tag to a tested version; do not auto-upgrade Collectors in production without verifying configuration and component compatibility. Two replicas demonstrate receiving traffic through a Service; they must share identical configurations and sufficient resources. With tail sampling, routing spans of the same trace to the same Collector instance usually requires TraceId-aware load balancing or a dedicated gateway layer.

## 5. Additional Capabilities Provided by the Collector

### 5.1. Batching and Overhead Reduction

When SDKs send many small requests, the Collector can buffer spans over a time window or up to a count threshold. Batching reduces exporter calls and helps the backend ingest data more efficiently.

Batching does not increase storage capacity and is not a persistence mechanism. If the Collector stops abruptly, batches held in RAM can be lost. Choosing batch timeout and size requires balancing throughput, latency, and memory footprint.

### 5.2. Retries and Sending Queues

When Jaeger is temporarily unable to receive data, the Collector exporter can retry per configured policy. A sending queue decouples ingestion rate from backend export rate. When the queue fills, the Collector can refuse or drop data depending on configuration and exporter behavior.

Example queue/retry configuration for an OTLP exporter:

~~~yaml
exporters:
  otlp/jaeger:
    endpoint: jaeger.observability.svc.cluster.local:4317
    tls:
      insecure: true
    sending_queue:
      enabled: true
      queue_size: 5000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 5m
~~~

Verify this example configuration against the running Collector version. Default queues typically reside in memory; if the Collector restarts, queued data can be lost. Some exporters support persistent storage queues via storage extensions, requiring dedicated extension and volume configuration. Never treat in-RAM retries as a durable delivery guarantee.

If Jaeger remains unavailable longer than max_elapsed_time or if the queue fills up, traces can still be dropped. Monitor exporter send failures, queue size/capacity, retry counts, and dropped items to catch these conditions.

### 5.3. Resource and Metadata Enrichment

The Collector can add or normalize Resource attributes via processors or detectors, such as Kubernetes, cluster, namespace, and environment details. This avoids duplicating identical manual configuration across every application.

Avoid overwriting identifying attributes emitted by the SDK without clear rules. In particular, service.name should be set consistently by applications; pod metadata can be added by the Kubernetes Attributes Processor when the Collector accurately identifies the source pod.

### 5.4. Sampling

Head sampling typically happens in the SDK before spans leave the application. The Collector cannot recover spans already dropped by the SDK.

Tail sampling inspects a trace after receiving multiple spans, making the Collector a natural place to run it. To decide across a whole trace, ensure all spans sharing a TraceId are routed to the same collector instance or a dedicated tail-sampling tier. If spans scatter across instances, policies may evaluate incomplete trace data.

Tail sampling uses memory to hold traces during the decision wait window; configure decision wait, max traces retained, overload policies, and memory limits. Do not enable tail sampling merely because a Collector is deployed; measure traffic and define clear retention criteria such as errors, high latency, or critical services.

### 5.5. Fan-Out and Multiple Backends

A Collector can export the same trace to multiple backends, such as Jaeger and another analytics system, when configured with appropriate exporters and pipelines. This frees individual applications from maintaining multiple independent exporters.

Fan-out increases bandwidth, CPU, and queue pressure. If one backend slows down, understand how the exporter and pipeline handle errors so it does not unexpectedly impact other backends. Never route sensitive data to a new destination without matching access and retention policies.

## 6. Choosing a Collector Deployment Pattern: Sidecar, Agent, or Gateway

Collectors can run at multiple locations. Each placement establishes a different network boundary and management scope.

| Deployment Pattern | Placement | Advantages | Trade-offs |
|---|---|---|---|
| Sidecar | Same pod as application | Local endpoint, workload-aligned config, per-pod isolation | Scales container count and resource overhead per pod |
| Agent/DaemonSet | One Collector per node | Apps send to node-local Collector, fewer gateways | Requires proper node routing, managing node load and metadata |
| Gateway/Deployment | Centralized pool of Collectors | Centralized policy, sampling, and export management | Adds a network hop; requires scaling and HA |
| Direct-to-Jaeger | No standalone Collector | Simple with minimal hops | Every application directly depends on the Jaeger endpoint |

In large Kubernetes deployments, an agent + gateway topology is common: agents collect telemetry near workloads, while gateways handle centralized sampling or routing before forwarding to Jaeger. In small systems, a single gateway may suffice, provided fault tolerance and resource limits are evaluated.

If running Collectors as a DaemonSet, configure applications to discover the node-local endpoint properly. Do not assume node IP or localhost works if pod networking restricts it. Use the Downward API for node names, service discovery, or a cluster-appropriate node-local endpoint mechanism.

## 7. Security and Networking Between SDK, Collector, and Jaeger

Every OTLP hop is a communication boundary that must be secured:

- **SDK → Collector:** allow only authorized workloads to emit telemetry. Inside clusters, use internal Services and NetworkPolicy; across nodes or untrusted networks, consider TLS/mTLS.
- **Collector → Jaeger:** configure TLS, authentication, and DNS matching Jaeger's endpoint. Only use **insecure: true** in lab networks or tightly controlled trusted environments.
- **Jaeger UI:** expose to operators only via an authenticated and TLS-secured ingress or reverse proxy.

An OTLP receiver bound to 0.0.0.0 accepts connections on all container interfaces. Actual reachability depends on Services, NetworkPolicy, firewalls, and TLS settings. Never expose ports 4317/4318 or the UI to the public Internet merely for quick testing.

Traces can contain URLs, queries, user IDs, error details, and business data. Before enabling debug exporters or fanning traces out to multiple backends, enforce attribute scrubbing and data access controls.

## 8. Troubleshooting Direct vs. Collector Ingestion

When traces do not appear in Jaeger, inspect hop by hop rather than looking only at the UI.

| Symptom | Direct Export | Via Collector |
|---|---|---|
| No traces | Check SDK sampler, exporter, endpoint, and Jaeger OTLP receiver | Verify SDK reaches Collector; then check Collector receiver, pipeline, and exporter |
| Connection errors | Jaeger DNS, port, protocol, TLS | DNS/port/TLS on both SDK→Collector and Collector→Jaeger |
| Partial spans in trace | SDK sampling or exporter queue | SDK sampling, Collector sampling, queues, retries, tail-sampling routing |
| Delayed trace appearance | SDK batch/queue or Jaeger pipeline/storage | SDK batch, Collector batch/queue/retry, and Jaeger pipeline |
| Missing Resource metadata | SDK Resource config or Jaeger processors | SDK Resource and Collector processors/detectors |
| Jaeger overloaded | Too many apps sending directly, receiver/storage falling behind | Check Collector capacity, queues, exporters, and Jaeger capacity |
| Data lost after restart | Jaeger memory storage or unflushed SDK queue | SDK queue, Collector queue, Collector persistent queue, and Jaeger storage |

### 8.1. Ordered Verification Steps

For direct export:

1. Verify the SDK actually creates spans and the sampler keeps traces.
2. Check the OTLP endpoint, protocol, and TLS settings.
3. Verify the Jaeger receiver is listening on the expected port.
4. Confirm the traces pipeline connects the receiver, processors, and storage exporter.
5. Check the storage and query backends.

For Collector export:

1. Verify the SDK exports to the right Collector endpoint.
2. Verify the Collector receiver ingests OTLP data.
3. Confirm the pipeline includes the necessary receiver, processors, and exporter.
4. Check whether memory limiter, batch, queue, or retries are refusing or dropping spans.
5. Verify the Collector exporter connects to the Jaeger receiver.
6. Check Jaeger's pipeline and storage.
7. Compare accepted, sent, failed, and refused span metrics at each stage.

You can temporarily enable the debug exporter in a lab environment to verify whether the Collector receives spans and inspect Resource/Scope/Span contents. Only leave it enabled while needed, as logged spans may contain sensitive data and generate high log volume.

### 8.2. Collector Metrics to Monitor

Internal Collector metrics help detect failures before traces disappear completely. Depending on the Collector version and telemetry configuration, exact metric names may vary, but monitor the following groups:

- Receiver accepted spans and refused spans.
- Exporter sent spans, failed spans, and retries.
- Sending queue size relative to capacity.
- Collector memory usage and memory limiter data refusals.
- CPU, OTLP request rate, and export latency.
- Consumer lag if using Kafka or a message queue.

When queues approach capacity or exporter failures spike, check the backend, network, and ingestion rate. Simply increasing queue_size only delays when the queue fills; it does not resolve the root cause if Jaeger or storage continuously lags behind the input rate.

## 9. Hands-on Comparison Procedure

Run the same workload across two passes for a fair comparison.

### Pass A: Direct SDK Export

1. Start Jaeger v2 and verify the OTLP receiver is ready.
2. Configure the SDK to export OTLP directly to Jaeger.
3. Generate a workload with multiple requests or operations.
4. Open the Jaeger UI and verify services, traces, spans, and parent-child relationships.
5. Record trace counts, time-to-appearance, and any SDK export errors.

### Pass B: Exporting via Collector

1. Start a Collector with an OTLP receiver and an exporter pointing to Jaeger.
2. Switch the SDK endpoint from Jaeger to the Collector.
3. Keep the workload and SDK sampling unchanged.
4. Verify the Collector ingests spans and exports them successfully.
5. Open the Jaeger UI, verify traces, and compare latency, batching, and exporter metrics.

### Evaluation Criteria

| Criterion | What to Observe |
|---|---|
| Ingestion latency | Time from span creation until the trace is searchable in the UI |
| Completeness | Spans/traces received compared to workload and sampling policy |
| Resilience | Behavior when Jaeger briefly pauses and then recovers |
| Resource usage | CPU/RAM of the application, Collector, and Jaeger |
| Complexity | Number of endpoints, configs, and components to manage |
| Policy agility | Whether sampling, batching, or routing can change without updating every application |

To keep comparisons meaningful, keep sampling, workload, storage, and query windows constant. Changing multiple variables at once prevents isolating whether differences come from the Collector or unrelated settings.

## 10. Selection Principles

- Choose **direct SDK export** when you need minimal setup, have few services, work locally, or target a single stable Jaeger endpoint.
- Choose **a Collector** when you need standardized endpoints and centralized control over batching, retries, metadata, sampling, or routing.
- Use **agent/sidecar** deployments for processing close to workloads, reducing dependence on a single gateway, or injecting node/pod metadata.
- Use **a gateway** for centralized policy enforcement, independent ingestion scaling, and pre-Jaeger data control.
- Use **persistent queues** when data must survive Collector restarts and the exporter supports a compatible storage extension; test backups, disk space, and recovery behavior.
- Regardless of model, always verify Jaeger storage, retention, and sampling; adding a Collector does not turn an ephemeral backend into durable storage.

## 11. Deployment Checklist

- [ ] Chosen direct export or Collector-based export based on operational requirements.
- [ ] SDK generates spans, sets service.name, and configures sampling properly.
- [ ] OTLP protocol, endpoint, port, and TLS align at every hop.
- [ ] Jaeger v2 has an active OTLP receiver and traces pipeline.
- [ ] If using a Collector, receiver, processors, and exporter are properly wired.
- [ ] Batching, memory limiter, queues, and retries are sized for actual capacity.
- [ ] If using tail sampling, spans of the same trace route to the same decision node.
- [ ] NetworkPolicy, TLS, and access controls restrict OTLP endpoints.
- [ ] Metrics track accepted, refused, sent, failed spans, and queue depth.
- [ ] Tested temporary Jaeger or Collector outages.
- [ ] Understood that in-RAM queues can lose data on Collector restarts.
- [ ] Defined backup, retention, and recovery procedures for the storage backend.

## References

- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [OpenTelemetry — Collector](https://opentelemetry.io/docs/collector/)
- [OpenTelemetry — Collector Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry — OTLP Exporter Configuration](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector Contrib — Kubernetes Attributes Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/k8sattributesprocessor/)
