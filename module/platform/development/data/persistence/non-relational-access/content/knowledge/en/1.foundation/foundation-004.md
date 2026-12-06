# Search, Time-Series, and Vector Stores in the Data Access Landscape

## Learning Objectives

After this lesson, you can:

- Distinguish full-text search, time-series analysis, and vector similarity queries from standard CRUD operations.
- Explain why each store type has different index structures, write paths, and read paths; recognize when the primary database is enough and when a specialized store is needed.
- Outline integration flows from a Java application to a search store, time-series store, or vector store, including data synchronization, access control, and error handling.
- Evaluate trade-offs in latency, data freshness, result accuracy, scalability, and operational cost.

## 1. Why Look Beyond Document, Key-Value, Wide-Column, and Graph?

In Java systems, **MongoDB** is often considered for documents; **Redis** for key-value or fast-access data structures; **Cassandra** for distributed write streams and pre-designed key queries; and **Neo4j** for relationships and graph traversals. These are very useful models, yet not every question is solved well solely by querying by key, attribute, or edge.

Consider three requirements:

1. A user types “wireless noise cancelling headphones” and wants to find relevant products even if the product name does not match the search phrase verbatim.
2. An operator wants to view the hourly average temperature of a sensor over 30 days.
3. A knowledge assistant needs to find documentation snippets with **similar meaning** to the question “How do we recover connections when Redis is interrupted?”, even when those snippets use different words.

The first requirement leans toward **text search**; the second toward **time series**; the third toward **semantic similarity via vectors**. All three can coexist in the same system, even alongside the same transactional database.

| Perspective | Search Store | Time-Series Store | Vector Store |
| --- | --- | --- | --- |
| Typical question | “Which documents match keywords and filters?” | “How did values change over a time range?” | “Which items have the most similar content?” |
| Access unit | Indexed document | Measurement point or timestamped event | Vector representing an item or text chunk |
| Prominent structure | Inverted index, analyzers, filter indexes | Time index, partitioning, compression, window aggregations | Approximate nearest neighbor (ANN) index, e.g., HNSW |
| Dominant queries | Match, phrase, filter, relevance ranking | Time-range, aggregation, downsampling | Nearest neighbors, top-k, metadata filter |
| Technology examples | Elasticsearch, OpenSearch; search capabilities in MongoDB/Redis | InfluxDB, TimescaleDB, MongoDB time-series collections | Qdrant, Milvus, vector search capabilities in Redis/MongoDB/Neo4j |
| Metrics to measure | Relevance, index freshness, query p95 | Write throughput, retention cost, range-scan duration | Recall@k, p95, embedding and memory costs |

**Classification note:** “Search”, “time series”, and “vector” describe **workload types and query capabilities**, not necessarily three isolated database families. One product can support multiple capabilities at once. For example, TimescaleDB is built on PostgreSQL (relational), while MongoDB and Redis can add search capabilities alongside their document or key-value roles. Therefore, choose based on queries and operational constraints rather than solely on the “NoSQL” label.

## 2. Search Stores: Optimizing Document Discovery and Ranking

### 2.1. How Does an Inverted Index Differ from a Key Index?

Regular B-tree indexes fit conditions like `product_id = ...`, comparisons, or sorting on a field very well. When users search multiple words inside free-form descriptions, search stores typically use an **inverted index**: for each processed term, the index records the list of documents containing that term.

Illustrative example after tokenization (for demonstration only):

```text
Document P1: "tai nghe bluetooth chống ồn"
Document P2: "tai nghe có dây"

"tai"       -> [P1, P2]
"nghe"      -> [P1, P2]
"bluetooth" -> [P1]
"chống"     -> [P1]
"ồn"        -> [P1]
```

In practice, the **analysis** step may normalize case, split tokens, handle diacritics, synonyms, or language rules. These configurations directly affect Vietnamese search accuracy; do not assume every engine tokenizes Vietnamese accurately under default settings.

Search engines also commonly use a relevance scoring method such as **BM25**, combining signals like term frequency in a document and term rarity across the corpus. Results need to both *match* and be *ranked*. This differs from a `WHERE` query meant only to identify records satisfying a predicate.

### 2.2. Distinguishing `text` Fields from Exact-Filter Fields

Suppose each product has source data:

```json
{
  "id": "p-101",
  "tenantId": "shop-a",
  "name": "Tai nghe Bluetooth chống ồn",
  "category": "audio",
  "price": 1290000,
  "inStock": true
}
```

When indexing, `name` is usually a `text` field for word-based search; `tenantId` and `category` should be `keyword` fields for exact filtering; `price` is numeric for range filtering; `inStock` is boolean. Example search request in Elasticsearch/OpenSearch DSL syntax (assuming an appropriate mapping exists):

```http
POST /products/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe chống ồn" } }
      ],
      "filter": [
        { "term": { "tenantId": "shop-a" } },
        { "term": { "inStock": true } },
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  },
  "size": 10
}
```

Here, `must` performs text matching with relevance scoring, whereas `filter` handles exact predicates, especially **tenant isolation boundaries**. To match an exact phrase in order, consider `match_phrase`; to support prefixes, autocomplete, fuzzy matching, or synonyms, design appropriate analyzers, tokenizers, and query types. Do not apply leading wildcards across all records and assume it is a good search design.

### 2.3. Where Search Sits in the Write/Read Architecture

In an e-commerce application, MongoDB or a transactional database may still hold the authoritative product record; the search index acts as a **dedicated read model**. Typical flow:

1. The Java API writes product changes to the source data store.
2. The system emits change events via **transactional outbox** or **change data capture (CDC)** suitable for the source store.
3. An indexer worker transforms the data into a search-ready shape, then `upsert`s into the search index by a stable ID.
4. The search API reads from the index and may fetch the latest details from the source store when high accuracy is required.

```mermaid
flowchart LR
    API[Java API] -->|Write data| DB[(Source data store)]
    DB -->|Outbox / CDC| Worker[Indexer worker]
    Worker -->|Upsert / delete| Index[(Search index)]
    Client[Searcher] -->|Keywords + filters| SearchAPI[Search API]
    SearchAPI --> Index
```

**Consistency consequence:** a successful write at the source store does not guarantee results appear immediately in the search index. Index refresh intervals, queue latency, and indexer errors create **indexing lag**. Consequently, full-text lookup typically accepts *eventual consistency*; checkout screens or inventory checks must consult the authoritative data source.

Operational decisions must be stated explicitly: document keys and versions to handle duplicate or out-of-order events, removing items from the index when source data is deleted, dead-letter queues, full index rebuild mechanisms, and alias switching to new index versions when changing mappings.

## 3. Time-Series Stores: Optimizing Measurement Streams and Time-Based Calculations

### 3.1. Time-Series Data Model

A measurement record typically has four groups of information:

- **Timestamp:** when the measurement actually occurred (`event time`); should be stored with an unambiguous time reference, commonly UTC.
- **Tags/metadata:** source or grouping attributes, e.g., `tenantId`, `deviceId`, `site`; used for filtering and grouping.
- **Fields:** measured values such as temperature, pressure, request count, latency.
- **Event/source ID:** helps detect duplicate records if ingestion may resend data.

Example measurement point:

```json
{
  "timestamp": "2026-11-29T08:00:00Z",
  "meta": {
    "tenantId": "factory-a",
    "deviceId": "pump-07",
    "site": "line-2"
  },
  "temperatureC": 42.6,
  "vibrationMmS": 2.1,
  "eventId": "reading-1001"
}
```

Unlike a customer record updated repeatedly, measurement streams tend to **append continuously**, be read over **time windows**, and compute averages, min/max, counts, or percentiles. Some systems also need to answer “what is the latest value of sensor X?”. Storage architectures often have multiple resolutions: raw data for a short period, and minute/hour rollups for longer retention.

### 3.2. Core Operations

| Operation | Example | Design Points |
| --- | --- | --- |
| Continuous ingestion | 20,000 data points/sec | Batching, write size, backpressure, replay capability |
| Range filtering | All measurements of `pump-07` in 24 hours | Partition organization by time and source key |
| Aggregation | Hourly average temperature | Time-bucketing, pre-aggregation, handling missing points |
| Latest point lookup | Most recently written device state | Dedicated optimized index/read path; optional caching |
| Retention and deletion | Raw 30 days, aggregated 1 year | Retention, TTL, downsampling, storage requirements |

With millions of `deviceId` values or a tag that is nearly unique per data point (such as `requestId`), high **cardinality** can bloat indexes and sharply raise memory costs. Evaluate which tags truly serve queries and which belong only in payload fields or related logs.

### 3.3. Example with MongoDB Time-Series Collections

MongoDB supports time-series collections, illustrating that a document system can also store specialized time-series data. Example in `mongosh`:

```javascript
db.createCollection("device_measurements", {
  timeseries: {
    timeField: "timestamp",
    metaField: "meta",
    granularity: "seconds"
  },
  expireAfterSeconds: 30 * 24 * 60 * 60
});

db.device_measurements.insertOne({
  timestamp: ISODate("2026-11-29T08:00:00Z"),
  meta: {
    tenantId: "factory-a",
    deviceId: "pump-07",
    site: "line-2"
  },
  temperatureC: 42.6,
  vibrationMmS: 2.1,
  eventId: "reading-1001"
});

db.device_measurements.aggregate([
  {
    $match: {
      "meta.tenantId": "factory-a",
      "meta.deviceId": "pump-07",
      timestamp: {
        $gte: ISODate("2026-11-29T00:00:00Z"),
        $lt: ISODate("2026-11-30T00:00:00Z")
      }
    }
  },
  {
    $group: {
      _id: { $dateTrunc: { date: "$timestamp", unit: "hour" } },
      avgTemperatureC: { $avg: "$temperatureC" },
      samples: { $sum: 1 }
    }
  },
  { $sort: { _id: 1 } }
]);
```

The result is hourly buckets with average temperature and sample count per bucket. `expireAfterSeconds` sets the retention policy, though TTL deletion runs asynchronously: do not treat it as a promise of exact deletion at the exact second of expiration. Collection creation options, indexing capabilities, and update limits depend on the MongoDB version; check the documentation for your deployed version before going to production.

### 3.4. Common Pitfalls in Time-Series Data

- **Event time differs from ingestion time:** offline devices can send old readings hours later. Specify how windows are computed, how late-arriving data is accepted, and how aggregates are recomputed.
- **Missing data points do not mean zero:** the arithmetic mean of observed points can differ from the time-weighted average if sampling intervals are irregular.
- **Retries create duplicates:** *at-least-once* ingestion pipelines need an appropriate deduplication strategy. Do not assume every time-series collection supports unique constraints on `eventId`.
- **Tag cardinality and retention are architectural decisions:** poor choices can make storage cost far exceed that of primary business data.

InfluxDB is a dedicated time-series option; TimescaleDB fits well when you want to leverage SQL/PostgreSQL; Cassandra can store time series efficiently when partition keys, clustering keys, and partition-size bounds are designed around queries. These technologies differ in access models, transactions, and administration; sharing the ability to store timestamps does not mean they operate the same way.

## 4. Vector Stores: Searching by Meaning and Similarity

### 4.1. From Text to Embeddings

An embedding model transforms text, images, or other objects into a fixed-dimension numeric vector. Two semantically related pieces of content can produce vectors close to each other under a chosen metric:

```text
"Cách xử lý timeout khi gọi Redis"
                |
                v
      Embedding model version M
                |
                v
       [0.12, -0.08, 0.31, ...]
                |
                v
        Vector index / top-k
```

Closeness can be computed via **cosine similarity**, **dot product**, or **Euclidean distance**. Scores from different systems, metrics, or models cannot be compared directly without knowing how to normalize them. To answer quickly across millions of vectors, specialized stores commonly use **approximate** nearest neighbor (ANN) techniques such as HNSW; the trade-off is speed and resource cost to achieve the desired **recall**.

### 4.2. Ingestion and Query Pipeline

Suppose the system has internal runbooks and wants to find chunks relevant to a user's question:

1. Extract content, clean it, and split documents into searchable *chunks*.
2. Generate embeddings for each chunk using **the exact same selected model and configuration**; store `documentId`, `chunkId`, `tenantId`, model version, and authorization metadata.
3. Upsert embeddings along with metadata into the vector index; ensure that when a document changes or is deleted, corresponding chunks are updated or deleted.
4. At query time, embed the user's question with a compatible model, filter to permitted data, and retrieve the `top-k` nearest chunks.
5. If used to generate answers, typically **rerank**, verify access permissions, and supply citations to the generative model. A vector store only performs candidate retrieval; it does not verify facts for the application.

The **Qdrant** HTTP API example below uses **4-dimensional** vectors **only to illustrate format**. Real embeddings typically have much higher dimensionality; collection dimensions must match the model in use exactly.

```http
PUT /collections/knowledge_chunks
Content-Type: application/json

{
  "vectors": { "size": 4, "distance": "Cosine" }
}
```

```http
PUT /collections/knowledge_chunks/points?wait=true
Content-Type: application/json

{
  "points": [
    {
      "id": 1001,
      "vector": [0.12, -0.08, 0.31, 0.15],
      "payload": {
        "tenantId": "team-a",
        "documentId": "runbook-redis",
        "chunkId": "runbook-redis#3",
        "text": "Khi Redis mất kết nối, thử lại có giới hạn..."
      }
    }
  ]
}
```

```http
POST /collections/knowledge_chunks/points/query
Content-Type: application/json

{
  "query": [0.10, -0.07, 0.28, 0.14],
  "filter": {
    "must": [
      { "key": "tenantId", "match": { "value": "team-a" } }
    ]
  },
  "limit": 5,
  "with_payload": true
}
```

In the example, `tenantId` must come from the server-side authentication context; never trust a tenant value sent by the client. For documents with finer-grained access controls than tenant, filters must reflect those permissions too; permissions should be re-checked before returning content. Creating payload indexes for filtered fields typically needs evaluation based on data volume and query patterns.

### 4.3. Vector Search Does Not Completely Replace Keyword Search

Users searching for **error code `ERR-7421`**, **product SKUs**, or exact API names usually need lexical search or exact matching. Conversely, a query like “Why does the system keep dropping connections when cache is overloaded?” can be found well via semantic search even if the document does not contain the exact words in the question.

Therefore, a useful design is **hybrid search**: retrieving candidates via keyword/BM25 and via vector similarity, then merging rankings (e.g., *reciprocal rank fusion*) or reranking. Quality must be evaluated on a labeled evaluation set of queries rather than eyeballing a few examples that look plausible.

Risks to account for include: embeddings changing when upgrading models; mismatched dimensions or distance metrics; chunks cut too short or too long; stale metadata; sensitive data leaking into payloads; vector indexes missing authorization filters; and results that are mathematically close yet wrong for business intent.

## 5. Java Integration: Each Access Type Has Its Own Contract

Java applications typically connect using official clients/drivers, Spring Data where suitable, or the engine's HTTP/gRPC protocol. Examples:

| Need | Typical Java Integration Choices | Notes |
| --- | --- | --- |
| Search | Elasticsearch Java API Client, OpenSearch Java client, Spring Data Elasticsearch | Align client version with server, define clear analyzers/mappings |
| Time series | MongoDB Java Sync/Reactive Driver, InfluxDB client, JDBC with TimescaleDB | Manage batching, UTC timestamps, retention, and window queries |
| Vector | Qdrant Java client, chosen vector store SDK, Spring AI/LangChain4j when an AI integration layer is needed | Separate embedding generation from storage/querying, track model versions |

Do not design a single generic repository with `findAll()` and expect it to optimize all three workloads. For instance, application-layer interfaces can express **query intent** clearly (Java 17; illustrates contracts, not full connection code):

```java
import java.time.Instant;
import java.util.List;

record SearchHit(String productId, String title, double score) {}
record HourlyTemperature(Instant hourUtc, double averageC, long samples) {}
record SimilarChunk(String chunkId, String documentId, double score) {}

interface CatalogSearchPort {
    List<SearchHit> search(String tenantId, String keywords,
                           long maxPrice, int limit);
}

interface MeasurementQueryPort {
    List<HourlyTemperature> averageByHour(
            String tenantId, String deviceId,
            Instant fromInclusive, Instant toExclusive);
}

interface KnowledgeVectorPort {
    List<SimilarChunk> nearest(
            String tenantId, float[] queryEmbedding, int limit);
}
```

Each port's implementation layer knows how to invoke the client, authenticate, apply timeouts, map results, and retry. `tenantId` in these signatures is a simplified representation; in a real system, it must be extracted and verified from the security context, then applied as a filter where data is read. Furthermore, bound `limit`, time ranges, query string length, and embedding dimensions to protect resources.

A query interface still needs an **error contract**: timeouts are errors that can be retried under control; mapping errors or incompatible embedding dimensions are configuration bugs to fix; empty results may be valid queries, or may result from sync pipeline lag. Never turn every exception into “no data found”.

## 6. Coordinating Multiple Data Stores in One System

Consider an equipment maintenance platform:

- **MongoDB** stores equipment profiles, maintenance tickets, and authoritative business data.
- **Search index** supports searching tickets by code, failure description, and status filters.
- **Time-series store** retains temperature, vibration, and operational telemetry over time.
- **Vector store** helps retrieve runbook passages or incident histories semantically similar to a new question.
- **Redis** may cache query results or latest state if measurable benefit is demonstrated, with clear expiration and invalidation policies.

```mermaid
flowchart TB
    App[Java application] -->|Business CRUD| Source[(MongoDB: source data)]
    Source -->|Outbox / CDC| Projection[Projection workers]
    Projection -->|Text indexing| Search[(Search index)]
    Projection -->|Chunking + embedding| Vector[(Vector index)]
    Devices[Devices] --> Intake[Ingestion / validation]
    Intake --> Time[(Time-series store)]
    App -->|Keyword search| Search
    App -->|Similarity search| Vector
    App -->|Time range + aggregation| Time
```

The diagram depicts **read/write paths with distinct purposes**. Every store does not have to exist on day one: if a MongoDB collection with suitable indexes handles actual data volume and queries, a separate engine is not yet necessary. Conversely, when search ranking requirements, telemetry ingestion volume, or vector query latency exceed existing capabilities, adding a specialized store is justified.

A single record may appear across multiple stores in different shapes. You must define which store is the **source of truth** for each field: device profiles in MongoDB, raw telemetry in the time-series store, while search/vector indexes are typically **rebuildable projections** from the source. When conflicts occur, resolution rules rely on the authoritative source and event versions, not on whichever store answers fastest.

## 7. Evaluating Designs Before Choosing Technologies

| Evaluation Question | Search | Time Series | Vector |
| --- | --- | --- | --- |
| Most critical queries | Keywords, phrase, autocomplete, filters | Time-range, rollup, latest | Similarity top-k, metadata filter, hybrid |
| Write and update rate | Reindex rate, change/delete events | Points/sec, batching, late arrivals | Embedding rate, upserts, and rebuilds |
| Quality | Precision/recall on real queries, result ordering | Aggregation skew, handling missing/late data | Recall@k, relevance evaluation, rerank ability |
| Latency | Query p95 and indexing lag | p95 by window length and series count | p95 by k, dimensions, filters, and ANN |
| Storage | Indexed field count, replicas, retention | Cardinality, compression, retention, downsampling | Vector count, dimensions, replicas, index memory |
| Correctness | Sync deletes/permission changes, schema mapping | UTC, deduplication, exact time bounds | Model/version, permission filters, deleting stale embeddings |

When testing, use a **production-like dataset and query suite**, including hard cases: Vietnamese terms with and without diacritics, devices sending late or missing data, vector queries with tenant filters, and deleted records. Measure result quality alongside p95/p99, write throughput, index size, update lag, and recovery capability when workers fail.

For consistency and failures:

1. **Design idempotent writes:** upsert by stable ID; use versions or event ordering so older events do not overwrite newer data.
2. **Bound retries and load:** timeouts, exponential backoff with jitter, circuit breakers where needed; bound queues to avoid amplifying failures when a store is overloaded.
3. **Monitor freshness:** measure time from source change to visibility in the index, alerting when backlog grows.
4. **Recovery:** define how to rebuild indexes, backfill time ranges, and bulk-update embeddings when changing models.
5. **Security:** encryption in transit, least-privilege access accounts, tenant/ACL filters, and controlling sensitive data in logs, embedding payloads, and replicas.

## 8. Applied Exercise

A Java customer support system has three requirements:

**A.** Find all tickets with content close to “cannot log in” and filter by status `OPEN`.

**B.** Plot the error request rate per minute over 7 days, keeping raw points for 14 days and aggregated data for 6 months.

**C.** When a user asks “How to fix login failure after changing password?”, retrieve relevant guide passages even without matching exact keywords.

Answer for each requirement: appropriate access type, where authoritative data resides, fields to index/filter, and one evaluation metric. Then explain how the system ensures a deleted or revoked-access ticket no longer appears in search or vector results.

**Suggested solution approach:**

- **A:** text search combined with `status`/`tenantId` filters; business tickets reside in the primary data store; measure relevance and index sync lag.
- **B:** a time-series store or suitable time-series capability; timestamp, service, endpoint, and error/total request counts; design per-minute rollups and two retention policies; measure storage cost and rate accuracy (compute `sum(errors) / sum(requests)`, avoiding simple averaging of rates with different denominators).
- **C:** embeddings + vector top-k and metadata filters; original documents in the content store; evaluate recall@k and relevance on labeled queries, considering hybrid search.
- **Revocation/deletion:** emit delete/permission-change events, update both search and vector indexes, monitor sync lag; enforce live permission checks at the serving layer when security requirements cannot tolerate sync lag.

## Conclusion

Search stores solve **text matching and ranking**; time-series stores solve **timestamped ingestion and aggregation**; vector stores solve **similarity retrieval**. All three complement document, key-value, wide-column, and graph models in Java's data access ecosystem. Choosing the right tool starts from business questions, data shape, required consistency, and measurements under real load; only then decide between built-in capabilities of your primary database or a specialized store.
