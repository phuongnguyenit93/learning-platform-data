# Storage Health, Capacity, Write Latency, and Indexing

In Jaeger v2, the storage backend determines whether ingested traces are saved durably and become queryable on time. A collector can still receive OTLP normally while its exporter is congested, the backend rejects writes, or indexes are not ready. Therefore, Jaeger monitoring must span the entire span path: from receivers, through processors and exporters, to the storage backend and the query layer.

This article focuses on four tightly coupled dimensions: backend health, storage capacity, write latency, and index quality. Examples apply to Jaeger v2 deployed in the OpenTelemetry Collector model. Metric names, exporter components, and backend configurations may differ by release, distribution, and storage backend type; cross-check your system's live telemetry before deploying queries or thresholds into operations.

## 1. Trace Path and Potential Failure Points

Jaeger v2 uses an architecture based on the OpenTelemetry Collector. A typical trace pipeline receives OTLP data, applies processors, and forwards spans to a storage exporter. The query component reads data from the configured store.

```mermaid
flowchart LR
    A["Application / OpenTelemetry SDK"] -->|"OTLP gRPC or HTTP"| B["OTLP receiver"]
    B --> C["Processors"]
    C --> D["Jaeger storage exporter"]
    D --> E[("Storage backend")]
    E --> F["Jaeger Query API / UI"]
    G["Collector metrics and logs"] -.-> B
    G -.-> C
    G -.-> D
    H["Backend metrics"] -.-> E
```

Each stage emits its own signal type:

- **Receiver:** spans accepted and refused. If incoming traffic drops unexpectedly, the cause may lie in the SDK, network, OTLP config, or sampling before spans reach Jaeger.
- **Processor:** spans processed, dropped, or buffered. Processors like `batch` group spans before sending; `memory_limiter` or tail sampling can also affect throughput and memory.
- **Exporter:** spans sent successfully, send failures, enqueue failures, queue size, and retries. A steadily growing queue usually indicates write speed is lower than ingest speed.
- **Backend:** write acceptance capacity, request latency, errors, throttling, disk space, sharding state, or compaction.
- **Query:** ability to search traces, services, operations, and tags. Successful backend writes do not guarantee data immediately appears in query results.

Observe both the write path and the read path. Checking only Jaeger process status or the Collector health endpoint misses exporter backlog accumulation or storage disk exhaustion.

## 2. Assessing Storage Backend Health

A storage backend is healthy when it accepts writes, retains data per retention policy, and serves queries within established operational bounds. Never rely on a single metric such as CPU or cluster status alone to conclude health.

### 2.1. Signals to Monitor

| Group | Signals | Meaning when anomalous |
|---|---|---|
| Write capability | Successful span write rate, write errors, timeouts, retries | Backend is rejecting or slowly processing data |
| Queuing | Item count, capacity, utilization ratio, enqueue failures | Exporter cannot keep up with ingest rate |
| Latency | Write p50, p95, p99 and time from ingest to query visibility | Spans are stored slowly or not yet searchable |
| Resources | Disk space, IOPS, disk latency, CPU, RAM, heap, and GC | Backend lacks resources or suffers I/O pressure |
| Data structures | Shards/partitions, segments, compaction, tombstones, or index errors | Poor data distribution or background task backlog |
| Read capability | Query latency, query errors, result counts, and latest searchable trace | Indexes or read path fail to meet requirements |

Track rates across both short and long windows to spot spikes as well as trends. For example, rising write traffic for a few minutes may be a valid load burst; steadily growing disk usage over multiple days may signal broken retention or changed trace volume.

### 2.2. Backend-Specific Checks

Detailed metrics depend on the storage backend configured for Jaeger v2. Monitor via the backend's official exporters or admin tools, then correlate those signals with Collector metrics.

**Elasticsearch or OpenSearch**

- Cluster health status, unassigned shards, relocating shards, and pending cluster tasks.
- Per-node disk usage, disk watermarks, and per-index usage.
- Indexing rate, indexing latency, write rejections, thread pool queues, and request timeouts.
- JVM heap, garbage collection, CPU, I/O, connection counts, and memory pressure.
- Shard sizes, shards per node, segments, merges, and refreshes.
- Rapid mapping growth, field counts, or high cardinality caused by uncontrolled tags.
- Rollover status and retention policies such as ILM/ISM if enabled.

A green cluster status does not guarantee low write latency for every operation. For example, all shards may be assigned while one node approaches its disk watermark or the indexing queue repeatedly fills up.

**Cassandra**

- Per-node disk usage and data distribution balance across nodes.
- Read/write latency, timeouts, errors, or dropped mutations.
- Pending compactions, compaction throughput, SSTable counts, and I/O pressure.
- Node status, replication factor, consistency levels, and repair progress.
- TTL and actual time taken for expired data to be reclaimed from disk.

TTL determines when data expires logically; physical disk space may drop later due to compaction and cleanup cycles. Therefore, do not treat setting a TTL as proof that disk usage drops immediately upon expiration.

**Embedded or Local Storage**

If a deployment uses local storage for testing or a single-node configuration, monitor filesystem space, inodes, read/write latency, I/O errors, free space, and compaction activity. Verify data-sharing semantics, durability, and scalability characteristics of the specific backend before using this model for production loads or multiple replicas.

## 3. Capacity Estimation and Management

Trace storage capacity depends on the number of stored spans, average span size, retention duration, and backend overhead. Estimating solely from traces per second is often inaccurate if spans per trace vary widely.

Start with this formula:

\[
B_{primary} \approx R_{span} \times S_{disk} \times T
\]

Where:

- \(R_{span}\): average stored spans per second after sampling and filtering.
- \(S_{disk}\): average bytes on disk per span, ideally measured from actual backend metrics over a representative window.
- \(T\): retention duration in seconds.
- \(B_{primary}\): estimated primary data size before replicas and operational headroom.

Total cluster physical capacity can then be estimated as:

\[
B_{physical} \approx B_{primary} \times RF \times (1 + H)
\]

Where \(RF\) is the replication factor matching backend configuration and \(H\) is the headroom ratio for growth, shards/segments, metadata, and load variance. If \(S_{disk}\) was already measured from physical disk usage including indexes or replicas, do not multiply those factors again. Define measurement scope consistently to avoid double counting.

**Illustrative example:** a system stores 2,000 spans/second, each span occupies an average of 1.5 KB on disk, and retention is 7 days.

\[
2,000 \times 1,500 \times 604,800
= 1,814,400,000,000 \text{ bytes}
\]

Primary data size is roughly 1.81 TB in decimal units. With a replication factor of 2 and 30% operational headroom, preliminary physical capacity is:

\[
1.8144 \text{ TB} \times 2 \times 1.3
\approx 4.72 \text{ TB}
\]

This is an initial estimate. Actual usage is also shaped by compression, indexes, metadata, data skew, shard sizing, compaction, replication, and expired-data cleanup delays. Measure \(S_{disk}\) from representative traffic and calibrate projections against actual disk growth rates.

### 3.1. Factors That Change Data Growth Rate

- **Span rate:** more requests, more services, or one service emitting more spans increases storage growth.
- **Sampling:** adjusting head or tail sampling ratios changes stored span counts. Distinguish intentional sampling reductions from unintended span loss.
- **Span size:** excessive attributes, events, links, or long tag values increase disk footprint and indexing cost.
- **Retention:** keeping traces longer increases accumulated data; deletion may lag due to backend mechanics.
- **Replication and indexing:** replicas, metadata, secondary indexes, and shard/segment structures expand physical usage beyond raw input.
- **Load skew:** one tenant, service, or time window can generate most data and make certain shards/partitions hotter than others.

Forecast at least three scenarios: normal load, peak load, and projected growth. For each scenario, specify span rate, span size, retention, replication, and headroom. Use daily or weekly measurements to recalibrate forecasts.

### 3.2. Controlling Capacity

Set retention to balance incident investigation needs against cost limits. Before shortening retention, confirm storage requirements, data policies, and tracing needs across consuming teams.

Limiting cardinality and standardizing attributes prevents generating excessive fields or distinct indexed values. Keep only tags needed for search and analysis; non-indexed data can be handled according to backend capabilities. Design sampling around observability goals so aggressive rate reductions do not discard traces of rare errors.

Monitor capacity per node and per index/tenant, not just cluster-wide totals. Total free space can look safe while one specific node hits a disk watermark or one partition overloads.

## 4. Write Latency and Queue Pressure

Write latency measures how long the backend takes to accept and process data. Inside the pipeline, distinguish:

1. Time for the receiver to accept spans.
2. Time for processors to process or wait for batching.
3. Time for the exporter to enqueue and send data.
4. Time for the backend to acknowledge the write operation.
5. Delay from span ingestion until it becomes searchable in Jaeger Query.

A backend may acknowledge writes rapidly while indexes require extra refresh or background processing before queries return the data. Hence, write request latency and trace visibility delay are two separate SLIs.

### 4.1. Reading Exporter Signals

In OpenTelemetry Collector-based pipelines, watch internal metrics for spans accepted, sent successfully, failed sends, enqueue failures, and the exporter queue. Some Collector releases emit metrics named such as `otelcol_receiver_accepted_spans`, `otelcol_exporter_sent_spans`, `otelcol_exporter_send_failed_spans`, `otelcol_exporter_enqueue_failed_spans`, `otelcol_exporter_queue_size`, and `otelcol_exporter_queue_capacity`. Exact names and labels may vary by version or telemetry configuration; verify against your running metrics endpoint before use.

The PromQL examples below illustrate reading counters and queue utilization when the corresponding metrics are enabled:

```promql
# Spans successfully sent by exporter rate
sum(rate(otelcol_exporter_sent_spans[5m]))

# Failed span send rate
sum(rate(otelcol_exporter_send_failed_spans[5m]))

# Exporter queue utilization ratio
sum(otelcol_exporter_queue_size)
/
clamp_min(sum(otelcol_exporter_queue_capacity), 1)
```

Read these charts together:

- If accepted spans rise while sent spans drop and queue grows, the exporter or backend may be bottlenecked.
- If the queue is full and enqueue failures rise, new data risks failing to enter the queue.
- If send failures rise while the queue is not full, check retries, timeouts, network connectivity, and backend errors.
- If receiver accepted drops while the exporter remains healthy, inspect producers, sampling, filters, and receivers.
- If the exporter reports successful sends yet new traces cannot be queried, check indexing/refresh intervals, aliases, or the read path.

Never sum counters with the same meaning across replicas without handling labels properly. For per-instance metrics, use `sum(rate(...[5m]))` to aggregate throughput; keep instance or pod labels when isolating a failing replica.

### 4.2. Measuring Write Latency

Prefer histograms or latency metrics exposed by the exporter/backend to calculate p50, p95, and p99. Averages can mask a slow subset of requests. If the backend only exposes total duration and total request count, compute an approximate mean:

\[
L_{avg} = \frac{\Delta \text{write time}}{\Delta \text{write requests}}
\]

Only compare metrics sharing the same scope and unit. For instance, backend bulk request latency is not equivalent to per-span latency, since one request can contain many spans.

Set SLOs for write latency and trace-visibility latency based on incident response requirements. Monitor both latency and error rate; low latency accompanied by dropped spans is not a healthy state.

### 4.3. Common Causes of Slow Writes

- Backend nearing capacity or throttled by disk watermarks.
- Uneven shard/partition distribution creating hot nodes.
- Too many small shards, segments, or backlogged merge/compaction tasks.
- Oversized batches causing slow requests or exceeding payload limits; undersized batches increasing request overhead.
- Backend constrained by thread pools, connection pools, or write throughput limits.
- Rapid mapping/field cardinality growth from unstandardized attributes.
- Network packet loss, timeouts, or unstable connections.
- Saturated backend CPU, heap, garbage collection, or disk I/O.

Increasing consumer count or queue size alone does not fix a slow backend. Larger queues merely delay queue saturation and increase memory footprint. Before changing batch sizes, concurrency, or queue capacity, identify whether the backend is constrained by CPU, disk, network, shards, or request sizing.

## 5. Index Quality and Queryability

Jaeger relies on index structures to search traces by service, operation, time, and tags. Indexes enable fast queries yet consume disk space and write resources. Schema, mapping, or cardinality changes can raise indexing cost even without a corresponding rise in span counts.

Monitor the following aspects:

- **Index status:** indexes/partitions exist for the right time windows and are writable and readable.
- **Availability:** aliases or query configs point to the right indexes; required shards/partitions are available.
- **Update lag:** interval from write acknowledgement until traces appear in searches.
- **Growth rate:** compare index growth against span rate and forecasts.
- **Schema quality:** mapping errors, exceeded field limits, inconsistent data types, or excessive cardinality.
- **Background tasks:** refreshes, merges, compactions, rollovers, and expired-data deletions completing on schedule.

For Elasticsearch/OpenSearch, inspect index state, shards, mappings, aliases, refreshes, and rollovers. For Cassandra, inspect schemas/keyspaces, partition distribution, SSTables, compactions, TTLs, and repairs. Specific commands and metrics vary by backend.

A practical end-to-end check is emitting a test trace with a known trace ID, verifying Collector ingestion and successful exporter writes, and querying that trace ID via Jaeger Query. Measure the elapsed time from send until the trace is returned. Run this check using a representative service/tenant and avoid injecting sensitive test data into production.

## 6. Operational Dashboards and Alerts

Dashboards should let on-call engineers answer three questions quickly: is data entering, is the backend keeping up, and are new traces queryable.

A foundational dashboard can be structured in rows:

| Dashboard row | Recommended panels |
|---|---|
| Ingestion | Spans accepted, refused, processed, and exported over time |
| Exporter | Queue size/capacity, send failures, enqueue failures, retries |
| Write path | Write request rate, p50/p95/p99 latency, timeouts, and rejections |
| Storage | Usage per node/index, disk watermarks, CPU, RAM/heap, I/O |
| Index | Shard/partition health, indexing rate, pending tasks, compaction/merge |
| Query | Query rate, latency, error rate, and new-trace visibility delay |

Alerts should align with SLOs and operational thresholds measured in the live environment. Alert-worthy conditions include:

- Send failure or enqueue failure rates above 0 over a window long enough to filter out brief noise.
- Exporter queue growing continuously, approaching capacity, or failing to drain after load normalizes.
- Write p95/p99 latency breaching SLO or rising concurrently with backend rejections.
- Node disk usage approaching watermarks or projected time-to-full shorter than incident response time.
- Unavailable shards/partitions, backlogged indexing/compaction tasks, or retention failing to purge expired data.
- Test traces failing to appear in Jaeger Query within the configured deadline.

Avoid applying one fixed percentage threshold across all clusters. For instance, 70% queue utilization may be acceptable during a brief spike yet concerning if sustained and climbing. Combine current level, growth rate, remaining capacity, and expected recovery time.

## 7. Diagnostic Workflow for Missing or Delayed Traces

When users report missing traces, narrow down the cause step by step:

1. **Verify search scope.** Check trace ID, time range, service, tenant, and environment. Check timezones and system clocks if timestamps appear shifted.
2. **Check the producer.** Confirm the SDK exports OTLP with the right endpoint and protocol, and that sampling/filters are not dropping the trace.
3. **Check receiver and processors.** Compare accepted, refused, processed, and dropped spans. Look for decode errors, size limits, memory limiter triggers, or tail sampling.
4. **Check the exporter.** Inspect queues, send failures, enqueue failures, retries, and error logs. If the queue grows, determine whether the exporter is waiting on the backend or facing connectivity errors.
5. **Check backend writes.** Inspect write latency, rejections, timeouts, disk space, shards/partitions, and node resources.
6. **Check indexes and retention.** Confirm data has not expired, indexes/aliases are correct, refresh/rollover/compaction tasks are healthy, and schemas are compatible.
7. **Check the query path.** Confirm Jaeger Query targets the right backend and tenant, then search by trace ID. Compare write-success time with trace-visibility time.
8. **Cross-check with a test trace.** If possible, emit a new trace with a known ID and trace it across each stage to separate historical data gaps from ongoing failures.

Common symptom patterns for rapid triage:

| Symptom | First area to inspect |
|---|---|
| Accepted drops, exporter healthy | SDK, OTLP endpoint, sampling, and processors |
| Accepted steady, queue rises, send failures rise | Exporter, network, and backend write path |
| Queue steady, backend writes succeed, traces appear late | Refresh/indexing or query path |
| Some services lose traces while others are normal | Per-service sampling/filters, tenants, or hot shards |
| Disk grows rapidly while span rate is flat | Span size, attributes, replication, indexing, and retention |
| Query slow while write latency is normal | Search load, shards/partitions, cardinality, and read resources |

When remediating, address the root bottleneck or write failure first. Increase queue sizes, batching, or concurrency only after verifying resource limits and backend capacity. After changes, confirm queues drain, send success rates recover, write latency returns within SLO, and new traces become queryable.

## 8. Sustainable Operational Practices

To keep the trace store stable over time:

- Record baselines for span rate, span size, write latency, query latency, and storage growth rate after every load change.
- Periodically compare projected capacity against actual disk usage by node and index/tenant.
- Verify retention, rollovers, TTLs, and deletion tasks by inspecting actual outcomes, not just configs.
- Track sampling and attribute changes alongside storage growth to explain shifts clearly.
- Test dashboards and alerts in staging using controlled failure drills such as slow backends, rising queues, or unavailable indexes.
- Track test trace ingest-to-query times as an end-to-end measurement.
- After upgrading Jaeger v2, OpenTelemetry Collector, or the storage backend, re-verify metric names, labels, components, and indexing behavior before reusing old dashboards/alerts.

Jaeger storage health is more than simply "running". It means spans are ingested and written durably, disk capacity suffices for planned retention, queues do not accumulate, write latency stays within SLO, and indexes make new traces searchable on time. Monitoring Collector, backend, and Jaeger Query signals together enables early bottleneck detection, distinguishes data loss from indexing lag, and preserves incident investigation capability as the system scales.
