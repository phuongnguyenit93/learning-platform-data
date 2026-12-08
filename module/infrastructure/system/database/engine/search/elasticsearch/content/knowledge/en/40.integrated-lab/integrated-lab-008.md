# Benchmarking Search and Ingest Load to Choose the Right Shard Configuration

Shard configuration directly affects how Elasticsearch distributes data, executes queries, and ingests documents. Too few primary shards can limit workload distribution or cause individual shards to grow excessively large. Too many shards increase management overhead, metadata, segments, recovery time, and background activity. Replicas can boost search serving capacity and availability, yet every write must also be applied across those copies.

Consequently, shard count should not be picked purely from node count or a fixed rule of thumb. This hands-on lab constructs a controlled benchmark for both search and ingest, varies primary shard counts round by round, collects metrics, and chooses a configuration meeting SLOs with operational headroom.

## Objectives

After this lab, you can:

- Explain the roles of primary shards and replica shards in search, ingest, and fault tolerance.
- Prepare representative data, mappings, and workloads for benchmarking.
- Compare multiple primary shard configurations under identical conditions.
- Measure ingest throughput, search throughput, p50/p95/p99 latency, and error rates.
- Read node, shard, thread pool, indexing, search, and merge metrics to explain observed results.
- Select primary shard and replica counts based on measured data, projected data size, and operational requirements.

## 1. Shard Fundamentals to Remember Before Measuring

An index is divided into primary shards. Each primary shard is an independent slice of data that can be distributed across different data nodes. Elasticsearch uses shards to parallelize indexing and search work while distributing data across the cluster.

A replica shard is a copy of a primary shard. Replicas maintain availability when a node fails and can serve search requests. When writing documents, Elasticsearch must ensure operations are applied to the primary and its replicas via its replication mechanism, so increasing replicas generally increases write work and storage usage.

| Component | Primary Impact | What to Observe in Benchmarks |
| --- | --- | --- |
| Primary shard | Partitions data and parallelizes indexing/search | Ingest throughput, search latency, shard size, load distribution |
| Replica shard | Provides data redundancy and extra shard copies serving searches | Search throughput, availability, write and storage overhead |
| Data node | Supplies CPU, RAM, heap, disk, and network for shards | CPU, heap, disk I/O, network, shards per node |
| Coordinating node | Receives requests, fans out queries, and merges results | CPU, end-to-end latency, concurrent request volume |

For an index with `P` primary shards and `R` replicas per primary, the total number of shard copies to allocate is:

`Shard copies = P × (1 + R)`

For example, 4 primary shards and 1 replica produce 8 shard copies. Copies of the same shard are never placed on the same node. Allocability also depends on data node count, allocation awareness, tiers, and available disk space.

### Why Does Shard Count Affect Performance?

During search, Elasticsearch generally fans queries out to relevant shards and merges the results. Increasing shard count can raise parallelism, but also increases distributed tasks, intermediate responses, segments, and merge work. For small queries or small indices, coordination overhead can outweigh parallelism gains.

During ingest, multiple primary shards allow parallel writes across multiple nodes and shards. However, each shard maintains its own segments, buffers, translog, and merge activity. Too many small shards create overhead and can reduce throughput.

Replicas typically help search read throughput and fault tolerance. Replicas are not a direct way to speed up indexing: every write still requires replication. Real-world outcomes depend on workload, hardware resources, and request routing, so measure ingest-only, search-only, and mixed workloads separately.

### Things You Cannot Change Arbitrarily

The primary shard count is fixed when creating an index. You can change replica counts dynamically, but you cannot simply update `number_of_shards` on an existing index to go from 4 primaries to 8 primaries. Changing primary shard count requires planning with split, shrink, or reindexing into a new index per your version's compatibility rules.

Therefore, benchmarks must create a fresh index for each primary shard candidate and load the identical dataset into each index.

## 2. Defining Questions and Measurement Criteria

Before running benchmarks, write down the specific questions to answer. For example:

- Which configuration achieves at least 2,000 documents/second during ingest?
- At 150 queries/second, is p95 search latency below 200 ms?
- Under concurrent search and ingest, does p99 latency breach business thresholds?
- Does adding a replica improve search throughput enough to justify write and storage overhead?
- Does the configuration still hold up if data doubles or one node undergoes maintenance?

Do not pick a configuration merely because it achieved peak throughput in a single run. The selection must simultaneously satisfy data sizing, SLOs, availability, cost, and growth headroom.

### Metrics to Collect

| Category | Metrics | Meaning |
| --- | --- | --- |
| Ingest | Documents/second, MB/second, bulk latency | Write speed and ingest pipeline latency |
| Ingest | Rejected, failed items, retry count | Backpressure or write failures |
| Search | Queries/second, p50, p95, p99 latency | Query capacity and latency distribution |
| Search | Timeouts, failed shards, partial results | Result reliability |
| Node | CPU, heap, GC, disk I/O, network | Node resources and bottlenecks |
| Shard | Store size, document count, segment count, shard distribution | Data sizing and balance |
| Thread pool | Active, queue, rejected, completed | Saturation across task pools |
| Cluster | Health, relocation, pending tasks, recovery | Cluster state during measurement |

Record start/end timestamps, version, node count, machine type, storage, shard count, replicas, refresh interval, mapping, dataset, and load generator tool. Without this metadata, comparing two runs becomes unreliable.

## 3. Preparing the Benchmark Environment

Use a test environment whose topology and configuration resemble production. Never generate benchmark load against a production cluster serving live users because benchmarking can spike latency and trigger request rejections.

Hold these conditions constant within a comparison round:

- Identical Elasticsearch version and identical node types, CPU, RAM, disk, and network.
- Identical data node and coordinating node counts.
- Identical mapping, analyzers, ingest pipelines, and dataset.
- Identical refresh interval, translog policy, and related settings.
- Identical bulk size, concurrency, query mix, and run duration.
- Identical replica state when comparing primary shard counts.
- No snapshots, relocations, reindexing, or other maintenance tasks running during measurement.

If using one cluster for multiple candidates, run configurations sequentially, delete old test indices after saving results, and wait for the cluster to stabilize. Do not leave all candidate indices consuming resources simultaneously during measurement. If sufficient infrastructure exists, identical test clusters enable parallel comparison, provided they are genuinely equivalent.

### Choosing a Representative Workload

The dataset should resemble the real system in size, field distribution, text length, update ratio, and document count. If test data is too small, the entire index may fit in cache and fail to expose disk-read behavior.

The search workload should include realistic queries: full-text, term/filter, range, sort, aggregations, pagination, and heaviest queries. The ingest workload should match expected document sizes, bulk sizes, pipelines, and arrival rates.

If using Elasticsearch Rally, build a custom track describing your corpus and operations for bulk indexing and business queries. Default tracks are handy for verifying tooling, but do not substitute for your system's actual data and queries.

### Candidate Configuration Matrix

Select just enough candidates to observe trends. For example:

| Run | Primary Shards | Replicas | Purpose |
| --- | ---: | ---: | --- |
| A | 1 | 1 | Low-shard baseline |
| B | 2 | 1 | Increased parallelism |
| C | 4 | 1 | Mid-range candidate |
| D | 8 | 1 | Check overhead at higher shard counts |

The numbers above are an illustrative matrix. Choose candidates based on data volume, data node count, service limits, and current partitioning. Keep replicas at 1 when comparing primary shards to isolate the impact of primary count.

After selecting one or two strong primary candidates, run a second round comparing 0, 1, and 2 replicas if topology and service rules allow. Do not change primaries and replicas simultaneously in one test, or it becomes unclear which variable drove the change.

## 4. Creating Test Indices

The example below creates a product index with 4 primary shards and 1 replica. Create equivalent indices for the other candidates, changing only `number_of_shards`; keep the mapping and all other settings identical.

```http
PUT /products-p4
{
  "settings": {
    "number_of_shards": 4,
    "number_of_replicas": 1,
    "refresh_interval": "1s"
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": {
        "type": "text",
        "fields": { "keyword": { "type": "keyword" } }
      },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "scaled_float", "scaling_factor": 100 },
      "available": { "type": "boolean" },
      "created_at": { "type": "date" },
      "tags": { "type": "keyword" }
    }
  }
}
```

Create `products-p1`, `products-p2`, and `products-p8` with the same structure. Wait for replicas to allocate and the cluster to stabilize before starting search measurements. If replicas remain unallocated, benchmark results will not reflect the intended topology.

Check status:

```http
GET /_cluster/health
GET /_cat/shards/products-p4?v
GET /_cat/indices/products-p4?v
```

## 5. Loading the Identical Dataset into Each Candidate

Use the Bulk API to minimize per-request overhead. Each document should carry a deterministic ID for reconciliation and to avoid generating different records across candidates.

```http
POST /products-p4/_bulk
{"index":{"_id":"p-000001"}}
{"product_id":"p-000001","title":"Wireless noise cancelling headphones","description":"Over-ear audio device with active noise cancellation","category":"audio","price":129.90,"available":true,"created_at":"2026-10-01T10:00:00Z","tags":["wireless","headphones"]}
{"index":{"_id":"p-000002"}}
{"product_id":"p-000002","title":"Mechanical keyboard","description":"Compact keyboard with tactile switches","category":"accessories","price":89.50,"available":true,"created_at":"2026-10-02T10:00:00Z","tags":["keyboard","mechanical"]}
```

These are two illustrative documents; a real benchmark needs a sufficiently large, representative corpus. Bulk requests must use NDJSON format, with each action and document on separate lines ending with a newline. Send the exact same corpus to each candidate index.

Record:

- Expected total documents vs. actually indexed documents.
- Corpus size in bytes and resulting index store size after ingest.
- Bulk size in document count and bytes.
- Concurrent requests, retries, and failed items.
- Total duration, documents/second, and MB/second.

If you re-run ingest on the same index, `index` operations with existing IDs overwrite documents rather than measuring initial creation like the first run. Create a fresh index per iteration or use planned new IDs. Do not mix creation measurements with document update measurements.

### Keeping Refresh and Replicas Consistent

Refresh interval affects how quickly written documents become searchable and the cost of refreshes/segments. Keep the same value across all candidates. If production runs continuous ingest with a 1-second refresh, your primary benchmark must use that setting.

You may run an additional batch bulk-load measurement with `refresh_interval: -1`, then restore refresh before measuring search. Label this clearly as a separate batch-load test; do not use it to represent real-time ingest.

Do not drop replicas to 0 on some candidates while keeping 1 replica on others. If you want to test 0 replicas, run it as a separate comparison round and remember that configuration lacks redundant copies for that index.

## 6. Building the Search Workload

Build a fixed query suite and distribute query types in proportions close to real traffic. For example, a product workload might combine full-text search, category/availability filters, price ranges, time sorting, and category aggregations.

Full-text query combined with filters:

```http
POST /products-p4/_search
{
  "size": 20,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "wireless noise cancelling",
            "fields": ["title^3", "description"]
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } },
        { "range": { "price": { "lte": 200 } } }
      ]
    }
  },
  "sort": ["_score", { "created_at": "desc" }]
}
```

Aggregation query:

```http
POST /products-p4/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": { "field": "category" }
    },
    "average_price": {
      "avg": { "field": "price" }
    }
  }
}
```

Execute the workload using Elasticsearch Rally, k6, JMeter, or a client capable of controlling concurrency and recording latencies. Use identical query mixes, parameters, client counts, warm-up duration, and measurement duration across all candidates.

Measure two cache states separately if meaningful for your system:

- Warm cache: run a warm-up phase first, then measure once frequent queries and data are cached.
- Cold or minimally cached: start from a repeatable minimally cached state following a defined test procedure.

Do not issue arbitrary cache-clearing commands as a proxy for production if production does not behave that way. Document the cache state clearly so readers understand the measurement.

## 7. Running the Benchmark in Stages

Proceed in order to isolate how shard counts and replicas affect each workload type.

### Stage A: Baseline and Data Verification

1. Record cluster health, node metrics, shard allocation, and index settings.
2. Load the identical corpus into the candidate index.
3. Refresh the index and verify document count.
4. Confirm mappings, shard sizes, replica allocation, and zero ongoing shard relocations.
5. Run a few manual queries to verify correctness.

### Stage B: Ingest-Only Measurement

Run bulk indexing with fixed bulk size and concurrency. Start at low concurrency and step up until reaching target throughput or observing saturation. Do not increase bulk size, client count, and refresh interval simultaneously, or you will not know which change caused the difference.

Track documents/second, MB/second, bulk latency, failed items, retries, write thread pool queue/rejections, indexing pressure, CPU, heap, disk I/O, and merges. If queues or rejections climb steadily, current load may exceed sustainable capacity.

### Stage C: Search-Only Measurement

Once data stabilizes, run the search workload at configured concurrency. Execute an identical warm-up for each candidate. Record QPS, p50, p95, p99, timeouts, failed shards, CPU, heap, search thread pool queue/rejections, and disk reads.

A configuration with high QPS whose p99 exceeds the SLO still fails requirements. Read latency percentiles and error rates, not just averages.

### Stage D: Mixed Workload Measurement

Run ingest and search concurrently at projected traffic ratios. This is usually the closest test to production because both streams contend for CPU, heap, disk, network, and thread pools.

Watch search latency as ingest increases, ingest throughput as search increases, and rejected request counts. If search-only and ingest-only both look healthy while mixed workload degrades sharply, revisit capacity, refresh/merge settings, shard distribution, or workload isolation.

### Stage E: Replica Comparison

Hold the selected primary shard count constant and vary replicas. Replicas can be updated dynamically:

```http
PUT /products-p4/_settings
{
  "index": {
    "number_of_replicas": 2
  }
}
```

Wait for allocation to finish and the cluster to reach the desired state before measuring. Compare search throughput, p95/p99, ingest throughput, storage, and shard copy placement. Higher replica counts can increase read serving capacity, while increasing storage and write replication work.

### Stage F: Repetition and Variance Control

Run each candidate multiple times using the exact same procedure, save each run's results, and compare medians alongside variance. If run order could affect caches or cluster state, vary candidate order across rounds. Wait for merges and recovery to settle before starting the next round.

## 8. Collecting Metrics from Elasticsearch

Use stats APIs and cat APIs to observe state during runs and immediately after completion.

```http
GET /_cluster/health
GET /_cat/nodes?v&h=name,roles,cpu,heap.percent,ram.percent,disk.used_percent
GET /_cat/shards/products-p4?v
GET /_cat/indices/products-p4?v
GET /products-p4/_stats?level=shards
GET /_cat/thread_pool?v
GET /_nodes/stats/indices,jvm,process,os,fs,thread_pool,breaker,indexing_pressure
```

Depending on version, you may query additional metrics such as indexing pressure or specific counters. Request only metrics supported by your cluster version and allowed by user privileges.

Key indicators to watch:

- Sustained high CPU on data nodes: queries, aggregations, indexing, or merges may be compute-bound.
- Rising heap usage and GC pauses: may indicate too many shards/segments, heavy queries, or memory pressure.
- Rising write queue/rejections: ingest exceeds processing capacity at that load point.
- Rising search queue/rejections: search concurrency or query cost exceeds capacity.
- High disk I/O and merges: segment merges or writes are creating a bottleneck.
- Large shard size skew: may stem from uneven data distribution, custom routing, or hot shards.
- Shard relocation/recovery during measurement: results do not reflect steady state.

Combine cluster metrics with load-generator metrics. Elasticsearch captures internal execution, while the client captures true user wait times, request timeouts, and network errors.

## 9. Recording Results

Record every candidate's results in a uniform table. The cells below are placeholders for measured values, not defaults.

| Primaries | Replicas | Ingest docs/s | Search QPS | p95 search | p99 search | Rejected | Largest shard size |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | — | — | — | — | — | — |
| 2 | 1 | — | — | — | — | — | — |
| 4 | 1 | — | — | — | — | — | — |
| 8 | 1 | — | — | — | — | — | — |

Add a table recording configuration and test conditions:

| Attribute | Value to Record |
| --- | --- |
| Elasticsearch version | Exact cluster version |
| Node topology | Node counts, roles, CPU, RAM, heap, disk |
| Dataset | Document count, corpus size, index store size |
| Mapping and pipeline | Hash/version or saved configuration |
| Ingest workload | Bulk size, concurrency, refresh interval |
| Search workload | Query mix, concurrency, warm-up, and measurement duration |
| Cluster state | Health, relocations, recovery, and node conditions |

Do not record only the best run. Save failed runs, timeouts, and reasons for disqualifying candidates so decisions can be reviewed and reproduced.

## 10. How to Choose a Shard Configuration

Select a configuration in this priority order:

1. Eliminate configurations failing correctness, compatibility, or service constraints.
2. Eliminate configurations missing ingest or search SLOs under mixed workload.
3. Eliminate configurations exhibiting rejections, timeouts, or unstable heap/GC or disk pressure.
4. Compare cost, storage footprint, recovery time, and fault tolerance among remaining candidates.
5. Choose a configuration with headroom for peak load and projected data growth.

Do not assume the configuration with the highest primary shard count is fastest. Nor should you choose the lowest shard count if a single shard grows too large, ingest cannot parallelize, or recovery exceeds RTO.

### Initial Sizing Estimate by Volume

You can use this formula to pick initial candidates:

`Primary shard count ≈ ceil(primary data size / target shard size)`

Illustrative example: if projected primary data is 240 GB and your test target is roughly 30 GB per primary shard, an initial candidate is 8 primary shards. This is strictly a starting point for benchmarking; target shard size must be validated against workload, hardware, recovery time, and version-specific guidance.

If data grows rapidly, project volume across the planning horizon and consider reindex/merge phases as well. An oversized shard can prolong recovery and widen the blast radius if a shard runs into issues.

### Evaluating Against Node Count

Shard copies must fit across eligible nodes without placing a replica on the same node as its primary. Node count affects replica placement, load distribution, and per-node capacity, yet there is no rigid rule that every node must hold a fixed number of shards.

Check zone/rack allocation awareness if the cluster spans multiple failure domains. Ensure every shard copy satisfies availability requirements and does not pile data onto nodes whose disk or CPU is already saturated.

### Detecting Hot Shards

Cluster-wide throughput totals can hide a hot shard. Custom routing, large tenants, skewed partition keys, or documents clustered within a narrow key range can send most traffic to one primary.

Compare document counts, store sizes, indexing/search stats, and node placement per shard. If distribution is skewed, adding more shards may not solve the problem; inspect routing keys, data skew, and request distribution.

## 11. Example Result Interpretation

Suppose measurements show that 2 primary shards give strong ingest throughput, yet p95 search latency exceeds the SLO when aggregations run concurrently. A 4-primary configuration shows slightly lower ingest throughput, but p95/p99 meet targets with zero rejections and balanced shard sizes. An 8-primary configuration yields negligible QPS gains while raising heap and merge overhead.

In this case, 4 primary shards may be the better candidate if cost and storage stay within budget. Next, test 1 and 2 replicas to see whether 2 replicas improve search concurrency under mixed workload without overly hurting ingest. This is an example of reasoning, not real benchmark figures or a universal recommendation for all clusters.

If no configuration meets SLOs, do not blindly keep adding shards. Re-examine queries, mappings, refresh intervals, bulk sizes, hardware, tiers, routing, and capacity. The bottleneck might lie in aggregations, disk, network, or the load-generating application itself.

## 12. Common Benchmarking Mistakes

**Using too small a corpus.** Results become dominated by caches and hide disk, merge, or recovery behavior. Use a corpus of representative scale.

**Changing multiple variables at once.** Changing primaries, replicas, refresh interval, and bulk size in the same run makes it impossible to tell which change drove performance. Vary only the variable under study per round.

**Comparing indices with different mappings.** Different analyzers or field types alter storage size and query cost. Keep mappings identical.

**Measuring while the cluster is recovering or relocating.** These operations consume resources and destabilize measurements. Wait until the cluster reaches steady test state.

**Measuring only search or only ingest.** Production usually runs both concurrently. Mixed workloads are needed to expose resource contention.

**Looking only at average latency.** Averages conceal tail latency. Track p95, p99, and timeouts.

**Adding replicas to fix every bottleneck.** Replicas improve read capacity and fault tolerance, but add storage and replication overhead. Validate with dedicated measurements.

**Re-running against populated indices without controlling IDs.** Bulk requests can turn into updates instead of inserts. Create fresh indices or fresh IDs per round.

**Making final decisions from a single run.** Caches, merges, and background work cause noise. Repeat runs and record variance.

## 13. Lab Completion Checklist

- [ ] Recorded cluster version, topology, hardware resources, and state.
- [ ] Selected a representative corpus and saved mappings, templates, and pipelines.
- [ ] Created candidate indices with varying primary shard counts.
- [ ] Held replicas, refresh interval, and workload constant when comparing primaries.
- [ ] Verified data and shard allocation before measuring.
- [ ] Measured ingest-only, search-only, and mixed workloads.
- [ ] Collected throughput, p50/p95/p99, errors, rejections, node metrics, and shard metrics.
- [ ] Repeated runs and documented test conditions.
- [ ] Tested replica counts separately after selecting candidate primary shard counts.
- [ ] Checked for hot shards, shard sizing, and recovery time.
- [ ] Selected a configuration meeting SLOs, budget, and growth headroom.
- [ ] Saved the results table and selection rationale for reproducibility.

## 14. References

Cross-check APIs, settings, and benchmark tooling with your deployed Elasticsearch version. Recommendations on shard sizes or resource limits should serve only as starting points; measurements on a representative workload are the true basis for sizing decisions.

- [Elasticsearch shard sizing guidance](https://www.elastic.co/guide/en/elasticsearch/reference/current/size-your-shards.html)
- [Elasticsearch index modules and shard settings](https://www.elastic.co/guide/en/elasticsearch/reference/current/index-modules.html)
- [Indexing statistics API](https://www.elastic.co/guide/en/elasticsearch/reference/current/indices-stats.html)
- [Nodes stats API](https://www.elastic.co/guide/en/elasticsearch/reference/current/cluster-nodes-stats.html)
- [Cat shards API](https://www.elastic.co/guide/en/elasticsearch/reference/current/cat-shards.html)
- [Elasticsearch Rally](https://esrally.readthedocs.io/)

Benchmark results should inform index design decisions directly. Choose primary shard counts based on data volume and parallelism needs, choose replicas based on read throughput and availability requirements, and validate both using search, ingest, and mixed workloads under repeatable conditions.
