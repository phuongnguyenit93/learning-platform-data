# Distinguishing fault tolerance, scalability, and search latency in Elasticsearch

Elasticsearch is a distributed document storage and search engine. A cluster can partition data into **primary shards**, create **replica shards**, and distribute copies across multiple **nodes**. This architecture provides the foundation for fault tolerance, increased storage/processing capacity, and query serving. However, **fault tolerance**, **scalability**, and **search latency** are three distinct goals: adding nodes or replicas may help one goal without necessarily improving another.

This lesson belongs to the **Distributed Architecture** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It connects shard/replica mechanics to mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, query optimization, security, backups, and Java/Spring Data Elasticsearch applications. After this lesson, you will be able to:

1. Accurately explain **fault tolerance/availability**, **scalability**, and **search latency**, distinguishing them from data durability and result freshness.
2. Describe the path of a query between the coordinating node and shard copies.
3. Analyze how replicas, primary shards, cluster-manager quorum, failure domains, and spare capacity impact fault tolerance.
4. Choose among vertical scaling, adding data nodes, adding replicas, and redesigning shards when facing storage or QPS pressure.
5. Measure latency using p50/p95/p99, throughput, and saturation, verifying via REST APIs rather than guessing from node counts.

> **Scope:** Examples target Elasticsearch 8.19/9.x in **self-managed** deployments or Elastic Cloud Hosted with equivalent capabilities. In **Elastic Cloud Serverless**, Elastic automatically manages nodes, shards, replicas, and autoscaling; direct shard allocation and node-level configuration tasks in this lesson do not apply in the same way.

## 1. Three non-synonymous attributes

| Attribute | Core question | Common units / criteria | Related architectural measures |
|---|---|---|---|
| **Fault tolerance** and **availability** | When a node, disk, deployment zone, or network link fails, can the app keep reading/writing? | Request success rate, uptime, RTO, RPO, recovery time, tolerated failure domains | Replicas on separate nodes/zones, master quorum, multi-endpoint routing, spare capacity, snapshots |
| **Scalability** | As data or request volume grows, can capacity scale while meeting requirements? | QPS/RPS, indexing throughput, storage capacity, concurrent requests, cost per unit of load | Adding data nodes, sizing shards appropriately, replicas for read capacity, upgrading CPU/RAM/SSD |
| **Search latency** | How long does a search request take from start to response? | Milliseconds, **p50/p95/p99**, timeout rate; alongside measured load | Optimizing Query DSL/mappings, caches, shard layout, CPU, I/O, reducing fan-out and contention |

**Three classic observations:**

- A **3-node cluster with full replicas and `green` health** can survive one node loss if quorum, copy placement, and resources are configured properly; yet a heavy aggregation can still suffer **high p99**.
- A cluster with **many nodes** but only **1 primary shard and 0 replicas** does not automatically gain fault tolerance or horizontal scalability for that index's workload.
- A query running in **30 ms** on a single lab node will still fail completely when that node crashes. Low latency does not prove availability.

Also distinguish two frequently confused concepts:

- **Durability:** whether written data survives failures. Replicas help recover after losing a node, yet accidental deletes or bad writes still replicate to replicas. Therefore **replicas do not replace snapshots/backups**.
- **Freshness:** time from when a document is written until search queries see it. Elasticsearch is a *near-real-time search* engine; waiting for **refresh** is not **search query execution latency**. Measure these two quantities separately.

## 2. Architectural foundations: cluster, node, primary, and replica

### 2.1. How is an index partitioned and replicated?

A logical **index** is divided into one or more **primary shards**. Each document routes to **one** logical primary shard. Each primary can have zero, one, or more **replicas** storing copies of that same logical shard's data.

Example index with **3 primary shards** and **1 replica per primary**:

```text
                     INDEX: learning_articles
                 3 primaries, 1 replica per primary

                 Logical shard 0: [P0] [R0]
                 Logical shard 1: [P1] [R1]
                 Logical shard 2: [P2] [R2]

   Node A / AZ-1          Node B / AZ-2          Node C / AZ-3
   +---------------+      +---------------+      +---------------+
   | P0            |      | R0            |      | P1            |
   | R1            |      | P2            |      | R2            |
   +---------------+      +---------------+      +---------------+

   P = primary copy; R = replica copy; AZ = availability zone
   Copies of the same shard number live on different nodes.
```

Expected shard copy count:

\[
\text{Shard copies} = P \times (1 + R)
\]

where \(P\) is the index's primary shard count and \(R\) is replicas **per primary**. For instance, \(3\times(1+1)=6\) shard copies; this counts **configured logical copies**, without guaranteeing all have allocated successfully on the live cluster.

**Primary shard count** defines initial data partitioning and cannot be arbitrarily raised via standard `index.number_of_shards` updates after index creation. To change data partitioning later, review **split/shrink/reindex and alias cutover** workflows per API preconditions. **Replica count** is a dynamic setting: `index.number_of_replicas` can be adjusted within resource limits and allocation constraints.

### 2.2. Node roles differ

| Role | Responsibility | Connection to the three attributes |
|---|---|---|
| **Data node** | Stores shards and executes indexing/search/aggregations on shards | Supplies storage, CPU/I/O, and placement for fault-tolerant copies |
| **Master-eligible node** | Participates in master election and cluster state publication | Determines whether the cluster keeps coordinating when nodes fail |
| **Elected master** | Coordinates cluster state, shard allocation, and metadata updates | If the master fails, the cluster must re-elect one successfully |
| **Coordinating node** | Receives requests, dispatches to shard copies, merges results | Can impact latency, CPU/memory, and network load during merging |
| **Ingest node** | Runs ingest pipelines before indexing | Affects ingest throughput and write latency; does not replace replicas |

A single node can hold **multiple roles**, including data, master-eligible, and coordinating simultaneously. Not every cluster needs dedicated coordinating-only nodes. In production design, base role separation on cluster size and workload profile.

## 3. Fault tolerance: having copies is necessary, not sufficient

### 3.1. When a data node fails

In the diagram above, suppose **Node B** stops working:

1. The cluster detects the node loss and sees shard copies on B are no longer serving.
2. `R0` is lost while `P0` on A survives; `P2` is lost while `R2` on C survives and can be **promoted to primary**.
3. Provided the cluster retains **master quorum** and clients reach healthy nodes, data with surviving copies can continue serving after the cluster updates state.
4. Temporarily the cluster may turn **yellow** due to missing replicas. Elasticsearch attempts to create replacement copies on eligible nodes if storage and allocation rules permit.

This represents **single-node fault tolerance in a specific configuration**, not a guarantee that every in-flight request succeeds cleanly during failover. Active requests may error or need retries; remaining capacity also drops by Node B's lost CPU, RAM, and I/O.

Health colors and what they confirm:

| Color | Shard allocation status | What it **cannot** prove |
|---|---|---|
| **Green** | All primary and replica shards are allocated | Does not prove HA if all nodes share one failure domain; does not prove low latency or backups |
| **Yellow** | All primaries are allocated, but some replicas are unassigned | Does not mean all queries fail; the index can still be searched, with reduced redundancy |
| **Red** | At least one primary shard is unassigned | Does not necessarily mean *every* index is down, yet part of the data may be inaccessible |

For example, **one node + one replica**: primaries can operate, yet replicas cannot sit on the same node as their primaries, leaving the index **yellow**. Setting replicas to 0 turns the index green, **at the cost of losing node fault tolerance**. Never lower replicas in production merely to achieve green health.

### 3.2. Master quorum: an independent condition from data replicas

Elasticsearch uses a **voting configuration** to elect the elected master and commit cluster state changes; decisions require a **majority** of votes. Surviving data copies are not enough for normal cluster operation if the cluster cannot elect a master.

Per Elastic guidance, an HA cluster needs **at least three master-eligible nodes**, of which **at least two are not voting-only**. With 3 voting nodes, 2 surviving nodes keep quorum; a cluster with only 2 master-eligible nodes cannot guarantee continued coordination if one fails. A voting-only node can act as the third tie-breaker voter, though it cannot itself become elected master.

Therefore, when assessing fault tolerance, evaluate **simultaneously**:

1. Are there copies of **every** logical shard across separate nodes/failure domains?
2. Is there sufficient **master quorum** to coordinate the cluster after failure?
3. Do clients have redundant connection paths (load balancer or multiple endpoints) plus sensible timeouts/retries?
4. Do surviving nodes have enough CPU/RAM/disk/network headroom to serve traffic *and* run recovery?
5. Do snapshots exist to recover from logic bugs, accidental deletes, ransomware, or total copy loss?

### 3.3. Node fault tolerance does not imply zone fault tolerance

A **failure domain** is any boundary that can fail together: a physical host, rack, availability zone, region, or shared network/power domain. Two shard copies on two separate VMs running on the same physical hypervisor can still fail together if that host goes down.

In **self-managed** clusters, use **shard allocation awareness** with zone/rack attributes to spread primaries and replicas across failure domains. Elastic Cloud Hosted/Enterprise manages awareness through deployment zone configurations rather than applying identical self-managed node attributes. Surviving loss of **an entire zone** also requires proper placement of master voters, spare capacity, networking, and traffic routing.

**Replicas are not snapshots:** application bugs that delete an index, overwrite documents wrongly, or issue erroneous API deletes affect the cluster regardless of replicas. Periodic snapshots and **tested restores** form a separate recovery layer. Never assume a replica-backed setup guarantees **RPO=0, RTO=0**; verify those against design and failure tests.

## 4. Scalability: growing data, query volume, and ingest

### 4.1. Vertical vs. horizontal scaling

**Vertical scaling (scale up):** increasing CPU, RAM, disk, or I/O capacity on individual nodes. Advantage: avoids increasing shard count and can relieve contention on existing nodes. Limits: single-machine hardware ceilings, cost, and upgrade disruption.

**Horizontal scaling (scale out):** adding data nodes to distribute shard copies and workload across more machines. This is central to Elasticsearch, yet **adding nodes does not automatically let an index use more CPU** if primary/replica counts or allocation rules prevent data from spreading onto new nodes.

| Primary bottleneck | Changes to consider | Expected benefit | Trade-offs / conditions |
|---|---|---|---|
| Data growing, disk filling | Add data nodes, ILM/retention, adjust index/shard design | More storage, better shard spread | Needs enough shards to balance; recovery/rebalancing uses network and I/O |
| Concurrent queries rising, high CPU | Add replicas on separate nodes, add data nodes | More **shard copies** serving searches in parallel | Extra copy storage, higher ingest/refresh/cache cost |
| Single query too slow | Optimize DSL/mappings, cut involved shards, boost CPU/I/O/cache or change data model | Less work per query | More replicas **do not guarantee** faster single queries |
| Low ingest throughput | Tune bulk sizes, pipelines, refresh, primary spread, hardware | Faster indexing | Replicas also process writes; oversized bulk requests add pressure |
| Too many small shards | Consolidation, rollover/ILM, shrink/reindex where appropriate | Lower metadata, heap, and search fan-out overhead | Requires index lifecycle planning |
| Shards too large and slow to move | Adjust design for new indices, rollover, split/reindex where supported | Faster recovery and better data balance | Too many shards add overhead; benchmark on real data |

### 4.2. What do primary shards and replicas each solve?

Suppose an index has **1 primary**:

```text
Case A: 1 data node
Node A: [P0]                         => 1 copy

Case B: 3 data nodes, still 1 primary, 0 replicas
Node A: [P0]   Node B: [ ]   Node C: [ ]
                                     => 1 copy, new nodes get no shard

Case C: 3 data nodes, 1 primary + 2 replicas
Node A: [P0]   Node B: [R0]  Node C: [R0]
                                     => 3 copies serving reads, with redundancy
```

In Case C, **different** search requests can be routed to different shard copies, increasing **concurrent read throughput** if resources suffice. However, **a normal search request picks just one copy per logical shard**; it does not search all three copies and combine results. Adding replicas does not triple the speed of **one** query. In fact, excessive replicas can hurt performance by competing for CPU, heap, page cache, and disk.

If an index has multiple primary shards, one search can execute across shards in parallel; this brings parallelism opportunities while raising **fan-out**, coordinator overhead, network traffic, search thread pool usage, and heap consumption. Each shard typically executes a search task on a thread; over-sharding can **reduce throughput and worsen latency**.

**Rule:** pick primary shard count based on **data size, growth pattern, query distribution, and recovery time**; pick replica count based on **fault tolerance and read capacity targets**. No universal `nodes = shards` formula fits every workload.

### 4.3. Scalability is measured under rising load

A system scales well when adding resources raises processing capacity **at an acceptable latency**. Benchmark across load steps—e.g., 20, 50, 100, 200 requests/second—and measure p95/p99 under consistent cache hit rates, query mix, index size, and concurrent ingest.

If adding nodes increases throughput by only 10% while p99 spikes, the bottleneck lies elsewhere: coordinator, hot shard, storage, network, aggregations, scripts, fan-out, client connections, or caches. Looking only at node count and average CPU misses these bottlenecks.

## 5. How does search latency form?

### 5.1. Path of a Search API request

```text
Client (Java / Spring Boot / Kibana)
        |
        | HTTP request + TLS + network
        v
Coordinating node
        |
        | Pick one eligible copy of each logical shard
        +----------+----------+----------+
        v          v          v
     Shard 0    Shard 1    Shard 2
       query      query      query
        |          |          |
        +----------+----------+
        |    reduce / merge top hits, aggregations
        v
   Fetch phase (retrieve _source / fields when needed)
        |
        v
Coordinating node returns response to client
```

In standard searches, the coordinator scatters the **query phase** to required shards, merges results, and runs the **fetch phase** on shards holding winning hits. Settings and query types may introduce extra stages or optimizations; this diagram captures **scatter/gather**, not an exhaustive map of every API. For aggregations, the coordinator also reduces/merges buckets across shards.

Response time can be conceptualized as:

\[
T_{\text{client}} \approx T_{\text{network/TLS}} +
T_{\text{coordination}} + T_{\text{shard work}} +
T_{\text{fetch/reduce}} + T_{\text{transfer}}
\]

**Shard work** happens concurrently across nodes and depends on the slowest shard and concurrency limits, so never simply sum all shard execution times or treat this formula as an exact measurement equation.

### 5.2. Search latency, throughput, and queueing

| Metric | Practical definition | Meaning |
|---|---|---|
| **End-to-end latency** | Duration measured by the app from sending a request to receiving the full response (or defined completion) | Captures client, network, TLS, retries, and server experience |
| **`took`** in `_search` | Milliseconds reported by the server for executing the search | Useful for server-side Elasticsearch diagnostics; excludes full network and client processing |
| **p50/p95/p99** | Latency percentiles at 50%, 95%, and 99% of requests | p95=200ms means ~95% of sampled requests finished within ≤200ms, **not** an average of 200ms |
| **Throughput/QPS** | Queries/requests served per second | Measures load capacity; must be evaluated alongside latency distribution and errors |
| **Concurrency** | Requests executing simultaneously | Rising concurrency can trigger queueing and degrade p99 |
| **Timeout/error/rejection rate** | Fraction of requests failing or rejected | Low latency on **successful** requests can mislead if failed requests are ignored |

**Special warning:** do not exclude timed-out, dropped, or retried requests from SLO reporting without explicitly defining how they are handled. A dashboard plotting p95 only for HTTP 200 responses can look green even while users continuously hit errors.

### 5.3. Why can a query be slow?

1. **Expensive queries:** leading wildcards, many clauses, scripts, high-cardinality aggregations, nested joins, large-scale kNN vector searches, or fetching huge hit counts.
2. **Poor mappings/analyzers:** querying wrong field types, missing `keyword` fields for filtering/aggregations, running scripts instead of precomputing fields.
3. **Suboptimal sharding:** too many tiny shards adding overhead, or oversized/hot shards dragging down critical work.
4. **CPU, heap, GC, filesystem cache, disk I/O:** hot shards missing page cache, slow disks, memory pressure, background merges.
5. **High concurrency:** full search thread pools and queues, heavy coordinator merging, resource contention from concurrent ingest/refresh.
6. **Network and topology:** distant coordinators, data nodes, and clients; node failures rerouting traffic or shard recovery adding load.
7. **Query configuration:** oversized `size`, deep `from/size` pagination, querying unnecessary indices, loading heavy `_source`, failing to use filters efficiently.

Adding replicas can distribute load across multiple queries, yet cannot fix CPU-heavy Query DSL or oversized hits. Conversely, tuning mappings and queries can slash latency without adding a single node.

### 5.4. Caching and adaptive replica selection

Elasticsearch employs multiple cache layers: the OS **filesystem cache**, **query cache**, **request cache**, and related mechanisms. Repeating a query against warmed caches can be dramatically faster than the first cold run. Benchmarks must separate **cold cache** from **warm cache**.

By default, Elasticsearch uses **adaptive replica selection** to pick eligible shard copies based on past latency, query service times, node queues, and allocation awareness rules. This reduces search latency when better copy choices exist, though **it never replaces capacity planning, cache sizing, or query optimization**.

Useful parameters to explore:

- `preference` in the Search API steers shard copy ordering, helpful for cache affinity by user/session; avoid accidentally creating hot spots with it.
- `max_concurrent_shard_requests` caps parallel shard requests per node for a single search; tune via benchmarks, as values too high or too low can hurt results.
- `_search` with `profile: true` breaks down shard-level Query DSL execution, yet **the Profile API adds overhead** and excludes full network, queue, fetch, and coordinator costs; never treat profile timings as production latency baselines.

## 6. Analyzing trade-off scenarios

### Scenario A — "We have replicas, so why is p99 still high?"

A cluster has 3 data nodes, 1 replica per primary, and `green` health. Search p99 spikes when running high-bucket `terms` aggregations.

**Explanation:** replicas improve shard copy availability and share query concurrency, yet **aggregation complexity** and coordinator reduction remain. Measure query execution, hit shard count, thread pools, heap, CPU, I/O, and aggregation structure. Effective fixes may include filtering earlier, reducing cardinality/buckets, updating mappings or index design, and re-benchmarking.

### Scenario B — "We added three nodes, yet the index is still slow"

An index has 1 primary and 0 replicas, and search traffic concentrates on it. Adding nodes does not automatically split one logical shard across nodes as multiple primaries. The cluster gained hardware, yet **the index remains confined to one data node**.

**Explanation:** to raise read concurrency, add replicas on appropriate nodes; to partition data across more primaries, plan split/reindex/lifecycle steps. First determine whether single queries are slow due to shard size or due to high query concurrency.

### Scenario C — "We have two nodes and one replica; if one fails, is it HA?"

Primary and replica sit on two different data nodes. For **data**, one copy survives losing a node. Yet with only **two master-eligible nodes**, quorum is lost if one node goes down. If clients only connect to the failed node, all requests fail anyway even though the survivor holds the shard.

**Explanation:** HA is an **end-to-end property** spanning data copies, master coordination, networking/load balancing, and post-failure capacity. A minimal layout with two data nodes plus a third voting-only node can solve the quorum piece, depending on design and resources.

### Scenario D — "The cluster just lost a node and p99 spiked"

Before the outage, the cluster served 100 QPS with stable p95. When one node fails, surviving shard copies keep serving reads, yet all traffic concentrates onto fewer CPUs while recovery consumes disk and network. Thus **availability holds**, while **latency rises** and spare throughput shrinks.

**Explanation:** do not benchmark only in full-node steady state; benchmark **degraded mode** after losing one failure domain and provision enough headroom to hold SLOs during recovery.

### Scenario E — "Document indexed, yet search doesn't see it yet"

The index call succeeded, yet an immediate `_search` misses the new document. This is typically **pending refresh**, distinct from slow `_search` execution time.

**Explanation:** use `refresh=wait_for` when business logic truly needs read-after-write search visibility, or design appropriate refresh-wait workflows. Avoid calling `_refresh` on every document in production due to resource cost; tuning `refresh_interval` trades ingest throughput against data freshness.

## 7. Hands-on with Elasticsearch REST APIs

Lab goal: **inspect shard/replica setup**, measure key search metrics, and learn each metric's boundaries. Commands use **Kibana Dev Tools → Console** with an account permitted to create indices, write data, and inspect cluster state. Create a dedicated index named `da_arch_lab`; **do not stop nodes, delete non-lab indices, or modify cluster-wide settings** in this exercise.

### Step 1 — Create an illustrative index

```http
PUT /da_arch_lab
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "published_at": { "type": "date" }
    }
  }
}
```

This configuration is for **observing allocation**, not a universal default recommendation of 3 primaries. In a single-data-node lab, health is typically **`yellow`** because replicas cannot sit on the same node as their primaries. With three data nodes, health can reach `green` if resources and allocation conditions align.

### Step 2 — Index sample documents

```http
PUT /da_arch_lab/_doc/1?refresh=wait_for
{
  "title": "Elasticsearch distributed document storage",
  "category": "architecture",
  "published_at": "2026-11-29"
}

PUT /da_arch_lab/_doc/2?refresh=wait_for
{
  "title": "Full-text search and relevance scoring",
  "category": "search",
  "published_at": "2026-11-29"
}

PUT /da_arch_lab/_doc/3?refresh=wait_for
{
  "title": "Aggregations and data analytics",
  "category": "analytics",
  "published_at": "2026-11-29"
}
```

`refresh=wait_for` ensures documents appear in the next refresh before moving on to search. This keeps the lab deterministic; for high-volume ingest pipelines, benchmark refresh costs and policies separately.

### Step 3 — Observe fault tolerance and shard placement

```http
GET /_cluster/health/da_arch_lab?level=shards
GET /da_arch_lab/_settings?filter_path=*.settings.index.number_of_shards,*.settings.index.number_of_replicas
GET /_cat/shards/da_arch_lab?v=true&h=index,shard,prirep,state,node
GET /_cat/nodes?v=true&h=name,roles,cpu,heap.percent
```

Note down:

- The cluster's `number_of_nodes` and the index's `green`/`yellow`/`red` state.
- Each shard has one primary (`p`) row and one replica (`r`) row in CAT shards when displayed fully; replicas may show `UNASSIGNED`.
- With multiple nodes, do the primary and replica of the **same shard ID** reside on different nodes?
- Reviewing node roles, does the cluster have master quorum matching desired HA?

An illustrative outcome for **3 primaries, 1 replica** on a single-node cluster is 3 primaries `STARTED` and 3 replicas `UNASSIGNED`. This is an example, not a guaranteed outcome across every cluster.

For unassigned replicas, this API explains allocation decisions (if permitted):

```http
POST /_cluster/allocation/explain
{
  "index": "da_arch_lab",
  "shard": 0,
  "primary": false
}
```

If replica shard 0 has already been allocated, this request no longer applies to an unassigned state; use it only when the state actually exists. Never "fix" allocation errors by disabling allocation awareness.

### Step 4 — Observe a search query

```http
GET /da_arch_lab/_search
{
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  },
  "track_total_hits": true,
  "size": 10
}
```

Expect document 1 to match "Elasticsearch". Inspect `took`, `timed_out`, `_shards.total`, `_shards.successful`, `_shards.failed`, and `hits.hits`. Search runs on **one eligible copy per relevant logical shard**, never duplicating hits because of replicas.

Try an aggregation to compare workload behavior:

```http
GET /da_arch_lab/_search
{
  "size": 0,
  "query": {
    "match_all": {}
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
```

Expect three buckets—`architecture`, `search`, `analytics`—with one document each. Using `size=0` omits hit payloads while still executing aggregations. With tiny datasets, `took` is minimal and cannot support production performance conclusions.

### Step 5 — Collect operational metrics related to latency

```http
GET /_nodes/stats/indices,thread_pool?filter_path=nodes.*.name,nodes.*.indices.search.*,nodes.*.thread_pool.search.*
GET /da_arch_lab/_stats?filter_path=indices.*.primaries.search.*,indices.*.primaries.store.size_in_bytes
GET /_cluster/health?filter_path=status,number_of_nodes,active_shards,unassigned_shards,relocating_shards,initializing_shards
```

Observe these metric groups:

| Metric | Question it answers |
|---|---|
| `indices.search.query_total` and `query_time_in_millis` | Cumulative query phase count and execution time on nodes/shards |
| `thread_pool.search.active`, `queue`, `rejected` | Is there contention from concurrent queries or queueing? |
| `_shards.failed`, `timed_out` in search responses | Are queries timing out or partially failing? |
| `_cluster/health`: `relocating_shards`, `initializing_shards` | Is the cluster recovering/rebalancing and consuming extra resources? |
| `took` of each `_search` | Server-side execution time of a specific request |
| End-to-end latency measured from Java/app/load generator | End-user experience including network and client overhead |

`query_time_in_millis` is a **cumulative counter**, not single-request latency, and cannot yield p95/p99. Computing p95/p99 requires collecting **individual request observations** at the app/proxy layer or load generator and calculating percentiles over time windows. Counters also reset on node restarts; handle resets properly when computing rates.

### Step 6 — Compare replica settings in a controlled way

**Lab-only option**: test changing replicas on `da_arch_lab`:

```http
PUT /da_arch_lab/_settings
{
  "index": {
    "number_of_replicas": 0
  }
}

GET /_cluster/health/da_arch_lab
GET /_cat/shards/da_arch_lab?v=true
```

On a single-node cluster, index health can change from `yellow` to `green` because no replicas remain to allocate. This **does not** make the configuration more fault-tolerant—in fact, the index now has zero standby copies for its primaries. To restore replicas in the lab:

```http
PUT /da_arch_lab/_settings
{
  "index": {
    "number_of_replicas": 1
  }
}
```

Never treat replica adjustments as a generic "speed button" in production. When benchmarking throughput, hold **data node count, hardware, dataset, query workload, and ingest rate constant**, while monitoring CPU, page cache, disk, queues, and p95/p99.

### Step 7 — Clean up lab data when done

```http
DELETE /da_arch_lab
```

This deletes the index and its data; run it only against lab resources you created.

## 8. Designing measurements to separate the three goals

A benchmark can prove **higher throughput** without proving **fault tolerance** or **lower single-query latency**. Test each goal independently.

| Experiment | Held constant | Key metrics | Valid conclusion |
|---|---|---|---|
| **Single data-node failure** | Data, workload, client routing, HA target | Error rate, outage duration, shard states, quorum, RTO/RPO | Fault tolerance under the **tested failure**, not a guarantee for every failure mode |
| **Read scaling** | Query mix, data, latency target, user/connection count | Max QPS under p95/p99 and error thresholds | Read capacity improved up to the measured ceiling |
| **Single-query latency** | Query, mapping, data, cache state, concurrency | End-to-end p50/p95/p99 + `took` | Whether the optimization reduced response time under comparable conditions |
| **Storage scaling** | Data growth rate, retention policy, index sizing | Disk usage, shard size, recovery time, heap | Whether data distributes and grows sustainably |
| **Degraded-mode capacity** | QPS, query types, initial cluster and remaining hardware | p95/p99, timeouts, rejections, error rate, recovery time | Whether SLOs hold in **degraded mode** |

### 8.1. Example SLO definition

A Spring Boot lesson-search application has illustrative targets:

- **Availability:** at least 99.9% of search requests succeed within the evaluation window.
- **Search latency:** p95 end-to-end latency for common search queries ≤ 250 ms at a target load of 100 RPS.
- **Data freshness:** 99% of newly written documents appear in search within ≤ 5 seconds.
- **Fault tolerance:** after losing one data node or one AZ within design scope, reads continue meeting targets.

**These numbers are hypothetical SLOs for practice**, not Elasticsearch performance guarantees. Availability, latency, freshness, and degraded-mode resilience are **four distinct checks**. Real SLOs must also specify request types, warm/cold cache mix, network regions, timeouts, dataset size, error handling, and measurement windows.

### 8.2. Fair benchmarking process

1. **Define the workload:** ratio of `match`/`term`/aggregations/kNN vector queries, `size`, filters, queried index count, concurrent indexing rate, query repetition rate.
2. **Hold comparison conditions constant:** same documents and mappings, same data growth, same load generator, same client connection count, eliminating external noise.
3. **Measure baseline:** end-to-end p50/p95/p99, `took`, QPS, errors/timeouts, CPU, heap/GC, filesystem cache, disk I/O, network, search thread pool.
4. **Change one variable intentionally:** add data nodes, raise replicas, alter shard strategy, or tune DSL; record the change and hypothesis.
5. **Wait for allocation/recovery to settle:** never compare a warm steady cluster against one actively relocating shards without noting state.
6. **Repeat across runs:** test both cold and warm caches, low/high load, and expected peak traffic; compare identical percentiles over consistent windows.
7. **Run failure drills** in isolated staging: verify quorum and client failover, observe post-failure latency and recovery. Never intentionally disrupt production for experiments.

Elastic provides [Elasticsearch Rally](https://esrally.readthedocs.io/en/stable/) for reproducible benchmarking with defined tracks and workloads. Alongside Rally metrics, Java/Spring Boot apps should still emit their own telemetry measuring **end-to-end latency**, errors, and retries from the user's perspective.

## 9. Architectural decisions driven by observed symptoms

| Observation | What to check first | Well-grounded action |
|---|---|---|
| Cluster yellow on one node | Are unassigned replicas solely due to lacking nodes? | Scale out deployment for spare nodes; use `replica=0` only in non-HA labs |
| After data node loss, queries work but run slow | Is quorum healthy? What are recovery, CPU/disk/queue stats? | Maintain headroom and load balance; benchmark p95/p99 in degraded mode |
| Added nodes yet CPU stays concentrated on one node | How many primaries/replicas exist? Is there a hot shard/skewed routing? | Check shard layout, replica/read spread, or planned split/reindex |
| High p99 with normal p50 | Queueing, GC, I/O spikes, slow shards, cold caches, heavy aggregations | Profile tail latency and hot shards, tune queries/mappings, cut contention |
| Fast ingest yet search misses new documents | What are `refresh_interval` and refresh behavior? | Define a separate freshness SLO; use `refresh=wait_for` selectively |
| Search throughput did not rise after adding replicas | Do data nodes have spare capacity? Are queries hitting replicas? | Measure QPS, CPU/page cache, and shard routing; don't rely on replica count alone |
| Green cluster yet losing one AZ stops service | Are replicas in the same failure domain? Are master votes spread? Is the gateway redundant? | Design zone awareness, quorum, client routing, and capacity per failure domain |
| Adding primaries worsened latency | Shard count, coordinator/search thread pool overhead, shard size | Re-evaluate sizing and index lifecycle; reduce fan-out if warranted |

## 10. Comprehension check questions

**Question 1.** An index has 2 primaries and 1 replica per primary. How many shard copies are configured? With only one data node, what health state is expected?  
*Answer:* \(2 \times (1+1)=4\) copies; the two replicas cannot sit on the same node as their primaries, so the index is typically **yellow** if both primaries are active.

**Question 2.** An index has one primary and two replicas across three nodes. Does a normal search query run on all three shard copies and combine results?  
*Answer:* No; Elasticsearch normally selects **one eligible copy** per logical shard for each request. Different requests can go to different copies.

**Question 3.** Why does `green` cluster health not prove fault tolerance against losing an availability zone?  
*Answer:* Green only confirms shards are allocated; it does not verify that primaries and replicas reside in **independent failure domains**, nor that master quorum, gateways, and spare capacity remain adequate after losing a zone.

**Question 4.** Why can adding replicas raise search throughput without lowering single-query search latency?  
*Answer:* Replicas supply extra copies to serve **more concurrent requests**, whereas a single request still hits only one copy per logical shard; query cost, fan-out, and coordinator work still govern single-query latency.

**Question 5.** When p95 search latency is 100 ms yet users report new documents are not immediately visible, what should you investigate?  
*Answer:* **Refresh/freshness** and the indexing pipeline, before concluding search execution latency is broken.

**Question 6.** A cluster has two data nodes holding primaries/replicas but only two master-eligible nodes. Why is HA not guaranteed upon losing one node?  
*Answer:* Master election can lose **quorum**, even though a data copy survives. Voting configurations must be designed for fault tolerance.

**Question 7.** A benchmark scales from 50 to 200 QPS; p99 jumps 5× and search queues grow. Can you declare scaling successful just because requests/second rose?  
*Answer:* Not yet. Evaluate **latency SLOs, error/timeout rates, rejections**, and sustainability at target load; throughput alone is insufficient.

## 11. Official references

1. [Elasticsearch distributed architecture — cluster, node, shard](https://www.elastic.co/docs/deploy-manage/distributed-architecture).
2. [Shard allocation, relocation, and recovery](https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-allocation-relocation-recovery).
3. [Shard allocation awareness by rack/zone](https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-allocation-relocation-recovery/shard-allocation-awareness).
4. [Quorum and voting configuration of master-eligible nodes](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation/modules-discovery-voting).
5. [Resilience in small clusters](https://www.elastic.co/docs/deploy-manage/production-guidance/availability-and-resilience/resilience-in-small-clusters) and [Resilience in larger clusters](https://www.elastic.co/docs/deploy-manage/production-guidance/availability-and-resilience/resilience-in-larger-clusters).
6. [Design for resilience](https://www.elastic.co/docs/deploy-manage/production-guidance/availability-and-resilience).
7. [Node roles and coordinating nodes](https://www.elastic.co/docs/deploy-manage/distributed-architecture/clusters-nodes-shards/node-roles).
8. [Search shard routing and adaptive replica selection](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-shard-routing).
9. [Tune for search speed: cache, replicas, throughput, latency](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/search-speed).
10. [Size your shards](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/size-shards).
11. [General index settings — refresh interval](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules).
12. [Search API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-search), [Cluster health API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-health), and [Nodes stats API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-nodes-stats).
13. [Search Profile API](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile) and [Search slow log](https://www.elastic.co/docs/reference/elasticsearch/index-settings/slow-log).

Self-managed node/shard/quorum guidelines should not be applied blindly to Elasticsearch **Serverless**, where Elastic manages allocation and autoscaling automatically; always check documentation for your cluster's exact version and deployment model.
