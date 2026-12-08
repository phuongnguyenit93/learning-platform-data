# Indexing Buffer, Merge Pressure, and Storage Device Speed

Elasticsearch write speed depends on CPU, heap, shard count, request patterns, and the read/write capabilities of the underlying storage device. When documents are indexed, Elasticsearch must hold data temporarily in memory, build Lucene segments, write to the translog, and merge smaller segments into larger ones. If ingestion outpaces the disk's write and merge capacity for an extended period, the merge backlog grows, indexing gets throttled, and write latency can spike sharply.

Three factors must be understood together: the **indexing buffer**, **merge pressure**, and **storage performance**. Increasing the buffer can reduce the number of small segment flushes, but it will not fix a slow disk. Adding IOPS will not by itself fix a workload that creates too many segments or too many shards. Effective optimization starts by measuring the actual bottleneck layer, then tuning batching, refresh, replicas, heap, and storage to match data characteristics.

## 1. Write Flow from Document to Lucene Segment

When an index/update/delete request reaches Elasticsearch, the operation is routed to the primary shard. The primary processes the operation, writes it to the translog, and coordinates with replicas per configuration. For index operations, document content is analyzed according to the mapping and analyzers, then managed by Lucene in the shard's indexing buffer. On refresh or when the buffer needs to flush, Lucene creates a new segment. Segments are immutable data structures serving search; smaller segments are subsequently merged into larger ones.

```mermaid
flowchart TD
    A[Bulk or Index request] --> B[Primary shard]
    B --> C[Translog and document processing]
    C --> D[Indexing buffer in Lucene]
    D --> E[Refresh / flush buffer]
    E --> F[New searchable segment]
    F --> G[Background merge]
    G --> H[Larger segments, fewer segments]
    B --> R[Replica shard receives operation]
    R --> RT[Replica translog and indexing buffer]
    RT --> RS[Replica segments and merges]
```

Mechanisms in this flow serve different roles:

| Component | Role | Impact When Overloaded |
|---|---|---|
| Indexing buffer | Holds data being indexed in memory before creating segments | A small buffer or one split across too many shards can create many small segments |
| Translog | Records operations for durability and recovery | High storage latency can increase write and sync times |
| Refresh | Opens a new searcher so new documents become searchable | Refreshing too frequently increases segment count and merge work |
| Merge | Combines smaller segments into larger ones | Merge backlog consumes CPU and disk I/O, potentially slowing indexing/search |
| Filesystem cache | Caches segment data for fast reads | Insufficient RAM for cache can increase disk reads and query latency |

Refresh is not the same as flush. Refresh makes new data searchable by creating/opening new segments and a new searcher; flush performs a Lucene commit and manages the translog lifecycle. Nor is the translog the indexing buffer: it stores operations for recovery, whereas the indexing buffer is Lucene's working memory for building segments.

## 2. How Does the Indexing Buffer Work?

The indexing buffer is the memory area used during Lucene index construction. Elasticsearch manages the buffer at the node level and shares it across shards actively indexing on that node. Under common default configuration, `indices.memory.index_buffer_size` is 10% of heap. This value is the total indexing buffer budget for the node, not 10% of heap per shard.

For example, on a node with a 16 GB heap, 10% corresponds to roughly 1.6 GB for the indexing buffer. If the node hosts many shards receiving writes simultaneously, those shards share this budget. As the number of actively indexing shards rises, each shard may get a smaller slice of the buffer and create segments more frequently.

You can inspect nodes and allocated shard counts:

```http
GET _cat/nodes?v&h=name,heap.percent,ram.percent,cpu,disk.used_percent
GET _cat/shards?v&h=index,shard,prirep,state,node
```

Check node configuration in `elasticsearch.yml`:

```yaml
indices.memory.index_buffer_size: 10%
```

This setting can be increased or decreased as needed, but increasing the buffer should not be treated as a default first optimization step. Heap must also serve metadata, query coordination, aggregations, indexing structures, and other JVM work. Allocating too much heap to the buffer can increase garbage collection and make search or cluster coordination unstable.

### Signs of an unsuitable buffer

- Ingest creates very many small segments despite reasonable bulk size and refresh interval.
- A node hosts many concurrently writing shards, fragmenting the indexing buffer.
- Indexing throughput is low while CPU and storage remain underutilized, and segment counts climb rapidly.
- Substantial heap headroom remains and statistics indicate the indexing buffer is the actual constraint.

You cannot conclude the buffer is insufficient solely from heap usage or segment count. Segment count also depends on refresh interval, bulk pattern, shard count, merge policy, and ingest rate. Read merge, refresh, indexing, and filesystem metrics before making adjustments.

## 3. Segments and Merge Pressure

Every refresh can create additional segments for new documents. When refreshes happen frequently and ingest is continuous, an index can accumulate many small segments. Elasticsearch runs background merges to combine segments according to Lucene's merge policy.

Merging reads input segments, writes a new output segment, and then frees old segments once no searcher is using them. This process consumes disk I/O, CPU, and temporary disk space. When ingest produces segments faster than merging can process them, a merge backlog grows. This is a form of merge pressure.

Merge pressure can show up as:

- `current` or `current_size_in_bytes` in merge stats staying persistently high.
- `total_throttled_time_in_millis` rising rapidly, indicating indexing is experiencing merge throttling.
- Disk utilization, I/O wait, or latency rising while indexing throughput drops.
- Sustainably high segment counts, forcing search to spend extra work opening and processing many segments.
- Nodes experiencing write rejections or rising request latency due to resource contention.

Merge throttling is a protective mechanism so merges do not monopolize all I/O and destabilize the system. Elasticsearch automatically adjusts merge speed according to load; do not disable or raise merge limits arbitrarily. If merges are throttling indexing, identify root causes such as overly frequent refreshes, too many shards, ingest exceeding storage capacity, or hardware lacking sufficient IOPS/throughput.

### Viewing merge and segment stats

```http
GET _nodes/stats/indices/merges
GET _nodes/stats/fs
GET _nodes/stats/thread_pool
GET orders-logs-*/_stats/merges,segments,refresh,indexing,flush,translog,store
GET _cat/segments/orders-logs-000001?v
```

Notable fields in merge stats:

| Field | Meaning |
|---|---|
| `current` | Number of merges currently running |
| `current_docs` | Number of documents involved in current merges |
| `current_size_in_bytes` | Total size of segments currently being merged |
| `total` | Total merges executed since node/index start or stats initialization |
| `total_time_in_millis` | Total time spent merging |
| `total_throttled_time_in_millis` | Time indexing was throttled due to merges |
| `total_auto_throttle_in_bytes` | Total bytes recorded in the merge scheduler's auto-throttle statistics |

These counters are cumulative values. When evaluating, take two samples at different times and compare the delta over an interval; a large total alone does not prove an ongoing issue.

## 4. How Does Storage Speed Affect Indexing?

Elasticsearch uses storage for multiple concurrent activities:

- Writing new segments on refresh or buffer flush.
- Reading and writing segments during merges.
- Writing translogs and syncing data according to durability settings.
- Shard recovery, relocation, and snapshots.
- Reading segments during search, especially when data is not in the filesystem cache.

Therefore, you must evaluate **throughput**, **IOPS**, and **latency** together. Throughput is the amount of data read/written per second; IOPS is the number of I/O operations per second; latency is the time to complete a single operation. A volume with high throughput but high latency can still slow write requests. A drive with strong small-block IOPS but insufficient throughput when merging large segments can also become a bottleneck.

Local SSD/NVMe or cloud volumes with appropriately provisioned IOPS/throughput are generally better suited to heavy indexing workloads than slower disks. However, actual outcomes also depend on controllers, filesystems, instance/volume limits, queue depth, and RAID/cloud storage configuration. Benchmark with a representative workload rather than relying solely on advertised specifications.

### Disk headroom and watermarks

Merging writes new segments before old segments are completely freed. Recovery and relocation also consume temporary space. Consequently, disks need enough room not just for final data size, but also headroom for merges, recovery, and growth.

Checking disk usage:

```http
GET _cat/allocation?v
GET _nodes/stats/fs?filter_path=nodes.*.name,nodes.*.fs.data
GET _cluster/settings?include_defaults=true&flat_settings=true
```

As a node approaches disk watermarks, Elasticsearch may restrict or refuse allocation to prevent running out of disk. If volumes stay chronically near full, merges and recovery may struggle to complete. Do not simply raise watermarks to mask low disk space; clean up expired data, expand volumes, redistribute shards, or adjust retention.

## 5. Measuring Storage from the Operating System

Node stats give Elasticsearch's perspective, while OS tools help pinpoint device latency and busyness. On Linux, `iostat` can be used to monitor:

```bash
iostat -xz 1
```

Useful columns include:

- `r/s`, `w/s`: read/write operations per second.
- `rkB/s`, `wkB/s`: read/write throughput.
- `r_await`, `w_await`: average wait time for read/write operations.
- `aqu-sz`: average I/O queue length.
- `%util`: percentage of time the device is busy; must be interpreted based on device type and storage architecture, not treated as a universal 100% ceiling for all SSD/NVMe devices.

When inspecting cloud volumes, also check provider metrics such as burst balance, provisioned IOPS, throughput caps, queue length, and throttling. If a volume is governed by burst credits, speed can drop sharply after a burst of fast ingest.

Correlate timestamps across `iostat`, Elasticsearch merge stats, indexing stats, and application latency. If `w_await` and merge throttling climb together, the storage write path is a primary suspect. If disk latency looks normal while pipeline CPU or JVM metrics rise, inspect processors, bulk concurrency, and GC before upgrading volumes.

## 6. Tuning the Indexing Buffer with Evidence

Before modifying `indices.memory.index_buffer_size`, check:

1. Does heap have enough headroom after serving queries, metadata, and GC?
2. Are there too many active shards on the same node?
3. Is the refresh interval shorter than search freshness requires?
4. Do merge stats show a backlog or throttling?
5. Does storage provide adequate throughput and low latency?

If the node has spare heap, shard count is reasonable, and storage is fast enough, yet segments are still created too small due to buffer pressure, you can test increasing the buffer incrementally in a test environment. Monitor heap pressure, GC, merge rate, segment count, and indexing throughput after each change. If heap/GC worsens or throughput fails to improve, revert to the previous value.

Do not increase the buffer merely to lower segment count over a short interval. Merging still has to process the total data volume; a larger buffer only shifts the timing and size of segment batches created. If storage cannot keep up with merges, a backlog will still form.

## 7. Reducing Merge Pressure from the Workload Side

Changing how producers write often delivers clearer gains than deeply tuning the merge scheduler.

### Use the Bulk API with reasonable batches

Sending one document per request creates HTTP overhead and increases per-request processing work. The Bulk API groups multiple operations into a single request:

```http
POST orders-logs-000001/_bulk
{ "index": { "_id": "evt-1001" } }
{ "@timestamp": "2026-11-29T10:00:00Z", "level": "INFO", "message": "Order accepted" }
{ "index": { "_id": "evt-1002" } }
{ "@timestamp": "2026-11-29T10:00:01Z", "level": "WARN", "message": "Payment retry" }
```

Size batches by byte count and processing time, not just document count. Documents with large payloads or many fields can cause requests to balloon. Start with moderate batches and step up until throughput stops scaling proportionally or latency/rejections begin deteriorating. Keep concurrency bounded and apply backoff on `429`.

Bulk API responses must be inspected per item. Never blindly retry an entire batch if part of it succeeded, as that can create duplicates or unintended overwrites.

### Tune the refresh interval

Overly frequent refreshes create many small segments and increase merge work. If the business can tolerate slightly delayed search visibility, increase `index.refresh_interval`:

```http
PUT orders-logs-000001/_settings
{
  "index.refresh_interval": "5s"
}
```

For large bulk loads into a new or regenerable index, you can temporarily disable automatic refresh:

```http
PUT orders-logs-000001/_settings
{
  "index.refresh_interval": "-1"
}
```

After loading finishes, restore the interval and trigger a single refresh:

```http
PUT orders-logs-000001/_settings
{
  "index.refresh_interval": "5s"
}

POST orders-logs-000001/_refresh
```

While refresh is disabled, new documents do not appear in search until refreshed. Apply this only when the application tolerates that delay and you have a procedure to restore the setting even if the load job fails.

### Consider replicas during bulk loads

Replicas must also process operations, build segments, and participate in merges. For a new index regenerable from a durable source, some bulk load workflows temporarily set replicas to 0 and re-enable them after loading:

```http
PUT orders-logs-000001/_settings
{
  "number_of_replicas": 0
}

# Run bulk load and verify data

PUT orders-logs-000001/_settings
{
  "number_of_replicas": 1
}
```

While replicas are 0, the index has no redundant shard copies. Use this only for controlled load phases with a source capable of rebuilding the index and a plan to restore replicas immediately afterward. Never apply this carelessly to production indexes serving continuous writes.

## 8. Shard Count and Merge Workload

Each shard has its own Lucene `IndexWriter`, segments, and merge operations. Too many small shards increase metadata, threads, file handles, and concurrent merge processes. When many shards write simultaneously on one node, they also share indexing buffer, heap, CPU, and storage bandwidth.

Choose the primary shard count based on expected data volume, ingest rate, shard size, distribution across nodes, and query requirements. Avoid creating one index per tenant or event type with thousands of tiny shards unless there is an explicit isolation requirement.

Checking shards and segments:

```http
GET _cat/indices?v&h=health,index,pri,rep,docs.count,store.size,pri.store.size
GET _cat/shards?v&h=index,shard,prirep,state,node,store
GET _cat/segments?v
```

If a node holds too many active shards and `merges.current` is high, consider proper rollover thresholds, reducing newly created shard counts, tuning shard allocation, or adding data nodes. Do not shrink an index actively receiving continuous writes just to reduce merge pressure; shrink is better suited for stabilized indexes no longer taking writes.

## 9. Force Merge: Only Use at the Right Time

Force merge instructs Elasticsearch to merge segments to a specific target, typically used for indexes that have rolled over and are no longer written to. For example, optimizing a historical index down to one segment per shard:

```http
POST orders-logs-000001/_forcemerge?max_num_segments=1
```

Force merge can consume heavy CPU, I/O, and temporary disk space. If run on an index receiving writes, new segments created afterward may trigger further merges; the cost can be large without lasting benefit. For time-series indexes, wait for rollover and confirm the old backing index is no longer the write index before force merging.

Force merge is not a cure for cluster-wide merge backlogs. When merge pressure is already high, launching a force merge can make matters worse. Evaluate disk headroom, workload, and maintenance windows before running it.

## 10. Workflow for Diagnosing Slow Indexing

When indexing throughput drops or write latency climbs, investigate in order:

1. **Confirm scope:** identify affected nodes/indexes/shards, start time, and whether only one workload or the whole cluster is impacted.
2. **Measure ingest:** check bulk request size, concurrency, processor time, item errors, `429` responses, and retries.
3. **Measure indexing and refresh:** inspect indexing, refresh, flush, and translog stats for operation counts, refresh duration, and write activity.
4. **Measure merges:** compare `current`, `current_size_in_bytes`, `total_throttled_time_in_millis`, and segment counts over time.
5. **Measure storage:** check filesystem usage, IOPS, throughput, latency, queue depth, and volume throttling.
6. **Measure heap/CPU:** inspect heap pressure, GC, CPU saturation, and active shard count per node.
7. **Change one factor at a time:** adjust batch/concurrency, refresh interval, shard count, or storage; re-measure the same workload after each change.

Commonly used APIs:

```http
GET _nodes/stats/indices
GET _nodes/stats/fs,jvm,thread_pool
GET orders-logs-000001/_stats/indexing,merges,segments,refresh,flush,translog,store
GET _cat/nodes?v&h=name,cpu,heap.percent,ram.percent,disk.used_percent
GET _cat/allocation?v
```

When collecting metrics, compare deltas over equal time windows and equivalent data volumes. For instance, if `total_throttled_time_in_millis` jumps alongside `w_await` while throughput drops, storage/merging is the primary lead. If merge stats are stable while CPU and ingest processor time spike, optimizing the pipeline or scaling ingest may be more appropriate.

## 11. Common Mistakes

| Mistake | Consequence | Proper Approach |
|---|---|---|
| Increasing the indexing buffer immediately when indexing slows | Can increase heap pressure and GC without fixing a storage bottleneck | Read merge, refresh, heap, and disk stats first |
| Refreshing after every document | Generates many small segments, increasing merge work | Use bulk requests and a refresh interval aligned with NRT requirements |
| Running force merge on a write index | Wastes I/O as new segments keep arriving and re-merging | Force merge only read-only indexes after rollover |
| Increasing bulk size without limit | Increases memory, latency, and risk of timeouts/rejections | Benchmark batch size by bytes, concurrency, and backpressure |
| Disabling replicas in production to speed up writes | Reduces fault tolerance and data safety if a node fails | Consider only in controlled bulk rebuilds |
| Looking only at disk utilization | Misses latency, IOPS, throughput caps, and queue depth | Measure full storage metrics alongside Elasticsearch stats |
| Creating too many small shards | Increases overhead and merge contention on nodes | Design shard counts around capacity and throughput |

## 12. Write and Storage Optimization Checklist

- [ ] Identified the nodes and indexes experiencing indexing latency or merge pressure.
- [ ] Inspected indexing buffer settings, heap pressure, and active shard counts per node.
- [ ] Checked refresh interval and data visibility latency requirements.
- [ ] Used the Bulk API with batch sizes and concurrency calibrated against a real workload.
- [ ] Monitored active merges, throttled time, segment counts, and I/O wait.
- [ ] Verified storage throughput, IOPS, latency, burst limits, queue depth, and disk headroom.
- [ ] Confirmed replica and shard counts align with fault-tolerance and write-load requirements.
- [ ] Restricted force merges to rolled-over/read-only indexes with sufficient temporary space.
- [ ] Changed one parameter at a time, compared before/after metrics, and tracked GC, search latency, and write rejections.
- [ ] Documented working configurations and alert thresholds to catch merge backlogs early.

The indexing buffer, merges, and storage form a dependency chain. The buffer lets Lucene batch data before building segments; refresh decides when data becomes searchable; merges control segment counts and sizes; storage must sustain segment writes, translogs, and merge I/O. Sustainable optimization coordinates bulk sending, refresh frequency, shard topology, and storage device performance based on measured data.
