# Choosing a Specialized Store When Access Patterns Are Well-Defined and Measurable

## 1. One System, Multiple Read Needs: Should You Add Another Data Store?

Suppose a Java platform stores equipment profiles and maintenance orders in MongoDB, uses Redis for caching, Cassandra for large-scale event sequences, and Neo4j for certain equipment–site relationships. The product team introduces four new requirements:

1. On the operations screen, per-device temperature charts must show **30 days of data** at 1-minute resolution.
2. Support agents need to search tickets by **keywords, typos, context, and relevance ranking**.
3. Engineers need to find equipment indirectly linked to a faulty component across **multiple relationship hops**.
4. Management wants to analyze revenue, device failures, and resolution times across **multiple dimensions over historical data**.

Those requirements look like time-series, search, graph, and analytical stores respectively. Yet concluding "we must deploy four new stores" is premature. A well-indexed MongoDB aggregation might satisfy the current chart; the existing Neo4j instance might handle the traversal; an aggregated read model in Cassandra might cover several queries.

**Choosing a specialized store is a conditional investment decision**, not a knee-jerk reaction to a feature label. Add one only when access patterns are defined, backed by real measurements, and expected benefits exceed the cost of operating another distributed system.

This lesson belongs to the **Specialized Stores** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. The module examines how Java applications access document, key–value, wide-column, and graph NoSQL models using MongoDB, Redis, Cassandra, and Neo4j, while evaluating indexing, consistency, transactions, scaling, and error handling. This lesson focuses on **defining access patterns, measuring workloads, comparing alternatives, and making verifiable decisions**; technology examples serve solely to illustrate those criteria.

After this lesson, you can:

- Write an **access-pattern contract** instead of a vague "needs fast queries".
- Identify when search indexes, time-series, vector, graph, or analytical/columnar stores are warranted versus when existing stores suffice.
- Set SLOs for p95/p99 latency, throughput, freshness, query accuracy, availability, retention, authorization, and budget.
- Design fair benchmarks with production-like data, skew, concurrency, and query mix.
- Build versioned/checkpointed read projections from source data without splitting into conflicting sources of truth.
- Calculate total cost of ownership, vendor lock-in risks, Java client complexity, and migration/rollback steps.
- Author an architecture decision record (ADR) with explicit **go/no-go** criteria rather than a wishlist of favorite technologies.

> **Principle:** A specialized store is a sound choice when it **solves a critical, measured access pattern** with **acceptable consistency and risk** at **total cost below its benefit**. No single store optimizes every query type simultaneously.

## 2. Start with Access Patterns, Not Database Names

### 2.1. What Is an Access Pattern?

An access pattern describes **who reads what data, by which keys/filters/sorts, how much data, and under what SLA**. Example:

~~~text
Query ID: TELEMETRY-01
Actor: operations engineer within one tenant
Input: tenantId, deviceId, fromTime, toTime, resolution
Output: 1-minute buckets (count/min/max/avg temperature)
Window: last 30 days
Read concurrency: 300 concurrent queries at peak hours
Freshness: latest data lags at most 15 seconds
Latency objective: p95 <= 250 ms at service API
Retention: raw 90 days, aggregates 24 months
Authorization: tenant + device access permissions
Consistency: eventual acceptable; missing buckets must be flagged
~~~

All numeric figures above are **illustrative targets**, not benchmark outputs or universal defaults. In real decisions, derive them from product SLAs, traces, and growth forecasts.

A vague request like "ingest telemetry very fast" fails to specify whether queries read by device + time, scan all devices, compute rolling averages, or trigger real-time alerts. Those four goals may call for different storage layouts, aggregations, and compute paths.

### 2.2. Query Specification Template

| Field | Questions to Answer | Example |
|---|---|---|
| Consumer | User API, batch job, alerting system? | Operations dashboard |
| Access key | Known ID/tenant or broad search? | `tenantId + deviceId` |
| Predicates | Range, equality, text, vector, graph traversal? | `timestamp BETWEEN a AND b` |
| Sorting | By time, value, or relevance? | `timestamp DESC` |
| Size | How many records scanned vs returned? | 1,000,000 raw, 1,440 buckets |
| Read load | Concurrent QPS, bursts, p95/p99? | 200 QPS, p95 250 ms |
| Write load | Events/s, avg/peak, payload size? | 20,000 points/s |
| Freshness | Maximum tolerable lag? | 15 seconds |
| Correctness | Exact, approximate, recall@k, snapshot? | Near-exact aggregates |
| Authorization | Tenant, sensitive fields, edge ACLs? | User sees only assigned devices |
| Lifecycle | TTL, archive, deletion, compliance? | Raw 90 days |
| Growth | 3/12/24 months, skew/hot keys? | 5× growth in 1 year |
| Cost | Monetary and on-call budget? | Cost/query, 2-person ops team |

**When QPS or real data volumes are unknown**, state explicit assumptions and add measurement steps to confirm them. Never label a guessed number as "observed production load".

### 2.3. Distinguish Keyed Lookups from Exploratory Queries

~~~text
Known key:
    GET order by tenantId + orderId
    GET most recent device state by ID

Exploration:
    Search tickets by text and typo tolerance
    Find nearest neighbors in embedding space
    Traverse multi-hop dependencies
    Group/slice billions of events by many dimensions
~~~

Keyed queries with clear read paths are usually served well by existing tables and indexes. Exploratory queries may require **different index structures**: inverted indexes, approximate nearest-neighbor graphs, adjacency/traversal indexes, or columnar vectorized scans.

However, not every exploratory query demands a new database: sometimes an existing store can hold a precomputed read model maintained via batch jobs or an embedded index library suited to scale.

## 3. Define Success with SLOs and Tests, Not Gut Feelings

### 3.1. Core Dimensions

| Dimension | Example Target | Why It Matters |
|---|---|---|
| Latency | `p95 <= 250 ms`, `p99 <= 700 ms` | Mean latency hides tail spikes hurting users |
| Throughput | `200 QPS` steady, `800 QPS` burst | Fast single-request queries may collapse under load |
| Freshness | P99 events searchable ≤ 15s | Derived indexes lag behind source |
| Result size | 50 hits/page, payload ≤ 200 KB | Network/heap can become bottlenecks |
| Correctness | Zero dropped orders, no regressed revisions | Speed cannot compensate for wrong data |
| Relevance | Measured NDCG@10, precision/recall | Search/vector requires quality beyond latency |
| Availability | Read SLO during single-node failure | Defines failover/degraded behavior |
| Security | Zero cross-tenant disclosure in tests | New stores/indexes expand attack surface |
| Cost | Total spend at real load and growth | Slightly faster queries at 20× cost may fail ROI |
| Operability | RTO/RPO, repair/reindex duration | Someone must operate the new system |

Metrics like `recall@k` apply to nearest-neighbor/search quality; ID lookups usually demand **exact lookup** without trading away recall.

### 3.2. Never Judge by p95 from One "Sunny" Minute

A 50-query test on sample fixtures cannot predict production p95 when reality includes:

- One large tenant owning 40% of documents and creating hot partitions.
- Long-tail or rare semantic queries arriving during peak hours.
- Concurrent writes, compaction, refreshes, GC, and background reindexing.
- Cross-zone or cross-region hops between the Java service and the store.
- Cold caches, unwarmed indexes, and large deleted/tombstone sets.

Measure p50/p95/p99 over **representative time spans**, segmented by query class, warm/cold state, and error rates. Measure SLOs at meaningful boundaries (e.g., end-to-end HTTP calls, not solely server execution time).

### 3.3. Baseline First Before Introducing a New Store

~~~mermaid
flowchart TD
    R["New requirement"]
    E["Write access pattern and SLO"]
    B["Measure baseline on existing store"]
    Q{"Does baseline meet SLO\nwith acceptable cost/risk?"}
    KEEP["Keep existing store\nOptimize queries/indexes as needed"]
    CAND["Evaluate specialized candidate\nwith equivalent workload"]
    DEC{"Meaningful improvement?\nValid TCO and consistency?"}
    R --> E --> B --> Q
    Q -->|"Yes"| KEEP
    Q -->|"No"| CAND --> DEC
    DEC -->|"No"| KEEP
    DEC -->|"Yes"| GO["Select conditionally\nwith rollback/observability"]
~~~

Sometimes a baseline misses its SLO simply due to a missing index or scanning in Java before filtering. Fixing keys and queries often cuts latency dramatically at far lower risk than deploying another production cluster.

## 4. What Existing Stores Already Do Well

### 4.1. Do Not Underestimate MongoDB, Redis, Cassandra, and Neo4j

| Store / Model | Access Patterns Worth Evaluating | Where Limits Begin to Appear |
|---|---|---|
| MongoDB (document) | Field/index lookups, document-centric CRUD, workload-bounded aggregations | Complex full-text/relevance, deep traversals, huge analytical scans, or specialized vector quality needs |
| Redis (key–value/in-memory) | Sessions, caches, counters, small data structures, low-latency state | Massive historical retention, full-text/vector/analytics beyond current setup, high RAM budget |
| Cassandra (wide-column) | High write volume, deterministic partition-key/time-bucket queries, distributed data | Ad-hoc filters/joins/aggregations across many partitions, search relevance |
| Neo4j (graph) | Multi-hop traversals, pathfinding, domain-meaningful edges/nodes | Huge raw time-series scans or large-scale full-text/vector workloads needing isolation |
| Existing Relational DB | Transactions, joins, SQL queries, moderate aggregates/indexes | Massive multi-dimensional analytics or throughput requiring columnar read models |

Actual product capabilities vary by version, license/edition, extensions, and operations. This table is an **access-model guide**, not a claim that any store completely lacks another's features.

### 4.2. "Supports Feature X" Differs from "Meets SLO at Target Load"

A document store may support text or vector search, yet the real engineering question is:

~~~text
With 15 million tickets, 300 QPS, metadata filters/ACLs,
2,000 updates/s, topK=20,
will p95 stay under 200ms and recall@20 meet target?
How much CPU/RAM/storage and ops effort will it cost?
~~~

Without proper testing, you cannot conclude from a feature name alone. Conversely, a dedicated search cluster may be overkill for 30,000 documents at 2 QPS if existing indexes suffice.

## 5. Map of Specialized Store Categories

### 5.1. Comparing by Data Organization and Query Shape

| Category | Core Query Shape | Structure / Advantage | Trade-offs |
|---|---|---|---|
| **Time-series** | Entity + time range; downsampling/retention | Time partitioning, appends, windowed aggregations | Late/out-of-order points, label cardinality, compaction |
| **Search / inverted index** | Full-text, relevance, filters, facets | Inverted indexes, analyzers, scoring | NRT visibility, index lag, schema/reindex, relevance tuning |
| **Vector / ANN** | Semantic similarity, nearest neighbors | Embedding indexes, approximate ANN | Recall–latency trade-off, model drift, embedding versions, ACL filters |
| **Graph** | Multi-hop traversals, paths, dependencies | Node–edge adjacency and traversal | Supernodes/fan-out, query explosion, data governance |
| **OLAP / columnar** | Large-scale multi-dimensional scan/filter/group-by | Columnar layout, compression, vectorized execution | Ingest/freshness lag, row updates, data distribution |
| **Geospatial** | Radius, polygons, nearest locations | Spatial indexes / geometry operators | Coordinate systems, precision errors, moving objects, location privacy |
| **Object / archive** | Large blobs, backups, batch scans | Tiered durability/cost without row-level queries | No direct row queries, retrieval latency, lifecycle |
| **Stream / log store** | Event replay by offset/key, streaming | Append logs, partitioned ordering, checkpoints | Not a replacement for arbitrary point lookups/search; retention/ordering |

One product can combine multiple capabilities. "Specialized store" denotes an **access-pattern optimization family**, not rigid vendor boundaries.

### 5.2. Red Flags: Stop Before Buying Another Store

Pause when:

- No concrete query exists beyond a tiny sample demo.
- Authoritative sources, sync pipelines, or read consistency needs are undefined.
- Nobody owns capacity, backups, security, recovery, and version upgrades.
- Write amplification, index/embedding rebuilds, and egress costs remain unestimated.
- The existing store meets SLO after a reasonable index/partition fix.
- The sole "win" is a microbenchmark number while API p95 or result quality barely moves.

**Adding a store is never free:** every new projection adds a pipeline, schema, lag profile, failure modes, credentials, recovery procedure, and data-deletion workflow.

## 6. Time-Series Stores: Choose When Read Paths Center on Time Series

### 6.1. Actual Telemetry Access Patterns

Suppose an IoT system receives:

~~~text
tenant: t01
device: d327
measurement: temperature
timestamp: 2026-11-29T09:10:00.123Z
value: 27.4
quality: OK
~~~

Two distinct query shapes:

1. **Latest value:** display device `d327`'s current temperature.
2. **Historical aggregation:** per-minute min/max/avg over 30 days rendered as a chart.

Latest-by-device lookups may be served nicely by updating a single latest record in Redis, MongoDB, or Cassandra. Historical queries across billions of points fit a time-series store or **a Cassandra table keyed by device + time bucket** with well-designed retention and aggregation. Both needs do not have to live in the same store.

### 6.2. Schema/Keys Must Match Queries

Access pattern example:

~~~text
Partitioning / series identity:
    tenantId, deviceId, metricName, timeBucket

Sort/order:
    observedAt ASC/DESC

Metrics:
    value, quality, ingestAt

Retention:
    raw points: 90 days
    1-minute rollups: 24 months
~~~

Time-series stores shine when workloads require continuous ingestion, time-range scans, downsampling, and automated time-partition retention. Watch **label cardinality**: turning every HTTP `requestId` into a series tag explodes series counts.

### 6.3. SQL Baseline Before Buying a TSDB

Illustrative PostgreSQL query with UTC/normalized timestamps:

~~~sql
SELECT
    date_trunc('minute', observed_at) AS minute_bucket,
    COUNT(*) AS samples,
    MIN(temperature_c) AS min_c,
    MAX(temperature_c) AS max_c,
    AVG(temperature_c) AS avg_c
FROM device_telemetry
WHERE tenant_id = :tenant_id
  AND device_id = :device_id
  AND observed_at >= :from_time
  AND observed_at < :to_time
GROUP BY date_trunc('minute', observed_at)
ORDER BY minute_bucket;
~~~

This is **conceptual SQL**; `:tenant_id` parameters are typically bound by frameworks, while plain JDBC `PreparedStatement` uses `?`. Add an index/partition on `(tenant_id, device_id, observed_at)` and inspect `EXPLAIN` on realistic data.

A time-series engine or extension may provide specialized time bucketing, continuous aggregates, compression, and TTLs. Measure **p95 query cost and write cost at real volume**, not just whether query syntax looks shorter.

### 6.4. What to Measure When Evaluating a TSDB

| Test | Commonly Missed Bug |
|---|---|
| Peak write points/s | Batch overhead, hot series, network backpressure |
| 1-hour, 1-day, 30-day queries | Time-range scan costs scale differently |
| 99% "latest" queries | Can be cached/materialized; TSDB not needed for everything |
| Late arrivals from offline devices | Do precomputed rollups update accurately? |
| Duplicate measurement/event IDs | AVG/COUNT double-counted under at-least-once ingest |
| Raw TTL vs rollup retention | Expiring raw must not lose retained aggregates |
| High-cardinality tags | RAM, metadata, indexing, and cost blow past estimates |
| Tenant isolation | Series queries must never scan across tenants |

### 6.5. Separate Event Time and Ingest Time

~~~text
Device observedAt = 09:00
Network offline -> server ingestAt = 12:00
Dashboard plots at 09:00 (observation time),
not 12:00 as if the value occurred then.
~~~

If 1-minute aggregates compute once at 09:01 and close permanently, data arriving at 12:00 disappears from the chart. Define watermarks, amendment windows, aggregate revisions, or "preliminary" flags per SLA. No TSDB automatically knows whether your business accepts 3-hour delays.

## 7. Search Stores: Choose for Relevance Quality and Index Freshness

### 7.1. Why Inverted Indexes Differ from B-Tree Lookups

Requirement:

~~~text
Find tickets semantically close to "not receiving notifications"
or matching keywords "server connection lost",
boost recent tickets, filter tenantId and status=OPEN,
return top 20 with highlights.
~~~

`LIKE '%...%'` or scanning documents in the primary store will likely fail relevance or latency targets. Search engines offer inverted indexes, analyzers/tokenization, ranking, highlighting, facets, and field filters.

Still, needing **exact prefix search on one indexed field** rarely justifies a separate search cluster. Measure:

- Share of queries truly needing fuzzy/phrase/full-text/relevance ranking.
- Top-K quality evaluated by users (accented/unaccented Vietnamese, abbreviations).
- Search p95/p99 across corpus size, concurrency, and ACL filters.
- Ingest/index latency, refresh overhead, update cost, and reindexing.

### 7.2. Search Indexes Are Usually Projections

~~~mermaid
flowchart LR
    A["Java Ticket Service"]
    M[("MongoDB\nCanonical ticket")]
    O["Outbox/CDC\nrevision and event ID"]
    W["Indexer\nvalidate + map + upsert"]
    S[("Search index\nsearchable fields")]
    R["Search API\ntenant filter + relevance"]
    A --> M --> O --> W --> S --> R
~~~

When a ticket transitions `OPEN` to `CLOSED`, the source commits before the search index reflects the change. Search APIs need a **freshness contract**; state-changing business actions like "close ticket" must confirm against the authoritative source, not by noticing the ticket vanished from search.

### 7.3. Ranking and Access Control Are Quality Requirements, Not Just Speed

A search engine hitting p95 30 ms while burying relevant results on page 5 **fails** user goals. Measure:

~~~text
Evaluation set:
  query -> tickets judged relevant by domain experts

Quality:
  precision@10
  recall@20
  NDCG@10
  zero-relevant-result query rate

Performance:
  p95/p99 query latency
  indexing freshness
  filter/ACL correctness
~~~

Never train ranking models across tenant boundaries or leak unauthorized content via snippets/highlights. Enforce permissions at both candidate retrieval and final hydration, including when ACLs change between indexing and query time.

### 7.4. Reindexing Cost Is Frequently Underestimated

Changing an analyzer, tokenizer, mapping, or schema can force rebuilding a brand-new index. Answer:

1. How long does copying or rebuilding from source take?
2. During rebuild, which checkpoint tracks concurrent writes/deletes?
3. When does the search API switch aliases to the new index?
4. If source revision 100 arrives before backfill revision 98, which wins?
5. Is rollback safe once writers target the new schema?

A suitable search store isn't chosen on query speed alone; **reindexing within operational SLAs** matters equally.

## 8. Vector Stores: When Similarity in Meaning Matters More Than Exact Strings

### 8.1. Semantic Similarity Problem

A user types: "device disconnects frequently in rain". An old ticket says: "Wi-Fi drops under high humidity". Both relate closely without sharing many keywords. A typical pipeline:

~~~mermaid
flowchart LR
    Q["User query"]
    E["Embedding model\nsame version as corpus"]
    V["Query vector"]
    A["ANN / vector index\nmetadata filter"]
    K["Top-K candidates"]
    R["Rerank / authorization\nand hydrate from source"]
    O["User results"]
    Q --> E --> V --> A --> K --> R --> O
~~~

**Vector stores** or specialized vector indexes optimize nearest-neighbor search across many embeddings. Yet embedding search does not guarantee correctness; approximate nearest neighbor (ANN) can miss true neighbors. Measure **recall@k against an exact nearest-neighbor baseline**, alongside latency and filtering.

### 8.2. Quality Must Be Measured on Domain Data

An evaluation suite includes:

- Real queries sanitized of personal data per policy.
- Documents labeled for relevance by support experts.
- Hard cases: abbreviations, Vietnamese synonyms, device codes, error numbers, negations.
- Mandatory filters by tenant, document type, user permissions, and time.
- Comparison of keyword-only, vector-only, and hybrid keyword + vector.

| Metric | What It Checks |
|---|---|
| `recall@k` vs brute-force | How many true nearest neighbors ANN misses |
| `precision@k` / `NDCG@k` | Whether the app returns useful documents |
| p95/p99 | End-to-end speed including embedding, ANN, and reranking |
| Filter selectivity | Whether small tenants suffer slow or underfilled retrieval |
| Re-embedding time | How long changing models takes to re-vectorize the corpus |
| Storage / index RAM | Vector dimensions/precision, metadata, and ANN structures |
| Data governance | Whether deleted or revoked documents still get retrieved |

### 8.3. Model Version Is Part of the Schema

~~~json
{
  "documentId": "ticket-410",
  "tenantId": "t01",
  "embeddingModel": "support-embed-v3",
  "embeddingDimension": 768,
  "sourceRevision": 12,
  "visibility": "TENANT_ONLY"
}
~~~

`768` and model names are illustrative. Query vectors and corpus vectors must share a verified embedding space/version; never search Model B's index with Model A's vector assuming cosine scores mean the same thing.

Switching models generally requires **re-embed + index rebuild + cutover + rollback** as a full data migration, not just a Java config tweak.

### 8.4. When Does Hybrid Search Beat Vector-Only?

Searching for error code `ERR-4812`, a ticket ID, or a part number demands exact keyword matching; semantic similarity might return a "conceptually close" guide for the wrong part number. Test combining both:

~~~text
Candidate pools:
  top 50 lexical/BM25
  top 50 semantic/ANN
Merge/rerank:
  enforce tenant/ACL filter and unified ranking
Output:
  top 10 permission-verified results
~~~

Never choose a vector store merely for AI hype: on small corpora where keyword search already excels, embedding/indexing/rebuild costs may not pay off.

## 9. Graph Stores: When Queries Truly Care About Paths and Relationships

### 9.1. Single-Relationship Lookup vs Multi-Hop Traversal

A simple foreign key like `Order.customerId` can be read efficiently via an index in MongoDB/SQL. By contrast:

~~~text
Find all devices potentially impacted
if power supply P-19 fails, across up to 4 hops
of DEPENDS_ON relationships.
~~~

When edges are dense, multi-hop/variable-length paths are traversed, and network relationships are central, graph engines keep models/queries concise and often outperform iterative app-side joins or manual precomputation.

### 9.2. Illustrative Cypher

~~~cypher
MATCH (source:Device {
  tenantId: $tenantId,
  id: $deviceId
})
MATCH (source)-[:DEPENDS_ON*1..4]->(affected:Device)
WHERE affected.tenantId = $tenantId
RETURN DISTINCT affected.id AS affectedId
LIMIT $limit;
~~~

This illustrates Cypher syntax where one device depends on another. Edge direction **must match** domain semantics; asking "what depends on P-19?" may require traversing incoming edges in the reverse direction.

Things to check:

- A "supernode" with millions of edges can cause traversal explosion.
- `LIMIT` on returned rows does not always bound intermediate expansion work.
- Graph path queries can leak information through intermediate edges or nodes.
- Relationships change frequently; projection lag can skew impact analysis.
- If only 1 hop is ever needed, an index lookup or adjacency list in the existing store may suffice.

### 9.3. Measure Graph Performance on Realistic Complexity

| Benchmark | Purpose |
|---|---|
| 1, 2, 3, 4 hops | Execution growth with depth |
| Node degree p50/p95/p99 | Exposes supernodes and fan-out |
| Real edge/label distributions | Avoids artificially uniform synthetic graphs |
| Graphs with cycles | Verifies cycle-handling / deduplication rules |
| Tenant boundaries | Ensures no cross-tenant path leaks |
| Concurrent writes | Measures locks, contention, and index lag |

**Neo4j** is already part of this module. If Neo4j is already deployed and traversals meet SLOs, do not introduce a second graph database merely for a new vendor name. Decisions must rest on a measured gap (scale, algorithms, ops model, or cost).

## 10. Analytical/Columnar Stores: When Multi-Dimensional Scans and Aggregations Dominate

### 10.1. OLTP Differs from OLAP

Management query:

~~~text
Total orders, revenue, and warranty rate by:
  tenant, region, month, category, status
over 3 years of data,
refreshed every 15 minutes.
~~~

A transactional store like MongoDB/SQL can compute aggregates, yet workloads scanning vast historical datasets across many arbitrary dimensions and concurrent reports often fit a **columnar analytical store** (such as ClickHouse or an appropriate data warehouse).

Instead of optimizing single-row keyed updates, columnar stores optimize reading a few columns across millions of rows using compression and vectorized execution. Trade-offs include different write/update/delete/transaction semantics and freshness compared to OLTP.

### 10.2. Illustrative Query Shape

~~~sql
SELECT
    tenant_id,
    region,
    date_trunc('month', paid_at) AS month_bucket,
    COUNT(*) AS orders,
    SUM(total_minor) AS revenue_minor
FROM order_facts
WHERE paid_at >= :from_time
  AND paid_at < :to_time
  AND tenant_id = :tenant_id
GROUP BY
    tenant_id, region, date_trunc('month', paid_at)
ORDER BY month_bucket, region;
~~~

This is **logical SQL**, not guaranteed verbatim syntax across every OLAP engine. Adapt date functions and partition/index strategies to the target product. When reporting monthly figures across multi-timezone tenants, state explicitly whether months follow UTC or the tenant's local timezone.

### 10.3. Late Data, Corrections, and Duplicate Rows

If a `PAID` order contributed revenue to November's partition and was later refunded, the analytical fact strategy must clarify:

- Reversal events vs updating existing fact rows?
- How facts are deduplicated by `(tenantId, orderId, revision)`?
- Does "daily revenue" group by payment timestamp or ingest timestamp?
- How much dashboard lag is acceptable?
- Does replaying a Kafka partition or reprocessing a whole month stay accurate?

Never evaluate a warehouse purely by `GROUP BY` speed without verifying aggregate correctness. A fast query returning wrong revenue still misses the SLO.

## 11. Geospatial, Object/Archive, and Stream Logs: Pick the Right Boundary

### 11.1. Geospatial for Spatial Queries

Asking for "devices within a 3 km radius" differs completely from querying by device ID. Spatial indexes and operators accelerate nearest-point, polygon containment, intersection, routing, and geofencing queries.

**PostGIS** example (extension-specific SQL, not portable standard SQL):

~~~sql
SELECT device_id
FROM device_locations
WHERE tenant_id = :tenant_id
  AND ST_DWithin(
        geom::geography,
        ST_SetSRID(
          ST_MakePoint(:longitude, :latitude), 4326
        )::geography,
        :radius_meters
      )
LIMIT :limit;
~~~

Here geography distance is measured in meters per PostGIS semantics; `(longitude, latitude)` argument order must be right. Performance requires matching spatial indexes, including expression/cast-compatible indexes. Never apply Euclidean distance over raw latitude/longitude degrees as if it measured meters at every latitude.

**Location is sensitive data:** precision, retention, permissions, logging, and deletion need strict rules. If you only filter warehouses by normalized district/city codes, a standard field index suffices—no GIS engine needed.

### 11.2. Object Storage for Blobs/Backups Is Not a Point-Query Engine

Images, exported reports, backups, archives, and data-lake artifacts fit object storage with versioning and lifecycle rules. Yet `GET object by key` differs from `Query by tenant and status`: metadata needs an index/catalog in another store, or structured batch scans/analytics.

Avoid storing millions of large blobs inside a document database just for ID-based downloads when object storage + metadata lookup meets SLAs better. Conversely, never treat object storage as the primary store for short transactional field updates.

### 11.3. Stream/Log Stores for Replay, Not Transactional Read Models

Kafka or a distributed event log preserves events by partition/offset for consumer replay. It fits well as the **change transport** feeding search, time-series, and warehouses:

~~~text
Authoritative DB -> Outbox -> Event log
                           -> Search projection
                           -> Time-series rollups
                           -> Analytics facts
~~~

If an API needs instant `GET /orders/O-108` by ID, an event log is rarely suitable for random point lookups; pair it with a materialized view or the authoritative store. Log retention/compaction also dictates whether projections can still be rebuilt from scratch 6 months later.

## 12. Filter Candidates via Hard Gates Before Weighted Scoring

### 12.1. "Hard Gates" Differ from "Weighted Preferences"

A candidate failing mandatory requirements **must not be selected** merely for high speed or low price:

| Hard Gate | Verification Example | If Unmet |
|---|---|---|
| Authorization | Queries never return records outside tenant/role | Disqualify until fixed |
| Correctness | Writes, deletes, replays never drop or double-count | Disqualify or adjust semantics |
| Compliance | Data residency, retention, audits, deletion supported | Disqualify or change topology |
| Core SLOs | p95/p99, error rate, freshness meet targets | Never select on unmeasured hopes |
| Recovery | Restores/rebuilds complete within RTO/RPO | Not production-ready |
| Feasibility | Real team skills, licenses, permissions, budget, infra | Unsustainable operationally |

**Only after clearing hard gates** use weighted scoring to rank preferences. If a business authorization flow strictly requires strong reads that a candidate cannot provide, high throughput cannot make it acceptable.

### 12.2. Illustrative Weighted Matrix

Example for a ticket search system permitting eventual consistency:

| Criterion | Weight | Keep MongoDB + Indexes | Dedicated Search Store |
|---|---:|---:|---:|
| Latency under real load | 25% | 3/5 | 5/5 |
| Relevance quality | 25% | 2/5 | 5/5 |
| Freshness, correctness | 20% | 5/5 | 3/5 |
| 12-month TCO | 20% | 5/5 | 2/5 |
| Ops / recovery | 10% | 5/5 | 2/5 |
| **Hypothetical Total** | **100%** | **3.75/5** | **3.70/5** |

These are **hypothetical learner-assigned scores**, not real benchmarks or blanket product ratings. Even with nearly tied totals, if minimum required relevance is 0.8 and MongoDB baseline hits 0.6, the baseline fails a **hard gate**. Conversely, without a relevance test set and if users only search exact ticket IDs, scoring "search 5/5" is arbitrary.

### 12.3. Why Simplicity Wins by Default

A second store adds:

~~~text
One source of truth
    + a projection pipeline
    + a read endpoint/SDK
    + a schema and migration process
    + extra credentials/networking/monitoring
    + backup/rebuild/recovery processes
    + reconciliation and lag semantics
~~~

If the only benefit is trimming p95 from 78 ms to 55 ms against a 200 ms SLO on a stable workload, the sensible choice is **keeping the existing architecture** and watching growth trends unless measured reasons say otherwise. Never turn every microbenchmark win into a rollout mandate.

## 13. Designing Fair, Reproducible Benchmarks

### 13.1. Benchmarks Serve Two Goals

**Goal A: prove the need.** Does the current store truly fail the access pattern even with proper indexes, schema, and query plans?

**Goal B: prove the candidate.** Does the specialized store hit targets across ingestion, data volume, queries, security filters, and failure/replication modes?

To be fair, never pit "unindexed MongoDB" against "fully tuned search engine" to declare a winner. Compare a **reasonably optimized baseline** against a candidate given comparable resources and correctness guarantees.

### 13.2. Test Data Must Match Real Distributions

Minimum requirements:

1. Entity, document, event, and relationship counts matching current production **plus 12-month growth**.
2. Realistic item/field/embedding size spread (p50, p95, p99), not tiny uniform rows.
3. **Skewed** data: whale tenants, hot keys, high-cardinality series, supernodes.
4. Realistic insert/update/delete churn.
5. Temporal access distribution: 90% recent data vs 3-year historical scans?
6. Deleted/TTL records, index segments/compaction, and background maintenance.
7. Rare/expensive query cohorts so averages don't hide overload triggers.
8. Unicode, Vietnamese diacritics, timezones, nulls, missing fields, legacy schemas.
9. Tenant auth/metadata filters enabled—never benchmark unfiltered queries assuming ACLs are free.

If real data is sensitive, synthesize datasets preserving **statistical distributions** or de-identify properly per policy. Never copy production PII into sandboxes for convenience.

### 13.3. Load Test Matrix

| Phase | Load | What to Observe |
|---|---|---|
| Warm-up | Low rate, warming caches/indexes | Connection setup, query compilation |
| Steady | Average QPS/ingestion | p50/p95/p99, CPU, RAM, read/write cost |
| Burst | 3–5× steady for short window | Queues, throttling, backpressure, recovery |
| Mixed read/write | Concurrent queries and updates | Write amplification, refresh lag, contention |
| Cold cache | Restarts or cold reads per test plan | Tail latency without cache hits |
| Large range | Wide time windows or deep graph hops | Query explosion, memory, and timeouts |
| Partial failure | Slow node/zone, controlled network drop | Failover, availability, duplicates/replays |
| Data aging | TTL/retention/compaction/index rebuilds | Long-term cost and latency drift |

A 3–5× burst is an **illustrative scenario**; calibrate to observed traffic. Never break production clusters to run lesson benchmarks.

### 13.4. Avoid Closed-Loop Benchmarks That Hide Overload

Using 50 worker threads that each wait for one response before sending the next slows **request arrival rate** as the server degrades, masking queueing and coordinated omission. When real users arrive independently of response times, use open-loop arrival rates or appropriate correction, tracking rejected requests and queue wait times.

Reports must include:

~~~text
Workload:
    query mix (%), arrival QPS, concurrency
    record count, size/skew, retention, write rate

Environment:
    regions/zones, CPU/RAM/disk, network
    index/settings, replicas, version, pricing assumptions

Results:
    p50/p95/p99 end-to-end latency
    throughput, error/throttle rate
    freshness (p95/p99)
    quality metrics if search/vector
    storage and cost estimates

Reproducibility:
    seed, dataset generator, query corpus
    timestamp/duration, configuration versions
~~~

Never report a bare "queries/second" number without query mix, caching state, and error rates.

### 13.5. **Hypothetical** Results Table for Decision Practice

Suppose ticket search requires `p95 ≤ 250 ms`, `NDCG@10 ≥ 0.80`, and `freshness p99 ≤ 20s`:

| Option | Search p95 | NDCG@10 | Freshness p99 | Relative Cost |
|---|---:|---:|---:|---:|
| MongoDB + tuned index/aggregation | 310 ms | 0.68 | No projection needed | 1.0× |
| Dedicated search store, pipeline v1 | 115 ms | 0.86 | 9 seconds | 1.7× |
| Vector-only ANN | 145 ms | 0.75 | 35 seconds | 2.3× |
| Hybrid lexical+vector | 190 ms | 0.89 | 12 seconds | 2.8× |

**All numbers in this table are hypothetical examples, not real measurements or vendor claims.** Under these hypothetical thresholds, the dedicated search store clears every hard gate at lower cost than hybrid. Hybrid scores higher quality, so ask whether an extra `0.03 NDCG` justifies jumping cost from `1.7×` to `2.8×`.

If the SLA later changes to "every write must appear immediately on the next read", eventual-projection candidates may require read barriers/fallbacks or be disqualified.

## 14. Calculate Total Cost of Ownership (TCO) Instead of $/GB Alone

### 14.1. An Auditable Formula

~~~text
TCO_12_months =
    compute/managed service
  + primary and replica storage
  + read/write/ingestion requests
  + backups/snapshots/restore testing
  + network/egress/cross-region replication
  + licenses/support
  + embedding/index rebuild/reindex
  + observability and security tooling
  + engineering/on-call effort
  + migration and rollback effort
  + cost of degraded operation/incident risk
~~~

Avoid double-counting: a managed service quote may bundle some backups or support. Establish one baseline definition across all candidates.

### 14.2. Example Cost per Query

Suppose an architecture costs **\$1,200/month** fully loaded and handles **12 million queries/month**:

~~~text
Cost per 1,000 queries =
  (1,200 USD / 12,000,000) × 1,000
  = 0.10 USD / 1,000 queries
~~~

This is an **illustrative calculation**, not AWS, Azure, Elastic, or any vendor's pricing. Low-QPS apps maintaining minimum cluster/replica baselines see vastly different per-query unit costs.

For vector search, factor in embedding generation for new docs and **model-upgrade corpus re-embedding**, not just ANN query compute. For search, reindexing can temporarily double storage while v1 and v2 coexist. For OLAP, include ETL/CDC pipelines and raw/curated storage.

### 14.3. Data Duplication Creates Amplification and Erasure Obligations

~~~mermaid
flowchart TD
    SRC["Business source: 1 entity"]
    A["Search projection"]
    B["Vector projection"]
    C["Analytics facts"]
    D["Cache"]
    E["Archive"]
    SRC --> A
    SRC --> B
    SRC --> C
    SRC --> D
    SRC --> E
~~~

Each projection holds a partial copy. When users invoke data-deletion policies, erasure/anonymization/retention must span **every copy**, including snapshots and archives within regulatory scope.

Never budget only for Day 1 v1 rollout; ongoing reindex, disaster recovery, data erasure, and on-call labor often outweigh query speedup savings.

### 14.4. Lower Total Risk Can Drive the Better Choice

If both self-hosted and managed options meet SLOs, weigh:

- Does the team have skills to run clusters, shards, backups, and security?
- Does the managed service support required data residency, encryption, IAM, and audits?
- What are vendor lock-in costs, export formats, and growth migration paths?
- Can failovers, major upgrades, and index restores be tested?

Never conclude "managed is always cheaper" or "self-hosted always gives more control" without accounting for real team capacity and operational duties.

## 15. Architecture Decision Record (ADR): Reviewable Template

### 15.1. Suggested Structure

~~~text
ADR-026: Dedicated Search Read Model for Support Tickets

Status: Proposed / Accepted / Rejected
Owners: Support Platform + SRE + Data Governance

Context:
    Ticket source in MongoDB
    Search SLO, query mix, size, growth

Current baseline:
    query/index optimization already attempted
    measured p95/p99, quality, failures, costs

Options:
    A) Keep source with improved indexes
    B) Dedicated full-text search projection
    C) Vector/hybrid search

Hard gates:
    tenant ACL; freshness; relevance; durability;
    rebuild ability; budget; data deletion.

Evidence:
    benchmark dataset; query corpus;
    scores; observed latency; capacity; monthly TCO.

Decision:
    chosen option, explicit non-goals, trade-offs.

Rollout:
    shadow reads, dual-index, cutover, rollback.

Revisit triggers:
    QPS, cost, model quality, breach of freshness SLO.
~~~

An ADR is a **point-in-time engineering decision**, not a database brochure. Document rejected options and rationales so future teams know when assumptions no longer hold.

### 15.2. Example Go/No-Go Criteria

Approve the new search store only if:

- 95% of product queries achieve `p95 ≤ 250 ms` at `200 QPS` on representative workloads.
- Error rate stays within SLO and p99 freshness stays under 20 seconds.
- NDCG@10 meets improvement target on the evaluation corpus.
- Tenant isolation and document ACLs pass all security tests.
- 100% of the projection can rebuild within RTO, including DELETEs, revisions, and CDC.
- Monthly TCO fits approved budget, with assigned on-call owners and runbooks.
- Rollback exists if mapping/index migrations regress relevance.

Every gate must be **measured/verified**, never checked off on paper. Failing a hard gate means **NO-GO or narrower scope**, regardless of how slick a demo looked.

## 16. Architectural Boundaries: One Source of Truth, Multiple Read Models

### 16.1. Never Turn Every Projection into a Source of Truth

~~~mermaid
flowchart LR
    API["Java domain API"]
    DB[("Source of truth\nMongoDB/Cassandra/SQL")]
    OUT["Outbox / CDC\nrevision+eventId"]
    BUS["Event bus/log"]
    TS[("Time-series\nraw + rollups")]
    SR[("Search index")]
    V[("Vector index")]
    AN[("Analytics facts")]
    R["Java read API\nchoose by access pattern"]
    API -->|"Transactional write"| DB
    DB --> OUT --> BUS
    BUS --> TS
    BUS --> SR
    BUS --> V
    BUS --> AN
    R -.-> TS
    R -.-> SR
    R -.-> V
    R -.-> AN
    R -.-> DB
~~~

Here `source of truth` is a **domain concept**: each aggregate or field has one authoritative owner. That does not mean one single database across an entire enterprise, yet **two stores must never independently claim write authority over the same state** without a conflict protocol.

### 16.2. Control Projections with Versions and Checkpoints

An event:

~~~json
{
  "eventId": "evt-5103",
  "tenantId": "t01",
  "aggregateType": "Ticket",
  "aggregateId": "T-108",
  "sourceRevision": 51,
  "operation": "UPSERT",
  "schemaVersion": 2,
  "occurredAt": "2026-11-29T09:10:00Z"
}
~~~

Consumers must guarantee:

- **Stable document/series keys** derived from `tenantId+aggregateId`, never random IDs per retry.
- **Idempotency** on redelivered events.
- `revision=50` never overwrites projection revision 51.
- For DELETEs, retention/tombstones and rebuilds never resurrect purged items.
- Checkpoints commit only after projection writes succeed or permanent errors are triaged per policy.
- Lag is measured and exposed in read contracts when relevant.

Never rely solely on Java message arrival order: multithreading, retries, bulk writes, and reindexing all allow older revisions to finish later.

### 16.3. At-Least-Once Is Usually More Practical Than "Exactly-Once Everywhere"

In the chain:

~~~text
Commit source DB
  -> publish event
  -> consumer updates specialized store
  -> commit broker offset
~~~

If a consumer updates the store and crashes before committing the offset, the event redelivers. This is normal at-least-once behavior; projection updates must tolerate it.

A strong pattern sends **full-state snapshots** carrying `sourceRevision` with conditional/version-aware document updates. For delta/counter events, guard duplicates using an event-ID ledger or explicit fold protocol; incrementing a counter per incoming message double-counts on replay.

### 16.4. No Atomic Transaction Spans All Stores

A successful "create ticket" write in MongoDB does not mean search indexes, vector embeddings, and analytics facts exist immediately:

~~~text
MongoDB commit rev 51      -> succeeded
Search projection rev 51   -> lag 3 seconds
Vector projection rev 50   -> lag 40 seconds
Analytics daily fact       -> batch next 15 minutes
~~~

This is an acceptable architecture when SLOs and UX account for it. If an action **cannot tolerate** this lag (such as access checks), query the authoritative store or design a synchronous path—**never use search/vector projections as authorization arbiters**.

## 17. Java: Design Ports Around Needs, Not Vendor Names in Business Logic

### 17.1. A Service Can Depend on Multiple Read Ports

Instead of controllers calling MongoDB, Redis, search engines, and vector clients directly:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Optional;

public record AuthenticatedContext(
        String tenantId,
        String principalId
) {}

public record TicketDetails(
        String ticketId,
        String title,
        String status,
        long revision
) {}

public record TicketHit(
        String ticketId,
        String summary,
        double relevanceScore,
        long sourceRevision
) {}

public record TicketSearchQuery(
        String text,
        String status,
        int limit
) {}

public interface TicketSourcePort {
    Optional<TicketDetails> getById(
            AuthenticatedContext context, String ticketId);
}

public interface TicketSearchPort {
    List<TicketHit> search(
            AuthenticatedContext context, TicketSearchQuery query);
}
~~~

In a real Java project, each `public` top-level class/record/interface belongs in its own file per Java rules; they are grouped above **to present the contract**. `AuthenticatedContext` must come from authentication/authorization layers and be enforced in adapters—**never trust a user-supplied `tenantId`**.

Controllers or application services pick ports by **query semantics**:

~~~java
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public final class TicketReadService {
    private final TicketSourcePort source;
    private final TicketSearchPort search;

    public TicketReadService(
            TicketSourcePort source,
            TicketSearchPort search
    ) {
        this.source = Objects.requireNonNull(source);
        this.search = Objects.requireNonNull(search);
    }

    public Optional<TicketDetails> getCurrentTicket(
            AuthenticatedContext context, String ticketId
    ) {
        Objects.requireNonNull(context);
        Objects.requireNonNull(ticketId);
        return source.getById(context, ticketId);
    }

    public List<TicketHit> searchTickets(
            AuthenticatedContext context,
            TicketSearchQuery query
    ) {
        Objects.requireNonNull(context);
        Objects.requireNonNull(query);
        if (query.text() == null
                || query.text().isBlank()
                || query.text().length() > 500
                || query.limit() < 1
                || query.limit() > 50) {
            throw new IllegalArgumentException(
                    "Invalid search query/limit");
        }
        return search.search(context, query);
    }
}
~~~

Key takeaways:

- `getCurrentTicket` calls the authoritative source when business contracts require current state; never use a search-index miss as proof a ticket does not exist.
- `searchTickets` targets a read projection optimized for relevance/filtering, with bounded hit counts and validated queries. Adapters still verify document permissions.
- Swapping Elasticsearch for another search engine impacts only the adapter as long as `TicketSearchPort` **semantics** hold. Ports never disguise mandatory differences like freshness, approximation, or partial results.
- Controllers must never arbitrarily "fall back to Redis/Cassandra" when the search adapter times out. Key lookups do not replace full-text ranking; fallbacks must carry **tested semantic equivalence** or return explicit error/degraded responses.

### 17.2. Ports Must Expose Critical Data Guarantees

Never reduce every port to `List<T> query(String)` hiding all differences. Practical contracts state:

~~~text
TicketSearchPort:
  eventual consistency
  maximum acceptable index lag (target)
  topK relevance semantics
  tenant/ACL filter and result visibility
  pagination/cursor integrity
  failure and partial-result policy

TicketSourcePort:
  identity lookup
  current authoritative revision
  authorization at source
  stronger read consistency options when required
~~~

If a user just edited a ticket and needs to see the updated status inside full-text search, UIs can **overlay the newly returned state** onto temporary results or indicate "updating index". Never call that strongly consistent global search.

### 17.3. Java Client Lifecycles Must Match Scope

Adapters typically manage:

- Shared application-wide MongoDB `MongoClient`, closed at shutdown.
- Redis/Jedis or Lettuce following library-specific thread-safety and pooling rules.
- Shared Cassandra `CqlSession` with configured prepared statements and timeouts.
- Shared Neo4j `Driver`, opening short-lived `Session`s per operation.
- Shared search/vector/TSDB clients and HTTP pools per SDK, never created per query.

**Never assume every SDK object is thread-safe** merely because the top-level driver is shared. Sessions, cursors, transactions, and mutable request builders have stricter rules; check library/version docs and keep scopes short.

## 18. Java: Measuring Query Latency and Returned Payloads

### 18.1. Minimal Instrumentation Pluggable into Any Metrics Backend

To stay independent of specific monitoring libraries in this lesson, define an interface:

~~~java
public interface QueryMetrics {
    void record(
            String operation,
            boolean success,
            long elapsedNanos
    );
}
~~~

Wrapper using `System.nanoTime()`, measuring exception paths as well:

~~~java
import java.util.Objects;
import java.util.function.Supplier;

public final class ObservedQueryRunner {
    private final QueryMetrics metrics;

    public ObservedQueryRunner(QueryMetrics metrics) {
        this.metrics = Objects.requireNonNull(metrics);
    }

    public <T> T run(
            String operation,
            Supplier<T> query
    ) {
        Objects.requireNonNull(operation);
        Objects.requireNonNull(query);
        long started = System.nanoTime();
        boolean success = false;
        try {
            T result = query.get();
            success = true;
            return result;
        } finally {
            metrics.record(
                    operation,
                    success,
                    System.nanoTime() - started);
        }
    }
}
~~~

Usage:

~~~java
List<TicketHit> hits = observed.run(
        "ticket_search",
        () -> searchPort.search(context, query));
~~~

**Technical caveat:** This wrapper measures only **synchronous supplier duration**. If `query` returns a `CompletableFuture` or `Publisher`, the timer stops before the work actually finishes. For async/reactive flows, record metrics on pipeline completion/cancellation callbacks rather than around future creation.

Production needs histogram/summary aggregation, timeouts, rate limits, and tracing. Use Micrometer/OpenTelemetry or equivalent—never collect millions of `elapsedNanos` in a Java `List` to compute percentiles on request threads.

### 18.2. Metric Labels Must Be Bounded

Right:

~~~text
operation=ticket_search
store=search
result=success/error/timeout
query_class=keyword/hybrid/semantic
tenant_tier=small/medium/large
~~~

Wrong:

~~~text
label=query_text="customer A info..."
label=order_id="O-108"
label=embedding_vector="[0.1,0.3,...]"
~~~

Raw queries, document IDs, and vectors explode cardinality and leak PII or secrets. Keep operation names allowlisted; never let callers inject arbitrary tag strings.

### 18.3. At Which Layer Must Latency Be Measured?

~~~text
HTTP request
  authentication/authorization
  query validation
  request to specialized store
  DB query execution + fetch
  mapping/rerank
  optional source hydration
  serialization
  HTTP response
~~~

A database reporting `took=40ms` does not mean API p95 is 40 ms; network, pool wait, embedding generation, and reranking can dominate. If API p95 is 300 ms while store execution p95 is 50 ms, adding a new store won't fix the bottleneck.

### 18.4. Measure Error Rates and Freshness Separately

To track projection lag, associate source commit timestamps with projection application timestamps:

~~~text
sourceCommittedAt = 09:10:00.000
projectionAppliedAt = 09:10:03.000
searchVisibleAt = 09:10:03.400

ingest lag ≈ 3.0 s
visibility lag ≈ 3.4 s
~~~

This is an illustrative measurement. If server clocks drift, subtracting wall-clock timestamps can err; use trusted source checkpoints/timestamps with explicit time semantics. Never treat "eventual consistency is usually a few milliseconds" as an unmeasured SLA.

## 19. Bounded SQL Telemetry Reads in Java

### 19.1. When the Application Already Has an SQL `DataSource`

A JDBC gateway can serve telemetry if the time-series store or SQL baseline supports appropriate queries. The example illustrates a PostgreSQL/Timescale-style schema; correctness of `date_trunc` and timestamps depends on normalized column types and timezones:

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class TelemetryReader {
    public record MinuteBucket(
            Instant minuteUtc,
            long samples,
            double averageCelsius
    ) {}

    private final DataSource dataSource;

    public TelemetryReader(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public List<MinuteBucket> readMinutes(
            String authenticatedTenantId,
            String deviceId,
            Instant from,
            Instant to
    ) throws SQLException {
        Objects.requireNonNull(authenticatedTenantId);
        Objects.requireNonNull(deviceId);
        Objects.requireNonNull(from);
        Objects.requireNonNull(to);
        Duration window = Duration.between(from, to);
        if (window.isNegative() || window.isZero()
                || window.compareTo(Duration.ofDays(31)) > 0) {
            throw new IllegalArgumentException(
                    "invalid time window");
        }

        String sql = """
            SELECT
                date_trunc(
                    'minute', observed_at AT TIME ZONE 'UTC'
                ) AS minute_utc,
                COUNT(*) AS sample_count,
                AVG(temperature_c) AS average_celsius
            FROM device_telemetry
            WHERE tenant_id = ?
              AND device_id = ?
              AND observed_at >= ?
              AND observed_at < ?
            GROUP BY minute_utc
            ORDER BY minute_utc
            """;

        List<MinuteBucket> buckets = new ArrayList<>();
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, authenticatedTenantId);
            statement.setString(2, deviceId);
            statement.setObject(
                    3, OffsetDateTime.ofInstant(
                            from, ZoneOffset.UTC));
            statement.setObject(
                    4, OffsetDateTime.ofInstant(
                            to, ZoneOffset.UTC));
            statement.setQueryTimeout(5);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    LocalDateTime bucket = rows
                            .getObject(
                                    "minute_utc",
                                    LocalDateTime.class);
                    buckets.add(new MinuteBucket(
                            bucket.toInstant(ZoneOffset.UTC),
                            rows.getLong("sample_count"),
                            rows.getDouble("average_celsius")));
                }
            }
        }
        return List.copyOf(buckets);
    }
}
~~~

Notes:

- Java text blocks require an appropriate Java release, e.g., Java 17. `date_trunc(... AT TIME ZONE 'UTC')` is **PostgreSQL SQL**, not standard Cassandra CQL or portable across every TSDB.
- The code assumes `observed_at` is a timestamp-with-time-zone column and the JDBC driver handles `OffsetDateTime`. Other systems require matching adapters/codecs.
- `AVG` can return `NULL` under other aggregation shapes; the demo assumes buckets contain at least one valid value. Production must check nulls/quality.
- A 31-day cap still allows a device to emit millions of points per minute. **Server-side aggregation, indexes/partitions, and bucket caps** remain essential; time windows alone do not cap query cost.
- `setQueryTimeout(5)` follows JDBC driver semantics; overall HTTP deadlines, pool acquire timeouts, and cancellation are still needed.
- `DataSource`/pools belong to the application lifecycle; `Connection`/`PreparedStatement`/`ResultSet` close per request.

When migrating to a dedicated TSDB, keep the `readMinutes` contract intact if semantics match and swap the adapter. Switching stores **must never force controllers to know vendor-specific SQL or series sharding**.

## 20. Freshness, Fallbacks, and Degraded Mode Are Product Decisions

### 20.1. Stale Results Should Not Masquerade as Fresh

Suppose:

~~~text
MongoDB: Ticket T-108 revision 52, CLOSED
Search index: Ticket T-108 revision 51, OPEN
Search API: status=OPEN filter returns T-108
~~~

If an automated worker reads search results to email ticket-reminder notices, it sends wrong emails. List UIs may tolerate a few seconds of lag; **state-changing actions** must re-check the authoritative source by ID and condition beforehand.

### 20.2. When Is a Fallback Valid?

| Failure | Valid Fallback? | Condition |
|---|---|---|
| Search store times out on ID lookup | Can read source | Authoritative key, permissions, and SLA allow |
| Keyword/fuzzy search fails | Cannot swap identically to source lookup | If a designed limited search mode exists, disclose lower quality |
| Vector ANN unavailable | Can fall back to keyword search | UX accepts losing semantic ranking, relevance/cursors change |
| Time-series dashboard lags | Show last-updated + partial chart | Avoid fabricating points or silently serving stale data |
| OLAP report lacks today's data | Label `"as of"` | Never display yesterday's figures as real-time |
| Graph projection stale during auth check | Never use for access decisions | Read authoritative ACL/source |

**Never execute silent fallbacks when semantics change.** Responses should carry metadata such as `dataAsOf`, `projectionRevision`, `partial`, or degraded-mode flags per contract—derived from real state, never stamped with `now()` to pretend synchronization.

### 20.3. Circuit Breakers and Rate Limiters

When a specialized store slows down, APIs need:

1. Explicit timeouts for requests and every downstream call.
2. Concurrency/cost caps for expensive queries.
3. Error/latency-driven circuit breakers with half-open probing.
4. Bounded retries per error class; never retry mapping or permission errors.
5. Graceful degradation or clear unavailability responses.
6. Protection against fallback surges exhausting the authoritative source's pools.

A bad pattern is "on search timeout, route all requests to a MongoDB full collection scan", triggering cascading failure on the source of truth. Enforce **admission control** and allow fallbacks only when queries are semantically equivalent, indexed, and within capacity budgets.

## 21. Rolling Out a New Store: Backfill, Catch-Up, Cutover, and Rollback

### 21.1. Never Shift Traffic Immediately After Provisioning a Cluster

Provisioning a database/index and writing a Java adapter are only step one. Source data mutates continuously while copying, so follow:

~~~mermaid
flowchart TD
    ADR["ADR Accepted\nHard gates verified"]
    SCHEMA["Create schema/index + credentials + alarms"]
    W["Select replay watermark W0"]
    COPY["Backfill canonical source"]
    REPLAY["Catch-up CDC/outbox >= W0\nhandling UPDATE/DELETE"]
    VERIFY{"Version/data diff?\nFreshness/SLOs met?"}
    REPAIR["Repair gaps / mapping / retry"]
    SHADOW["Shadow reads / canary"]
    CUT["Cutover read routing"]
    WATCH["Observe + rollback window"]
    FIN["Retire old path per policy"]
    ADR --> SCHEMA --> W --> COPY --> REPLAY --> VERIFY
    VERIFY -->|"No"| REPAIR --> REPLAY
    VERIFY -->|"Yes"| SHADOW --> CUT --> WATCH --> FIN
~~~

For distributed event logs, a watermark may be a **map of per-partition offsets/checkpoints**, not one scalar. When snapshotting is not atomic with watermark selection, design overlap windows and reconciliation so boundary events aren't lost.

### 21.2. Backfills and Live Consumers Can Race on the Same Document

~~~text
Backfill reads ticket T-108 revision 20
Live CDC writes ticket T-108 revision 21 to search
Backfill sends revision 20, finishing after revision 21
~~~

With unconditional writes, the projection regresses. Prevent this by:

1. Maintaining monotonic `sourceRevision` per aggregate.
2. Enforcing the same source-version/OCC guard in **both** backfill and live consumers.
3. Tracking tombstones or reconciling against source on deletes to stop resurrection.
4. Keeping model/schema versions uniform across all writers when upgrading v2 embeddings.
5. Handling duplicates and out-of-order replays per snapshot/delta rules.

Never exempt a backfill from version checks because "this job only runs once".

### 21.3. Dual-Write Is Not an Atomic Transaction

~~~text
Source DB write succeeds
Search index write succeeds
Vector index write times out
Analytics ingestion pending
~~~

Calling four APIs sequentially in Java does not form a distributed ACID transaction. When eventual projections fit business rules, use outboxes, idempotency, and per-consumer checkpoints. If multiple state changes must be atomic, resolve them in an appropriate authoritative store before emitting projections.

**Shadow reads** also require discipline:

- Query both old and new paths, returning only the old response.
- Compare p95/p99, result quality, freshness, and tenant/ACL accuracy.
- Do not blindly flag differing full-text results as errors if mappings/analyzers intentionally changed; evaluate against a labeled relevance corpus.
- Throttle shadow traffic so neither the new store nor the source overloads.
- Never log raw PII queries when comparing outputs.

### 21.4. Rollback Requires Compatible Data and Schemas

If reads switch to search index v2 and updates to index v1 stop, a week later v1 lags by millions of edits. Flipping an alias/feature flag back to v1 **is not a safe rollback** unless v1 caught up or degraded staleness is acceptable.

A rollback plan must answer:

| Question | Safety Condition |
|---|---|
| Is v1 still kept updated? | Dual-target or source replay ready |
| Do older app readers still understand the schema? | Backward compatibility tested |
| Was sensitive data deleted in v2 while still lingering in v1? | Deletion policy applied to both |
| Are backfill jobs still running? | Halted/fenced by version to prevent backward writes |
| How large is source lag? | Checkpoints and staleness metrics tracked |
| Who is authorized to switch? | Deployment controller enforces audit/rollback guards |

Never tear down the old store right after one successful canary query. Respect the rollback window and retention policies before reclaiming infrastructure.

### 21.5. Zero Downtime Differs from Zero Lag

A rollout can avoid HTTP downtime while search/analytics projections still lag. State clearly:

~~~text
Availability goal: no HTTP downtime
Freshness goal: p99 lag <= 20 seconds
Recovery: rebuild index under 4 hours
Correctness: no stale revision overwrites / tenant leaks
~~~

Figures are illustrative. "Zero-downtime migration" never means source writes and projections commit at the exact same instant.

## 22. Security, Privacy, and Compliance When Replicating Data

### 22.1. Every New Store Is a New Access Surface

A MongoDB document might contain:

~~~json
{
  "ticketId": "T-108",
  "tenantId": "t01",
  "title": "Device disconnected",
  "customerEmail": "user@example.test",
  "internalNotes": "Sensitive business data",
  "accessToken": "REDACTED"
}
~~~

Never index an entire document into search/vector stores merely because copying `_source` is convenient. **Allowlist fields**:

~~~json
{
  "ticketId": "T-108",
  "tenantId": "t01",
  "title": "Device disconnected",
  "status": "OPEN",
  "sourceRevision": 21
}
~~~

`accessToken` must never be copied; `internalNotes` only if authorized and policy-compliant; `customerEmail` hashed/tokenized or omitted if queries don't need it.

### 22.2. Enforce ACLs at Both Query Time and Source Hydration

If vector search retrieves multi-tenant candidates and Java filters only at the end:

- Logs, metrics, hit counts, latency, and snippets can leak unauthorized facts.
- Unauthorized documents crowd out top-K, starving the caller's tenant of recall.
- Any late-filter bug leaks cross-tenant documents.

Filter by metadata inside the query and **re-verify permissions** on hydration/return per contract. Execution depends on engine filtered-ANN capabilities; benchmark both accuracy and recall with filters enabled.

### 22.3. Encryption, Identity, and Data Residency

Verify for every store:

1. Mutual auth/encryption in transit and credential rotation.
2. Encryption at rest across storage, snapshots, and backups per policy.
3. Separate IAM/RBAC roles for querying, index writing, schema admin, and restores.
4. Network isolation, endpoint policies, and egress controls.
5. Data residency/regions and whether cross-region replication is permitted.
6. Audit trails for sensitive data access.
7. Secret lifecycles in Java clients: never hardcode or log.

General managed-service compliance certifications do not prove your application obeys tenant isolation and permissions; teams must configure and test boundaries themselves.

### 22.4. Data Deletion Is a Multi-Destination Workflow

When a user requests record erasure:

~~~text
Canonical source deletion
  -> DELETE event with new revision
  -> search document deletion / tombstone
  -> vector embedding deletion
  -> cache invalidation
  -> analytics anonymization/deletion per policy
  -> archive/backup retention handled per regulation
~~~

Every consumer must support idempotent replay and deletes. If a consumer is offline for 3 days and receives an older UPSERT after DELETE, it must never resurrect purged data. Design retention/tombstones/checkpoints to exceed maximum replay windows.

### 22.5. Embeddings Are Not Proof of Anonymization

Embeddings do not always eliminate the risk of inferring personal data from source texts or metadata. If inputs contain PII, evaluate privacy rules before calling external embedding services or storing vectors elsewhere; control query permissions, retention, and deletion by document/source ID.

## 23. Operations Runbook: When a Specialized Store Misbehaves

### 23.1. Triage Incidents Before Changing Architecture

| Symptom | Likely Suspects to Investigate | Action |
|---|---|---|
| Rising search p95 | Query plan, heavy filters, shard/segment pressure | Trace query, check capacity, tune index settings |
| Search returns stale data | Consumer lag, refresh interval, missed events, stale revisions | Compare source revision vs projection checkpoint |
| Poor vector relevance | Model quality, data drift, ANN recall, ACL filters | Offline eval, exact baseline, rerank tests |
| Missing time-series buckets | Late arrivals, TTL, failed rollups, timezones | Audit raw/event times, replay/repair |
| OLAP double-counted totals | Event replays, join fan-out, missing fact dedupe | Reconcile facts by business key/revision |
| Graph traversal timeouts | Supernodes, excessive hops, unbounded queries | Measure degree distribution, revise query/indexes |
| New store throttled | Traffic bursts, hotspots, batch sizes, index amplification | Backoff/jitter, rate limits, capacity/key design |
| Data lost after reindex | Incomplete catch-up or stale backfill overwrite | Halt cutover, replay from source with guards |
| Java pools exhausted | Per-request client creation, leaks, long queries | Inspect client lifecycles and pool metrics |
| Rollback blocked | Old store stopped updating, incompatible schemas | Rebuild/catch up old store per plan |

### 23.2. Investigation Sequence for "Dashboard Numbers Are Wrong"

~~~mermaid
flowchart TD
    ISSUE["User reports wrong data"]
    AUTH["Verify tenant, permissions,\nquery parameters, and time range"]
    SOURCE["Read authoritative source\nand revision"]
    PROJ["Read projection by ID\nand checkpoint"]
    CAUSE{"Do source and projection differ?"}
    QUERY["If equal: inspect query logic,\nfilters, timezones, aggregations"]
    LAG["If different: inspect CDC lag,\nconsumer errors, replays, and deletes"]
    FIX["Repair from source by version,\nnever overwrite blindly"]
    ISSUE --> AUTH --> SOURCE --> PROJ --> CAUSE
    CAUSE -->|"No"| QUERY
    CAUSE -->|"Yes"| LAG --> FIX
~~~

Runbooks need **explicit owners** for both sources and projections. Finger-pointing between teams stretches MTTR. Clarify responsibilities across service owners, data platform, SRE, and security.

### 23.3. When Should a Specialized Store Be Retired?

Architectural choices are reversible:

- Demand drops to a few QPS well within existing-store capabilities.
- The specialized feature is no longer used by the product.
- Measured operational/migration costs exceed benefits.
- Another existing store now delivers matching semantics with better SLAs.
- Security/compliance gaps cannot be closed within organizational constraints.

Retiring a store requires migrating readers, stopping producers, draining/replaying backlogs, exporting/erasing data per policy, revoking credentials, and decommissioning billing resources. Never drop indexes before verifying every read path has migrated.

## 24. Common Anti-Patterns

| Anti-Pattern | Why It Is Wrong | Fix |
|---|---|---|
| "We need a vector DB because AI" | No quality/test corpus or defined access pattern | Benchmark keyword/hybrid/vector on labeled queries |
| "MongoDB scans slowly, replace DB" | Might just lack an index/partition/query fix | Optimize baseline before testing new tech |
| "DB query is 10ms so API will be 10ms" | Network, mapping, rerank, auth, queues unmeasured | Measure end-to-end p95 and layer breakdown |
| Picking by mean latency | Masks p99, error rates, and hot tenants | Measure tail latency under realistic workloads |
| Benchmarking 100 rows | Unrepresentative of production scale/skew | Generate realistic distributions; test cold/warm/mixed |
| Comparing candidate on 10× stronger hardware | Unfair cost/capacity comparison | Normalize TCO and equivalent infrastructure |
| Search index as payment source of truth | NRT/eventual reads can be stale | Decide at the authoritative store |
| Dual-write hoping for atomic MongoDB/search | Failure between writes causes drift | Outbox/CDC, checkpoints, reconciliation |
| Reindexing by copying then flipping alias | Misses events/deletes, stale overwrites | Snapshot W0, catch-up, version guards, verify |
| Using server timestamp on all events to pick winner | Clock skew, late retries | Source-issued aggregate revisions |
| Deploying ANN without checking recall@k | Misses best neighbors | Evaluate against exact baseline and labeled corpus |
| Testing vectors without tenant filters | Prod latency and recall differ sharply | Benchmark with realistic filters and ACLs |
| Unbounded graph query depth | Traversal explosion | Bound hops, fan-out, and timeouts |
| Time series with `tag=requestId` | Cardinality approaches request count | Use bounded query-friendly labels only |
| Treating cache miss as proof of absence | Cache misses/staleness lack authority | Lookup/conditional writes at source |
| Adding OLAP without event dedupe | Replays double-count totals | Fact identities/versions, reconciliation |
| Silent fallback search → source full scan | Cascading overload and mismatched semantics | Admission control + explicit degraded mode |
| Counting only storage/index bills | Ignores ingest, backups, network, on-call | Full-lifecycle TCO |
| Switching on new system and dropping old immediately | No rollback on data bugs | Shadow/canary, checkpoints, rollback window |
| Skipping data deletion in projections | PII lingers in indexes/vectors/backups | Deletion workflows and retention checks |
| Letting clients choose tenant or index names | Cross-tenant / arbitrary access risk | Allowlist mappings and server-side authZ |

## 25. Four Decision Scenarios Grounded in Metrics

### 25.1. Scenario A — Heavy Telemetry That Does Not Need a New TSDB Yet

A Java service writes to Cassandra by `(tenant, device, day)`, sorted by timestamp. New requirement: 24-hour charts at 5-minute resolution with 90-day raw retention.

Hypothetical benchmark:

| Metric | Existing Tuned Cassandra | Candidate TSDB |
|---|---:|---:|
| Query p95 at 300 QPS | 180 ms | 125 ms |
| SLO | ≤ 250 ms | ≤ 250 ms |
| Freshness p99 | 8 seconds | 7 seconds |
| Query error rate | 0.05% | 0.05% |
| Relative 12-month TCO | 1.0× | 1.8× |
| Rebuild / operate | Existing runbooks | Requires new ops capability |

**All numbers are hypothetical.** Both meet the SLO; the TSDB is 55 ms faster yet costs more and adds a new pipeline. While product needs remain single-device bucketed charts, a well-founded decision is **hold off on adding a TSDB**, stay on Cassandra, and monitor p99, hot partitions, and growth.

**Revisit triggers:** ad-hoc time-window queries across thousands of devices surge; retention/rollups become bottlenecks; baseline repeatedly breaches SLO or Cassandra cost grows disproportionately.

### 25.2. Scenario B — Ticket Search Fails Quality Targets

The system has 8 million tickets at ~250 QPS; users search via natural phrases and synonyms. Exact MongoDB queries are fast, yet UX needs relevance and fuzzy matching.

**Hypothetical** test results:

~~~text
Requirement:
  p95 < 300ms
  NDCG@10 >= 0.82
  search freshness p99 <= 30s

MongoDB baseline with indexes:
  p95 = 210ms
  NDCG@10 = 0.62

Dedicated search index:
  p95 = 145ms
  NDCG@10 = 0.88
  freshness p99 = 9s
  extra estimated TCO = +45%
~~~

Here the baseline hits latency targets yet **fails result quality**. The search store clears all hard gates with measured benefit. Issue a **conditional GO** after testing tenant ACLs, source revisions, deletes, replays, and reindex capability.

Crucially, never explain this as "MongoDB doesn't support search"; the concrete decision states **the evaluated baseline configuration failed business relevance gates**, whereas the candidate cleared them in benchmarks.

### 25.3. Scenario C — Vector Search Looks Great in Demos Yet Fails Evaluation

A team pilots semantic search across 120,000 Vietnamese documents. A few hand-picked demo queries look impressive, yet on the labeled evaluation set:

~~~text
Keyword baseline:
  NDCG@10 = 0.81
  p95 = 90ms

Vector-only ANN:
  NDCG@10 = 0.74
  p95 = 160ms
  recall@20 (vs exact ANN baseline) = 0.91
  metadata filter degrades recall on small tenants
~~~

All numbers are hypothetical examples. Vector-only lowered quality while increasing latency and cost; the sound decision is **NO-GO on vector-only**. Further research into better embedding models, hybrid retrieval, or query-intent classification is fine, subject to a new experiment and go/no-go gates.

Never substitute cherry-picked demos for representative evaluation sets.

### 25.4. Scenario D — Graph Traversal Is a Core Access Pattern

An equipment graph has 5 million nodes and 40 million relationships. The product needs 1–5 hop blast-radius analysis returning affected devices within seconds.

A pure document model requires many Java round-trips, whereas a graph engine handles bounded traversals and suitable indexes cleanly. Benchmarks should measure by **fan-out and node types**, not just total node count. If real-workload benchmarks outperform substantially, Neo4j/a graph store can be the **right specialized store**.

However, if the organization **already runs Neo4j**, the right choice is likely extending a read model in the existing Neo4j deployment—**not adding a second graph vendor**. One deeper concern still requires design: when the graph updates asynchronously from device sources, impact analysis must clarify "graph as of which time/revision".

### 25.5. Recording Final Decisions for All Four Cases

| Case | Illustrative Decision | Primary Reason | Revisit Trigger |
|---|---|---|---|
| A: telemetry | Keep existing Cassandra | Meets SLO; TSDB adds insufficient marginal value | SLO/cost breach as query scope expands |
| B: ticket full-text | Add search projection | Measured quality gain | Lag, rebuilds, or TCO exceeds budget |
| C: vector-only | Do not deploy yet | Failed quality gate | New model/hybrid passes benchmarks |
| D: dependency graph | Use existing graph store | Multi-hop traversal is a clear core pattern | Fan-out or consistency misses target |

This is an **illustrative decision exercise**, not buying advice for any specific product. Real choices depend on measured benchmarks, constraints, and ops teams.

## 26. Test Plan to Prove the Decision

### 26.1. Integration Test Matrix

| Scenario | Setup | What to Verify |
|---|---|---|
| Source point lookup | Read entity by known ID | Authorized version, accurate revision, p95 met |
| Keyword search | Labeled Vietnamese corpus | NDCG/precision/recall pass thresholds |
| Multi-tenant search filter | Two tenants share matching keywords | Zero cross-tenant hits or snippets |
| Vector ANN vs exact baseline | Exact KNN over evaluation set | Recall@k, latency, and model quality align |
| High-selectivity vector filter | Small tenant with 1% of corpus | No ACL leaks, quality meets target |
| Vector model upgrade | Generate v2 embeddings | No mixed embedding spaces, rollback works |
| TSDB late events | Offline device uploads past readings | Rollups amend properly or policy flags exclusions |
| Duplicate telemetry | Replay same measurement event | COUNT/AVG never double-counts if dedupe required |
| Cassandra hot partition | Single device/tenant emits bulk of events | Latency/compaction doesn't stall cluster |
| Graph supernode | High-degree node | Limits, timeouts, and bounded expansion hold |
| Graph cycles | Cyclic relationships | Queries terminate cleanly without miscounting |
| OLAP replay | Consumer replays a full day | Fact aggregates do not double-count |
| OLAP late correction | Refund after month close | Fact/reversal math accurate |
| Search index lag | Write source and delay indexer | API reflects freshness accurately |
| Reindex overlap | Backfill rev 10 arrives after CDC rev 11 | Rev 11 wins; no regression |
| DELETE replay | Delete then receive stale UPSERT | No data resurrection |
| Multi-target partial failure | Search succeeds, vector times out | Independent checkpoints, idempotent replay |
| Store unavailable | Specialized store disconnects | Circuit breaker/fallback protects primary source |
| Request cancellation | Client aborts HTTP call | Connections/queries do not hang forever |
| Cost spike | Burst QPS and ingestion | Auto-scaling/throttling and budget alerts fire |
| Shutdown/restart | Process killed mid-event | No lost checkpoints, clean replay |
| Data deletion | Erase qualifying entity | All projections/indexes obey deletion policy |

### 26.2. Source-and-Projection Consistency Test

~~~text
Given:
  Source Ticket T-108 revision=10, status=OPEN
  Search projection revision=10

When:
  Source commits revision=11, status=CLOSED
  Consumer receives rev 11 and writes search
  Consumer crashes before committing offset
  Broker replays rev 11
  An older rev 10 is delivered late

Then:
  Source remains rev 11, CLOSED
  Search projection remains rev 11
  Replay rev 11 is idempotent
  Stale rev 10 is skipped/rejected
  No duplicate side effects
~~~

This verifies a derived store's **consistency protocol**, not merely that the Java SDK returned without throwing. For time-series delta events or counters, design dedicated deduplication rather than naive last-write-wins.

### 26.3. Java Resource and Performance Tests

Under 100 concurrent API requests in test:

- Clients/pools are shared, never created per request.
- Sessions/connections/cursors close on success, timeout, and exception paths.
- Query responses cap limits/page sizes, avoiding unbounded heap materialization.
- Retries and batch concurrency stay within budgets.
- HTTP timeouts propagate downstream without holding resources indefinitely.
- Latency stats are never skewed by dropping failed requests or coordinated omission.
- Security filters remain enabled in all benchmarks, not only production.

Run production-like tests in staging or isolated environments with quotas, budgets, and non-sensitive data. Never thrash production clusters or delete live indexes to "test rollback".

### 26.4. Writing an Honest Benchmark Report

A useful report contains:

~~~text
Decision candidate: search-read-model-v2
Query workload: ticket search, 200 QPS, 8M docs
Dataset: synthetic, derived distribution, seed 2026
Environment: node sizes / replicas / zones / settings
Baseline: MongoDB with specified indexes
Candidate: Search store with specified analyzers/index schema
Warm/cold: both tested
Results: latency percentiles, error rate, freshness, relevance
Cost: hardware/managed, network, pipeline, people
Limits: not tested during full AZ outage
Decision: conditional GO, pending failure/ACL tests
~~~

Never stamp "production-ready" without fault tests, security tests, or a cost model. A benchmark with clear limits stays valuable when those limits are stated openly.

## 27. Practice Exercises with Guided Solutions

### Exercise 1 — "We Need a Search Engine Because SQL Is Slow"

An API looking up orders by `orderId` has p95 = 1,200 ms; the table has no index on `orderId`. Should you deploy a search engine?

**Answer:** Not yet. Key lookups should examine indexes/query plans, partitioning, network, and N+1 issues first. Consider a search engine only when full-text/relevance/facets are required or a well-indexed baseline still misses measured SLOs.

### Exercise 2 — Baseline Meets SLO, Candidate Is Faster

MongoDB baseline hits p95 90 ms against a 250 ms SLO. A new search store hits p95 45 ms at 2.5× TCO and needs an on-call team. Go immediately?

**Answer:** Not by default. Without another quality, feature, or scale gap, shaving 45 ms rarely justifies the cost and complexity. Record a no-go and revisit triggers.

### Exercise 3 — Series per Device vs Series per Request

A telemetry pipeline puts `requestId` into point tags. What happens?

**Answer:** Series cardinality approaches total request count, overwhelming metadata, indexes, and RAM. Use stable query-aligned dimensions in tags; keep `requestId` in fields or event metadata if needed for audit/dedupe.

### Exercise 4 — Is Read Lag a Bug or Expected Behavior?

A ticket commits to MongoDB at revision 7; a search query 100 ms later returns revision 6. Product accepts `freshness ≤ 10 seconds`. Does this breach the SLO?

**Answer:** Not necessarily. This may sit well within the lag budget; measure p99 source→search visibility against the contract. For business-critical mutations, read authoritative state instead of relying on search.

### Exercise 5 — Evaluating a Vector Store

A vector store achieves 30 ms latency, yet `recall@20` drops to 0.60 with tenant metadata filters. Pick it for speed?

**Answer:** No if the recall hard gate is higher. Tune filters/indexes, ANN parameters, or hybrid retrieval and re-benchmark. If quality still fails, NO-GO.

### Exercise 6 — Switching Embedding Models

You upgrade the query model from v1 to v2 while leaving old v1 vectors in the index. Risk?

**Answer:** The two embedding spaces are unlikely to be compatible. Re-embed the corpus, build index v2, verify quality, cut over with rollback, and version schemas/models.

### Exercise 7 — Graph Supernode

A 5-hop Cypher query from a node with 500,000 neighbors times out. Must you switch graph vendors?

**Answer:** No. First inspect query semantics, edge directions, indexes, degree distributions, traversal bounds, filters, and fan-out. Compare alternative vendors only if reasonable optimization still misses workload targets.

### Exercise 8 — OLAP Double-Counting Revenue

A payment event delivers twice after a consumer crashes post-commit. The warehouse has two identical fact rows. Fix?

**Answer:** Define fact identity/revisions or event-ID deduplication, implement business-accurate upserts/reversals, and reconcile against the source. Never manually subtract one row without fixing the replay protocol.

### Exercise 9 — Backfill Arrives After Live Update

Backfill writes revision 10 to search after CDC already wrote revision 11. What safeguard is missing?

**Answer:** A shared source-version/OCC guard across both backfill and live consumers. Otherwise the index regresses; refreshing alone won't cure it.

### Exercise 10 — Fallback to Primary Source

The search cluster goes down; all 1,000 QPS fall back to MongoDB `Scan`. What happens?

**Answer:** Cascading failure overwhelms the authoritative source. Fallbacks must execute equivalent, indexed queries within explicit capacity/rate limits; otherwise return controlled degraded/unavailable responses.

### Exercise 11 — Data Residency

A hosted vector service runs in a foreign region and asks to ingest real customer documents. Go ahead purely for high quality?

**Answer:** No. Data residency, privacy, encryption, embedding storage, and retention are hard gates. Test with compliant datasets and verify regional controls first.

### Exercise 12 — Unrebuildable Projection

A new search index is super fast, yet event logs retain only 7 days while full corpus rebuilds take 12 days and no full source snapshot exists. Production-ready?

**Answer:** No—you lack a complete rebuild/reconciliation path. Extend log retention, add snapshots/canonical rebuilds, or redesign to cut RTO within retention.

### Exercise 13 — Reporting "As Of"

A warehouse batch refreshes every 30 minutes while the UI displays revenue as real-time data. What is wrong?

**Answer:** The consistency contract is hidden. Expose `asOf`/refresh watermark metadata or read the authoritative source where real-time is mandatory, setting clear UI expectations.

### Exercise 14 — Weighted Score vs Hard Gate

Store A scores 4.8/5 overall yet cannot satisfy mandatory data-deletion policies; Store B scores 4.1/5 and passes all hard gates. Which wins?

**Answer:** Disqualify or remediate Store A before comparing scores. Never let low weights on security/compliance override mandatory requirements.

### Exercise 15 — Budgeting Reindex Costs

A search cluster uses 1 TB storage; mapping upgrades require running v1 and v2 simultaneously for 3 days. Cost estimates list only 1 TB. What is missing?

**Answer:** Temporary dual-index/replica footprint, reindex I/O/compute, network, backups, cluster headroom, monitoring, and engineering time. TCO cannot measure steady-state storage alone.

### Exercise 16 — When Can a Deployed Store Be Retired?

An app drops to 1 QPS of graph queries over 20,000 nodes doing strictly 1-hop adjacency lookups. Keep a dedicated cluster forever?

**Answer:** Re-evaluate baselines on existing stores, total cost, and migration risk. If queries and permissions hold after migrating, plan a controlled retirement rather than keeping it out of sunk-cost bias.

## 28. Decision Checklist Before Adding a Specialized Store

1. **Access pattern:** Defined at least one concrete query with inputs, filters, sorts, outputs, cardinality, and actor?
2. **SLOs:** Written measurable targets for p95/p99, QPS, error rates, freshness, quality, and retention?
3. **Authority:** Designated authoritative entities/fields and consistency contracts between source and projections?
4. **Baseline:** Benchmarked a reasonably tuned index/key/query design on the existing store, not a bad scan?
5. **Data distribution:** Test dataset reflects production size, skew, hot keys, cardinality, late events, and tenant profiles?
6. **Fair benchmarks:** Candidates compared on equivalent infra/budgets and methods, testing cold/warm and mixed loads?
7. **Quality:** Search/vector evaluated with labeled corpora and recall/NDCG; graphs with depth/fan-out; analytics with aggregate correctness?
8. **Hard gates:** Security/ACL, correctness, data residency, availability, restore/rebuild, and budget all satisfied?
9. **Consistency:** Eventual/NRT/read-your-writes differences surfaced in APIs and UX without hiding lag?
10. **Versioning:** Events carry revisions, stable IDs, and dedupe/replay protocols; backfills cannot overwrite live updates?
11. **Data deletion:** Erasure workflows cover source, cache, search, vector, analytics, and archives per policy?
12. **Java SDK:** Driver/client lifecycles, pooling, limits, timeouts, retries, and cursors/streams handled properly?
13. **TCO:** Accounted for compute, storage, network, ingest, write amplification, reindexing, backups, licenses, and on-call?
14. **Capacity:** Tested bursts, hot partitions, supernodes, high-cardinality series, and overload behavior?
15. **Recovery:** DR runbooks, RTO/RPO, checkpoints, restore/reindex drills, and fault injection verified?
16. **Migration:** Snapshot watermarks, backfills, CDC catch-up, shadow/canary, cutover, and rollback windows planned?
17. **Metrics:** Instrumented ingestion lag, projection freshness, query quality/latency, error/throttle rates, and cost?
18. **Ownership:** Clear owners for schemas, backups, security, upgrades, on-call response, and decommissioning?
19. **No-go:** Explicit disqualification rules so weighted scores never bypass hard gates?
20. **Revisit:** Documented QPS/volume/cost/quality triggers to re-evaluate in 3–6 months?

## 29. Official Documentation to Check During Implementation

Features, quotas, SDKs, and capabilities vary by version, edition, deployment type, and region. When committing to a real solution, check documentation for **your exact version**:

- [MongoDB Manual — Indexes](https://www.mongodb.com/docs/manual/indexes/) — document-store indexing/query baselines and limits.
- [Redis Documentation](https://redis.io/docs/latest/) — data structures, persistence, and memory/caching trade-offs.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — partition/query modeling, consistency, retention, and ops.
- [Neo4j Cypher Manual](https://neo4j.com/docs/cypher-manual/current/) — traversals, query plans, and graph modeling.
- [Elasticsearch Reference](https://www.elastic.co/guide/en/elasticsearch/reference/current/index.html) — search relevance, mappings, refresh, reindex, and aliases.
- [OpenSearch Documentation](https://docs.opensearch.org/) — search/vector APIs, query DSL, indexing, and versioned operations.
- [PostgreSQL Documentation](https://www.postgresql.org/docs/current/) — SQL/indexes/`EXPLAIN` for relational baselines.
- [Timescale Documentation](https://docs.timescale.com/) — time-series hypertables/aggregations/retention per product.
- [ClickHouse Documentation](https://clickhouse.com/docs) — analytical/columnar storage, ingestion, and query processing.

**Never use a marketing feature page claiming Feature X as proof it meets SLO Y.** Official docs explain mechanisms and limits; decisions still require benchmarks, security reviews, and testing against your own application workload.

## 30. Conclusion: The Right Technology Is the One Solving Measured Needs

Choosing a specialized store never starts with "which technology should we use?"—it starts with:

~~~text
1. Which questions do users need answered?
2. What do actual query shapes and data look like?
3. Is the existing store already used properly?
4. Which SLOs or quality gates are failing, by what measurements?
5. Does the candidate close that gap within budget and risk?
6. Who owns data, versions, replay, deletion, and recovery?
7. Can we roll out, observe, roll back, and retire cleanly?
~~~

Time-series stores shine when time-range/rollup/retention paths are measured bottlenecks. Search and vector stores shine when relevance or semantic retrieval exceeds what existing read paths can meet within SLOs. Graph stores fit when multi-hop traversals, paths, and relationships form the query core. Analytical/columnar stores fit large multi-dimensional aggregate scans. Yet **never add a store** when MongoDB, Redis, Cassandra, Neo4j, or an existing solution already meets requirements well.

Whenever adding a store is warranted, treat it as a **read model with an explicit contract**: keys/schemas, consistency, freshness, cost, IAM, versioning/replay, tests, and rebuild lifecycles. The goal of NoSQL design in Java is not owning as many databases as possible—it is delivering the **right data, with the right permissions, at the right time, within budget** for the queries that matter.
