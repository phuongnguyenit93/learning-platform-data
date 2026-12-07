# Near-Application (Agent) and Centralized (Gateway) Models

OpenTelemetry Collector can be deployed close to the applications emitting telemetry or centralized into a shared gateway tier. The two models solve different operational needs. An **agent** receives data near the workload, reducing the network path from the application to the Collector and enabling local data collection. A **gateway** ingests telemetry from multiple agents or applications, applies centralized policies, and routes data to backends.

In Java/Spring Boot systems, it is important to distinguish the **OpenTelemetry Java Agent** from the **OpenTelemetry Collector agent**. The Java Agent is a library loaded into the JVM to automatically instrument frameworks and libraries. The Collector agent is a separate Collector process deployed near the application or node to receive, process, and forward telemetry. An application can use the Java Agent to generate spans/metrics/logs and then send OTLP to the Collector agent; the Collector agent can then forward the data to a gateway.

## Two Deployment Models

### Near-Application Agent

A Collector agent is placed close to the workload, typically as one instance per node (a DaemonSet in Kubernetes), a sidecar in each pod, or a local process on a host. The application sends OTLP to the nearest endpoint. The agent can perform tasks such as memory limiting, batching, enriching node/pod metadata, simple filtering, and forwarding to a gateway.

```mermaid
flowchart TB
    subgraph N1[Node A]
      A1[Spring Boot app A] --> C1[Collector agent A]
      A2[Spring Boot app B] --> C1
    end
    subgraph N2[Node B]
      B1[Spring Boot app C] --> C2[Collector agent B]
    end
    C1 --> G[Collector gateway]
    C2 --> G
    G --> T[Tracing backend]
    G --> M[Metrics backend]
    G --> L[Logs backend]
```

An agent reduces the number of direct connections from applications to the gateway and can aggregate telemetry at the node level. With a sidecar, each pod has its own Collector and can communicate over `localhost`; with a DaemonSet, multiple pods on the same node can send to that node's agent. Routing to a DaemonSet must be designed so applications actually reach the node-local Collector rather than a randomly load-balanced Service.

### Centralized Gateway

A gateway is one or more Collector instances deployed as a centralized service. Applications or agents send OTLP to the gateway via a Service, load balancer, or internal endpoint. The gateway is typically responsible for shared policy enforcement, authentication, data filtering, tail sampling, routing, and exporting to backends.

```mermaid
flowchart TB
    A[Spring Boot app A] --> G1[Collector gateway]
    B[Spring Boot app B] --> G1
    C[Spring Boot app C] --> G2[Collector gateway]
    G1 --> T[Tracing backend]
    G1 --> M[Metrics backend]
    G1 --> L[Logs backend]
    G2 --> T
    G2 --> M
    G2 --> L
```

A gateway can scale horizontally across multiple replicas. However, processors that maintain state per trace or per time window must be considered when load balancing; not every pipeline can distribute spans arbitrarily across replicas.

## Comparing Agent and Gateway

| Criterion | Near-Application Agent | Centralized Gateway |
| --- | --- | --- |
| Placement | Same pod, same node, or close to the workload. | Shared Collector service tier. |
| Primary goal | Collect near the source, reduce direct connections, and process locally. | Manage shared policies, security, processing, and centralized routing. |
| Local metadata | Easy to enrich node, pod, host, and runtime info at the source. | Can receive metadata from agents or detect gateway environment metadata; does not automatically know all source workload details. |
| Resources | Distributed per node/pod; sidecars can increase per-pod overhead. | Centralized; requires sizing and scaling for total traffic. |
| Management | May require managing many agent instances and versions. | Fewer configuration points for centralized policies. |
| Failure isolation | A single agent failure usually affects only its corresponding node/pod scope. | A gateway failure can affect multiple applications without replicas and fallback mechanisms. |
| Security policy | Can filter sensitive data early before leaving the node. | Can enforce shared policies and control credentials to backends. |
| Stateful processors | Can be used for local processing, though state may be fragmented. | Suited for centralized processing if routing preserves required affinity. |

No single model fits every system. An agent is suitable when local metadata collection, reducing application connections, or near-source processing is needed. A gateway is suitable when a single control point for policies, authentication, and shared routing is needed. Many production systems combine both.

## Distinguishing Collector Agent from Java Agent

The term "agent" can be confusing because these two components operate at different layers:

| Component | Where it runs | Responsibility |
| --- | --- | --- |
| OpenTelemetry Java Agent | Loaded inside the application JVM via `-javaagent`. | Instruments bytecode and frameworks to generate telemetry. |
| OpenTelemetry Collector agent | Separate process near the application or node. | Receives OTLP, processes telemetry, enriches metadata, and forwards data. |
| OpenTelemetry Collector gateway | Separate process in a centralized tier. | Receives telemetry from multiple sources, applies shared policies, and exports to backends. |

Example end-to-end flow:

```text
Spring Boot JVM
  └── OpenTelemetry Java Agent creates spans/metrics/logs
        └── OTLP
             └── Collector agent on node
                    └── OTLP
                         └── Collector gateway
                                └── Observability backends
```

The Java Agent does not replace the Collector. It generates telemetry inside the application process; the Collector receives and processes telemetry outside that process.

## When to Choose Agent, Gateway, or Both?

| Need | Recommended Model | Reason |
| --- | --- | --- |
| Small service, few workloads, internal backend | Direct gateway | Fewer operational components, simpler path. |
| Many pods on Kubernetes, node/pod metadata needed | DaemonSet agent + gateway | Agent collects near the node; gateway handles centralized processing. |
| Per-application Collector isolation needed | Sidecar agent + gateway | Each pod has a local endpoint and smaller blast radius. |
| VM or bare-metal environment | Local agent + gateway | Agent can receive OTLP from host processes and add host metadata. |
| Tail sampling or shared routing policies needed | Gateway | Centralizes state and policies in a dedicated processing tier. |
| Prefer not to operate a separate agent tier | Direct gateway | Fewer Collector instances, at the cost of direct application dependency on the gateway. |

If applications send directly to the gateway, ensure the gateway has sufficient capacity and a highly available endpoint. If using agents, plan for managing configuration, resources, and upgrades across a larger number of instances. When combining both, clearly define what the agent does versus what the gateway does to avoid duplicating processors or sending duplicate data.

## Deploying Agents via DaemonSet or Sidecar

### DaemonSet

In Kubernetes, a DaemonSet creates one Collector agent on each eligible node. Application pods can send OTLP to a node-local endpoint. A DaemonSet fits when collecting host metrics, node metadata, or aggregating telemetry from multiple pods on the same node.

Key considerations:

- Ensure application pods route to the agent on the exact same node.
- Configure receivers to listen only on necessary interfaces; do not open ports broader than the internal network scope.
- Use the Kubernetes Downward API or an appropriate processor to enrich pod/node metadata.
- Set CPU/memory requests and limits for the agent; size according to total node load.
- Avoid load-balancing Services that send requests to an agent on another node when node-local delivery is intended.

### Sidecar

A sidecar runs in the same pod as the application. The application can send OTLP to `localhost:4317` or a configured port. This model simplifies local connectivity and isolates queues per pod, but each application replica adds another Collector, increasing total resource usage and the number of instances to upgrade.

Sidecars fit when per-workload configuration differs or per-pod telemetry isolation is required. Do not use sidecars by default for every workload if pod counts are very large and configurations are nearly identical; a DaemonSet can be more resource-efficient.

## Configuring a Collector Agent Forwarding to a Gateway

Example agent configuration receiving OTLP from applications on the same node/pod, limiting memory, and forwarding all three signals to a gateway:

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
    limit_mib: 400
    spike_limit_mib: 100
  batch:
    send_batch_size: 1024
    timeout: 5s

exporters:
  otlp/gateway:
    endpoint: otel-gateway.observability.svc.cluster.local:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/gateway]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/gateway]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/gateway]
```

`insecure: true` is shown only for trusted test networks. Production should use TLS and appropriate authentication between agent and gateway. Memory values must be adjusted to container or node limits; do not copy 400 MiB/100 MiB if your actual budget differs.

In the sidecar model, receivers can bind loopback or the pod interface depending on how the application connects. In the DaemonSet model, the node-local endpoint must be explicitly designed, such as using host networking/host ports or a verified node-local routing mechanism. Do not assume `0.0.0.0` is safe for every environment.

## Configuring a Gateway Receiving from Agents and Exporting to Backends

A gateway can receive OTLP from agents via an internal Service and send each signal to its corresponding backend:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 3000
    spike_limit_mib: 600
  batch:
    send_batch_size: 2048
    timeout: 5s

exporters:
  otlp/traces:
    endpoint: traces-backend.observability.svc.cluster.local:4317
    tls:
      insecure: true
  otlp/metrics:
    endpoint: metrics-backend.observability.svc.cluster.local:4317
    tls:
      insecure: true
  otlp/logs:
    endpoint: logs-backend.observability.svc.cluster.local:4317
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
```

This is a simplified example illustrating the gateway's role. In production, add TLS, authentication, retries, sending queues, internal telemetry, and backend-appropriate exporter settings. If a backend uses the same endpoint for multiple signals, use exporters matching the backend's protocol and routing.

## Gateway Routing and Load Balancing

A gateway can run multiple replicas behind a Kubernetes Service or load balancer. For stateless pipelines such as batching or attribute manipulation, distributing requests across replicas is generally straightforward. However, some processors need to see multiple spans belonging to the same trace to make accurate decisions.

For example, `tail_sampling` needs to gather spans of a trace within the same Collector instance during its decision window. If spans of the same trace are randomly split across gateway replicas, each replica only sees part of the trace and sampling decisions may be wrong.

When using stateful processors:

- Design trace affinity so spans with the same Trace ID reach the same gateway instance.
- Use Trace ID-based load balancing or routing compatible with your Collector deployment.
- Test behavior when replicas restart, scale, or change membership.
- Evaluate state retention duration and memory requirements for tail sampling/service graphs.
- Do not assume a standard round-robin Kubernetes Service automatically preserves trace affinity.

If the gateway only uses stateless processors, horizontal scaling is simpler. Classify your pipelines before choosing a load-balancing strategy.

## Securing the Agent-to-Gateway Path

Agents and gateways often run in the same cluster yet remain independent processes communicating over the network. Both receivers and exporters must be protected:

- Use TLS or mTLS to encrypt and authenticate connections when data crosses a trust boundary.
- Use authentication extensions or supported auth mechanisms when client verification is required.
- Restrict network policies so only authorized workloads/agents can send to receivers.
- Do not expose OTLP receivers to the Internet without appropriate protection layers.
- Do not place credentials or tokens in public configuration files; use Kubernetes Secrets or a secret manager.
- Filter or redact sensitive data before sending telemetry across broader networks.
- Grant gateway permissions to backends following the principle of least privilege.

In the example configurations, `tls.insecure: true` is solely for test networks. When enabling TLS, mount the CA/certificate/key properly and verify hostnames/SANs. When using mTLS, configure both the client exporter and server receiver according to authentication policies.

## Resources, Queues, and Reliability

Agents and gateways have different load profiles. Agents typically receive telemetry from a local group of workloads near the source; gateways receive aggregated load from many agents. Therefore, sizing should not share one set of limits.

**Agent:**

- Estimate the number of pods/applications sending to each agent.
- Set the memory limiter below container/node limits.
- Use bounded batching and queues.
- Monitor dropped/refused telemetry, CPU, memory, and export latency.
- Avoid heavy stateful processors at the node level unless necessary.

**Gateway:**

- Estimate total spans, data points, and log records across the entire cluster.
- Account for memory used by batching, exporter queues, tail sampling, and connectors.
- Scale replicas based on throughput and queue pressure.
- Use persistent queues if surviving restarts and backend outages is required, and verify storage/capacity.
- Monitor load per signal and per backend.

In-memory queues can lose data when a process restarts or is OOMKilled. Persistent queues improve durability but require storage, capacity limits, and recovery procedures. Do not treat agents or gateways as automatically guaranteeing exactly-once delivery.

## Metadata and Resource Enrichment

Agents running near workloads can detect host, container, pod, or cluster metadata. Resource enrichment must be designed to avoid mislabeling service identities or creating unnecessary unique values.

Commonly useful attributes include `service.name`, `service.namespace`, `service.version`, `deployment.environment.name`, `k8s.namespace.name`, `k8s.pod.name`, and `host.name`, depending on the detection source and the Semantic Conventions version in use.

Do not let the gateway overwrite every application's `service.name` with the gateway's own name. The gateway should preserve the source workload's Resource and only add intermediary processing metadata when needed. If the gateway receives from multiple sources, it must preserve the ability to distinguish telemetry emitters.

## Observing the Collector Itself

The Collector must be monitored like a production service. Track at a minimum:

- Memory, CPU, restarts, and OOM events.
- Telemetry accepted/refused by receivers.
- Export requests, export failures, and latency.
- Queue size, capacity, and dropped data.
- Span/data point/log record counts per pipeline.
- Retries and connection errors to gateways/backends.
- Replica count, load distribution, and recovery time after incidents.

Internal metric names can vary by Collector version and distribution. Inspect the internal telemetry of the running binary and build dashboards from actual observed metrics rather than copying names from another version.

## Testing the Topology Before Deployment

For Java/Spring Boot, you can verify step by step:

1. Start the application with the Java Agent or SDK and configure OTLP to the agent/gateway.
2. Confirm the Collector receiver ingests traces, metrics, and logs.
3. If using an agent, confirm the agent exporter forwards data to the gateway.
4. Confirm the gateway receives the data and exports to the right backends.
5. Verify Resource preserves accurate `service.name`, version, namespace, and environment.
6. Generate burst load to observe queues, memory limiter behavior, and dropped telemetry.
7. Temporarily stop the gateway/backend to test retries and recovery.
8. Scale gateway replicas to verify load distribution and trace affinity with stateful processors.
9. Verify TLS/authentication and network policies from real workloads.

In test environments, use a debug exporter on the agent or gateway to identify at which hop data is lost. Do not leave verbose debug output enabled long-term in production as it may expose sensitive payloads or attributes.

## Common Deployment Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Application cannot connect to agent | Wrong port, receiver bound to wrong interface, or sidecar not ready. | Check endpoint, readiness, and pod/node networking. |
| Pod sends to an agent on a different node | Using a shared load-balancing Service for a DaemonSet. | Use verified node-local routing. |
| Agent receives telemetry but gateway does not | Wrong exporter endpoint, DNS, TLS, or network policy. | Check agent exporter config and connectivity to gateway. |
| Gateway receives data but backend is empty | Backend exporter error or target pipeline unconfigured. | Use debug exporter and inspect gateway exporter/queue. |
| Tail sampling produces incomplete traces | Same trace distributed across multiple gateway replicas. | Route by Trace ID to preserve affinity. |
| Gateway is OOMKilled | Undersized limits, large queue/tail sampling state, or load exceeds capacity. | Measure memory, reduce state, tune queues, and scale replicas. |
| Duplicate telemetry | Both agent and gateway export to backend, or duplicated fan-out branches. | Establish a single final export point per pipeline. |
| Resource assigned to wrong service | Gateway overwrites source metadata or agent detection is misconfigured. | Preserve source workload Resource and inspect Resource processors. |

## Principles for Choosing a Model

- Use a direct gateway when the topology is small and you want fewer operational components.
- Use an agent when near-workload collection, node/pod metadata, or smaller blast radius is needed.
- Combine a DaemonSet/sidecar agent with a gateway when balancing distributed collection and centralized policies.
- Distinguish the Collector agent from the Java Agent: one processes telemetry outside the JVM, while the other instruments inside the JVM.
- Configure appropriate memory limiters and batching at each tier; size agents and gateways separately.
- Use trace affinity when gateways run stateful processors such as tail sampling.
- Protect OTLP receivers and agent-to-gateway paths with TLS/authentication/network policies.
- Monitor internal telemetry and test outages, bursts, scaling, and retries before production.

The agent and gateway models are not mutually exclusive. Placing an agent near applications enables local telemetry intake and metadata enrichment, while a gateway provides a centralized processing, security, and routing tier. With Java/Spring Boot, the Java Agent or SDK generates telemetry; a Collector agent can receive OTLP at the node/pod level and forward to a gateway; the gateway exports to traces, metrics, and logs backends. Choose your topology based on scale, metadata requirements, processor state, resources, and security boundaries, then test the entire path before going live.
