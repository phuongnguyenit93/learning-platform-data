# Designing Shard Size and Avoiding Too Many Small Shards

Shard size directly affects Elasticsearch's indexing performance, search performance, recovery, and scalability. Too many small shards increase management overhead and force a query to touch more shards than necessary. Conversely, shards that are too large take a long time to recover or relocate, can concentrate load onto a few nodes, and reduce flexibility when distributing work. Good design starts from expected primary data volume, query patterns, write rate, retention period, and hardware capacity.

This lesson belongs to the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches indexing, full-text search, and document analytics—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search—alongside hands-on shard administration, query optimization, security, backups, and Java or Spring Data Elasticsearch integration. Within the **Indexing and Storage Optimization** chapter, this lesson focuses on choosing the number of primary shards, estimating the size of each shard, controlling shard growth over time, and handling indexes already created with suboptimal sizing.

## 1. Understanding Shards and Shard Size

An Elasticsearch index is divided into one or more **primary shards**. Each primary shard is an independent Lucene index holding a subset of the Elasticsearch index's documents. When writing a document, Elasticsearch takes a routing value, hashes it, and maps the result to a primary shard; by default, the routing value is **_id**. The selected primary shard is responsible for processing the write operation for the document and its corresponding replicas.

A **replica shard** is a copy of a primary shard. Replicas can serve search queries and replace primaries when a node fails, depending on cluster state and shard allocation. Replicas increase the number of shard copies and disk space required; they do not split primary data into smaller pieces.

Three concepts must be distinguished:

- **Primary shard count**: the number of logical data partitions of an index. This value is fixed when creating the index.
- **Replica count**: the number of extra copies for each primary shard. This value can be changed via index settings.
- **Shard size**: the amount of data stored on disk by one shard copy. When calculating size to design primary shards, look at primary data size—do not add replicas into the numerator.

For example, an index with 4 primary shards and 1 replica has 8 shard copies. If each primary shard stores about 25 GB, total primary data is about 100 GB; replicas bring the index's storage footprint to about 200 GB, excluding translogs, temporary merge segments, and operational headroom.

Bytes on disk do not equal raw JSON input size. Mappings, analyzers, doc values, inverted indexes, stored fields, compression, field counts, and data characteristics all influence storage size. Use measurements from a representative index after data has been loaded and merges have settled to forecast capacity.

## 2. Why Do Overly Small Shards Waste Resources?

Even a small shard must still be managed by the cluster as an independent shard. As shard count climbs, management overhead compounds:

- **Memory and metadata:** every shard maintains metadata, state, mappings, and query-serving structures. Large shard counts can inflate heap usage and cluster state management overhead, especially with many indexes and complex mappings.
- **Segments and file handles:** every shard manages its own Lucene segments and associated files. Many shards, each with many segments, increase the number of structures to track and operate on.
- **Query fan-out:** queries spanning multiple indexes or the entire cluster may have to dispatch work to many shards and aggregate results. Many small shards increase coordination steps, internal requests, and intermediate results.
- **Indexing and merging:** each shard has its own buffers, refreshes, flushes, and segment merges. Splitting data across too many shards increases background work and fragments resources.
- **Recovery and relocation:** when a node leaves the cluster or shards are reallocated, Elasticsearch must recover or copy many shard copies. A huge number of small shards still generates many tasks, metadata updates, and connections to coordinate.
- **Operations:** long shard lists complicate allocation checks, snapshots, restores, rolling restarts, and incident troubleshooting.

An index with hundreds of shards of only a few hundred MB each usually signals a need to revisit index splitting, rollover, or primary shard counts. However, there is no single shard count that fits every cluster: actual overhead also depends on mappings, segment counts, field counts, caches, workload, and node configuration.

## 3. Why Are Overly Large Shards Also Problematic?

Large shards reduce the number of shards to manage, but introduce trade-offs:

- **Long recovery times:** new nodes or replica shards must copy more data. During recovery, the cluster may lack full redundancy and carry extra network, disk, and CPU load.
- **Slow relocation and rebalancing:** moving a large shard consumes bandwidth and I/O for longer. When nodes become imbalanced, returning the cluster to a steady state can drag out.
- **Fewer distribution options:** if an index has only one or two primary shards, the number of independently allocatable units of work is limited. A hot shard can become a bottleneck.
- **Harder to scale with growth:** an index with oversized primary shards may require reindexing or splitting to increase partition count; both consume resources and require a cutover plan.
- **Larger blast radius:** when a large shard undergoes recovery, merging, or heavy queries, the time and resources consumed are typically much greater than for a smaller shard.

The goal is balancing management overhead, parallelism, recovery speed, and search requirements. Avoid choosing shard count solely based on total node count or a desire to have one shard per node.

## 4. Choosing a Target Size

For many general Elasticsearch workloads, **10–50 GB per primary shard** is a common starting range for design and benchmarking. This is a practical reference guideline, not a hard limit. An 8 GB shard may make sense for a small index or data requiring very fast recovery; a larger shard may fit sequential, low-query workloads or specialized storage setups if recovery time is acceptable.

When picking a target within this range, evaluate:

- **Write throughput:** high-ingest workloads may need more primary shards to distribute indexing and merges. More shards also raise coordination overhead, so load testing is needed.
- **Search latency:** querying across many shards adds fan-out and reduce overhead. If the application frequently queries a small index or bounded dataset, fewer shards may perform better.
- **Document size and mapping:** document count alone is not enough to predict disk size. Documents with many fields, nested objects, long text, or vectors can occupy vastly different amounts of space.
- **Recovery time:** shards must recover within an operationally acceptable window. Larger shards generally take longer to copy and rebuild.
- **Hardware:** disk speed, IOPS, network throughput, CPU, heap, and data node count shape practical limits.
- **Data characteristics:** time-series data typically grows over time with a retention window; long-lived transactional data may require stable indexes or size-based rollover.
- **Shards per node:** count both primaries and replicas across all active indexes, not just one index in isolation.

Do not use a rigid rule like "each GB of heap always holds N shards" as a substitute for measurement. Safe shard counts depend on mappings, segments, query caches, field data, index counts, and workload. Monitor heap, CPU, open file counts, segment counts, GC times, and cluster state under realistic load.

## 5. Calculating Primary Shard Count from Data Volume

Estimate using projected **primary data** volume and the target size per primary shard:

\[
N_{\text{primary}} =
\left\lceil
\frac{D_{\text{primary}}}{S_{\text{target}}}
\right\rceil
\]

Where:

- \(D_{\text{primary}}\) is the expected primary volume of the index after loading representative data.
- \(S_{\text{target}}\) is the target size of a single primary shard.
- The ceiling function ensures the target is not exceeded merely due to remainder volume.

For example, an index projected to hold 180 GB of primary data with a target of 30 GB per primary shard:

\[
N_{\text{primary}} = \lceil 180 / 30 \rceil = 6
\]

Start with 6 primary shards, then benchmark to check whether indexing throughput, search latency, recovery, and shard distribution meet requirements.

For daily growing data, you can calculate based on the primary data volume per backing index:

\[
N_{\text{primary/index}} =
\left\lceil
\frac{D_{\text{primary/day}}}{S_{\text{target}}}
\right\rceil
\]

For example, if one day generates about 90 GB of primary data and the target is 30 GB per shard, a daily index can start with 3 primary shards. If volume doubles seasonally or during campaigns, verify early rollover behavior and forecast growth.

### Which metric should be used for estimation?

For running indexes, check **`pri.store.size`** for total primary volume and **`store.size`** for combined primary and replica volume. Never use **`store.size`** to calculate primary shard count because it already includes replicas.

~~~http
GET _cat/indices?v&h=health,status,index,pri,rep,docs.count,pri.store.size,store.size&s=index
~~~

Inspect individual shard sizes to spot skewed distribution:

~~~http
GET _cat/shards?v&h=index,shard,prirep,state,docs,store,node&s=index,shard
~~~

If shard sizes vary widely, do not simply divide total size evenly across shard count and stop there. Check custom routing, document distribution, write rates, and hot shards. An abnormally large shard can trigger size-based rollover prematurely or create a hotspot.

For a new index, create a test index with production-like mappings, analyzers, and settings, ingest a representative sample, and measure **`pri.store.size`**. If you only have raw JSON, run a test ingest to measure the ratio between source size and actual indexed size. Never forecast purely from JSON file size or bulk request payload size.

## 6. Calculating Total Shard Copies and Storage Capacity

Each primary shard can have multiple replicas. If an index has \(P\) primary shards and \(R\) replicas per primary, the total number of shard copies is:

\[
N_{\text{copies}} = P \times (1 + R)
\]

Across multiple indexes or backing indexes:

\[
N_{\text{cluster}} =
\sum_{i=1}^{n} P_i \times (1 + R_i)
\]

For example, an index with 6 primaries and 1 replica has 12 shard copies. Across 30 backing indexes with the same configuration, they produce 360 shard copies in the cluster.

Replicas do not reduce primary shard size. Replicas primarily increase availability and search serving capacity; each replica still requires disk space and resources for indexing, refreshing, merging, and recovery.

Estimating data footprint on disk:

\[
D_{\text{copies}} \approx
D_{\text{primary}} \times (1 + R)
\]

This estimates shard copy storage, not the final disk capacity to provision. The system also needs space for translogs, segment merges, recovery, active snapshots, growth spikes, and disk watermarks. Maintain enough headroom so nodes continue operating when a shard is relocated or recovered.

Example: 90 GB of primary data per day, 30-day retention, and 1 replica:

- Stored primary data is roughly \(90 \times 30 = 2,700\) GB.
- Total shard copies require roughly \(2,700 \times 2 = 5,400\) GB.
- If each backing index has 3 primary shards, 30 backing indexes create \(3 \times 30 \times 2 = 180\) shard copies.

Actual disk provisioning needs to exceed 5,400 GB to preserve operational headroom. Never size disks to match exact shard copy volume and wait until disk watermarks fire before expanding.

## 7. Designing Shard Counts for Time-Series Data

Logs, metrics, and events typically grow steadily over time, are queried by time range, and have retention policies. Creating a new index every hour or day with too many primary shards can accumulate thousands of tiny shards in the cluster.

A **data stream** combining backing indexes and rollover is a suitable pattern for many append-only workloads with a timestamp field. A data stream maintains a current write index; on rollover, Elasticsearch creates a new backing index and routes writes to it. Older backing indexes continue serving queries until deleted according to a lifecycle policy.

Choose the primary shard count in the index template based on the projected data size of each backing index. Use rollover conditions to cap the size of the largest primary shard, while also using an age or document-count condition to prevent backing indexes from lingering too long during low traffic.

The example policy below rolls over when the largest primary shard reaches 30 GB or the index reaches one day of age, whichever comes first. After 30 days, eligible indexes are deleted in the delete phase:

~~~json
PUT _ilm/policy/logs-rollover-policy
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "30gb",
            "max_age": "1d"
          }
        }
      },
      "delete": {
        "min_age": "30d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
~~~

Create a composable index template for the data stream:

~~~json
PUT _index_template/logs-template
{
  "index_patterns": ["logs-*"],
  "data_stream": {},
  "template": {
    "settings": {
      "number_of_shards": 3,
      "number_of_replicas": 1,
      "index.lifecycle.name": "logs-rollover-policy"
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "service.name": {
          "type": "keyword"
        },
        "message": {
          "type": "match_only_text"
        }
      }
    }
  }
}
~~~

Create the data stream:

~~~http
PUT _data_stream/logs-app
~~~

Write a document with a timestamp:

~~~http
POST logs-app/_doc
{
  "@timestamp": "2026-11-29T10:15:00Z",
  "service.name": "checkout",
  "message": "Payment request completed"
}
~~~

In this example, the template sets 3 primary shards per backing index. The **`max_primary_shard_size`** condition tracks the largest primary shard, not the total size of the entire index. If each primary shard reaches about 30 GB, total primary data of the backing index can reach roughly 90 GB. Actual figures may be lower or uneven across shards.

Rollover conditions are trigger thresholds, not second-accurate scheduled index closures. ILM polls and executes actions on its own schedule; a backing index may exceed a threshold briefly before rollover completes. The age condition reins in low-traffic indexes, while the size condition protects high-traffic indexes.

For workloads using traditional index aliases, you can configure an ILM rollover alias and designate a write index. With a data stream, you do not have to manage a write alias manually. Pick a consistent write pattern and verify that the template is actually applied to newly created indexes.

## 8. Choosing Replicas and Node Allocation

Replica count should match availability, topology, and search load requirements. Having a replica places a shard copy on another node and can expand search serving capacity. However, adding replicas increases disk usage, shard copy counts, replication indexing traffic, and recovery work.

Key principles:

- Ensure a primary and replica of the same shard are never placed on the same node. Elasticsearch allocation awareness and shard allocation deciders support distribution across nodes or attributes.
- In multi-zone clusters, use zone-based awareness to avoid placing all copies in a single failure domain.
- Do not set replicas equal to node count merely to "utilize" the cluster. Replica count should follow availability and search throughput goals.
- Evaluate shard copy counts per node across all active indexes, including older indexes still within retention.
- Do not expect replicas to fix an oversized primary shard or routing skew. A replica has the same data and logical size as its primary.

If a cluster has too few data nodes relative to shard copy count, individual nodes may hold too many shards and become hotspots. Conversely, if there are many nodes but an index has only one primary shard, that index's write distribution remains constrained. Design primary count and replica count together with actual topology.

## 9. Routing and Data Distribution

By default, Elasticsearch uses **`_id`** as the routing value and hashes it to select a primary shard among the existing shards. This usually distributes documents fairly evenly when IDs have good entropy. Custom routing lets you co-locate related documents on the same shard—for example, by **`tenant_id`** or **`customer_id`**—so certain queries only need to read part of an index.

Custom routing can reduce fan-out, but increases the risk of shard skew. If one tenant or key carries heavy volume, many documents can pile onto a single shard, making that shard larger and hotter than the rest. Index-wide averages will then mask the uneven distribution.

When considering routing:

- Measure document counts and disk size per primary shard, not just index totals.
- Inspect frequency distributions by routing key and identify unusually large tenants.
- Verify whether queries consistently pass the proper routing value or still broadcast to all shards.
- Avoid using a low-cardinality routing key if data or traffic is unbalanced.
- Check **`routing_partition_size`** if the design needs to spread a single routing key across a subset of shards; this is a mapping/index-time decision that must be evaluated before index creation.

Never pick a primary shard count simply by dividing total volume evenly if custom routing creates skewed distribution. Benchmark with a data distribution close to production.

## 10. Adjusting Existing Indexes

The primary shard count is a static property of an index. You cannot change **`index.number_of_shards`** on an existing index via update settings the way you change **`number_of_replicas`**. When the current shard count no longer fits, you need to create another index using one of the following approaches.

### Reindexing into a new index

Reindex is appropriate when you need to change primary shard count, mappings, analyzers, or normalize data. Create the destination index with the desired settings and mappings, then copy documents from the source index:

~~~json
PUT products-v2
{
  "settings": {
    "number_of_shards": 4,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "name": {
        "type": "text"
      },
      "status": {
        "type": "keyword"
      }
    }
  }
}
~~~

~~~json
POST _reindex
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
~~~

After verifying document counts, mappings, queries, and application behavior, you can switch read/write aliases to the new index. For systems still receiving writes, plan how to sync changes occurring during reindex: pause writes, perform controlled dual-writes, or run a catch-up pass. Cut over only after confirming data completeness and consistency.

### Shrinking to reduce shard count

Shrink creates a new index with fewer primary shards than the source index. This operation imposes allocation prerequisites: the source index must be in an eligible state, primary shards must be relocated onto the same node as required by the operation, and the index typically must be marked read-only during shrinking. The target shard count must be a valid divisor/factor compatible with the source shard count and Elasticsearch constraints.

Shrink is useful when an older index has stopped receiving writes, has many small shards, and needs reduced storage or query overhead. Gathering all source shards onto a single node can consume temporary disk space and time; check prerequisites, capacity, and version-specific documentation before running it.

### Splitting to increase shard count

Split creates a new index with more primary shards than the source index. The target shard count must be a valid multiple of the source shard count, and the index's routing shard configuration must support that split factor. The source index must be set to read-only during the operation.

Split can help when an index has grown in volume or needs more partitions to distribute load. However, split does not replace upfront planning; review routing shards and constraints when creating the index.

### Choosing an approach

| Situation | Typically Appropriate Action |
|---|---|
| New index needing a different shard count | Create the index with the right settings from the start |
| Actively written index with oversized or too few primary shards | Reindex or split under eligible conditions |
| Read-only index with many small shards | Shrink to reduce primary shard count |
| Time-series data continuing to grow | Update template and rollover settings for upcoming backing indexes |
| Uneven shards caused by custom routing | Review routing keys and data distribution; may require reindexing with a new routing strategy |

Do not delete the source index immediately after creating the destination index. Keep a fallback path during verification in line with your retention and backup procedures.

## 11. Monitoring Shard Size and Shard Counts in the Cluster

Track trends rather than relying on one-off checks. Useful metrics include:

- Total primary shards and replica shard copies.
- Primary size per index and per shard.
- Document count per shard.
- Distribution of shard copies across data nodes.
- Heap, CPU, disk I/O, network throughput, and GC times.
- Segment count, merge time, indexing pressure, and search latency.
- Recovery duration, relocations, unassigned shards, and cluster health status.
- Daily storage growth rate and remaining headroom before rollover.

These APIs provide quick checks:

~~~http
GET _cluster/health
~~~

~~~http
GET _cat/indices?v&h=health,status,index,pri,rep,docs.count,pri.store.size,store.size&s=index
~~~

~~~http
GET _cat/shards?v&h=index,shard,prirep,state,docs,store,node&s=index,shard
~~~

~~~http
GET _cat/allocation?v
~~~

~~~http
GET logs-app/_stats/store,docs,indexing,search,segments
~~~

Read the outputs together. For instance, an index with a large **`pri.store.size`** where each primary shard is evenly sized can be a sound design. An index with small total size split across hundreds of primary shards can create unnecessary overhead. One node holding far more shards than others may indicate allocation constraints, disk watermarks, awareness rules, or uneven shard sizes.

When shards remain unassigned or relocations drag on, inspect allocation explain and recovery APIs to find the root cause. Never blindly reduce shard counts or drop replicas just to turn a dashboard green; doing so can lower availability or increase load while the cluster is recovering.

## 12. Design and Benchmarking Workflow

Apply this workflow before creating production indexes:

1. **Measure representative data:** take a sample with production-like mappings, analyzers, and document sizes. Ingest it and record primary store size.
2. **Forecast growth:** estimate daily primary volume, retention, seasonal spikes, and total data retained concurrently.
3. **Choose a target size:** use 10–50 GB as an initial reference range, then refine based on recovery time, throughput, and latency targets.
4. **Calculate primary count:** divide expected primary volume by target size per shard and round up.
5. **Calculate shard copies:** multiply primaries by \(1 + R\), then multiply by the number of backing or active indexes.
6. **Check against topology:** verify data node count, disk, heap, zone awareness, and shard distribution capacity.
7. **Create templates and lifecycle policies:** configure primary count, replicas, mappings, and rollover so new indexes adhere to standard.
8. **Load test:** run concurrent indexing and search; measure p50/p95/p99, CPU, heap, merges, recovery, and shard distribution.
9. **Verify post-growth:** confirm actual shard sizes, rollover behavior, and total shard copies across retention.
10. **Plan changes:** if older indexes no longer fit, choose reindex, split, or shrink and prepare a reversible cutover.

Benchmarks must use data and queries close to production. A test that only bulk-inserts and stops misses the cost of refreshes, merges, concurrent search, replicas, and recovery. Measure under cluster conditions with node counts, replicas, and retention close to your deployment environment.

## 13. Complete Design Example

An event collection system has these characteristics:

- Indexed primary data is roughly 120 GB per day.
- Data is retained for 30 days.
- Initial target is roughly 30 GB per primary shard.
- Each primary has 1 replica.
- The cluster has 6 data nodes distributed across zones.

Calculating primary shards for one daily backing index:

\[
P = \lceil 120 / 30 \rceil = 4
\]

Total shard copies for one backing index:

\[
C = 4 \times (1 + 1) = 8
\]

Across 30 retained backing indexes:

\[
C_{\text{total}} = 8 \times 30 = 240
\]

If distributed fairly evenly across 6 data nodes, that averages roughly 40 shard copies per node. This is only an initial estimate; actual allocation also depends on shard awareness, disk usage, node capacity, and other indexes in the cluster.

Primary data across the retention window:

\[
D_{\text{primary}} = 120 \times 30 = 3,600\ \text{GB}
\]

Shard copy footprint with 1 replica:

\[
D_{\text{copies}} \approx 3,600 \times 2 = 7,200\ \text{GB}
\]

The cluster needs disk capacity well above 7,200 GB to maintain headroom for merges, recovery, translogs, growth, and disk watermarks. Before locking in the configuration, measure **`pri.store.size`** on representative data, check per-shard distribution, and run a load test.

If traffic can double during a peak event, rolling over by **`max_primary_shard_size`** prevents backing indexes from growing unboundedly. If backing indexes accumulate faster than anticipated, revisit rollover thresholds, retention, and total shard copies, since every new backing index adds primary and replica shards.

## 14. Common Design Mistakes

- **Creating many primary shards out of habit:** default shard counts or settings copied from another workload may not match current data.
- **Creating tiny hourly indexes:** many small indexes accumulate into huge numbers of small shards, increasing overhead and fan-out.
- **Using `store.size` to calculate primary shards:** that metric includes replicas; use `pri.store.size` to estimate primary data.
- **Increasing replicas to shrink shard size:** replicas create copies of data; they do not partition primary shards further.
- **Looking only at total volume and ignoring shard skew:** custom routing can make one primary shard abnormally large or hot.
- **Setting shard count equal to node count:** a node can host multiple shard copies, and an index may need more primaries than nodes to distribute throughput.
- **Treating a shards-per-GB-of-heap ratio as an absolute law:** heap and overhead depend on mappings, segments, fields, caches, and workload.
- **Omitting rollover on continuously growing data:** backing indexes can grow far beyond expectations.
- **Assuming `index.number_of_shards` can be changed via update settings:** primary count is static; you must reindex, split, or shrink.
- **Deleting the source index right after reindexing:** you lose a rollback path if data, mappings, or applications were not fully verified.
- **Benchmarking only indexing:** ignoring search, merges, replicas, recovery, and GC times produces inaccurate conclusions.

## 15. Pre-Creation Checklist for Production Indexes

- [ ] Measured primary store size using representative data and mappings.
- [ ] Primary shard count calculated from primary volume and target shard size.
- [ ] Shard size evaluated against write speed, search latency, and recovery time.
- [ ] Calculated total shard copies across all active and backing indexes within retention.
- [ ] Replica count chosen based on availability and search throughput.
- [ ] Reviewed per-node shard distribution and zone awareness.
- [ ] Verified routing keys do not create hot or oversized shards.
- [ ] Index template sets the correct primary count for new indexes.
- [ ] Data stream or write alias rollover matches growth rate.
- [ ] Retention policy bounds the accumulation of backing indexes and shards.
- [ ] Cluster has sufficient disk headroom for merges and recovery.
- [ ] Load tests validated indexing, search, merges, and recovery under representative load.
- [ ] Plan in place for reindex, split, or shrink if the design needs adjustment.

Shard design is a decision with long-term impact on Elasticsearch cost and operability. Ground it in actual primary data size, pick shard sizing based on workload and recovery, account for replicas and retention, and validate through benchmarks. Rollover and templates keep future growth under control; monitoring individual shard sizes catches excess small shards, oversized shards, or unbalanced data distribution early.
