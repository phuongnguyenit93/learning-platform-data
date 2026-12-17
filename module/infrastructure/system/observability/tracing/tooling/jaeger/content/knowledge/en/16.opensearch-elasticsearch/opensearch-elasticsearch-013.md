# Monitoring Cluster Health, Write Errors, Query Latency, and Storage Capacity

## Objectives and Context

Jaeger v2 can use Elasticsearch or OpenSearch as its trace storage backend. As traffic scales, issues do not always surface immediately in the Jaeger UI: the storage cluster may turn yellow or red, write thread pools may reject requests, bulk requests may time out, search queries may slow down, or disks may hit watermarks. As a result, traces arrive late, spans go missing, fresh traces vanish from searches, or queries take a long time.

Monitoring Jaeger storage requires visibility on both sides. Jaeger shows how many spans applications send, whether the exporter fails writes, and whether the query service encounters backend errors. Elasticsearch/OpenSearch reveals cluster health, shard allocation, disk, JVM, thread pools, indexing, and search latency. Watching only one side makes it hard to tell whether faults lie in the ingest pipeline, storage, or query path.

This lesson belongs to the **OpenSearch and Elasticsearch** chapter of module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. Its goal is establishing baselines, interpreting cluster health, detecting write errors and query latency, estimating capacity from ingest rates and retention, and building operational runbooks to troubleshoot Jaeger storage.

## Data Flow to Monitor

In Jaeger v2, traces typically flow through the following components:

```mermaid
flowchart LR
    APP[OpenTelemetry Application] -->|OTLP gRPC/HTTP| RX[Jaeger receiver]
    RX --> PR[Processors]
    PR --> EX[Jaeger storage exporter]
    EX -->|Bulk/index requests| ES[(Elasticsearch / OpenSearch)]
    ES --> Q[Jaeger Query]
    Q --> UI[Jaeger UI / Query API]
    RX -.-> JM[Jaeger internal telemetry]
    EX -.-> JM
    Q -.-> JM
    ES -.-> BM[Cluster metrics and logs]
```

Monitoring points:

1. **Applications and OTLP receiver:** spans emitted, spans accepted/refused by the receiver.
2. **Processors:** dropped spans, memory limiter triggers, batch sizes, and queue pressure.
3. **Storage exporter:** successfully sent spans, send failures, retries, timeouts, and full queues.
4. **Elasticsearch/OpenSearch:** cluster health, node availability, shard state, disk, JVM, indexing pressure, and thread pools.
5. **Jaeger Query:** request rate, query latency, backend errors, and rejected searches.
6. **Jaeger UI/API:** ability to look up traces by ID and by service/time range.

When Trace Search misses traces, trace the flow from receiver to storage. When traces are stored yet UI responses lag, focus on the query service and search backend. Both issues can happen concurrently under cluster overload.

## Establishing Baselines Before Incidents Happen

A single isolated metric rarely proves a cluster is unhealthy. Capture baselines during normal operation:

| Category | Baselines to record | Purpose |
|---|---|---|
| Ingest | Spans/sec, bytes/sec, accepted/refused, exporter failures | Know normal traffic and background error rates. |
| Cluster | Health, node count, primary/replica shards, relocating/unassigned shards | Spot lost nodes or abnormal shard allocation. |
| Write | Indexing rate, write/bulk queue, rejected counts, indexing latency | Spot ingest pressure and backpressure. |
| Query | Search rate, search queue/rejections, query P50/P95/P99 | Separate backend slowness from Jaeger slowness. |
| JVM/host | Heap usage, GC pauses, CPU, memory, disk I/O | Identify resource-constrained nodes. |
| Capacity | Disk used/free, index store size, growth per day | Forecast when watermarks will be hit. |
| Lifecycle | Retention, rollover, delete/ISM/ILM job status | Confirm old data expires per policy. |

Record baselines per environment and per cluster. A small test cluster cannot serve as a direct benchmark for production. When traffic exhibits hourly/daily cycles, compare matching time windows to avoid false alerts from normal scheduled peaks.

## Checking Cluster Health

Elasticsearch and OpenSearch expose a Cluster Health API. Example using environment variables for endpoint and credentials:

```bash
export ES_URL="https://search.internal:9200"
export ES_USER="jaeger-monitor"
export ES_PASS="<inject-from-secret-store>"

curl --fail --silent --show-error \
  --user "${ES_USER}:${ES_PASS}" \
  "${ES_URL}/_cluster/health?pretty"
```

The response includes key fields such as `status`, `number_of_nodes`, `active_primary_shards`, `active_shards`, `relocating_shards`, `initializing_shards`, and `unassigned_shards`.

| Status | Meaning | How to evaluate |
|---|---|---|
| `green` | All primary and replica shards are allocated | Cluster meets configured shard allocation. Still inspect latency, rejected writes, and disk. |
| `yellow` | All primary shards allocated, yet some replicas remain unassigned | Primary data is usually readable/writable, though redundancy is reduced. Check node count, allocation rules, and replica settings. |
| `red` | At least one primary shard is unassigned | Portions of data may be inaccessible; investigate with high priority. |

`green` does not mean everything is healthy. A green cluster can still suffer high search latency, saturated write queues, or disks nearing watermarks. Conversely, a single-node cluster configured with replicas stays `yellow` simply because no second node exists to hold replicas; that still means zero redundancy.

### Inspecting Nodes and Shards

```bash
curl --fail --silent --show-error --user "${ES_USER}:${ES_PASS}" \
  "${ES_URL}/_cat/nodes?v&h=name,ip,node.role,heap.percent,ram.percent,cpu,load_1m,disk.used_percent"

curl --fail --silent --show-error --user "${ES_USER}:${ES_PASS}" \
  "${ES_URL}/_cat/shards/jaeger-prod-*?v"
```

The first command identifies nodes with unusually high heap, CPU, or disk usage. The second displays shard states for indices with the example `jaeger-prod-` prefix. Substitute the prefix matching your actual Jaeger config.

If shards show `UNASSIGNED`, run the allocation explain API:

```bash
curl --fail --silent --show-error --user "${ES_USER}:${ES_PASS}" \
  -X GET "${ES_URL}/_cluster/allocation/explain?pretty" \
  -H "Content-Type: application/json" \
  -d '{}'
```

The output explains why a shard cannot be placed—such as insufficient eligible nodes, disk watermarks, allocation awareness, or shard limits. Never resolve `yellow` by turning off replicas wholesale if production requires node fault tolerance.

## Monitoring Disk Usage and Disk Watermarks

Storage backends can reject writes or mark indices read-only when disks cross protective thresholds. Elasticsearch/OpenSearch uses disk watermarks to keep nodes from running completely out of space; exact thresholds and behavior depend on version and cluster settings.

Inspect allocation and index footprints:

```bash
curl --fail --silent --show-error --user "${ES_USER}:${ES_PASS}" \
  "${ES_URL}/_cat/allocation?v&h=node,disk.percent,disk.used,disk.avail,disk.total"

curl --fail --silent --show-error --user "${ES_USER}:${ES_PASS}" \
  "${ES_URL}/_cat/indices/jaeger-prod-*?v&s=store.size:desc&h=health,status,index,pri,rep,docs.count,store.size,pri.store.size"
```

Watch for:

- Disk usage per node, not just cluster-wide totals.
- Fastest-growing indices and daily growth rate.
- Spread between `pri.store.size` and `store.size`, reflecting replica storage footprint.
- Skewed shard sizes or uneven distribution across nodes.
- Indices locked read-only after crossing the flood-stage watermark.

When a disk watermark is breached:

1. Identify the node and filesystem running low on space.
2. Identify which indices consume the most space and their growth rate.
3. Verify whether rollover/retention jobs are running.
4. Expand disks or add nodes per capacity plans if needed.
5. Delete data strictly via approved lifecycle policies; never delete indices needed for active incidents.
6. Once disk drops below thresholds, check index blocks and allocation state per backend version docs.

Never disable disk watermarks just to force Jaeger to keep writing. That can crash nodes and heighten data-loss risk.

## Detecting Trace Write Errors

Write errors can occur at the OTLP receiver, processors, Jaeger storage exporter, or backend. Compare spans accepted by the receiver against spans successfully sent by the exporter.

### Monitoring Jaeger Telemetry

Jaeger v2 builds on OpenTelemetry Collector components. Depending on version and enabled telemetry level, common internal metrics include:

| Metric | Operational meaning |
|---|---|
| `otelcol_receiver_accepted_spans` | Spans accepted by the receiver. |
| `otelcol_receiver_refused_spans` | Spans refused by the receiver. |
| `otelcol_exporter_sent_spans` | Spans successfully sent by the exporter. |
| `otelcol_exporter_send_failed_spans` | Spans the exporter failed to send. |
| `otelcol_exporter_enqueue_failed_spans` | Spans that failed to enter the exporter queue, if emitted by the component. |
| `otelcol_processor_dropped_spans` | Spans dropped by processors, if emitted by the processor. |

Metric names and labels can change across Collector/component versions and telemetry configs. Inspect Jaeger's live metrics endpoint before locking down PromQL queries or alerts.

A key indicator is divergence between accepted spans and sent spans. If receiver accepted climbs while exporter sent lags behind, check processor drops, exporter queues, send failures, and backend responses. Never compare raw cumulative counters at a single instant; use `rate()` or `increase()` over appropriate time windows.

Example PromQL when metrics are available:

```promql
sum(rate(otelcol_receiver_refused_spans[5m]))
```

```promql
sum(rate(otelcol_exporter_send_failed_spans[5m]))
```

```promql
sum(rate(otelcol_exporter_sent_spans[5m]))
```

### Common Backend Errors

| Error | Possible cause | What to check |
|---|---|---|
| HTTP `429` / rejected execution | Saturated write/bulk thread pool or indexing pressure | Write queue, rejected count, CPU, heap, bulk size, and ingest rate. |
| HTTP `400` mapping/parsing error | Incompatible field type or mapping conflict | Error body, index template/mappings, and schema version. |
| HTTP `401` / `403` | Invalid credentials or missing index write permissions | Secrets, roles, index privileges, and auth proxies. |
| HTTP `5xx` | Cluster/node fault, unavailable shard, or backend overload | Cluster health, node logs, shard allocation, and JVM. |
| Timeout / connection reset | Network, overloaded node, huge request, or too-short timeout | Network, exporter retry/queue, bulk request size, and backend latency. |
| Disk watermark / read-only block | Disk exceeded protective threshold | Disk allocation, index size, lifecycle, and block settings. |
| Circuit breaker exception | Request or aggregation demands too much memory | Query shape, heap, fielddata, shard count, and concurrency. |

Do not treat every error by raising timeouts. For `429`, higher timeouts do not drain saturated write queues; reduce pressure, scale capacity, or carefully tune batching/queues.

## Inspecting Write Thread Pools and Indexing Pressure

```bash
curl --fail --silent --show-error --user "${ES_USER}:${ES_PASS}" \
  "${ES_URL}/_cat/thread_pool?v&h=node_name,name,active,queue,rejected,completed"

curl --fail --silent --show-error --user "${ES_USER}:${ES_PASS}" \
  "${ES_URL}/_nodes/stats/thread_pool,fs,jvm,indices?pretty"
```

Focus on:

- `write` or `bulk` thread pool depending on version: active threads, queue, and rejections.
- Search thread pool: queue and rejections during query spikes.
- Indexing rate and indexing latency per node/index.
- JVM heap, garbage collection, and memory pressure.
- CPU, filesystem I/O, and network throughput.

If `rejected` climbs steadily, the backend cannot keep pace with writes. You can shed load intentionally via sampling, check for retry storms, scale nodes, optimize shard layout, or tune batch sizes. Re-measure every change because overly large batches can also raise memory pressure and request duration.

### Checking from the Jaeger Side

When exporter sends fail:

1. Read Jaeger storage exporter logs for status codes and response bodies.
2. Check accepted/refused spans at the receiver.
3. Check processor drops and exporter queues.
4. Correlate error timestamps with backend rejection counts and cluster health.
5. Confirm the storage exporter uses the intended backend name, URL, and credentials.
6. Check whether retries inflate queues or replay data too long.

If the receiver refuses or fails to accept spans, inspect the OTLP endpoint, protocol, payloads, or network between applications and Jaeger. If accepted climbs while the storage exporter fails writes, focus on the exporter and backend.

## Monitoring Query Latency

Query latency can rise in Jaeger Query, the network, or Elasticsearch/OpenSearch. Measure from both ends:

- Jaeger Query latency: duration users/APIs wait for results.
- Backend search latency: duration Elasticsearch/OpenSearch takes to process search requests.
- Queue wait: time requests sit in the search thread pool queue.
- Network latency: transit time between Jaeger Query and backend.
- Storage I/O: time reading segments/pages from disk or cache.

Inspect the search thread pool:

```bash
curl --fail --silent --show-error --user "${ES_USER}:${ES_PASS}" \
  "${ES_URL}/_cat/thread_pool?v&h=node_name,name,active,queue,rejected,completed"
```

If search queues/rejections rise alongside Jaeger Query latency, the backend may be overloaded or query concurrency too high. If backend search latency stays low while Jaeger Query lags, inspect network, query service CPU, serialization, storage adapter, and Jaeger-side waits.

### Using Slow Logs and Query Profiling

Elasticsearch/OpenSearch supports per-index search slow logs. When latency spikes, inspect slow logs for expensive queries, wide shard fan-out, or heavy aggregations. The Profile API can inspect costly query phases during investigations, though profiling adds overhead and should not stay enabled broadly in production.

Common causes:

- Overly wide lookback windows scanning many indices or shards.
- Too many small shards inflating fan-out and coordination overhead.
- Aggregations on high-cardinality or poorly mapped fields.
- Node heap/GC pressure or starved filesystem cache.
- Saturated search thread pool queues from concurrent users/dashboards.
- One hot node or shard absorbing disproportionate traffic.
- Index lifecycles keeping more active indices than planned.

If Trace ID lookups are slow, check the index/shard holding those spans and Jaeger's query path. If service/time-range searches are slow, shard counts and time bounds typically dominate.

### Distinguishing Slow Queries from Unwritten Traces

If the Jaeger UI spins and returns empty results, the query may have timed out or the backend returned an error—which differs from the trace not existing. Check Query API statuses, Jaeger Query logs, backend search rejections, and storage responses before concluding data loss.

## Estimating Capacity and Data Growth Rate

Required capacity depends on spans/second, average stored span footprint, retention, replicas, and backend overhead. Rough primary storage estimate:

\[
PrimaryStorage \approx SpansPerSecond \times AvgStoredBytesPerSpan \times 86400 \times RetentionDays
\]

Approximate physical storage including replicas:

\[
TotalStorage \approx PrimaryStorage \times (1 + ReplicaCount) + Headroom
\]

`AvgStoredBytesPerSpan` should be measured on real data, counting index overhead consistently with your measurement definition. Using raw pre-indexing JSON payload sizes requires adding index overhead and adjusting for compression; do not apply one multiplier blindly across backends.

For example, averaging 1,500 spans/second at roughly 2 KiB per span in primary storage with 14-day retention:

\[
1500 \times 2048 \times 86400 \times 14 \approx 3.7\;TB
\]

This is roughly 3.7 TB (decimal) of primary data before replicas and headroom. With one replica, raw cluster storage roughly doubles before accounting for other overheads.

### Factors That Drive Storage Growth

- Higher sampling rates or storing 100% of traces.
- Spans carrying extensive attributes, events, links, or long stack traces.
- High-cardinality attributes like user IDs, request IDs, or dynamic-ID URLs.
- Higher replica counts added for fault tolerance.
- Index overhead, mappings, and segment metadata.
- Longer retention or stalled lifecycle cleanup jobs.
- Multiple environments writing mistakenly to the same cluster/index prefix.

Measure daily footprints and calculate growth rate:

```bash
curl --fail --silent --show-error --user "${ES_USER}:${ES_PASS}" \
  "${ES_URL}/_cat/indices/jaeger-prod-*?v&h=index,docs.count,pri.store.size,store.size"
```

Capture periodic snapshots to compute growth/day. Use measured data to forecast when nodes reach low/high/flood-stage watermarks, factoring in cluster scaling lead times.

## Managing Shards and Index Lifecycle

Too many tiny shards inflate heap, metadata, and search fan-out cost. Too few huge shards turn single shards into bottlenecks or complicate balanced placement. Track:

- Primary and replica shards per index.
- Shard sizes and document counts.
- Shard distribution per node.
- Rollover intervals and active index counts.
- Search/write latency per index.

Jaeger may create index groups by data type and time depending on storage backend, version, and config. Do not assume uniform prefixes or rollover schedules. Identify actual deployment index patterns before applying lifecycle policies.

Elasticsearch offers Index Lifecycle Management (ILM); OpenSearch offers Index State Management (ISM). Use policies to roll over, move tiers, or expire old data per approved retention. Avoid running ad-hoc `delete_by_query` cron jobs in production, as they generate heavy load and risk purging data needed for active investigations.

Before enabling policies:

1. Identify Jaeger's exact index patterns.
2. Check alias/rollover behavior of the storage backend and Jaeger version.
3. Align retention with incident response and compliance needs.
4. Verify policies scope strictly to the intended environment's Jaeger indices.
5. Test on lower environments or sample indices.
6. Monitor delete/rollover execution and disk usage post-change.

## Environment-Scoped Storage Configuration and Index Names

Abbreviated example of Jaeger v2 referencing an Elasticsearch backend:

```yaml
extensions:
  jaeger_storage:
    backends:
      traces_backend:
        elasticsearch:
          server_urls:
            - ${env:ES_URL}
          auth:
            basic:
              username: ${env:ES_USERNAME}
              password: ${env:ES_PASSWORD}
          indices:
            index_prefix: ${env:ES_INDEX_PREFIX}

  jaeger_query:
    storage:
      traces: traces_backend

exporters:
  jaeger_storage_exporter:
    trace_storage: traces_backend
```

In production, `ES_URL`, credentials, and `ES_INDEX_PREFIX` should be injected from secret/config management. A prefix like `jaeger-prod` separates production indices from test/dev, though prefixes do not replace index access controls. Jaeger's account should carry permissions scoped only to needed indices.

If the exporter writes cleanly yet Jaeger Query misses traces, confirm both exporter and query reference `traces_backend`, and verify backend endpoints/credentials. When multiple Jaeger deployments share a cluster, keep index prefixes and ACLs strictly separated.

## Essential Operational Alerts

Alerts should map to clear actions and baseline-derived thresholds. A starter alert set:

| Signal | Suggested alert condition | First action |
|---|---|---|
| Cluster health red | Any primary shard unassigned for a brief defined window | Check shard allocation and node failures. |
| Sustained yellow cluster health | Replicas unassigned longer than allowed | Check node count, disk, and allocation awareness. |
| Disk watermark | Node disk approaching high/flood-stage watermark | Check growth, lifecycle, and expand capacity. |
| Write rejections | Write/bulk rejections climbing steadily | Reduce ingest pressure, check queues, CPU, and indexing pressure. |
| Exporter failures | `send_failed_spans` elevated over consecutive windows | Check Jaeger exporter logs and backend responses. |
| Search rejections | Search queue/rejections climbing | Check query concurrency, shard counts, and slow logs. |
| Query P95/P99 | Exceeds baseline/SLO across multiple windows | Separate Jaeger query latency from backend search latency. |
| Storage growth | Forecast hits watermark sooner than scaling lead time | Adjust retention, sampling, or capacity. |
| Lifecycle failure | Rollover/retention job failed | Check policy, index pattern, and backend permissions. |

Never alert solely on a single CPU or heap threshold for storage. Combine queues/rejections, latency, disk, and user-facing symptoms. Brief CPU spikes may represent normal load; rejected writes or unavailable primary shards are more direct signals.

## Runbook: Jaeger Cannot Write New Traces

1. Grab a test Trace ID and confirm the application exported OTLP.
2. Check receiver accepted/refused spans on Jaeger.
3. Check processor drops, memory limiters, and batching.
4. Check storage exporter sent/failed spans and response logs.
5. Query `/_cluster/health` and inspect node/shard states.
6. Check write thread pool queues/rejections and indexing pressure.
7. Check disk watermarks, index blocks, and backend credentials.
8. Fix the root cause and let retries/queues drain per design.
9. Emit a new trace and query back by Trace ID.
10. Document potential data-loss windows; never assume rejected spans replay automatically if exporter queues expired or processes restarted.

## Runbook: Jaeger Query Slow or Timing Out

1. Record endpoint, query type, time range, and searched trace/service.
2. Measure Jaeger Query latency and inspect storage error logs.
3. Check search thread pool active/queued/rejected counts.
4. Check node heap/GC, CPU, disk I/O, and shard distribution.
5. Inspect index/shard counts and slow search logs.
6. Test an equivalent backend query directly if authorized.
7. Narrow the time range or concurrency to isolate shard fan-out.
8. Optimize shard/index lifecycles or scale backend capacity based on data.
9. Confirm Query API and Jaeger UI recover using a known Trace ID.

## Symptom and Root-Cause Matrix

| Symptom | Common causes | Where to verify |
|---|---|---|
| Cluster `red` | Unassigned primary shard, lost node, or corruption | `/_cluster/health`, `/_cat/shards`, allocation explain, and node logs. |
| Sustained `yellow` cluster | Unassigned replicas, insufficient nodes, or disk pressure | Health API, allocation explain, and disk allocation. |
| New traces missing | Exporter failures, 429, auth, mapping, or disk blocks | Jaeger exporter logs, receiver/exporter metrics, and backend write logs. |
| Write queue climbing | Ingest outpaces indexing capacity | Thread pool stats, CPU, heap, and bulk pressure. |
| Query latency rising | Search queue, shard fan-out, slow query, or storage I/O | Jaeger Query metrics, search thread pool, and slow logs. |
| Search 403 | Query account lacks permissions | Backend roles, index privileges, and Jaeger credentials. |
| Disk nearly full | Retention stalled, ingest grew, or oversized shards/replicas | Cat allocation/indices, lifecycle policy, and growth/day. |
| UI says trace not found yet query timed out | Backend slow or query errored | Query API status, Jaeger logs, and backend search responses. |
| Single hot node | Shard skew or uneven routing | Cat allocation, node stats, and shard sizes. |
| Old data lost prematurely | Wrong ILM/ISM policy or overly broad prefix match | Lifecycle explain/status and index patterns. |

## Operational Checklist

- [ ] Baselines captured per environment for ingest rate, write/query latency, and storage growth.
- [ ] Cluster health, node count, and shard allocation monitored.
- [ ] Disk usage and watermarks alerted prior to flood stage.
- [ ] Jaeger receiver accepted/refused and exporter sent/failed spans tracked.
- [ ] Write/bulk queues and rejected counts have dashboards/alerts.
- [ ] Search queues, rejected counts, and query P95/P99 monitored.
- [ ] JVM heap, GC, CPU, filesystems, and I/O monitored per node.
- [ ] Index prefixes and access permissions separated by environment.
- [ ] Retention, rollover, ILM/ISM, and backup/restore verified.
- [ ] Runbooks ready for write failures, query timeouts, red/yellow clusters, and disk pressure.
- [ ] Verified end-to-end with a test Trace ID from OTLP ingest to Jaeger Query.
- [ ] Index prefixes are not used in place of backend authorization.

## Key Takeaways

Monitoring Jaeger storage requires combining Jaeger telemetry with Elasticsearch/OpenSearch metrics and APIs. Cluster health shows shard state; write thread pools, exporter failures, and indexing pressure reflect ingest capacity; search queues, slow logs, and query latency reflect search health; disk, index sizes, and retention reflect capacity headroom.

When traces fail to write, trace `receiver -> processor -> storage exporter -> backend`. When queries slow down, trace `Jaeger Query -> search thread pool -> shards/nodes -> disk/JVM`. Size capacity from spans/second, stored span size, retention, and replicas; manage lifecycles on actual index patterns. `green` does not guarantee fast queries, `yellow` does not necessarily lose primary data yet weakens redundancy, and `red` can make portions of data inaccessible.

## References

- [Jaeger v2.23 – Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/): configuring and operating trace storage backends.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): `jaeger_storage`, storage exporter, query, and pipelines.
- [Jaeger v2.23 – Monitoring](https://www.jaegertracing.io/docs/2.23/operations/monitoring/): Jaeger internal telemetry and metrics.
- [Elasticsearch – Cluster health API](https://www.elastic.co/guide/en/elasticsearch/reference/current/cluster-health.html): green/yellow/red status and shard health.
- [Elasticsearch – CAT APIs](https://www.elastic.co/guide/en/elasticsearch/reference/current/cat.html): inspecting nodes, shards, allocation, indices, and thread pools.
- [Elasticsearch – Index lifecycle management](https://www.elastic.co/guide/en/elasticsearch/reference/current/index-lifecycle-management.html): rollover, retention, and index lifecycle management.
- [OpenSearch – Cluster health](https://docs.opensearch.org/latest/api-reference/cluster-api/cluster-health/): cluster health and shard allocation.
- [OpenSearch – Index State Management](https://docs.opensearch.org/latest/im-plugin/ism/index/): automating rollover and retention.
- [OpenTelemetry Collector – Internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/): metrics and logs for monitoring Collector pipelines.
