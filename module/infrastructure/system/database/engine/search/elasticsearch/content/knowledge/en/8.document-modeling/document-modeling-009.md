# Domain-Based Routing and Data Skew Risks in Elasticsearch

## 1. Objectives and Context

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, we learn indexing, full-text search, Query DSL, relevance scoring, aggregations, vector search, shard management, performance optimization, security, backup, and Java/Spring Data Elasticsearch integration. All of those capabilities depend on how documents are **distributed across primary shards**.

This lesson belongs to the **Document Modeling** chapter and focuses on **domain-based routing and skew risks**. A multi-tenant system may choose to route all documents belonging to the same customer to a single shard for faster querying. However, when one customer becomes overwhelmingly large or active, that shard turns into a bottleneck even while other nodes in the cluster sit idle.

After this lesson, you will be able to:

1. Explain the difference between **default routing by `_id`** and **custom routing** by tenant, organization, account, or business domain.
2. Understand how routing is used during **index, get, update, delete, and search**, without confusing routing with filters or access control.
3. Identify the benefits of deliberate routing for query scope, caching, and workload locality.
4. Analyze **data skew**, **hot shards**, and the impact of an overloaded routing key.
5. Compare approaches: keeping default routing, tenant routing, **partitioned routing**, dedicated indices for mega-tenants, or time-based splitting.
6. Use the REST API to design indices, send documents, search with proper routing, and inspect shard distribution.
7. Plan safe routing changes involving reindexing, alias swaps, and data sync from Java/Spring Boot.

> **Principle:** Routing is a decision about **document storage placement and query scope**. Domain-based routing can make queries more efficient, yet you must verify balance across **data size**, **write rates**, and **search load**.

## 2. Where Does Routing Sit in the Document Model?

An Elasticsearch **index** contains one or more **primary shards**; each primary can have corresponding **replica shards**. When a document is written, the system picks **one logical primary shard** responsible for holding it. Replicas maintain copies for high availability and read throughput.

Core concepts:

| Component | Role | Distinction |
|---|---|---|
| `_id` | Document identifier within an index/routing context | Not necessarily the routing key when custom routing is used |
| `_routing` | Value used to determine the logical shard holding a document | Routing metadata, not an access-control constraint |
| `number_of_shards` | Number of primary shards in the index | Not directly equal to tenant count or node count |
| Primary shard | Unit storing a subset of documents | Often holds multiple tenants if multiple routing keys map to the same shard |
| Replica shard | Copy of its primary shard | Does not split a primary's **write** load into multiple primaries |
| Search routing | Narrows the set of shards queried | Not equivalent to a `term` filter checking content or permissions |
| Shard allocation | Places primary and replica copies onto data nodes | Choosing physical nodes differs from deciding a document's shard ID |

In a distributed architecture, routing conceptually proceeds in two steps:

1. From the routing value, compute the **shard ID** using a hash function and index routing parameters.
2. From the shard ID, the cluster locates the **node currently holding** an appropriate primary or replica copy to serve the request.

Thus, **routing determines the logical shard**, while **allocation determines where shard copies sit on physical nodes**. Moving a shard from Node A to Node B does not change document routing. Adding data nodes also does not automatically change primary shard counts or redistribute existing documents across primaries.

## 3. Default Routing by `_id`

When an application omits custom routing, Elasticsearch defaults to using `_id` for routing. Example:

```http
PUT /product-events/_doc/e-1001
{
  "tenant_id": "tenant-a",
  "event_type": "view",
  "product_id": "P001"
}
```

Document `_id=e-1001` maps to one primary shard via default routing. Another document `e-1002` can land on a different shard even with the same `tenant_id=tenant-a`.

**Characteristics:**

- Easy to use; Get/Update/Delete by ID do not require passing custom routing.
- With well-distributed IDs, one tenant's data spreads evenly across primaries.
- Searching for a single tenant must scan **all relevant shards of the index**, unless justified supplementary routing exists.
- Because a tenant's documents reside across many shards, a `tenant_id` query cannot automatically hit just one shard.

Conceptual diagram:

```mermaid
flowchart LR
    T["Tenant A has many event IDs"] --> E1["event-1001"]
    T --> E2["event-1002"]
    T --> E3["event-1003"]
    E1 --> S0["Primary shard 0"]
    E2 --> S2["Primary shard 2"]
    E3 --> S1["Primary shard 1"]
```

Paths are illustrative. Actual shard assignment depends on the hash function and index configuration; never deduce exact shard IDs solely from a diagram.

### 3.1. Routing Does Not Partition Data by Keywords

For full-text search, analyzers and inverted indices determine how terms are indexed **inside each shard**. Routing **does not group documents by text relevance**. An index with `name:text`, `category:keyword`, and `tenant_id:keyword` still supports `match`, `term`, `range`, aggregations, and vector search as usual.

Routing alters **which shards participate in execution**; it does not make BM25 more accurate, fix Vietnamese analyzers, or guarantee that every returned hit belongs to the right user.

## 4. Custom Routing by Tenant or Business Domain

In a multi-organization SaaS platform, an application might choose:

```text
routing = tenant_id
```

Then every document with the same `tenant_id` and routing value is directed to **the same primary shard** in a standard index (without partitioned routing). Other tenants can still land on that shard if their routing keys hash to the same shard ID.

Example request:

```http
PUT /tenant-events-v1/_doc/event-a-001?routing=tenant-a
{
  "event_id": "event-a-001",
  "tenant_id": "tenant-a",
  "event_type": "purchase",
  "message": "Purchased headphones",
  "created_at": "2026-11-29T09:00:00Z"
}
```

The same pattern applies to business domains like `organization_id`, `account_id`, `store_id`, `project_id`, or `customer_group_id` whenever queries and lifecycles genuinely center on that domain.

### 4.1. Why Can Domain Co-Location Help?

Suppose most requests fetch events for a single tenant:

```http
GET /tenant-events-v1/_search?routing=tenant-a
{
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  }
}
```

With standard custom routing, Elasticsearch routes this query to **the shard group holding `tenant-a`** instead of every shard group in the index. Potential benefits:

- Fewer shards execute each request, reducing **fan-out and coordination overhead**.
- Other shards skip work unrelated to that tenant.
- Can improve latency and cache locality when workloads are tenant-scoped.
- Useful when nearly all queries target one domain slice.

Still, a shard group comprises a primary and replicas; Elasticsearch picks **one eligible shard copy** per shard group for the request rather than querying every replica.

### 4.2. How Routing Differs from Filtering

This is the most critical distinction in practice:

| Aspect | `routing=tenant-a` | `term tenant_id: tenant-a` |
|---|---|---|
| Purpose | Selects which shards to query | Selects which documents match |
| Based on | Routing metadata supplied at index time | Indexed field inside the document |
| If omitted | Searches more shards | Can leak other tenants' docs if permissions/filters aren't enforced |
| If wrong routing | Can miss matching documents | Returns zero hits or filters accurately, depending on query |
| Is it access control? | **No** | **Insufficient** if trusting client-supplied filters |
| Can they be combined? | **Yes, usually recommended** | **Yes, paired with server-side authorization** |

**Routing is a query-locality optimization, not security.** Never allow clients to supply an arbitrary `tenant_id` or routing key and treat it as authorization. Applications must derive the tenant from authenticated identity and enforce access checks on the backend. If using Elasticsearch document/field-level security, configure explicit policies; routing alone never replaces them.

### 4.3. Why Custom Routing Is Dangerous with the Wrong Key

Suppose you use `routing=country_code` in a system with millions of documents:

- There are only a handful of values such as `VN`, `US`, `JP`.
- One country may dominate the dataset.
- Every document for that country routes to a single shard group.
- Even with many primary shards, several primaries may sit nearly empty and idle.

Using `routing=tenant_id` across 100,000 similarly sized tenants **may** distribute well. Yet high routing-key cardinality **does not guarantee balance** if a single tenant generates 80% of writes or data.

Routing decisions must evaluate all five factors:

1. **Cardinality**: actual number of distinct routing keys.
2. **Distribution**: data size and traffic per key.
3. **Query locality**: fraction of requests scoped to a single key.
4. **Growth**: likelihood of one tenant/domain growing massive over time.
5. **Lifecycle**: can tenants migrate, merge, change IDs, or be deleted?

## 5. Data Skew and Hot Shards

**Data skew** means data or workload is unevenly distributed across shards—by document count, total bytes, write rate, search frequency, aggregation compute, or resource pressure.

A **hot shard** is a shard receiving so much workload that it bottlenecks relative to sibling shards. A shard can run hot even when byte sizes look balanced.

### 5.1. Example: One Mega-Tenant Filling a Single Shard

Suppose an index has **4 primary shards** and **1 replica**, distributed as follows:

| Primary Shard | Primary Size | New Writes/sec (Illustrative) | Relative Search Load |
|---|---:|---:|---:|
| `p0` | 20 GiB | 100 | 10% |
| `p1` | 22 GiB | 120 | 12% |
| `p2` | 116 GiB | 1,500 | 65% |
| `p3` | 22 GiB | 130 | 13% |
| **Total** | **180 GiB** | **1,850** | **100%** |

When a mega-tenant routes to `p2`:

- Primary `p2` absorbs most indexing, updates, segment creation, and merges.
- `p2`'s replica also performs heavy replication and read work.
- The node hosting `p2` hits CPU, I/O, heap, or queue limits earlier than peer nodes.
- Single-tenant queries for that giant tenant remain bounded by how fast one shard group serves a request.
- During shard relocation or recovery, copying ~116 GiB takes far longer and consumes more network bandwidth than ~20 GiB shards.

**Skew is not caused by routing alone.** Dynamic mapping explosion, massive nested documents, heavy analyzers, vector indices, wildcard queries, or complex aggregations can also create hot shards even with uniform document counts.

### 5.2. An Intuitive Skew Ratio

An illustrative metric:

```text
skew_ratio_bytes = max(primary_shard_size) / avg(primary_shard_size)

In the example:
avg_size = 180 GiB / 4 = 45 GiB
skew_ratio_bytes = 116 / 45 ≈ 2.58
```

This shows the largest shard is ~2.58× the average size, though it is **not a universal Elasticsearch alert threshold**, nor does it capture write or query skew.

A well-instrumented system also tracks:

- `max(write_ops_per_sec) / avg(write_ops_per_sec)` or per-shard write share.
- `max(search_time_per_shard)`, slowest-shard duration, and query P95/P99.
- Disk usage and free disk per node, disk watermarks.
- Refresh, merge, indexing, and search times; thread-pool rejections; CPU/heap and I/O.
- Per-tenant asymmetry: `top tenant by document_count, bytes, write_rate, search_rate`.

Alert thresholds should reflect your own SLOs and telemetry collection rather than a single theoretical ratio.

### 5.3. Why Adding Replicas Does Not Fix a Write Hot Shard

If a tenant uses fixed custom routing, all its writes still go through **its assigned primary shard**. Adding replicas:

- Adds copies for availability.
- Helps scale **concurrent read queries** if nodes and caches have headroom.
- **Does not turn one primary into multiple primaries** to split writes for the same routing key.
- Increases replication, storage, network, and merge work across all copies.

Thus, for a **write hotspot** caused by one tenant, simply raising `number_of_replicas` rarely solves the root issue. You must redesign document distribution or write handling while measuring each component.

## 6. Data Correctness Risks When Using Custom Routing

### 6.1. Get/Update/Delete Must Supply Matching Routing

If a document was indexed with `routing=tenant-a`:

```http
PUT /tenant-events-v1/_doc/event-a-001?routing=tenant-a
{
  "event_id": "event-a-001",
  "tenant_id": "tenant-a",
  "event_type": "purchase"
}
```

Then fetching, updating, or deleting it must supply the **matching routing key**:

```http
GET /tenant-events-v1/_doc/event-a-001?routing=tenant-a
```

```http
POST /tenant-events-v1/_update/event-a-001?routing=tenant-a
{
  "doc": {
    "event_type": "refund"
  }
}
```

```http
DELETE /tenant-events-v1/_doc/event-a-001?routing=tenant-a
```

Passing the wrong routing checks a different shard and **fails to find the document** or produces unexpected behavior depending on the API. Centralize routing inside the repository/service layer so callers never guess.

### 6.2. Logical `_id` Collisions Across Different Routing Keys

Elasticsearch does not guarantee **index-wide `_id` uniqueness across distinct routing keys** under custom routing. Writing `invoice-001` with `routing=tenant-a` and again with `routing=tenant-b` can place them on **two different shards**, creating two documents sharing `_id=invoice-001`.

That might be intentional if IDs are unique only **within a tenant**, yet it causes subtle bugs if the application expects `_id` to be globally unique.

Safeguards:

- Design **stable `_id`s unique within the business scope**, e.g., `tenant-a:invoice-001`.
- Supply consistent routing keys across all CRUD, Bulk, and reindex paths.
- Enforce uniqueness constraints in the transactional source if strong uniqueness is required.
- For entities that can transfer between tenants, implement controlled delete/re-index, sync, and conflict handling.

Never treat `op_type=create` on a bare `_id` as an index-wide uniqueness guarantee when multiple routing keys exist.

### 6.3. `tenant_id` Field and Routing Can Drift Apart

Elasticsearch does not automatically verify whether `_routing=tenant-a` matches `_source.tenant_id=tenant-a`.

Logic bug example:

```http
PUT /tenant-events-v1/_doc/event-002?routing=tenant-a
{
  "event_id": "event-002",
  "tenant_id": "tenant-b",
  "event_type": "view"
}
```

This document routes to `tenant-a`'s shard while its body declares `tenant-b`. A valid tenant B query passing `routing=tenant-b` will **miss** it.

Therefore:

1. Derive tenant and routing from one authenticated, verified source.
2. Validate consistency between routing metadata and document body at ingestion.
3. Quarantine or reject mismatched-tenant events before indexing.
4. Count mismatched documents during audits and reindexes.

### 6.4. Mapping Setting Requiring Routing

When every document in an index must use custom routing, configure:

```json
{
  "mappings": {
    "_routing": {
      "required": true
    }
  }
}
```

This catches writes missing a routing parameter (raising `routing_missing_exception`), preventing documents from silently falling back to ID-based routing.

However, it **does not verify tenant permissions** or check that the JSON body matches the routing value. You must still standardize every code path: realtime Get, Update, Delete, Bulk, ingest pipelines, reindex, tests, and cleanup jobs.

## 7. Choosing a Routing Strategy per Data Domain

Not every multi-tenant system should use `routing=tenant_id`. Compare strategies:

| Strategy | Best Suited When | Benefits | Costs / Risks |
|---|---|---|---|
| Default routing by `_id` | Large tenants or frequent cross-tenant queries | Distributes documents by ID; simple CRUD | Single-tenant queries scan all shards; depends on ID distribution |
| Custom routing by `tenant_id` | Many small/medium tenants; queries mostly single-tenant | Reduces single-tenant query fan-out; improves locality | Large tenants cause hot shards; routing must stay consistent |
| Custom routing by a finer-grained key | Smaller query units exist or workload must split | Reduces concentration on a single key | Whole-tenant queries may need multiple routing keys |
| Partitioned routing | A tenant exceeds one shard's capacity yet still benefits from bounded fan-out | Spreads one key across a **subset of shards** | Larger fan-out than one shard; must configure at index creation |
| Dedicated index for large tenants | Few massive tenants needing custom capacity and lifecycles | Clear resource/retention boundaries | Too many indices/shards if applied to every tiny tenant |
| Time-based splitting / data streams | Logs/events queried by time with clear retention | Rollover, bounded growth management | Multiple backing indices and cross-time queries; routing still matters |

### 7.1. Hybrid: Shared Index for Most Tenants, Dedicated Index for Mega-Tenants

Suppose there are 100,000 tenants, of which only 20 are enormous:

- Most tenants share a **shared index** with tenant routing.
- Mega-tenants move to dedicated indices or workload-specific index groups.
- The application consults a **tenant-to-index routing registry** on CRUD and search.
- As a tenant outgrows the shared tier, run a controlled reindex, catch-up, and read/write target swap.

This avoids spawning hundreds of thousands of tiny shards while keeping giant tenants from monopolizing shared shards.

**Note:** separate indices alone do not guarantee strong resource isolation if all indices share the same data nodes; stronger isolation may require dedicated data tiers, node placement, or separate clusters per SLA.

### 7.2. Routing by a Sub-Tenant Grouping Key

If queries usually stay within a single **project** inside a tenant, you might route by:

```text
routing = tenant_id + ":" + project_id
```

Events from different projects spread across shards. However, **whole-tenant** queries are no longer confined to a single shard; to bound fan-out, you must supply the list of relevant routing keys or query the full index.

Never append a random suffix to routing just to spread data if search paths cannot enumerate all partitions. Every routing design must align with **dominant query paths**.

## 8. Partitioned Routing: Spreading One Routing Key Across Multiple Shards

Elasticsearch supports **partitioned routing** via `index.routing_partition_size` at index creation. Instead of mapping each routing key to a single primary shard, it distributes a routing key across **a subset of primary shards**, using `_id` to pick a shard within that subset.

Conceptual example: an index has 8 primaries and `routing_partition_size=2`. Tenant A's documents spread across a two-shard subset rather than piling onto one shard.

Visualization:

```mermaid
flowchart TD
    A["Routing: tenant-a"] --> G["Tenant A shard subset"]
    G --> S2["Primary 2"]
    G --> S3["Primary 3"]
    B["Routing: tenant-b"] --> H["Tenant B shard subset"]
    H --> S0["Primary 0"]
    H --> S6["Primary 6"]
```

The diagram illustrates **subset size**, not exact hash outputs. Subsets can overlap; tenants do not receive exclusive private shards.

Sample configuration **when creating a new index**:

```http
PUT /tenant-events-partitioned-v1
{
  "settings": {
    "number_of_shards": 8,
    "number_of_replicas": 1,
    "routing_partition_size": 2
  },
  "mappings": {
    "_routing": {
      "required": true
    },
    "properties": {
      "tenant_id": { "type": "keyword" },
      "event_id": { "type": "keyword" },
      "message": { "type": "text" },
      "created_at": { "type": "date" }
    }
  }
}
```

Rules to remember:

- `index.routing_partition_size` is set **at index creation** and must satisfy primary shard count and version constraints.
- Partitioned routing makes **custom routing mandatory** at index time.
- A `?routing=tenant-a` query hits **that subset of shards** (two shards in this example)—offering less fan-out reduction than single-shard routing, in exchange for better load spreading.
- Evaluate compatibility restrictions, including interactions with `join` mappings and parent-child models; never assume every document relationship works identically to unpartitioned indices.
- Actual load balance still depends on document IDs, hashing, tenant sizes, shard allocation, and node resources.

**You cannot flip partitioned routing on like a switch for already-indexed data.** Changing routing policies or index types generally requires a new index and reindexing under the new rules.

## 9. End-to-End REST Lab

This walkthrough builds a **multi-tenant shared index** with standard custom routing; requests run in Kibana Dev Tools or any HTTP client. In a lab environment, ensure permissions to create, write, and read indices.

### 9.1. Create the Index with Mandatory Routing

```http
PUT /tenant-events-v1
{
  "settings": {
    "number_of_shards": 4,
    "number_of_replicas": 1,
    "refresh_interval": "1s"
  },
  "mappings": {
    "_routing": {
      "required": true
    },
    "properties": {
      "event_id": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "event_type": { "type": "keyword" },
      "message": { "type": "text" },
      "amount_minor": { "type": "long" },
      "created_at": { "type": "date" }
    }
  }
}
```

**Meaning:** 4 primary shards with 1 replica each (8 total shard copies when fully allocated). `_routing.required=true` blocks writes lacking routing.

On a single-node lab cluster, health stays `yellow` because replicas cannot co-locate on the same node as primaries; that is an allocation state and does not affect routing rules.

### 9.2. Index Documents for Two Tenants

```http
PUT /tenant-events-v1/_doc/tenant-a:event-001?routing=tenant-a&refresh=wait_for
{
  "event_id": "event-001",
  "tenant_id": "tenant-a",
  "event_type": "purchase",
  "message": "Purchased Bluetooth headphones",
  "amount_minor": 1590000,
  "created_at": "2026-11-29T09:00:00Z"
}
```

```http
PUT /tenant-events-v1/_doc/tenant-a:event-002?routing=tenant-a&refresh=wait_for
{
  "event_id": "event-002",
  "tenant_id": "tenant-a",
  "event_type": "search",
  "message": "Searched noise-cancelling headphones",
  "amount_minor": 0,
  "created_at": "2026-11-29T09:05:00Z"
}
```

```http
PUT /tenant-events-v1/_doc/tenant-b:event-001?routing=tenant-b&refresh=wait_for
{
  "event_id": "event-001",
  "tenant_id": "tenant-b",
  "event_type": "purchase",
  "message": "Purchased mechanical keyboard",
  "amount_minor": 990000,
  "created_at": "2026-11-29T09:10:00Z"
}
```

Here `_id` follows `tenant_id:event_id` to prevent logical ID collisions across tenants. Currency amounts use `long` in minor units to avoid floating-point rounding in filters and aggregations.

### 9.3. Searching with Both Routing and Filter

```http
GET /tenant-events-v1/_search?routing=tenant-a
{
  "query": {
    "bool": {
      "must": [
        { "match": { "message": "headphones" } }
      ],
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "range": { "created_at": { "gte": "2026-11-01" } } }
      ]
    }
  },
  "sort": [
    { "created_at": "desc" }
  ],
  "size": 10
}
```

Explanation:

- `routing=tenant-a` narrows the queried shards.
- `term tenant_id=tenant-a` restricts hits by indexed field value.
- `match message` runs full-text search via the analyzer; Vietnamese search quality depends on real analyzer mappings.
- `range created_at` filters by timestamp.
- `sort` orders by date; when sorting purely by date, `_score` may not be tracked or used for ranking.
- Applications must enforce authorization alongside filters/routing, and inspect `timed_out` and `_shards.failed` for completeness.

### 9.4. Searching Without Routing

```http
GET /tenant-events-v1/_search
{
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  }
}
```

Even if tenant A's documents were written with `routing=tenant-a`, this query still finds them because it searches across all shards in the index—at the cost of extra shard work.

**Comparison:** both queries return identical hits, yet differ in participating shards, coordinator overhead, and execution cost. Tiny lab datasets cannot prove performance gains; test with realistic distributions and traffic.

### 9.5. Testing Reads by ID and Routing

```http
GET /tenant-events-v1/_doc/tenant-a:event-001?routing=tenant-a
```

With `_routing.required=true`, test omitting routing:

```http
GET /tenant-events-v1/_doc/tenant-a:event-001
```

Observe how your Elasticsearch version handles missing routing on this endpoint. Never conclude from a `404` that a document does not exist; with custom routing, missing or wrong routing is a primary suspect.

Try indexing a document **without routing**:

```http
PUT /tenant-events-v1/_doc/tenant-a:event-003
{
  "event_id": "event-003",
  "tenant_id": "tenant-a",
  "event_type": "view",
  "message": "Viewed product",
  "amount_minor": 0,
  "created_at": "2026-11-29T09:15:00Z"
}
```

With `_routing.required=true`, this request is rejected rather than silently falling back to default routing. Inspect the HTTP status alongside `error.type` and `error.reason` to confirm why.

### 9.6. Inspecting Shard Distribution

```http
GET /_cat/shards/tenant-events-v1?v&h=index,shard,prirep,state,docs,store,node
```

For shard-level stats:

```http
GET /tenant-events-v1/_stats?level=shards
```

For shard-level cluster health:

```http
GET /_cluster/health/tenant-events-v1?level=shards
```

Key fields to inspect:

| Source | Fields | How to Interpret |
|---|---|---|
| `_cat/shards` | `shard`, `prirep`, `docs`, `store`, `node` | Which shards are largest, how many copies exist, and where they live |
| `_stats?level=shards` | Per-shard-copy indexing, search, store metrics | Whether one shard bears far more work than siblings |
| `_cluster/health` | `status`, `active_shards`, `unassigned_shards` | Whether copies are unassigned or index is `green/yellow/red` |
| App logs/metrics | Tenant ID, QPS, ingest rate, query latency | Which tenant drives load and which query patterns run hot |

Never use cumulative counters from `_stats` directly as current rates. To compute **ops/s**, take deltas across two timestamps, handle counter resets/restarts, and separate primaries from replicas to avoid double-counting.

### 9.7. Testing with Skewed Load

Generate synthetic skewed data:

- Tenant A: ~60% of documents and 75% of writes.
- Tenants B–Z: ~40% of documents and 25% of writes combined.
- Identical schemas across tenants, with varying query rates and message sizes.

Benchmark at least two designs on **two independent fresh indices**:

1. Index A: default routing by ID.
2. Index B: custom routing by `tenant_id`.

Keep primary/replica counts, mappings, dataset sizes, and refresh settings equivalent. Measure **write throughput**, **per-tenant P95/P99 search latency**, **bytes/shard**, **CPU/I/O per node**, **recovery time**, and skew ratios. Never treat a handful of lab queries as a sufficient benchmark.

## 10. Can You Inspect Which Shard a Routing Key Targets?

In operations, you occasionally need to see which shard ID a document or routing key maps to. You can inspect shard targeting via search-shard APIs or `_shard` fields where supported, but check **version-specific API contracts** rather than re-implementing Elasticsearch's hash function manually in application code.

A practical check is the **Search Shards API**:

```http
GET /tenant-events-v1/_search_shards?routing=tenant-a
```

The response shows the shard group participating in a search for that routing value. Compare against:

```http
GET /tenant-events-v1/_search_shards?routing=tenant-b
```

You can observe whether two tenants map to the same or different shard groups; **distinct routing keys do not guarantee distinct shards**. With partitioned routing, one key maps to multiple shard groups. This is useful for verifying routing behavior, though it does not replace latency or CPU profiling.

### 10.1. What Happens When Shard Allocation Moves Nodes?

If a node hosting a shard fails or the cluster rebalances, shard copies move physically across nodes. Routing still determines the **logical shard ID** per index configuration; the cluster routes requests to whichever node currently holds an eligible copy. Applications should never hardcode node names to route documents.

That is why Java/Spring Boot clients connect via the cluster endpoint or load balancer and let Elasticsearch handle shard placement, rather than maintaining a `tenant → node` table.

## 11. Changing Routing on Existing Data

Routing is part of a document's **logical address** in the index. You cannot merely update `tenant_id` inside `_source` and expect Elasticsearch to move the document onto the new tenant's shard.

For example, if a document was indexed with `routing=tenant-a` and ownership transfers to `tenant-b`, implement a controlled transfer workflow:

1. Locate the document using `_id` and the old routing key.
2. Verify transfer authorization and source transactional state.
3. Index the new document with the new routing key, handling ID and uniqueness rules.
4. Delete the old document using **the old routing key**.
5. Verify search results under both old and new tenants, with retry and rollback support.

These steps are **not a multi-document ACID transaction** in Elasticsearch. For strict consistency, rely on an authoritative source of truth and an event/orchestration workflow. Never perform ad-hoc cross-routing moves without error recovery.

### 11.1. Reindexing Between Two Routing Designs

When migrating from default routing to tenant-based custom routing:

- Create a **new index** with target mappings, primary/replica counts, and `_routing.required`.
- Build a pipeline that **reads from the source** and writes documents with the right `routing=tenant_id`.
- If using `_reindex`, carefully configure **destination routing preservation/override** and how the tenant key is extracted; by default `_reindex` does not automatically turn `tenant_id` into custom routing.
- Ensure **creates, updates, and deletes** occurring during migration are captured via transactional outbox/CDC, controlled dual-writes, or brief write pauses.
- Reconcile document counts, uniqueness, `tenant_id` values, and query/aggregation parity across both indices.
- Swap **read/write aliases** once the target index is verified, while monitoring drift and keeping a rollback plan ready.

Diagram:

```mermaid
flowchart LR
    DB[("PostgreSQL: source of truth")] --> EVT["Outbox / CDC"]
    EVT --> IX["Indexer: normalize tenant + routing"]
    IX --> V1[("events-v1: default routing")]
    IX --> V2[("events-v2: tenant routing")]
    API["Spring Boot Search API"] --> ALIAS["Alias events-read"]
    ALIAS --> V1
    ALIAS -. "Controlled cutover" .-> V2
```

The diagram illustrates a migration window; live systems do not have to dual-write v1 and v2 indefinitely. Depending on your source, you can backfill and replay catch-up events prior to cutover.

### 11.2. Aliases with Routing Work, but Do Not Replace App Rules

Elasticsearch supports aliases carrying index/search routing values. A per-tenant alias can encapsulate a routing key; however, **huge numbers of aliases** add metadata/management overhead, and aliases are not standalone security boundaries.

Before using routing aliases widely, evaluate:

- Alias/index naming and write targets (e.g., `is_write_index`).
- Whether search routing and indexing routing match.
- Write safety via aliases and cross-tenant query risks.
- Cluster state cost and alias creation/deletion lifecycles.

## 12. Java / Spring Boot Integration

Enforcing routing **consistently at the application layer** matters more than sprinkling query parameters across individual controllers.

### 12.1. Explicit Contracts for Identity and Tenant

A DTO representation:

```java
public record TenantEvent(
    String eventId,
    String tenantId,
    String eventType,
    String message,
    long amountMinor,
    String createdAt
) {}
```

Your repository/search gateway contract should enforce:

- `tenantId` comes from the **security context** or verified source, never unvalidated query strings.
- `routing` is derived from `tenantId` by a single shared helper.
- `_id` follows a stable rule, such as `tenantId + ":" + eventId`.
- Every Get, Update, and Delete passes that routing key.
- Tenant searches pass both routing and a Query DSL tenant filter alongside backend authorization checks.

### 12.2. Java API Client Example

Fluent **Elasticsearch Java API Client** example. Exact methods and overloads depend on the client version matching your Elasticsearch server:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.IndexResponse;
import co.elastic.clients.elasticsearch.core.SearchResponse;

public class TenantEventGateway {
    private final ElasticsearchClient client;
    private final String index = "tenant-events-v1";

    public TenantEventGateway(ElasticsearchClient client) {
        this.client = client;
    }

    public IndexResponse save(TenantEvent event) throws java.io.IOException {
        String tenantId = requireTenant(event.tenantId());
        String documentId = tenantId + ":" + event.eventId();

        return client.index(i -> i
            .index(index)
            .id(documentId)
            .routing(tenantId)
            .document(event)
        );
    }

    public SearchResponse<TenantEvent> searchTenant(
        String authorizedTenantId
    ) throws java.io.IOException {
        String tenantId = requireTenant(authorizedTenantId);

        return client.search(s -> s
            .index(index)
            .routing(tenantId)
            .query(q -> q
                .term(t -> t
                    .field("tenant_id")
                    .value(tenantId)
                )
            ),
            TenantEvent.class
        );
    }

    private String requireTenant(String tenantId) {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing tenant ID");
        }
        return tenantId;
    }
}
```

**Prerequisite for this example:** serialized JSON field names (`tenant_id`, `event_id`, etc.) must match the mapping; because Java records use camelCase, **configure serializers, annotations, or a matching DTO**. Do not assume the Java client automatically translates `tenantId` into `tenant_id`. Standardize serialization before running this code.

To prevent schema mismatches:

- Name Java record properties to match JSON field names, or
- Create a dedicated Elasticsearch DTO with mapper annotations, or
- Write explicit converters between domain models and JSON documents.

With Spring Data Elasticsearch, routing can be set on entities/annotations or via `ElasticsearchOperations`/`IndexQuery` depending on version. What matters is that **every write and read path uses the exact same routing**, including sync jobs and Bulk API calls. Always check compatibility between your Spring Data and Elasticsearch Java API Client versions.

### 12.3. An Easy-to-Miss Bug: Bulk Requests Missing Per-Action Routing

Bulk payloads use NDJSON, where routing belongs in **the action metadata line**, not inferred automatically from the JSON body. Example:

```http
POST /_bulk
{ "index": { "_index": "tenant-events-v1", "_id": "tenant-a:event-010", "routing": "tenant-a" } }
{ "event_id": "event-010", "tenant_id": "tenant-a", "event_type": "view", "message": "Viewed headphones", "amount_minor": 0, "created_at": "2026-11-29T10:00:00Z" }
{ "index": { "_index": "tenant-events-v1", "_id": "tenant-b:event-010", "routing": "tenant-b" } }
{ "event_id": "event-010", "tenant_id": "tenant-b", "event_type": "view", "message": "Viewed mouse", "amount_minor": 0, "created_at": "2026-11-29T10:01:00Z" }
```

Bulk payloads must be valid NDJSON ending with a newline when sent over HTTP clients. Formatting in Dev Tools may differ slightly from cURL.

A Bulk HTTP `200` response can still report `errors: true` with failed items. Inspect each item's `status` and `error`; if routing is omitted when required by the mapping, those items fail while sibling items succeed.

## 13. Security, Consistency, and Routing Boundaries

Routing improves performance and locality, yet three boundaries must still be protected:

**Access-control boundary:** Any request that merely appends `routing=tenant-b` without proper access checks could probe another tenant's data. Security must live in authentication, authorization, network/TLS, and application-layer tenant checks.

**Consistency boundary:** Tenant routing does not create multi-document transactions. Elasticsearch remains near real-time in visibility, and operations spanning shards or external systems do not automatically achieve strong consistency.

**Operational boundary:** Routing cuts fan-out, yet can overheat a single shard, slow relocations/recovery, and create unbalanced failure domains. For vector search and aggregations, load also depends on index structures and data distribution—not just document counts.

Pre-production checklist:

| Question | If Unanswered |
|---|---|
| How many docs/GB and writes/queries per second does the largest tenant generate? | Insufficient data to pick `routing=tenant_id` |
| What percentage of queries target one tenant vs. the entire index? | Unclear how much fan-out routing saves |
| If one tenant grows 10× in traffic, which shard overheats? | Must test skewed workloads and benchmark |
| Do clients pass routing across GET/UPDATE/DELETE and Bulk? | Risk of missing documents or creating duplicates |
| Is body `tenant_id` checked against authenticated identity? | Risk of data leaks or partition corruption |
| Can tenants transfer ownership or move to dedicated indices? | Need migration, reindex, catch-up, and rollback plans |
| Are node capacity and snapshot/restore verified? | Routing alone does not provide fault tolerance or recovery |

## 14. Practice Exercises

### Exercise 1 — Default Routing vs. Custom Routing

An index has 6 primary shards, and each tenant has 20,000 documents. Describe document placement when:

1. No `routing` is passed and `_id` is random.
2. `routing=tenant_id` is passed on all documents.
3. `routing=tenant_id + ":" + project_id` is passed.

For each option, analyze which shards are hit by whole-tenant queries vs. single-project queries, along with data-skew risks.

### Exercise 2 — Missing Document on GET

An indexer writes `_id=tenant-a:invoice-001` with `routing=tenant-a`. A read API fetches by ID without passing routing and fails / returns not found.

Identify the likely cause, how to verify via REST API, and how to fix the repository layer. Why does toggling `_routing.required` not remove the client's obligation to pass accurate routing?

### Exercise 3 — Mismatched Tenant and Routing

A document has `tenant_id=tenant-b` in `_source` yet was indexed with `routing=tenant-a`.

- What happens on `?routing=tenant-b` with `term tenant_id=tenant-b`?
- What happens on an index-wide query filtering only `tenant_id=tenant-b`?
- Design validation, quarantine/logging, and remediation for misrouted data.

### Exercise 4 — Analyzing a Hot Shard

A cluster has 8 primary shards and 1 replica. One tenant accounts for 70% of data and 80% of writes; the system uses `routing=tenant_id`.

1. Why won't adding replicas solve the write bottleneck?
2. Does adding data nodes automatically distribute that tenant evenly across primaries?
3. Compare partitioned routing, a dedicated index for the large tenant, and project-level routing.
4. Propose metrics demonstrating improvements in P95/P99 latency, throughput, and recovery.

### Exercise 5 — Partitioned Routing

Design a new index with 8 primaries and `routing_partition_size=2`. Ingest documents with `routing=tenant-large` and varied IDs.

- Use `_search_shards` to verify how many shard groups participate when querying with routing.
- Compare against standard custom routing hitting one shard group.
- Explain the trade-off between locality and load-spreading capacity.
- Check mapping/routing prerequisites and parent-child limitations.

### Exercise 6 — Migrating an Index to New Routing

A Spring Boot application currently runs a shared index with default routing and needs tenant custom routing.

Plan the migration: new index/mapping, reindex strategy guaranteeing proper destination routing, CDC/outbox for concurrent updates/deletes, reconciliation checks, controlled alias cutover, and rollback. Explain why **a single `_reindex` followed immediately by an alias swap** risks losing changes.

### Exercise 7 — Security Design

In a multi-tenant API, a user is authorized only for tenant A.

- Why must users never be trusted to supply `routing=tenant-b` directly?
- Design how tenant context is pulled from the security context and validated against `_source.tenant_id`.
- Distinguish Elasticsearch tenant filtering from authorization enforcement.
- Describe how to monitor and investigate queries or documents with anomalous tenant metadata.

### Exercise 8 — Choosing Strategy from Data Shape

You have 100,000 small tenants and 10 massive tenants; most queries target one tenant while 10% aggregate across all tenants. Propose at least two architectures and explain when to choose:

- Shared index with tenant routing.
- Shared index + dedicated indices for massive tenants.
- Partitioned routing or project-level routing.
- Default routing + filters if workload warrants it.

Explicitly state assumptions on storage, QPS, resources, skew, and migration paths as tenants grow.

## 15. Key Takeaways

- **Default routing** uses `_id`; one tenant's documents spread across shards.
- **Custom routing** co-locates documents by domain key onto one shard group under standard routing, reducing fan-out for domain-scoped queries.
- **Routing differs from filtering and authorization**: still enforce filters and backend access checks.
- **Data skew and hot shards** arise when data or workload concentrates unevenly; adding replicas does not turn one routing key into multiple primaries for writes.
- **Partitioned routing** spreads one routing key over a shard subset, trading higher fan-out and requiring upfront creation-time setup.
- **CRUD and Bulk** must supply consistent routing; identical `_id`s with different routing keys create unintended duplicate logical documents.
- **Reindexing, alias cutover, and data sync** require structured planning when changing routing or moving tenants; verify query results and document counts before completion.

Choosing routing should begin with **dominant query units, real tenant distribution, and growth trajectories**, before deciding whether to group or scatter data. In Java/Spring Data Elasticsearch applications, a consistent, well-tested routing policy is essential for both strong performance and accurate domain-scoped reads and writes.
