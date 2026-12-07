# Routing by Trace ID When Pipelines Are Stateful

Some OpenTelemetry Collector processors must maintain state across multiple telemetry ingestions. A prime example is **tail-based sampling**: Collector must gather spans belonging to the same trace, wait for sufficient data over a time window, and only then decide whether to keep or drop that trace. If spans of the same trace are scattered across multiple Collector instances, each instance sees only part of the trace and can make wrong or inconsistent decisions.

When scaling Collector horizontally, all spans sharing the same `traceID` must be routed to the same stateful processing instance. A common deployment pattern uses two tiers: a first-tier Collector receives OTLP and uses the `load_balancing` exporter with `routing_key: traceID`; second-tier Collectors run `tail_sampling` and export kept traces to the backend.

## 1. Why Do Stateful Pipelines Need Consistent Routing?

A stateless pipeline can process each batch independently. If one batch goes to Collector A and the next batch goes to Collector B, results are still accurate because each batch does not depend on previous data.

A stateful pipeline must retain data or decisions across multiple ingestions. For example:

- Tail sampling holds spans by trace ID until `decision_wait` expires.
- Certain metric conversion processors must observe sequences belonging to the same stream or resource.
- Trace-grouping logic needs to know which spans belong to the same trace.

With tail sampling, state lives in the memory of each Collector process. Two replicas do not automatically share a map of traces awaiting decisions. If the first span of a trace hits Collector A and the next span hits Collector B, both hold only partial data and cannot evaluate the full trace.

## 2. Why Is a Standard Round-Robin Load Balancer Insufficient?

Suppose two Collector gateways run tail sampling behind a Kubernetes Service or round-robin load balancer:

```mermaid
flowchart TD
    A[Application spans] --> LB[Round-robin load balancer]
    LB --> C1[Gateway A: tail_sampling]
    LB --> C2[Gateway B: tail_sampling]
    C1 --> D[Trace backend]
    C2 --> D
```

One request can generate spans across multiple services. OTLP export requests arriving at the load balancer can be distributed independently: span `A1` of trace T lands on Gateway A, while span `B1` of the same trace T lands on Gateway B. Each gateway holds only part of trace T in memory.

Consequences can include:

- Status- or latency-based policies miss spans containing errors or slow durations.
- The same trace can be split into multiple fragments and evaluated separately.
- The backend receives traces missing spans or broken parent/child links.
- Sampling behavior becomes unpredictable because each replica decides from a partial view.

Sticky sessions based on TCP connections or source IPs are also unreliable. Export requests can use different connections, services have different source addresses, and a single trace still traverses multiple connections.

## 3. Routing by Trace ID with the `load_balancing` Exporter

The `load_balancing` exporter from OpenTelemetry Collector Contrib uses consistent hashing to pick a downstream Collector by routing key. When configured with:

```yaml
routing_key: traceID
```

the exporter computes the destination from each span's Trace ID. Spans sharing the same Trace ID are sent to the same backend within the same resolver topology. This provides the locality required by stateful processing such as tail sampling.

The exporter discovers downstream Collectors via a resolver. Common options include:

- `static`: declares a fixed list of hostnames/ports.
- `dns`: resolves a hostname into a list of addresses, commonly used with a Kubernetes headless Service.
- `k8s`: discovers Kubernetes endpoints when supported by the component/version in use.

Trace ID routing is not batch round-robin. A given trace ID consistently hashes to one backend for a given resolver configuration. Overall load generally balances across many traces, though a single huge trace still concentrates on one Collector because it cannot be split while keeping local state.

## 4. Two-Tier Architecture for Tail Sampling

Common deployment pattern:

```mermaid
flowchart TD
    APP[Java / Spring Boot services] --> T1[Collector tier 1: OTLP receiver]
    T1 --> H[load_balancing exporter<br/>routing_key = traceID]
    H --> G1[Gateway 1: tail_sampling]
    H --> G2[Gateway 2: tail_sampling]
    H --> G3[Gateway N: tail_sampling]
    G1 --> BE[Trace backend]
    G2 --> BE
    G3 --> BE
```

The first tier does not make tail-sampling decisions. It receives telemetry from applications and distributes spans by Trace ID to the second tier. Each second-tier gateway holds state and performs tail sampling for traces routed to it.

Steps:

1. Java/Spring Boot SDK or Java agent sends OTLP to the centralized tier-1 Collector endpoint.
2. Tier-1 OTLP receiver ingests spans.
3. The `load_balancing` exporter hashes each span by Trace ID and selects a target gateway.
4. All spans sharing a Trace ID go to the same gateway while the backend list and hash configuration remain stable.
5. `tail_sampling` on that gateway collects spans, waits for `decision_wait`, evaluates policies, and decides whether to keep or drop the trace.
6. Kept traces pass through the batch processor and exporter to the backend.

Multiple tier-1 Collectors can be deployed to scale OTLP ingestion. All tier-1 instances must share the exact same routing key and consistent downstream list/identifiers so a Trace ID maps identically from every instance.

## 5. Configuring the First-Tier Collector

Example using the static resolver with two tail-sampling gateways:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512

exporters:
  load_balancing:
    routing_key: traceID
    protocol:
      otlp:
        timeout: 5s
        tls:
          insecure: true
    resolver:
      static:
        hostnames:
          - tail-sampler-1.observability.svc:4317
          - tail-sampler-2.observability.svc:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter]
      exporters: [load_balancing]
```

In this example, `load_balancing` is the current exporter type following the `lower_snake_case` naming convention. Older releases used the alias `loadbalancing`; that old alias is marked deprecated in newer upstream docs, so verify the component name in your deployed distribution/version.

`protocol.otlp` configures the OTLP exporter template used by the load-balancing exporter for each downstream target. Do not specify a fixed `endpoint` here because the load-balancing exporter overrides the endpoint with the backend address chosen by the resolver. `tls.insecure: true` is solely for test environments; production requires TLS and appropriate authentication.

### Using the DNS Resolver in Kubernetes

If gateways run behind a headless Service, a DNS resolver can fetch the address list:

```yaml
exporters:
  load_balancing:
    routing_key: traceID
    protocol:
      otlp:
        timeout: 5s
        tls:
          insecure: true
    resolver:
      dns:
        hostname: tail-sampler-headless.observability.svc.cluster.local
        port: 4317
```

The DNS resolver periodically refreshes the address list from the hostname. A headless Service must return the individual gateway endpoints; a standard `ClusterIP` Service normally provides a single virtual IP and does not expose individual replicas for consistent routing. Verify DNS resolution within the Collector's own network namespace.

## 6. Configuring the Second-Tier Collector with `tail_sampling`

The second-tier gateway receives spans distributed by Trace ID. The `tail_sampling` processor retains trace state in memory and evaluates policies after the wait window.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048

  tail_sampling:
    decision_wait: 15s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow-traces
        type: latency
        latency:
          threshold_ms: 1000

  batch:
    timeout: 5s

exporters:
  otlp:
    endpoint: traces-backend.observability.svc:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp]
```

This example keeps traces containing error spans or exceeding the latency threshold. Verify policy syntax and fields against the `tail_sampling` processor version in your binary. Place `tail_sampling` before `batch` so `batch` only groups spans retained after sampling decisions.

`decision_wait` is how long the processor waits for additional spans before deciding. `num_traces` caps how many trace states can be held; `expected_new_traces_per_sec` estimates incoming trace load. The numbers in the example are not universal defaults; size them according to trace rate, spans per trace, attribute size, and wait duration.

## 7. Do Not Let Head Sampling Drop Traces Before Collector

Tail sampling can only evaluate spans that actually reach Collector. If the SDK/Java agent drops traces upstream via head sampling, Collector cannot recover spans that were never exported.

In an architecture needing tail sampling:

- Configure the SDK/agent to record and export candidate traces to Collector.
- Avoid low head-sampling rates ahead of the tail-sampling tier.
- Verify parent-based sampling does not unintentionally drop spans due to remote parents with a false sampled flag.
- Let the tail-sampling gateway make final keep/drop decisions per policy.

For example, the Java agent can initially use the `always_on` sampler:

```bash
OTEL_TRACES_SAMPLER=always_on
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-agent-or-tier1:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

`always_on` can sharply increase outbound telemetry because every candidate trace is recorded. Size the SDK, tier-1 agent/Collector, network, and tail-sampling gateways for full volume. Enabling tail sampling in Collector while aggressively head-sampling in the SDK prevents tail policies from seeing complete traces.

## 8. Why Must All Spans of a Trace Stay on the Same Gateway?

Suppose trace T consists of three spans:

| Span | Service | Send Time | Desired Gateway |
|---|---|---|---|
| `A` | `checkout-api` | 10:00:00.100 | Gateway 1 |
| `B` | `payment-api` | 10:00:00.250 | Gateway 1 |
| `C` | `inventory-worker` | 10:00:02.000 | Gateway 1 |

When all three spans share the same Trace ID, `routing_key: traceID` sends them to the same backend Collector. Gateway 1 sees the entire trace before the decision window closes and evaluates status/latency on a complete trace.

If `A` hits Gateway 1 while `B` and `C` hit Gateway 2, each tail sampler decides on incomplete data. For instance, Gateway 1 misses the payment error; Gateway 2 misses the root request and may lack overall duration. Both might drop the trace or export inconsistent fragments.

## 9. Choosing `decision_wait` and Trace State Capacity

`decision_wait` must be long enough for downstream services and async workers to emit their spans. If too short, late-arriving spans may be excluded from the initial decision. If too long, the processor holds state longer, increasing memory footprint and delay before traces are exported.

When sizing:

1. Measure peak new-trace rates.
2. Measure the time distribution from the first span to the last span of a trace.
3. Choose `decision_wait` from trace completion tail latency and acceptable telemetry delay.
4. Estimate concurrent traces to retain—at minimum multiplying new-trace rate by the wait window and adding burst headroom.
5. Estimate memory from trace count, spans/trace, and attribute/event sizes.
6. Monitor evictions, drops, queue pressure, and memory usage under realistic load.

For example, if a system sees roughly 800 new traces/second with a 15-second `decision_wait`, pending traces may average around 12,000 under steady load; bursts, long traces, and late spans require extra headroom. Do not treat this simple multiplication as final sizing without measuring actual state size.

## 10. Topology Changes Can Alter Routes

Consistent hashing ensures tier-1 instances sharing a resolver view map a trace ID to the same gateway. However, when the backend list changes due to scale up/down, deploys, or DNS updates, a subset of routing keys will remap to different backends.

Particular risk arises if topology changes while a trace is still emitting spans:

- Initial spans route under the old gateway list.
- Backend membership changes.
- Late spans route under the new list and may hit a different gateway.
- The two gateways hold separate state, splitting the trace during the transition.

Mitigate this risk by:

- Keeping backend lists and resolver configs identical across all tier-1 replicas.
- Avoiding continuous membership churn inside active tail-sampling windows.
- Using controlled rollouts/scaling, watching DNS propagation and drain times.
- Keeping old gateways up long enough to finish pending traces when architecture permits.
- Testing scaling and deploys while long or async traces are active.

If backend lists change frequently and traces must be dispatched atomically before choosing a backend, evaluate the `groupbytrace` processor in an appropriate tier. That processor buffers traces in memory, adds latency, and must exist in your binary; it does not replace ensuring initial spans reach a single tier capable of grouping them.

## 11. Cases Requiring Other Routing Keys

`traceID` fits spans and trace-correlated logs, but is not a universal routing key for all signals.

| Data or Processing | Routing Key to Consider | Reason |
|---|---|---|
| Tail sampling traces | `traceID` | All spans of a trace must reach the same tail sampler |
| Trace-linked logs | `traceID` | Log records carrying a Trace ID can co-locate with their trace |
| Span metrics per service | `service` | Keeps spans of the same service on one Collector for consistent aggregation |
| Metric streams | `streamID` or key matching metric semantics | Keeps points of the same stream in one place; honors single-writer principle |
| Metrics by metric name | `metric` | Fits processing that aggregates by metric name |

The load-balancing exporter does not support `traceID` as a routing key for metrics. Do not feed metrics into a `traceID`-routed pipeline expecting proper partitioning. When exporting metrics from multiple Collectors, pay close attention to the single-writer principle to prevent multiple writers from updating the same time series.

## 12. Trace ID Routing Is Not the Routing Processor

Collector has routing processors/connectors to classify data by conditions or attributes. They solve a different problem from the load-balancing exporter:

- Routing processors/connectors select pipelines or destinations based on data conditions.
- The `load_balancing` exporter selects a downstream Collector based on a routing key and resolver.
- `routing_key: traceID` maintains locality for the same trace across multiple gateway instances.

If you only need to route logs by `severity` or `service.name`, attribute-based routing may fit. If you need a tail sampler to receive every span of a trace, use the `load_balancing` exporter by Trace ID in front of the stateful processor tier.

## 13. Observing the Exporter and Tail-Sampling Gateway

Do not just check whether traces appear in the backend. Monitor both the routing tier and the stateful tier.

At the first tier:

- Number of downstream backends discovered by the resolver.
- Export latency to each backend.
- Send failures, retries, and full queues.
- DNS/resolver updates and when backend lists change.
- Load balance across gateways; hashing uses keys rather than measuring live backend load.

The `load_balancing` exporter exposes internal metrics such as `otelcol_loadbalancer_num_backends` and `otelcol_loadbalancer_backend_latency` in versions that provide them. Verify exact names and labels for your version.

At the tail-sampling tier:

- Traces currently held and decisions made.
- Traces evicted or dropped due to capacity/memory.
- Decision wait times and post-sampling export latency.
- Memory usage, queue size, exporter failures, and Collector restarts.
- Keep ratio per policy.

If one gateway receives unusually high load, inspect Trace ID distribution, oversized traces, resolver topology, and whether one service dominates trace volume. Consistent hashing distributes keys; it does not split one giant trace across gateways.

## 14. Resilience, Queues, and Gateway Failures

The load-balancing exporter creates sub-exporters per downstream endpoint. Queues, retries, and timeouts can be configured on the overall exporter and on the child OTLP exporter. Read the documentation for your exact version, as defaults and persistent queue support vary.

Design points:

- Timeouts must accommodate network and load without stalling requests too long.
- Retries need limits and backoff so incidents do not amplify.
- Sending queues absorb brief outages at the cost of memory or disk.
- When a downstream endpoint disappears, the resolver must update the backend list; the static resolver requires manual config updates.
- When all endpoints fail and retries exhaust, telemetry can still be lost.
- When backends are added/removed, the consistent hash ring can remap some Trace IDs.

Do not assume the load-balancing exporter automatically fails over traffic to another healthy endpoint on every error. Verify retry, queue, and resolver policies in your running version; test abrupt single-gateway stops.

## 15. Securing Inter-Tier Transport

Both Collector tiers typically live inside an internal network, yet inter-tier OTLP still requires controls:

- Use TLS or mTLS if cluster/region security requires mutual authentication.
- Open OTLP ports only to authorized tiers or workloads.
- Manage certificates and rotation along with gateway lifecycles.
- Do not use `tls.insecure: true` in production without an explicit security decision.
- Restrict debug exporters and verbose logging, as they can print sensitive telemetry.
- Protect resolver/DNS/Kubernetes permissions to prevent routing to unintended endpoints.

## 16. Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Trace appears missing spans | Spans split across multiple tail-sampling gateways | Check `routing_key`, tier-1 path, and resolver view |
| Tail sampler drops traces that should be kept | Error/slow span arrived after decision or was head-sampled upstream | Check SDK sampler, `decision_wait`, and span arrival times |
| One gateway overloaded | Skewed Trace ID distribution, huge traces, or mismatched backend lists | Monitor backend latency, memory, and resolver membership |
| Same trace appears on two gateways | Tier-1 replicas have differing resolvers/configs or topology changed mid-trace | Compare config hashes, DNS results, and scale timestamps |
| Load-balancing exporter fails to start | Component missing from binary or resolver cannot find endpoints | Check `otelcol components`, DNS/RBAC, and startup logs |
| Downstream gateway receives no OTLP | Wrong port, protocol, TLS, or network policy | Inspect OTLP receiver and tier-1 connectivity |
| Traces lost on gateway restart | Tail-sampling state lives in memory or queues lack durability | Inspect restarts, sending queues, and replay behavior |
| Adding a replica briefly causes missing spans | Consistent hash remaps keys when backend membership changes | Control rollouts/scaling and watch traces in the decision window |
| Metrics duplicated/out-of-order | Multiple Collectors writing the same metric stream | Design service/stream routing and single-writer ownership |
| Logs do not co-locate with traces | Logs lack Trace IDs or context injection is missing | Check log correlation and `traceID` presence |

## Deployment Checklist

- [ ] Identify which processors require all data for a given trace or stream.
- [ ] Place stateful tail sampling in a gateway tier behind trace-aware routing.
- [ ] Use the `load_balancing` exporter with `routing_key: traceID` for traces.
- [ ] Ensure all spans of a trace pass through the same tier-1 routing path.
- [ ] Synchronize resolver/backend membership and configs across tier-1 replicas.
- [ ] Choose an appropriate static, DNS/headless, or Kubernetes resolver.
- [ ] Configure SDKs/agents not to head-sample away traces needed by tail sampling.
- [ ] Size `decision_wait`, `num_traces`, memory, and queues from actual load.
- [ ] Place `tail_sampling` before `batch` in the gateway pipeline.
- [ ] Plan for topology changes, rollouts, draining, and late spans.
- [ ] Never use `traceID` routing for metrics; follow the single-writer principle.
- [ ] Monitor backend counts, backend latency, queues, dropped/evicted traces, and export failures.
- [ ] Test gateway failures, resolver updates, scale up/down, and long/async traces.
- [ ] Protect inter-tier OTLP with appropriate network policies and TLS.

Routing by Trace ID keeps all spans of a trace on the same Collector instance so tail sampling and other stateful processors have complete data. The two-tier pattern—using the `load_balancing` exporter in tier 1 and `tail_sampling` in tier 2—solves Trace ID distribution while still allowing gateway scaling. For stable operations, keep resolvers consistent, avoid upstream head sampling, size trace state carefully, and manage topology changes and downstream failures.

## References

- [OpenTelemetry Collector: Gateway deployment pattern](https://opentelemetry.io/docs/collector/deploy/gateway/)
- [OpenTelemetry Collector Contrib: Load Balancing Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/loadbalancingexporter)
- [OpenTelemetry Collector: Agent-to-gateway deployment pattern](https://opentelemetry.io/docs/collector/deploy/other/agent-to-gateway/)
- [OpenTelemetry Collector Contrib: Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor)
