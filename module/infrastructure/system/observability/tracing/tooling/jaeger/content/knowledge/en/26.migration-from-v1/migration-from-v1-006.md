# Replacing Legacy Jaeger Agents with an Appropriate Collection Model

This lesson belongs to the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module, focusing on Jaeger v2 as a distributed tracing backend that ingests traces via OpenTelemetry/OTLP, manages processing pipelines, stores traces, and serves queries. When migrating from Jaeger v1, a major change is how applications send spans. The legacy Jaeger Agent typically ran beside the application or on each host, receiving data over the Jaeger Thrift protocol and forwarding it to the Jaeger Collector. In the new architecture, you should use the OpenTelemetry SDK and the OpenTelemetry Collector in a sidecar, DaemonSet, gateway, or agent-to-gateway model depending on your needs.

The goal is not merely swapping one container for another. You must choose the right collection placement, protocol, metadata enrichment mechanism, sampling policy, retry capability, and operational handling when the Collector or Jaeger backend experiences issues.

## 1. Role of the Jaeger Agent in the Legacy Architecture

In the Jaeger v1 architecture, applications are instrumented with Jaeger client libraries. Clients typically send spans to a Jaeger Agent on the same host or as a sidecar over UDP. The agent receives Thrift batches and forwards them to the Jaeger Collector. This setup allows applications to send only to a local address without needing to know remote Collector addresses.

Typical data flow:

~~~mermaid
flowchart LR
    APP["App using Jaeger client"]
    AGENT["Jaeger Agent v1<br/>Sidecar or host"]
    COLLECTOR["Jaeger Collector v1"]
    STORAGE[("Trace storage")]
    QUERY["Jaeger Query / UI"]

    APP -->|"Jaeger Thrift over UDP"| AGENT
    AGENT -->|"Forward spans"| COLLECTOR
    COLLECTOR --> STORAGE
    QUERY --> STORAGE
~~~

The legacy agent's primary responsibilities included:

- Receiving spans from Jaeger clients over the Jaeger Thrift protocol, usually UDP compact or binary.
- Forwarding spans to the Jaeger Collector.
- Providing a local ingestion endpoint so applications do not need centralized Collector endpoint config.
- In some deployments, supplying remote sampling strategies to Jaeger clients.
- Running either as a sidecar inside a Pod or as a host-level process on each machine.

Common ports in legacy setups were UDP 6831 for Thrift compact and UDP 6832 for Thrift binary. Having applications send to localhost simplified client configuration, but added an extra component to deploy, monitor, and upgrade on every host or Pod.

Jaeger client libraries are deprecated and Jaeger Agent v1 is no longer recommended. Jaeger v2 is built on the OpenTelemetry Collector framework; the backend receives OTLP directly. While Jaeger v2 can be configured in an agent role, Jaeger documentation recommends using the standard OpenTelemetry Collector because the same Collector can handle traces, metrics, and logs.

## 2. Alternative Collection Models

No single model fits every environment. Choose based on application count, workload execution model, Kubernetes metadata enrichment needs, sampling, and operational centralization.

| Model | Collector Placement | Strengths | Limitations and Notes |
|---|---|---|---|
| Direct OTLP | Apps send straight to Jaeger v2 | Fewer components, fewer hops, easy to start | Apps must know backend endpoint; fewer intermediate processing points |
| Sidecar | One Collector per Pod or beside app | Per-app isolation, local endpoint, easy per-workload config | Consumes resources per Pod; many configs to manage |
| DaemonSet agent | One Collector per node | Shared Collector across Pods on node; ideal for host and Kubernetes metadata | Requires configuring node address and securing listen port; Pod rescheduling changes agent |
| Gateway | One or more centralized Collectors in cluster | Centralized pipeline, retry, and egress management; scales independently | Requires load and HA management; gateway is a shared entry point |
| Agent-to-gateway | Sidecar/DaemonSet forwarding to gateway | Combines local collection with centralized processing; supports tail sampling well | More tiers, requiring more complex routing and operations |

### 2.1. Sending OTLP Directly to Jaeger v2

If applications already use the OpenTelemetry SDK and do not require an intermediate Collector for custom filtering, enrichment, batching, or retries, they can send OTLP straight to Jaeger v2.

Jaeger v2 supports:

- OTLP gRPC on port 4317.
- OTLP HTTP on port 4318, with traces endpoint `/v1/traces`.

Example SDK configuration using OTLP gRPC:

~~~bash
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc.cluster.local:4317
~~~

With OTLP HTTP/protobuf:

~~~bash
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc.cluster.local:4318
~~~

Replace the example Service name with your actual Jaeger v2 Service. For production, use TLS and appropriate authentication instead of unencrypted HTTP. Check your language SDK to ensure environment variables and protocols are supported.

The direct model suits small systems, moderate numbers of applications, or environments where apps are permitted to connect directly to Jaeger. When you need to aggregate multiple sources, redact sensitive data, enrich metadata, or centralize retry management, place a Collector in between.

## 3. OpenTelemetry Collector as a Sidecar

A sidecar runs in the same Pod as the application. Both containers share the Pod's network namespace, so the application can send OTLP to localhost. The Collector receives traces, executes required processors, and forwards them to Jaeger v2.

~~~mermaid
flowchart LR
    subgraph POD["Kubernetes Pod"]
      APP["Application<br/>OpenTelemetry SDK"]
      SIDE["OpenTelemetry Collector<br/>Sidecar"]
      APP -->|"OTLP via localhost"| SIDE
    end
    SIDE -->|"OTLP/gRPC"| J["Jaeger v2 Collector"]
    J --> S[("Storage")]
~~~

Sidecar advantages:

- Each application has a stable local endpoint.
- CPU/memory limits and configurations can be tailored per workload.
- Processors can be added to filter attributes, batch, or enrich data.
- Applications do not need to know gateway or Jaeger backend addresses.

Limitations:

- Every Pod adds an extra container, increasing total CPU, memory, and scheduling overhead.
- Collector configs and versions can fragment across many workloads.
- As Pod counts scale rapidly, sidecar Collector counts scale alongside them.
- The Kubernetes Attributes Processor does not support the sidecar model in OpenTelemetry's current deployment matrix; if you need automatic Kubernetes metadata enrichment by Pod IP, consider a DaemonSet or gateway.

Example environment variables for an application in a Pod with a sidecar:

~~~yaml
env:
  - name: OTEL_TRACES_EXPORTER
    value: otlp
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: grpc
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://127.0.0.1:4317
~~~

Example sidecar Collector pipeline:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 256
  batch:
    timeout: 1s
    send_batch_size: 512

exporters:
  otlp/jaeger:
    endpoint: jaeger-collector.observability.svc.cluster.local:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/jaeger]
~~~

This is a lab example to illustrate data flow. Never use `tls.insecure: true` in production. Configure TLS, authentication, sending queues, retries, resource limits, and probes according to real requirements. Binding the receiver to `0.0.0.0` simply listens on the Pod's interfaces; restrict access with network policies and do not expose sidecar ports externally unless required.

## 4. OpenTelemetry Collector as a DaemonSet

A DaemonSet runs one Collector on each eligible Kubernetes node. Applications send OTLP to the address of the node hosting their Pod; the node-local Collector receives traces and forwards them to a gateway or Jaeger.

~~~mermaid
flowchart TD
    subgraph NODE1["Node 1"]
      APP1["Pod A"]
      AGENT1["Collector DaemonSet"]
      APP1 --> AGENT1
    end
    subgraph NODE2["Node 2"]
      APP2["Pod B"]
      AGENT2["Collector DaemonSet"]
      APP2 --> AGENT2
    end
    AGENT1 --> GW["Gateway Collector"]
    AGENT2 --> GW
    GW --> J["Jaeger v2"]
    J --> S[("Storage")]
~~~

A DaemonSet is well suited when you need:

- One Collector close to applications on every node.
- Collection of host metrics, kubelet metrics, or log files alongside traces.
- Kubernetes metadata enrichment using the Kubernetes Attributes Processor.
- Fewer Collector instances than sidecars in clusters with many Pods per node.

Pay attention to how applications discover the node address. A common pattern is injecting the node IP into the Pod via the Downward API and pointing the OTLP endpoint to that node IP on the Collector's port. Do not assume the application's localhost is the DaemonSet's localhost: separate Pods have separate network namespaces.

Example node IP configuration:

~~~yaml
env:
  - name: NODE_IP
    valueFrom:
      fieldRef:
        fieldPath: status.hostIP
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://$(NODE_IP):4317
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: grpc
~~~

The DaemonSet Collector must bind its receiver to an interface reachable by Pods on the node. Expose the port only within the required internal network scope, configure NetworkPolicies or firewalls as supported by the platform, and consider TLS or mTLS if traffic crosses trust boundaries.

The Kubernetes Attributes Processor needs read permissions for metadata from the Kubernetes API. Grant minimal RBAC, configure appropriate associations, and verify spans receive accurate namespace, Pod, container, and node tags. Avoid running multiple Collectors scraping the same node-level or cluster-level data source if that creates duplicate records.

## 5. OpenTelemetry Collector as a Gateway

A gateway consists of one or more Collectors running as a centralized service. Applications or agent Collectors send OTLP to a shared Service; the gateway executes processing pipelines and exports to Jaeger v2.

~~~mermaid
flowchart TD
    A["App / SDK"]
    B["OTLP Service"]
    G1["Gateway Collector 1"]
    G2["Gateway Collector 2"]
    J["Jaeger v2"]
    S[("Storage")]

    A --> B
    B --> G1
    B --> G2
    G1 --> J
    G2 --> J
    J --> S
~~~

Advantages:

- A single configuration point for filtering, batching, retries, routing, and security policies.
- Gateways can scale independently of applications.
- Easier management of egress to Jaeger and storage backends.
- Applications do not need to store specific Jaeger endpoints if the gateway Service remains stable.

The drawback is that the gateway handles load from many applications, requiring careful sizing and monitoring. Standard Service load balancing may distribute spans from the same trace across different gateway replicas. For pipelines without tail sampling, this is acceptable. With tail sampling, you must route by Trace ID so every span of a trace lands on the same processor instance.

A gateway Deployment can use the OpenTelemetry Collector Helm Chart in `deployment` mode. The chart supports `daemonset`, `deployment`, or `statefulset` modes; choose the mode matching your target topology. For stateless gateways without tail sampling, multiple replicas behind a Kubernetes Service is a common pattern.

## 6. Agent-to-Gateway Hybrid

When you need both local collection and centralized processing, use a two-tier model:

1. Agents running as DaemonSets or sidecars ingest OTLP from applications.
2. Agents add basic metadata, apply memory limits, and perform small batches.
3. Agents forward OTLP to the gateway.
4. The gateway performs filtering, transformation, tail sampling, or centralized policies.
5. The gateway sends traces to Jaeger v2 over OTLP.

This model helps when organizations need centralized egress, trace-wide sampling decisions, or backend credentials isolated at the gateway. Agents keep simple configs while complex pipelines live at the gateway.

When using tail sampling, configure a load-balancing exporter at the agent tier to route by Trace ID. Plain round-robin can scatter spans of one trace across multiple gateways, leaving each gateway with only a partial view. Policies such as keeping error or slow traces can then make wrong decisions.

Size gateway replicas, memory, and `decision_wait` according to trace rate. Each gateway must hold enough memory to buffer traces during the wait window. Agent-to-gateway adds complexity, so adopt it only when sampling, network isolation, metadata, or egress governance benefits justify the operational cost.

## 7. Migrating Applications from Jaeger Client to OpenTelemetry SDK

Replacing the Agent and replacing the client library are related but distinct changes. The Agent only receives and forwards; the SDK inside the application is what creates spans, attaches resource attributes, propagates context, and executes head sampling.

Jaeger client libraries are retired. For new applications, use OpenTelemetry APIs, SDKs, and instrumentation. For applications on OpenTracing, migrate gradually via OpenTelemetry SDKs and OpenTracing bridges/shims where supported by the language.

Migration steps:

1. **Inventory legacy clients.** Record language, Jaeger client version, agent endpoint config, sampling strategy, baggage, tags, logs/events, and context propagation.
2. **Select target SDK.** Choose the OpenTelemetry SDK and instrumentation matching the language; confirm required semantic conventions and exporters.
3. **Standardize resource attributes.** Ensure `service.name`, service version, deployment environment, and relevant metadata are present. Use consistent service names so Jaeger UI groups services cleanly.
4. **Select Collector model.** Choose direct OTLP, sidecar, DaemonSet, gateway, or agent-to-gateway based on requirements.
5. **Configure OTLP.** Pick gRPC 4317 or HTTP 4318, set endpoint and protocol in the SDK, and verify TLS and authentication.
6. **Verify propagation.** Confirm W3C Trace Context propagates across HTTP, messaging, and async boundaries. If compatibility with legacy OpenTracing systems is required, define bridges and propagation formats explicitly.
7. **Verify sampling.** Compare current head and tail sampling; document expected ratios and behavior for errors and slow spans.
8. **Migrate workload by workload.** Start with a low-risk service, check trace IDs, parent-child links, baggage, and `service.name`, then expand gradually.

Do not swap only the endpoint without verifying context propagation. If a service starts a new trace instead of continuing propagated context, Jaeger will display fragmented traces even though every span was delivered successfully.

## 8. Minimal OTLP Pipeline Configuration Example

The following example shows an intermediate Collector receiving OTLP gRPC and exporting to Jaeger v2. It can serve as a starter config for a gateway or agent; adjust endpoints, resource limits, and security for your deployment.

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
    limit_mib: 1024
  batch:
    timeout: 1s
    send_batch_size: 1024

exporters:
  otlp/jaeger:
    endpoint: jaeger-collector.observability.svc.cluster.local:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/jaeger]
~~~

In this pipeline:

- `otlp` receives traces over gRPC and HTTP.
- `memory_limiter` protects the Collector when memory approaches its limit.
- `batch` groups spans before sending to reduce overhead.
- `otlp/jaeger` exports traces to Jaeger v2's OTLP endpoint.

This example uses `tls.insecure: true` for lab simplicity. Production must configure TLS/mTLS and proper authentication. If the Collector also handles logs and metrics, declare separate pipelines per signal; do not mix logs or metrics into the traces pipeline.

## 9. Safe Steps for Replacing Jaeger Agent

A transition can roll out in sequential steps:

### Step 1: Inventory Where Agents Run

Locate `jaeger-agent` sidecars, DaemonSets, or host processes. Record:

- Namespaces, Deployments, StatefulSets, and Pods using the Agent.
- Local endpoints, UDP ports, and Agent reporter endpoints.
- Sampling configs, remote sampling endpoints, and extra tags.
- Span counts, CPU/memory, network policies, and error logs.
- Applications still using Jaeger clients or Thrift exporters.

### Step 2: Select the New Collection Model

- Choose sidecar for per-application isolation and local config.
- Choose DaemonSet for one agent per node and host/Kubernetes metadata.
- Choose gateway for centralized pipelines and egress.
- Choose agent-to-gateway when both local collection and centralized tail sampling are needed.
- Choose direct OTLP when applications can send straight to Jaeger v2 without an intermediate Collector.

### Step 3: Deploy in Parallel

Deploy the new Collector with a dedicated Service or endpoint. Verify OTLP receivers, pipelines, exporters, and connectivity to Jaeger v2. Send a test trace with a known trace ID to validate the new path before moving live applications.

### Step 4: Migrate a Pilot Workload

Update one service's SDK or exporter config to OTLP. Compare trace counts, spans, `service.name`, errors, sampling, and latency against the legacy setup. If dual-writing during comparison, tag test data and avoid summing both streams as independent requests.

### Step 5: Expand by Group

Migrate namespace by namespace or service group by service group. Monitor receiver accepted/refused spans, exporter sent/send_failed, queues, CPU, memory, trace completeness, and query latency. Pay extra attention to services with async flows, retries, or fan-out branches.

### Step 6: Decommission Legacy Agents

Remove Agent sidecars/DaemonSets only when no applications send to old endpoints, old remote sampling is replaced, and the new OTLP path is stable. Confirm zero UDP traffic hits Agent ports before reclaiming resources. Retain legacy configs throughout the agreed rollback window.

## 10. Common Errors When Replacing Agents

| Symptom | Possible Cause | How to Check |
|---|---|---|
| App sends OTLP but Jaeger shows no traces | Wrong endpoint, protocol, or Service port | Inspect `OTEL_EXPORTER_OTLP_ENDPOINT`, 4317/4318, and receiver logs |
| Traces split into multiple small traces | Context propagation lost between services | Check `traceparent`, baggage, and OpenTelemetry instrumentation |
| Kubernetes metadata missing | Using sidecar while expecting Kubernetes Attributes Processor to map Pods | Switch to DaemonSet/gateway or design another enrichment mechanism |
| Spans rejected | Overloaded Collector, invalid payload, or memory limit | Check receiver refused metrics, memory limiter, and logs |
| Queue grows continuously | Gateway or Jaeger backend cannot keep up with ingest | Check exporter queue, retries, storage writes, and resources |
| Tail sampling drops error traces | Spans from one trace hit multiple gateways or arrive after `decision_wait` | Route by Trace ID, check `decision_wait` and caches |
| Duplicate traces after migration | App sends via both old and new paths simultaneously | Check dual-write, trace IDs, and cutover timing |
| Legacy Agent still receives UDP | Workload has not switched exporters or config not updated | Find traffic hitting 6831/6832 and identify source Pods |

When migrating to OTLP, distinguish network errors from data errors. If receiver `accepted` increases while exporter `sent` does not, the issue likely sits in the pipeline or backend. If both increase yet traces are missing, inspect sampling, context propagation, late spans, and query time ranges.

## 11. Choosing a Model Based on Requirements

| Deployment Condition | Recommended Model |
|---|---|
| Few apps, direct connectivity to Jaeger allowed | Direct OTLP |
| Each workload needs custom config, localhost endpoint preferred | Sidecar |
| Need node-level host metrics/logs and Kubernetes metadata | DaemonSet |
| Need centralized pipeline and egress governance | Gateway |
| Need centralized tail sampling, filtering, or enrichment at scale | Agent-to-gateway with Trace ID routing |
| Legacy workloads cannot switch immediately | Phased transition plan keeping a supported, time-boxed compatibility path |

The right choice depends on real operations. Sidecars isolate cleanly but cost resources per Pod. DaemonSets save overhead when node density is high, at the cost of node address handling and port security. Gateways simplify central management but demand sizing and HA. Agent-to-gateway handles complex pipelines best, trading off extra components and consistent routing.

## 12. Migration Acceptance Checklist

- [ ] Inventoried all Jaeger Agent v1 instances and workloads sending to them.
- [ ] Selected direct OTLP, sidecar, DaemonSet, gateway, or agent-to-gateway based on requirements.
- [ ] Applications use appropriate OpenTelemetry SDKs/exporters and valid OTLP endpoints.
- [ ] Trace context propagates across services; trace IDs and parent-child relationships are accurate.
- [ ] Resource attributes, especially `service.name`, are standardized.
- [ ] Sampling policies, remote sampling, and late span behavior are verified.
- [ ] TLS, authentication, network policies, and Collector access controls are configured.
- [ ] Collectors have memory limiter, batching, retry/queue, and resource limits sized properly.
- [ ] Monitored accepted/refused spans, sent/send_failed, queues, and trace completeness.
- [ ] Zero workloads still sending to legacy Agents before removing sidecars or DaemonSets.
- [ ] Clear rollback plan and retirement schedule for legacy endpoints.

## References

- [Jaeger 2.23 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger 2.23 — APIs and ingest protocols](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger — Download and Jaeger Agent v1 lifecycle](https://www.jaegertracing.io/download/)
- [Jaeger — Migration to OpenTelemetry SDK](https://www.jaegertracing.io/sdk-migration/)
- [OpenTelemetry Collector — Agent deployment pattern](https://opentelemetry.io/docs/collector/deploy/agent/)
- [OpenTelemetry Collector — Gateway deployment pattern](https://opentelemetry.io/docs/collector/deploy/gateway/)
- [OpenTelemetry Collector — Agent-to-gateway deployment pattern](https://opentelemetry.io/docs/collector/deploy/other/agent-to-gateway/)
- [OpenTelemetry Collector — Install with Kubernetes](https://opentelemetry.io/docs/collector/install/kubernetes/)
- [OpenTelemetry Collector — Kubernetes components and deployment patterns](https://opentelemetry.io/docs/platforms/kubernetes/collector/components/)