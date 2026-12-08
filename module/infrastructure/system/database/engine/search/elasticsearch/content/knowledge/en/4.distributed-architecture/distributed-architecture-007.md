# Impact of shard count, replica count, and data distribution on Elasticsearch

## Lesson objectives

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Elasticsearch is used for indexing, full-text search, and document analytics, while supporting Query DSL, relevance scoring, aggregations, vector search, and Java/Spring Data Elasticsearch integration. These capabilities do not operate on a single monolithic store: Elasticsearch distributes data into **shards** and places copies across cluster **nodes**.

This lesson belongs to the **Distributed Architecture** chapter and answers the question: **how do primary shard count, replica count, and data distribution affect performance, availability, storage capacity, and operational cost?**

After this lesson, you will be able to:

- Explain the relationships among an index, primary shard, replica shard, node, and **failure domain**.
- Calculate shard copy counts and estimate storage capacity when adding replicas.
- Analyze why **too few shards, too many shards, or skewed shard load** can all slow a system down.
- Distinguish the effects of replicas on **availability** versus **query serving capacity**, and understand why replicas do not replace snapshots.
- Read shard placement information, recognize *green/yellow/red* cluster states, and diagnose unassigned shards.
- Plan testing, tuning, and index redesigns without relying on a universal "optimal shard number" for every system.

> **Main idea:** Primary shard count determines how data is partitioned into processing units; replicas create additional copies of each primary shard; how Elasticsearch places those copies governs fault tolerance, resource usage, and load balance.

## 1. Components in a cluster

An Elasticsearch **cluster** comprises multiple **nodes**. Nodes can handle storing and processing data (*data nodes*), cluster coordination (*master-eligible nodes*), ingest processing, or multiple roles combined, depending on configuration.

An **index** is a collection of documents sharing a mapping and settings. An index is divided into **primary shards**. Each primary shard is an independent Lucene index holding a subset of documents. For each primary shard, Elasticsearch can maintain **0, 1, or more replica shards**; replicas store copies of the corresponding primary's data.

Concepts to keep clearly separated:

| Term | Meaning | Common misconception |
|---|---|---|
| Index | Logical namespace holding documents, mappings, and settings | An index does not necessarily reside on a single node |
| Primary shard | Original data partition of an index at the Elasticsearch level | "Primary" does not mean one node holds all data |
| Replica shard | Copy of **one** primary shard | A replica is not a separate copy holding **all** documents of the whole index, unless the index has only one primary |
| Shard copy | Either a primary or a replica of the same shard ID | More copies increase storage, not logical document count |
| Data node | Node with the role of storing shards | One node usually holds many shards from many indices |
| Coordinating node | Node receiving requests, routing queries, and merging results | Every node can coordinate requests; it does not necessarily store shards |
| Allocation / relocation | Assigning or moving shard copies across nodes | Moving shards uses network and I/O and can affect performance |
| Recovery | Restoring or copying shard data back to a ready state | Recovery duration depends on data volume, network, disk, and cluster load |

For example: an index with **3 primary shards** and **1 replica per primary** requires the cluster to place **6 shard copies** in total. Each document belongs to exactly one primary shard; copies of that document exist inside the corresponding replicas.

### 1.1. Primaries, replicas, and roles during node failures

Documents are assigned to a primary shard via **routing**. On writes, the primary executes the operation and coordinates replication to participating replicas according to Elasticsearch's replication and state-control mechanisms. When a node holding a primary becomes unavailable, the system can **promote** an eligible replica to become the new primary.

Elasticsearch must not be thought of as executing a single ACID transaction across all shards of an index. Whether a write is acknowledged, when the document appears in `_search` after refresh, and whether all serving copies are updated are separate concepts.

A replica is normally **never placed on the same node as its primary**. Therefore, to allocate all replicas of an index, you generally need at least:

```text
eligible data nodes >= number_of_replicas + 1
```

Node count is **necessary, not sufficient**: shard placement also depends on disk space, node roles, tiers, allocation rules, awareness, and resource health.

## 2. Quantitative model: shard copies, storage, and distribution

Let:

- `P`: number of **primary shards** in an index.
- `R`: number of **replicas per primary** (`number_of_replicas`).
- `N`: number of data nodes eligible to receive shards of the index.
- `D`: total indexed data size across **primary shards** (measured on disk; distinct from raw JSON size).

Then:

```text
Primary shards       = P
Replica shards       = P × R
Total shard copies   = P × (R + 1)
Shard copy storage   ≈ D × (R + 1)
Avg copies per node  ≈ P × (R + 1) / N
```

These are design estimates, **not exact operational storage formulas**. Actual total disk usage is also affected by translogs, segment merges, metadata, index structures, documents marked deleted, snapshot caches (if any), and disk headroom needed for recovery.

### 2.1. Storage capacity example

Suppose total primary data of an index is **180 GiB**, distributed fairly evenly across 6 primary shards.

| Primaries `P` | Replicas `R` | Total copies | Estimated shard size | Approx. total copy storage |
|---:|---:|---:|---:|---:|
| 6 | 0 | 6 | 30 GiB | 180 GiB |
| 6 | 1 | 12 | 30 GiB | 360 GiB |
| 6 | 2 | 18 | 30 GiB | 540 GiB |
| 3 | 1 | 6 | 60 GiB | 360 GiB |
| 12 | 1 | 24 | 15 GiB | 360 GiB |

The table illustrates:

1. **Increasing replicas** scales shard copy count and storage roughly by `R + 1`.
2. **Changing primary count** (for the same dataset) changes *each shard's size and the number of processing units*, without duplicating logical data.
3. A cluster with 360 GiB of copy data **cannot** be considered safe if total disk capacity is also 360 GiB: operational overhead, disk watermarks, merges, rebalancing, and single-node-loss recovery all require extra space.
4. A 30 GiB/shard average does not guarantee every real shard is 30 GiB; under skewed distribution, one shard can be much larger.

**Do not treat any shard size as an "absolute rule."** Operational guidance often uses *tens of GiB* as a starting point to benchmark common workloads, yet the right target depends on data type, hardware, queries, growth rate, update volume, latency limits, and recovery needs.

### 2.2. Illustration placing 3 primaries, 1 replica across 3 nodes

Let `P0`, `P1`, `P2` be primary shards and `R0`, `R1`, `R2` be replicas for each shard ID.

| Data node | Placed shard copies |
|---|---|
| Node A | P0, R2 |
| Node B | P1, R0 |
| Node C | P2, R1 |

```mermaid
flowchart TB
    IDX["Index products: P=3, R=1"] --> S0["Shard ID 0"]
    IDX --> S1["Shard ID 1"]
    IDX --> S2["Shard ID 2"]

    S0 --> P0["Primary P0 - Node A"]
    S0 --> R0["Replica R0 - Node B"]
    S1 --> P1["Primary P1 - Node B"]
    S1 --> R1["Replica R1 - Node C"]
    S2 --> P2["Primary P2 - Node C"]
    S2 --> R2["Replica R2 - Node A"]
```

This is a **valid illustrative placement**, not a guarantee that Elasticsearch will produce this exact layout. The cluster decides allocation dynamically based on load balancing, storage, tier/awareness policies, and operational conditions.

## 3. Impact of **primary shard count** on the system

### 3.1. Too few primary shards

Suppose an index holds a large dataset with only **1 primary shard**:

- All documents belong to a single shard ID; it is difficult to leverage **parallelism across primary shards** to speed up indexing across multiple data nodes.
- Any query against the index works with **one shard group** (picking an appropriate primary or replica). Adding data nodes will not automatically split search work inside that shard.
- As the shard grows, operations like **recovery, relocation, snapshot restore, or index scaling** take more time and resources.
- A hot shard can concentrate heavy I/O, CPU, or cache pressure onto the nodes holding that shard's primary and replicas.

Nevertheless, **one primary shard is often a sensible choice** when data is small, load is light, and operational simplicity should stay low. Elasticsearch does not require every index to use multiple shards to perform well.

### 3.2. Too many primary shards

Suppose the same small index is split into hundreds of primary shards. Consequences can include:

- Each shard is its own Lucene index, requiring **metadata, segment structures, caches, file handles, and management overhead**.
- Searches must dispatch and coordinate many shard requests, gather top-k results, and merge aggregations across more shards.
- The cluster tracks more shard copies, complicating cluster state, allocation, relocation, and recovery.
- Tiny shards can use memory and disk inefficiently, especially across many indices and replicas.
- Task count and fan-out can raise **tail latency (P95/P99)** even when individual shard execution is short.

Increasing shard count can improve indexing or search when a workload was previously bottlenecked by too few shards, **but it does not yield linear speedup**. Beyond a threshold, more shards mostly add overhead and resource contention.

### 3.3. Impact on search and aggregation latency

A normal query against an index must receive results from **one shard copy per relevant primary shard group**. Multiple replicas can serve more concurrent requests, but a single query is not fanned out across all copies of the same shard.

With full-text Query DSL:

1. The coordinating node routes the request to participating shard copies.
2. Each shard runs the query and builds a local result set.
3. The coordinating node merges result rankings, then fetches `_source` or needed fields.
4. If aggregations are present, per-shard partial results are merged per aggregation semantics.

With more shards:

- Increases parallelism potential when **enough CPU and resources exist**, yet raises request count and merge cost.
- One slow shard can stall completion of the entire request; this is a common cause of tail latency.
- Some aggregations like `terms` have per-shard top-bucket steps requiring attention to **accuracy**, `shard_size`, bucket counts, and memory use.
- Under BM25, term statistics are normally shard-local; on small shards or skewed term distributions, relevance scores can vary. `dfs_query_then_fetch` can gather more global statistics in certain cases, at the trade-off of an extra round trip and latency.

**Example:** searching "programming laptop" across 8 primary shards can run in parallel across nodes. Yet if shard 7 scans far more documents or computes a heavier aggregation than the rest, the entire request waits on shard 7.

### 3.4. Impact on indexing

Every write must route to the responsible primary shard and then replicate per replica settings. With well-distributed primary shards, independent writes can spread across more nodes and utilize additional resources.

However, throughput also depends on:

- Analyzers and mapping complexity, e.g., numerous `text`, `keyword`, vector, and nested fields.
- Document size, refresh rate, merges, translog, and disk speed.
- Number of replicas maintained, Bulk parameters, and concurrency.
- CPU, memory, queue, and network limits.
- **Key/routing distribution:** a hot shard can bottleneck the system regardless of total primary shard count.

For vector search, each shard/segment also maintains vector index structures; shard count and data partitioning can affect latency, memory, fan-out, and approximate recall quality. Never assume "more shards always improves recall" or "more shards is always faster."

## 4. Impact of **replica shard count**

Replica count is the **number of copies of each primary shard**, configured via `index.number_of_replicas`. Common example values are 0, 1, or 2; actual choices must meet fault-tolerance and read-load requirements.

### 4.1. How do replicas help survive node failures?

With 3 primaries and 1 replica from the diagram in Section 2:

- If Node A becomes unavailable, `P0` and `R2` on Node A temporarily drop offline.
- `R0` on Node B can be promoted to primary for shard ID 0 once the cluster detects the failure and coordinates promotion.
- `P2` on Node C stays up; the cluster can allocate a replacement replica for shard ID 2 when resources and allocation rules allow.
- During recovery, the cluster may enter `yellow` status (missing replicas) or experience transient query errors; overall cluster operability also depends on **master-eligible quorum**, shard availability, and infrastructure capacity.

This provides **recovery resilience upon node loss**, not a guarantee that every request remains uninterrupted and zero-data-loss in every scenario. Production systems require monitoring, HA configuration, and periodic failure drills.

| Replicas `R` | Total copies per shard | Primary impact |
|---:|---:|---|
| 0 | 1 | Lowest resource usage; losing the primary leaves that shard's data unavailable until recovered |
| 1 | 2 | Provides one standby copy able to take over if the primary fails; requires an independent placement node |
| 2 | 3 | Extra fault-tolerance margin and read serving capacity, at higher disk/write/recovery cost |

**Failure domain warning:** Two copies on two nodes hosted on the **same physical server, rack, availability zone, or power circuit** can fail together in a single outage. "Replica on a different node" is insufficient if your requirement is surviving an entire rack or zone failure.

### 4.2. Do replicas speed up reads?

**They can increase concurrent query throughput**, because search requests can be served by either primaries or replicas. Elasticsearch uses copy-selection mechanisms based on node health, latency, and related signals.

Distinguish carefully:

- **Throughput:** total queries/second the cluster can sustain can improve when nodes serving copies have sufficient CPU, I/O, and cache.
- **Single-query latency:** does not necessarily drop when adding replicas, since a query normally uses only one copy per shard group; extra copies do not subdivide work within one shard.
- **Write load:** extra replicas increase replication work, indexing CPU, storage, and network traffic.
- **Overall performance:** if all replicas run on already saturated nodes, adding replicas can worsen performance.

For example, a storefront experiencing peak product-browse traffic with infrequent updates can benefit from adding replicas on adequate nodes to share search load. Conversely, a high-rate continuous log-ingestion system must measure write overhead before increasing replicas.

### 4.3. Replicas are not backups

Replicas synchronize index state for availability. When an application **deletes documents**, **writes corrupted data**, or runs a buggy bulk update, those changes propagate to replicas too. Therefore, replicas **cannot replace snapshots**.

To protect data:

1. Store snapshots in a durable repository with proper access controls and isolation.
2. Enforce retention, verify recoverability, and run scheduled restore drills.
3. Align RPO/RTO targets with snapshot schedules, source databases, reindex speed, and recovery runbooks.
4. If Elasticsearch is a read model, define procedures to rebuild indices from RDBMS or event logs; still back up the source data and critical configurations.

Adding replicas reduces certain availability outages, but does not resolve recovery from logical mistakes or cluster-wide disasters.

## 5. Data distribution: equal shard count does not guarantee balanced load

Elasticsearch picks a shard for each document using a deterministic routing mechanism. By default it uses `_id`, while applications can provide a `routing` value to group related documents. Internal calculations also depend on routing shard settings and versions; simply remember that **the same routing value consistently maps to the same logical shard**.

### 5.1. Skewed storage distribution

Suppose an index has 4 primary shards:

| Primary shard | Data size | Relative search/write request share |
|---|---:|---:|
| P0 | 18 GiB | 10% |
| P1 | 20 GiB | 10% |
| P2 | 23 GiB | 15% |
| P3 | 59 GiB | 65% |
| **Total** | **120 GiB** | **100%** |

Every node might hold the same number of shards, yet P3 is still a **hot shard**:

- During indexing, primary P3 receives far more writes and can bottleneck on CPU, merges, or disk.
- During search, P3 or its replicas bear most of the query workload.
- During recovery or relocation, a 59 GiB shard takes much longer than ~20 GiB shards.
- Disk watermarks on the node holding P3 can trip before other nodes, even when shard counts per node match.

Hence **shard count alone is not a sufficient balance metric**. Track **bytes/shard, docs/shard, write/search rates, CPU, I/O, queues, and latency per node and shard**.

### 5.2. Skew caused by custom routing

Suppose a multi-tenant application sets routing by company ID:

```http
PUT /tenant-events/_doc/event-001?routing=tenant-a
{
  "tenant_id": "tenant-a",
  "event_type": "page_view",
  "created_at": "2026-11-29T09:00:00Z"
}
```

If all events for `tenant-a` share the same routing, they can be concentrated onto one primary shard. This limits fan-out when searching with the same routing:

```http
GET /tenant-events/_search?routing=tenant-a
{
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  }
}
```

**Benefit:** queries with matching routing may only hit a smaller subset of shards.

**Risk:** an oversized tenant can overheat one shard; increasing the index's shard count does not automatically split data **bound to the same routing key**. In addition:

- When running `GET`, `UPDATE`, or `DELETE` on documents indexed with custom routing, send the exact matching routing, or else lookups may miss or behave unpredictably.
- Routing **is not a data security boundary**: proper access controls and tenant filters remain mandatory.
- Changing routing rules requires planning **reindexing** and safe ID/routing transitions.
- For giant tenants, consider dedicated indices, partitioned routing, or application-level partitioning after weighing shard count and operational overhead.

### 5.3. Time-series data and data tiers

For continuous logs, metrics, or events, organizing via **data streams, backing indices, rollover, and lifecycle** keeps index sizes bounded. Recent data usually sees heavy writes and queries, while older data is queried less often.

Common mechanisms:

- **Rollover** backing indices upon reaching target size, age, or document thresholds.
- **Index Lifecycle Management (ILM)** to govern storage lifecycles and place indices on appropriate data tiers such as hot, warm, cold, or frozen where supported and suitable.
- **Retention** aligned with business needs so data and shards are not kept indefinitely.
- **Reindex** when mappings, sharding, or routing rules must change.

Avoid creating tiny indices for **every minute or hour** solely because data is time-series: that pattern explodes index and shard counts. Also avoid letting a single index grow forever without bounds.

## 6. Distributing replicas across nodes, racks, and availability zones

### 6.1. Balanced clusters must account for failure domains

Clusters normally balance shards across nodes and keep primaries apart from their replicas. Yet if your SLA requires surviving an **availability zone** outage, you must tag nodes with **zone attributes** and configure appropriate *allocation awareness* policies.

Suppose infrastructure spans `zone-a` and `zone-b`. On each data node, declare its zone attribute (in the node's config file, not via REST API):

```yaml
node.attr.zone: zone-a
```

Nodes in the other zone use `zone-b`. Then configure the cluster to be zone-aware:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone"
  }
}
```

When awareness is active and conditions permit, Elasticsearch spreads shard copies across zones. If you want to prevent reallocating all replicas onto the surviving zone during a zone outage, consider **forced awareness** after understanding its availability implications:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone",
    "cluster.routing.allocation.awareness.force.zone.values": "zone-a,zone-b"
  }
}
```

**Deployment prerequisites:** properly configured `node.attr.zone` on data nodes, sufficient zones, nodes, capacity, replicas, and cluster roles. These requests are administrative settings; use them only when authorized and verified in your environment. When one zone disconnects, **forced awareness may leave some replicas unassigned** to avoid duplicating every shard copy into the surviving zone.

If `R=1` is set with only one data node or all eligible nodes constrained to a single awareness region, replicas can stay unassigned and the index shows `yellow`. This indicates a **resource/placement constraint**, not Elasticsearch "forgetting to create replicas."

### 6.2. Node disconnect: what happens?

Typical sequence of events:

1. The cluster detects that a data node is no longer reachable.
2. The cluster identifies affected shard copies; eligible replicas can be promoted to primary if former primaries were lost.
3. Search and indexing continue on shards with available primaries after coordination; some requests may error or slow down.
4. When eligible nodes exist, the cluster can allocate new replicas and rebalance shard placement.
5. Recovery/relocation uses network, disk, and CPU, so throughput or P95 search latency may degrade during recovery.

**Baseline requirement:** the cluster must maintain valid master coordination and sufficient resources. Data replica count and **master-eligible node quorum** are **two independent concerns**. A cluster with many replicas can still stall coordination if it loses master quorum. In production, design failure domains and quorum independently from replica placement.

### 6.3. When should zone awareness be prioritized?

Especially worth prioritizing when:

- SLAs require surviving loss of a full node or an entire availability zone.
- Nodes span distinct racks, power feeds, or physical server groups.
- The cluster has spare capacity and aims to avoid correlated failures of shard copies.
- Recovery drills, `yellow` evaluation, and unassigned-shard monitoring are in place.

A "one replica per zone" layout only meets expectations if **both data nodes and the control plane** avoid single points of failure. Validate with simulated node/zone-loss exercises in non-production environments.

## 7. Reading cluster health: green, yellow, red

A cluster can return HTTP `200` from `/_cluster/health` while its body reports different health colors:

| Cluster health | Shard allocation interpretation | Action |
|---|---|---|
| `green` | All required primary and replica shards are assigned | Continue monitoring latency, disk, and balance; green does not guarantee fast performance |
| `yellow` | Primary shards are assigned, but some replica shards are unassigned | Inspect node counts, allocation rules, tiers, zones, disk watermarks, recovery |
| `red` | At least one primary shard is unassigned | Investigate data availability, recovery, and cause of shard loss immediately |

**Important caveats:**

- `green` does not mean workloads are free of bottlenecks: skewed shards, high heap, slow searches, or poorly placed failure domains can still exist.
- `yellow` does not automatically mean data loss: e.g., a single data node with `number_of_replicas=1` simply lacks a second node for replicas.
- `red` is a critical signal of reduced shard availability; impact varies by affected index.
- The HTTP status code and the `status` field in the health body **are not the same thing**.

A helpful query:

```http
GET /_cluster/health?level=indices
```

Focus on `status`, `number_of_nodes`, `number_of_data_nodes`, `active_primary_shards`, `active_shards`, `unassigned_shards`, `relocating_shards`, and `initializing_shards`. These values can shift between calls while recovery and allocation are ongoing.

## 8. Hands-on with Elasticsearch REST APIs

This section uses a simulated product search index named `catalog-distributed-v1`. Enter requests in **Kibana Dev Tools** or convert them for any compatible HTTP client.

> Creating indices and modifying settings are cluster write operations. Practice in an isolated learning environment using dedicated lab indices and ensure proper permissions.

### 8.1. Create an index with 3 primaries and 1 replica

```http
PUT /catalog-distributed-v1
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "updated_at": { "type": "date" }
    }
  }
}
```

Expected takeaways:

- `number_of_shards=3` creates **3 primary shards**.
- `number_of_replicas=1` requests **3 replica shards**, totaling **6 shard copies**.
- If the lab environment has only **1 data node**, the index creates successfully in **`yellow`** state because replicas cannot sit on the same node as their primaries.
- With at least 2 data nodes, the index **can** reach `green`, depending on placement and available resources.

Check index settings:

```http
GET /catalog-distributed-v1/_settings
```

Check index-level health:

```http
GET /_cluster/health/catalog-distributed-v1?level=shards
```

### 8.2. Ingest sample documents to explore

```http
PUT /catalog-distributed-v1/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Bluetooth Headphones",
  "category": "audio",
  "price": 1590000,
  "updated_at": "2026-11-29T09:00:00Z"
}
```

```http
PUT /catalog-distributed-v1/_doc/P002?refresh=wait_for
{
  "product_id": "P002",
  "name": "Mechanical Keyboard",
  "category": "keyboard",
  "price": 1190000,
  "updated_at": "2026-11-29T09:05:00Z"
}
```

```http
PUT /catalog-distributed-v1/_doc/P003?refresh=wait_for
{
  "product_id": "P003",
  "name": "Wireless Mouse",
  "category": "mouse",
  "price": 490000,
  "updated_at": "2026-11-29T09:10:00Z"
}
```

With just three documents, this exercise **does not provide enough data for benchmarking**. It lets you directly observe shard independence rather than determine an optimal primary count.

### 8.3. Observe shard placement

```http
GET /_cat/shards/catalog-distributed-v1?v&h=index,shard,prirep,state,docs,store,node
```

Columns to watch:

| Column | Meaning |
|---|---|
| `index` | Index owning the shard |
| `shard` | Shard ID, e.g., 0, 1, 2 |
| `prirep` | `p` = primary, `r` = replica |
| `state` | `STARTED`, `UNASSIGNED`, `INITIALIZING`, `RELOCATING` depending on timing |
| `docs` | Document count in the shard copy per index stats; may include Lucene-level differences depending on data types |
| `store` | Storage size used by the shard copy |
| `node` | Node currently holding the shard copy |

Output depends on your cluster. Check whether the primary and replica of the same `shard ID` live on different nodes.

Inspect storage and node allocation:

```http
GET /_cat/allocation?v&h=node,shards,disk.indices,disk.used,disk.avail,disk.percent
```

If one node stores more data than another, do not immediately blame the allocator: inspect shard sizes, data tiers, zone rules, disk thresholds, and ongoing relocation.

**Programmatic tip:** `_cat` APIs are formatted for human readability and their text layout can change. For automated monitoring, prefer structured JSON APIs or supported monitoring tools instead of parsing `_cat` text columns by fixed offsets.

### 8.4. Explain why a shard is unassigned

When a shard is **UNASSIGNED**, ask the cluster to explain:

```http
POST /_cluster/allocation/explain
{}
```

To target a specific shard, such as replica shard ID 0:

```http
POST /_cluster/allocation/explain
{
  "index": "catalog-distributed-v1",
  "shard": 0,
  "primary": false
}
```

The response can include fields like `can_allocate`, `allocate_explanation`, `node_allocation_decisions[]`, `deciders[]`, and `explanation`. Common causes:

- No second eligible data node exists to host the replica.
- Disk usage exceeds allocation watermarks.
- Tier, filter, or zone awareness rules disallow placing the shard.
- A node has not finished recovering or the shard is initializing.
- Concurrent allocation/recovery limits have paused movement.

Never blindly drop `number_of_replicas` from 1 to 0 in production just to turn `yellow` into `green`; doing so sacrifices the index's **fault tolerance**.

### 8.5. Adjust replicas dynamically

Suppose your cluster has **at least 3 eligible data nodes** and you want higher read/availability protection with 2 replicas:

```http
PUT /catalog-distributed-v1/_settings
{
  "index": {
    "number_of_replicas": 2
  }
}
```

Expectations:

- Primary count stays unchanged: **3**.
- Newly requested replicas: **3 × 2 = 6**.
- Total requested shard copies: **3 × (2 + 1) = 9**.
- Long-term shard copy storage grows roughly from **2 × D** to **3 × D**.
- Recovery takes time to build the new replicas; health may temporarily be `yellow`.
- If nodes or capacity are insufficient, new replicas can remain `UNASSIGNED`.

Verify with:

```http
GET /_cluster/health/catalog-distributed-v1?level=shards
GET /_cat/shards/catalog-distributed-v1?v&h=index,shard,prirep,state,store,node
```

**Replica count can be adjusted via settings**, though scaling it up or down must align with capacity, fault-tolerance, and cost planning.

### 8.6. Changing primary shard count requires a different plan

You cannot change primary shard count directly via a request like:

```http
PUT /catalog-distributed-v1/_settings
{
  "index": {
    "number_of_shards": 6
  }
}
```

This is an **invalid operation example** to remember: `index.number_of_shards` is fixed at index creation and is not a dynamic setting you can arbitrarily edit on an existing index.

Typical approaches:

1. **Create a new index** with the desired primary count and mapping, `_reindex` the data, and switch the application's **alias** in a controlled cutover.
2. Use **split** or **shrink** when Elasticsearch's technical preconditions are met; check read-only requirements, shard placement, target shard factor, and transition steps. Not every ratio is valid.
3. For **data streams**, update index templates/rollover settings for future backing indices; changing a template does not alter shards of already-created indices.

**Conceptual alias migration diagram:**

```mermaid
flowchart LR
    APP["Spring Boot search API"] --> ALIAS["Alias catalog-search"]
    ALIAS --> OLD["catalog-distributed-v1: 3 primaries"]
    OLD --> REIDX["Reindex / catch-up data"]
    REIDX --> NEW["catalog-distributed-v2: 6 primaries"]
    ALIAS -. "Controlled alias cutover" .-> NEW
```

In real deployments, handle writes arriving during reindexing via CDC/outbox, controlled dual-write, or an appropriate sync strategy; verify document counts, Query DSL/aggregation correctness, and completeness before switching the alias. Plan rollback and write handling on the alias per application contracts.

## 9. Choosing shard and replica counts for a workload

There is no single "P and R table" right for every cluster. Consider at least five variables:

1. **Current size and growth forecast:** what will primary count and shard size look like in 6–12 months?
2. **Read/write load:** QPS, Query DSL complexity, filter ratios, aggregations, kNN, and Bulk frequency.
3. **Hardware:** CPU, RAM/JVM heap, SSD speed, network bandwidth, and total disk space.
4. **SLA/SLO:** P95/P99, RTO/RPO, tolerance for slow/partial search results, node/zone fault tolerance.
5. **Operations:** index count, rollover, ILM, snapshots, reindex cadence, cluster management permissions.

Practical rules of thumb:

| Scenario | Initial experiment direction | What to measure |
|---|---|---|
| Small index, low write/read volume | Start with few primary shards; replicas per HA requirement | Per-shard overhead, P95, storage, simplicity |
| Large index, fast data growth | Partition across primaries sized for shard target and growth rate | Indexing throughput, merges, recovery, skew |
| Very read-heavy system | Evaluate adding replicas **and** corresponding node capacity | QPS, P95/P99, CPU, caches, replication cost |
| Continuous ingest, heavy updates | Measure indexing + replication cost before raising replicas | Bulk rejections, indexing latency, network, disk |
| Multi-tenant search with hot tenants | Review routing, tenant sizes, per-tenant query ratio | Shard hotness, routing, security isolation |
| Time-series logs/metrics | Use data streams, rollover, and lifecycle if suitable | Daily shard count, backing index sizes, retention |
| Multi-zone cluster needing HA | Plan replicas and zone-based allocation awareness | Zone fault tolerance, unassigned shards, recovery time |

### 9.1. Illustrative sizing calculation example

A service needs to index about **240 GiB** of compressed primary data across **4 data nodes**, maintaining **1 replica**.

Suppose we test `P = 8`:

- Average primary shard size: `240 / 8 = 30 GiB`.
- Shard copies: `8 × (1 + 1) = 16`.
- Approximate copy storage: `240 × 2 = 480 GiB`.
- If perfectly balanced, each data node holds on average `16 / 4 = 4` shard copies and roughly `480 / 4 = 120 GiB` of shard data.

Yet you cannot conclude **each node only needs 120 GiB of disk**: leave headroom for the OS, Elasticsearch, segment merges, translogs, disk watermarks, and recovery after a node loss. If one data node fails, the surviving nodes need enough processing capacity and free space to take over or rebuild shard copies per allocation policy.

Changing to `P=4` yields 60 GiB average shards (roughly the same total copy storage for `R=1`, but larger individual shards); `P=16` yields 15 GiB average shards with higher overhead. Choose based on benchmarks rather than division alone.

### 9.2. Minimum benchmark suite

Prepare a dataset close to real production traffic, e.g., `text` fields with verified Vietnamese analyzers, `keyword` fields for filtering, `date`, numeric fields, and vectors if semantic search is used.

Measure at least:

- **Indexing:** documents/s, MB/s, Bulk latency, rejected operations, CPU, I/O, refresh/merge activity.
- **Search:** throughput, P50/P95/P99, result/score drift as shard count changes, aggregation memory and accuracy.
- **Distribution:** per-shard size, disk/node, shards/node, unassigned shard count, relocating shard count.
- **Recovery:** time from losing a node until primaries are available, time to restore replicas, and latency during recovery.
- **Cost:** total storage, RAM/JVM heap, CPU, network, operational time, and snapshot cost.

Run with identical datasets, mappings, queries, hardware, and load profiles; change only one variable (`P` or `R`) per test plan. Ensure measurements include warm-up, realistic data scale, and long enough observation windows to capture merges, refreshes, caches, and tail behavior.

## 10. Connection to Java and Spring Data Elasticsearch

In Java/Spring Boot applications, **Spring Data Elasticsearch** or the **Elasticsearch Java API Client** handles search and indexing. Index/cluster shard and replica settings directly affect application behavior:

- **Search API:** primary count affects fan-out and result merging; replicas and nodes affect concurrent query capacity.
- **Bulk ingestion:** primary count, routing distribution, and replicas determine parallelism, replication cost, and hot-shard risk.
- **Near real-time:** write success does not mean immediate visibility in search until an appropriate refresh occurs; replicas do not eliminate this semantic.
- **Resilience:** when nodes fail or recover, clients need timeouts, bounded retries, context-aware circuit breakers, and must avoid assuming every search/write failure is safe to retry blindly.
- **Data model:** when Elasticsearch acts as a read model sourced from PostgreSQL, propagate inserts, updates, and deletes via CDC/outbox or proper sync pipelines; shards/replicas cannot fix data drift between two stores.

Example architecture:

```mermaid
flowchart LR
    APP["Java / Spring Boot API"] -->|Transaction| RDBMS[("PostgreSQL")]
    RDBMS -->|Outbox / CDC| EVT["Indexer worker"]
    EVT -->|Bulk index| ES["Elasticsearch cluster"]
    APP -->|Search / Query DSL| ES
    ES --> A["Data node A: P0, R2"]
    ES --> B["Data node B: P1, R0"]
    ES --> C["Data node C: P2, R1"]
```

A well-designed application **hides shard placement details** from business logic, while feeding signals like search P95, Bulk rejections, indexing lag, and unassigned shards into operational monitoring.

For operations modifying prices or inventory, business data requiring strict correctness at confirmation time should be verified against the transactional source of truth; adding replicas can only raise search index availability and read capacity, not turn the search index into an immediately consistent transactional database.

## 11. Common mistakes

| Mistake | Impact | How to avoid |
|---|---|---|
| "More shards always makes it faster" | Excessive fan-out, metadata, cache, and merge overhead | Benchmark P95/P99, indexing throughput, and cost |
| "Adding replicas doubles single-query speed" | A single query normally hits one copy per shard group | Evaluate **concurrent throughput**, CPU, and node limits |
| "Indices with replicas don't need backups" | Accidental deletes, bad writes, or cluster outages hit all copies | Maintain snapshots, restore drills, and source backups |
| "Equal shards per node means balanced" | Shards can differ sharply in bytes, traffic, and CPU | Measure per-shard size/load alongside disk/node |
| "Yellow means all data is lost" | Misjudging incident severity | Distinguish missing replicas from unassigned primaries |
| "Green means everything is healthy" | Overlooking hot shards, full disks, or high latency | Combine health with resource metrics and SLOs |
| "A replica on another node always survives zone loss" | Both nodes may sit in the same zone | Define failure domains and allocation awareness |
| "Just change `number_of_shards` directly" | Dynamic settings do not allow arbitrary primary count edits | Plan a new index, reindex, or split/shrink if eligible |
| "Custom routing has only upsides, no risks" | Hot tenants, broken GET/DELETE without routing, operational risk | Check skew and keep routing consistent everywhere |
| "Drop replicas to 0 to clear yellow" | Eliminates fault tolerance if a primary node fails | Fix allocation conditions/capacity to meet SLA targets |
| "More nodes always means faster" | Nodes may lack shards, hit network/disk limits, or add overhead | Measure actual distribution, compute, I/O, and routing |
| "Adding replicas creates more logical documents" | Misreporting document counts and costs | Separate logical docs in primaries from physical shard copies |

## 12. Practice exercises

### Exercise 1 — Capacity calculation

An index has 5 primary shards, 2 replicas, and roughly 150 GiB of primary data.

1. Calculate primary, replica, and total shard copy counts.
2. Estimate shard copy storage.
3. What is the minimum number of eligible data nodes needed so each primary and its replicas sit on separate nodes?
4. Explain why dividing storage evenly is not enough to size actual disk capacity.

**Self-check hint:** 5 primaries, 10 replicas, 15 shard copies; copy storage roughly 450 GiB; minimum 3 nodes assuming no other allocation constraints.

### Exercise 2 — Diagnosing yellow

A learning cluster has 1 data node. You create an index with `number_of_shards=3`, `number_of_replicas=1` and observe `yellow`.

1. How many primaries and replicas are expected to be assigned?
2. Why cannot the replicas be placed yet?
3. If production requires surviving node loss, how should infrastructure and placement rules change?
4. Should you reduce replicas to 0 just to see `green`?

### Exercise 3 — Hot shard analysis

There are 4 primary shards, yet one shard holds 50% of storage and 70% of write requests.

1. Why does adding replicas not necessarily solve write bottlenecks on that shard's primary?
2. Which metrics prove the root cause?
3. How can custom routing trigger this pattern?
4. Propose a partitioning or index migration strategy and list its risks.

### Exercise 4 — Reading operational responses

Use `/_cat/shards`, `/_cat/allocation`, `/_cluster/health`, and `/_cluster/allocation/explain` in a test cluster.

1. Record shard counts by state and shard copies per node.
2. Identify whether any shard is `UNASSIGNED` or much larger than sibling shards in the same index.
3. If a shard is unassigned, quote an observed `decider` or `allocate_explanation`.
4. Distinguish whether the cause stems from node count, disk thresholds, tiers, or awareness.

### Exercise 5 — Choosing `P` and `R`

A product search system is projected to grow from 80 GiB to 400 GiB over one year, prioritizes P95 search latency, handles batch ingest bursts, and must tolerate losing one node.

Design **at least two options** for primary/replica configuration and node placement. For each option, estimate shard copy counts and shard sizes after one year, state costs, oversharding/undersharding risks, and benchmarks to run. Explain under what conditions you would pick option A over B.

### Exercise 6 — Analytical true/false questions

Explain whether each statement is true or false and why:

- "Having 4 primary shards and 2 replicas means the cluster has 8 shard copies."
- "If a primary is lost, Elasticsearch can always recover immediately even with no valid replicas and no snapshots."
- "Two nodes in two availability zones can be better than two nodes in the same zone when aiming for zone fault tolerance."
- "A search query always runs across every primary **and** replica of the same shard ID."
- "Every index should be created with at least 10 primary shards to be ready to scale."
- "A `yellow` index can still serve reads and writes if all required primaries are ready."

**Hints:** Answers are respectively false (`4 × (2 + 1) = 12`), false, true regarding zone fault isolation though still dependent on quorum/capacity architecture, false, false, and conditionally true depending on primary states and request settings.

## 13. Key takeaways to remember

When designing Elasticsearch, always reason simultaneously across **three dimensions**:

1. **Primary shard count** governs data partitioning, processing parallelism, query fan-out, and per-shard overhead.
2. **Replica count** governs copy count, failover takeover capability, concurrent query serving capacity, and added storage/write cost.
3. **Data placement and routing** govern resource balance, fault-domain isolation, hot-shard risk, and recovery time.

A cluster can have "by-the-book" shard and replica counts yet still be slow or hard to recover if data is skewed, resources are insufficient, or copies share a single point of failure. Therefore, use REST APIs to **inspect the real cluster**, benchmark your workload, and test failure scenarios before locking in production settings.
