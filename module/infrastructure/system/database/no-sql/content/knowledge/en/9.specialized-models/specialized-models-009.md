# Specialized Capabilities Inside Multi-Model Systems

A service-booking application may need to store **provider profiles as documents**, locate providers **near a customer's location**, search by **natural-language descriptions**, explore **relationships between customers and services**, analyze **activity history over time**, and recommend **semantically similar** options. Handling each need with a separate database forces the application to sync multiple data copies, operate multiple systems, and resolve cross-store consistency issues.

A **multi-model database** aims to support multiple data representations or query paradigms on a single platform. These capabilities can include document, key-value, graph, full-text search, geospatial, time series, and vector search. However, **sharing the “multi-model” marketing label does not guarantee all capabilities share one storage layout, one query syntax, one transaction scope, or instant index visibility**.

This lesson focuses on the question: **how do specialized capabilities operate inside a multi-model system, when should they be used, and what boundaries must be verified before designing an application?** Examples use a service-booking platform and illustrate concrete syntax from popular databases. Exact syntax, indexes, consistency levels, and limits depend on the product, version, configuration, and deployment model.

## 1. From “Multi-Model” to “Specialized Capabilities”

First, separate three concepts that are often conflated.

| Concept | Question it answers | Examples |
|---|---|---|
| **Data model** | How are entities represented and linked? | Document, graph, key-value, wide-column |
| **Specialized capability** | What queries or processing is the system optimized for? | Keyword search, graph paths, geographic distance, nearest-vector search, time-windowed aggregation |
| **Deployment architecture** | Where do those capabilities live and what do they share? | One engine, multiple engines inside one service, or separate stores synced via events |

A document database can offer geospatial search without calling itself a graph model. A graph database can include a full-text index to look up vertices, yet full-text search does not become the same operation as graph traversal. A platform exposing multiple APIs may not let every API query the exact same underlying record directly.

### Three Architectures Easily Confused

1. **Single engine supporting multiple models or query modes:** data and specialized structures live under one product/engine, with either a unified query language or multiple query layers.
2. **Managed service offering multiple APIs/models:** the provider unifies operations and the admin console, while individual APIs may use separate accounts, formats, indexes, transactions, or datasets.
3. **Polyglot persistence:** the application uses specialized products—such as a document database as the primary store, a search engine for text retrieval, and a graph engine for relationships.

All three approaches can serve business needs. When reading documentation for a “multi-model” product, verify **whether data is genuinely shared**, **whether queries compose in a single execution**, and **how long updates in one model take to become visible in another**.

## 2. A Business Example Involving Multiple Models

Suppose a service-booking platform manages these entities:

- **Provider:** service provider with name, address, description, and categories.
- **Service:** offered service, price, terms, and duration.
- **Customer:** customer with tenant- or account-scoped access.
- **Booking:** service reservation and processing status.
- **Interaction:** views, searches, ratings, and time-ordered events.
- **Relation:** which category a provider belongs to, which services a customer used, and which services relate to one another.
- **Embedding:** semantic vector representing a service title or description.

A service document might look like:

~~~json
{
  "_id": "svc-101",
  "tenantId": "tenant-a",
  "providerId": "pro-17",
  "title": "Home AC Maintenance",
  "description": "Cleaning, refrigerant check, and inspection of residential air conditioners",
  "category": "home-maintenance",
  "priceMinor": 350000,
  "currency": "VND",
  "status": "ACTIVE",
  "location": {
    "type": "Point",
    "coordinates": [106.7009, 10.7769]
  },
  "tags": ["ac", "cleaning", "at-home"],
  "updatedAt": "2026-11-14T08:00:00Z"
}
~~~

The system may need to answer:

| Request | Typical matching model/capability | Conditions for a correct result |
|---|---|---|
| Fetch details of `svc-101` | Document or key-value lookup | Right service and access permissions |
| Find services matching “AC maintenance” | Full-text search | Accurate language analysis, ranking, and filters |
| Find services within a 5 km radius | Geospatial | Accurate coordinates, units, geometry, and distances |
| Trace customer → service → provider paths | Graph traversal | Directed relationships, hop bounds, and tenant scope |
| Count bookings per hour | Time-series/aggregation | Timestamps, time zones, late arrivals, and retention |
| Find services matching “AC not cooling” | Vector search | Compatible embeddings, relevance, and mandatory filters |

This is not a mandate to deploy six separate databases. A multi-model platform can satisfy multiple needs on one foundation, provided **specific capabilities** are compared against **actual requirements**.

## 3. What Does a Multi-Model System Store, and What Is the Source of Truth?

A helpful mental model:

~~~mermaid
flowchart TD
    A["Service booking application"] --> B["API and business rules"]
    B --> C["Primary store: Service / Provider / Booking"]
    C --> D["Full-text index"]
    C --> E["Geospatial index"]
    C --> F["Graph vertices / edges"]
    C --> G["Vector index"]
    C --> H["Time-series / rollup"]
    D --> I["Query + ranking + filters"]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J["User-authorized results"]
~~~

This is a **logical** diagram; it does not assert every engine builds each structure identically.

If a multi-model platform stores primary documents and builds multiple index types over them, those indexes are **access paths**, not necessarily independent business copies. If graph or search runs on a separate store, they may be **projections** fed from the primary store via events/CDC. Both choices carry distinct responsibilities:

- Source of truth: where are authoritative prices, booking states, or ownership decided?
- Updates: how does renaming a service or deleting a provider update indexes/edges/vectors?
- Transactions: are document edits and search-structure updates atomic?
- Recovery: after backup/restore, must indexes and projections be rebuilt?
- Sync failures: can a stale search hit still point to a deactivated service?

**Using a single product does not automatically make every model immediately consistent.** Understand every write path and result freshness guarantee.

## 4. Document Capability: A Flexible Foundation for Entities

The document model fits well when an entity has nested structure and is typically read or updated as a unit.

Example:

~~~json
{
  "_id": "pro-17",
  "name": "An Tam HVAC Services",
  "contacts": {
    "phone": "+84xxxxxxxxx",
    "email": "contact@example.invalid"
  },
  "serviceArea": {
    "cities": ["Ho Chi Minh City", "Binh Duong"],
    "remoteSupport": false
  },
  "certifications": [
    { "code": "CERT-A", "issuedYear": 2024 },
    { "code": "CERT-B", "issuedYear": 2025 }
  ]
}
~~~

Documents let you model provider-specific attributes without forcing every provider to hold identical certification lists. Yet “schema flexibility” never means skipping validation:

- `providerId` and `tenantId` must have explicit types and meanings.
- Certification lists can be validated against business rules.
- Unbounded arrays hurt document size and concurrent updates.
- If queries frequently filter by certifications, an index on the appropriate path may be needed.

Documents serve well as an **entity store**, yet deep relationship traversals, text ranking, time windows, or vector similarity should not be forced onto ordinary document scans.

## 5. Graph Capability: Querying Relationships as First-Class Citizens

In a graph model, data is modeled as **vertices** and **edges**. Vertices represent entities; edges represent directed or undirected relationships per the engine's model.

~~~text
Customer (cus-7)
  ├── BOOKED ──> Service (svc-101)
  ├── FOLLOWS ──> Provider (pro-17)
  └── REVIEWED ──> Service (svc-205)

Service (svc-101)
  ├── OFFERED_BY ──> Provider (pro-17)
  └── RELATED_TO ──> Service (svc-205)
~~~

A document storing `service.relatedServiceIds` can also hold links, yet when queries ask “find all related services within two or three hops without passing through suspended providers,” **graph traversal** is usually far cleaner than hand-rolled multi-step loops in application code.

### Specialized Graph Queries

| Operation type | Business question | What must be defined |
|---|---|---|
| Depth-bounded traversal | Related services within at most 3 hops? | Edge direction, depth limit, allowed edge types |
| Shortest path | Shortest relationship path between two entities? | Weighted or unweighted, permitted edges |
| Reachability | Through which permission groups can a customer reach a service? | Path rules and security constraints |
| Pattern matching | Which providers have customers who booked service A then B? | Ordering, relationship types, time bounds |
| Centrality/community | Which providers or services sit centrally in the network? | Algorithm, batch/online mode, compute cost |

**Graph traversal is not merely repeated JOINs.** Query semantics are tied to **paths**: step counts, traversal direction, vertex/edge types traversed, and whether vertices/edges can repeat.

### Illustrative ArangoDB AQL Syntax Example

A system supporting both documents and graphs such as ArangoDB can query documents and graphs using AQL. The following examples assume a `services` collection and a named graph `serviceRelations` with matching vertex/edge definitions.

~~~aql
FOR service IN services
  FILTER service.tenantId == @tenantId
  FILTER service.status == "ACTIVE"
  RETURN {
    id: service._id,
    title: service.title
  }
~~~

Traversal example:

~~~aql
FOR vertex, edge, path IN 1..2 OUTBOUND @startVertex
  GRAPH "serviceRelations"
  FILTER vertex.tenantId == @tenantId
  RETURN DISTINCT {
    id: vertex._id,
    title: vertex.title,
    relationType: edge.type
  }
~~~

In these examples, `@tenantId` and `@startVertex` are bind parameters. `@startVertex` is a valid vertex identifier, such as `collection/key` depending on setup. Collection and graph names are defined in the system.

**Security note:** filtering `vertex.tenantId` only on returned vertices **does not prevent traversal from walking across another tenant's edges or intermediate vertices**. In a multi-tenant shared graph, validate edges, constrain tenant scope along the entire path, block cross-tenant hops, and verify permissions on the starting vertex. The AQL snippet above illustrates **traversal syntax**, not a complete authorization policy.

### When Graphs Are Not a Good Fit

- Data has only a few simple relationships adequately read by ID.
- Queries mostly fetch a single complete document by key.
- High-volume time-series writes rarely traverse relationships.
- Edges are overly dense or include **supernodes** with millions of edges causing traversal blowups.
- Long path queries cause combinatorial explosion.

Vertex and edge counts alone do not determine cost. Evaluate **branching factor, traversal depth, selectivity, graph partitioning, and cross-partition hops**.

## 6. Full-Text Search Capability: Understanding Text Beyond Raw String Comparison

A query like:

~~~text
title == "AC maintenance"
~~~

is merely an equality check. A **full-text search** engine supports tokenization, normalization, relevance ranking, and matching varied phrasings of the same need.

### Simplified Pipeline

~~~mermaid
flowchart LR
    A["Text document"] --> B["Analyzer: tokenization, normalization"]
    B --> C["Inverted index: token → documents"]
    D["Search query"] --> E["Query analyzer"]
    E --> C
    C --> F["Candidate matching"]
    F --> G["Ranking and filters"]
    G --> H["Results"]
~~~

An **inverted index** maps tokens to lists of documents containing them. Engines typically also store positions, term frequencies, corpus statistics, and metadata to support phrase queries and scoring.

Capabilities may include:

- **Tokenization:** splitting text into tokens.
- **Normalization:** handling case, diacritics, characters, and forms per analyzer.
- **Stemming/lemmatization:** reducing words to roots in supported languages.
- **Phrase search:** matching phrases with order and proximity constraints.
- **Fuzzy search:** tolerating minor typos under explicit edit rules and costs.
- **Relevance scoring:** scoring matches, e.g., BM25-family algorithms.
- **Field boosting:** prioritizing title matches over description matches when specified by the search contract.

**Language matters.** Vietnamese word segmentation, diacritics, and proper nouns cannot be assumed to match English quality automatically. The query `"sửa điều hòa"` (“AC repair”) and document `"bảo dưỡng máy lạnh"` (“air conditioner maintenance”) also differ in wording; pure lexical search may miss the connection without synonyms or semantic search.

### Search Results Still Need Business Filters

Suppose a query matches keywords across services, yet some belong to another tenant or are suspended. The application must constrain:

~~~text
tenantId = authorized user tenant
AND status = ACTIVE
AND match_full_text(title, description, query)
ORDER BY relevance DESC
~~~

Authorization and status filters must apply at the **right stage** in the pipeline. Fetching global top 10 and filtering by tenant afterward can yield too few results and drop valid tenant services that ranked outside the global top 10.

### Search Indexes May Not See New Writes Immediately

Some architectures maintain inverted indexes asynchronously or rely on refresh intervals. Hence a newly committed document may not appear in search results instantly. If the business requires “newly posted services must be searchable right away,” verify the **read-after-write visibility** of the product's search capability.

## 7. Geospatial Capability: Location Is Geometric Data

A booking platform may need:

- Providers within a 5 km radius.
- Stores inside a polygonal service zone.
- Closest drop-off points by distance.
- Records intersecting a stored geographic region.

A location is not just two arbitrary numbers. You must know the **coordinate reference system**, axis order, units, and geometry understood by the database.

### GeoJSON Point Example

~~~json
{
  "location": {
    "type": "Point",
    "coordinates": [106.7009, 10.7769]
  }
}
~~~

In GeoJSON commonly used by MongoDB, coordinates follow **[longitude, latitude]** order. Swapping to [latitude, longitude] places the point in the wrong location even if both numbers are valid.

### MongoDB Example with a 2dsphere Index

MongoDB is a document database with built-in geospatial support; this example illustrates **a specialized capability inside a document engine**, without implying MongoDB implements graph, time-series, and vector models via the exact same mechanism.

~~~javascript
db.providers.createIndex({
  location: "2dsphere"
});

db.providers.find({
  tenantId: "tenant-a",
  status: "ACTIVE",
  location: {
    $near: {
      $geometry: {
        type: "Point",
        coordinates: [106.7009, 10.7769]
      },
      $maxDistance: 5000
    }
  }
});
~~~

In this example using a GeoJSON Point and `2dsphere` index, `$maxDistance` is in **meters**. The query locates documents within at most 5,000 m under spherical geospatial semantics. Verify version-specific behavior and restrictions on combining `$near` with other operators, indexes, and query shapes.

### Geographic Distance Differs from Travel Time

Two points 2 km apart as the crow flies may require a 7 km drive or 20 minutes in traffic. Geospatial indexes handle positions and geometry; **road-network routing** is a complementary problem that may require a graph or dedicated routing service.

Key reminders:

- Standardize CRS and coordinate ordering.
- For service zones, distinguish **point-in-polygon** from **distance to centroid**.
- Handle data near poles, the antimeridian, and complex polygons with proper geographic semantics.
- Continuously moving locations have different update rates and staleness windows than static addresses.
- Locations and movement history can be sensitive data; enforce clear access controls and retention policies.

## 8. Time-Series Capability: Data Changing Over Time

Time series represent data where the time axis is essential, such as:

- Device temperatures per minute.
- Hourly booking counts.
- Request counts and latency over timestamps.
- Vehicle positions at observation timestamps.
- Prices or inventory levels observed over time.

An event record might look like:

~~~json
{
  "tenantId": "tenant-a",
  "deviceId": "dev-51",
  "eventTime": "2026-11-14T08:10:00Z",
  "ingestedAt": "2026-11-14T08:10:04Z",
  "metrics": {
    "temperatureC": 24.6,
    "batteryPercent": 81
  }
}
~~~

### Distinguish Two Timestamps

- **Event time:** when the event happened at the source.
- **Ingestion time:** when the system received or stored the event.

If a device loses connectivity and backfills later, events can arrive 2 hours late. Counting by ingestion time produces a different chart than counting by event time. Never overload one ambiguous `createdAt` field for both meanings.

### Specialized Time-Series Capabilities

| Capability | Meaning | Impact |
|---|---|---|
| Time-based partitioning | Groups or organizes data by time intervals | Speeds up range reads, retention, and data lifecycle management |
| Append-optimized writes | Efficiently ingests continuous streams of new events | Lowers cost for steady write workloads depending on engine |
| Windowed aggregation | Aggregates over 1-minute, 5-minute, 1-hour windows | Powers dashboards and alerts |
| Downsampling/rollup | Retains aggregated summaries after raw expires | Cuts storage and speeds historical queries |
| Retention/TTL | Expires data past retention age | Controls costs and enforces retention rules |
| Tags/measurements | Organizes by device, tenant, metric | Shapes indexes and workload distribution |

Example data question:

> “Count completed bookings per hour for tenant-a over 7 days.”

To answer accurately, agree on: whether to count by creation or completion time, UTC or business time zone, whether late status updates revise closed buckets, and how retry duplicates are removed.

### Common Pitfalls

1. **Late or out-of-order events.** Are “closed” windows recomputed?
2. **Timestamp precision.** Milliseconds and seconds cannot be mixed without conversion.
3. **Tag cardinality.** Millions of concurrent `deviceId` values can drive high index/metadata overhead.
4. **Duplicate records.** Retries require event IDs/idempotency for accurate counts.
5. **Retention.** Dropping raw events after 30 days while keeping 12-month reports requires clear rollup and backfill plans.
6. **Contending read and write loads.** Heavy dashboard aggregations can compete with live ingestion.

Built-in time-series support inside a multi-model engine is convenient when linking temporal data with primary documents. However, for massive ingest volumes, heavy analytics, or vastly different retention lifecycles from OLTP, a dedicated TSDB or data warehouse may fit better.

## 9. Vector Search Capability: Proximity by Semantic Representation

An **embedding** is a numeric vector produced by a model from text, images, or other inputs. When two items are semantically related, a well-trained embedding places them close under a chosen metric.

Example intent:

> “AC is running but not blowing cold air, need a technician to inspect.”

A service catalog might not contain the exact words “not blowing cold air.” Full-text search may miss relevant listings, whereas vector search helps surface services matching the intent.

### Conceptual Data Shape

~~~json
{
  "serviceId": "svc-101",
  "embeddingModel": "embedding-model-v1",
  "embeddingVersion": 1,
  "embedding": [0.12, -0.03, 0.08, 0.19],
  "language": "vi"
}
~~~

This four-dimensional vector only **illustrates data shape**. Real embeddings have hundreds or thousands of dimensions, and length must match the index and metric configured for the model in use.

### Components to Distinguish

- **Embedding model:** determines how content maps into numeric vectors.
- **Dimension:** vector length; the index must match.
- **Distance/similarity metric:** cosine, inner product, Euclidean, or another metric.
- **Vector index / ANN:** structure accelerating approximate neighbor search at scale.
- **Top-k results:** nearest candidates under the metric/index.
- **Business filters:** tenant, status, permissions, location, price range.
- **Reranking:** reordering candidates via exact criteria or a secondary model.

### Exact Nearest Neighbor vs. Approximate Nearest Neighbor

Exact distance search compares the query vector against every eligible vector; at scale, cost is high. **Approximate nearest neighbor (ANN)** uses indexes to cut work and boost speed, at the cost of potentially missing some exact neighbors.

Measure:

- **Recall@k:** how many exact metric top-k neighbors were retrieved?
- **Latency p95/p99:** do queries meet latency targets?
- **Business relevance:** do results actually help users beyond numeric proximity?
- **Filtered performance:** do tenant/status filters degrade recall or latency?
- **Index update cost:** how frequently do vectors mutate?

A vector index does not automatically create domain understanding. An embedding model weak on Vietnamese or your specific domain can return “close” results that are unhelpful.

### Embedding Version Compatibility

Never mix vectors from different models in the same search space arbitrarily. Even with identical dimensions, coordinate meanings and vector distributions differ.

When upgrading an embedding model:

1. Declare the current and target embedding versions.
2. Decide whether to maintain two indexes/collections during transition.
3. Backfill new embeddings for source data on a clear plan.
4. Switch query embedding generation to match the active index.
5. Verify quality and cost before retiring the old version.

### Vector Search and Restricted Information

If vectors represent private documents, unauthorized queries must never infer another tenant's documents from rankings or nearby hits. Enforce permission filters with **explicitly guaranteed semantics** during candidate retrieval, re-check access when loading source documents, and govern how query payloads are stored or logged.

## 10. Key-Value, Caching, and ID-Based Access Capabilities

A multi-model system typically offers very fast item/document lookup by key. Yet distinguish:

- **Primary-key reads from the source database.**
- **Key-value caching** storing copied results to offload reads.
- **Session state** with TTLs.
- **Counters or ephemeral state** with distinct concurrency requirements.

Example:

~~~text
Key: service:svc-101
Value: JSON of active service
TTL: 120 seconds
~~~

Caching accelerates detail views while raising questions:

- If a service is suspended right after caching, does the cache keep serving it?
- What is the maximum acceptable TTL for prices or availability?
- If caches flush en masse, how much concurrent load can the database withstand?
- Are cache stampede protection or request coalescing needed?
- Does each tenant have strict namespace and access isolation?

Never treat a cache as the source of truth for bookings or payments when business rules forbid stale reads or lost writes. Use caches for discovery/browsing, while **reading and verifying against the authoritative store** at transaction time under required consistency.

## 11. Analytical Capabilities: Aggregations and Columnar Structures

Some multi-model platforms include aggregations, columnar indexes, or embedded analytics to answer questions like:

- Daily bookings by region.
- Revenue by provider and service category.
- Monthly rating score distributions.
- View-to-booking conversion rates.

Analytical queries scan and group many records, very different from single-ID lookups. Consider:

| Workload | Characteristics | Common bottlenecks |
|---|---|---|
| **OLTP** | Single-entity reads/writes, low latency, strict consistency | Write contention, index cost, tail latency |
| **Search** | Candidate retrieval via tokens, geo, vectors, and ranking | Index fan-out, refresh lag, recall, ranking |
| **Graph** | Multi-hop conditional vertex/edge traversal | Branching factor, traversal depth, cross-partition hops |
| **Time-series** | Continuous writes, time-range filtering | Ingest throughput, retention, cardinality |
| **OLAP/aggregation** | Broad scans and groupings | CPU, RAM, I/O, shuffles, resource contention |

Sharing one engine for OLTP and analytics cuts integration complexity, yet heavy reporting queries can starve real-time bookings. Evaluate **workload isolation**, read replicas/separate compute, query quotas, or export pipelines to a dedicated analytics engine.

## 12. Combined Multi-Capability Queries: Power and Boundaries

Real requests rarely fit a single model:

> “Find 10 open AC maintenance services within 5 km of me, well-rated, used by similar customers, sorted by relevance.”

This query coordinates:

1. **Search:** match keywords/semantics for “AC maintenance.”
2. **Geo:** constrain provider locations.
3. **Document:** verify tenant, status, category, price.
4. **Graph:** traverse customer-to-related-service links.
5. **Aggregation:** compute rating scores per policy.
6. **Ranking:** blend signals into final ordering.

### An Illustrative Pipeline

~~~mermaid
flowchart TD
    A["Keywords + coordinates + user context"] --> B["Validate permissions and normalize input"]
    B --> C["Retrieve candidates via text/vector + geo"]
    C --> D["Filter tenant, status, and service eligibility"]
    D --> E["Enrich with graph and rating signals"]
    E --> F["Score and sort"]
    F --> G["Read current documents to verify"]
    G --> H["Return result page and cursor"]
~~~

**This sequence is logical**, not a claim that every engine runs stages strictly sequentially. Query optimizers may push filters down into indexes earlier or execute stages in parallel.

### Pseudo-Query to Clarify Requirements

~~~text
INPUT:
  tenant = tenant-a
  query = "AC not cooling"
  location = (latitude: 10.7769, longitude: 106.7009)
  maxDistance = 5000 meters

CANDIDATES = semantic_or_text_search(
  query,
  where tenantId = tenant
    AND status = ACTIVE
)

NEARBY = geo_filter(CANDIDATES, location, maxDistance)

RANKED = rank(
  NEARBY,
  textScore,
  vectorScore,
  distanceScore,
  verifiedRatingScore
)

OUTPUT = hydrate_and_authorize(RANKED, limit = 10)
~~~

This is **product-agnostic pseudocode**, not executable query syntax.

Answer these engineering questions before implementing:

- Do filters run **before or after** nearest-vector search? Can tight filtering underfill top-k?
- Does the search index reflect the latest status updates?
- Are graph or rating scores computed live or pre-aggregated?
- If one signal source is unavailable, do we degrade gracefully or fail the request?
- Must results explain why an item ranked highly?
- How stable is pagination when rankings shift continuously?

## 13. Composable Queries Do Not Imply Transactional Guarantees

This is a critical boundary of multi-model systems.

Suppose a provider shuts down. The application wants to:

1. Set `provider.status` to `INACTIVE`.
2. Hide all of their services.
3. Remove the provider from full-text and vector results.
4. Block new bookings.
5. Update graph relationships and reporting metrics.

These steps do not automatically share **one atomic transaction**.

| Component | What to check |
|---|---|
| Source document | Do transactions scope to one document, one collection, or multiple shards? |
| Graph edges | Do edges share the same transaction boundary as vertex documents? |
| Search index | Does the index update synchronously or via refresh/events? |
| Vector index | Do embedding deletes/updates take effect immediately? |
| Time-series/analytics | How are aggregated metrics recomputed? |
| Cache | Can TTLs or delayed invalidation expose stale records? |

### A Business-Safe Design

For **booking creation**, even if search just returned an “open” service, the booking service must re-verify availability and eligibility at the authoritative source right before committing. Enforce invariants via transactions or conditional writes to block bookings on suspended providers.

Search, graph, caches, and vectors serve **discovery and recommendations**. Invariants like “never book a suspended provider” must be enforced on the operational write path, not merely by hiding hits from indexes.

### Eventual Consistency Is Not Automatically a Bug

For hourly view counts, a few minutes of lag may be acceptable. For preventing two customers from booking the same slot, minutes of lag are unacceptable. Choose consistency guarantees **per operation** instead of demanding costly synchronous consistency everywhere unnecessarily.

## 14. Keys, Identity, and Cross-Model Relationships

Coordinating documents, graphs, search, and vectors requires a **stable identifier**.

Example:

~~~text
serviceId = svc-101  (stable technical business ID)
document._id = svc-101
graphVertex.serviceId = svc-101
searchDocument.serviceId = svc-101
vectorRecord.serviceId = svc-101
event.serviceId = svc-101
~~~

Even if internal subsystems use distinct native IDs, maintain a clear, trusted mapping back to `serviceId`.

Linking by service title or provider name lets a simple rename break graph edges, embedding mappings, or search sync. Linking by ID without carrying `tenantId` where needed risks cross-tenant data mixing.

### Uniqueness Scopes Must Be Defined

- Is `serviceId` globally unique or unique per tenant?
- Is `providerId` platform-generated or provider-supplied?
- Can `BOOKED` edges repeat for two separate bookings?
- Do events carry `eventId` to prevent duplicate ingestion?
- Are embeddings keyed by `(serviceId, modelVersion)`?
- Must historical records remain after the primary document is deleted?

A multi-purpose engine does not solve identity automatically. **Identity consistency** is the glue enabling specialized capabilities to work together.

## 15. Specialized Indexes and Write Amplification Cost

Saving a single service may require updating multiple internal structures:

~~~text
Source document
  ├── Tenant + status index
  ├── Full-text index on title + description
  ├── Geospatial index on location
  ├── Graph adjacency / edge indexes
  ├── Vector index on embedding
  └── Dashboard aggregates / projections
~~~

Each index accelerates certain queries while carrying costs:

- **Storage footprint** for indexes and metadata.
- **Write and update cost** whenever documents change.
- **Index build/rebuild duration**, especially on large datasets.
- **Memory demand** to keep hot indexes or working sets resident.
- **Sync lag** for asynchronously updated indexes/projections.
- **Format and version constraints** across analyzers, coordinates, and embedding models.

For instance, editing a service description may require recomputing embeddings; updating text and vectors in two separate steps creates a window where vectors no longer match current descriptions.

### Choose Indexes Based on Real Queries

Never add full-text, geo, and vector indexes to every collection out of habit. Measure:

- Which queries actually run frequently?
- Target p95/p99 latency?
- Which filters are highly selective?
- Record counts and hot-key skew?
- Update frequency?
- Hours and cost to rebuild indexes after corruption or schema changes?
- Can rarely used indexes be dropped to cut write amplification?

Multiple specialized capabilities in one engine only pay off when **indexing matches actual workloads**, not when every feature is turned on indiscriminately.

## 16. Data Partitioning and Its Impact on Specialized Queries

In distributed setups, data spans partitions/shards. A lookup by `serviceId` hits one partition; multi-hop graph traversals or tenant-wide vector top-k queries often touch many partitions.

| Capability | Distributed risk | What to design |
|---|---|---|
| Document lookup | Missing shard key causes scatter-gather fan-out | Partition key aligned with access patterns |
| Graph traversal | Edges cross shards between vertices | Partition locality, depth bounds, supernodes |
| Full-text search | Merging rankings across shards | Top-k merge, global/shard scoring stats, filters |
| Geospatial | Query regions span multiple partitions | Spatial partitioning strategy, hotspot handling |
| Time-series | New writes concentrate on current time slice | Composite time + entity/bucket keys |
| Vector search | Multi-shard ANN top-k, selective filters | Vector distribution, candidate merging, recall |

### Graph Hotspot Example

A popular provider has millions of followers. If `FOLLOWS` edges cluster on one vertex, traversing from that vertex fans out massively. Enforce depth caps, edge limits, access rules, and pagination—or precompute certain summaries instead of walking the full graph on every request.

### Time-Series Hotspot Example

If every device writes into a partition keyed solely by `todayDate`, all of today's traffic slams one partition. Combining `tenantId`, `deviceId`, or buckets spreads write load at the expense of broader range-query fan-out. No single partition key is optimal for every access pattern.

### Selective Filters on Vector Search

An ANN index finds global top-k, yet a small tenant may retain only a handful of items after filtering. Verify how the engine handles **pre-filtering**, **post-filtering**, per-tenant partitioning, or candidate expansion, and measure the impact of each on recall and latency.

## 17. When Combining Capabilities, Filter Order Matters

Suppose a table holds 1 million services, of which tenant-a can view only 2,000. Taking global vector top-10 and filtering by tenant afterward may yield 10 hits all belonging to other tenants.

Depending on the engine, you may need one of these strategies:

1. **Pre-filtering:** search vectors strictly within the tenant/status-eligible set.
2. **Scoped indexes/partitions:** organize data to search inside the right tenant or permission namespace.
3. **Candidate expansion:** overfetch candidates before filtering, accepting higher cost and residual risk under extreme skew.
4. **Two-stage retrieval:** apply mandatory filters first, then rerank candidates via vectors.
5. **Hybrid retrieval:** combine lexical and vector search with controlled rank fusion.

An authorization-compliant query returning **fewer valid results than actually exist** is still a search quality bug. Conversely, a query returning “enough results” while leaking unauthorized records is a far severer security failure. Validate **authorization, recall, relevance, and latency** together.

## 18. Per-Capability Performance Observability

A dashboard showing only CPU, RAM, and requests/sec struggles to explain why text search slowed down or graph traversal spiked.

| Capability | Suggested metrics | Questions to ask |
|---|---|---|
| Document | per-query latency, docs examined, index usage | Are queries scanning too many documents? |
| Graph | visited vertices/edges, depth, fan-out, traversal time | Are paths branching too rapidly? |
| Full-text | index size, refresh lag, ranking latency, token/analyzer stats | Is the index fresh and selective? |
| Geospatial | candidate count, distance compute cost, index usage | Are geographic queries overly broad? |
| Time-series | ingest rate, event lag, rollup delay, retention backlog | Are backfills, gaps, or write spikes occurring? |
| Vector | recall@k, p95/p99, vector index memory, filter selectivity | Are speed and recall balanced? |
| Integration | replication/CDC lag, projection rebuilds, dead-letter counts | Are derived views drifting from source? |

**Not every product exposes all of these metrics.** Combine profilers, query plans, sampled logging, application metrics, and controlled benchmarks to understand true behavior.

## 19. Controlled Rollout Workflow for Specialized Capabilities

Suppose v1 stored only service documents. Product now requests **keyword plus radius search for services**.

### Phase 1 — Clarify the Business Contract

- Does “nearby” mean straight-line radius or driving travel time?
- How do users search in Vietnamese with and without diacritics?
- Can newly posted services appear a few seconds late?
- When a provider is suspended, must hits vanish immediately or just be blocked at booking?
- Which fields govern tenant scope and access permissions?
- What ranking order defines top 20: relevance, distance, rating, or price?

### Phase 2 — Choose Data Source and Representation

A service document stores `title`, `description`, `location`, `status`, and `tenantId`. Create built-in full-text and geo indexes if the engine supports them well; otherwise build a projection to a dedicated search engine.

### Phase 3 — Choose Specialized Structures

- Appropriate Vietnamese analyzer and synonym definitions if needed.
- Geospatial index with consistent coordinates and units.
- Composite indexes for tenant/status filtering as required.
- Update, refresh/rebuild, and deletion handling policies.

### Phase 4 — Build Combined Queries

Retrieve by text, filter by geo and tenant/status, then rank and return needed fields. Avoid post-filtering tenant only after global top-k. At actual booking time, re-verify availability on the operational write path.

### Phase 5 — Test Edge Cases

- Services sitting right on the radius boundary.
- Swapped latitude/longitude inputs.
- Service names with and without diacritics.
- Suspended services lingering briefly in a stale search index.
- Skewed tenants owning huge service counts.
- Services frequently renaming titles or changing addresses.
- Single-word common queries matching massive candidate sets.

### Phase 6 — Monitor Operations

Track latency, index refresh lag, unauthorized-access rejections, zero-result rates, reindex duration, and per-query cost. To prepare for growth, test hotspots and resilience when a node or index becomes temporarily unavailable.

## 20. When to Choose a Multi-Model Engine vs. Dedicated Systems

There is no universal answer. The decision depends on **data-sharing overlap**, **capability depth**, **operational capacity**, and **consistency requirements**.

| Criterion | Single multi-model platform | Integrated specialized systems |
|---|---|---|
| Initial operations | Leaner if one product covers multiple needs | Multiple clusters, credentials, backups, and deploys |
| Data sharing | Fewer pipelines and copies | Must sync from primary source to projections |
| Combined queries | Convenient when the engine composes them natively | Often requires multi-step orchestration in app code |
| Capability depth | Depends on maturity of each engine feature | Best-of-breed engine per workload |
| Performance/scale | Shared resources; harder to isolate heavy workloads | Scales search, graph, vector, analytics independently |
| Transactions/consistency | Simpler within engine transaction scope | Must manage cross-system consistency explicitly |
| Lock-in | Tied to one vendor's APIs and specialized indexes | Tied to multiple APIs, connectors, and ops tooling |
| Long-term cost | One system may stay simpler yet grow pricey at large configs | Multiple systems carry sync and operational overhead |
| Recovery | More centralized if backups cover all structures | Must coordinate restore and projection rebuild order |

A multi-model engine shines when multiple query types hit **the same core dataset**, per-capability complexity is moderate, and one platform meets overall SLOs. Dedicated systems make sense when a workload pushes deep limits—massive graph traversals, advanced text relevance, strict-recall vector retrieval, or huge time-series ingest.

## 21. Evaluating a Product's “Multi-Model” Claims with Concrete Questions

When assessing a product, gather verifiable answers for each point:

1. **Which models are supported?** Are document, graph, search, geo, time-series, and vector native, plugins, or separate sidecar services?
2. **Do data models coexist and share queries?** Can one document feed multiple indexes/queries, or must it be imported into separate containers?
3. **Query language:** can document filters, graph traversals, and search compose inside one query?
4. **Transactions:** where does atomicity hold across documents, collections, graph edges, and indexes?
5. **Freshness:** how soon after commit do writes become searchable in full-text/vector indexes?
6. **Indexes:** what limits exist on analyzers, distance metrics, ANN algorithms, geo CRS, uniqueness, rebuilds, and versioning?
7. **Distribution:** how do shard keys affect graph hops, geo queries, vector top-k, and time series?
8. **Real SLA/SLO:** p95/p99 latency, throughput, failover, and degradation under mixed concurrent load?
9. **Backup and restore:** do snapshots preserve edges/indexes/projections consistently or require rebuilds?
10. **Security:** are tenant isolation, document/row-level security, and index-level filtering supported?
11. **Observability:** can you inspect query plans, traversal fan-out, search/index lag, and vector recall?
12. **Version and licensing limits:** which features exist only in managed tiers, specific versions, or paid editions?

This checklist matters far more than a “multi-model” marketing badge. Two products both advertising “vector search” can differ drastically in index types, filter support, update semantics, and retrieval quality.

## 22. Misconceptions to Avoid

**“A database storing JSON is also a graph database.”** Storing a `relatedIds` array does not provide graph traversal, shortest-path algorithms, or dedicated edge indexes.

**“Having a full-text index guarantees understanding user intent.”** Lexical search and semantic similarity are distinct techniques; they complement each other rather than replacing one another.

**“Vector search guarantees 100% exact nearest neighbors.”** Many indexes use ANN and require measuring recall and latency. Metric proximity also does not guarantee business relevance.

**“Having latitude/longitude coordinates automatically gives travel time.”** Geometric geospatial distance is not road-network routing.

**“A multi-model system updates every index in one transaction.”** Verify atomicity and refresh visibility per structure. Several index/projection types update asynchronously.

**“Global top-10 vector search followed by tenant filtering is enough.”** It can drop valid hits or create access risks. Understand where filters execute.

**“If search returns an ACTIVE service, booking can proceed immediately.”** Search indexes can lag; the write path must verify authoritative status and invariants.

**“One engine means no data synchronization design needed.”** Caches, projections, materialized views, graph edges, and embeddings can still follow distinct lifecycles.

**“Adding any index only improves the system.”** Indexes add storage, write amplification, memory, and rebuild overhead. Unused indexes still waste resources.

**“Same vendor means same model and API.”** Separate APIs may target different storage backends or accounts. Verify actual data sharing.

**“Every multi-model product fits every workload.”** Massive graph traversals, heavy analytics, or huge time-series streams may require specialized tuning and independent scaling.

## 23. Thought Exercises

### Exercise A — Finding the Nearest Provider

A platform wants to find providers within 3 km and sort by predicted travel time.

**Question:** Does a geospatial index satisfy the entire requirement?

**Reasoning:** A geospatial index locates candidates by geometric distance. Travel time requires road data, speed profiles, or a routing service. Use geo for initial filtering, then routing to rank candidates.

### Exercise B — Booking After a Status Change

A customer sees an ACTIVE service in search. Moments later the provider switches to INACTIVE, before the search index refreshes. The customer submits a booking.

**Question:** Which layer must block the booking?

**Reasoning:** The booking write service must check current status and booking rules at the authoritative source, using a transaction or conditional write as needed. Search is a discovery channel and can lag.

### Exercise C — Two-Tenant Search

A vector index holds 100,000 services, only 100 of which belong to tenant-a. Queries take global top-20 then filter by tenant, often leaving 0–1 hits.

**Question:** Does tenant-a truly have at most one matching service?

**Reasoning:** Not necessarily. Post-filtering global top-k discards most eligible candidates. Enforce tenant filtering during vector retrieval, isolate indexes, or use two-stage retrieval; measure recall strictly over authorized items.

### Exercise D — Hourly Booking Analytics

20,000 bookings are recorded in one day. Some devices report completion events two hours late.

**Question:** Should an hourly completed-bookings chart use `eventTime` or `ingestedAt`?

**Reasoning:** Depends on the question. To measure when services actually completed, use event time with a late-update bucket policy. To measure ingestion system load, use ingestion time. Both charts answer different questions.

### Exercise E — Customer Relationships

An application queries “services used by customers with similar tastes within three hops,” yet one provider is followed by millions of customers.

**Question:** What risks does graph traversal face?

**Reasoning:** High branching factor, supernodes, and cross-shard fan-out. Cap depth and candidates, filter early, evaluate edge indexes, and consider precomputing recommendations.

### Exercise F — Upgrading Embedding Models

An application upgrades from embedding model v1 to v2. Both produce 768-dimensional vectors.

**Question:** Can you overwrite half the vectors in the old index with v2 outputs?

**Reasoning:** Matching dimensions never implies a shared semantic space. Plan versioned index migration, backfill, quality evaluation, synchronized query-model cutover, and only then retire v1.

## 24. Design Framework for Introducing a Specialized Capability into a Multi-Model System

A technical requirement should become a design only after defining **business rules, data, query paths, and operational constraints**.

~~~text
Business need
    ↓
Primary data unit, identity, and access control
    ↓
Query patterns to optimize
    ├── Document / key lookup
    ├── Graph traversal
    ├── Full-text / vector retrieval
    ├── Geo filtering
    └── Time-windowed aggregation
    ↓
Specialized indexes or structures
    ↓
Freshness, transactions, and synchronization mechanism
    ↓
Combined query + authorization + ranking
    ↓
SLOs, benchmarks, monitoring, and recovery plan
~~~

For each capability, document:

| Design item | Example |
|---|---|
| **Source of truth** | `services` document holding ACTIVE/INACTIVE status |
| **Stable identity** | `serviceId`, `tenantId` scope |
| **Specialized data** | Full-text index on title/description; vectors from embedding model v1 |
| **Query pattern** | Search services by keyword, radius, and status |
| **Consistency** | Search may lag; booking re-verifies primary source |
| **Partitioning and indexes** | Tenant filters, 2dsphere, lexical/vector indexes as supported by the engine |
| **SLOs** | Target search latency and business-acceptable data freshness |
| **Recovery** | Rebuild indexes and reconcile against source documents |
| **Observability** | Search latency, index lag, graph fan-out, ANN recall where applicable |

Specialized capabilities inside a multi-model system shine when they **solve a query pattern that the base data model handles poorly**, while integrating cleanly with your source of truth, access controls, and business rules. The real payoff lies not in stacking feature labels inside one product, but in applying the right algorithm and index to each question **while preserving unified system-level identity, correctness, observability, and operations**.
