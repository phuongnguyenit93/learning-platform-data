# Routing Spans of the Same Trace to the Same Tail Sampling Decision Point

Tail sampling only makes reliable decisions when a single processor sees enough spans of the same trace. A distributed request can traverse multiple services, each sending spans to a different collector replica. If replicas decide sampling independently, a trace can fragment: the first collector sees only the root span, the second sees only database call spans, and the third sees only spans in the payment service. Each lacks the context to evaluate the entire trace.

In Jaeger v2, the processing pipeline is built on the OpenTelemetry Collector. A common pattern uses an OTLP ingestion tier as a distribution point, routing by trace ID to a collector in the tail sampling tier before applying policies and writing kept data to Jaeger storage. Routing must remain consistent: all spans sharing the same trace ID must reach the same decision point for as long as the trace is being collected.

This lesson focuses on why trace affinity is needed, how to lay out the distribution and tail sampling tiers, illustrative configuration using the load-balancing exporter, SDK requirements, and operating during scaling or replica changes in Kubernetes.

## 1. Why Does Tail Sampling Need Sufficient Spans of a Trace?

Head sampling decides whether to keep or drop a trace right when it starts. This decision is fast and memory-light, yet usually happens before knowing which services the request will touch, whether it will fail, or whether it will suffer high latency.

Tail sampling defers the decision until the collector has received part or most of a trace's spans. Policies can be based on:

- Span or trace error status.
- Total trace duration or critical span duration.
- Attributes such as service, tenant, environment, or request type.
- A probabilistic ratio to retain a portion of remaining traces.
- Combinations of multiple conditions, such as always keeping error and slow traces while sampling only a small percentage of normal traces.

To apply these policies, the tail-sampling processor must gather spans sharing the same trace ID into one state space. It holds spans in memory during the decision wait window, evaluates policies, and forwards selected traces to the exporter. If spans are split across multiple processor instances, each instance may decide from an incomplete dataset.

For example, a checkout request trace has three spans:

~~~text
Trace ID = T

api-gateway
└── SERVER  POST /checkout
    └── CLIENT  POST /payments
        payments
        └── SERVER  POST /payments
            └── CLIENT  SQL UPDATE
~~~

If the gateway span reaches sampler A, the payments span reaches sampler B, and the database span reaches sampler C, no sampler sees the full path. Sampler A may not know payment failed; sampler B may not know the overall request was slow; sampler C sees only the SQL operation. A trace must converge on a single decision point before applying tail-sampling policies.

## 2. Distinguishing Standard Load Balancing from Trace-Aware Routing

Standard load balancers typically distribute individual connections or requests via round-robin, least-connections, or load metrics. This works well for stateless APIs, but does not guarantee that spans of the same trace reach the same collector.

**Trace-aware routing** selects a destination based on trace ID. Given the same set of endpoints and the same routing algorithm, spans carrying the same trace ID map to the same sampler instance. The OpenTelemetry Collector includes a load-balancing exporter supporting trace ID routing keys; this component is commonly used in the distribution tier in front of the tail-sampling tier.

| Distribution Method | Destination Selection Key | Impact on Tail Sampling |
|---|---|---|
| Round-robin | Request or connection turn | Spans of the same trace may land on multiple samplers |
| Random | Random destination choice | Does not preserve trace affinity |
| By service name | Service name | Services in the same trace may route to different samplers |
| By trace ID | Trace ID | Spans of the same trace converge on the same sampler while membership is stable |

Do not use `service.name` as a substitute key for trace ID. A single trace typically crosses multiple `service.name` values; the goal is grouping spans per trace, not grouping all traces of one service. Nor should you rely on spans sharing the same parent ID: traces can have multiple branches, span links, or async flows while still belonging to the same trace.

## 3. Two-Tier Architecture: Distributor and Tail-Sampling Tier

An architecture with trace affinity typically splits into two roles:

~~~text
Applications / OpenTelemetry SDK
            |
            | OTLP
            v
Distributor Collector
  OTLP receiver
      |
      v
  Load-balancing exporter
  routing key = trace ID
      |
      +-----------------------------+
      |              |              |
      v              v              v
Sampler A        Sampler B        Sampler C
OTLP receiver    OTLP receiver    OTLP receiver
tail_sampling    tail_sampling    tail_sampling
      |              |              |
      v              v              v
batch/export     batch/export     batch/export
      |              |              |
      +--------------+--------------+
                     |
                     v
              Jaeger storage
                     |
                     v
                Jaeger Query
~~~

The distributor receives traces and distributes them by trace ID. Sampler replicas hold trace state in memory, wait for spans to arrive, apply policies, and forward kept traces to storage. Jaeger Query reads from the backend written to by the samplers.

In this deployment, the distributor does not need to decide whether to keep or drop traces. Its job is routing data to the right sampler. The tail-sampling processor should not sit before the routing point if distributor replicas lack a mechanism to gather full traces; if every distributor tail-samples on its own, the fragmentation problem persists.

Both roles can use an appropriate OpenTelemetry Collector distribution, or a Jaeger v2 image if that image contains all needed components. Do not assume every Jaeger v2 image includes the load-balancing exporter or tail-sampling processor. Verify which components are compiled into the exact image/release; if missing, use a Collector distribution carrying those components as the distribution or sampling tier.

## 4. Routing by Trace ID with the Load-Balancing Exporter

The OpenTelemetry Collector's load-balancing exporter can choose destinations based on a routing key. For traces, set the routing key to trace ID so all spans sharing a trace reach the same sampler while the endpoint set remains unchanged.

Illustrative distributor configuration example:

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
    spike_limit_mib: 256
  batch:
    send_batch_size: 1024
    timeout: 1s

exporters:
  loadbalancing:
    routing_key: traceID
    protocol:
      otlp:
        timeout: 5s
        tls:
          insecure: true
    resolver:
      dns:
        hostname: jaeger-tail-sampler
        port: 4317
        interval: 5s
        timeout: 1s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [loadbalancing]
~~~

This is a reference structure. Field names, protocol schema, resolvers, and TLS declarations must be verified against the packaged load-balancing exporter version. In production, do not use insecure TLS if connections require encryption and authentication. The DNS endpoint must resolve to the sampler replica set via a mechanism supported by the resolver.

Batching at the distributor can group spans from multiple traces into a single export call. The load-balancing exporter must route each trace by its routing key rather than sending an entire multi-trace batch to an arbitrary sampler. Verify the semantics of your component version; the goal is for the same trace ID to always map to the same destination.

Do not put a standard round-robin Kubernetes ClusterIP Service as the sole OTLP target and assume you have trace affinity. ClusterIP can select pods at the connection layer without inspecting trace IDs. When consistent routing is needed, use a resolver and endpoint discovery compatible with the load-balancing exporter—typically DNS/headless Services or a managed endpoint list.

## 5. Tail Sampling Pipeline on Sampler Replicas

Each sampler replica receives traces routed by the distributor, collects spans, and evaluates policies. Illustrative example:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
    spike_limit_mib: 512
  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    expected_new_traces_per_sec: 2000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow-traces
        type: latency
        latency:
          threshold_ms: 1500
      - name: baseline-sample
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
  batch:
    send_batch_size: 1024
    timeout: 1s

exporters:
  jaeger_storage_exporter:
    trace_storage: primary

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [jaeger_storage_exporter]
~~~

This example illustrates keeping error traces, keeping traces slower than a threshold, and probabilistically sampling the remainder. Policy combination, evaluation order, field names, and option meanings must be verified against the documentation for your specific tail-sampling processor version. You must declare the storage extension for the primary backend and the query extension if using Jaeger UI/API. `memory_limiter` sits before `tail_sampling` to protect memory while the processor buffers pending traces.

Key points to understand clearly:

- `decision_wait` is how long the processor waits for spans to arrive before deciding. Too short risks missing late spans; too long increases memory usage.
- `num_traces` caps how many traces the processor holds in a waiting state; must reflect trace rate and the decision window.
- `expected_new_traces_per_sec` helps estimate capacity and allocate internal data structures for incoming trace velocity.
- Batching after `tail_sampling` groups spans of kept traces before writing to storage.
- If a sampler receives an incomplete trace, latency or status policies can mis-evaluate.

Do not copy example values into production without measuring traces/sec, spans/trace, span sizes, and late-span delays. Tail sampling is stateful processing; memory limits and decision windows must be designed alongside host capacity.

## 6. Ensuring SDKs Do Not Drop Traces Before the Collector

Tail sampling can only evaluate data that reaches the collector. If the SDK uses a head sampler to drop traces before export, the distributor never receives those spans and cannot recover them.

When centralized tail sampling is the goal, configure SDKs to export traces needing evaluation. A common choice is the `AlwaysOn` sampler in applications or a parent-based config aligned with the system's context propagation policy. If an upstream service sends a false sampled flag and downstream SDKs use a parent-based sampler, child spans may likewise not be recorded/exported.

Check all of the following:

- Samplers in each service and Java agent or SDK.
- W3C Trace Context or propagator in use.
- Whether the `traceparent` header is injected/extracted across gateways, proxies, and message brokers.
- Whether any service accidentally overrides the sampled flag or starts a new root trace.
- Whether the SDK exporter sends spans to the right distributor endpoint.

Do not enable `AlwaysOn` blindly across every environment. Head sampling may be necessary to cap costs or protect applications. If combining head and tail sampling, explicitly specify which traces may be dropped upfront and which the tail sampler decides; never expect the tail sampler to see 100% of traces when upstream is already sampling.

## 7. Trace Affinity Must Remain Stable Throughout a Trace's Lifecycle

Trace ID routing only preserves affinity when distributors and samplers share the same endpoint set and routing state. If endpoint membership changes mid-trace, later spans may map to a different sampler.

Example:

~~~text
10:00:00  Trace T is routed to Sampler A
10:00:02  Sampler A holds initial span and waits decision_wait
10:00:04  Sampler B is added to endpoint pool
10:00:05  Next span of Trace T is routed per new ring
          -> may land on Sampler B
~~~

Consistent hashing limits how many traces relocate during membership changes, yet does not guarantee an active trace stays on the same sampler in every situation. When the endpoint pool shifts, a subset of keys remaps. If a trace shifts between replicas, each replica may hold partial spans and decide independently.

Operational principles:

- Keep sampler membership stable at least over the duration of the decision window plus late-span arrival margin.
- Scale on a planned schedule; avoid continuously flapping replica counts during brief traffic fluctuations.
- Use controlled rolling updates and PodDisruptionBudgets to avoid losing multiple samplers simultaneously.
- Remove a pod from endpoint discovery before stopping new traffic ingestion, then wait to drain in-flight buffered traces if the component supports draining.
- Do not assume in-memory tail-sampling state transfers to another pod when a pod restarts.
- Monitor endpoint resolvers, ring updates, rebalances, and export errors during rollouts.

The tail-sampling processor usually keeps state in process memory. If a sampler restarts or a pod disappears abruptly, pending traces can be lost or miss spans. Distributors cannot restore that state simply by routing later spans to another replica.

## 8. Scale-Out Decisions and Consistent Hashing Limitations

Adding sampler replicas increases parallel trace processing capacity, yet replica count alone does not determine capacity. Consider CPU, memory, pending trace count, spans/s, average spans per trace, decision wait, and storage export throughput.

Consistent hashing limits the blast radius of keys moved when adding/removing endpoints, yet some traces still shift. DNS membership updates may not reach all distributors simultaneously due to caching and resolver refresh intervals. During convergence, two distributors can hold different routing tables and send spans of the same trace to two different samplers.

To mitigate risks:

1. Change sampler membership incrementally and allow resolvers to converge.
2. Reduce or pause topology changes during tests requiring high trace completeness.
3. Calculate drain duration from `decision_wait` plus late-span margin and export duration.
4. Use readiness probes so pods only enter endpoint discovery after initializing config and becoming ready to receive traces.
5. Verify distributor replicas see equivalent sampler endpoint sets.
6. Measure split-trace or missing-span rates during membership transitions.

Do not scale samplers solely based on CPU. If the storage exporter is the bottleneck, adding samplers can increase write concurrency and overwhelm the backend. If incoming traces exceed capacity, adjust replica count, memory budgets, sampling policies, and storage throughput together.

## 9. Deploying on Kubernetes

A typical deployment includes these workloads:

- Distributor Deployment receiving OTLP from applications.
- Sampler Deployment running the tail-sampling processor.
- Headless Service or endpoint discovery mechanism so distributors discover individual sampler replicas.
- Jaeger storage and query tier, either co-located or separated from samplers depending on architecture.

Relationship diagram:

~~~text
Applications
     |
     v
jaeger-distributor Service
     |
     v
Distributor Deployment
     |
     | load-balancing exporter / traceID
     v
jaeger-tail-sampler Headless Service
     |
     +---- sampler-0
     +---- sampler-1
     +---- sampler-2
               |
               v
          Jaeger storage
               |
               v
            Query/UI
~~~

Example headless Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-tail-sampler
spec:
  clusterIP: None
  selector:
    app: jaeger-tail-sampler
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
      protocol: TCP
~~~

Selectors must match the sampler pods' labels. A Headless Service provides DNS records for endpoints; the load-balancing exporter's resolver must be configured to discover the right addresses and port. Test DNS resolution from distributor pods, not just from an operator workstation. If TLS is enabled, certificates must match the DNS names the exporter connects to.

Readiness probes should reflect that the sampler has initialized its pipeline and can accept traces. Liveness probes should not restart pods simply because backend storage is temporarily slow if doing so causes restart loops. Configure suitable resource requests/limits, PodDisruptionBudgets, and anti-affinity so samplers do not all land on a single node when high availability is required.

A regular ClusterIP Service can be used for clients that do not need trace affinity. For a load-balancing exporter picking endpoints by trace ID, endpoint discovery must return distinct sampler replicas. If the exporter only sees a single ClusterIP, Kubernetes networking can distribute connections without regard to trace ID and break affinity.

## 10. Data Protection and Decision Accuracy

Tail sampling is often used to keep error or slow traces, so skewed or missing data can distort decisions:

- Missing server spans can make a trace appear error-free.
- Missing slow spans can prevent a trace from reaching the latency threshold.
- Missing resource attributes can prevent service or tenant policies from matching.
- Clock skew can make durations and span ordering unreliable.
- SDK sampling can drop traces before they reach the sampler.
- Missing routing keys or invalid trace IDs can prevent the exporter from selecting an appropriate destination.

Verify trace IDs, resource attributes, statuses, timestamps, and propagation before tuning policies. If policies rely on client-supplied attributes, validate or normalize them at trust boundaries so clients cannot inject labels to manipulate storage retention.

Tail sampling also does not replace data protection policies. Attributes, events, and exception messages can contain sensitive information. Redaction must happen before sending data to unauthorized destinations, while ensuring stripping data does not remove attributes required by sampling policies.

## 11. Monitoring Routing and Tail Sampling Tiers

To detect split or lost traces, monitor the distributor and sampler separately:

| Tier | Metrics/Logs to Watch | Signals Requiring Attention |
|---|---|---|
| SDK | Exported/dropped spans, sampler decisions, exporter errors | Traces never reach the distributor |
| Distributor receiver | Accepted/refused spans, OTLP request errors | Requests not received or payloads rejected |
| Load-balancing exporter | Export success/failure, endpoint discovery, routing errors, queues | Cannot select sampler or send failures |
| Sampler receiver | Spans received per replica, request errors | Uneven load or spans of a trace hitting wrong replica |
| Tail sampling | Kept/dropped traces, pending traces, memory, late spans if metric exists | Premature decisions before spans arrive or rising memory |
| Storage exporter | Sent/failed spans, retries, queues, write latency | Traces selected but failing to write |
| Jaeger Query | Trace lookup, indexing, query latency | Data written but not yet searchable |

Exact metric names depend on the OpenTelemetry Collector version and components. Use internal telemetry emitted by your image rather than assuming a metric name exists across all releases. Avoid attaching trace ID as a metric label because cardinality explodes quickly; trace IDs belong in logs or trace context.

Workflow for investigating traces missing spans:

1. Obtain the trace ID from the application and confirm the SDK exported spans.
2. Check how many spans of the trace the distributor received.
3. Identify which endpoint the load-balancing exporter routed the trace to.
4. Check whether that sampler replica received all spans sharing that trace ID.
5. Inspect tail-sampling policies, `decision_wait`, and memory status.
6. Check the exporter/storage after the decision.
7. Query Jaeger by trace ID and verify stored span count.

If the same trace ID appears on multiple sampler replicas, inspect the endpoint pool, resolver refresh, intermediate load balancers, and routing key. If a sampler received all spans yet still dropped the trace, inspect policies and input attributes. If the sampler decided to keep the trace yet Jaeger lacks data, focus on the storage exporter and backend.

## 12. Testing Trace Affinity

Before deploying to production, create a sample trace spanning multiple spans and services. Send spans across multiple OTLP requests or from multiple applications to simulate a distributed flow. Record the trace ID and which sampler replica receives each span.

Test scenarios to cover:

| Scenario | How to Execute | Expected Result |
|---|---|---|
| Single normal trace | Send multiple spans with same trace ID via distributor | All spans route to the same sampler |
| Concurrent traces | Send distinct trace IDs from multiple services | Traces distribute across multiple samplers |
| Error trace | Send a span with status ERROR | Tail policy keeps trace per config |
| Slow trace | Generate spans exceeding latency threshold | Trace is kept after decision window |
| Normal trace | Send trace matching no priority policy | Probabilistic or default policy applies |
| Late-arriving span | Send one span after the rest | Behavior aligns with `decision_wait` and late-span policy |
| Sampler restart | Restart a replica while traces are open | Record impact and confirm state-loss bounds |
| Scale-out | Add a sampler replica under active traffic | Monitor ring updates and whether traces split during convergence |
| Scale-in | Gracefully remove a replica from the pool | Drain completes within expected timeframe |

To confirm affinity, test logs or debug metrics on samplers can record trace ID and pod identity in a lab environment. Never use trace ID as a metric label in production. With real traffic, protect logs and limit retention because trace IDs can correlate to user activity.

## 13. Common Configuration Mistakes

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Spans of same trace hit multiple samplers | Using round-robin/ClusterIP or routing key is not trace ID | Use trace-aware load balancing and endpoint discovery |
| Only some traces have complete spans | Distributors hold differing routing tables | Check resolver refresh, DNS, and membership |
| Error traces not kept | SDK head-dropped, missing error span, or policy mismatch | Check SDK sampler, span status, and policy inputs |
| Slow traces not kept | Slow span did not reach sampler before `decision_wait` | Increase wait measurably; check routing and late spans |
| Sampler memory grows continuously | High trace rate, long `decision_wait`, or unsuitable `num_traces` | Recalculate capacity and memory limits |
| Traces lost during rollouts | Pods stopped with pending traces or ring changed | Drain, roll out sequentially, and monitor membership |
| Adding samplers does not raise throughput | Saturated storage or faulty partition/endpoint discovery | Measure storage writes and verify exporter sees all samplers |
| Tail sampler keeps trace but missing in Jaeger | Storage exporter error or slow query/indexing | Check exporter, backend, and Query |
| Multiple samplers record decisions for one trace | Inconsistent routing or trace replayed along multiple paths | Check trace affinity, duplicates, and topology |

Do not solve split traces merely by increasing `decision_wait`. If spans land on different samplers, each sampler still lacks data regardless of how long it waits. Fix routing first; only then tune `decision_wait` to real latency.

## 14. Deployment Checklist

Before enabling distributed tail sampling, confirm:

- SDKs do not drop traces needing evaluation before sending to the collector.
- Trace context propagates consistently across HTTP, RPC, message brokers, and gateways.
- Distributors ingest OTLP and use trace ID as the routing key.
- Load-balancing exporter sees individual sampler endpoints and updates membership consistently.
- No intermediate random load balancer breaks trace affinity.
- Each sampler runs the tail-sampling processor with sufficient memory/CPU for trace volume.
- `decision_wait`, `num_traces`, and `expected_new_traces_per_sec` are calculated from real workloads.
- Tail-sampling policies are tested with error traces, slow traces, and normal traces.
- Storage exporter writes to the Jaeger v2 backend used by Query.
- Scaling/rollouts include proper planning, readiness, draining, and PodDisruptionBudgets.
- Metrics/logs cover distributor routing, sampler ingestion, sampling decisions, memory, and storage export.
- Tests verify the same trace ID always reaches one sampler when topology is stable.

## 15. Conclusion

Tail sampling must see sufficient spans of a trace before deciding to keep or drop it. In systems with multiple collector replicas, this requires routing by trace ID before the tail-sampling processor. A load-balancing exporter with a trace ID routing key is a common implementation pattern; sampler replicas then apply policies and write kept traces to Jaeger storage.

Trace affinity depends on endpoint discovery and membership stability. Scale-out, scale-in, DNS refreshes, or pod restarts can alter mappings; consistent hashing narrows the scope of change yet does not migrate in-memory tail-sampling state across replicas. Design draining and rollouts around the decision window, monitor every tier, test multi-service traces, and verify by trace ID to catch split, dropped, or unpersisted traces early.
