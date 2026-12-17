# Placing OpenTelemetry Collector Before Jaeger: Sidecar, Host, or Gateway Models

OpenTelemetry Collector is a telemetry reception and processing layer sitting between applications and observability backends. For traces, applications use OpenTelemetry SDKs to create spans and send OTLP to the Collector. The Collector can batch spans, limit memory, enrich metadata, filter data, apply sampling, and forward traces to Jaeger. Jaeger v2 is also built on the OpenTelemetry Collector, so it can run its own backend ingestion and storage pipelines; in multi-tier architectures, a standalone Collector can still sit ahead of Jaeger v2 to process telemetry near applications or at a gateway.

Where the Collector is placed directly impacts trace transmission latency, failure blast radius, scalability, Kubernetes metadata enrichment, and sampling policies. Three common patterns are sidecar, host/node Collector, and centralized gateway. They can be combined into multi-tier architectures when systems comprise many services or have demanding operational requirements.

## 1. Role of the Collector in the trace data path

An application instrumented with an OpenTelemetry SDK generates traces consisting of spans carrying trace IDs, span IDs, parent-child relationships, timestamps, statuses, and attributes. SDKs send spans via OTLP over gRPC or HTTP. The Collector receives data, passes it through a pipeline of receivers, processors, and exporters, and forwards traces to Jaeger v2 or a compatible backend.

| Component | Responsibility |
|---|---|
| Application and OpenTelemetry SDK | Creates spans, attaches Resources and attributes, applies head sampling if configured, exports OTLP |
| Receiver | Accepts OTLP over enabled endpoints and protocols |
| Processor | Limits memory, enriches metadata, normalizes attributes, filters, samples, and batches |
| Exporter | Sends traces to the next-tier Collector or Jaeger v2 backend |
| Jaeger v2 | Receives traces, executes backend pipeline, stores data, and provides querying and visualization |

A basic Collector pipeline looks like this:

```mermaid
flowchart LR
    A["Application<br/>OpenTelemetry SDK"] -->|"OTLP"| B["Receiver"]
    B --> C["Processors<br/>memory limiter, attributes,<br/>filter, sampling, batch"]
    C --> D["Exporter"]
    D --> E["Jaeger v2<br/>OTLP receiver and storage pipeline"]
    E --> F["Trace storage"]
    F --> G["Jaeger Query / UI"]
```

The Collector can run in the same pod as the application, on a dedicated host or node, or within a gateway cluster. The data path may span multiple Collectors: a tier near applications handles ingestion and buffering, a gateway tier performs centralized processing, and Jaeger v2 performs final trace ingestion and storage.

Distinguish Jaeger v2 from a standalone legacy Jaeger Agent. Jaeger v2 is a distribution based on OpenTelemetry Collector that can configure receivers, processors, exporters, and storage to act as the Jaeger backend. When deploying a separate Collector in front, applications send to that Collector; the Collector exports OTLP to Jaeger v2's receiver. Not every system requires two Collector tiers: applications can send directly to Jaeger v2 when edge processing needs are minimal.

## 2. Sidecar model: Collector alongside each application

A sidecar is a Collector process or container deployed in the same pod or workload as the application. In Kubernetes, the sidecar and application container share the pod's network namespace, so the application typically sends OTLP to the pod's loopback address. The sidecar Collector then forwards traces to Jaeger v2 or a central gateway.

```mermaid
flowchart TB
    subgraph P1["Pod checkout"]
      A1["checkout app"] -->|"OTLP localhost"| C1["Collector sidecar"]
    end
    subgraph P2["Pod payment"]
      A2["payment app"] -->|"OTLP localhost"| C2["Collector sidecar"]
    end
    C1 --> G["Gateway Collector"]
    C2 --> G
    G --> J["Jaeger v2"]
```

### When should you use it?

Sidecars fit when each workload needs custom processing configuration, service-level data isolation, or when applications should communicate solely with a local endpoint. They are also useful for pod-level metadata enrichment, per-app limits or filtering, or reducing direct application dependency on a gateway.

### Advantages

- **Workload isolation:** a crash or misconfiguration in a sidecar typically affects only its pod rather than the whole cluster.
- **Low network latency:** applications send OTLP over loopback within the same pod.
- **Source-adjacent config:** sidecars can enforce custom processors or policies per application group.
- **Fewer direct connections to gateway:** each app only needs a local endpoint; the sidecar manages forwarding.
- **Per-workload traffic control:** memory limits, batching, and filtering happen close to trace emission.

### Limitations and caveats

Every pod carries an extra container, consuming CPU, memory, and scheduling capacity. As pod counts grow rapidly, Collector instance counts grow alongside them; upgrading, configuring, and monitoring thousands of sidecars can create heavy operational overhead. Sidecars typically see only a portion of a distributed trace, since spans of a single request may originate across multiple pods. Therefore, do not run whole-trace tail sampling independently inside each sidecar.

Applications and sidecars require coordinated lifecycles, readiness, and resource allocations. If a sidecar starts slowly or hits OOM, the application may fail to export traces locally. Configure appropriate CPU/memory limits, memory limiters, batching, retries, and sending queues. Queues only absorb brief disruptions; they do not replace durable storage if data must survive restarts or node failures.

If using sidecars to enrich Kubernetes metadata, note that a sidecar shares the network namespace with the app yet does not automatically know every pod attribute. You can pass pod name/UID via the Downward API or let the Collector correlate data with the Kubernetes API using the `k8sattributes` processor. Grant least-privilege RBAC and verify the processor accurately identifies pods.

## 3. Host or node Collector model

In the host model, the Collector runs as a dedicated service on a VM, physical machine, or Kubernetes node. Applications send OTLP to a Collector close to them on the network. On Kubernetes, the standard deployment pattern is a DaemonSet running one Collector per node; on VMs, the Collector can run as a system service or platform-managed container.

```mermaid
flowchart TB
    subgraph N1["Node A"]
      A1["Pod / service A"] --> H1["Node Collector"]
      A2["Pod / service B"] --> H1
    end
    subgraph N2["Node B"]
      A3["Pod / service C"] --> H2["Node Collector"]
    end
    H1 --> G["Gateway Collector"]
    H2 --> G
    G --> J["Jaeger v2"]
```

This model aggregates telemetry from multiple applications on the same node, reducing Collector instance counts compared to sidecars and avoiding per-pod Collector management. It suits clusters with many workloads where batching and resource bounding at the node level before sending to a gateway is desirable.

### Advantages

- **Fewer instances than sidecars:** Collector count scales with node count rather than pod count.
- **Shared node efficiency:** multiple apps share one Collector, reducing container overhead.
- **Workload-adjacent ingestion:** telemetry does not need to traverse the network directly to a distant gateway.
- **Node and pod metadata enrichment:** Collectors can combine runtime metadata or Kubernetes API attributes.
- **Node-group config management:** DaemonSet or service manager deployments enable synchronized rollouts.

### Limitations and caveats

A node Collector is a shared point for all workloads on that node. If the process stops or the node disconnects, multiple applications can simultaneously lose trace export capability. Monitor resources, readiness, queues, export errors, and drop rates, and prevent a single noisy workload from exhausting Collector capacity.

Routing applications to the right node Collector must be explicitly configured. On Kubernetes, node addresses can be exposed via the Downward API or an appropriate endpoint discovery mechanism. Account for network policies, host ports, and permissions. Do not assume an application container's loopback points to a Collector running in another container or host process on the same node: loopback is shared only when processes share a network namespace. Without a shared network namespace, apps must send to the node address or an appropriate Service.

With the `k8sattributes` processor, DaemonSet Collectors benefit from seeing source addresses from pods on the same node. However, NAT, service meshes, proxies, or CNIs can alter source addresses; configure association based on pod UID or reliable metadata when needed. Do not grant cluster-wide read permissions if the Collector only needs visibility into a narrow namespace scope.

Node Collectors typically handle batching, memory limiting, and forwarding. If full-trace tail sampling is required, forward data to a gateway tier equipped to route all spans of the same trace to the same sampler. Individual node Collectors typically receive only spans generated on that node, lacking full visibility for traces spanning multiple nodes.

## 4. Centralized gateway model

A gateway consists of one or more Collectors running as a centralized service. Applications, sidecars, or node Collectors send OTLP to the gateway via a Kubernetes Service, load balancer, or dedicated network endpoint. Gateways commonly enforce shared policies such as authentication, TLS, attribute normalization, filtering, sampling, batching, rate limiting, and routing to Jaeger v2.

```mermaid
flowchart TB
    A["Applications and node Collectors"] --> S["Service / Load balancer"]
    S --> G1["Gateway Collector 1"]
    S --> G2["Gateway Collector 2"]
    G1 --> J["Jaeger v2"]
    G2 --> J
    J --> DB["Trace storage"]
```

### When should you use it?

A gateway fits when many services share unified telemetry policies, when a centralized control plane is needed, or when application OTLP export permissions must be separated from backend access credentials. It is also the proper place for tail sampling once routing ensures all spans of a trace are processed together.

### Advantages

- **Centralized policies:** Resource attribute standardization, filtering, sampling, and batching are managed in one tier.
- **Access control:** can terminate TLS, authenticate clients, enforce tenant limits, and restrict senders.
- **Independent scaling:** scale gateway capacity as trace volume rises without reconfiguring every application.
- **Backend decoupling:** applications do not need to know Jaeger storage addresses or details.
- **Clear telemetry visibility:** gateway metrics and logs expose ingestion, export, retry, queue, and drop rates.

### Limitations and caveats

A centralized gateway becomes a critical hop on the data path. If overloaded or unavailable, traces from many services can be delayed or lost. Deploy multiple replicas, size resources carefully, configure readiness/liveness probes, autoscale on traffic, and bound queues. Do not allow random Service load balancing to break tail-sampling routing requirements.

Gateways typically receive traffic from many workloads and must handle authentication, TLS, multi-tenancy, and request size limits. Do not blindly trust client-supplied Resource attributes if those attributes drive authorization, routing, or billing. When workload identity verification is required, use mTLS, tokens, or environment authentication and map verified identities to trusted metadata.

If a gateway ingests traces from multiple clusters or environments, preserve consistent `service.name`, `service.version`, and `deployment.environment.name`. Add cluster or region attributes to distinguish sources. Avoid overwriting service identity at the gateway with a generic value for all clients.

## 5. Multi-tier combinations: sidecar or node Collector with gateway

In large systems, a hybrid model often balances edge ingestion near applications with centralized policy enforcement. Sidecars or node Collectors ingest OTLP at the edge, bound memory, and batch; gateways enforce cross-workload policies and forward traces to Jaeger v2.

```mermaid
flowchart LR
    A["Applications"] --> B["Sidecar / Node Collector"]
    B --> C["Gateway Collector pool"]
    C --> D["Jaeger v2 OTLP receiver"]
    D --> E["Storage"]
    E --> F["Jaeger Query / UI"]
```

Not every system needs all three tiers. Small clusters can have applications send straight to a gateway. Large clusters may choose node DaemonSets to cut instance counts. Sidecars fit when workload-specific policies or network isolation are required. Gateways become essential for centralized governance or tail sampling. Every added tier introduces an extra network hop, resource footprint, configuration surface, and monitoring target; add a tier only when it solves a concrete requirement.

### Comparison table

| Criterion | Sidecar | Host/Node Collector | Gateway |
|---|---|---|---|
| Blast radius on failure | Usually one pod | Workloads on that node | Many workloads or clusters |
| Instance count | Roughly equal to pod count | Roughly equal to node/server count | Based on gateway replica count |
| Proximity to app | Very close, usually loopback | Local within node network | Over network to central endpoint |
| Config isolation | High per workload | Per node or workload group | Centralized policies |
| Kubernetes metadata | Can collect per pod | Can collect per node and pod | Needs association or forwarded metadata |
| Full-trace tail sampling | Unsuitable if seeing partial trace | Unsuitable if trace spans nodes | Suitable when full trace routes together |
| Operational cost | Many containers and configs | Fewer instances than sidecars | Managing HA, security, and scaling |
| Best fit | Workloads needing isolation or custom processing | Multi-pod clusters aggregating per node | Centralized policy, sampling, security |

## 6. Configuring OTLP from Collector to Jaeger v2

The following example illustrates a standalone gateway Collector receiving OTLP from applications or node Collectors and exporting OTLP to Jaeger v2. This configuration belongs to the Collector sitting in front of the backend; Jaeger v2 must have a matching OTLP receiver and traces pipeline configured.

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
  otlp/jaeger:
    endpoint: jaeger-v2.observability.svc.cluster.local:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/jaeger]
```

In this example, the gateway listens for OTLP gRPC and HTTP. The exporter uses OTLP gRPC to Jaeger v2's internal Service. `tls.insecure: true` is appropriate only for test environments or controlled internal networks; production should configure TLS and authentication per organizational policy. Service name, namespace, port, and protocol must match Jaeger v2's actual receiver configuration.

For applications sending directly to the gateway, point SDK OTLP endpoints to the gateway Service. When using sidecars, point SDKs to the pod-local address and configure sidecars to export to the gateway. When using DaemonSets, provide apps with the node Collector endpoint matching network namespaces and cluster network policies.

Do not copy illustrative configs to production without verifying components exist in the Collector build in use. Jaeger v2 is a Collector distribution with release-specific components and schemas; upstream or contrib Collectors may also bundle different components. Confirm receivers, processors, exporters, extensions, and storage backends exist in the deployed binary or image.

## 7. Sampling and routing traces across Collectors

Sampling can occur at the SDK or Collector. Head sampling at the SDK decides whether to keep or drop spans at trace creation. It lowers traffic right at the source, though it cannot rely on final request outcomes that have not yet occurred. Once an SDK drops a trace, neither the Collector nor Jaeger can recover unsent spans.

Tail sampling waits for spans of a trace to arrive before deciding based on error status, latency, or attributes. Because decisions require inspecting related spans, every span of the same trace must land on the exact same Collector making the decision. If a load balancer spreads spans of one trace across independent gateways, each gateway sees a fragment and can decide incorrectly.

A tail-sampling architecture typically employs a gateway tier with trace ID-based routing, commonly via a load-balancing exporter layer or equivalent routing mechanism, to direct all spans of a trace to the same sampler. Account for wait durations, concurrent traces, memory, queues, and burst traffic. Adding gateway replicas does not ensure correctness if span distribution lacks trace ID affinity.

```mermaid
flowchart LR
    A["Node / sidecar Collectors"] --> R["Trace ID routing"]
    R --> G1["Gateway sampler A"]
    R --> G2["Gateway sampler B"]
    G1 --> J["Jaeger v2"]
    G2 --> J
```

Do not perform independent tail sampling on each sidecar or node when traces can cross multiple pods or nodes. Edge tiers near apps can run head sampling, safe filters, or rate limiting; whole-trace tail sampling decisions belong at a tier with full trace visibility and consistent routing. Verify sampling policies during rollouts to avoid unintended shifts in trace retention rates.

## 8. Reliability, security, and resource limits

Every Collector requires resource limits and resilience mechanisms when backends become temporarily unavailable. The `memory_limiter` processor prevents telemetry from exhausting memory; the `batch` processor reduces export calls and improves efficiency. Exporters can use retries and sending queues to absorb short outages. If survival across restarts or extended outages is required, evaluate persistent queues backed by supported storage extensions, disk space, and recovery policies.

A full queue can cause incoming data to be dropped. Enlarging queues excessively without budgeting memory or disk only postpones failure and risks exhausting Collector resources. Monitor accepted spans, exported spans, export errors, queue size, retries, dropped spans, CPU, memory, and filesystem usage. Alert on sustained queue growth or export error rates rather than merely checking whether the process is alive.

For security:

- Open OTLP ports only to workloads that must emit data; enforce NetworkPolicies or firewalls to restrict sources.
- Use TLS or mTLS when telemetry crosses untrusted networks or cluster boundaries.
- Authenticate clients when gateways ingest from multiple teams or tenants.
- Do not treat client-supplied `service.name` or `deployment.environment.name` as proof of identity.
- Filter or redact tokens, cookies, personal data, and sensitive payloads before exporting to storage.
- Scope Collector RBAC strictly when reading Kubernetes metadata.
- Protect Collector health, metrics, and debug endpoints; never expose them to the public Internet.

Collectors must also govern cardinality. Attributes like user IDs, request IDs, or dynamic URLs can inflate trace sizes and storage pressure. Enrich metadata only when it aids troubleshooting and has bounded value domains. Use Resource attributes for stable identity metadata, Span attributes for operation context, and avoid copying identical fields onto every span unnecessarily.

## 9. Deploying on Kubernetes and verifying the data path

When deploying Collectors on Kubernetes, explicitly decide which tiers run as sidecars, DaemonSets, or gateway Deployments. Sidecars run alongside app pods; DaemonSets run one instance per node; gateways typically run multiple replicas behind a Service. Jaeger v2 can run as a separate backend receiving OTLP from gateways and managing storage/query per its config.

Checklist of verification points:

1. **Endpoints and ports:** SDKs target the right OTLP gRPC or HTTP receiver; Service `targetPort` matches `containerPort`, and the receiver binds on a reachable interface.
2. **Network policies:** application pods are permitted to send to sidecars, node Collectors, or gateways; gateways are permitted to send to Jaeger v2.
3. **Resource attributes:** `service.name`, `service.version`, and `deployment.environment.name` are populated consistently from trusted sources.
4. **Kubernetes metadata:** `k8sattributes` binds to the right pods; RBAC and pod associations are properly configured.
5. **Readiness and resources:** Collectors accept traffic only when ready; CPU, memory, and queues are sized for actual load.
6. **Security:** TLS, authentication, secrets, and access controls are enforced on every network hop.
7. **Jaeger v2 backend:** OTLP receiver is active, traces pipeline is enabled, storage exporter works, and backend has adequate capacity.

Validate hop by hop from application to backend. First confirm the SDK creates spans and exports to the configured endpoint. Next check metrics/logs on the receiving Collector; then verify processors are not filtering or sampling spans unexpectedly; finally confirm the exporter forwards traces to Jaeger v2's receiver and storage persists them. If traces do not appear in the UI, search by service and time window first, then inspect span details and logs across each tier.

Do not rely on a single check to declare the entire pipeline healthy. A Collector may receive spans yet fail to export; a gateway may export successfully yet Jaeger v2 fails to write storage; Jaeger may persist traces yet the UI queries the wrong time window or backend indexes are not ready. Each tier requires independent metrics and logs for isolation.

## 10. Choosing a model for system requirements

You can start with a centralized gateway for small systems or when unified policies are needed. As pod counts grow and OTLP traffic to gateways strains the network, consider a DaemonSet to batch at the node level. When workloads need isolation or custom policies, consider sidecars. When whole-trace tail sampling is required, deploy a gateway tier with trace ID-based routing and sufficient memory to buffer related spans.

| Requirement | Starting Topology |
|---|---|
| Few services, simple operations | Apps send straight to Jaeger v2 or a single gateway |
| Many pods across many nodes, reduce sidecar overhead | Node DaemonSet Collectors, then gateway or Jaeger v2 |
| Workloads needing isolation and custom processing | Per-pod sidecars |
| Multiple clusters or teams needing shared policies | Centralized gateway with TLS, auth, and tenant limits |
| Tail sampling based on whole-trace errors or latency | Sampler gateway with consistent trace-ID routing |
| Unstable networks or potential backend outages | Edge Collectors with tuned queues/retries and durable queue consideration |

Measure span throughput, batch sizes, export latency, error rates, queues, and resource consumption before expanding topology. Test with representative traffic, including rollouts, node disconnects, and slow Jaeger v2 storage. Confirm the system recovers from outages and critical traces reach the backend according to sampling policy.

Placing the OpenTelemetry Collector in the right position decouples instrumentation from backend deployment details while establishing a control point for trace processing and forwarding. Sidecars prioritize workload isolation, host or node Collectors prioritize edge aggregation near sources, and gateways prioritize centralized policy and tail sampling. In Jaeger v2, these tiers connect via OTLP into the ingestion and storage pipeline; topology selection should reflect failure blast radius, traffic volume, security requirements, trace routing needs, and real operational capacity.
