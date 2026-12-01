# Choosing Capabilities by Problem and Checking Limits of Each NoSQL Product

NoSQL databases are not interchangeable alternatives merely because they store data outside the traditional relational model. A system optimized for **full-text search** must handle language analysis and ranking; a **time-series** system must ingest continuous events, enforce retention policies, and compute windowed aggregations; a **vector** system must locate semantically nearby objects; a **graph** system must traverse multi-hop relationships. There are also key–value, document, and wide-column systems, each with distinct access paths and operational characteristics.

When selecting a product, the first question must be **“what must the application do with the data?”**, and only afterward “which products expose a supporting API?”. Two products both advertising “full-text search,” “vector search,” or “distributed transactions” do not necessarily share the same query semantics, accuracy levels, data-type limits, consistency guarantees, write costs, distribution mechanics, or recovery capabilities.

This lesson outlines a verifiable decision-making workflow:

1. Translate business requirements into access patterns and measurable criteria.
2. Identify the specialized capabilities genuinely needed.
3. List capabilities, prerequisites, and limits to verify against **the exact product, version, edition, and configuration**.
4. Test query behavior, boundary data, and failure cases using small fixtures.
5. Measure performance, resource consumption, and operational cost with representative workloads.
6. Select a technology or combination of technologies; document what is verified versus what remains an assumption.

The examples below use MongoDB, Redis, Elasticsearch/OpenSearch, time-series engines, vector databases, and graph databases to illustrate what questions to ask. **No fixed spec table applies universally across every product version.** Target figures listed are assumptions for a sample project, not default product limits or benchmark results.

## 1. Distinguish Business Capabilities from Database Product Categories

A development team might say “we need Elasticsearch” when the actual requirement is “users must find products by keywords despite typos and filter by price.” Or “we need a vector database” when the actual requirement is “find documents semantically similar to a user's question.” Product names are implementation choices; **the output contract** is what must be defined first.

| Initial statement | Translated into engineering problem | Signal for a specialized capability |
|---|---|---|
| “Smart product search” | Tokenization, word/phrase/fuzzy matching, attribute filtering, ranking | Full-text search / hybrid retrieval |
| “View last month's sensor data” | High-rate ingest, device + time filtering, windowed aggregates, retention | Time-series and time-partitioned storage |
| “Find stores near me” | Coordinate filtering within radius/polygon, distance sorting | Geospatial index / geographic queries |
| “Find similar articles” | Embeddings, nearest neighbors, metadata filtering, recall evaluation | Vector similarity search |
| “Find links between accounts” | Multi-hop edge traversal, edge-type filtering, frontier bounds | Graph traversal |
| “Read session state very fast” | Direct key lookup, TTL, atomic counters / conditional writes | Key–value |
| “Fetch orders with line items” | Aggregate retrieval, nested field queries, conditional updates | Document model |
| “Read latest events by device” | Partition keys, time clustering, partition size limits | Wide-column |
| “Aggregate billions of rows across dimensions” | Columnar scans, large aggregations, batch analytics | Analytical/columnar engine may fit better than OLTP NoSQL |

This table is a **capability selection guide**, not a rule that “every need mandates a separate database.” Many modern engines support more than one capability; relational databases can also support JSON, full-text, geospatial, or vector search. Evaluate whether a specific implementation satisfies your workload's **quality, speed, and operational** requirements.

## 2. Setting Up an End-to-End Scenario

Suppose an application managing products, user activity, and content recommendations includes:

- **Catalog:** each product has an ID, name, description, category, price, sales status, and extensible attributes.
- **Locations:** some products link to stores with coordinates and delivery zones.
- **Events:** every product view or search emits an event carrying user, product, and timestamp.
- **Content:** product descriptions or guides can be embedded to search for semantic similarity.
- **Relationships:** users favorite products, products share manufacturers, categories form hierarchies.

Illustrative **hypothetical targets for a practice exercise**:

| Need | Acceptance criteria to define |
|---|---|
| Read product details | Exact ID, returning status and price under business read/write guarantees |
| Keyword search | Top 20 results, filtering active items, p95 under 250 ms at target load |
| Find stores near point X | Results within radius, accurate CRS and units; p95 under 200 ms |
| Find similar products | Recall@10 meeting the team's threshold against ground truth |
| View-count charts | Per-minute data; up to 2 minutes of update lag tolerated |
| Relationship recommendations | Traverse up to 2 hops and return up to 20 matching items |
| Event ingestion | Zero loss of acknowledged records per contract, with retry handling |
| Operability | Meets RPO/RTO, verified restore capability, and acceptable cost bounds |

These millisecond/minute targets are hypothetical scenario figures, not default guarantees of any specific technology. You must also specify load, data size, topology, concurrency, hot data skew, and distributions to test them meaningfully.

## 3. Separate Requirements into “Correct Results” and “Fast Enough”

Never optimize latency before confirming whether queries return **the right result set**. Specialized capabilities have very different correctness criteria:

- **ID lookup:** exact values, tenant isolation, and access control.
- **Keyword search:** word segmentation, diacritics, typos, synonyms, and ranking evaluation.
- **Location search:** lat/lon ordering, distance units, radius/polygon boundaries.
- **Vector search:** similarity metric (cosine, dot product, Euclidean), recall, and filter interaction.
- **Time-series data:** time zones, late arrivals, duplicate events, window boundaries, and aggregation math.
- **Graphs:** edge direction, hop limits, distinguishing “no path” from “incomplete query.”
- **Operational writes:** atomicity, uniqueness, idempotency, update ordering, and retries.

A product can achieve great p95 latency yet fail because it drops filtered items, computes wrong radii, or violates transactional invariants. Evaluate two axes in parallel:

| Axis | Question | Evidence |
|---|---|---|
| **Semantic fit** | Do queries and updates express exact business meaning? | Sample fixtures with expected results, boundary tests |
| **Operational fit** | Does it run fast, accurately, and stably at expected scale? | Benchmarks, monitoring, failure drills, and restores |

Seeing a feature listed in marketing material is never sufficient proof that it passes both axes.

## 4. Full-Text Search: More Than Substring Filtering

A `name contains "phone"` check differs completely from a full-text search engine with analyzers, stemming, synonyms, fuzzy matching, ranking, and highlighting. When selecting a search engine, define exactly what users type and how results should be ranked.

Typical components:

1. **Analyzer/tokenizer:** splits text into tokens; language, punctuation, casing, and special characters affect output.
2. **Normalization:** standardizes text forms; never assume all languages share identical rules.
3. **Inverted index:** maps tokens to documents containing them.
4. **Relevance/ranking:** scores and sorts hits, e.g., via BM25 in some search systems.
5. **Filtering:** applies status, price, tenant, and category predicates without corrupting results.
6. **Update/refresh:** are newly updated documents searchable immediately, after refresh, or only by querying the primary source?

### 4.1. Elasticsearch/OpenSearch Query Example

The snippet below illustrates familiar Query DSL for compatible search engines; check exact mappings, analyzers, and API paths against your version.

~~~json
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "noise-canceling headphones",
            "fields": ["name^3", "description"]
          }
        }
      ],
      "filter": [
        { "term": { "tenantId": "t01" } },
        { "term": { "status": "ACTIVE" } },
        { "range": { "price": { "lte": 3000000 } } }
      ]
    }
  },
  "size": 20
}
~~~

In a sound index, `tenantId` and `status` are typically mapped as exact keywords; `price` as numeric; `name` and `description` as analyzed text fields. Writing `"name^3"` hints field weighting; it does not automatically guarantee good ranking quality.

**Limits to verify:**

- Which analyzers support your actual language and corpus? Does it handle Vietnamese, diacritics, and compound words as required?
- What syntax/performance limits apply to exact match, phrase, wildcard, fuzzy, n-gram, and synonyms?
- Are `text` and `keyword` separated cleanly for filtering, sorting, and aggregations?
- Is deterministic tie-breaking sort supported alongside relevance scores?
- What refresh/indexing lag and read-after-write guarantees apply?
- What cost do overly broad queries, high token counts, or heavy regexes incur?
- How does deep pagination work—point-in-time snapshots or cursors?
- Can ranking quality be evaluated on real query sets using NDCG, MRR, or Precision@K?

A fast query that ranks the wrong top-10 results fails search requirements. Build representative query sets and evaluate both **relevance** and latency.

## 5. Time-Series Capabilities: From Event Ingestion to Time Windows

Time-series data typically looks like:

~~~json
{
  "deviceId": "d42",
  "timestamp": "2026-11-14T08:00:00Z",
  "temperatureC": 26.8,
  "site": "north-warehouse",
  "quality": "OK"
}
~~~

Common needs: high-rate ingestion, reading by device over a time range, fetching latest samples, computing per-minute avg/min/max, retaining raw data for a window, and storing long-term aggregates.

Query planning flow:

~~~text
(deviceId = d42, time in [08:00, 09:00))
             ↓
Select time-based partitions/chunks/buckets
             ↓
Read matching points
             ↓
Aggregate by 1-minute windows
             ↓
Return 60 points for charting
~~~

### 5.1. Capabilities to Test

| Capability | Test case | Limits to uncover |
|---|---|---|
| High-rate ingest | 10,000 devices sending concurrently | Write throughput, batch size, backpressure |
| Tag/device filtering | Single device or site | Index/tag cardinality and partition skew |
| Windowed aggregates | Per-minute average | Handling of empty buckets, nulls, late data |
| Retention | Expire raw after 30 days | TTL/deletion granularity, compaction, space and timing |
| Downsampling | Keep hourly rollups for 1 year | Precision, lineage, backfill |
| Long-range queries | 1 hour, 7 days, 1 year | Chunks/partitions scanned and memory footprint |
| Late events | Yesterday's event arrives today | Are closed aggregates updated or frozen? |
| Duplicate data | Retry with identical event ID | Does upsert/dedup honor a stable identity key? |

Do not merely ask “does it have TTL?”—ask “does TTL count from **write time** or **event timestamp**, at what granularity does deletion happen, and how much lag can occur?” Likewise, “continuous aggregation” alone does not specify whether backfilled edits update old aggregates.

### 5.2. Conceptual Query Example

~~~sql
-- Illustrative SQL syntax; not guaranteed to execute verbatim on every engine.
SELECT
    time_bucket('1 minute', event_time) AS minute_bucket,
    avg(temperature_c) AS avg_temperature
FROM sensor_readings
WHERE device_id = 'd42'
  AND event_time >= :start_time
  AND event_time <  :end_time
GROUP BY time_bucket('1 minute', event_time)
ORDER BY minute_bucket;
~~~

`time_bucket` is a common function name in some engines; **it is not universal SQL supported by every time-series database**. On products with proprietary query languages, translate the business question into the target engine's native syntax.

Selectivity and performance typically hinge on **time + tag/partition key**, series distribution, scanned interval count, and retention/compression settings. A dedicated time-series engine excels on continuous streams, yet may fit poorly if your application primarily performs multi-entity transactional updates.

## 6. Geospatial Capabilities: Define Coordinate Systems and Distance Semantics

“Find stores within 3 km” cannot be evaluated accurately by comparing raw `latitude` and `longitude` scalars. Standardize **the coordinate reference system**, lon/lat order, units, and spherical distance rules.

GeoJSON typically represents a point as:

~~~json
{
  "type": "Point",
  "coordinates": [106.7000, 10.8000]
}
~~~

In GeoJSON, coordinate order is **[longitude, latitude]**, not [latitude, longitude]. Swapping them yields wrong distances or places points elsewhere.

MongoDB example with a GeoJSON point:

~~~javascript
db.stores.createIndex({ location: "2dsphere" });

db.stores.find({
  location: {
    $near: {
      $geometry: {
        type: "Point",
        coordinates: [106.7000, 10.8000]
      },
      $maxDistance: 3000
    }
  }
});
~~~

When querying GeoJSON with a `2dsphere` index, `$maxDistance` is specified in meters per MongoDB's contract. A radius query differs from “15-minute walk”: **geographic distance** ignores roads, traffic, bridges, rivers, administrative boundaries, and travel times.

### Limits to Verify

- Which geometries are supported: point, polygon, multipolygon, linestring, geometry collection?
- Which coordinate reference systems (CRS) are accepted? Must inputs normalize to WGS84/GeoJSON?
- Are distances measured in degrees, meters, or another unit? Spherical vs. planar?
- Are points exactly on a polygon/radius boundary treated as “inside” or “outside” by each predicate?
- How are polygons with holes, self-intersections, ±180° antimeridian crossings, or polar regions handled?
- Do combined filters on tenant, store status, and distance use indexes efficiently?
- Are there object caps, vertex complexity limits, or timeouts on huge polygons?
- What is index update latency under continuous movement, and how stable is distance sorting?

If the real requirement is **shortest path over a road network**, you need road-routing/graph tooling; a spatial index only handles point/region filtering.

## 7. Vector Similarity: Nearest Does Not Mean Exact

Vector search operates on numeric embeddings representing text, images, or other objects, often spanning hundreds or thousands of dimensions. Queries typically find the `k` vectors “closest” to a query vector under a chosen metric.

Conceptual flow:

~~~text
User question
    ↓ embedding model M version v3
Query vector q
    ↓
ANN/vector index: retrieve candidates near q
    ↓
Filter tenant, status, access permissions
    ↓
Optionally rerank and return top-k
~~~

Distance/similarity metrics:

- **Cosine similarity:** compares vector direction; common for text embeddings aligned with model normalization.
- **Dot product:** inner product; vector magnitude affects results unless normalized.
- **Euclidean distance:** geometric straight-line distance in vector space.

Never assume every embedding model uses cosine or every vector database scores on the same scale. **Embedding model, metric, and normalization** must form one consistent contract across indexing and querying.

### 7.1. Exact Nearest Neighbor vs. Approximate Nearest Neighbor

Exact nearest-neighbor search compares the query against all eligible vectors. ANN (approximate nearest neighbor) uses accelerating index structures that may **miss some true nearest neighbors**.

A common evaluation metric:

\[
\mathrm{Recall@K} =
\frac{|\text{TopK}_{\text{ANN}} \cap \text{TopK}_{\text{exact}}|}{K}
\]

If ANN top-10 shares 9 items with exact top-10, `Recall@10 = 0.9` on that query. Evaluate across diverse representative queries—including hard prompts, selective filters, fresh items, and tightly clustered vectors.

| Capability to ask about | Why it matters |
|---|---|
| Supported embedding dimensions | Cannot ingest vectors violating schema/length limits |
| Similarity metric | Rankings shift between cosine, dot product, and Euclidean |
| ANN index type and knobs | Governs memory, search speed, and recall |
| Metadata filtering | Pre- vs. post-ANN filtering affects correctness and latency |
| Hybrid lexical + vector | Queries with SKU codes, proper nouns, or keywords often need both |
| Vector updates/deletes | Impacts freshness, rebuilds, and storage |
| Multi-tenancy | Access filters must hold even when neighbors belong to other tenants |
| Batch indexing & backfills | Index build state and live query impact |
| Ranking explainability | May require reranking or highlighting evidence |

### 7.2. An Important Failure Case

Suppose a tenant T01 user searches for 10 similar products across a shared multi-tenant index. If the engine fetches global ANN top-10 and **post-filters** other tenants out, only two T01 products might remain even though 10 valid matches exist slightly farther away. Inspect query plans and filtering behavior, increase candidate expansion where viable, or partition/index per tenant when scale and semantics demand it.

Never assume “supports metadata filtering” automatically implies “always returns full valid top-k at constant recall and latency” under every distribution mode.

### 7.3. Changing Embedding Models Changes the Semantic Schema

Upgrading from model M-v2 to M-v3—even at matching dimensionality—alters vector coordinates and meanings. Comparing a new-model query vector against an old-model index yields nonsense. Track `embeddingModelVersion`, plan re-embedding/backfill, and manage overlap windows where two versions coexist.

Illustrative retrieval metadata document:

~~~json
{
  "documentId": "doc-771",
  "tenantId": "t01",
  "embeddingModelVersion": "m-v3",
  "sourceVersion": 12,
  "textChecksum": "sha256:...",
  "indexedAt": "2026-11-14T08:30:00Z"
}
~~~

These fields aid reconciliation; by themselves they do not guarantee synchronization without disciplined update/version/repair workflows.

## 8. Graph Capabilities: Hop Limits, Degree Skew, and Expansion Cost

Graph traversal shines when business questions probe **multi-step relationships**: who knows whom, shared devices, co-purchased products, or accounts linked across a transaction chain.

Illustrative Cypher syntax:

~~~cypher
MATCH (a:Account {id: $accountId})-[:USES]->(d:Device)
      <-[:USES]-(other:Account)
WHERE other <> a
RETURN DISTINCT other.id AS relatedAccountId
LIMIT 100;
~~~

This is a 2-hop query through `Device`. Needed graph capabilities go far beyond “arrow syntax.” Verify:

- Are directed edges, edge labels, edge properties, path matching, and variable-length paths supported as needed?
- Are start-vertex lookups indexed cleanly?
- When hitting a hub with millions of edges, how do frontier caps and latency behave?
- Does `LIMIT 100` still traverse millions of candidates before cutting off?
- When traversals cross shards or regions, how many RPCs, network bytes, and dependency hops occur?
- When a shard times out, is “no path found” distinguished from “indeterminate result”?
- What atomicity/consistency guarantees govern edge writes/deletes across partitioned vertices?
- Does the OLTP engine handle global graph algorithms (connected components, PageRank), or is a separate analytics pipeline needed?

A graph engine may excel at 2-hop lookups from one ID yet struggle if asked to aggregate billions of edges continuously inside the same transactional cluster. **Traversal depth and vertex degree distribution** usually dominate cost far more than raw vertex count.

## 9. Key–Value Capabilities: Caches, Sessions, Counters, and TTLs

When access patterns mostly look up one value by full key, key–value stores are straightforward candidates. Redis example:

~~~redis
SET cache:product:v4:t01:p42 "{\"name\":\"Keyboard\",\"status\":\"ACTIVE\"}" EX 300
GET cache:product:v4:t01:p42
INCR metrics:catalog:view:20261114
~~~

Yet “supports `GET` and `SET`” leaves vital questions unanswered:

| Need | Questions about limits and behavior |
|---|---|
| Cache | Hit/miss rate, TTL, eviction, stale data, cache stampedes |
| Session | How durable is state; does losing a node lose sessions? |
| Counter | Atomicity of INCR, cluster-wide accuracy, hot keys |
| Distributed lock | Set-if-absent/expiry; owner tokens, fencing, network partitions, clock drift |
| Pub/Sub / streams | Delivery guarantees, ordering, replay, consumer groups, retention |
| Rate limiting | Clock source, windowing, Lua/transactions, distributed consistency |
| Collection under one key | Big keys, O(N) scans, size limits |
| Multi-key operations | Do keys share a shard/slot; what are cross-shard semantics? |

For instance, `SET lock:key token NX PX ...` builds a temporary lease, yet **does not automatically provide a safe distributed mutex for high-consequence actions**: handle lease expiration while a client is still working, owner tokens, conditional releases, and fencing tokens at the target resource.

Similarly, Redis caches offer persistence options, yet you should never assume a cache provides transactional durability and consistency as a primary system of record without proving it.

## 10. Document Capabilities: Nested Fields, Arrays, and Transactions

Document databases fit when applications read and write an **aggregate** such as an order containing line items, shipping addresses, and price snapshots. Criteria to confirm:

- Can nested fields be queried via dotted paths?
- Can scalar or object arrays be indexed and matched by element?
- Can predicates distinguish matching **the same array element** vs. different elements?
- Do compound equality, sort, and range queries leverage compound indexes?
- What are practical document size limits and index entry limits?
- Under what conditions are single-document atomicity and multi-document transactions supported?
- Are safe schema evolution, validation, and versioning supported?

MongoDB example:

~~~javascript
db.orders.createIndex(
  { customerId: 1, createdAt: -1 },
  { name: "ix_orders_customer_recent" }
);

db.orders.find({ customerId: "c42" })
  .sort({ createdAt: -1 })
  .limit(20);
~~~

For an `items` array, finding a single line item with both SKU-A and quantity at least 3 requires matching **the same element**:

~~~javascript
db.orders.find({
  items: {
    $elemMatch: {
      sku: "SKU-A",
      quantity: { $gte: 3 }
    }
  }
});
~~~

Omitting `$elemMatch` and placing two independent conditions on `items.sku` and `items.quantity` lets one document match across two different line items. **Having a feature is not enough; you must use exact semantics.**

Multi-document transactions may be supported by a document database, yet still carry latency costs, configuration prerequisites, and scope limits. Avoid assuming either “NoSQL never has transactions” or “having transactions means distributed operations carry zero trade-offs.”

## 11. Wide-Column Capabilities: Partitioned Reads and Ordered Clustering

For logs or events with known access keys, wide-column engines such as Cassandra/ScyllaDB can fit well. Design centers on **partition keys** and **clustering columns**.

CQL model example:

~~~sql
CREATE TABLE access_by_user_day (
    tenant_id text,
    user_id text,
    bucket_day date,
    occurred_at timestamp,
    event_id uuid,
    action text,
    PRIMARY KEY (
        (tenant_id, user_id, bucket_day),
        occurred_at, event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
~~~

Query reading the 20 latest events in one day:

~~~sql
SELECT occurred_at, event_id, action
FROM access_by_user_day
WHERE tenant_id = 't01'
  AND user_id = 'u42'
  AND bucket_day = '2026-11-14'
LIMIT 20;
~~~

Limits to verify:

- Do filters supply the full partition key and valid clustering prefixes per engine rules?
- Can an active user create oversized or hot partitions?
- How do hourly/daily buckets affect fan-out on long-range historical queries?
- Do secondary indexes, materialized views, or LWTs/transactions fit the exact use case?
- Do consistency levels and replication factors meet read-after-write needs?
- How do TTLs, tombstones, compaction, and repairs affect historical reads?

Never force a wide-column store into an ad-hoc analytics role filtering arbitrary columns with arbitrary JOINs. If a new screen introduces a different access pattern, plan a separate read table/projection and sync path.

## 12. When a Product Advertises “Multi-Model”

A multi-model product may offer document + graph, document + vector, key–value + search, or other combinations inside one ecosystem. Reducing system sprawl is valuable, yet **a feature label does not prove parity in quality or limits with specialized engines**.

Take a document database with a vector index: for moderate vector counts and simple metadata filters, it may work great. Yet for hundreds of millions of vectors, strict recall under complex filters, frequent reindexing, and high search concurrency, you must still benchmark and verify exact configuration limits.

Conversely, splitting every capability into separate specialized products introduces **data sync, operations, security, backup, training, and on-call costs**. No single optimal database count applies universally.

Separate three questions:

1. Can the product **express the query**?
2. Can it **meet SLOs and correctness** on real data and load?
3. Can your team **operate and evolve it** within practical constraints?

If one engine satisfies all three, adding another database just for appealing bullet points adds unnecessary complexity.

## 13. Capability Selection Matrix by Access Pattern

The table below is strictly an **initial candidate filter**. “Worth evaluating” does not guarantee any product satisfies all requirements.

| Primary access pattern | Capability group to evaluate | Critical keys/data | Decisive test |
|---|---|---|---|
| `GET` by ID, TTL, counter updates | Key–value | Key, TTL, value size | p99, hit/miss, hot keys, persistence |
| Aggregates with nested fields | Document | Document ID, dotted paths, arrays | Query explain, index size, update semantics |
| Events by user and time | Wide-column / time-series | Partition key, timestamp, bucket | p95, partition skew, retention |
| Windowed metric aggregations | Time-series | Tags/series, time range | Ingest, downsampling, late events |
| Relevance-ranked text | Full-text search | Text, analyzers, filters | MRR/NDCG, p95, refresh lag |
| Radius or polygon search | Geospatial | WGS84 coords, geometry, filters | Boundary error, distance, query p95 |
| Semantic top-k | Vector | Embedding model, metric, metadata | Recall@K, filter correctness, p99 |
| 2–4 hop relationships | Graph | Vertex/edge types, start ID | Frontier growth, remote hops, correctness |
| Multi-dimensional full-set rollups | Analytical engine | Columns, time partitions, batches | Scan throughput, concurrency, cost |

For combined requirements—such as “find the 10 nearest stores whose description contains ‘coffee’”—verify whether **geo and full-text compose** inside one query with accurate ranking and filtering. Two features supported individually do not always compose efficiently.

Another example: “find similar documents strictly in tenant T01, active only, then sort by price.” Test the vector index, metadata filter, exact sort, and pagination **together**. Never extrapolate composite behavior from separate feature checklists.

## 14. Grouping Product Limits into Six Categories

When reviewing product documentation, categorize limits before evaluating:

| Limit category | Example questions | Risk if unchecked |
|---|---|---|
| **Hard limits / schema** | Max doc/value size, vector dims, key length, field/index caps, geometry types | Write failures or unrepresentable data |
| **Query semantics** | Supported operators, JOIN/traversal, sorting, filters, transactions/consistency | Wrong results or unexpressible business logic |
| **Scale / performance** | Ingest throughput, index build speed, shard imbalance, scan caps | p95/p99 spikes as load or data grows |
| **Distribution / failure** | Replicas, failover, cross-region, read freshness, quorum, recovery | Data loss, stale reads, or missed RTO |
| **Product / edition / tier** | Features gated to enterprise, cloud plans, or plugins; quotas/regions | POC works while production hits paywalls/limits |
| **Operations / lifecycle** | Backfills, reindexing, upgrades, backup/restore, retention, metrics | High ops pain, downtime, or runaway costs |

Distinguish clearly among:

- **Hard limit:** threshold rejected or unsupported by the engine/API.
- **Operational limit:** **lower** ceiling set by your team to keep latency and cost acceptable.
- **Observed limit:** ceiling measured in **one specific test** under a specific version, config, and dataset.

An engine allowing millions of rows in an index does not guarantee hitting your p99 target at your write rate. Conversely, a slow small benchmark may stem from poor mappings, queries, drivers, or test config rather than a permanent engine flaw.

## 15. Why Exact Version, Edition, and Deployment Mode Must Be Recorded

Claims like “Product X supports vector search” or “Product Y has distributed transactions” omit at least four critical details:

1. **Exact version** of server/cluster, plugins, and client/drivers.
2. **Edition / service tier**: community, commercial, or specific managed plan.
3. **Topology**: single node, replica set, sharded cluster, single- vs. multi-region.
4. **Active configuration**: index types, feature flags, consistency/replication settings, memory, and quotas.

For example, a feature might work on a single node yet carry restrictions when sharded; an index might accelerate equality while failing a requested sort; a new server feature may lack support in an older client driver.

When marketing claims and API behavior seem to conflict, **consult exact version docs, feature matrices, release notes, and run small experiments** before locking in architecture. Never fill in limits using numbers from old blog posts or sibling products.

## 16. Per-Product Feature Verification Workflow

For each candidate feature, create a **capability record** capturing requirements, evidence, limits, and status. Example:

~~~yaml
capabilityId: "catalog-fulltext-with-filter"
businessQuestion: "Find 20 relevant active products in the current tenant"
mustHave:
  - "Correct tenant and status filter"
  - "Vietnamese text handling per test queries"
  - "Stable pagination"
  - "Freshness within the agreed window"
candidate:
  product: "<product-name>"
  serverVersion: "<exact-version>"
  edition: "<edition-or-managed-tier>"
  topology: "<nodes-shards-replicas-regions>"
evidence:
  officialDocs: "<version-specific-doc-reference>"
  reproducibleQuery: "<test-script-or-query>"
  expectedResultFixture: "<fixture-name>"
  benchmark: "<measurement-report>"
openQuestions:
  - "Effect of rare filters on ranking and p99"
  - "Rebuild and rollback procedures"
decision: "UNVERIFIED"
~~~

Placeholders in angle brackets are fields to fill in, not verified numbers. Every record needs an owner and verification date, as capabilities shift across upgrades and plans.

### Verification Sequence

1. **Write the query/update contract** in business terms with expected outputs.
2. **Lock down product/version/edition/topology** for both POC and production.
3. **Read version-exact official docs**: APIs, feature availability, constraints, known limitations, upgrade notes.
4. **Build a small fixture** covering missing fields, duplicate values, special characters, multi-tenant filters, and time boundaries.
5. **Run reproducible queries/updates**, capturing inputs and actual outputs.
6. **Test edge cases**: nulls, arrays, long text, boundary coordinates, mismatched vector sizes, hot keys, graph hubs.
7. **Test required distributed configs**: replicas, shards, consistency levels, node failures, and data freshness.
8. **Benchmark with representative data and load**, measuring both speed and resource usage.
9. **Record scoped conclusions**: what is verified, what remains unknown, and when to re-test.

A successful single-node POC never proves multi-region consistency or failover semantics. Clearly separate “tested” from “documented only” in decision records.

## 17. Boundary Tests That Expose Differences Between Two Products

Two systems may return identical results on simple data yet diverge on edge cases. Fixtures should probe cases like:

| Capability | Boundary input | Behavior to verify |
|---|---|---|
| Full-text | “cafe”, “cà phê”, compound words, typos, stopwords | Do analyzers/ranking handle Vietnamese properly? |
| Exact filters | Missing field, `null`, empty string | Do results follow missing-data rules? |
| Time-series | Timestamp at exact 00:00 UTC, late events, duplicates | Do buckets and aggregates count accurately? |
| Geospatial | Points right on boundaries, swapped lat/lon | Are CRS/units and predicates accurate? |
| Vector | Tied embeddings, selective filters, mixed model versions | Are recall and access filters accurate? |
| Graph | Supernodes, cycles, bidirectional edges, shard timeouts | No double-counting, bounded traversal, clear errors? |
| Key–value | Large values, expired TTLs, hot keys, retries | Timeout, eviction, and idempotency behavior? |
| Document | Two array elements satisfying two separate conditions | Does the predicate enforce matching the same element? |

In particular, **never skip tenant/authorization tests**. If a search or vector index holds multi-tenant data, verify filters hold strictly and never leak data via hits, autocomplete suggestions, caches, or error messages.

## 18. Checking Syntax Alone Is Never Enough

A query that parses and runs cleanly can still execute via a terribly expensive plan. Example:

~~~text
Input: top-20 products whose names match query
  ↓
Index only narrows to 20 million candidate matches
  ↓
Engine must sort all 20 million matches by another field
  ↓
Returns 20 items, while p99 latency spikes sharply
~~~

Therefore, for every **semantically** verified capability, also inspect:

- **Query plan or profiler:** does it use the right index, or trigger collection scans, heavy sorts, aggregations, or remote calls?
- **Candidate expansion:** how many vectors does ANN inspect, how many graph edges are traversed, how many intermediate search docs are scored?
- **Network hops:** is there scatter/gather across shards or regions?
- **Write amplification:** how much do extra indexes/projections slow INSERT/UPDATE/DELETE?
- **Memory/CPU/I/O:** which operations trigger cache misses, compaction, GC pauses, or queue buildup?
- **Data movement:** how much bandwidth and egress do backfills, reindexes, and failovers consume?

Never equate **“has an index” with “queries are always fast.”** Indexes only help when matched to filters, sorts, and data distributions. Read-optimized projections also carry sync and schema-evolution overhead.

## 19. Testing Specialized Capabilities in Two Measurement Layers

An experiment plan should separate two distinct phases.

### 19.1. Phase A — Semantic Conformance

This phase verifies correctness and determinism:

~~~text
Small fixture with expected outputs
   |
   +-- Keywords / analyzers / relevance
   +-- Tenant, price, status filters
   +-- Geo: distances, polygons, boundaries
   +-- Vector: brute-force exact baseline, metrics, metadata filters
   +-- Time: UTC windows, late events, deduplication
   +-- Graph: edge direction, cycles, max depth
   +-- Writes: uniqueness, retries, concurrent updates
   |
   v
Record PASS / FAIL / NEEDS INVESTIGATION
~~~

For vectors, use a small subset where brute-force exact kNN provides the reference baseline for ANN; for geospatial, verify point distances and inside/outside boundaries independently. For search relevance where no single deterministic answer applies, use relevance-graded query sets reviewed by domain experts.

### 19.2. Phase B — Performance and Operations

Once queries are proven right, measure at representative scale:

| Metric group | What to measure |
|---|---|
| Latency | End-to-end p50/p95/p99 per query type |
| Throughput | Completed requests/sec vs. offered load |
| Correctness | Error rate, recall, missing/stale hits, duplicate events |
| Freshness | Indexing/replication/projection lag |
| Resources | CPU, RAM, disk I/O, network, storage, cache |
| Index efficiency | Index size, build time, keys/docs/candidates scanned |
| Scale behavior | Shard skew, hot keys/partitions, batch sizes, fan-out |
| Cost | Nodes, licenses, storage, backups, network egress |
| Durability | Failover behavior, RPO/RTO, verified restores |

Never lump a full-text search p95 next to a key–value GET p95 and conclude “Product A is faster than B”—they serve different functions and response sizes. Benchmarks must compare **equivalent business paths**, or state differences explicitly.

## 20. Architecture Example: One Authoritative Source and Multiple Read Paths

Suppose a system stores the **product catalog** in an authoritative transactional store, while serving specialized queries via search, vector, or cache indexes.

~~~mermaid
flowchart TD
    A["Product Command API"] --> B["Authoritative catalog store"]
    B --> C["Replayable Outbox or CDC"]
    C --> D["Search projection"]
    C --> E["Vector / semantic projection"]
    C --> F["Cache invalidation or refresh"]
    D --> G["Keyword + filter API"]
    E --> H["Semantic search API"]
    B --> I["Product detail API"]
    F --> J["Cached read API"]
~~~

This diagram shows **one architectural option**, not a mandate to deploy all four systems. If a single product covers all access patterns well, fewer tiers stay simpler. When combining multiple systems, define:

- Who is the **source of truth** for products, prices, statuses, and permissions?
- When a product is discontinued, within what window must search/vector/cache reflect it?
- Do change events carry IDs and versions so consumers handle retries and out-of-order arrivals?
- If a consumer misses events, can projections be backfilled/rebuilt from the source?
- If an index lags on a product, does the API return incomplete results, monitor lag, or fall back?
- If search returns a stale price, which store does the final pre-checkout check read?
- Must backups/restores of projections align tightly in time with the authoritative source?

**Direct dual writes** from the app to two stores without replay or reconciliation easily drift when one write succeeds and the other fails. Outbox/CDC patterns are common solutions, though they still require deduplication, ordering, replay, poison-message handling, and schema evolution.

### 20.1. Data Freshness Is a Contract

Example catalog SLA commitments:

- Exact price and stock at order confirmation: read from the operational source with matching guarantees.
- Search results may reflect status updates up to a few seconds late per agreement.
- Vector recommendations may update in batches if real-time freshness is unnecessary.
- Product caches must invalidate promptly on sensitive updates.

State **acceptable lag bounds explicitly**—never wave it away as “eventual consistency is fine” without specifying how long or for which cases.

### 20.2. Data Versions and Out-of-Order Events

Suppose product `p42` has two updates:

~~~text
v11: status = ACTIVE
v12: status = DISCONTINUED
~~~

If a consumer receives v12 and later receives v11 again on retry, the projection must not revert to ACTIVE. Store versions and enforce **accept only newer versions** via engine-supported conditional writes; when updates come from multiple sources, establish consistent versioning rules rather than trusting client clocks.

## 21. When One Database Suffices vs. When to Split Specialized Engines

Compare total cost of ownership, not just single-query latency:

| Option | Best fit when | Costs / risks |
|---|---|---|
| Single engine handles all queries | Moderate scale, adequate features, small ops team | One engine carries mixed workloads; secondary features may hit limits |
| Primary store + search | Needs strong relevance, analyzers, and specialized filters | Projection lag, reindexing, state sync |
| Primary store + vector | Needs semantic retrieval or hybrid search | Embedding lifecycle, ANN recall, filter semantics |
| Primary store + time-series | Massive event streams, specialized rollups/retention | Ingest pipeline, timestamp/duplicate/late-event handling |
| Primary store + graph | Multi-hop relationships are a core feature | Maintaining edge/vertex projections, consistency, graph ops |
| Multiple specialized systems | Each workload is large, distinct, and has strict SLAs | Multiple clusters, security, backups, costs, incident triage |

For example, a small app with a few thousand products rarely needs a standalone vector database if full-text and filters suffice. Conversely, when semantic retrieval is core at huge scale with tight recall/latency targets, evaluating a specialized vector engine makes sense.

A pragmatic rule: add another engine only when **evidence** shows simpler architectures cannot meet required functionality or when single-engine operational costs become unacceptable.

## 22. Traps When Reading Product Feature Lists

| Hasty claim | Why it is insufficient | What to verify |
|---|---|---|
| “Has full-text index” | May lack suitable analyzers or ranking | Vietnamese query suite, MRR/NDCG, filters, refresh |
| “Has vector search” | Unclear recall, metrics, filtered ANN, model lifecycle | Recall@K, latency, dimensions, versioning |
| “Has geo queries” | CRS, units, and geometry support may differ | Boundary points/polygons, distances, performance |
| “Has time-series” | Late events, retention, and downsampling vary | Window semantics, TTL, series cardinality |
| “Has graph traversal” | Distributed behavior and supernode limits unclear | Hop depth, remote RPCs, failure behavior |
| “Has distributed transactions” | Isolation, scope, and limits depend on topology | Concurrent edits, node failures, retry/idempotency |
| “Has TTL” | Does TTL count from write time or event time? | Expiry semantics, tombstone/eviction impact |
| “Scales horizontally” | Hot keys/shards, global sorts, or cross-region can bottleneck | Workload skew, p99, resharding |
| “1 million records very fast” | Record size, distribution, and query mix unspecified | Representative data/load, end-to-end metrics |
| “Cloud managed means zero ops” | Still need schemas, indexes, backups, quotas, alerts, migrations | Runbooks, restores, costs, ownership |

A feature checklist never replaces **task-specific testing**. When a fixture fails correctness, revisit semantics, schemas, or technology choice—even if benchmark throughput looks fast.

## 23. Practice Lab: Building a Decision Table for a Product Search System

**Scenario:** An application holds 2 million products, several million view events per day, and multiple tenants. Users search by keyword, filter by location, receive similar-item recommendations, view product details, and check hourly view counts. Data sizes and traffic are **hypothetical scenarios** for this exercise.

### Part A — Write Measurable Requirements

1. Define queries using ID, text, geo, vector, and time-series. Specify inputs, outputs, filters, and sort order for each.
2. Identify which outputs require exactness versus which tolerate approximation or lag; quantify allowed lag.
3. Propose p95 latency and error-rate SLOs per API; state expected load and payload sizes.
4. Define tenant boundaries, fields permitted in search/recommendations, and which events hold sensitive data.

### Part B — Select Capabilities and Candidate Products

Build a matrix covering at least three products or product groups. **Never assume one product must win the entire problem.**

| Requirement | Capability to prove | Decisive test |
|---|---|---|
| Keyword search | Analyzers, phrase/fuzzy, filters, ranking | 100-query suite with relevance judgments |
| Nearby search | Geo points, radius, distance, sort/filters | Boundary cases and valid coordinate dataset |
| Similar items | Vector metric, top-k, tenant filter | Exact baseline, Recall@10, p99 |
| View statistics | Event ingest, windowed aggregates, retention | Late events, duplicates, 1/7/30-day ranges |
| Product reads | ID lookup, price/status consistency | Concurrent updates, read-after-write |
| Product links | Graph links or simple projections | 1-hop/2-hop, supernode/fan-out |

Record exact version/edition/topology. Without official verification for a feature, mark it **UNVERIFIED**; never mark “supported” from marketing copy alone.

### Part C — Build Fixtures and Boundary Tests

- Create two similarly named products, one word with diacritics and one without; test analyzer and ranking behavior.
- Place stores right around the 3 km radius edge; test units and coordinate order.
- Create 100 simulated embeddings with exact computable distances and compare ANN against exact top-k.
- Create events at exact `00:00:00Z`, an event one day late, and a duplicated event.
- Create identical `productId` values across two tenants per app ID rules and confirm every filter and cache preserves tenant isolation.
- Delete or update a product's status; measure how long search/vector/cache take to reflect the change.

**Outputs** must document expected results, actual results, and explanations for any discrepancy—not merely screenshots of happy paths.

### Part D — Benchmark

Design load tests with realistic distributions: hot vs. long-tail products, short vs. long queries, large vs. small tenants, steady vs. bursty events. Measure:

- Observed p50/p95/p99, error rates, timeouts, and achieved throughput.
- Search precision/recall or relevance metrics.
- Post-update index/replica/projection lag.
- Scanned candidates, touched shards, returned bytes.
- CPU/RAM/I/O/network, index footprints, rebuild times.
- Resilience when shutting down a replica or disconnecting a projection in a test environment.

Set **numeric acceptance thresholds** per capability beforehand. When thresholds fail, vary only one major dimension per run: query, index, schema, topology, or workload. Archive raw metrics and configs for reproducibility.

### Part E — Finalize the Decision

Write a decision summary per capability:

~~~text
Problem and queries:
Options evaluated:
Version / edition / topology:
Verified semantics:
Documented official limits:
Observed limits during testing:
Sync and operational cost:
Rationale for selection / rejection:
Scope limits of this conclusion:
Triggers to re-evaluate in the future:
~~~

Never write “chose X because it is popular.” Justify with **exact requirements met, tests passed, trade-offs accepted, and conditions that would reverse the decision**.

## 24. Self-Check Questions

1. Why is “supports full-text search” insufficient to guarantee Vietnamese search and relevance meet requirements?
2. Why can ANN vector outputs differ from exact top-k, and which metric quantifies that gap?
3. How can a tenant-filtered vector query lose recall if filtering is not integrated properly into search?
4. When finding stores within 3 km, how must coordinates, units, and road routes be separated?
5. With late-arriving time-series events, how does a 30-day TTL from write time differ from retention by event time?
6. Why does supporting 2-hop graph traversal not guarantee fast queries across supernodes and multiple regions?
7. When the source catalog sets status to INACTIVE while search still shows ACTIVE, how should the system honor freshness SLAs and protect checkout?
8. How do “hard limits,” “operational limits,” and “observed limits” differ?
9. Why must exact version, edition, topology, and driver be recorded when verifying a feature?
10. Once a multi-model product satisfies query syntax, what else must be verified before replacing a specialized engine?
11. Why must INSERT/UPDATE/DELETE costs also be measured when adding an index for faster reads?
12. What can and cannot a single-node POC prove about failover, consistency, and cross-region behavior?
13. When using outbox/CDC to sync projections, how must duplicate events and out-of-order updates be resolved?
14. Why is an identical 100 ms p95 across two engines insufficient to treat them as equivalent if data, query mix, correctness, and resources differ?

## 25. Operationalizing the Decision

Selecting specialized capabilities is an iterative loop, because **workloads, data, vendors, and versions always evolve**. When a product grows from hundreds of thousands to tens of millions of records, gains massive tenants, or undergoes a major version upgrade, previously verified limits must be re-measured.

An operations team should maintain:

- **Capability register:** requirements, product/version/edition, verified features, known limits, and owners.
- **Benchmark baseline:** fixtures, seeds, workloads, p95/p99 results, search quality, and costs.
- **Schema/index record:** indexes, vector dimensions, analyzers, partition keys, and backfill steps.
- **Data ownership map:** authoritative sources, projections, sync paths, freshness SLOs, and reconciliation checks.
- **Runbooks:** lag detection, index repair, rebuilds, failovers, restores, and correctness verification.
- **Re-evaluation triggers:** data thresholds crossed, shifting query patterns, rising costs, dropping recall/relevance, or edition/version changes.

A sound decision answers **which capability serves which requirement, what evidence verified its limits, what operational cost it entails, and which signals indicate when to revise the design**. That is how to select specialized NoSQL models systematically without treating product names as default answers.
