# Cluster Stats, Nodes Stats, Index Stats, and Essential Metrics

## 1. Why Observe Elasticsearch with Metrics?

Elasticsearch is a distributed system. A search request may travel through the receiving node, a coordinating node, multiple shards on data nodes, and then back to the coordinating node to merge results. An indexing request is also affected by thread pools, the translog, refresh, merge, disk, and network.

Therefore, when the system is slow or failing, looking at a single number such as CPU or cluster health is not enough. You need to know:

- Does the cluster have enough active shards and nodes?
- Which node is experiencing abnormal CPU, heap, disk, or network usage?
- Which index is generating high indexing/search load?
- Do thread pools have queues or rejected requests?
- Is search latency increasing due to query, fetch, cache, merge, or resource pressure?
- Is disk usage growing due to documents, replicas, segment merges, or the translog?

Elasticsearch provides three important Statistics APIs:

1. **Cluster Stats API** (`_cluster/stats`): a cluster-level overview snapshot.
2. **Nodes Stats API** (`_nodes/stats`): per-node metrics.
3. **Index Stats API** (`_stats`): per-index, per-shard, and per-field/operation group metrics.

Combine them with the Cluster Health API, CAT APIs, logs, slow logs, and APM to find root causes rather than observing a single metric in isolation.

This lesson belongs to the **Observability and Troubleshooting** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module. The module covers indexing, full-text search, and document analysis—from mapping, analyzers, Query DSL, and relevance scoring to aggregations, vector search, shard administration, query optimization, security, and Java/Spring Data Elasticsearch integration.

### Learning Objectives

After this lesson, you will be able to:

1. Call the Cluster Stats, Nodes Stats, and Index Stats APIs.
2. Distinguish between cluster-wide overview metrics, per-node metrics, and per-index metrics.
3. Read shard, document, segment, store, and translog metrics.
4. Monitor CPU, memory, JVM heap, GC, disk, and network.
5. Detect thread pool queues/rejections and circuit breakers.
6. Understand cache hits/misses, indexing/search counters, and merge pressure.
7. Calculate rates from cumulative counters and avoid misinterpreting absolute values.
8. Build dashboards, alerts, and symptom-based diagnostic workflows.

## 2. Three Layers of Observability: Cluster, Node, and Index

| API | Scope | Questions Answered |
|---|---|---|
| `GET /_cluster/stats` | Entire cluster | How many nodes, shards, documents, storage, and mappings does the cluster have? |
| `GET /_nodes/stats` | Per node | Which node is experiencing CPU, heap, GC, disk, thread pool, or indexing/search load? |
| `GET /_stats` | Per index/shard | Which index has high document counts, segments, merges, queries, or indexing activity? |

The three APIs complement each other:

- Cluster Stats provides scale and an overview.
- Nodes Stats helps locate hotspot nodes or imbalanced nodes.
- Index Stats helps attribute workload to a specific index or shard.

For example: cluster-wide CPU increases. Nodes Stats shows one data node with high CPU; Index Stats on that node's shards shows one index with a sharp rise in search query rate. From there, you can investigate that index's queries, shard distribution, and workload instead of blindly scaling the entire cluster.

## 3. Cluster Stats API

The Cluster Stats API returns an aggregated statistical snapshot of nodes and indices in the cluster.

```http
GET /_cluster/stats?human=true&pretty=true
```

Key information groups:

| Group | Common Fields | Meaning |
|---|---|---|
| Nodes | `nodes.count`, `nodes.versions`, `nodes.roles` | Node count, versions, and role distribution |
| JVM | `nodes.jvm` | Aggregated JVM information across nodes |
| Indices | `indices.count` | Index count |
| Documents | `indices.docs.count`, `indices.docs.deleted` | Live and deleted document counts |
| Store | `indices.store.size_in_bytes` | Index store size |
| Shards | `indices.shards.total`, `indices.shards.primaries`, `indices.shards.replication` | Shard count and replica ratio |
| Segments | `indices.segments.count`, `indices.segments.memory_in_bytes` | Segment count and related memory |
| Mappings | `indices.mappings` | Mapping complexity, field count, and metadata |

Field names and structures may vary by Elasticsearch version. Use the actual response from your cluster as the data source for dashboards.

### 3.1. Checking Cluster Scale

Example of reading key fields:

```json
{
  "nodes": {
    "count": {
      "total": 6,
      "data": 3,
      "master": 3
    }
  },
  "indices": {
    "count": 120,
    "docs": {
      "count": 8500000,
      "deleted": 12000
    },
    "store": {
      "size_in_bytes": 125000000000
    },
    "shards": {
      "total": 360,
      "primaries": 180,
      "replication": 1
    }
  }
}
```

This is an illustrative response to explain how to read the fields, not an operational threshold or real cluster data.

### 3.2. Reading Shard Count and Replication

- `indices.shards.primaries`: total primary shards.
- `indices.shards.total`: total primary and replica shards.
- `indices.shards.replication`: replica ratio information as reported in the response.

A high shard count increases metadata, file handles, heap overhead, and coordination work. However, you cannot conclude a cluster is unhealthy from shard count alone; compare shard sizes, number of data nodes, workload, and recovery times.

If the cluster has many small shards, review rollover, shard count, and index lifecycle settings. If shards are too large, recovery and relocation may take a long time. The goal is shard sizing suited to workload and capacity.

### 3.3. Reading Document Count and Store Size

`docs.count` represents live documents according to Lucene statistics; `docs.deleted` reflects documents marked for deletion that may still remain in segments until a merge occurs.

`store.size_in_bytes` is the index store size as aggregated by the API. When comparing with filesystem disk usage, remember there are also the translog, metadata, logs, temporary files, and OS overhead.

Do not add `docs.deleted` to `docs.count` to calculate application document counts. Also do not use store size as the sole proxy for a node's remaining free disk space.

### 3.4. When to Use Cluster Stats?

- Daily cluster scale reporting.
- Tracking node, index, shard, document, and storage counts.
- Detecting abnormal shard or segment growth.
- Comparing a cluster before and after architectural changes.
- Providing an overview for operational dashboards.

Cluster Stats does not replace Cluster Health. To see whether primary/replica shards are active, initializing, relocating, or unassigned, call:

```http
GET /_cluster/health?pretty=true
```

## 4. Nodes Stats API

The Nodes Stats API returns detailed statistics for each node. You can retrieve all metrics or select only the needed groups.

Retrieve all groups:

```http
GET /_nodes/stats?human=true
```

Retrieve commonly used groups only:

```http
GET /_nodes/stats/os,process,jvm,fs,thread_pool,indices,breaker,transport,http
```

Retrieve a specific node:

```http
GET /_nodes/node-01/stats/jvm,process,os,fs,thread_pool
```

Node identifiers can be node IDs or names supported by the API. In automation, prefer node IDs or filtering by node attributes rather than assuming node names never change.

## 5. Node CPU, Load Average, and Memory

Operating system metrics help detect overloaded nodes.

### 5.1. CPU

The `os.cpu` group typically provides CPU percentage and load average. The `process.cpu` group reflects CPU time/percentage used by the Elasticsearch process.

Distinguish between:

- **OS CPU:** CPU utilization of the entire operating system on the node.
- **Process CPU:** CPU used by the Elasticsearch process.
- **Load average:** the number of runnable tasks or tasks waiting for CPU resources over OS time intervals; interpretation depends on the platform.

If OS CPU is high while Elasticsearch process CPU is low, check other processes, kernel activity, I/O wait, or container/host contention. If process CPU is high, check indexing, search, merge, aggregation, scripts, and GC.

### 5.2. Memory and Swap

The `os.mem` and `os.swap` groups help observe operating system memory. Elasticsearch also reports `process.mem` and JVM heap.

Do not conflate:

- Total machine RAM.
- RAM used by the process.
- Used JVM heap.
- Filesystem page cache.

Elasticsearch relies on the filesystem cache to serve Lucene segments. Allocating all RAM to the heap can shrink the page cache and slow down search I/O.

Sustained swap activity can cause high latency. On Elasticsearch nodes, design memory/OS configuration to avoid swapping during normal operation.

### 5.3. APIs and Metrics to Check

```http
GET /_nodes/stats/os,process
```

| Metric | Interpretation |
|---|---|
| `os.cpu.percent` | Operating system CPU |
| `os.cpu.load_average` | Load average |
| `os.mem.used_percent` | OS memory usage percentage |
| `os.swap` | Swap usage |
| `process.cpu.percent` | Elasticsearch process CPU |
| `process.mem.resident_in_bytes` | Process resident memory |
| `process.open_file_descriptors` | Open file descriptors |

Some metrics may be unavailable on certain OSes or constrained in containers. Cross-check with host/container metrics when reported numbers do not reflect reality.

## 6. JVM Heap and Garbage Collection

The JVM heap holds Elasticsearch runtime objects, cluster metadata, query structures, aggregation state, caches, and many other internal structures.

Retrieve JVM stats:

```http
GET /_nodes/stats/jvm
```

Key metrics:

- `jvm.mem.heap_used_in_bytes`
- `jvm.mem.heap_max_in_bytes`
- `jvm.mem.heap_used_percent`
- `jvm.gc.collectors.young.collection_count`
- `jvm.gc.collectors.young.collection_time_in_millis`
- `jvm.gc.collectors.old.collection_count`
- `jvm.gc.collectors.old.collection_time_in_millis`
- `jvm.uptime_in_millis`

### 6.1. Heap Used Percent

Heap usage at a point in time:

\[
\text{Heap Used \%} =
\frac{\text{heap\_used}}{\text{heap\_max}} \times 100
\]

Example with 16 GB max heap and 12 GB used heap:

\[
\frac{12}{16}\times100=75\%
\]

A single sample does not indicate a problem. Observe the time series:

- Does heap climb and then drop after GC?
- After old GC, does heap return to a stable baseline?
- Is old GC occurring frequently?
- Does GC time account for a large share of node uptime?

### 6.2. GC Count and GC Time

`collection_count` and `collection_time_in_millis` are typically cumulative counters since JVM startup. Calculate the rate using the delta between two scrapes:

\[
\text{GC time rate} =
\frac{\Delta\text{collection time (ms)}}{\Delta\text{wall time (s)}}
\]

This can be converted to a percentage of time:

\[
\text{GC time \%} =
\frac{\Delta\text{GC time (ms)}}{\Delta\text{wall time (ms)}}\times100
\]

This is an approximate ratio derived from observed counters; how collectors report time may vary by JVM. Use JVM logs or APM to investigate actual pause durations.

### 6.3. Signs of Abnormal Heap/GC Behavior

- Heap is frequently near its maximum.
- Old GC runs continuously and GC time increases.
- Heap after GC does not drop as much as before.
- Search/indexing latency rises alongside GC.
- Circuit breakers or `OutOfMemoryError` occur.

Do not apply a single fixed heap threshold to every cluster. Alert thresholds should consider heap size, workload, collector, GC pauses, sustained duration, and post-GC behavior.

## 7. Filesystem and Disk

Disk is a critical resource for Elasticsearch because Lucene segments, the translog, snapshots, and merges all generate I/O.

Retrieve filesystem stats:

```http
GET /_nodes/stats/fs
```

Common fields:

- `fs.total.total_in_bytes`
- `fs.total.free_in_bytes`
- `fs.total.available_in_bytes`
- `fs.io_stats.devices[].operations`
- `fs.io_stats.devices[].read_kilobytes`
- `fs.io_stats.devices[].write_kilobytes`

### 7.1. Calculating Available Disk Space

\[
\text{Disk Available \%} =
\frac{\text{available\_in\_bytes}}{\text{total\_in\_bytes}}\times100
\]

Prefer `available_in_bytes` when evaluating space usable by Elasticsearch; `free_in_bytes` and `available_in_bytes` may differ due to filesystem reserved space.

### 7.2. Disk Watermarks

Elasticsearch uses disk allocation watermarks to avoid allocating shards onto nodes that are nearly full. Check:

```http
GET /_cluster/settings?include_defaults=true&filter_path=**.disk.watermark*
GET /_cat/allocation?v
```

If a node exceeds a watermark, shard allocation and relocation behavior may change. Investigate:

- Is disk growing due to index growth or temporary merges?
- Is any node experiencing shard imbalance?
- Is a snapshot repository mistakenly placed on the same volume?
- Are retention/ILM policies running?
- Are log files or core dumps consuming space?

Never delete shard or segment files directly to free disk space. Use index/snapshot management APIs and proper operational procedures.

## 8. Thread Pools, Queues, and Rejected Requests

Elasticsearch uses thread pools to handle tasks such as search, write, get, management, and internal operations. When requests arrive faster than they can be processed, queues may grow; when queues are full, requests are rejected.

Retrieve thread pool stats:

```http
GET /_nodes/stats/thread_pool
```

Common fields in a pool:

- `active`: number of currently active threads.
- `queue`: number of queued tasks.
- `rejected`: total rejected requests.
- `completed`: total completed tasks.
- `largest`: highest number of active threads ever recorded.

Pool names and types depend on version and workload. Common pools include `search`, `write`, `get`, `management`, and `search_coordination` in supported versions.

### 8.1. Distinguishing Queue and Rejection

| Observation | Possible Meaning | Action to Take |
|---|---|---|
| Temporary queue spike | Traffic burst or background tasks | Check timing, concurrency, and workload |
| Sustained high queue | Node cannot keep up with request rate | Find CPU/IO/GC bottleneck and reduce load |
| Increasing rejections | Queue is full or pool is rejecting work | Calculate rejection rate and identify load-generating requests |
| One node rejects more than others | Workload/shard imbalance or weaker node | Compare node stats, shard placement, and routing |

`rejected` is a cumulative counter. A non-zero value does not mean the node is rejecting requests right now. Track deltas over a time window.

### 8.2. Calculating Rejection Rate

\[
\text{Rejection rate} =
\frac{\Delta\text{rejected}}{\Delta t}
\]

Example: `rejected` increases by 120 over 60 seconds:

\[
120/60=2\text{ rejects/second}
\]

Identify which pool is rejecting: search rejections are typically tied to search concurrency/CPU/IO; write rejections may relate to bulk ingestion, indexing pressure, or disk/CPU bottlenecks.

Do not arbitrarily increase queue sizes. Large queues make requests wait longer and increase memory usage without increasing throughput.

## 9. Index Stats API

The Index Stats API provides metrics at the index and shard levels. This is a key API for finding indices that generate heavy load or have abnormal segments, caches, or storage usage.

Retrieve cluster-wide stats:

```http
GET /_stats?level=indices&human=true
```

Retrieve stats for one index:

```http
GET /products/_stats?level=shards&human=true
```

Select only specific metric groups:

```http
GET /products/_stats/docs,store,indexing,search,merges,refresh,flush,segments,translog,query_cache,request_cache,fielddata
```

The `level` parameter controls detail granularity:

| Level | Content |
|---|---|
| `cluster` | Aggregated statistics |
| `indices` | Per-index statistics |
| `shards` | Per-shard details |

### 9.1. Primaries and Total

Index Stats typically returns both `primaries` and `total`:

- `primaries`: metrics from primary shards.
- `total`: metrics summed across primary and replica shards.

When comparing the logical size of primary data, use `primaries.store`. When evaluating the total store Elasticsearch manages across nodes, check `total.store` and cross-check with the filesystem.

Do not add `primaries` and `total` together because `total` already includes primaries. For indexing/search counters, replica shards may also contribute to certain stats; read the proper scope before comparing.

### 9.2. Documents and Store

Common fields:

- `primaries.docs.count`
- `primaries.docs.deleted`
- `primaries.store.size_in_bytes`
- `total.store.size_in_bytes`

Track document count and store size growth over time. If store size grows faster than document count, investigate replica count, mappings, doc values, stored fields, index overhead, and segment merges.

### 9.3. Shard-Level Diagnosis

With `level=shards`, you can identify which shard generates heavy indexing/search activity or has an abnormal size. Combine with:

```http
GET /_cat/shards/products?v
GET /_cat/segments/products?v
GET /_cat/indices/products?v&bytes=gb
```

CAT APIs are human-readable. Statistics APIs are better suited for automation because responses are structured JSON.

## 10. Indexing Metrics

The `indexing` group reports write activity to an index:

- `index_total`: total index operations.
- `index_time_in_millis`: total time spent on index operations.
- `index_current`: number of currently running operations.
- `index_failed`: number of failed index operations.
- `delete_total`: number of delete operations.
- `delete_time_in_millis`: total delete time.
- `throttle_time_in_millis`: time spent throttled, if applicable.

Retrieve indexing stats only:

```http
GET /products/_stats/indexing
```

### 10.1. Calculating Indexing Rate

`index_total` is an increasing counter. Calculate throughput using delta:

\[
\text{Indexing ops/sec} =
\frac{\Delta\text{index\_total}}{\Delta t}
\]

Example: the counter increases by 30,000 over 60 seconds:

\[
30,000/60=500\text{ operations/sec}
\]

This is the operation rate counted at the shard/index scope, not necessarily equal to the number of HTTP requests or application-sent documents. Bulk requests can contain multiple documents; replicas and shard fan-out also affect interpretation.

### 10.2. Average Indexing Time

\[
\text{Average index time} =
\frac{\Delta\text{index\_time\_in\_millis}}
{\Delta\text{index\_total}}
\]

This is the average operation time within the observation window, not the p95/p99 end-to-end API latency. Use application metrics/APM to measure bulk/indexing request latency.

### 10.3. Signs of an Indexing Bottleneck

- `index_current` remains high.
- Indexing throughput drops while incoming rate stays constant.
- `index_failed` increases.
- Write thread pool queue/rejected counts increase.
- `throttle_time_in_millis` increases.
- Disk I/O or merge pressure increases.
- JVM heap/GC increases alongside indexing pressure.

Investigate bulk size, concurrency, refresh interval, shard count, mapping complexity, ingest pipelines, and capacity. Do not increase bulk concurrency indefinitely as it can worsen queue, heap, and disk pressure.

## 11. Search Metrics

The `search` group reports query and fetch activity:

- `query_total`: number of query phase operations.
- `query_time_in_millis`: total query phase time.
- `query_current`: number of currently running query phases.
- `fetch_total`: number of fetch phase operations.
- `fetch_time_in_millis`: total fetch phase time.
- `fetch_current`: number of currently running fetch phases.
- `scroll_total`, `scroll_time_in_millis`: scroll activity if used.

Retrieve search stats:

```http
GET /products/_stats/search
```

### 11.1. Query Phase and Fetch Phase

Search typically has two main parts:

- **Query phase:** shards execute the query, find, and rank candidate documents.
- **Fetch phase:** retrieves document content to return for selected hits.

If query time increases, examine query complexity, shard count, aggregations, scripts, wildcards, field expansion, and CPU/heap. If fetch time increases, check `_source` size, stored fields, doc values, number of hits returned, disk/cache, and network.

### 11.2. Average Query/Fetch Time

\[
\text{Average query time} =
\frac{\Delta\text{query\_time\_in\_millis}}
{\Delta\text{query\_total}}
\]

\[
\text{Average fetch time} =
\frac{\Delta\text{fetch\_time\_in\_millis}}
{\Delta\text{fetch\_total}}
\]

These are averages at the shard operation level. A single search request may fan out to many shards, so `query_total` does not equal client request count. Do not use these averages as substitutes for p95/p99 API latency.

### 11.3. Increasing Search Load

When query rate increases, check:

- Search thread pool active/queue/rejected.
- Query time and fetch time.
- CPU, heap, GC, and filesystem cache.
- Number of shards each request must query.
- Query cache/request cache hit/miss/evictions.
- Aggregation bucket count and cardinality.
- Deep pagination, wildcard, or script queries.

Reduce the number of shards participating in each request, limit aggregations and `_source`, use filter context appropriately, and cache according to workload.

## 12. Merge, Refresh, Flush, and Translog

Background activities affect write throughput, disk I/O, and search visibility.

### 12.1. Merge Stats

The `merges` group typically includes:

- `current`: number of merges currently running.
- `current_docs`: documents currently being merged.
- `current_size_in_bytes`: bytes currently being merged.
- `total`: total completed merges.
- `total_time_in_millis`: total merge time.
- `total_size_in_bytes`: total size of merged segments.
- `total_throttled_time_in_millis`: time merges were throttled.

```http
GET /products/_stats/merges
```

Merging creates new segments and deletes old segments once they are no longer referenced. Merges consume CPU and disk I/O; excessive merging can increase search/indexing latency.

Do not disable merging just to lower CPU. Identify why there are too many segments, small shards, indexing patterns, or disk pressure.

### 12.2. Refresh Stats

Refresh makes new documents searchable. Fields include:

- `refresh.total`
- `refresh.total_time_in_millis`
- `refresh.external_total`
- `refresh.listeners`

```http
GET /products/_stats/refresh
```

An overly short refresh interval can produce many small segments and increase merge overhead. If the workload tolerates higher visibility latency, tune the refresh interval for the use case and measure the impact. For bulk index loads, you can consider temporarily adjusting refresh/replicas under a controlled procedure and then restoring the configuration.

### 12.3. Flush and Translog

Flush creates a Lucene commit and processes the translog per Elasticsearch mechanics. Useful fields:

- `flush.total`
- `flush.total_time_in_millis`
- `translog.operations`
- `translog.size_in_bytes`
- `translog.uncommitted_operations`
- `translog.uncommitted_size_in_bytes`

```http
GET /products/_stats/flush,translog
```

The translog supports durability/recovery for operations not yet committed to Lucene. A persistently large translog may require investigating flush/commit, indexing load, and disk. Never delete translog files manually.

## 13. Segment and Cache Statistics

Index Stats reports segment counts and shard/index-level caches.

### 13.1. Segment Stats

Retrieve segment stats:

```http
GET /products/_stats/segments
```

Useful metrics:

- `segments.count`: number of Lucene segments.
- `segments.memory_in_bytes`: total memory used by segments as reported by stats.
- `segments.terms_memory_in_bytes`: memory for term dictionary/postings structures.
- `segments.stored_fields_memory_in_bytes`: memory related to stored fields.
- `segments.doc_values_memory_in_bytes`: memory related to doc values.
- `segments.index_writer_memory_in_bytes`: index writer memory.
- `segments.version_map_memory_in_bytes`: version map memory.

High segment counts can increase overhead and search work. However, an appropriate segment count depends on shard size, indexing rate, refresh interval, and merge policy. Compare trends and per-shard segment counts rather than setting a fixed number across all indices.

### 13.2. Query Cache

The query cache stores results of certain filter-context queries per Elasticsearch/Lucene caching mechanisms. Common fields:

- `query_cache.hit_count`
- `query_cache.miss_count`
- `query_cache.cache_size`
- `query_cache.cache_count`
- `query_cache.evictions`
- `query_cache.memory_size_in_bytes`

Retrieve stats:

```http
GET /products/_stats/query_cache
```

Increasing cache hits can reduce repeated work, but a high hit rate does not automatically mean fast queries if another phase is the bottleneck. Rapidly rising evictions may reflect cache churn or a workload with poor reuse.

### 13.3. Request Cache

The request cache stores search request results at the shard level, typically useful for repeated aggregation/dashboard requests that do not return hits. Fields:

- `request_cache.hit_count`
- `request_cache.miss_count`
- `request_cache.evictions`
- `request_cache.memory_size_in_bytes`

```http
GET /products/_stats/request_cache
```

The request cache differs from the query cache. Shard data changes invalidate the request cache; dynamic requests such as `now` rarely have reuse opportunities.

### 13.4. Fielddata

Fielddata can consume heap, especially when used on text fields. Monitor:

- `fielddata.memory_size_in_bytes`
- `fielddata.evictions`

```http
GET /products/_stats/fielddata
```

If fielddata grows abnormally, look for aggregations/sorts on text fields. For exact values, typically use a `keyword` subfield with doc values. Do not enable fielddata on text fields merely to avoid fixing queries/mappings without evaluating heap cost.

## 14. Circuit Breakers and Indexing Pressure

Circuit breakers protect nodes from allocating memory beyond safe limits. When a breaker trips, Elasticsearch may reject requests rather than letting the JVM run out of heap.

Retrieve breaker stats:

```http
GET /_nodes/stats/breaker
```

Common fields:

- `estimated_size_in_bytes`: estimated memory currently in use.
- `limit_size_in_bytes`: breaker limit.
- `tripped`: number of times the breaker has tripped.

Important breakers may include parent, fielddata, request, in-flight requests, and accounting depending on version.

### 14.1. Understanding Tripped Breakers

`tripped` is a cumulative counter. An increase between two scrapes indicates a new breaker event. Check logs to identify which breaker and which request triggered the trip.

Do not raise breaker limits as a first resort. Raising limits allows requests to consume more heap and increases the risk of node instability. First reduce aggregation cardinality, request concurrency, payload sizes, and query memory footprints.

### 14.2. Indexing Pressure

Indexing pressure tracks memory used by indexing requests across the coordinating, primary, and replica stages. Retrieve stats if supported by your version:

```http
GET /_nodes/stats/indexing_pressure
```

Monitor current/total memory and rejections at each stage. If rejections increase, check bulk request size, indexing concurrency, network, and primary/replica processing speed.

Indexing pressure differs from the write thread pool queue: a request can be rejected due to memory pressure even if the queue does not look full.

## 15. Network and Transport

Nodes Stats can provide HTTP and transport information:

```http
GET /_nodes/stats/http,transport
```

Some metrics:

- `http.current_open`: currently open HTTP connections.
- `http.total_opened`: total connections opened since node startup.
- `transport.rx_count`, `transport.rx_size_in_bytes`: count and size of received messages.
- `transport.tx_count`, `transport.tx_size_in_bytes`: count and size of sent messages.

Transport counters can help detect increased network traffic or heavier inter-node shard communication. Combine with host network metrics, packet loss, retransmissions, and latency from the infrastructure platform.

If new HTTP connections open continuously, check connection pooling and client behavior. If transport traffic surges, examine shard relocation, cross-node search fan-out, replication, and cluster topology.

## 16. Counters, Gauges, and Reading Time Series

A common mistake is looking at an absolute counter value and concluding the system has a problem.

| Metric Type | Examples | How to Read |
|---|---|---|
| Counter | `index_total`, `query_total`, `rejected`, `gc.collection_count` | Increases over time; use delta/rate |
| Gauge | `heap_used_percent`, `queue`, `active`, `available_in_bytes` | Value at scrape time; check trend/min/max |
| Cumulative time | `query_time_in_millis`, `merge_time` | Use delta to compute average/rate |
| High-water mark | `largest` in thread pool | Peak value recorded since reset |

### 16.1. Delta/Rate Formula

For a counter `C` sampled at two points in time:

\[
\text{Rate}=\frac{C_{t_2}-C_{t_1}}{t_2-t_1}
\]

Example: `query_total` goes from 10,000 to 16,000 in 60 seconds:

\[
\frac{16,000-10,000}{60}=100\text{ query operations/sec}
\]

### 16.2. Counter Resets

Counters can reset when:

- A node restarts.
- The JVM restarts.
- A shard/index is deleted and recreated.
- Shard relocation or a change in stats scope occurs.
- Certain lifecycle events reinitialize stats objects.

If the new counter is smaller than the old counter, do not calculate a negative rate. Treat it as a reset or identity change and start a new measurement interval.

In a monitoring system, attach stable labels for cluster/node/index and handle counter resets properly. Avoid using short-lived node IDs or index names as unbounded labels, as this can cause high cardinality in the metrics backend.

### 16.3. Average Is Not Percentile

`time_in_millis / operation_count` is an average. A few very slow requests can be hidden by many fast requests. To measure p95/p99:

- Use application-side APM/tracing.
- Collect latency histograms from the client or proxy.
- Use slow logs to find requests exceeding thresholds.
- Use the Profile API when you need a breakdown of query execution.

Do not infer p95/p99 solely from aggregated Index Stats counters.

## 17. Cluster Health and Shard Availability

Statistics APIs show load and resources; the Cluster Health API shows shard allocation status.

```http
GET /_cluster/health?pretty=true
```

Key fields:

- `status`: `green`, `yellow`, or `red`.
- `number_of_nodes`: number of nodes in the cluster.
- `number_of_data_nodes`: number of data nodes.
- `active_primary_shards`: number of active primary shards.
- `active_shards`: total active shards.
- `relocating_shards`: shards currently relocating.
- `initializing_shards`: shards currently initializing.
- `unassigned_shards`: unassigned shards.
- `pending_tasks`: number of pending cluster-state tasks.
- `task_max_waiting_in_queue_millis`: longest waiting time of a task in the queue.

### 17.1. Green, Yellow, and Red

| Status | Meaning | Investigation Direction |
|---|---|---|
| `green` | Both primary and replica shards are allocated | Still monitor latency, capacity, and resources |
| `yellow` | Primary shards active, some replicas unassigned | Check node count, allocation rules, disk, and shard placement |
| `red` | Some primary shards are not active | Identify indices/shards missing primaries, allocation failures, and recovery options |

`green` does not guarantee healthy performance. A cluster can be green while heap is nearly full, search rejections are rising, or disk is running low.

### 17.2. Finding Unassigned Shards

```http
GET /_cat/shards?v&h=index,shard,prirep,state,unassigned.reason,node
GET /_cluster/allocation/explain
```

The Allocation Explain API explains why a shard is or is not allocated. Combine with Nodes Stats to see which node lacks disk, role, or capacity.

### 17.3. Pending Tasks

```http
GET /_cluster/pending_tasks
```

Prolonged pending tasks may indicate an overloaded master node or slow cluster-state updates. Check master CPU/heap, cluster metadata, node joins/leaves, and bulk index creation/deletion operations.

## 18. From API Metrics to Dashboards

In production, you should not manually call every Statistics API whenever an incident occurs. Collect them periodically and store time series for baseline comparison.

Common options:

- **Kibana Stack Monitoring:** observe cluster, node, index, shard, JVM, and thread pool views in the Elastic Stack UI.
- **Elastic Agent or Metricbeat:** collect Elasticsearch and host metrics via appropriate integrations/modules.
- **Prometheus-compatible monitoring:** use an organization-supported exporter or metrics pipeline; verify compatibility with the Elasticsearch version and security model.
- **APM/tracing:** track request latency from applications, separating client, network, and Elasticsearch time.

Do not make monitoring depend solely on the cluster being monitored. If the primary cluster goes down, the monitoring system must still be able to send alerts.

### 18.1. Cluster-Level Dashboard

Should display:

| Group | Metrics |
|---|---|
| Availability | Cluster health, node count, active/unassigned shards |
| Capacity | Index count, primary shard count, document count, store size |
| Resource | CPU, heap, GC time, disk available |
| Workload | Indexing ops/sec, search query/fetch ops/sec |
| Saturation | Thread pool queue/rejected, breaker tripped, indexing pressure |
| Storage engine | Segment count, merge time, translog size |

### 18.2. Node-Level Dashboard

Compare nodes on the same chart:

- OS and process CPU.
- Heap used/max and GC time.
- Disk available and I/O throughput.
- Thread pool active/queue/rejected.
- Indexing/search operations.
- Transport bytes and connection count.

Outlier nodes are often more important than the cluster-wide average. A single hotspot node can slow down requests even when total cluster CPU remains low.

### 18.3. Index-Level Dashboard

Track top indices by:

- Primary store size and document count.
- Indexing rate and failed operations.
- Query/fetch rate and average time.
- Segment count and merge time.
- Refresh/flush rate.
- Query/request cache hits, misses, and evictions.
- Fielddata memory.

Dashboards should support drill-down from cluster to node, index, and then shard. Ensure filtering by cluster/environment and time range.

## 19. Essential Alerts and Setting Thresholds

Alerts must reflect actionable symptoms. Combine thresholds, sustained duration, rates, and baselines; avoid alerting on a single scrape.

| Alert | Suggested Condition | Initial Action |
|---|---|---|
| Cluster red | Any primary shard unassigned | Check health, cat shards, and allocation explain |
| Prolonged cluster yellow | Replica unassigned longer than expected | Check node capacity, tier, awareness, and disk |
| Node missing | Node count drops or node disconnects | Check node logs, network, process, and host |
| Disk low | Available disk approaching watermark | Identify index growth, allocation, and retention |
| Heap pressure | Sustained high heap or failure to recover after GC | Check GC, breakers, fielddata, and aggregations |
| GC overhead | Sustained rise in GC time rate/pauses | Check heap allocation and workload |
| Thread pool rejection | Rejection delta increases in window | Identify rejecting pool and node |
| Breaker trip | `tripped` delta increases | Read breaker logs and reduce request memory |
| Indexing pressure | Rising rejections/memory pressure | Adjust bulk size/concurrency and check primary/replica |
| Search latency | p95/p99 exceeds SLO | Separate query/fetch, inspect slow logs/APM/Profile |
| Snapshot/backup | No successful scheduled snapshot | Check repository, SLM, and shard failures |

Heap, disk, GC, and queue thresholds must be set based on capacity, SLOs, and workload. For instance, Elasticsearch disk watermarks are an internal allocation mechanism; organizational alerts should trigger earlier to leave time for action. Do not copy a threshold from another cluster without measuring your baseline.

### 19.1. Alert on Rates Instead of Absolute Counters

Do not alert just because `rejected > 0` or `gc.collection_count > 1000`. These counters accumulate since process start. Alert when the delta/rate rises abnormally or when a related gauge remains in a bad state.

### 19.2. Sustained-Duration Alerts

Use a `for`/pending duration in your alerting system to distinguish brief bursts from sustained incidents. For example:

- Queue growth for a few seconds may be a normal burst.
- Sustained queue growth alongside rising rejections over several minutes is a much stronger signal.
- High heap after a large batch that drops after GC differs from persistently high heap that fails to recover.

## 20. Symptom-Based Diagnostic Workflows

### 20.1. Slow Search

1. Confirm p95/p99 latency in client/APM.
2. Check `query_time_in_millis` and `fetch_time_in_millis` in Index Stats.
3. Compare node CPU, heap, GC, and search thread pools.
4. Identify hot indices/shards using Index Stats and CAT APIs.
5. Check slow logs; use the Profile API for a representative query.
6. Examine shards per request, aggregations, wildcards, scripts, pagination, and `_source`.
7. Change one variable and re-benchmark.

### 20.2. Slow Indexing or Rejected Bulk Requests

1. Check indexing rate and `index_current`.
2. Check write thread pool queue/rejected per node.
3. Check indexing pressure, CPU, heap, and GC.
4. Inspect merge/refresh/flush and disk I/O.
5. Check shard count, replica count, ingest pipelines, and mappings.
6. Adjust bulk size/concurrency incrementally; observe throughput and rejections.

### 20.3. Rapid Disk Growth

1. Check available filesystem space per node.
2. Inspect `_cat/allocation` and `_cat/indices`.
3. Compare `primaries.store` with `total.store`.
4. Check document count, deleted docs, segment count, and translog size.
5. Identify fast-growing indices, replicas, retention, and snapshot repositories.
6. Check merges and disk watermarks; use lifecycle/APIs to manage data.

### 20.4. High Heap or Breaker Trips

1. Check heap used/max per node and post-GC trends.
2. Read old GC count/time deltas and JVM logs.
3. Check breaker `estimated_size`, `limit_size`, and `tripped`.
4. Inspect fielddata memory, request/aggregation patterns, and query concurrency.
5. Check mapping explosion, shard count, and cluster metadata.
6. Reduce workload pressure before considering heap or breaker setting changes.

### 20.5. Cluster Yellow/Red

1. Call the Cluster Health API.
2. List unassigned shards using CAT Shards.
3. Call Allocation Explain for a representative shard.
4. Check node roles, disk watermarks, awareness, and allocation filters.
5. Check recovery, node logs, and cluster pending tasks.
6. Restore capacity or adjust allocation per architecture; confirm shards become active again.

## 21. Collection Frequency and Statistics API Limits

Statistics APIs are helpful, but responses can be large on clusters with many nodes/indices/shards. Calling them too frequently or fetching every metric can add load and generate excessive monitoring data.

Recommendations:

- Choose only necessary metric selectors instead of fetching all stats on every scrape.
- Use `_cluster/stats` for overviews at a lower frequency than node/index metrics if workload requires.
- Use `_nodes/stats` and `_stats` selectively for dashboards and alerts.
- Use `level=shards` only when drilling down, as responses can be very large.
- Use `filter_path` to shrink payloads when only a few fields are needed.
- Do not run the Profile API continuously as a metrics collector.
- Store timestamps, cluster identity, node identity, and index identity to handle resets/relocations.

Example fetching partial fields:

```http
GET /_nodes/stats/jvm,thread_pool,fs?filter_path=nodes.*.name,nodes.*.jvm.mem,nodes.*.thread_pool.search,nodes.*.fs.total
```

Example fetching partial Index Stats:

```http
GET /_stats/indexing,search,store?level=indices&filter_path=indices.*.primaries.indexing,indices.*.primaries.search,indices.*.primaries.store
```

Adjust scrape intervals based on cluster scale and incident detection goals. Measure the overhead of the monitoring pipeline itself so the collector does not add heavy load to an already busy cluster.

## 22. Operational Checklist

**Cluster**

- Is cluster health green/yellow/red?
- Has node count changed unexpectedly?
- Are active primary/replica and unassigned shards healthy?
- Are pending tasks rising or waiting too long?
- Is index/shard/document/store/segment growth aligned with baseline?

**Node**

- Are OS and process CPU abnormal?
- Does heap recover after GC?
- Is the old GC time rate rising?
- Is available disk approaching watermarks?
- Are thread pool queues/rejections rising?
- Are breakers/indexing pressure tripping/rejecting?
- Are there network/transport outliers?

**Index**

- Have indexing/search throughput and times changed abnormally?
- Are merge/refresh/flush/translog rising?
- Are segment counts and memory reasonable?
- Have query/request cache hits, misses, or evictions changed?
- Is fielddata consuming large amounts of heap?
- Are primary and total stats properly distinguished?

**Monitoring**

- Are counters properly converted into deltas/rates?
- Are resets handled during node restarts/shard relocations?
- Is there a drill-down dashboard for cluster → node → index → shard?
- Do alerts include sustained durations and actionable runbook guidance?
- Are APM/slow logs in place to measure latency percentiles?
- Does monitoring still function if the Elasticsearch cluster goes down?

## 23. Hands-On Exercises and Self-Check Questions

### Exercise 1 — Reading Cluster Stats

Call `GET /_cluster/stats` and record node count, index count, docs count, store size, primary/total shards, and segment count. Calculate the replica ratio and explain the limitations of aggregated numbers.

### Exercise 2 — Comparing Nodes Stats

Call `GET /_nodes/stats/os,process,jvm,fs,thread_pool`. Compare two data nodes on CPU, heap, GC, disk available, and search/write queues. Identify an outlier node and propose an investigation path.

### Exercise 3 — Analyzing Index Stats

Create an index with data and run indexing and search workloads. Call `GET /<index>/_stats?level=shards` and observe indexing/search/merge/refresh/segments/caches. Compare `primaries` and `total`.

### Exercise 4 — Calculating Rates

Collect `index_total`, `query_total`, `rejected`, and `gc.collection_time_in_millis` at two timestamps 60 seconds apart. Calculate rates and explain why absolute counters should not be used directly.

### Exercise 5 — Building a Dashboard

Design a dashboard featuring a cluster overview, node resources, index workloads, and alerts for unassigned primaries, disk, heap, rejections, and search latency. Specify metric sources and units.

### Exercise 6 — Incident Drill

Simulate slow searches using a lab workload. Use stats APIs to identify the loaded node/index, use slow logs or the Profile API to find the slow query, then change one factor and re-benchmark.

### Questions

1. How do Cluster Stats, Nodes Stats, and Index Stats differ in scope?
2. Why does `green` Cluster Health not guarantee good performance?
3. How do `primaries` and `total` differ in Index Stats?
4. Why does `query_total` not equal the number of client requests?
5. When should you use delta/rate instead of an absolute counter?
6. Which GC metrics should be read alongside heap used percent?
7. What do `queue` and `rejected` in a thread pool indicate?
8. Why should you not immediately increase queue size when rejections occur?
9. How do merge and refresh affect indexing and search?
10. How does the query cache differ from the request cache?
11. What do circuit breakers protect the cluster from?
12. Why does average query time not represent p95/p99?
13. When is `level=shards` needed?
14. Why should you avoid scraping all stats at a very high frequency?

## 24. Official References

- [Cluster stats API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-stats): cluster overview statistics.
- [Nodes stats API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats): per-node statistics.
- [Index stats API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-stats): per-index and per-shard statistics.
- [Cluster health API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-health): shard and node status.
- [CAT APIs](https://www.elastic.co/docs/api/doc/elasticsearch/group/endpoint-cat): human-readable status tables for operators.
- [Thread pools](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/thread-pool-settings): thread pools and queues.
- [Circuit breaker settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/circuit-breaker-settings): memory protection mechanisms.
- [Indexing pressure](https://www.elastic.co/docs/reference/elasticsearch/indexing-pressure): monitoring indexing pressure.
- [Monitoring Elasticsearch](https://www.elastic.co/docs/monitoring): collecting and visualizing metrics.
- [JVM settings and performance](https://www.elastic.co/docs/reference/elasticsearch/jvm-settings): JVM and heap configuration.

**Key takeaway:** Cluster Stats gives the big picture, Nodes Stats helps locate hotspot nodes, and Index Stats identifies workload-generating indices and shards. Simultaneously monitor shard availability, CPU, heap/GC, disk, thread pools, indexing/search, merges, caches, and breakers. Counters must be converted into deltas/rates; gauges must be read as time series. Combine metrics with logs, APM, and the Profile API to pinpoint root causes, then verify effectiveness through benchmarks.
