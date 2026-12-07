# Load Balancing with Stateless Pipelines

OpenTelemetry Collector can run across multiple replicas to ingest and forward telemetry in parallel. With a **stateless pipeline**, each Collector replica independently processes the data batch it receives; the next request or batch can hit a different replica without corrupting results. Therefore, a standard load balancer or Kubernetes Service is generally sufficient to distribute OTLP traffic across replicas.

The critical condition is that the pipeline must not depend on multiple related spans or metric points being processed on the same instance. If any component maintains state across multiple batches—such as tail sampling, service graph, or cumulative/delta conversion—affinity-aware routing must be designed instead of random distribution.

## 1. What Is a Stateless Pipeline?

A pipeline is considered stateless in the context of horizontal scaling when the processing outcome of a batch does not depend on data previously received by another replica. Each replica can process its slice of data without sharing application memory with other replicas.

Examples of operations that can usually be distributed independently:

- Receiving OTLP and decoding payloads.
- Adding or normalizing Resource/record attributes.
- Filtering records based on conditions on the record itself.
- Batching data in memory before exporting.
- Exporting data to backends.

Some processors maintain short-lived buffers, queues, or batches in memory. That does not automatically make a pipeline stateful in the sense of requiring affinity. The distinguishing factor is whether correctness requires information from prior batches or related records to hit the exact same instance.

| Characteristic | Stateless Pipeline | Stateful Pipeline |
| --- | --- | --- |
| Independent batch processing | Yes | Usually no |
| Requires shared state across replicas | No | May require it or require routing affinity |
| Safe for round-robin distribution | Usually yes | Risks inaccurate results |
| Examples | `memory_limiter`, `attributes`, `resource`, `filter`, `batch` | `tail_sampling`, `service_graph`, cumulative-to-delta |
| State loss on replica restart | No cross-batch business state lost because none exists | Pending traces, baselines, or caches may be lost |

This component list is directional only. Check the exact behavior and version of each processor/connector; a component may hold internal buffers or state even when the overall pipeline does not require trace affinity.

## 2. Why Can It Scale Horizontally?

Suppose three Collector replicas run the same stateless configuration. Each replica ingests an OTLP batch, applies the same processors, and exports to the same backend. Because cross-batch correlation is unnecessary, a load balancer can pick any healthy replica.

~~~mermaid
flowchart TD
    A[Spring Boot services] --> B[OTLP load balancer]
    B --> C[Collector replica 1]
    B --> D[Collector replica 2]
    B --> E[Collector replica 3]
    C --> F[Backend]
    D --> F
    E --> F
~~~

Key benefits:

- Increases throughput by adding replicas.
- Isolates individual instance failures.
- Enables rolling updates for upgrades.
- Distributes CPU, memory, and network load.
- Allows scaling with traffic instead of vertically resizing a single Collector.

Horizontal scaling does not automatically expand backend capacity. If Collector exporters or the backend are the bottleneck, adding receiver replicas may simply push the bottleneck downstream.

## 3. Common Stateless Architecture

A simple pattern has applications sending OTLP to a Kubernetes Service or internal load balancer. The Service distributes connections across Collector Pods.

~~~mermaid
flowchart LR
    A[Java Agent / SDK] --> B[ClusterIP Service]
    B --> C[Collector Pod A]
    B --> D[Collector Pod B]
    B --> E[Collector Pod C]
    C --> F[OTLP backend]
    D --> F
    E --> F
~~~

Each pod runs identical receiver, processor, and exporter configurations. No Trace ID sticky session is needed as long as the entire pipeline truly lacks components requiring cross-batch correlation.

This model suits pipelines performing ingestion, simple enrichment, per-record filtering, batching, and exporting. When tail sampling or service graphs become necessary, add an appropriate routing tier in front of the stateful Collectors.

## 4. Stateless Collector Configuration

Example traces, metrics, and logs pipelines using batch-independent processors:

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
  resource/defaults:
    attributes:
      - key: deployment.environment.name
        value: production
        action: insert
  batch:
    timeout: 5s
    send_batch_size: 8192

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/defaults, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, resource/defaults, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, resource/defaults, batch]
      exporters: [otlp/backend]
~~~

This configuration illustrates identical pipeline logic across replicas. The resource processor uses `insert` to add an environment if the source omits it; if workloads from multiple environments share the same gateway, separate configurations or enrich from trusted metadata instead of stamping `production` onto every source.

`insecure: true` is strictly for controlled test environments. Production requires TLS, authentication, and proper certificate management.

## 5. Kubernetes Service Distributing OTLP Traffic

Example internal Service targeting Collector Pods with matching labels:

~~~yaml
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
      targetPort: 4317
      protocol: TCP
    - name: otlp-http
      port: 4318
      targetPort: 4318
      protocol: TCP
~~~

The Deployment can run multiple replicas:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: otel-collector
  namespace: observability
spec:
  replicas: 3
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
          image: otel/opentelemetry-collector-contrib:<PINNED_VERSION>
          args: ["--config=/etc/otelcol/config.yaml"]
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: otlp-http
              containerPort: 4318
~~~

`<PINNED_VERSION>` is a placeholder; replace it with a tested and explicitly pinned image version. This abbreviated manifest omits ConfigMap, volumes, security context, resource requests/limits, and probes. Add those according to your deployment environment.

## 6. Connection-Level Load Balancing and gRPC Behavior

An L4 load balancer typically distributes TCP connections rather than individual OTLP export requests. gRPC commonly keeps long-lived HTTP/2 connections open; one JVM may send many batches over the same connection to the same Collector Pod for extended periods.

Consequences:

- Connection counts across pods may appear balanced while byte/request volume is skewed.
- One pod can receive most of the traffic from JVMs holding long-lived connections.
- Adding replicas does not immediately rebalance existing connections.
- Rolling updates or pod restarts force clients to reconnect and produce a fresh distribution.

When load skew occurs, measure request rate, bytes, CPU, memory, and exporter queues per replica. Consider gRPC-aware L7 proxies, client-side load balancing, or multiple collector endpoints depending on topology. Do not conclude a system is imbalanced solely from connection counts.

With OTLP/HTTP, connection reuse can likewise keep certain clients pinned to the same backend. Behavior depends on the load balancer, keep-alive settings, and client connection pooling.

## 7. Readiness, Liveness, and Graceful Shutdown

The load balancer should send traffic only to Collectors ready to ingest telemetry. Distinguish:

- **Liveness:** whether the process is still healthy or hung.
- **Readiness:** whether the instance should accept new traffic.
- **Graceful shutdown:** stopping new traffic, processing in-flight data, and closing exporters within a time limit.

Collector can enable the health check extension:

~~~yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  extensions: [health_check]
~~~

Kubernetes probes can inspect the health check endpoint:

~~~yaml
readinessProbe:
  httpGet:
    path: /
    port: 13133
  periodSeconds: 5
  failureThreshold: 3
livenessProbe:
  httpGet:
    path: /
    port: 13133
  periodSeconds: 10
  failureThreshold: 3
~~~

This is a skeleton example. The health check extension primarily reports endpoint/process state per its configuration; do not assume it proves the final backend is successfully storing data. Additional monitoring for exporter failures and queues may be necessary.

During rollouts, configure a termination grace period long enough for the pod to be removed from the Service and flush data as supported by exporters. Do not set timeouts longer than platform shutdown limits without reason.

## 8. Autoscaling Based on Actual Load

A Horizontal Pod Autoscaler can scale Collector replicas using CPU, memory, or custom metrics. CPU alone does not always reflect telemetry load: exporters may hit network bottlenecks, and queues can grow while CPU remains moderate.

Signals to consider:

- Receiver accepted/refused spans, metric points, and log records.
- Exporter send failures, queue size, and queue capacity.
- CPU, memory, heap, and garbage collection.
- Byte/request throughput per replica.
- Batch size and export latency.
- gRPC connection count and traffic distribution.
- Backend ingestion latency and throttling.

Autoscaling requires headroom and conservative scale-down behavior. Scaling down replicas too rapidly can drop unexported data sitting in in-memory queues of terminated pods.

## 9. Backpressure, Queues, and Retries

Stateless does not mean data cannot be lost. Each replica still maintains its own queues, batch buffers, and exporters. If backends slow down or become unavailable, queues can fill to capacity.

When a queue fills:

- The exporter may refuse additional data.
- The batch processor may fail to flush batches in time.
- The receiver may return errors or refuse data depending on the scenario.
- Retries can amplify load on both Collector and backends.

Design queues, retries, timeouts, and batch sizes for your outage budget. Persistent queues exist only when supported by the exporter/component and storage extension; do not assume all Collector pipelines persist data durably.

## 10. Stateless and Stateful Components Require Different Topologies

A pipeline can start with stateless processors and become stateful when adding connectors or processors that correlate data across batches.

| Component/Processing Group | State/Affinity Considerations |
| --- | --- |
| `memory_limiter` | Protects per-instance memory; requires no trace affinity |
| `attributes`/`resource`/`filter` | Usually processes each record independently |
| `batch` | Buffers per instance; generally does not need same-trace routing to one replica |
| `tail_sampling` | Must see related spans of the same trace in one state store |
| `service_graph` connector | Must join client/server or producer/consumer spans |
| `cumulativetodelta` / `deltatocumulative` | Requires per-metric-stream state to compute deltas/cumulative totals |
| Custom stateful caches/aggregations | Depends on keys and how state is managed |

When a pipeline contains stateful components, round-robin across replicas splits related records across independent state stores. Outcomes can include incomplete traces, missing service graph edges, or corrupted delta metrics.

## 11. Separating Stateless and Stateful Tiers

A common architecture lets agent/ingress Collectors perform stateless steps and then routes data to a gateway pool hosting stateful components.

~~~mermaid
flowchart LR
    A[Java applications] --> B[Stateless Collector tier]
    B --> C[Trace-aware routing]
    C --> D[Stateful gateway 1]
    C --> E[Stateful gateway 2]
    D --> F[Trace / metrics backend]
    E --> F
~~~

The stateless tier can ingest OTLP, enrich metadata, batch, and forward. The routing tier keeps records sharing a key on the same downstream instance. The stateful gateway runs tail sampling or service graphs.

Not every system needs two tiers. If no stateful components are used, a single stateless pool behind a Service is simpler and requires less operational overhead.

## 12. Trace Routing Affinity When Downstream Is Stateful

If downstream needs to inspect an entire trace, spans sharing a Trace ID must reach the same instance. A load-balancing exporter in Collector Contrib can route by Trace ID to gateway instances.

Example configuration skeleton:

~~~yaml
exporters:
  loadbalancing/traces:
    routing_key: traceID
    protocol:
      otlp:
        timeout: 1s
        tls:
          insecure: true
    resolver:
      static:
        hostnames:
          - gateway-1.observability.svc.cluster.local:4317
          - gateway-2.observability.svc.cluster.local:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [loadbalancing/traces]
~~~

This exporter is a Collector Contrib component; verify it exists in your running distribution and its configuration matches your version. This example demonstrates Trace ID routing for traces. Production requires TLS and proper authentication.

When the backend list changes, the resolver updates membership and hashing may remap a subset of traces. If membership changes while a trace is in flight, later spans may land on a new instance while earlier spans remain on the old instance. Evaluate rebalancing behavior and trace lifetimes.

## 13. Metrics Require Stream Routing When Processors Hold State

For cumulative/delta conversion or stateful aggregation, data points belonging to the same metric stream must reach the same processing instance. Appropriate keys typically rely on Resource identity, metric name, and attribute set, depending on the processor and how streams are identified.

Do not round-robin individual metric points independently if downstream needs baselines or per-stream accumulation. Choose a routing key that preserves series affinity and verify the load-balancing component supports that key. If accurate routing cannot be guaranteed, place stateful processing in a tier with explicit ownership/partitioning.

## 14. Replica Changes and Consistency

Horizontal scaling changes pool membership. For stateless pipelines, adding/removing replicas only affects load distribution and loses no cross-batch business state.

For stateful pipelines, membership changes can shift keys to different instances. Risks include:

- Prior state remains on the old replica while new records land on a new replica.
- The tail sampler lacks enough spans to decide accurately.
- Service graphs fail to pair both sides of a request.
- Delta conversion loses its baseline and produces incomplete results.
- Unexpired TTL caches split across the new topology.

Mitigations can include draining before scale-down, stable routing, suitable TTLs, consistent hashing, and accepting a brief warm-up window after rebalancing. No solution automatically migrates all in-memory state to new replicas unless the component explicitly supports state migration.

## 15. High Availability Does Not Mean Exactly-Once

Multiple Collector replicas improve ingestion availability when one instance fails, but do not automatically guarantee each telemetry record is processed exactly once.

When exporters retry or clients resend after timeouts, records may be received more than once depending on transport semantics. When pods restart, in-memory batches/queues can be lost. Backends may also apply deduplication or idempotency handling in their own ways.

Design for the actual at-least-once/best-effort guarantees of your pipeline and backends rather than assuming exactly-once without explicit mechanisms. Monitor duplicates, dropped data, and retries to assess impact.

## 16. Testing Load Balancing

Before broad deployment, test these scenarios:

1. Send steady traffic from multiple JVMs and verify each replica receives data.
2. Inject burst load and monitor CPU, memory, and queues.
3. Stop one replica and verify the Service removes the unhealthy endpoint.
4. Perform a rolling update and verify graceful shutdown.
5. Slow down the backend to observe backpressure and retries.
6. Scale replicas up/down and re-measure traffic distribution.
7. If a stateful tier exists, verify spans with the same Trace ID reach the same instance.
8. Inspect trace/service graph/metric outputs after scaling.
9. Measure dropped/refused telemetry during failover.
10. Confirm Resource identities are not mixed across services.

Do not check only request counts per pod. Inspect final exported data, exporter queues, send errors, and stateful processing accuracy where applicable.

## 17. Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| One Collector receives most traffic | Long-lived gRPC connections or few client connections | Inspect L4/L7 balancing, client pools, and bytes/requests |
| Adding replicas does not raise throughput | Backend or exporter is the bottleneck | Monitor downstream tiers, scale backends, or tune batching |
| Traces miss spans when scaling out | Spans of the same trace hit different stateful replicas | Use Trace ID affinity ahead of `tail_sampling`/`service_graph` |
| Delta metrics skew after rebalance | Metric stream moved to another instance, losing baseline | Route by stream identity or reset state deliberately |
| Data lost on pod termination | In-memory-only queues or insufficient shutdown time | Drain, increase grace period, and use persistent queues if supported |
| Pod healthy yet backend receives no data | Readiness only checks process, exporter fails | Monitor exporter failures and end-to-end telemetry |
| Traffic piles onto one pod | Load balancer distributes per connection | Measure connection lifetimes and pick a suitable balancing mechanism |
| Service graph shows elevated unpaired spans | Client/server spans split across replicas or missing context | Use trace-aware routing and inspect context propagation |
| Sudden CPU/memory spikes | Oversized batches/queues or retry storms | Bound queues, batches, and backoff |
| Autoscaler scale-down drops batches | Pods killed before queues flush | Use scale-down stabilization and graceful drain |

## 18. Deployment Checklist

- [ ] Determine whether pipelines need cross-batch state.
- [ ] Use standard round-robin/load balancing only for genuinely stateless pipelines.
- [ ] Run multiple Collector replicas with identical configs and versions.
- [ ] Use internal Services/LBs and restrict network exposure.
- [ ] Check gRPC connection stickiness and byte/request distribution.
- [ ] Configure readiness, liveness, and graceful shutdown.
- [ ] Set CPU/memory requests/limits and monitor queues.
- [ ] Scale by throughput, queues, and exporter errors—not CPU alone.
- [ ] Design timeouts, retries, batching, and persistent queues to meet requirements.
- [ ] Separate stateless ingress from stateful gateways when needed.
- [ ] Route matching Trace IDs to the same `tail_sampling`/`service_graph` instance.
- [ ] Route matching metric streams to the same processor when state needs affinity.
- [ ] Evaluate rebalancing when adding/removing replicas.
- [ ] Test failover, rolling updates, and scale-down.
- [ ] Monitor accepted/refused/dropped data and backend ingestion.
- [ ] Do not assume HA implies exactly-once delivery.

Effective load balancing begins by determining whether a pipeline holds state. For stateless pipelines, Collector replicas can process batches independently and receive traffic via standard Services or load balancers. When adding tail sampling, service graphs, or metric temporality conversion, maintain affinity by Trace ID or metric stream identity so related data reaches the instance holding the relevant state. Combining readiness, graceful shutdown, queue monitoring, and rebalance testing enables Collector to scale while preserving telemetry reliability.

## References

- [OpenTelemetry Collector deployment patterns](https://opentelemetry.io/docs/collector/deploy/)
- [OpenTelemetry Collector load-balancing exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/loadbalancingexporter)
- [OpenTelemetry Collector components](https://opentelemetry.io/docs/collector/components/)
