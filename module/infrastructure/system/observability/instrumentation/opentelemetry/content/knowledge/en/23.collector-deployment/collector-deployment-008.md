# Cumulative Metrics and State Requirements When Splitting Load

When scaling OpenTelemetry Collector horizontally, multiple Collector instances ingest and process telemetry concurrently to boost throughput and fault tolerance. For metrics, splitting load requires attention to **aggregation temporality** and the state certain processors maintain across ingestions. If consecutive data points of the same metric stream hit different Collectors, history-based conversions or aggregations can fail, drop initial points, or produce discontinuous time series.

Metrics can be emitted as cumulative or delta. Cumulative carries the accumulated value from the stream's start time; delta carries the change over a time interval. Some backends accept both, while some pipelines must convert between them. Processors like cumulative-to-delta must remember the previous point to compute the difference. Consequently, all points of the same stream must reach the same processor instance in order, or the system must have a compatible state-sharing mechanism.

This lesson explains cumulative and delta temporality, metric stream identity, stateful processors, affinity during load balancing, consistent hashing between Collector agents and gateways, impacts of scaling/restarts/rebalancing, Prometheus scrape sharding, and testing metric continuity.

## Why Does Splitting Metrics Load Require State?

A stateless Collector can receive a record, process it independently, and forward it. However, certain metric operations must compare the current point with the previous point. For instance, to convert a cumulative counter into delta, the processor must remember the prior cumulative value for that exact metric stream.

~~~mermaid
flowchart LR
    A["Metric stream from one JVM"] --> B["Load balancer"]
    B --> C["Collector gateway A"]
    B --> D["Collector gateway B"]
    C --> E["State A"]
    D --> F["State B"]
    E --> G["Delta / cumulative conversion"]
    F --> G
~~~

If the first point of a stream reaches Collector A while the next reaches Collector B, the two instances lack shared history. Collector B does not know the previous value A received. Depending on the processor and metric type, the point may be dropped, treated as a new starting baseline, or yield inaccurate output.

The core requirement is **metric stream affinity**: consecutive points of a stream must be sent to the same stateful instance. Affinity must remain stable for as long as the processor retains history, while preserving data ordering.

Not every metrics pipeline needs affinity. If you simply ingest and forward cumulative metrics to a backend that natively supports cumulative, Collectors can process batches much more independently. Affinity becomes critical when a pipeline performs history-based conversion, aggregation, or deduplication.

## Cumulative and Delta Temporality

Aggregation temporality describes how a metric data point represents values over time. The two common forms are cumulative and delta:

| Characteristic | Cumulative | Delta |
|---|---|---|
| Value scope | Accumulated from start time to end time | Change within a single time interval |
| Subsequent points | Typically rise or stay flat for monotonic sums unless reset | Represents only activity in the new interval |
| Receiver needs history? | Backends can compute rates from cumulative points | Backends sum/aggregate non-overlapping delta intervals |
| When one point is lost | Subsequent points still contain total accumulated since start time | Activity from the lost interval may be unrecoverable |
| Conversion | Must store prior point to compute delta | Needs state to reconstruct cumulative totals |

Example counter tracking order counts:

| Timestamp | Cumulative | Interval Delta |
|---|---:|---:|
| 10:00 | 120 | Cannot compute yet without a prior baseline |
| 10:01 | 128 | 8 |
| 10:02 | 135 | 7 |
| 10:03 | 141 | 6 |

Cumulative shows the total since start time; delta shows new orders in each interval. Do not add consecutive cumulative values together, as that double-counts earlier totals. With delta, sum non-overlapping intervals to get a total over a time window.

### Start Time and Resets

Sum, Histogram, and ExponentialHistogram data points can carry a start time and end time. Start time distinguishes a continuing stream from a new stream or counter reset. Gauge represents instantaneous measurements and does not use these timestamps under the same semantics. When a process restarts, the SDK may begin a new stream with a new start time. Backends must handle resets per metric semantics rather than treating every value drop as an error.

If a stateful Collector receives a stream mid-flight without having seen a prior cumulative point, it has no baseline to compute delta. If start time changes, the processor must recognize a new cycle. This is why state and ingestion ordering matter.

### Which Metrics Have Temporality?

Sum, Histogram, and ExponentialHistogram carry aggregation temporality in the metrics data model. Gauge represents values at measurement time and does not have cumulative/delta temporality in the same way. When reviewing configurations, do not apply cumulative/delta conversion rules blindly to every metric type.

## Metric Stream Identity

Affinity must rely on a stable key to identify the stream accurately. A metric stream is typically distinguished by information such as:

- Resource attributes.
- Instrumentation scope name/version.
- Metric name, type, and unit.
- Data point attributes.
- Relevant aggregation characteristics.

For example, two JVMs emitting `http.server.request.duration` with different `service.instance.id` values are two independent streams. Dropping instance identity so the backend merges them into one series can cause data collisions or incorrect summation depending on the backend.

Resource typically includes `service.name`, `service.namespace`, `service.instance.id`, environment, cluster, and region. For a running process, these attributes normally stay constant across its lifetime. `service.instance.id` must distinguish concurrent instances of the same service.

If a load balancer hashes only `service.name`, all replicas of a service land on a single Collector. That preserves affinity but undermines load distribution across instances. Hashing by Resource can spread different instances while keeping all streams of a given Resource on the same gateway. Verify which routing keys the load-balancing exporter supports in your Collector version.

## Which Processors Require State?

The following operations may require state across ingestions:

| Component or Operation | Retained State | Why Affinity Is Needed |
|---|---|---|
| Cumulative-to-delta conversion | Prior value and timestamp per metric stream | Must compare current point against the right baseline |
| Delta-to-cumulative conversion | Running cumulative sum per stream | Must sum delta intervals in order |
| Stateful metric aggregation | Accumulators and windows per stream/dimension | Points in the same group must hit the same state |
| Stream-based deduplication | Record of seen points or sequence/time state | Duplicates must be compared within the same state scope |
| Tail sampling for traces | Spans belonging to a trace within the decision window | Full trace must reach the same sampler |

Component names, supported state, and behavioral details can vary by Collector distribution/version. For instance, **cumulativetodelta** is a processor that converts cumulative sums/histograms to delta and maintains state for processed streams. Check documentation for your exact version, especially supported metric types and initial-point behavior.

Tail sampling is an example of affinity for traces: routing by Trace ID so every span of a trace reaches the same Collector. For metrics, the affinity key must identify the metric stream, typically based on Resource or instance identity. Never use Trace ID as a routing key for metrics because a metric stream does not belong to a single trace.

## Cumulative-to-Delta Needs a Continuous Baseline

Suppose a JVM emits a cumulative counter with values 100, 108, and 115. The processor must compute:

- First delta: 108 - 100 = 8.
- Second delta: 115 - 108 = 7.

If 100 and 108 hit Collector A while 115 hits Collector B, B lacks the 108 value. B cannot compute the second delta accurately. If B treats 115 as an initial baseline, that point may be dropped; if it emits 115 as a delta, the result is severely inflated.

~~~mermaid
sequenceDiagram
    participant SDK as Java SDK
    participant LB as Load balancer
    participant A as Collector A
    participant B as Collector B
    SDK->>LB: Cumulative 100
    LB->>A: Cumulative 100
    A->>A: Store baseline 100
    SDK->>LB: Cumulative 108
    LB->>A: Cumulative 108
    A->>A: Delta = 8
    SDK->>LB: Cumulative 115
    LB->>B: Cumulative 115
    B->>B: Missing baseline 108
~~~

This example illustrates affinity loss. When using a stateful conversion processor, ensure all three points hit the same processor instance. You cannot fix this simply by increasing batch size; batching does not replace state continuity.

## Agent and Gateway Collector Architecture

A common pattern pairs Collector agents near applications with a cluster of Collector gateways:

~~~mermaid
flowchart TD
    A["Spring Boot instance A"] --> B["Local / node Collector"]
    C["Spring Boot instance B"] --> D["Local / node Collector"]
    E["Spring Boot instance C"] --> F["Local / node Collector"]
    B --> G["Consistent hashing by Resource"]
    D --> G
    F --> G
    G --> H["Gateway Collector 1"]
    G --> I["Gateway Collector 2"]
    G --> J["Gateway Collector 3"]
    H --> K["Stateful metrics processor"]
    I --> K
    J --> K
    K --> L["Metrics backend"]
~~~

Agents receive data from applications within a stable boundary such as a sidecar or node. Agents then forward metrics to gateways using a load-balancing exporter with a stable routing key. Gateways execute stateful processors. For each Resource, consistent hashing sends data points to the same gateway as long as cluster membership remains unchanged.

If no stateful conversion is needed, applications can send OTLP to a standard load-balanced Collector service, provided the backend handles the data and streams do not collide. Once stateful processors are introduced, redesign the path to preserve affinity.

## Using the Load-Balancing Exporter for Metric Affinity

Collector Contrib includes the load-balancing exporter to route data to a pool of downstream Collectors. For metrics, the routing key should rely on Resource or a stable key matching the metric stream. Illustrative example on the Collector agent:

~~~yaml
exporters:
  loadbalancing/metrics:
    routing_key: resource
    protocol:
      otlp:
        timeout: 5s
        tls:
          insecure: true
    resolver:
      static:
        hostnames:
          - otel-gateway-1:4317
          - otel-gateway-2:4317
          - otel-gateway-3:4317

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [loadbalancing/metrics]
~~~

This example uses `routing_key: resource` to hash Resource attributes. Gateways must expose matching OTLP/gRPC endpoints and permit connections from agents. Resolver and protocol configurations depend on your load-balancing exporter version; inspect component docs and validate with the exact binary.

On the gateway, the stateful processor sits after the receiver:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
  cumulativetodelta:
  batch:

exporters:
  otlphttp/metrics-backend:
    endpoint: https://metrics.example.net

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, cumulativetodelta, batch]
      exporters: [otlphttp/metrics-backend]
~~~

This config illustrates processor placement; verify the processor exists in your distribution, supports the emitted metric types, and that the backend accepts delta temporality. If the backend requires cumulative, do not convert to delta unless a matching conversion step exists or the backend accepts delta.

### Choosing a Routing Key

| Routing Key | General Behavior | When to Consider |
|---|---|---|
| `resource` | Hashes Resource attributes | Keeps metric streams of the same Resource on one gateway while spreading different instances |
| `service` | Based on `service.name` | Groups an entire service onto one gateway; simple but risks hotspots |
| `traceID` | Based on Trace ID | Fits traces and tail sampling; unsuitable for identifying metric streams |

Supported routing keys and hashing rules depend on the load-balancing exporter version. Do not assume every option supports every signal. For metrics, choose a key that stays stable throughout the window the stateful processor needs history.

If Resource lacks `service.instance.id` and multiple processes share identical Resources, independent streams may hash to the same gateway. That does not necessarily break affinity, but can cause series collisions at the backend if identities are indistinguishable. Add unique instance identities and verify Resources before scaling.

## Why Isn't Kubernetes Service Round-Robin Enough?

A Kubernetes Service or L4 load balancer distributes connections or network flows to pods. With gRPC, a client channel may hold a long-lived connection to one gateway, making traffic appear temporarily sticky. However, when connections reset, pods are replaced, or endpoints change, streams can shift to another instance.

Connection-level affinity does not equal metric stream affinity. One JVM can open multiple connections; multiple metric streams can share one connection; on reconnect, baselines inside the downstream processor do not migrate with the connection. If a pipeline needs state, use a stable routing key rather than relying on round-robin accidentally pinning a connection.

Use consistent hashing at the Collector agent/gateway tier or an identity-aware sharding mechanism. In Kubernetes deployments, verify endpoint discovery, readiness, DNS resolvers, and scale up/down behavior.

## How Do Scaling, Rebalancing, and Restarts Affect State?

Processor state typically lives in memory inside a Collector instance. When cluster membership changes:

- Adding a gateway can cause some Resources to hash to the new instance.
- Removing a gateway or a pod crash reassigns streams.
- Restarting a gateway wipes in-memory baselines if the processor lacks persistence.
- Changing routing keys or Resource attributes can move streams to another instance.
- Changing resolvers or endpoint ordering may alter the hash ring/mapping depending on implementation.

Consistent hashing minimizes how many keys move when membership changes, but does not migrate state. When a stream shifts to a new instance, the processor may need to rebuild its baseline. With cumulative-to-delta, the first point on the new instance typically lacks enough information to compute a delta against the pre-shift point.

Rollout procedures should:

1. Change only a small fraction of the gateway pool at a time.
2. Stop accepting new streams on an instance being removed when a proper drain mechanism exists.
3. Allow in-flight batches to finish and flush exporters.
4. Update resolvers/membership in a controlled manner.
5. Watch for stream resets, dropped initial points, and out-of-order errors.
6. Confirm data stabilizes before proceeding to the next instance.

Draining reduces data loss from queues but does not automatically transfer processor state to a new gateway. If zero baseline interruption is required, you need an architecture with supported state persistence/sharing or to keep streams pinned to the same instance across their required lifecycle.

## Prometheus Scraping and Target Sharding

Metrics collected via Prometheus scraping have a separate issue: if multiple Collector replicas run the same scrape config and see the same target, all of them may scrape that target. When replicas export to the same backend, a metric series can be emitted multiple times.

Common solutions:

- Partition targets explicitly across Collector instances.
- Use a Prometheus-compatible target allocator to assign scrape targets.
- Ensure each target is scraped only by the intended number of replicas.
- If an HA pair intentionally scrapes the same target, configure supported backend deduplication and preserve distinct replica identities.
- Do not strip replica-identifying labels before the backend can deduplicate.

Scrape target sharding assigns who scrapes which target; metric affinity keeps consecutive points of the same stream on the same processor. The two problems are related but distinct. A target allocator prevents duplicate scraping across Collectors, while Resource-based load balancing routes collected streams to the right stateful gateway.

## Resource Identity and Avoiding Series Collisions

Metric backends typically identify a time series by metric name plus dimensions/labels, where Resource attributes may be converted into labels. If two independent processes emit the same metric without instance identity, the backend may treat them as one single series.

Example with two replicas:

| Resource | Metric | Meaning |
|---|---|---|
| `service.name=orders`, `service.instance.id=pod-a` | `orders.processed=12` | Stream from replica A |
| `service.name=orders`, `service.instance.id=pod-b` | `orders.processed=9` | Stream from replica B |

When querying at the service level, the backend can aggregate both series by `service.name`. Keeping instance identity in stored data prevents collisions while still allowing query-time aggregation.

Do not drop `service.instance.id` before storage merely so dashboards have fewer series. If cardinality reduction is needed, evaluate which dimensions actually add value, but never merge independent sources sharing a metric name into an indistinguishable stream.

## Choosing Temporality by Backend and Pipeline

Before picking cumulative or delta, check:

- Which temporality does the backend accept?
- Does the SDK or bridge exporter expose a temporality preference?
- Does Collector have the matching conversion processor in your distribution?
- Does the processor support the metric types being emitted?
- Does the pipeline preserve affinity and ordering?
- How is state handled during restarts or rebalances?

The OpenTelemetry Java SDK OTLP metrics exporter can expose temporality preference via **OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE** or its corresponding system property, with values like **cumulative**, **delta**, and **lowmemory** depending on version. Example:

~~~bash
OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta
~~~

Check defaults and affected metric types in the documentation for your SDK version. This setting applies only to OTLP metrics exporters supporting that preference. With Spring Boot/Micrometer, metrics may flow through a `MeterRegistry` and another exporter; do not assume a Java OTLP exporter property controls Micrometer registries.

If the backend supports cumulative and needs no conversion, keeping cumulative generally eliminates stateful conversion in Collector. If the backend requires delta, place conversion at a tier with stable affinity. If converting delta to cumulative, enforce equivalent state and ordering guarantees; do not split streams randomly across processors.

## Monitoring Stateful Metrics Health

In cluster operations, monitor both Collector health and data quality:

- Metric data points received and exported per instance.
- Export errors, refused data points, and dropped data.
- Queue size, queue capacity, and send latency.
- New streams appearing after rollouts or restarts.
- Unusual start time resets or counter resets.
- Out-of-order samples and duplicate samples at the backend.
- Resource/routing key distribution across gateway instances.
- Skewed CPU/memory ratios across gateways.

A gateway receiving a disproportionate share of Resources can become a hotspot despite having many replicas. Inspect hash distribution and top metric-producing services. If routing by `service.name`, all instances of a service pile onto one gateway; consider Resource routing when per-instance spreading is needed.

## Testing Affinity and Continuity

Create a counter metric with a fixed Resource identity and send sequential cumulative points. For example:

| Sequence | Resource Identity | Cumulative Value | Expected Delta |
|---|---|---:|---:|
| 1 | `service=orders, instance=pod-a` | 100 | Baseline |
| 2 | `service=orders, instance=pod-a` | 108 | 8 |
| 3 | `service=orders, instance=pod-a` | 115 | 7 |
| 4 | `service=orders, instance=pod-b` | 40 | Separate stream/baseline |

Steps:

1. Send all points of `pod-a` with the same routing key and confirm they hit one gateway.
2. Verify post-conversion deltas are 8 and 7.
3. Send `pod-b`'s stream with a different Resource identity and verify it is processed as an independent stream.
4. Try dropping a point, sending out-of-order points, and observing the processor/backend.
5. Restart a gateway or change membership in a test environment.
6. Confirm initial-point behavior after a stream is reassigned.
7. Verify there are no duplicate series from multiple Collectors scraping the same target.
8. Measure load distribution and confirm no gateway suffers from hotspots.

Do not inspect only point counts at the exporter. Query the backend to compare timestamps, start times, temporality, Resource labels, and aggregated values.

## Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| First delta missing after switching gateways | New instance lacks cumulative baseline | Check routing affinity and cumulative-to-delta state |
| Counter resets after rollout | Stateful processor lost state or stream changed gateways | Compare start time, gateway identity, and rollout timestamps |
| Metric values doubled | Multiple Collectors scraping the same target or duplicate streams | Check target assignments, Resources, and backend labels |
| Metrics of one service pile onto one gateway | Routing key uses only `service.name` | Inspect hash keys; consider Resource/instance affinity |
| Negative or abnormal deltas | Out-of-order points, resets, or mixed streams | Check timestamps, start times, and series identities |
| New gateway receives stream without baseline | Consistent hash remapped keys on membership change | Check hash ring/resolver and rollout events |
| Backend reports out-of-order samples | Multiple collectors sending the same series or inverted ordering | Check scrape duplication, retries, and concurrent paths |
| Single metric series merges multiple replicas | Resource lacks `service.instance.id` or label was stripped | Inspect Resources before and after exporters |
| Wide CPU/memory skew across Collectors | Uneven Resource hash distribution or one huge service | Inspect routing distribution and stream volumes |
| Tail sampling misses trace spans | Traces routed to different gateways | Use Trace ID affinity for traces, separate from metrics routing |

## Deployment Checklist

- Identify whether the backend expects cumulative or delta per metric type.
- Identify which processors hold state and the stream identity they rely on.
- Choose a routing key stable across the processor's required history window.
- Preserve complete, unique Resource attributes and `service.instance.id`.
- Place stateful processors in a Collector tier receiving affinity-routed streams.
- Use consistent hashing or suitable sharding instead of random round-robin.
- Separate routing keys for traces and metrics: `traceID` fits tail sampling, while Resource/instance identity fits metric streams.
- Plan for membership changes, restarts, drains, and state resets.
- Shard Prometheus scrape targets to prevent multiple Collectors from unintentionally scraping the same target.
- Verify temporality, start time, ordering, duplicates, and out-of-order samples at the backend.
- Monitor queues, exporter errors, dropped data, and load distribution.
- Test scale up/down and restarts in staging before production.

Cumulative metrics contain total values since start time and can be processed by backends without Collector computing differences, whereas delta metrics express the change in each interval. When a pipeline uses stateful processors to convert or aggregate, consecutive points of the same metric stream must maintain affinity and stable ordering. Distributing by Resource/instance identity via consistent hashing, controlling scrape sharding, and planning for restarts/rebalances enable Collector clusters to scale while preserving metric continuity and accuracy.
