# Data Convergence Requirement for Collector Tail Sampling

## Learning Objectives

After this lesson, learners can:

- Explain why tail sampling needs to see spans belonging to the same trace before deciding.
- Design pipelines so that all spans of a trace converge on the same tail-sampling Collector instance.
- Distinguish standard load balancing from consistent routing by trace ID.
- Use the OpenTelemetry Collector load-balancing exporter to distribute traces across a tail-sampling pool.
- Choose where to place the tail-sampling processor across agent, gateway, and Collector pool architectures.
- Estimate `decision_wait`, `num_traces`, new trace arrival rate, and required memory.
- Recognize failures caused by traces split across Collectors, late-arriving spans, membership changes, or premature head sampling.
- Test trace convergence and sampling decision quality in a multi-service environment.

## Context

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context, then exporting telemetry through the Collector to diagnose cross-service request flows.

Tail sampling decides whether to keep or drop a trace after the Collector has gathered the spans of that trace. For example, a system can keep traces if a request errors, takes longer than one second, or carries a business attribute requiring investigation. To decide accurately, the tail sampler must see enough relevant spans. If spans of the same trace are sent to multiple independent Collector instances, each instance sees only a portion of the trace and can make an inaccurate decision.

Therefore, **data convergence** is a core architectural requirement: every span with the same trace ID must reach the same tail-sampling decision point within the time window required to decide. This lesson focuses on routing, Collector topology, and pool operations to maintain that condition.

## 1. Why Does Tail Sampling Need the Full Trace?

Head sampling decides when a span starts. Tail sampling waits until enough data is available to evaluate characteristics of the trace, such as:

- Whether any span ended with status `ERROR`.
- Whether the total duration of the trace exceeds a latency threshold.
- Whether the trace has a span carrying a specific attribute, such as payment operation type or a critical service name.
- Whether the trace belongs to a baseline ratio sample.

These conditions may appear only on a child span or near the end of a request. For instance, `orders-api` finishes normally while a call to `payment-api` times out. If the tail sampler receives only `orders-api` spans, it may remain unaware that the trace actually failed downstream.

### 1.1. The Tail-Sampling Processor Holds State by Trace ID

The tail-sampling processor buffers received spans by trace ID for a period of time. When the decision time arrives, the processor evaluates policies across the collected span set and decides whether to keep or drop the trace.

Because the processor keeps state locally in the memory of a Collector instance, two independent instances do not automatically share pending span sets. If a trace is split, neither instance has enough data to evaluate the full trace accurately.

### 1.2. Example of a Split Trace

Suppose a request generates these spans:

```text
Trace T-123
  orders-api: SERVER POST /orders
  orders-api: INTERNAL order.submit
  inventory-api: CLIENT GET /items/{sku}
  inventory-api: SERVER GET /items/{sku}
  payment-api: CLIENT POST /authorizations
  payment-api: SERVER POST /authorizations  status=ERROR
```

If the first three spans arrive at Collector A and the payment spans arrive at Collector B:

- Collector A does not see the payment error.
- Collector B does not see the full duration or trace structure.
- Both Collectors may evaluate the same trace ID as two incomplete datasets.
- The backend may receive a trace missing spans; even though retained parts still carry the same trace ID, spans dropped by one sampler cannot be restored at the backend.

Only routing the same trace ID to a single tail-sampling instance lets the processor evaluate spans as one unit.

## 2. The Trace ID Convergence Principle

For tail sampling to work properly across a pool of multiple Collector instances, ensure:

1. Spans belonging to the same trace share the same trace ID throughout propagation.
2. Before the tail-sampling processor, a routing layer distributes traffic by trace ID.
3. All spans of that trace are forwarded to the same Collector instance while the trace is being accumulated and decided.
4. The receiving Collector has enough time and capacity to wait for arriving spans.
5. Pool changes or Collector redeployments do not split active traces uncontrollably.

This is a stable-key routing requirement. Standard round robin simply distributes requests or batches sequentially across endpoints; it does not guarantee that two batches containing spans of the same trace reach the same instance.

### 2.1. Trace ID as the Routing Key

The Trace ID is the shared identifier of a trace, preserved as context propagates across services. The OpenTelemetry Collector's load-balancing exporter can use `routing_key: traceID` to select destinations based on trace ID.

When using consistent hashing, the same trace ID is typically mapped to the same endpoint under a given membership configuration. Different traces can be spread across multiple Collector instances to scale processing capacity.

Do not route by:

- Span ID, because every span in a trace has a different span ID.
- Service name, because one trace can traverse multiple services.
- Application pod name or hostname, because one trace can cross multiple instances.
- Request arrival order, because spans can arrive out of order.

Trace ID is the proper key for keeping every span of a trace pointed to the same destination.

## 3. Collector Architecture with a Routing Layer and a Tail-Sampling Layer

A common architecture consists of three layers:

```mermaid
flowchart TD
    A[Java/Spring Boot services<br/>OTel SDK or Java Agent]
    B[Agent or regional Collector<br/>receive and batch]
    C[Trace-aware routing<br/>loadbalancing exporter: traceID]
    D1[Tail-sampling Collector A<br/>stateful processor]
    D2[Tail-sampling Collector B<br/>stateful processor]
    D3[Tail-sampling Collector C<br/>stateful processor]
    E[Trace backend]
    A --> B
    B --> C
    C --> D1
    C --> D2
    C --> D3
    D1 --> E
    D2 --> E
    D3 --> E
```

Role of each layer:

- **Application / Java agent:** creates spans, propagates trace context, and exports OTLP.
- **Agent or regional Collector:** receives telemetry close to the source, performs basic batching, and forwards to the routing layer.
- **Trace-aware routing Collector:** selects a tail-sampling instance based on trace ID.
- **Tail-sampling Collector pool:** accumulates spans, evaluates policies, and exports retained traces.
- **Backend:** stores, queries, and visualizes traces.

At low load, a single Collector instance can both receive OTLP and run the tail-sampling processor. When horizontal scaling is needed, separating the routing tier from the processing pool keeps consistent routing responsibilities clear.

## 4. Standard Load Balancing Is Not Enough

A standard HTTP/TCP load balancer can distribute connections or requests across pods via round robin. However, spans of the same trace may be exported across multiple batches, multiple connections, or different service instances.

Example:

```text
Batch 1: trace T-123, spans from orders-api  ---> Collector A
Batch 2: trace T-123, spans from inventory   ---> Collector B
Batch 3: trace T-123, spans from payment     ---> Collector A
```

Even if all three batches target the same Kubernetes Service, the load balancer does not necessarily pick the same pod. Tail samplers on A and B hold separate state and cannot merge pending trace fragments on their own.

### 4.1. Connection-Based Session Affinity Is Also Insufficient

Sticky sessions or connection affinity may pin one connection to the same pod, but a single trace can be emitted from multiple processes, multiple HTTP client connections, and multiple Collector agents. Pinning a connection does not equal pinning a trace ID.

### 4.2. Routing Must Occur Before the Tail Sampler

The trace-aware routing tier must sit ahead of tail-sampling processors in the trace path. If tail sampling already ran on separate Collectors prior to routing, the data is already fragmented and downstream tiers cannot recover dropped spans.

## 5. OpenTelemetry Collector Load-Balancing Exporter

The OpenTelemetry Collector provides a load-balancing exporter to route telemetry to multiple downstream Collector endpoints. For tail sampling, configure trace ID as the routing key.

Illustrative configuration on the routing Collector:

```yaml
exporters:
  loadbalancing:
    routing_key: traceID
    protocol:
      otlp:
        tls:
          insecure: true
    resolver:
      static:
        hostnames:
          - tail-sampler-a:4317
          - tail-sampler-b:4317
          - tail-sampler-c:4317

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
    spike_limit_percentage: 15
  batch:

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [loadbalancing]
```

This is a condensed example for a Collector distribution that includes the load-balancing exporter and matching OTLP protocol configuration. Declare all receivers, processors, TLS, and other components fully per the Collector version being deployed. `insecure: true` illustrates unauthenticated test connections only; production requires proper CA, TLS/mTLS, and authentication configuration.

The decisive setting is `routing_key: traceID`. The exporter uses the trace ID to pick an endpoint from the list. Spans sharing the same trace ID are routed to the same target while membership/ring remains stable.

### 5.1. Choosing a Resolver

The resolver supplies the list of downstream endpoints to the load-balancing exporter. Depending on your environment, you can use:

- **Static resolver:** an explicit list of hostnames/ports in configuration.
- **DNS resolver:** obtains endpoints from DNS; ensure DNS returns actual instance addresses.

In Kubernetes, if using the DNS resolver to discover individual pods, you typically need a headless Service or service discovery mechanism that returns pod IPs. A regular ClusterIP Service may return only a virtual IP; in that case, the exporter cannot see the pod list to distribute by trace ID itself. Verify DNS resolution results directly from the Collector pod.

### 5.2. Do Not Place a Round-Robin Service Between the Routing Exporter and Tail Samplers

The load-balancing exporter has already selected the endpoint by trace ID. If that endpoint resolves to a round-robin VIP, subsequent connections or requests can still land on different pods and break convergence.

Let the exporter see the individual downstream instances, or use another routing layer capable of consistent hashing by trace ID. Do not hide the tail sampler pool behind an address that distributes traffic arbitrarily.

## 6. Configuring the Tail-Sampling Processor Downstream

Only Collectors receiving data after the routing tier run the tail-sampling processor. Example:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
    spike_limit_percentage: 15
  tail_sampling:
    decision_wait: 30s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1000
      - name: baseline-sample
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [debug]
```

This is an illustrative pipeline to explain the parameters; `debug` is suitable only for testing and inspection, not a production backend. Policies in the list are typically combined with OR logic: a trace is retained if it satisfies at least one policy. Production configurations must use components present in your Collector distribution and follow the exact schema of your running version.

### 6.1. `decision_wait`

`decision_wait` is how long the processor waits to collect spans for a trace before evaluating policies. If set too short, downstream spans or late-finishing spans may not arrive before the decision is made.

If set too long:

- Traces stay pending longer before export.
- The number of traces held in memory grows.
- Latency before traces appear in the backend increases.

Measure request duration, SDK export delay, batch intervals, network latency, and inter-service delays to select an appropriate value.

### 6.2. `num_traces`

`num_traces` limits how many traces the processor keeps in state concurrently. Estimate the number of new traces arriving within `decision_wait`, plus margin for bursts and long-running traces.

An initial estimate:

```text
traces_waiting ≈ new_traces_per_second × decision_wait_seconds
```

For example, 1,000 new traces/second with a 30-second `decision_wait` yields roughly 30,000 waiting traces under steady traffic. Set `num_traces` higher than the expected level with headroom for bursts. This is only an estimate; traces can span beyond the wait window and each trace varies in span count and byte size.

### 6.3. `expected_new_traces_per_sec`

This parameter helps the processor estimate the arrival rate of new traces to size internal data structures. Set it close to actual load and update it when traffic shifts significantly. It does not replace the `num_traces` limit or memory monitoring.

### 6.4. Policies Depend on Converged Data

The `status_code` policy needs to see the span with error status; the `latency` policy needs enough timestamps to evaluate duration; attribute policies need the span carrying the corresponding attribute. If the span containing the decisive signal is routed to another Collector, the tail sampler may fail to retain the trace even though the full trace actually satisfies the policy.

## 7. SDK Head Sampling and Collector Tail Sampling

Tail sampling can evaluate only the spans that actually reach the Collector. If the SDK or Java agent already dropped spans before export, the Collector cannot recover them.

When you want the tail sampler to decide on complete traces:

- Configure the SDK/agent to record and export spans belonging to the candidate trace set.
- Avoid low head-sampling ratios ahead of the tail sampler if the goal is to keep error/slow traces that head sampling already discarded.
- Ensure participating services along the trace use compatible head sampling policies.
- Use trace-aware routing so all spans reach the same downstream tail sampler.

In a simple architecture, SDKs can use `AlwaysOn` to forward complete spans to the Collector, after which tail sampling reduces data before the backend. In systems with multiple trust domains or heterogeneous traffic sources, design explicit parent/sampling policies; do not assume remote sampled flags from every source are trustworthy.

Head sampling and tail sampling can be combined, but any head drop removes the tail sampler's chance to evaluate that trace. Define clearly which layer has authority to drop data and the operational rationale for each layer.

## 8. Late-Arriving Spans and Unordered Arrival

Spans of a trace do not necessarily arrive at the Collector in start-time order. Downstream services may finish after upstream; exporter batching, retries, network conditions, and queues also alter arrival order.

The tail sampler uses `decision_wait` to let data converge within a window. If a span arrives after the trace has already been decided:

- The late span may not be factored into already-evaluated policies.
- Exported traces may miss part of their spans.
- Late-span handling behavior depends on the processor version and related cache/decision configuration.

Do not assume increasing `decision_wait` indefinitely is the answer. Measure span arrival delay distributions, tune timeouts, improve exporters/queues, and maintain stable routing. When using decision-caching features for decisions or late traces, check the documentation for your specific Collector version.

## 9. Scaling Tail-Sampling Collectors Horizontally

The tail-sampling processor holds state in memory on each instance. When adding or removing replicas, the consistent hash ring can change and some new trace IDs may map to different endpoints.

### 9.1. Membership Changes

When adding or removing endpoints:

- New traces may map according to the updated ring.
- Traces currently accumulating may have spans sent to different endpoints if routing membership shifts mid-flight.
- Older Collectors may still hold pending state while newer endpoints receive subsequent spans.

Therefore, rollouts or scaling events must be planned. Avoid frequent membership churn when traces are long-lived or `decision_wait` is large.

### 9.2. Draining and Rollouts

A controlled deployment procedure can include:

1. Stop directing new traces to the instance about to shut down via the appropriate discovery/routing mechanism.
2. Keep the old instance running long enough to process pending traces and export results.
3. Monitor pending trace counts, queues, and export failures before terminating.
4. Update membership/ring and verify the new routing.
5. Run synthetic traces across multiple services to verify all spans converge on one instance.

Drain duration must be based on `decision_wait`, export time, and trace characteristics; do not use a fixed duration blindly across all workloads. If the platform supports graceful shutdown, configure a long enough shutdown grace period and test actual behavior.

### 9.3. Do Not Scale Based Solely on CPU

Tail samplers can be constrained by memory, pending trace count, spans per trace, and policy evaluation cost. Monitor concurrently:

- Number of traces currently held by the processor.
- Heap/RSS memory and how often the memory limiter triggers.
- Span ingest rate and trace arrival rate.
- Traces sampled/dropped per policy.
- Queues, retries, export latency, and failed spans.
- Rate of traces missing spans or experiencing late-arriving spans.

## 10. Kubernetes and Service Discovery

In Kubernetes, distinguish a service address from a list of pod endpoints.

- A ClusterIP Service provides a virtual IP; traffic may be distributed across pods by cluster networking.
- A Headless Service can return pod addresses via DNS, letting the resolver discover each downstream instance.
- A Static resolver can be used for small environments or manually managed endpoint lists.

If the load-balancing exporter needs to pick tail-sampler pods by trace ID itself, it must know the list of target endpoints. Verify DNS responses directly from the routing Collector; do not infer them merely from a Service name in YAML.

Illustrative DNS name example:

```text
tail-sampler-headless.observability.svc.cluster.local
```

The actual name depends on namespace, Service, and cluster domain. Resolver configuration must point to endpoint discovery that returns individual pods, not just a round-robin VIP.

### 10.1. Multi-Zone and Multi-Region

If a trace can cross multiple zones or regions, select one tail-sampling region per trace or use tiered routing:

1. Select a regional pool based on origin or data residency policy.
2. Within the region, route by trace ID to a single tail-sampling instance.
3. After the decision, export traces to a centralized or regional backend.

Do not send part of the spans to a tail sampler in region A and the rest to region B. If cross-region transfer is needed, establish an explicit routing/state design; independent processors do not share pending trace state across regions automatically.

## 11. Common Design Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Round robin across multiple tail-sampling pods | Spans of the same trace split across instances. | Route consistently by trace ID before the processor. |
| Using `routing_key: service` or `spanID` | Services/spans of the same trace can go to different destinations. | Use `routing_key: traceID`. |
| Placing tail sampler on per-service agents/sidecars | Each sampler sees only local trace fragments. | Forward traces to a shared routing layer and tail-sampling pool. |
| Running tail sampler before load balancing | State is created on multiple instances prior to routing. | Route first, tail-sample afterward. |
| SDK head sampling drops most spans | Collector lacks sufficient data to evaluate traces. | Retain candidate spans in SDK up to the tail-sampling tier. |
| `decision_wait` too short | Downstream spans arrive late after the decision. | Measure arrival latency and adjust the wait window. |
| `num_traces` too low | Processor faces state/memory pressure and may fail to hold enough traces. | Estimate capacity, add headroom, and scale carefully. |
| DNS returns only ClusterIP | Exporter cannot see pod list for consistent routing. | Use headless discovery or a static endpoint list. |
| Sudden scaling/rollout | Ring changes while traces are waiting. | Drain instances and manage membership cleanly. |

## 12. Testing Convergence

You cannot validate a tail-sampling architecture simply by checking that the Collector receives OTLP or that a few traces appear in the backend. You must explicitly test trace ID–based routing.

### 12.1. Synthetic Trace Across Multiple Services

Generate a request crossing at least three services, producing multiple spans across those services and sharing the same trace ID via propagation. Record which tail-sampler endpoint received each span. Expected outcome: all spans sharing the same trace ID land on a single Collector instance.

### 12.2. Testing Policies Driven by Downstream Spans

Create a trace where a span in the final service has status `ERROR` while upstream spans have no errors. Verify the tail sampler retains the entire trace after receiving the downstream span. If the trace is dropped, check:

- Did the error span reach the same tail-sampler instance?
- Did the span arrive before `decision_wait` expired?
- Did the SDK head-sample/drop the span before export?
- Does the policy match the status/attribute and does the pipeline execute the right processor?

### 12.3. Testing Pool Distribution

Send many distinct trace IDs and verify they distribute across multiple instances. Then send multiple spans sharing the same trace ID across multiple requests/batches and verify they still arrive at the same instance.

### 12.4. Testing Late-Arriving Spans

Create a downstream service with longer-than-usual processing time. Vary `decision_wait` to observe the difference between spans arriving before and after the decision. Confirm policies have sufficient data within the expected window and record the late-span rate.

### 12.5. Testing Scaling and Rollouts

Add/remove a tail-sampling replica in a test environment. Inspect pending traces, the routing ring, drain behavior, and new traces. Do not roll out to production before verifying how the platform handles old and new endpoints.

## 13. Implementation Workflow

1. **Measure the workload.** Estimate traces/second, spans/trace, bytes/trace, and span arrival latency.
2. **Choose the decision point.** Define the single Collector tier owning tail-sampling state for each trace.
3. **Design routing.** Use trace-aware load balancing with trace ID as the routing key.
4. **Verify service discovery.** Ensure the resolver sees individual downstream instances rather than just a round-robin VIP.
5. **Configure the tail sampler.** Choose `decision_wait`, `num_traces`, `expected_new_traces_per_sec`, and policies per goals.
6. **Keep candidate data in the SDK.** Avoid head sampling dropping spans before the tail sampler evaluates them.
7. **Protect resources.** Use memory limiter, batching, queues, and exporter retries appropriately; measure heap/RSS.
8. **Test convergence.** Confirm the same trace ID hits the same instance, including spans from the final service.
9. **Plan rollouts.** Drain old state and change membership in a controlled manner.
10. **Monitor operations.** Watch pending traces, late spans, policy outcomes, memory, and export failures.

## 14. Common Misconceptions

- **Tail samplers automatically merge spans across multiple Collectors.** Processors hold state locally; convergent routing must happen prior to processing.
- **Same Kubernetes Service means same Collector instance.** Services can distribute requests across different pods.
- **Sticky connections guarantee trace affinity.** A trace can span multiple connections and processes; the routing key must be trace ID.
- **Routing by service name is good enough.** A single trace typically traverses multiple services; trace ID must be used.
- **Putting tail sampling on every sidecar improves trace visibility.** Individual sidecars usually see only part of a trace.
- **Increasing `decision_wait` fixes all late spans.** Longer windows increase memory and latency; measure arrival delay and fix pipeline bottlenecks.
- **Adding replicas is always safe.** Membership shifts can remap waiting traces; drain and roll out deliberately.
- **Tail sampling recovers spans dropped by the SDK.** The Collector evaluates only the data it receives.
- **Missing spans in the backend must be a query bug.** Traces may be split, spans may arrive late, be head-sampled, or be dropped by policies.

## 15. Self-Assessment Checklist

- [ ] I can explain why tail sampling needs enough spans of a trace.
- [ ] I route by trace ID before the tail-sampling processor.
- [ ] I distinguish consistent routing from round robin and sticky connections.
- [ ] I know the load-balancing exporter and `routing_key: traceID`.
- [ ] I place the tail-sampling processor on downstream Collectors receiving converged traces.
- [ ] I configure and understand `decision_wait`, `num_traces`, and `expected_new_traces_per_sec`.
- [ ] I retain candidate spans in the SDK so the tail sampler has data to evaluate.
- [ ] I understand the risks of late-arriving spans and membership changes.
- [ ] I verify that the Kubernetes resolver sees individual pod endpoints.
- [ ] I test that the same trace ID reaches the same instance under both normal load and rollouts.

## Conclusion

Tail sampling makes reliable decisions only when the Collector sees enough of a trace's data. In multi-instance architectures, all spans sharing the same trace ID must be routed to the same tail-sampling processor; round robin, sticky connections, or service-name routing do not guarantee this. The OpenTelemetry Collector load-balancing exporter with `routing_key: traceID` is a common implementation pattern, paired with service discovery returning individual downstream endpoints. Once data converges, the tail sampler needs an appropriate `decision_wait` window, `num_traces` capacity, and processing resources aligned with trace rates. Test with multi-service traces, downstream error spans, late-arriving spans, and pool rollouts to confirm sampling decisions reflect the full trace.
