# Shards, Replicas, and the Overhead of Many Small Indices

OpenSearch and Elasticsearch distribute data across indices, primary shards, and replica shards. This mechanism allows Jaeger to store high trace volumes across multiple nodes, scale write and search capacity, and remain available when a node fails. However, every index and every shard incurs management, memory, file descriptor, segment, and background-task overhead. When Jaeger creates too many small indices or splits a small amount of data across many shards, the cluster can spend more resources on metadata and shard management than the value the data delivers.

With Jaeger v2, traces are received via OTLP, flow through the Collector pipeline, and are written to the backend by the storage exporter. Jaeger Query reads data from the backend to search and load traces. Consequently, shard, replica, and index-count design directly affects write latency, queries, retention, and recoverability. This article focuses on understanding primary/replica shards, recognizing the cost of many small indices, and organizing data to match trace traffic.

## 1. Indices, Primary Shards, and Replica Shards

An index is a logical unit containing documents. In Jaeger, the storage plugin writes documents representing traces, spans, and query-supporting data according to the plugin's schema. An index is divided into one or more primary shards. Each primary shard holds a subset of the index's documents and can be assigned to a node in the cluster.

A replica shard is a copy of a primary shard. Replicas help maintain read availability and recoverability when the node holding the primary fails. A replica is not an independent slice of data; it holds a copy of its corresponding primary's data.

```mermaid
flowchart TB
    I["Jaeger Index"] --> P0["Primary shard 0"]
    I --> P1["Primary shard 1"]
    I --> P2["Primary shard 2"]
    P0 --> R0["Replica shard 0"]
    P1 --> R1["Replica shard 1"]
    P2 --> R2["Replica shard 2"]
    P0 --> N1["Node A"]
    P1 --> N2["Node B"]
    P2 --> N3["Node C"]
    R0 --> N2
    R1 --> N3
    R2 --> N1
```

In this example, each primary has one replica placed on a different node. The backend tries to avoid placing a primary and replica of the same shard on the same node so that a single node failure does not lose both copies. Actual allocation rules also depend on allocation awareness, node count, zones, and cluster state.

In many cases, the number of primary shards is fixed when the index is created and cannot be arbitrarily altered like a normal setting once the index holds data. Changing it may require split, shrink, or reindex operations into a new index depending on the backend and version. Replica counts can usually be adjusted operationally, though increasing replicas increases storage usage and write cost.

## 2. How Shards Distribute Data and Load

When the Jaeger exporter writes a document, the backend determines the target primary shard via routing and index distribution rules. The primary handles the write and synchronizes it to replicas according to cluster configuration and state. When Query searches for traces, the backend can dispatch queries to relevant shards and aggregate the results.

More primary shards can distribute write and query load across multiple nodes. However, adding shards does not automatically make the system faster. If an index holds only a few hundred MB yet is split across many shards, each shard creates its own segments, metadata, and background tasks. Queries may also have to fan out across more shards and merge the results.

Shards must be balanced reasonably across nodes. If all primary shards of newly created indices land on one node, that node can become a hotspot even while resources sit idle elsewhere in the cluster. Conversely, too many tiny shards complicate cluster state and the allocation process.

A healthy cluster balances three goals:

- **Write throughput:** enough shards and nodes to handle incoming span volume.
- **Search performance:** limiting how many shards participate in a query and avoiding oversized shards.
- **Resilience:** placing replicas in separate failure domains and maintaining sufficient resources for shard recovery when a node drops.

## 3. Replicas Increase Availability but Also Increase Cost

The replica count determines how many extra copies exist for each primary shard. For example, an index with 3 primaries and 1 replica has 6 shard copies in total. Setting 2 replicas increases total shard copies to 9.

| Primary shards | Replicas | Total shard copies |
|---:|---:|---:|
| 1 | 0 | 1 |
| 3 | 0 | 3 |
| 3 | 1 | 6 |
| 3 | 2 | 9 |
| 5 | 1 | 10 |

Replicas bring benefits and costs:

- Can serve a portion of read queries, depending on how the backend selects shard copies.
- Maintain availability when a primary node fails and a replica is promoted.
- Increase disk usage nearly proportionally to the number of extra copies of primary data.
- Increase network traffic and write work because mutations must be replicated.
- Increase recovery time and the number of shards to allocate when nodes return or the cluster scales.

In a single-node cluster, replicas normally cannot be allocated alongside their primaries on the same node and remain `unassigned`. This does not necessarily block reads/writes on primaries, but the cluster lacks the desired redundancy. Do not remove replicas merely to turn the cluster status green if availability requirements demand multiple nodes or zones.

Replicas are also not backups. Accidental index deletion, corrupted writes, or destructive actions can propagate to replicas. Independent snapshot repositories and restore testing are required.

## 4. Why Many Small Indices Waste Resources

Every index maintains its own metadata, mappings, settings, aliases, and management state. Each shard carries internal structures, segments, caches, file descriptors, and background work. When a workload generates hundreds or thousands of small indices, total management overhead can climb rapidly even when total document volume is modest.

Common costs include:

- **Cluster state:** the backend must track metadata for each index and shard and broadcast state updates to nodes.
- **Heap and metadata:** each shard maintains management structures, caches, and query tracking.
- **File descriptors:** shards open segment and related files; excessive shards multiply open file handles.
- **Segments and merges:** writes create segments; the backend merges segments, consuming CPU and disk I/O.
- **Shard allocation:** nodes must track, allocate, recover, and rebalance numerous small shards.
- **Search fan-out:** a single query may inspect many shards and merge numerous partial results.
- **Index lifecycle:** policies, templates, aliases, and rollover operations must manage far more indices.

For instance, the same 30 GB of data might live in a few properly sized shards or across hundreds of tiny shards. The latter typically incurs significantly higher management overhead, consumes more heap, and causes greater search fan-out despite holding almost the same document volume.

Do not evaluate a cluster solely by total free disk space. Track index count, shard count, average shard size, shards per node, heap usage, cluster state updates, segment counts, and query latency. A cluster with plenty of free disk can still suffer memory pressure and performance degradation from excessive shard counts.

## 5. Identifying Undersized or Oversized Shards

Undersized shards have low data volume in high quantities. Oversized shards slow down recovery, relocation, merges, and queries. The goal is choosing shard sizes that match the workload and operational limits of the backend rather than optimizing for one rigid number.

Signs of undersized shards:

- Many shards hold only a few MB or a few hundred MB.
- Shards per node grow faster than data volume grows.
- Heap and cluster state grow even though trace volume is small.
- Queries must fan out across many tiny shards.
- Many indices hold very few documents.

Signs of oversized shards:

- A few shards consume most of a node's disk.
- Recovery or relocation takes a long time when nodes drop or join.
- Merge and search latency rise on large shards.
- One hot shard receives most write traffic.
- Difficulty changing shard counts or redistributing data once an index grows large.

Target shard sizes are often chosen in the tens of GB for many search workloads, though the right figure depends on document types, heap, write speed, retention period, and recovery capacity. Do not enforce one fixed threshold across every cluster. Check recommendations for your running OpenSearch/Elasticsearch version and measure using real trace data.

## 6. Estimating Shard Count from Trace Rate

Start by measuring daily primary index growth after the backend has indexed the documents. Then pick a target shard size suited to query performance and recovery speed.

Simple estimation formula:

```text
Primary shards ≈ ceil(primary index size / target shard size)
```

For example, if a Jaeger index group is expected to grow by 120 GB of primary data per index cycle and your test target is roughly 30 GB per shard, you might start evaluating 4 primary shards. If the same workload only grows by 1.5 GB per cycle, 3 or 4 primary shards would produce very small shards; you might need fewer primaries or a longer aggregation window if supported by the storage plugin and retention policy.

Distinguish primary storage from total replicated storage. With one replica, physical disk usage is roughly double primary data, excluding overhead, segment merges, and snapshots. Do not use total disk usage including replicas to calculate the primary shard count.

Estimates should also account for bursts and variance. A single day can experience much higher span rates due to incidents, debugging, or traffic spikes. Measure across multiple days, including peak hours and release windows. Check span counts, attribute/event sizes, and sampling rates because they directly drive document size.

## 7. Time-Based Indices: Benefits and Trade-offs

A Jaeger storage plugin may organize data into time-partitioned indices or according to a version-specific structure. Splitting indices daily or on short intervals simplifies retention and deleting old data. However, if traffic is low while every index still gets multiple primaries and replicas, each day can spawn many very small shards.

Illustrative example using the same primary and replica settings per index:

| Partitioning scheme | Indices in 30 days | Primaries/index | Total primary shards | Notes |
|---|---:|---:|---:|---|
| One index per day | 30 | 3 | 90 | Easy daily deletion but can create small shards |
| One index per week | About 5 | 3 | 15 | Fewer shards, weekly retention |
| One index per month | 1 | 3 | 3 | Low overhead but hard to delete partial old data |

The table merely illustrates shard counts if every index uses the same configuration; how a specific Jaeger plugin actually creates indices may differ. Monthly indices reduce index counts but make precise retention deletion harder, as entire indices must be kept or dropped together. Daily indices simplify retention yet require avoiding excessive shards per index.

Do not alter Jaeger's index names or intervals without checking the storage plugin. Jaeger Query and the exporter must agree on how data is written and located; changing prefixes or patterns improperly can cause data to be written while the UI cannot query it. If the plugin manages indices automatically, use supported configurations to adjust templates, rollover, or retention.

## 8. Choosing Reasonable Primary Shard and Replica Counts

There is no single shard configuration for every environment. Choose based on measured data:

1. Measure daily or per-cycle primary data size.
2. Determine target shard size based on workload and recovery speed.
3. Calculate initial primary shard count.
4. Evaluate node count and shard distribution capability.
5. Choose replicas based on availability and failure domain requirements.
6. Run representative write and query loads.
7. Monitor shard size, heap, disk, query latency, and recovery.
8. Tune templates for new indices based on observed evidence.

Illustrative template example for new indices with a Jaeger prefix:

```json
{
  "index_patterns": ["jaeger-*"],
  "template": {
    "settings": {
      "number_of_shards": 3,
      "number_of_replicas": 1
    }
  },
  "priority": 100
}
```

This is a conceptual example. Actual patterns must match index names produced by the Jaeger storage plugin; plugin-provided templates may have their own priorities or mappings. Do not apply a generic template overriding Jaeger's template without checking precedence and schemas. Primary shard counts in a template apply only to indices created after the template takes effect; they do not reshard existing indices.

Replicas can typically be adjusted on existing indices via backend settings APIs while respecting availability policies. Changing primary shard counts generally requires split, shrink, or reindex operations depending on the case. Plan changes ahead, verify free disk capacity, and prepare a rollback.

## 9. Rollover, Retention, and Avoiding Small Indices

Rollover creates a new index when the current index meets age, size, or document count thresholds. This helps shards reach more consistent sizes than fixed time-based index creation. However, rollover works only if the Jaeger storage plugin's index layout and alias behavior support it.

At low volume, one daily index with multiple shards can generate many small shards. Consider reducing primary shards for new indices, extending the index window, or rolling over by size. At high volume, daily indices may need more shards to spread writes. Decisions must follow actual volume and retention needs.

Retention policies like OpenSearch ISM or Elasticsearch ILM can delete indices after an expiration window. Verify index patterns, aliases, and rollover aliases before enabling them. If policies fail to match Jaeger indices, data will not be deleted and storage will grow continuously.

Do not attach a delete policy to a broad prefix if that prefix also covers non-Jaeger indices. Use exact patterns, test on sample indices, and verify policy status before enabling in production.

## 10. Distributing Shards Across Nodes and Zones

Even reasonable shard counts can create hotspots if allocation is unbalanced. The backend distributes primaries and replicas based on disk, shard allocation awareness, node attributes, and cluster constraints. In multi-availability-zone environments, configure awareness so replicas of the same shard reside in different zones when node counts and topologies permit.

Key principles:

- Avoid placing a primary and its replica on the same node.
- Spread storage nodes across independent zones when availability demands it.
- Monitor shard counts and disk usage per node, not just cluster totals.
- Verify new nodes have sufficient disk and heap before scaling out.
- Avoid rolling out too many nodes concurrently while the cluster is recovering.
- Evaluate shard relocation and recovery time after topology changes.

If one node accumulates many hot shards or takes most indexing traffic, inspect allocation and routing. Do not simply add nodes if the underlying cause is poor shard sizing or templates spawning excessive shards. Adding nodes may relieve pressure temporarily without eliminating the overhead of thousands of small shards.

## 11. Impact on Jaeger Writes and Searches

The trace write path is affected by primary shard count, replicas, bulk size, refresh behavior, and disk capacity. Many small shards increase metadata and write work across shards. Excessive replicas multiply the data that must be replicated. If the bulk queue or indexing thread pool fills up, the exporter can encounter errors or retries.

The search path is affected too. Queries by service, operation, time, and tags may touch multiple indices/shards. As daily indices accumulate, wide lookbacks fan out across many shards. Numerous tiny shards increase the overhead of opening search contexts, planning queries, and merging results.

Optimization approaches:

- Keep search lookbacks narrow enough for the investigation question.
- Reduce small shards via appropriate templates for new indices.
- Use retention to bound the number of active indices.
- Monitor refresh intervals and bulk queues.
- Avoid uncontrolled dynamic indexing from arbitrary attributes.
- Increase replicas only when corresponding read scaling or availability requires it.
- Measure query latency and indexing latency before and after changes.

Do not change shard counts, replicas, refresh intervals, and exporter batching simultaneously without a baseline. Changing one variable at a time clarifies root causes when throughput or latency shifts.

## 12. Monitoring Shards and Cluster Health

Metrics to track regularly:

| Indicator | Meaning | Warning signs |
|---|---|---|
| Total indices | Number of managed data groups | Rapid growth despite stable ingestion |
| Total shards & shards/node | Metadata scale and distribution | Too many small shards or node skew |
| Shard size | Storage footprint per shard | Many multi-MB shards or oversized shards |
| Unassigned shards | Shards not placed on any node | Replicas lack eligible nodes or allocation errors |
| Heap pressure | Backend memory pressure | Heap climbs alongside index/shard counts |
| Disk watermark | Disk utilization level | Nodes approaching flood-stage thresholds |
| Indexing rejections | Backend rejecting write operations | Bulk queue or resource saturation |
| Search latency | Query response duration | Rises with large lookbacks or high shard fan-out |
| Recovery/relocation time | Time spent moving shards | Prolonged during node loss or rollouts |

Use OpenSearch/Elasticsearch management APIs to inspect cluster health, shard allocation, index stats, and node stats. API syntax may vary by version and permissions; use a read-only observability account when inspecting production.

Do not look solely at green/yellow/red cluster status. A green cluster does not guarantee fast queries or sensible shard sizing. A yellow cluster may stem only from unassigned replicas, yet still indicates reduced fault tolerance. Inspect allocation reasons and system availability requirements.

## 13. Troubleshooting Issues Caused by Shards and Small Indices

| Symptom | Possible cause | What to check |
|---|---|---|
| Heap grows despite small data volume | Excessive indices/shards and metadata | Count shards, shards/node, and average shard size |
| Slow cluster state updates | Large index/shard counts or constant allocation churn | Inspect cluster state, shard allocation, and master logs |
| High search latency | Query fan-out across many shards or oversized shards | Check lookback, index count, and search profile |
| Bulk writes rejected | Indexing pressure, full queue, or slow replicas/network | Check thread pools, bulk queue, node load, and replicas |
| Replicas unassigned | Insufficient nodes, disk watermarks, or allocation awareness | Check allocation explain and topology |
| Prolonged recovery | Large shards, slow disk/network, or too many concurrent shards | Check recovery status, I/O, and concurrent recovery limits |
| Many empty indices | Mismatched index pattern or index creation schedule | Check plugin, templates, and rollover |
| Disk grows continuously | Retention misses pattern or too many new indices created | Check ISM/ILM and index ages |
| Traces written but search returns nothing | Query reads wrong prefix/backend or index not ready | Check storage exporter, Query backend, and indices |

Investigation should begin by counting indices and shards, checking individual shard sizes, and identifying which nodes hold the most shards. If shard counts are excessive, determine which index patterns create them and why. Then verify templates, rollover, and retention before altering configuration.

When bulk rejections occur, determine whether the bottleneck is indexing pressure, disk, queue, or replicas. Reducing replicas can increase write throughput at the expense of fault tolerance; do so only if availability policy permits and a recovery plan exists. If searches are slow, inspect how many shards participate in queries and lookback ranges before adding nodes.

## 14. Practice Evaluating an Index Configuration

Suppose a Jaeger environment receives around 2 million spans per day. The storage plugin creates one daily index with 5 primary shards and 1 replica. After 30 days, this index group alone contains about 150 primary shards and 150 replica shards—300 shard copies total. If each index holds only a few GB of data, every primary shard will be tiny.

How to evaluate:

1. Measure daily primary index volume and actual shard sizes.
2. Check heap, cluster state, and shard counts per node.
3. Determine whether 5 primary shards are actually needed for current write throughput.
4. Test reducing primary shards for new indices in staging.
5. Verify write throughput, query latency, and recovery performance.
6. Maintain replica counts required by availability—do not drop them merely for prettier shard counts.
7. Update templates or supported plugin configurations for newly created indices.
8. Use retention policies to cap the number of days retained.

If testing shows that 1 index/day with 1 primary shard meets write throughput and query latency requirements, total shard copies over 30 days drop from 300 to 60 with 1 replica. This is purely an arithmetic illustration, not a fixed recommendation. If volume grows rapidly or one primary becomes a hotspot, more primaries or a different partitioning scheme will be needed.

For already-created indices, updating templates does not change their primary shard count. To adjust historical data, plan a reindex, shrink, or migration within backend capabilities. Do not delete old indices solely to reduce shard counts if the data is still within its retention period.

## 15. Jaeger Shard and Index Design Checklist

- Identify compatible OpenSearch/Elasticsearch and Jaeger storage plugin versions.
- Understand how the plugin creates indices, aliases, templates, and mappings.
- Measure spans/day, primary data volume, and document size.
- Choose primary shards based on throughput, size, and recovery capability.
- Choose replicas based on availability requirements and node/zone counts.
- Monitor total shard copies and shards/node, not just disk usage.
- Avoid creating many small indices with unnecessarily high primary shard counts.
- Use templates whose patterns match actual Jaeger indices.
- Use rollover/ISM/ILM if supported by plugin and backend; verify patterns before applying.
- Do not treat replicas as backups; configure dedicated snapshots.
- Monitor heap, cluster state, segments, indexing rejections, query latency, and recovery.
- Test changes in staging before applying to production.
- Plan separately for existing indices because template edits do not change existing primary shards.

Primary shards govern how an index is partitioned and distributed; replicas boost availability and fault tolerance while multiplying storage and write costs. Many small indices and tiny shards generate overhead across heap, metadata, file descriptors, segments, allocation, and queries. With Jaeger v2, measure span traffic, understand how your storage plugin creates indices, and size shards/replicas for throughput, retention, recovery, and search needs. A well-tuned layout keeps traces stable in the backend without wasting resources managing an army of tiny indices and shards.
