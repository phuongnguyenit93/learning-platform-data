# Identifying Bottlenecks in Collector, Kafka, Storage, or Query

When Jaeger v2 handles high trace volume, symptoms like delayed trace appearance, missing spans, Search timeouts, or Collector data rejections can originate from different layers. Scaling replicas of an arbitrary component does not guarantee system-wide improvement: the Collector may be waiting on Kafka, Kafka consumers may be slowed by storage, storage may be overloaded by indexing, or Query may be slowed by overly broad searches.

To pinpoint the true bottleneck, measure data flow rates entering and leaving each stage, alongside backlogs, latency, errors, and resource utilization. The bottleneck typically sits where sustainable processing throughput falls below input rate for a sustained period. This article explains how to differentiate four main areas: Collector, Kafka (if present), trace storage, and Jaeger Query.

## 1. Looking at the Full Pipeline Before Optimizing

An architecture using Kafka as a buffer typically follows this flow:

```text
Application / OpenTelemetry SDK
             |
             | OTLP
             v
Collector ingest
  receiver -> processors -> Kafka exporter
             |
             v
          Kafka topic
             |
             v
Collector storage-writer
  Kafka receiver -> processors -> Jaeger storage exporter
             |
             v
        Trace storage
             |
             v
         Jaeger Query
             |
             v
        UI / API client
```

Without Kafka, the Collector can export directly to storage. Some deployments run a Collector gateway or Jaeger v2 with receivers, processors, storage exporter, and Query inside one process; even then, logical pipelines and listeners must still be separated. Component names, metrics, and scaling mechanics depend on your deployed Jaeger/Collector distribution and configuration.

Each stage asks a distinct question:

| Stage | Diagnostic question | Signals to observe |
|---|---|---|
| SDK → Collector | Can apps transmit traces? | Export failures, retries, client queues, network errors |
| Collector ingest | Can receivers accept and process fast enough? | Accepted/refused spans, CPU, memory, batching, receiver latency |
| Collector → Kafka | Can producers write fast enough? | Export failures, producer latency, retries, bytes/records in |
| Kafka | Does the topic absorb backlogs and retain messages long enough? | Consumer lag, partition health, disk, ISR, retention |
| Kafka → storage-writer | Can consumers read and forward fast enough? | Records consumed, consumer lag, rebalances, exporter queue |
| Storage | Can the backend index and store spans fast enough? | Write latency, rejections, queues, shards/compaction, disk/heap |
| Query | Can users search and open traces in time? | Search p95/p99, HTTP errors, Query CPU, storage read latency |

Never conclude "Jaeger is slow" from a single CPU chart or an unopenable trace link. First determine whether data is stalled at ingest, buffered in transit, persisted yet unindexed/unqueryable, or slow inside Query.

## 2. Using Four Signals: Traffic, Latency, Errors, and Saturation

Apply these four signals to every component:

- **Traffic:** spans/records/requests or bytes per second entering and leaving.
- **Latency:** time taken for receivers, exporters, produce, consume, storage write/read, and Query requests to complete.
- **Errors:** refused spans, failed exports, broker errors, storage rejections, HTTP 5xx, and timeouts.
- **Saturation:** CPU, memory, queue utilization, consumer lag, disk, connection pools, and thread/worker queues.

A component with low CPU can still be the bottleneck if blocked waiting on network, brokers, or storage. Conversely, high CPU is not automatically a bottleneck if throughput targets are met, latency stays steady, and queues do not grow. Combine all four signals with input/output rates.

A strong bottleneck indicator is a continuously growing backlog under steady input. For example, Collectors write 50,000 spans/s into Kafka while storage-writers only read and persist 35,000 spans/s. If that gap persists, consumer lag grows by roughly 15,000 spans/s in span-equivalent terms (in practice, Kafka lag measures records/offsets rather than spans). Adding Collector ingest replicas does nothing to speed up storage-writers or the backend.

## 3. Establishing Baselines and Scoping Incidents

Before tuning configurations, capture baselines during normal and peak load hours:

1. Span rate per service/environment and total byte rate.
2. Receiver accepted/refused spans per Collector.
3. Exporter sent/failed spans, queue size/capacity, and export latency.
4. Kafka records/bytes in, consumer lag, and oldest unprocessed message age.
5. Storage write/read latency, rejections, indexing/compaction, and disk capacity.
6. Query request rate, Search/trace-detail p95/p99, and HTTP errors.
7. CPU, memory, throttling, restarts, and Ready replica count.

Scope the issue: all services or just one; all traces or one attribute pattern; all Queries or one replica; peak hours only or continuous; slow new traces or unopenable old traces as well. Scoping narrows suspects and prevents scaling the wrong tier.

Keep several test Trace IDs and send timestamps. When possible, emit a canary trace through the exact OTLP endpoint and check it in Jaeger Query. The canary shows whether the end-to-end path works; per-hop metrics pinpoint where it stalls.

## 4. Spotting Bottlenecks in Collector Ingest

Collector ingest is usually the first tier hit by SDK bursts. Signals to check:

- Receiver accepted spans rise while exporter sent spans lag persistently lower.
- Receiver refused spans or exporter send failures climb.
- CPU throttling, high memory working set, `OOMKilled`, or Pod restarts.
- Slow batch flushes, nearly full queues, or climbing queue utilization.
- Unstable network connections to Kafka/storage.
- Significant load skew across Collector replicas.

Common OpenTelemetry Collector metrics include `otelcol_receiver_accepted_spans`, `otelcol_receiver_refused_spans`, `otelcol_exporter_sent_spans`, `otelcol_exporter_send_failed_spans`, plus queue and processor metrics. Metric names, labels, and deprecation status vary by Collector version; inspect the live telemetry endpoint instead of assuming every metric exists.

### Comparing Ingest Rate and Export Rate

Illustrative PromQL queries if the corresponding metrics are exposed:

```promql
# Rate of spans accepted by receivers
sum by (receiver) (
  rate(otelcol_receiver_accepted_spans[5m])
)

# Rate of spans successfully sent by exporters
sum by (exporter) (
  rate(otelcol_exporter_sent_spans[5m])
)

# Rate of spans refused by receivers
sum by (receiver) (
  rate(otelcol_receiver_refused_spans[5m])
)

# Rate of failed exports
sum by (exporter) (
  rate(otelcol_exporter_send_failed_spans[5m])
)
```

Metrics may use different labels or be absent in specific Jaeger v2 distributions. Compare only metrics sharing identical units and pipeline scope. Receiver accepted and exporter sent can diverge briefly due to batching/queues; watch for sustained gaps paired with queue growth or refused spans.

### Inspecting Processors, Batching, and Memory Limiter

The batch processor groups spans in RAM; it does not increase exporter throughput capacity. Oversized batches raise memory and wait times; undersized batches multiply downstream requests. `memory_limiter` protects processes from exceeding memory caps, though it refuses telemetry under heavy pressure.

Check:

- Whether `send_batch_size`, `send_batch_max_size`, and `timeout` match trace size and arrival rate.
- Whether any filter/drop processor discards spans by policy.
- Whether the memory limiter is refusing data.
- Whether batch/exporter queues grow while the backend is slow.
- Whether CPU limits cause throttling.
- Whether one Collector hosts too many receiver/exporter pipelines or receives skewed load.

Do not enlarge batch size to fix a slow exporter when downstream queues are already full. That increases memory footprint and failure windows without raising sustainable throughput.

## 5. Distinguishing CPU-Bound, Memory-Bound, and Downstream-Bound Collectors

| Symptom | Likely cause | How to verify |
|---|---|---|
| High CPU, high throttling, growing queue | Collector CPU-bound | Compare CPU usage/limits, processor cost, and per-replica throughput |
| Rising memory, GC/restarts/OOM | Memory-bound or oversized batches/queues | Check heap/working set, batching, queue capacity, and span sizes |
| Low CPU, high export latency, growing queue | Downstream/network-bound | Inspect broker/storage latency, DNS, TLS, connections, and exporter logs |
| One replica handles far more than others | Uneven routing/load balancing | Compare per-pod accepted spans, connection reuse, and endpoint spread |
| Refused spans climb when downstream slows | Backpressure propagating upstream | Check memory limiter, queue full status, and retry behavior |

Scaling Collector ingest horizontally helps when individual replicas hit CPU/network limits or connections need spreading. However, if downstream cannot consume faster, adding Collectors simply pushes backlogs into Kafka or storage faster while raising costs.

## 6. Spotting Bottlenecks in Kafka

Kafka appears only in buffered architectures. It decouples ingest from storage-writers, though brokers and consumers still have limits. Key signals:

- Producer record/byte rates and request latency.
- Producer retries, errors, and batch/request sizes.
- Consumer records consumed and consumer lag per partition.
- Age of oldest unprocessed message relative to remaining retention.
- Under-replicated/offline partitions, ISR churn, and broker request latency.
- Broker disk utilization, network throughput, and controller/broker availability.
- Consumer group partition assignments and rebalance frequency.

Consumer lag typically measures offset distance between log end and committed/current consumer offset. It does not map 1:1 to span count: one record can pack multiple spans or telemetry batches. Use lag to track backlog trends alongside records/bytes consumed and Collector metrics to gauge real data volume.

### Are Producers and Consumers Keeping Pace?

Example:

- Collector ingest produces 8,000 records/s.
- Storage-writers consume 6,000 records/s.
- Lag grows by roughly 2,000 records/s if rates hold steady.

Here, Kafka absorbs the mismatch without removing the bottleneck. Inspect consumers and storage. If producers cannot ship records and exporter errors climb, investigate brokers, ACLs, TLS, partition leaders, or networking.

### Partitions Bound Parallelism

Within one consumer group, a partition is assigned to at most one active consumer at a time. If a topic has 6 partitions and the group runs 12 consumers, at most 6 consumers read partitions concurrently; extra consumers add zero throughput.

Adding partitions increases parallelism, but weigh:

- Real throughput per partition and broker.
- Whether storage can handle additional concurrent consumers.
- Whether keying/partitioning preserves Trace-ID colocation if tail sampling needs it.
- File handle, replication, rebalance, and metadata costs.
- Broker retention and disk capacity.

Never add partitions solely because lag is high. If storage-writers or the backend are already saturated, adding consumers/partitions can overload storage further.

## 7. Determining Whether the Bottleneck Is Consumers or Storage

Growing consumer lag can stem from consumers not reading Kafka fast enough, yet the root cause is often downstream exporters waiting on storage. Correlate signals:

| Consumer/Kafka | Storage exporter/backend | Likely interpretation |
|---|---|---|
| Lag climbs, records consumed low, low exporter latency | Storage healthy | Consumers short on replicas, too few partitions, CPU/network, or rebalances |
| Lag climbs, exporter queue grows, high storage write latency | Backend slow | Storage is the bottleneck; consumers face downstream backpressure |
| Lag low, producer errors climb | Broker/producer path | Kafka ingest is failing while consumers keep up with written records |
| Lag climbs, broker disk/network saturated | Kafka cluster | Brokers may be the bottleneck or retention/replication adds pressure |
| Lag drops yet traces stay unsearchable | Storage indexing/Query visibility | Consumers read records; verify exporter success, storage refresh, and Query |

Consumers commit offsets according to receiver/exporter semantics. If offsets commit before storage writes finish, crashes can lose data; if offsets commit after writes, retries/rebalances can create duplicates. Never treat zero lag as sole proof that every span was durably stored.

## 8. Spotting Bottlenecks in Trace Storage

Storage is frequently the primary ceiling as throughput climbs because it must index, persist, and serve searches. For Elasticsearch/OpenSearch, monitor:

- Indexing latency, bulk rejections, and write thread-pool queues.
- Search latency, search thread-pool queues/rejections.
- CPU, heap, garbage collection, and old-generation pressure.
- Disk throughput, IOPS, disk watermarks, and segment/merge activity.
- Shard count, shard size, replica health, and cluster state.
- Refresh/indexing pressure, mapping explosion, and high-cardinality fields.
- Network links across storage nodes, Collector writers, and Query.

For Cassandra or other backends, matching signals include write/read latency, pending compactions, dropped mutations, tombstones, disk pressure, consistency errors, and replica health. Never apply Elasticsearch dashboards to Cassandra; pick metrics for your actual storage plugin.

### Signs Storage Is Write-Bound

- Exporter sends fail or queues climb while Collectors/Kafka remain healthy.
- Bulk request latency climbs and the backend returns 429/rejections or timeouts.
- Write thread-pool queues climb alongside CPU/heap/disk pressure.
- Kafka lag climbs in tandem with storage write latency.
- New traces appear late while old traces still open normally.

### Signs Storage Is Read-Bound

- Ingest and exporter sends stay steady; consumer lag stays low.
- Search p95/p99 climbs alongside storage search latency and queues.
- Query CPU stays low while backend CPU/heap stays high.
- Wide-time-range or high-cardinality tag queries spike read times.
- Get-by-ID trace detail slows down for high-span-count traces or huge responses.

Read-bound and write-bound states can occur together. Separating ingest/write metrics from Query/read metrics prevents mistakenly scaling Query when backend indexing is overloaded.

## 9. Inspecting Elasticsearch/OpenSearch When Storage Is Suspected

Useful APIs in test clusters or with appropriate operational permissions:

```http
GET /_cluster/health
GET /_cat/nodes?v
GET /_cat/indices/jaeger-*?v
GET /_cat/shards/jaeger-*?v
GET /_cat/thread_pool/write,search?v
GET /_nodes/stats/jvm,process,fs,thread_pool,indices
```

Index names depend on Jaeger storage config and index prefixes. `_cat` and node stats APIs can vary across Elasticsearch/OpenSearch versions; verify compatible APIs and access controls. Never grant admin privileges to Query or Collectors just to poll these admin APIs; use a dedicated monitoring identity.

Check for:

- Prolonged yellow/red cluster health or unassigned shards.
- Rising write/search queues and rejected counts.
- Sustained heap pressure or heavy GC.
- Disk watermarks or high I/O latency.
- Too many tiny shards, rapidly growing field mappings, or poorly tuned index rollovers.
- Skewed primary/replica shard distribution across nodes.

If storage is write-bound, review shard/index strategies, bulk sizing, refresh/replica policies, and node capacity per backend guidelines. Never disable replicas or lower durability in production just to boost benchmarks without evaluating data-loss risk.

## 10. Spotting Bottlenecks in Jaeger Query

Query is the read path. When users report a slow UI or Search timeouts, measure:

- Request rate by route: Search, trace detail, services, operations, dependencies.
- p50/p95/p99 latency by route.
- HTTP 4xx, 5xx, 429, and timeouts.
- Request concurrency, response bytes, and spans per trace.
- Query CPU, memory, GC if applicable, restarts, and CPU throttling.
- Storage read latency and connection pool saturation.
- Gateway upstream latency, auth overhead, and 502/504 responses.

If Query CPU is high under high concurrency while storage latency is normal, Query may be the bottleneck. If Query CPU is low yet requests stall, inspect storage, network, connection pools, and gateways. If API responses return fast yet the UI lags, the browser may be struggling to parse/render huge traces or download static assets.

Separate Search from trace detail:

| Operation | Typical load | Where to investigate |
|---|---|---|
| Search by service/time range | Queries indices and filters many documents | Time range, tag mappings, storage search latency, result limits |
| Trace detail by ID | Reads spans of a single trace | Span count, event count, response bytes, storage lookups |
| Service/operation listing | Metadata/index queries | Cache behavior, storage metadata, and request rate |
| Dependency queries | Aggregations or dependency data | Time window, dependency data, and storage aggregations |

Adding Query replicas helps only when Query compute/concurrency is the limit and storage still has spare capacity. If storage is already saturated, adding Query replicas increases concurrent reads and slows the backend down further.

## 11. Using Trace Canaries to Pinpoint Where Data Stalls

Emit periodic trace canaries along the exact production ingest path (or staging equivalent) and record:

1. SDK send timestamp.
2. Collector receiver accept timestamp.
3. Producer write-to-Kafka timestamp if applicable.
4. Consumer read timestamp.
5. Storage exporter write-ack timestamp.
6. Query API trace-discovery timestamp.
7. UI usable-waterfall render timestamp.

These milestones segment end-to-end latency. For instance, fast produce paired with slow consume points to Kafka consumers/storage-writers; fast consume paired with slow storage writes points to the backend; successful storage writes paired with slow Query Search points to indexing/read paths; fast API paired with slow browser points to frontend/rendering.

Canaries must be retained by sampling policies, use dedicated service/operation names, and keep payloads small with zero real data. In multi-tenant or multi-cluster setups, run dedicated canaries per critical stream. One passing canary does not prove every service propagates context cleanly or escapes filtering.

## 12. Decision Tree for Finding Bottlenecks

```text
Does the trace canary appear in Jaeger?
              |
       +------+------+
       |             |
      No            Yes, but slow
       |             |
       v             v
Receiver accepted?  UI/API slow?
  |         |         |
 No        Yes        +----------------+
  |         |         |                |
  v         v       Search slow     Render slow
SDK/network Collector |                |
           queue      v                v
             |     Query metrics    Browser/assets/
             v     and storage read response size
       Kafka produce?
          |      |
        No      Yes
          |      |
          v      v
      Broker   Consumer lag?
      /exporter   |       |
                 Yes      No
                  |        |
                  v        v
             Storage write? Storage read /
               |       |    Query path
             Slow    Normal
               |       |
               v       v
           Storage   Consumer/offset/
           backend   indexing visibility
```

This decision tree guides isolation, not replaces metrics. Without Kafka, skip the Kafka branch and trace directly from Collector exporter/queues to storage. If Query and storage share one process, use per-component metrics/logs and request timings to separate reads from writes.

## 13. Symptom-to-Suspect Mapping Table

| Symptom | Primary suspect component | Evidence to gather |
|---|---|---|
| Rising receiver refused spans | Collector ingest | Memory limiter, CPU throttling, queue full, receiver errors |
| High receiver accepted, low exporter sent | Collector exporter/downstream | Export latency, send failures, queue utilization |
| Rising Kafka produce latency/errors | Broker or producer config/network | Broker request latency, ACL/TLS, partition leaders, retries |
| Consumer lag climbs with storage write latency | Storage | Bulk/write rejections, queues, heap/disk/compaction |
| Consumer lag climbs while storage is healthy | Consumer capacity/Kafka partitions | Consumer CPU, rebalances, partition count, poll/processing time |
| Healthy ingest yet rising Search p95 | Storage read or Query | Search thread pool, Query route latency, index health |
| Only large traces open slowly | Storage read, serialization, or browser | Span count, response bytes, render time |
| Good Query p95 yet slow UI | Gateway/frontend | Static assets, auth latency, browser network/rendering |
| Traces miss spans while canary is complete | SDK propagation, sampling, or processor filters | Parent/child IDs, sampling decisions, filter/drop metrics |
| New traces slow, old traces normal | Ingestion/write/indexing | Collector queues, Kafka lag, storage write/refresh |

## 14. Avoiding Scaling the Wrong Layer

Certain knee-jerk reactions raise costs without fixing root causes:

- **Scaling Collectors when storage is overloaded:** increases produce rate and inflates backlogs faster.
- **Adding Kafka partitions when consumers are blocked by storage:** boosts parallelism without raising backend write capacity.
- **Scaling consumers past partition count:** idle consumers get zero partitions and add zero throughput.
- **Scaling Query replicas when storage reads are saturated:** increases concurrency and worsens storage pressure.
- **Enlarging batch size when memory is already high:** inflates RAM buffers and OOM risk.
- **Increasing timeouts while backend rejects writes:** stretches requests and queues without improving recovery.
- **Dropping sampling blindly to shed load:** risks blinding investigations of rare errors; requires deliberate policy.
- **Disabling storage replicas/durability for throughput:** raises data-loss risk on node failures.

Before scaling, measure the stalled tier's service rate, queue/backlog depth, and the next tier's headroom. Change one variable at a time in staging or controlled rollouts to observe true impact.

## 15. Systematic Diagnostic Workflow

1. Record symptoms and start time; capture sample Trace IDs if available.
2. Classify whether traces are missing, delayed, Search is slow, or UI rendering is slow.
3. Inspect receiver accepted/refused and exporter sent/failed per Collector replica.
4. If Kafka is used, compare producer rate, consumer rate, per-partition lag, and broker health.
5. Check storage write latency/rejections if ingestion lags behind.
6. Check storage read latency and Query route p95/p99 if traces are stored yet Search lags.
7. Correlate CPU, memory, throttling, disk, network, and queues with latency onset.
8. Inspect error logs by request/trace ID; avoid logging sensitive payloads.
9. Pick one hypothesis and apply one reversible change.
10. Re-measure throughput, backlog, latency, and errors; verify whether the bottleneck shifted or resolved.
11. Document baseline, change, outcome, and updated alert thresholds.

Resolving one bottleneck can shift the limit to the next layer. For instance, scaling storage writers clears Kafka lag while driving up storage write latency—showing storage is now the new ceiling. Continue monitoring the entire pipeline after every scaling step.

## 16. Hands-On Exercise: Generating Load and Finding Bottlenecks in Staging

Run in a staging environment with controllable load:

1. Emit steady background traces via OTLP and note canary Trace IDs.
2. Capture baselines for receiver accepted/refused, exporter sent/failed, Kafka lag (if present), storage write/read latency, and Query p95/p99.
3. Step load up incrementally without changing configs to observe where queues begin climbing.
4. If Collector CPU/throttling or refused spans climb first, inspect processors, batching, memory limiter, and replica distribution.
5. If Kafka producers fail or brokers saturate, inspect partition leaders, replication, networking, and producer settings.
6. If consumer lag climbs alongside storage write latency/rejections, inspect the backend write path.
7. If ingest stays steady yet Search slows down, run varied time-range/filter queries and measure Query alongside storage reads.
8. Open one small trace and one large trace to compare API latency, response bytes, and browser render time.
9. Change one factor at a time (e.g., add a Collector replica, scale consumers within partition limits, or adjust storage capacity) and re-measure.
10. Return to background load, confirm backlogs drain, and verify canary traces remain completely queryable.
11. Document conclusions: initial bottleneck, supporting metrics, attempted changes, and any newly exposed limit.

Never run stress tests or intentionally fill disks/queues in production. Define load caps, run duration, and stop criteria upfront; ensure staging uses synthetic data and can recover cleanly.

## 17. Operations and Capacity Review Checklist

- [ ] End-to-end pipeline diagram exists from SDK to Query, explicitly noting whether Kafka is present.
- [ ] Every hop tracks traffic, latency, errors, and saturation metrics.
- [ ] Receiver accepted/refused and exporter sent/failed are monitored per Collector replica.
- [ ] Queue utilization, capacity, and persistent storage states are monitored.
- [ ] Kafka producer/consumer rates, lag, partition health, retention, and broker disks are monitored.
- [ ] Consumer concurrency does not exceed useful partition count.
- [ ] Storage write/read latency, rejections, queues, disk/heap/shards, or compaction are monitored.
- [ ] Query Search and trace detail expose separate latency/error metrics.
- [ ] Canary traces traverse the exact ingest, storage, and Query paths.
- [ ] Metric labels avoid Trace IDs, span IDs, user IDs, and dynamic URLs.
- [ ] Dashboards separate ingestion delay, indexing delay, and query latency.
- [ ] Thresholds exist for backlog/oldest-message-age well ahead of retention expiry.
- [ ] Every scaling change is verified via end-to-end throughput and latency.
- [ ] Runbooks exist for Collector overload, Kafka lag, storage rejections, and Query timeouts.
- [ ] Ramp tests and failure scenarios have been exercised in staging.

Pinpointing the right bottleneck requires measuring both data rates and backlogs at every stage. Collector bottlenecks show up via refused spans, CPU/memory pressure, or exporter queues; Kafka bottlenecks via producer errors, broker saturation, or consumer lag; storage bottlenecks via write/read latency, rejections, and backend resource pressure; Query bottlenecks via Search/trace-detail latency and API errors. Combine these signals with canary traces and real trace-opening checks to locate where data stalls or queries lag. Scale only the component proven to be the limit, then re-measure the full pipeline since bottlenecks can shift downstream.

## References

- [Jaeger v2 - Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 - Monitoring](https://www.jaegertracing.io/docs/2.23/operations/monitoring/)
- [OpenTelemetry Collector - Internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
- [OpenTelemetry Collector - Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [Apache Kafka - Monitoring](https://kafka.apache.org/documentation/#monitoring)
- [Elasticsearch - Cluster health API](https://www.elastic.co/guide/en/elasticsearch/reference/current/cluster-health.html)
- [OpenSearch - Cluster health](https://docs.opensearch.org/latest/api-reference/cluster-api/cluster-health/)
- [Prometheus - Histograms](https://prometheus.io/docs/practices/histograms/)
