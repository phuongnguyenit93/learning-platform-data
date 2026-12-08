# Monitoring Heap, GC, CPU, Disk, Shards, and Latency

## 1. Why Monitor Multiple Resource Layers?

An Elasticsearch cluster can continue answering requests while users experience slow searches, delayed indexing, or 429 errors in applications. The same symptom can stem from many causes: insufficient JVM heap space, continuous garbage collection, saturated CPU, nearly full disks, skewed shard distribution, backed-up thread pool queues, or an overly expensive query.

Effective monitoring requires combining metrics across three layers:

- **Node and OS:** CPU, RAM, swap, file descriptors, disk capacity, and I/O.
- **Elasticsearch runtime:** JVM heap, GC, thread pools, circuit breakers, indexing pressure, and shard allocation.
- **Request and application:** search/indexing latency, timeouts, rejected requests, throughput, errors, and client-side experience.

Do not draw conclusions from a single metric snapshot. Heap climbs and drops with GC cycles; CPU can spike briefly during merges; disk usage can vary across nodes due to differing shard sizes. Observe trends over time, compare nodes sharing the same role, and correlate with workload shifts.

This lesson belongs to the **Observability and Troubleshooting** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers full-text indexing and search, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, query optimization, security, backup, and Java or Spring Data Elasticsearch integration. This content provides ways to monitor resources that directly affect cluster stability and latency.

After this lesson, you will be able to collect node/index statistics, interpret heap pressure and GC, detect CPU hotspots, track disk watermarks, inspect shard health, measure latency in the proper scope, and establish a data-driven diagnostic workflow.

## 2. Monitoring Architecture and Tools

Elasticsearch provides multiple APIs for point-in-time checks. For continuous monitoring, you can use AutoOps or Stack Monitoring:

| Tool | Role |
|---|---|
| AutoOps | Analyzes multiple metrics, detects issues, and recommends remediation based on cluster state. |
| Kibana Stack Monitoring | Visualizes health, resources, indexing/search, shard recovery, and logs across the Elastic Stack. |
| Nodes Stats / Indices Stats APIs | Retrieves detailed node, index, and shard metrics for investigations or monitoring integrations. |
| CAT APIs | Quickly inspects node, shard, allocation, and thread pool status in Kibana Console or the CLI. |
| Logs, APM, and application metrics | Measures actual request latency, timeouts, retries, and correlates with Elasticsearch activity. |

With Stack Monitoring, metrics/logs are collected and stored in Elasticsearch for Kibana visualization and alerting. In production, retain monitoring data long enough to examine trends before incidents occur. A dedicated monitoring deployment can be used to avoid dashboard queries adding load to the monitored cluster.

Elastic documentation currently recommends AutoOps or Stack Monitoring via Elastic Agent/Metricbeat. The legacy Elasticsearch Monitoring plugin is deprecated and scheduled for removal in 10.0; do not start new deployments using the legacy mechanism.

## 3. Distinguishing Point-in-Time Metrics and Cumulative Counters

Some APIs return instantaneous values, while others return cumulative counters accumulated since node or shard startup.

| Group | Examples | How to Read |
|---|---|---|
| Point-in-time gauge | CPU percent, heap used, disk available, thread pool queue | Track time series and duration above threshold. |
| Cumulative counter | GC collection count/time, search total/time, indexing total/time, rejected tasks | Take two samples over time and compute the delta. |
| State | Shard STARTED/UNASSIGNED, cluster green/yellow/red, index write block | Check state transitions and causes. |
| Histogram/percentile | Latency p50/p95/p99 from APM or metrics systems | Compare latency distributions, not just averages. |

For example, a search counter increasing from 1,000 to 1,400 over one minute means 400 executions were recorded in that interval. Do not treat 1,400 directly as the current rate.

When an index or shard is relocated to another node, some shard-level statistics may reset. When computing deltas, handle counter resets and do not treat negative differences as valid data.

## 4. Collecting Node Statistics

The Nodes Stats API is the starting point for observing runtime behavior:

```http
GET /_nodes/stats/jvm,process,os,fs,thread_pool,breaker
```

Main metric groups:

- `jvm`: heap, non-heap, GC collectors, and uptime.
- `process`: process CPU, memory, and file descriptors.
- `os`: operating system CPU, load average, RAM, and swap.
- `fs`: filesystem capacity and disk information.
- `thread_pool`: active threads, queues, and rejected tasks.
- `breaker`: memory estimates, limits, and circuit breaker trip counts.

You can scope to a single node when investigating hotspots:

```http
GET /_nodes/es-data-03/stats/jvm,process,os,fs,thread_pool,breaker
```

This API returns detailed JSON. Restrict metric groups when you only need a subset, and avoid scraping all stats too frequently since collection itself has a cost.

The Nodes Stats API requires the `monitor` or `manage` cluster privilege. Grant `monitor` to monitoring accounts if sufficient; do not grant `superuser` solely to read metrics.

## 5. How JVM Heap Differs from Node RAM

Elasticsearch runs on the JVM, but heap is only part of the memory a node requires.

| Memory Type | Role |
|---|---|
| JVM heap | Java objects, indexing buffers, query state, certain caches, and metadata. |
| JVM non-heap | Metaspace, code cache, and other runtime management regions. |
| Off-heap/native | Network buffers, native allocations, memory-mapped files, and off-heap structures. |
| Filesystem cache | OS-managed caching for Lucene segment files. |
| Other process memory | Agents, sidecars, monitoring, and other services on the same host/container. |

Accordingly, host RAM usage can be high even when heap usage is low. Elasticsearch leverages the filesystem cache to read segments quickly; allocating too much RAM to the heap can starve the memory available for this cache.

In containers, calculate against the container memory limit, not the host's physical RAM. If running multiple nodes on the same host, the combined heap of all nodes must also fit within the shared memory budget.

## 6. Reading Heap Usage and Memory Pressure

Quickly inspect heap per node:

```http
GET /_cat/nodes?v=true&s=heap.percent:desc&h=name,node.role,heap.current,heap.max,heap.percent
```

`heap.percent` is the percentage of heap in use at sampling time. With G1GC, heap typically rises and drops after GC, forming a sawtooth pattern. A single high instantaneous heap value is insufficient to conclude a node is overloaded.

Elastic recommends monitoring **JVM memory pressure**, based on the old generation pool, because it reflects long-term memory pressure better than instantaneous heap percentage.

Retrieve old generation pool stats:

```http
GET /_nodes/stats?filter_path=nodes.*.name,nodes.*.jvm.mem.pools.old
```

Approximate calculation per node:

```text
memory_pressure_percent =
  100 * old.used_in_bytes / old.max_in_bytes
```

This represents old generation pool utilization as documented by Elastic. Track the trend across multiple samples rather than a single value.

Elastic recommends investigating and reducing memory pressure if it remains above 85%. On Elastic Cloud Hosted/Enterprise, UI indicators may turn red starting at 75%; that is a deployment UI warning threshold, not a universal threshold proving every cluster is failing.

## 7. Common Causes of High Heap Pressure

Frequent causes include:

- Too many small shards on a node, forcing heap to hold excessive metadata and management structures.
- High-cardinality aggregations or aggregations producing too many buckets.
- Queries returning too many hits, using memory-heavy sorts/fielddata, or processing large candidate sets.
- Fielddata enabled on `text` fields.
- Mappings with too many fields or complex nested structures.
- Ingest pipelines, scripts, or concurrent workloads allocating many objects.
- Heap sized too small for the node's role and workload.

Do not immediately increase heap when seeing high pressure. First inspect shard count, queries/aggregations, fielddata, mappings, and workloads. Raising heap beyond budget can starve the OS filesystem cache or induce swapping, severely degrading performance.

## 8. Heap Sizing and What Not to Tune Arbitrarily

Elasticsearch automatically selects heap size based on node roles and available memory; this is the recommended configuration for most production clusters.

If overriding is truly necessary:

- `Xms` and `Xmx` must be equal.
- Heap should not exceed 50% of memory available to the node.
- Remaining RAM is needed for the filesystem cache, off-heap memory, JVM, and other processes.
- Keep below the compressed ordinary object pointers threshold; 26 GB is a safe mark on most systems, though the exact threshold depends on JVM and platform.
- In containers, calculate using the container's memory limit.

Do not change heap by editing the original `jvm.options` file directly. When there is a clear reason to override, use a separate file inside `jvm.options.d/` and plan rolling node restarts appropriately.

Example dedicated JVM options file:

```text
-Xms8g
-Xmx8g
```

This is merely an example for a node with sufficient memory; do not copy these values to every deployment. Do not use a larger heap as a default fix for oversharding or inefficient queries.

## 9. Monitoring Garbage Collection (GC)

Elasticsearch uses G1GC. GC reclaims unused objects, but when GC frequency or duration climbs high, CPU available for requests drops and latency can rise.

The Nodes Stats API provides collection counts and total times:

```http
GET /_nodes/stats/jvm?filter_path=nodes.*.name,nodes.*.jvm.gc.collectors
```

Key fields:

| Field | Meaning |
|---|---|
| `collection_count` | Total number of collector runs since JVM startup. |
| `collection_time_in_millis` | Total time spent by the collector. |
| Collector name | Typically distinguishes collectors for young generation and old generation. |

Take two samples and compute deltas:

```text
GC_count_rate = delta(collection_count) / elapsed_seconds
GC_time_ratio = delta(collection_time_ms) / (elapsed_seconds * 1000)
```

Example: if GC time increases by 8 seconds over 60 seconds, the collector used roughly 13.3% of that window. This is total reported collector time, not individual request pause times.

## 10. Reading GC Logs

GC logs are enabled by default in Elasticsearch configuration. They are usually stored alongside Elasticsearch logs and rotated under default settings.

An entry looks like:

```text
[INFO ][o.e.m.j.JvmGcMonitorService] [es-data-03]
[gc][12345] overhead, spent [21s] collecting in the last [40s]
```

This example shows the node spent 21 seconds out of the last 40 seconds on GC. When seeing repeated entries like this, correlate timestamps with heap pressure, CPU, and latency.

Elastic provides reference guidelines for GC:

| Collector | Completion Time | Reference Frequency |
|---|---:|---:|
| Young GC | under 50 ms | roughly once every 10 seconds |
| Old GC | under 1 second | no more than once every 10 minutes |

These are operational reference guidelines, not fixed SLAs for every workload or JVM. For deep investigation, collect GC logs and heap dumps during high heap pressure windows. Heap dumps can contain sensitive data; strictly control access and storage locations.

## 11. Monitoring CPU and Load Average

View per-node CPU via the CAT Nodes API:

```http
GET /_cat/nodes?v=true&s=cpu:desc&h=name,node.role,master,cpu,load_1m,load_5m,load_15m,available_processors
```

Columns:

- `cpu`: system CPU percentage near sampling time.
- `load_1m`, `load_5m`, `load_15m`: load averages over respective windows.
- `available_processors`: number of processors available to the JVM.
- `node.role`: node roles to compare nodes within the same tier.
- `master`: indicates the currently elected master node.

Sustained CPU above 95% over a prolonged period is a signal to investigate per Elastic guidance, though actual alert thresholds must align with system workloads and SLOs.

Load average is not CPU percentage. It reflects runnable processes and certain I/O-waiting processes depending on the OS. Compare load against processor count and response latency; high load alone does not prove CPU is the bottleneck.

CAT APIs are designed for humans reading Kibana Console or CLI output, not as application integration APIs.

## 12. Using Hot Threads to Find CPU Hotspots

When a node exhibits high CPU, capture stack traces of active threads:

```http
GET /_nodes/es-data-03/hot_threads?type=cpu&interval=500ms&snapshots=10&threads=5
```

The Hot Threads API takes multiple stack trace samples over an interval. Common stacks:

| Stack Signal | Investigation Path |
|---|---|
| `org.elasticsearch.search` | Heavy queries, scoring, fetching, or aggregations. |
| `org.elasticsearch.index` | Indexing, refreshing, merging, or segment work. |
| `org.elasticsearch.ingest` | Ingest pipelines or CPU-heavy processors. |
| `GlobalOrdinalsBuilder` | Building global ordinals for aggregations/sorting. |
| `org.elasticsearch.xpack.esql` | ES|QL queries executing. |
| GC/JVM stacks | Cross-check heap pressure and GC logs. |

Hot threads is a snapshot of threads during the sampling window and does not map one thread strictly to one specific task. Sample multiple times and combine with the Tasks API, thread pools, and logs.

You can switch `type` to `wait` or `block` to observe waiting or blocked threads when CPU is low yet requests remain slow.

## 13. Thread Pools, Queues, and Rejected Requests

Elasticsearch uses thread pools to coordinate tasks such as search, write, get, and management. When a thread pool is busy, requests can queue. When the queue fills up, Elasticsearch rejects further requests and typically returns HTTP 429.

Retrieve stats:

```http
GET /_nodes/stats/thread_pool
```

Key fields:

- `active`: threads currently executing.
- `queue`: tasks currently waiting.
- `rejected`: total rejected tasks.
- `completed`: total completed tasks.

Or view quickly:

```http
GET /_cat/thread_pool?v=true&s=queue:desc
```

The `rejected` counter is cumulative. If it increases continuously while `queue` remains high, the node cannot keep up with incoming work. Arbitrarily increasing queue size only makes requests wait longer and holds more memory; reduce load, optimize queries/bulk requests, balance shards, or add capacity instead.

## 14. Monitoring Disk Space and I/O

Disk stores shard data, translogs, segments, and operational files. Full disks can block allocation, cause recoveries to fail, or halt indexing.

Check disk space per node:

```http
GET /_cat/nodes?v=true&h=name,node.role,disk.total,disk.used,disk.avail,disk.used_percent
```

Check shard count and allocated disk space:

```http
GET /_cat/allocation?v
```

Check filesystem details via Nodes Stats:

```http
GET /_nodes/stats/fs
```

Trackable fields include total capacity, available space, disk reads/writes, and mount path details. Depending on the OS and storage driver, some I/O metrics may be unsupported or not fully reflect physical latency.

Do not force equal disk usage percentages if doing so worsens placement. Shard sizes, write loads, data tiers, replicas, and per-index workloads all affect resource consumption.

## 15. Disk Watermarks and Elasticsearch Reactions

Elasticsearch uses disk watermarks to protect nodes from running out of space. Default thresholds by percentage of disk used:

| Watermark | Default | Behavior |
|---|---:|---|
| Low | 85% | Restricts allocating new shards to nodes above threshold; exceptions exist for primaries of new indices. |
| High | 90% | Elasticsearch attempts to relocate shards away from nodes above threshold. |
| Flood stage | 95% | Applies write block `index.blocks.read_only_allow_delete` to indices with shards on the breaching node. |

When disk usage drops below the high watermark, Elasticsearch automatically removes the write block applied by the flood stage.

Watermarks can also be configured using free byte values instead of used percentages. Do not mix percentages and bytes across low, high, and flood-stage settings. Max headroom can cap the free space required on very large disks; read both watermarks and headroom when analyzing.

Check current settings:

```http
GET /_cluster/settings?include_defaults=true&filter_path=*.cluster.routing.allocation.disk.*
```

Do not raise watermarks to hide a nearly full disk. That can let Elasticsearch keep writing until the filesystem runs completely out of space. Add capacity, delete expired data per retention, fix ILM, reduce ingest, or move shards cleanly.

## 16. Monitoring Cluster and Shard Health

The Cluster Health API provides overall status:

```http
GET /_cluster/health
```

There are three main statuses:

| Status | Meaning |
|---|---|
| `green` | All primary and replica shards are allocated. |
| `yellow` | All primaries are active, but at least one replica is unassigned. |
| `red` | At least one primary shard is unassigned; some data may be inaccessible. |

A `yellow` cluster does not mean primary data is lost, though redundancy is reduced. A `red` cluster can make part of the data unavailable.

Check shard details:

```http
GET /_cat/shards?v=true&h=index,shard,prirep,state,docs,store,node,unassigned.reason
```

Compare primary/replica counts, shard states, node placement, document counts, and store sizes. Look for shards stuck in `UNASSIGNED`, `INITIALIZING`, or prolonged `RELOCATING` states.

## 17. Diagnosing Unassigned Shards and Imbalance

If a shard is unassigned, use the Allocation Explain API:

```http
POST /_cluster/allocation/explain
{
  "index": "orders-2026",
  "shard": 0,
  "primary": false
}
```

The API explains why a shard is unassigned or why it remains on its current node. Read:

- `current_state`: current state.
- `unassigned_info`: reason the shard became unassigned.
- `can_allocate`: conclusion on whether allocation is possible.
- `node_allocation_decisions`: per-node decisions.
- `deciders`: `YES`, `NO`, or `THROTTLE` decisions.

Common causes:

- Not enough eligible nodes to hold replicas.
- Disk watermarks or data tiers disallow allocation.
- Allocation filtering or awareness rules exclude nodes.
- Shard limits reached.
- Recovery is throttled or allocation retries failed repeatedly.
- No valid shard copy remains for recovery.

Do not run manual reroute commands before understanding the deciders. If no valid data copy remains, evaluate restoring from snapshot instead of forcing a shard onto a node.

## 18. Recognizing Oversharding and Shard Hotspots

Every shard consumes heap, file handles, metadata, threads, and management overhead. Too many small shards can drive up overhead, GC, and CPU even when document volume is modest.

Signs to check:

- Shard count grows faster than data volume.
- Many shards are very small.
- Master node uses high heap or processes cluster state slowly.
- Some nodes have significantly higher shard counts or disk usage than peers in the same tier.
- Query latency rises due to fan-out across many shards.
- Frequent recovery and rebalancing consume I/O.

There is no single optimal shard count for every cluster. Consider heap per node, index count, shard size, ingest rate, query patterns, replicas, and data tiers. Consolidating small indices/shards, configuring proper ILM rollover, and deleting expired data help reduce oversharding.

A shard hotspot can also result from skewed tenants or routing keys. Total cluster shard count may look balanced while a single shard handles most requests.

## 19. Distinguishing Latency Types

When someone says search is slow, clarify which layer is being measured:

| Metric | Scope |
|---|---|
| Client round-trip latency | Total time the application waits, including network, retries, load balancers, and client-side processing. |
| Search response `took` | Time Elasticsearch reports for search request execution; does not include full client-observed time. |
| Query logging duration | Full request duration measured by Elasticsearch on the coordinating node, including query context and outcome. |
| Search slow log | Shard-level query/fetch execution time. |
| Indexing slow log | Index/shard-level indexing operation time. |
| Index Stats time | Cumulative counters for search/indexing, used for trends and deltas. |

Do not compare these values directly as if they measure the exact same latency. For instance, low slow log query phase time combined with high client round-trip time can indicate network delay, queueing, or coordinating/reduce overhead.

To evaluate user experience, use APM or client metrics and monitor p50/p95/p99. `took` and slow logs help isolate the portion of time spent inside Elasticsearch.

## 20. Query Logging and Slow Logs

### Query Logging

Per current documentation, Query logging is a Stack Preview feature in Elasticsearch 9.4+ and is unavailable on Serverless. It records overall search request duration as measured by Elasticsearch, query type, index, outcome, shard counts, and trace context.

Enable with a threshold in supported environments:

```http
PUT /_cluster/settings
{
  "persistent": {
    "elasticsearch.querylog.enabled": true,
    "elasticsearch.querylog.threshold": "500ms"
  }
}
```

Query logging supports Query DSL, ES|QL, EQL, and SQL. Logs are written asynchronously on coordinating nodes; if log throughput exceeds write capacity, some entries may be dropped. Query bodies and user details can be sensitive, so control log read access, thresholds, and retention windows.

Turn off the feature after finishing investigations if no longer needed:

```http
PUT /_cluster/settings
{
  "persistent": {
    "elasticsearch.querylog.enabled": false
  }
}
```

### Search and Indexing Slow Logs

Slow logs record operations exceeding configured thresholds. Search slow logs record query and fetch phases separately at the shard level; indexing slow logs record slow indexing operations.

Example temporary configuration for an index group:

```http
PUT /orders-*/_settings
{
  "index.search.slowlog.threshold.query.warn": "2s",
  "index.search.slowlog.threshold.fetch.warn": "1s",
  "index.indexing.slowlog.threshold.index.warn": "2s"
}
```

Slow logs can add logging and disk overhead. Enable them only on relevant indices, choose appropriate thresholds, and disable them after investigating. Search query logging is a more unified option when supported by the environment; slow logs remain useful for shard-level search phases and remain the way to capture slow indexing operations.

## 21. Reading Index Stats for Trend Analysis

Retrieve statistics for an index:

```http
GET /orders-2026/_stats/search,indexing,store,merge?level=shards
```

Fields to watch:

- Search: `query_total`, `query_time_in_millis`, `fetch_total`, `fetch_time_in_millis`.
- Indexing: `index_total`, `index_time_in_millis`, `index_failed`, `is_throttled`, `throttle_time_in_millis`.
- Store: index and shard storage size.
- Merge: active merges, total merge time, and throttle time.

Index Stats returns `primaries` and `total` by default. `primaries` counts primary shards only; `total` sums primary and replica shards. Always compare within the same scope.

Example computing average shard query execution time in a window:

```text
average_query_ms =
  delta(query_time_in_millis) / delta(query_total)
```

This is average query execution time across measured shards, not p95 or client latency. When queries run in parallel across multiple shards, total shard time can exceed wall-clock time.

Counters are cumulative; sample twice in the same scope, handle resets from restarts/relocations, and compute deltas. Do not rely on a single counter value to assess current performance.

## 22. Correlating Heap, GC, CPU, Disk, Shards, and Latency

Signals that commonly appear together:

| Observation | Possible Cause | Next Checks |
|---|---|---|
| High heap pressure, frequent old GC, rising search latency | Heavy aggregations, fielddata, oversharding, or insufficient heap | Old pool, GC logs, breakers, fielddata, shard count, and query logs. |
| High CPU, rising queues, rising rejections | Overloaded node, heavy queries/ingest, or hotspot | Hot threads, thread pools, task list, shard placement. |
| Disk near flood stage, indexing errors | Rapid disk growth, bad ILM/retention, or skewed shards | CAT allocation, FS stats, watermarks, shard sizes, and ILM. |
| Prolonged cluster yellow | Unassigned replicas or missing node/zone | CAT shards, allocation explain, node roles, and awareness. |
| Cluster red | Unassigned primary or lost shard copy | Allocation explain, logs, recovery, and snapshot availability. |
| High client latency but low shard slow logs | Network, queues, coordinating node, reduce phase, or client retries | APM, query logs, thread pool queues, and network metrics. |
| High CPU/heap on a single node | Shard/routing hotspot or mismatched node sizing | Compare nodes in the same tier, CAT shards, and hot threads. |
| Slow indexing, high merge throttling | Segment merging or disk I/O bottlenecks | Index Stats merge, disk metrics, bulk size, and refresh interval. |

Correlation does not prove causation. For example, GC and CPU may rise together because a heavy aggregation creates heap pressure; cross-check logs and specific queries to confirm.

## 23. Performance Incident Investigation Workflow

Use this sequence to avoid changing multiple variables simultaneously:

1. **Define scope:** cluster-wide, one data tier, one node, one index, or one request type.
2. **Define timeline:** start time, duration, traffic spikes, or recent deployment/config changes.
3. **Measure client experience:** collect p50/p95/p99, timeouts, retries, and application errors.
4. **Check cluster health:** green/yellow/red, unassigned, initializing, relocating, and pending tasks.
5. **Compare nodes:** CPU, heap pressure, GC, disk, thread pool queues/rejections.
6. **Find load-generating workloads:** query logs, slow logs, hot threads, tasks, and index stats.
7. **Form one hypothesis:** e.g., shard hotspot, GC overhead, disk watermark, or queue saturation.
8. **Make a controlled change:** reduce query fan-out, optimize aggregations, scale capacity, or fix allocation.
9. **Re-measure under matching conditions:** compare latency, throughput, errors, and resource metrics.
10. **Document root cause and fix:** save timestamps, nodes, indices, queries/tasks, before/after metrics, and actions taken.

Do not clear caches, raise breaker limits, raise watermarks, or alter thread pools just to make graphs look better. Every change should address the cause while preserving node safety margins.

## 24. Troubleshooting Scenarios

### Scenario A: High Heap Pressure and Continuous GC

- Check old generation memory pressure per node.
- Inspect GC logs to determine young/old collection frequency and duration.
- Inspect breaker stats, fielddata, and segment counts.
- Locate large aggregations/queries or excessive small shards.
- Reduce load, optimize queries/mappings, reduce oversharding, or add capacity if genuinely needed by the workload.

### Scenario B: High CPU with Normal Heap

- Check CPU and load by node role.
- Call the Hot Threads API multiple times to spot recurring stacks.
- Check thread pool active/queue/rejected and the Tasks API.
- Identify whether search, ingest, merge, scripts, or background tasks consume CPU.
- Rebalance shards, limit concurrency, or scale the tier if necessary.

### Scenario C: Disk Watermark and Write Block

- Inspect disk available and shard allocation per node.
- Check low/high/flood-stage watermarks and max headroom.
- Identify large indices/shards, retention, and ingest rates.
- Add disk/capacity, delete expired data per policy, or move shards cleanly.
- Verify the write block clears automatically after disk drops below the high watermark; do not remove blocks while the filesystem remains full.

### Scenario D: Cluster Yellow or Red

- Check `_cluster/health` and `_cat/shards`.
- Pick an unassigned shard and call Allocation Explain.
- Check disconnected nodes, disk, awareness, allocation filters, and shard limits.
- For primaries with no valid copy, evaluate snapshot restore.
- Monitor recovery until shards reach STARTED and health returns to target.

### Scenario E: Rising Latency with Normal CPU/Heap

- Compare client round-trip with `took`, query logs, and shard slow logs.
- Check thread pool queues and pending tasks.
- Inspect adaptive replica selection and node response times if multiple replicas exist.
- Check coordinating nodes, network, load balancers, client retries, and aggregation reduce phases.
- Use the Profile API for a representative query after isolating the slow request; profiling adds overhead and does not replace end-to-end latency measurement.

## 25. Alerting and Dashboards

Alerts should be based on sustained duration, trends, and business impact.

| Alert | Starting Evaluation Condition | Response |
|---|---|---|
| JVM memory pressure | Sustained above 85% | Investigate old GC, shard count, queries/aggregations, and breakers. |
| GC overhead | Frequent old GC or sharp rise in collection time | Correlate heap pressure and workload. |
| CPU saturation | Sustained CPU above 95% with rising latency/queues | Inspect hot threads, tasks, and node hotspots. |
| Disk low/high/flood | Watermark breached or rapid drop in free disk | Add capacity, enforce retention, and review shard placement. |
| Unassigned primary | Any primary shard unassigned | Critical alert; investigate immediately. |
| Yellow health | Replicas unassigned beyond expected recovery duration | Check nodes, awareness, and allocation. |
| Thread pool rejected | Rising `rejected` delta within window | Reduce load, optimize, or scale. |
| Search/index latency | p95/p99 exceeds SLO across multiple windows | Separate client, coordinating, shard, and query latency. |
| Indexing failures | Rising `index_failed` or bulk item errors | Check mappings, rejections, and ingest pipelines. |

The numbers above are starting points for designing alerts, not mandatory thresholds for every system. Establish baselines across peak hours, workload types, data tiers, and SLOs.

Dashboards should include:

- Cluster health, node count, shard states, and pending tasks.
- Heap pressure, GC count/time, CPU, and load average per node.
- Disk used/available, watermarks, and shard store sizes.
- Thread pool active/queue/rejected.
- Search/indexing throughput, p50/p95/p99, and error rates.
- Query/slow log volume, top indices, and top nodes.
- Recovery, relocation, and unassigned shards.

## 26. Hands-On Monitoring Lab

Run the following requests in Kibana Dev Tools or an API client with appropriate monitoring privileges:

**Step 1 — Capture cluster health**

```http
GET /_cluster/health
GET /_cluster/health?level=indices
```

**Step 2 — Compare nodes**

```http
GET /_cat/nodes?v=true&h=name,node.role,master,cpu,load_1m,heap.percent,disk.used_percent
GET /_nodes/stats/jvm,process,os,fs,thread_pool,breaker
```

**Step 3 — Check shards and disk**

```http
GET /_cat/shards?v=true&h=index,shard,prirep,state,docs,store,node
GET /_cat/allocation?v
```

**Step 4 — Check index stats**

```http
GET /orders-2026/_stats/search,indexing,store,merge?level=shards
```

**Step 5 — Diagnose CPU or allocation**

```http
GET /_nodes/hot_threads?type=cpu&threads=5
POST /_cluster/allocation/explain
{
  "index": "orders-2026",
  "shard": 0,
  "primary": false
}
```

Save responses and timestamps. Wait through an interval with representative workload, then take a second sample. Calculate deltas for GC, rejected, search, and indexing counters; compare with client-side latency.

Never intentionally fill disks, trigger OOM, or stop production nodes to test these scenarios. If you need to simulate watermarks or shard failures, use a lab/staging cluster with test data.

## 27. Common Issues and Remedies

| Symptom | Possible Cause | Remedy |
|---|---|---|
| High `heap.percent` in one sample | Heap is in the pre-GC phase of the sawtooth cycle. | Monitor old generation memory pressure and GC trends. |
| Low heap yet high host RAM | Filesystem cache, off-heap, swap, or other processes. | Check OS/process memory and container limits. |
| Rising GC count with unchanged latency | GCs may be brief and non-blocking. | Track collection time, pauses, and request latency. |
| High CPU on only one node | Shard, routing, or workload hotspot. | Compare shard placement and hot threads. |
| Rising queues with low CPU | Blocked threads, slow I/O, or limited concurrency. | Use hot threads `wait`/`block`, disk, and network metrics. |
| Unbalanced disk usage | Varying shard sizes/write loads or tier placement. | Check allocation and shard sizes; do not force balancing strictly by disk percent. |
| Prolonged cluster yellow | Not enough nodes for replicas or rejected by allocation decider. | Use Allocation Explain; check awareness/filters/disk. |
| Cluster red | Primary shard unassigned. | Locate shard and valid copies; evaluate snapshot restore. |
| Rising 429 rejections | Thread pool queue or breaker limit hit. | Identify pool/breaker, reduce load, and scale. |
| Low slow logs yet high client latency | Slow logs only measure shard-level operations. | Inspect client/APM, queues, network, and coordinating nodes. |
| Query logging missing | Unsupported feature or disabled. | Verify Stack Preview 9.4+, not Serverless, and check thresholds. |
| Sudden drop in stats | Node restart, shard relocation, or counter reset. | Track timestamps, node identities, and compute deltas safely. |

## 28. Practice Exercises

**Exercise 1 — Heap and RAM.** Why can 40% heap coincide with 95% host RAM?

*Answer:* Elasticsearch also uses the filesystem cache, off-heap/native memory, and other processes share the host. Heap does not represent total RAM.

**Exercise 2 — Heap pressure.** Why monitor the old generation pool instead of a single `heap.percent` sample?

*Answer:* Heap usage fluctuates with G1GC cycles; old generation pressure is a rolling indicator that reflects long-term memory pressure better.

**Exercise 3 — GC.** A node spends 12 seconds out of 60 seconds on GC. Roughly what is the GC time ratio?

*Answer:* 20% over that window; correlate with latency and individual GC event durations.

**Exercise 4 — CPU.** Is 98% CPU in a single 500 ms sample enough to scale nodes?

*Answer:* No. Check trends, load, peer nodes, queues, latency, and hot threads.

**Exercise 5 — Thread pool.** Why is increasing `rejected` an important signal?

*Answer:* It indicates tasks are being refused because a thread pool is overloaded or its queue is saturated; the counter must be evaluated as a delta.

**Exercise 6 — Disk watermark.** What happens when a node hits the default flood stage?

*Answer:* Elasticsearch applies the `index.blocks.read_only_allow_delete` write block to indices with shards on that node to prevent disk exhaustion.

**Exercise 7 — Shard health.** How does a `yellow` cluster differ from `red`?

*Answer:* `yellow` has all primary shards active but missing replicas; `red` has at least one unassigned primary and some data may be inaccessible.

**Exercise 8 — Allocation Explain.** Which API explains why a replica is unassigned?

*Answer:* `POST /_cluster/allocation/explain` with index, shard, and `primary: false`.

**Exercise 9 — Latency.** Why do low shard slow logs not prove low client latency?

*Answer:* Slow logs measure shard execution and exclude full network, queue, and client-side overhead.

**Exercise 10 — Counters.** `query_time_in_millis` increases from 5,000 to 8,000 and `query_total` increases from 100 to 160. What is the average shard query time in the window?

*Answer:* 3,000 / 60 = 50 ms per recorded query; this is neither p95 nor end-to-end latency.

**Exercise 11 — Query logging.** Is query logging available on Elasticsearch Serverless per current documentation?

*Answer:* No. The feature is currently documented as Stack Preview 9.4+ and Serverless Unavailable.

**Exercise 12 — Diagnosis.** Client latency rises while heap and CPU are stable and shard slow logs are low. What should you inspect next?

*Answer:* APM/client round-trip, thread pool queues, coordinating nodes, network, retries, and the reduce phase.

## 29. References

- [Elastic — High JVM memory pressure](https://www.elastic.co/docs/troubleshoot/elasticsearch/high-jvm-memory-pressure): memory pressure, old generation, GC logs, and heap remediation.
- [Elastic — JVM settings](https://www.elastic.co/docs/reference/elasticsearch/jvm-settings): heap sizing, JVM options, and GC logging.
- [Elastic — Circuit breaker errors](https://www.elastic.co/docs/troubleshoot/elasticsearch/circuit-breaker-errors): breakers, HTTP 429, and heap protection limits.
- [Elastic — Symptom: High CPU usage](https://www.elastic.co/docs/troubleshoot/elasticsearch/high-cpu-usage): CPU, load, hot threads, oversharding, and thread pools.
- [Elastic — Watermark errors](https://www.elastic.co/docs/troubleshoot/elasticsearch/fix-watermark-errors): low/high/flood-stage and handling write blocks.
- [Elastic — Cluster-level shard allocation and routing settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/cluster-level-shard-allocation-routing-settings): disk allocation, watermarks, rebalancing, and shard allocation.
- [Elastic — Get node statistics API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats): JVM, OS, process, filesystem, thread pool, and breaker metrics.
- [Elastic — Get index statistics API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-stats): search, indexing, store, merge, and shard-level statistics.
- [Elastic — Get cluster health API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-health): green/yellow/red status and shard counts.
- [Elastic — Explain shard allocations API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-allocation-explain): explaining allocation decisions and unassigned shards.
- [Elastic — Get hot threads API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-hot-threads): CPU, wait, block, and memory thread sampling.
- [Elastic — Slow query and index logging](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/slow-logs): query/fetch slow logs and indexing slow logs.
- [Elastic — Query logging](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/query-logs): duration, query context, outcome, and deployment limits.
- [Elastic — Stack monitoring](https://www.elastic.co/docs/deploy-manage/monitor/stack-monitoring): collecting metrics/logs and visualizing in Kibana.
- [Elastic — Monitoring](https://www.elastic.co/docs/deploy-manage/monitor): AutoOps, Stack Monitoring, and deployment-based options.

**Key takeaway:** Monitoring Elasticsearch requires reading heap pressure/GC, CPU/thread pools, disk watermarks, shard health, and latency together. Use Node/Index Stats to spot trends, CAT APIs for quick checks, logs/APM to isolate load-generating requests, and Allocation Explain to pinpoint shard causes. Always compare over time and across nodes sharing the same role; a single instantaneous value is rarely enough to determine root cause.
