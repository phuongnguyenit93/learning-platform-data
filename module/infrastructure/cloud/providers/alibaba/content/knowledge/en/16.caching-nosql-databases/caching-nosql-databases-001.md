# Choosing Cache, Document Store, Wide-Column, and Search Engine on Alibaba Cloud

An e-commerce platform typically has four distinct data access patterns: reading product prices by ID thousands of times per second, storing product attributes with a flexible structure, ingesting billions of device events, and searching products by keywords with ranking. Using a single database for every requirement can increase latency, cost, indexing complexity, and operational risk.

On Alibaba Cloud, representative choices include **Tair (Redis OSS-compatible)** for cache/key-value, **ApsaraDB for MongoDB** for BSON documents, **Tablestore Wide Column** or **LindormTable** for key-oriented wide data, along with **Alibaba Cloud Elasticsearch** and **Alibaba Cloud OpenSearch** for search/indexing. These services can complement each other; not every system needs to use all six, and **RDS remains well suited as the transactional relational data source**.

This lesson belongs to the **Caching and NoSQL Databases** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The content connects Spring Boot applications on ECS/ACK/Function Compute, VPC, RAM, RDS, OSS, event integration, security, scaling, observability, and cost control.

> **Scope:** References official Alibaba Cloud documentation published through 11/2026. Region, edition, engine version, quotas, backup, and pricing must be re-verified before production. Hostnames, UIDs, accounts, capacities, and prices in the examples are hypothetical, not real provisioned configurations. Labs should only be performed on authorized environments.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **cache/key-value**, **document store**, **wide-column/wide-table**, and **search engine** by data model and access pattern.
2. Map each model to **Tair, MongoDB, Tablestore, Lindorm, Elasticsearch, OpenSearch** and identify cases where RDS is still the better choice.
3. Write a workload profile covering **read/write QPS, payload, p95/p99, consistency, TTL, data growth, availability, RPO/RTO, query shape, and cost**.
4. Design **cache-aside, TTL, invalidation, stampede/hot-key protection** and measure Tair effectiveness.
5. Design MongoDB documents/indexes, distinguishing **replica set, shard key, sharded cluster, transactions, and change streams**.
6. Choose partition/primary keys/indexes for wide-column stores, distinguishing **local/global secondary indexes** and search indexes that have latency.
7. Select a search solution based on **full-text/tokenization, fuzzy matching, relevance, facets, log analytics** and explain index lag.
8. Design **canonical store + derived read models**, change synchronization, security, failure testing, and TCO calculation.

## 2. Start from the Workload, Not from the Product Name

| Characteristic | Design Question | Example |
| --- | --- | --- |
| Access pattern | Key lookup, nested field query, range scan, or full-text? | GET product ID, search blue shirt |
| Latency | p95/p99 response and deadline? | p99 under 20 ms |
| Capacity | Total GB/TB, record size, growth rate? | 3 TB, growing 100 GB/month |
| Throughput | Reads/writes per second and bursts? | 80,000 reads/s, 5,000 writes/s |
| Consistency | Is read-after-write or multi-record transaction mandatory? | Account balance must be accurate |
| Query flexibility | Do new queries appear frequently? | Multi-attribute filters, ranking |
| Data retention | TTL, multi-version, backup, policy-based deletion? | Telemetry retained for 90 days |
| Security | Private endpoint, RAM/ACL, DB user, TLS, audit? | Orders contain PII |
| Cost | Keeping hot nodes, read/write billing, storage/index copies? | Cost per 1 million requests |

**Important:** A piece of data can appear in multiple stores, but you must define which one is the **source of truth** and which ones are caches, projections, or search indexes that can be rebuilt.

~~~mermaid
flowchart TB
  API["orders-api on ECS / ACK / FC"] --> RDS["RDS: canonical transactions"]
  API --> MONGO["MongoDB: catalog documents"]
  API --> TAIR["Tair: hot cache with TTL"]
  API --> WIDE["Tablestore / Lindorm: key-based events or feeds"]
  RDS --> CDC["Outbox / CDC / MQ"]
  MONGO --> CHANGE["Change streams / event pipeline"]
  CDC --> SEARCH["Elasticsearch / OpenSearch"]
  CHANGE --> SEARCH
  API --> SEARCH
~~~

The diagram is **a reference architecture**, not an instruction to buy all products. A small CRUD application may only need RDS; adding NoSQL stores means adding **sync lag, drift, IAM, logs, backup, on-call overhead, and cost**.

## 3. Comparison Matrix of the Four Models

| Attribute | Cache/key-value | Document store | Wide-column/wide-table | Search/index engine |
| --- | --- | --- | --- | --- |
| Product | Tair Redis OSS-compatible | ApsaraDB for MongoDB | Tablestore Wide Column, LindormTable | Alibaba Cloud Elasticsearch, Alibaba Cloud OpenSearch |
| Data model | Key → value / Redis String, Hash, List, Set, ZSet | BSON documents, embedded fields/arrays | Ordered row/partition keys, sparse attributes, time versions | Inverted index, text analyzers, columnar/vector depending on product |
| Primary read pattern | GET/SET and Redis data structures | Document ID, field filter, aggregation | GetRow/GetRange, key prefix, secondary indexes | Search words/relevance, aggregations/facets |
| Strengths | Ultra-low latency, offloads database | Flexible schema and document queries | Massive data, high-ingest/key-oriented access | Search relevance, fuzzy matching, tokenization, log exploration |
| Trade-offs to consider | Expiration/eviction, hot keys, consistency | Shard key, index cost, document size | Partition skew, index coverage, consistency | Index lag, heap/shard tuning, cost of maintaining indexes |
| Canonical data source? | Usually not when used only as a cache | Possible | Possible | Usually a **derived read model** |

**Do not equate NoSQL with "no SQL" or "no transactions."** Tablestore and Lindorm provide certain SQL/index interfaces; MongoDB has document-level atomicity and supports transactions when appropriate. However, they do not inherently provide the full JOIN/foreign key/ACID transaction capabilities of an RDBMS.

### 3.1 Short Decision Tree

~~~mermaid
flowchart TD
  START["What are the workload characteristics?"] --> TRANS{"Multi-table transactions, FKs, ACID as core requirements?"}
  TRANS -->|Yes| RDB["RDS / PolarDB first"]
  TRANS -->|No| FT{"Keywords, relevance, fuzzy matching, facets primary?"}
  FT -->|Yes| ES["Elasticsearch / OpenSearch"]
  FT -->|No| KEY{"Ultra-fast key lookup, rebuildable data?"}
  KEY -->|Yes| CACHE["Tair cache"]
  KEY -->|No| LARGE{"Very large row count, key/range/TTL and high ingest?"}
  LARGE -->|Yes| WIDE["Tablestore / LindormTable"]
  LARGE -->|No| DOC{"Flexible document schema and nested queries?"}
  DOC -->|Yes| MONGO["MongoDB"]
  DOC -->|No| TEST["PoC RDS + indexes and measure"]
~~~

This tree only selects the **first candidate**. For a product needing multiple access patterns, you can use RDS or MongoDB as the canonical store and build additional cache/search read models. The final choice requires **benchmarks, failure tests, security reviews, and a cost model**.

## 4. Tair (Redis OSS-compatible): Cache and Hot Data

**Tair (Redis OSS-compatible)** is a managed service compatible with the Redis protocol; it offers **Redis Open-Source Edition** and **Tair Enterprise Edition**. Common data structures include String, Hash, List, Set, Sorted Set, and Stream; Enterprise provides extensions depending on the series. Not every series/version supports all commands or extended data structures by default.

### 4.1 Typical Suitable Workloads

| Use Case | Key/Data Structure | Notes |
| --- | --- | --- |
| Product detail by ID | String or Hash, product:{id} | TTL + invalidate on update |
| Session | String/Hash with expiry | Protect tokens/PII and support revocation |
| Rate limiting | INCR/EXPIRE or atomic Lua script | Define window and failure mode |
| Leaderboard | Sorted Set | Hot key, memory, ZSET cardinality |
| Feature flags | String/Hash | Provide default when cache is unavailable |
| Lightweight queue/stream | Redis Stream | Durability, backlog, consumer semantics; consider MQ |

**Do not use Tair cache by default as the sole store for paid orders.** When the cache experiences eviction/expiration/failover, there must be a canonical source or specifically designed and tested durability guarantees.

### 4.2 Choosing an Edition by Storage Media and Goals

| Group | General Characteristics | Suitable For |
| --- | --- | --- |
| Redis Open-Source Edition | Standard common Redis semantics | Existing Redis apps not needing extensions |
| Tair Enterprise DRAM | Optimized latency, advanced data structures | Hot data, high throughput |
| Enterprise persistent memory | Balances memory/capacity, some command limits | Larger datasets with verified compatibility |
| Enterprise ESSD/SSD | Optimized capacity/price, not all accesses match DRAM latency | Warm/cold-like workloads |

According to the Tair selection guide updated August 2026, you must compare **latency, persistence, and total cost**, not just price/GiB. **Redis 4.0-compatible reached end of service on 25/09/2026**; do not choose it as a new version.

### 4.3 Cache-Aside and Invalidation

~~~mermaid
sequenceDiagram
  actor Client
  participant API as Spring Boot
  participant T as Tair
  participant DB as RDS
  Client->>API: GET /products/123
  API->>T: GET product:123
  alt Hit
    T-->>API: Cached data
  else Miss
    API->>DB: SELECT by ID
    DB-->>API: Canonical document
    API->>T: SET key with TTL + jitter
  end
  API-->>Client: Product data
~~~

When updating a product, a common pattern is **commit RDS first, then DEL the cache key**. However, cache deletion is **not atomic** with the DB commit; a concurrent read request can write back the older version. For strict consistency requirements, use version/updated_at or outbox invalidation and define an acceptable staleness window. Do not use cache to validate final balances/inventory if transactions require exact accuracy.

~~~redis
# Run only in an authorized lab Tair instance.
SETEX product:demo:123 120 "{\"id\":\"123\",\"price\":199000}"
GET product:demo:123
TTL product:demo:123
DEL product:demo:123
~~~

### 4.4 Classic Cache Failure Modes

| Phenomenon | Cause | Mitigation |
| --- | --- | --- |
| Cache penetration | Requests for nonexistent keys → always miss | Short negative cache TTL, input validation, Bloom filter |
| Cache stampede/breakdown | Hot key expires, many requests hit DB | Singleflight/lock, stale-while-revalidate |
| Cache avalanche | Many keys expire simultaneously, backend overloaded | TTL jitter, staggered warmup, backpressure |
| Hot key | One shard/key receives massive QPS | Local cache, hot-key analysis, distribute requests |
| Big key | A single value/hash/list is too large | Split objects, bound cardinality, avoid heavy commands |
| Eviction | Out of memory, keys evicted | Sizing, eviction policy, alerts |
| Stale value | Cache not invalidated | TTL, versioning, CDC/outbox invalidation |

### 4.5 Operations and Measurement

HA replicas, failover, sharding, and backups depend on instance architecture. Replicas help recover from failures but **do not replace backups**; sharding increases capacity, yet a single hot slot can still bottleneck. Redis Cluster multi-key/Lua operations may require keys to reside in the same hash slot.

Access only via **VPC/private endpoint**, with instance-appropriate whitelists/credentials/TLS; never store passwords in Git. Monitor **cache hit rate, p95/p99 latency, used memory, evictions, expire distribution, connected clients, slow commands, replication events**, and most importantly **RDS QPS during a cache outage**. A high hit rate is not enough if the cache serves wrong prices or p99 is poor.

## 5. ApsaraDB for MongoDB: Flexible Document Store

**ApsaraDB for MongoDB** supports the MongoDB protocol for storing **BSON** documents, including nested objects, arrays, and attributes that vary per document. It fits catalogs, user profiles, CMS content, metadata, application configs, or domains with natural document aggregates.

### 5.1 Product Model Example

~~~json
{
  "_id": "p-123",
  "category": "clothing",
  "name": "T-shirt",
  "price": 199000,
  "currency": "VND",
  "variants": [
    {"sku": "red-m", "color": "red", "size": "M"},
    {"sku": "blue-l", "color": "blue", "size": "L"}
  ],
  "attributes": {
    "fabric": "cotton",
    "fit": "regular"
  },
  "updatedAt": "2026-11-29T08:00:00Z"
}
~~~

For **electronics**, attributes might contain CPU/RAM/warranty instead of fabric/fit. MongoDB does not require every document to have the exact same set of fields, but that **does not mean skipping schema governance**. You need version fields, validation, mandatory business constraints, indexes, and version migration rules.

### 5.2 Embed or Reference?

| Scenario | Consider Embedding | Consider Referencing |
| --- | --- | --- |
| Product with a few variants always read together | Good, fetched in one read | Not mandatory |
| User with a few contact numbers | Potentially suitable | Separate if ownership/PII differs |
| Order with millions of audit events | **Do not** stuff all into the order document | Separate log collection by orderId/time |
| Seller shared across many products | Snapshot a few stable fields | sellerId reference to avoid excessive data duplication |
| Cross-aggregate transactions | Cannot solve via embedding alone across multiple sources | Appropriate transactions or RDS as canonical |

Embedding reduces read round-trips for an aggregate, but oversized documents cause **large updates, write amplification, and BSON document size limits**. Referencing separates lifecycles, but increases query count and requires the application to join/enrich.

### 5.3 Querying MongoDB with Indexes

~~~javascript
// Run only on a lab MongoDB instance. Values and collections are hypothetical.
db.products.insertOne({
  _id: "p-123",
  category: "clothing",
  name: "T-shirt",
  price: 199000,
  variants: [{sku: "red-m", color: "red", size: "M"}],
  updatedAt: new Date()
});

// Common query: category equality + price range.
db.products.createIndex({category: 1, price: 1});
db.products.find(
  {category: "clothing", price: {$gte: 100000, $lte: 300000}},
  {_id: 1, name: 1, price: 1}
).limit(20);

// Inspect query planner and scanned documents.
db.products.find({category: "clothing"}).explain("executionStats");
~~~

An index on `(category, price)` helps queries with category equality followed by a price range, but **does not automatically optimize every query**. Too many indexes increase storage and write costs. Check **IXSCAN/COLLSCAN, totalDocsExamined, p95, and disk IOPS**, not just whether the query runs.

### 5.4 MongoDB Topologies

| Type | Components | When to Choose |
| --- | --- | --- |
| Standalone | Single node | Lab, development, or non-critical data; no HA |
| Replica set | Primary, secondaries, and failover | Production before data needs sharding across shards |
| Sharded cluster | mongos routers, config servers, and shards (typically each shard is a replica set) | Storage/write/read throughput exceeds one replica set |

Alibaba Cloud MongoDB documentation updated **09/2026** clearly distinguishes these three topologies. With sharding, **mongos** routes queries; you need a shard key with sufficient cardinality and good write distribution. If you use a monotonically increasing shard key or one tenant dominates load, a shard/partition can become a hotspot; adding shard nodes alone will not fix the model.

### 5.5 Consistency, Transactions, and Durability

- Updates to a **single document** provide useful atomicity when aggregates are modeled properly.
- MongoDB supports **multi-document transactions** on suitable topologies/versions, though cross-shard transactions add overhead; check transaction limits and performance.
- **Read concern, write concern, and read preference** alter read visibility and durability/failover trade-offs. Do not assume every secondary read reflects the latest state.
- A replica set **does not replace backups**: accidental DELETEs still replicate; schedule backups, retention/PITR per edition, and practice restores.
- **Change streams** (subject to topology/version support) let you subscribe to inserts/updates/deletes to sync caches/search; they require resume tokens, checkpoints, duplicate handling, and full rebuilds when the oplog window is insufficient.

### 5.6 When Should You Avoid MongoDB?

If your core domain involves heavy **JOINs, foreign keys, multi-table transactions, SQL reporting, and relational constraints**, RDS/PolarDB can be simpler. If you only need rebuildable key-value caching, Tair is usually better suited. If search requires **relevance + tokenizers/fuzzy matching across many fields**, evaluate a dedicated search engine instead of forcing every case into document indexes.

## 6. Tablestore Wide Column: Large-Scale Key Access

**Tablestore Wide Column** is a wide-column/Bigtable-like model that stores tables by a **row key of 1–4 primary key columns** and flexible attribute columns. **The first primary key column is the partition key**; rows can carry varying numbers and types of attributes. The model supports multi-versioning, TTL, key-based queries, and multiple index types.

### 6.1 Tenant/Device Event Table Example

~~~text
Logical table: device_events

Primary key columns (ordered):
  tenant_id   (partition key)
  device_id
  event_time_desc

Attribute columns (sparse):
  temperature, battery_pct, geolocation, firmware, payload_ref

Sample rows:
  tenantA | device007 | 2026-11-29T10:01:00 | temp=35.4
  tenantA | device007 | 2026-11-29T09:59:00 | temp=35.0, battery=91
  tenantB | device032 | 2026-11-29T09:50:00 | geolocation=..., firmware=2.1
~~~

**This is a logical model**, not a literal runnable table API definition. Actual Tablestore primary key column types support appropriate types (such as Integer/String/Binary); if you want descending time sorting, you must design the encoding/key (for example, reverse timestamp integer) rather than assuming a `_desc` string automatically reverses order.

### 6.2 Partition Key Design Is the Biggest Decision

If tenantA generates 90% of traffic, placing **tenant_id** alone as the leading partition key can concentrate load even though Tablestore splits resources automatically. One strategy is using **hash buckets** or separating tenant/device appropriately:

~~~text
Partition key concept: bucket = hash(tenant_id + device_id) mod N
Row key concept:        bucket, tenant_id, device_id, reverse_timestamp

Read device history:
  client computes bucket,
  GetRange by prefix bucket + tenant_id + device_id.

Trade-off:
  Tenant-wide queries must fan out across N buckets.
~~~

**Do not pick N or partitioning by guesswork.** Measure key histograms/hot partitions, read/write QPS per tenant, row sizes, and range scan behavior; check primary-key and scan limits in the product documentation. If the workload mainly looks up **a single device over time**, key design differs from a workload that "views all events of a tenant within an hour."

### 6.3 Primary Index, Secondary Index, and Search Index

| Mechanism | Query | Consistency and Cost |
| --- | --- | --- |
| Primary key | GetRow/GetRange by key/prefix/range | Optimized for predefined access; choose read consistency per API |
| **Local secondary index** | Adds lookup dimensions within the same partition key | Synchronous index and supports **strong consistency** per docs |
| **Global secondary index** | Lookup by other fields, can change partition key | **Asynchronous propagation**, eventual consistency |
| **Search index** | Text/fuzzy/multidimensional/geo/aggregations | Inverted index, **eventual consistency**, storage/index/request charges |
| SQL mapping on data table | SQL-like query with optimizer/index selection | Not RDBMS SQL transactions/full JOINs |

According to the **Tablestore index selection** documentation (2026), global secondary indexes update asynchronously, whereas local indexes update synchronously. Search indexes use **eventual consistency**; SQL mapping offers a **strong** mode to avoid using search indexes when the latest values are required. Thus, a query that "works in SQL" does not prove **strong consistency across all execution plans**.

### 6.4 Can Tablestore Alone Replace a Search Engine?

**Yes**, if the source table is already in Tablestore and the goal is multi-attribute filtering, prefix matching, geo, or basic full-text without needing **relevance ranking/advanced analyzers** like a dedicated search product. If you need TF-IDF/BM25-style relevance tuning, complex autocomplete, language-specific analyzers, search UI ranking, or a log search ecosystem, test Elasticsearch/OpenSearch first.

### 6.5 TTL, Multi-Version, and SQL Limitations

TTL expires/deletes old data by policy; **it is not a backup, legal retention hold, or proof of instant deletion**. Multi-versioning retains multiple cell versions as configured; high version counts increase storage/read complexity. Tablestore SQL queries **do not support RDBMS transaction semantics** and require proper mapping/indexes; do not use it merely because developers are familiar with `SELECT`.

### 6.6 Permissions and Cost

Tablestore supports **RAM identity policies, Resource Directory Control Policies, Network ACLs, and Instance Policies**, suitable for restricting API/instance/table access. Cost varies by instance type, storage, read/write operations, index/search usage, traffic, and related services. Before production, measure **read/write units, index storage, query scan fan-out, TTL cleanup, and cross-region requests** on real workloads.

## 7. LindormTable: Wide-Table in a Multi-Model Platform

**Lindorm** is a cloud-native multi-model database featuring a **wide table engine (LindormTable)**, time-series, search, streaming, and other engines. Its 2026 documentation describes compatibility with **HBase API, Cassandra Query Language (CQL), SQL**, along with multi-model/hot-cold tiering capabilities depending on configuration.

| Need | Tablestore Wide Column | LindormTable |
| --- | --- | --- |
| Ultra-large key-value/range data | Fits managed API and usage-based billing | Fits wide-table engine and provisioned capacity |
| HBase/Cassandra ecosystem | Bigtable-like model; not a drop-in replacement for every HBase client | HBase/CQL compatibility well suited for migration/integration |
| Multiple models on one platform | Wide Column + separate search index/time-series models | Wide-table/time-series/search/stream engines within Lindorm |
| Cost | By model/request/storage/index | Must account for separate resources/engines/capacity/storage |
| Indexes and consistency | Local/global/search indexes per docs | Global secondary/multi-dimensional indexes, consistency modes |
| When to use | Apps needing managed NoSQL key access without managing cluster capacity | Large workloads needing HBase/Cassandra ecosystem or coordinated multi-engines |

**Do not call the two products 100% equivalent.** Tablestore and Lindorm differ in APIs, quotas, data models, consistency, and billing. In particular, an HBase workload using **coprocessors, Phoenix SQL, cell TTLs, or filter scans** must undergo compatibility testing before migrating to Lindorm, while moving to Tablestore may require redesigning the client/data access layer.

### 7.1 Hot/Cold Tiering and Query Model

LindormTable uses a decoupled compute/storage architecture, supporting dynamic columns, TTL, secondary indexes, and multi-engine queries within service terms. Multi-billion-row telemetry/feed datasets can benefit from tiering, however:

- **Hot data** must be defined by access frequency and latency SLOs.
- **Cold data** can trade off latency and re-read costs; check storage policies.
- Cross-engine/federated queries are not cross-engine transactions.
- HBase/CQL compatibility requires testing data types, consistency, batch operations, and client retries.
- Row key distribution remains critical; a hot tenant/prefix can still cause skew.

### 7.2 When to Prefer Tablestore Over Lindorm?

If scale is medium/large with simple GetRow/GetRange access patterns and you want a **managed API with fewer engine capacity decisions**, Tablestore is often an easier PoC candidate. If the project comes from an **HBase/Cassandra ecosystem, time-series + wide-table/search** and needs multi-engine coordination, Lindorm belongs on the shortlist. Decisions should compare **equivalent throughput, storage retention, maintenance, API migration cost, and actual bills**, rather than just looking at the "wide-column" label.

## 8. Search Engines: Alibaba Cloud Elasticsearch and OpenSearch

**Search engines** optimize finding documents by **terms/phrases**, relevance, tokenization, fuzzy matching, autocomplete, filtering, and aggregation. Unlike a key-value GET, a search query may logically scan millions of documents built into an **inverted index**, rank by relevance, paginate, and compute facets.

Alibaba Cloud offers two related options that are **not the same product**:

1. **Alibaba Cloud Elasticsearch**: A managed service based on the Elasticsearch/Lucene ecosystem, using Elasticsearch REST APIs, Kibana, and Logstash/Beats depending on edition/version. Fits applications wanting the Elasticsearch ecosystem, log analytics, observability, and customizable search.
2. **Alibaba Cloud OpenSearch**: **Alibaba Cloud's own commercial search platform**, offering editions for industry algorithms/search, high-performance retrieval, vector retrieval, retrieval engine, and conversational search. **Do not confuse Alibaba Cloud OpenSearch with the open-source OpenSearch project** and do not assume Elasticsearch-compatible REST APIs, analyzers, or query DSL by default.

### 8.1 When Do You Need a Search Engine?

| Query/Feature | RDS/Mongo/Tablestore Standard Indexes | Elasticsearch/OpenSearch |
| --- | --- | --- |
| GET by known ID | Very suitable | Usually unnecessary |
| Exact match status/category | Standard indexes may suffice | Suitable, though potentially overkill |
| Searching "ao khoac chong nuoc" to match accented Vietnamese products | Must build custom text search/tokenizer | Analyzers/search pipelines are core |
| Typos, synonyms, n-grams, autocomplete | Not inherently available in every database | Focused support across mechanisms by edition |
| Field-weighted relevance ranking and scoring | Requires custom logic | Built-in engine scoring/ranking features |
| Facets: brand/price/color/category | Queryable/aggregatable | Inverted indexes and aggregations fit well |
| Log search and time histograms | DB can suffer heavy load | Elasticsearch + Kibana/Elastic Stack fits well |
| Vector/hybrid semantic search | Requires specific extensions/features | OpenSearch Vector Search or supported ES edition |

**Search is usually a read model built from canonical data.** Never use a search index as the sole basis to conclude an order is paid or a bank transaction is committed, because **refresh/ingestion lag** and consistency can differ from the source data.

### 8.2 Inverted Index Concept

~~~text
Documents:
  product-1: "Áo khoác chống nước"
  product-2: "Giày chạy bộ"
  product-3: "Áo thun thể thao"

Inverted index (conceptual):
  "áo"     -> [product-1, product-3]
  "khoác"  -> [product-1]
  "chạy"   -> [product-2]

Query "áo khoác":
  Analyze query → tokens
  Lookup postings + score + filter
  Rank product-1 higher than product-3 (depending on analyzer/ranking)
~~~

Actual results depend on **language analyzers, tokenization, stemming, synonyms, diacritics, boosting, and relevance configuration**. Do not assume built-in analyzers are already optimal for Vietnamese; run a PoC with accented/unaccented Vietnamese queries, brand names, and common typos.

### 8.3 Elasticsearch Mapping and Match Query (Illustrative)

Example operations via **Kibana Dev Tools** on an authorized **Elasticsearch lab** with a version providing compatible REST APIs:

~~~http
PUT /products_lab
{
  "mappings": {
    "properties": {
      "name": {"type": "text"},
      "category": {"type": "keyword"},
      "price": {"type": "integer"},
      "updated_at": {"type": "date"}
    }
  }
}

PUT /products_lab/_doc/p-123
{
  "name": "Ao khoac chong nuoc",
  "category": "clothing",
  "price": 299000,
  "updated_at": "2026-11-29T08:00:00Z"
}

GET /products_lab/_search
{
  "query": {
    "bool": {
      "must": [{"match": {"name": "ao khoac"}}],
      "filter": [{"term": {"category": "clothing"}}]
    }
  }
}
~~~

This illustrates **common Elasticsearch syntax**, not the Alibaba Cloud OpenSearch API. **`text`** suits keyword analysis; **`keyword`** suits exact filtering/aggregations. Do not blindly use a `text` field for high-cardinality aggregations without understanding mappings. A search index may not surface a new document immediately due to the **refresh interval**; test the **indexing lag**.

### 8.4 ES Components Requiring Sizing

| Component | Role | Conditions to Measure |
| --- | --- | --- |
| Data nodes | Store shards and serve search/indexing | CPU, heap, storage, IOPS, search/index latency |
| Master-eligible nodes | Coordinate cluster state/shard metadata | Availability/quorum, sizing, and dedicated masters for production |
| Shards and replicas | Partition data and tolerate faults | Shard size/count, rebalancing, replica cost |
| Kibana | Management and analytics UI | Auth/RBAC, private access, node cost |
| Logstash/Beats | Ingest/transform/log pipelines | Backpressure, mapping, retries, version compatibility |
| Lifecycle/retention | Delete/rollover hot/warm indexes by policy | Storage growth, snapshot/restore, and compliance |

Alibaba Cloud Elasticsearch documentation (**09/2026**) recommends production clusters have appropriate HA/zone architectures; a lab topology with **2 data nodes and no dedicated masters** is only for testing and carries split-brain/availability risks. **Do not copy the cheapest tutorial topology into production** without analyzing SLOs.

### 8.5 Alibaba Cloud OpenSearch: When to Prioritize It?

**Alibaba Cloud OpenSearch** targets a more turnkey search service, potentially offering **industry algorithms, retrieval, vector/hybrid retrieval, search guidance, and tuning** depending on the edition. Product search systems requiring **query suggestions, industry keyword understanding, and ranking/merchandising** should evaluate OpenSearch alongside Elasticsearch.

- With **Elasticsearch**, teams usually take more responsibility for mappings, analyzers, index pipelines, and relevance tuning, in exchange for deep engine customization.
- With **OpenSearch**, certain editions offer scenario-based search capabilities, suited when reducing custom ranking/search service effort; understand the edition's API and pricing.
- If you already use the Elastic Stack for log analytics and anomaly exploration, **Elasticsearch** is generally a better fit than pushing logs into commercial OpenSearch without validating the use case.
- For **vector retrieval/RAG**, both families have relevant products/editions, but you must compare **embedding models, vector dimensions, hybrid ranking, update latency, filter expressions, scale, and price** via a PoC.

**Never use promotional pricing, the "real-time" label, or a demo with a few hundred documents as proof of a 100-million-document SLO.**

## 9. Tablestore Search Index or Elasticsearch/OpenSearch?

Tablestore Wide Column includes a **Search Index** based on inverted indexes and columnar storage, supporting multi-condition, fuzzy, full-text, geo, aggregations, and advanced features depending on edition. This can be a **fewer-moving-parts** solution when the canonical store is already Tablestore and a specialized search engine is unnecessary.

| Criterion | Tablestore Search Index | Elasticsearch | Alibaba Cloud OpenSearch |
| --- | --- | --- | --- |
| Canonical data | Tablestore table | Index ingested from DB/logs/streams | Documents synced/uploaded via API/data source |
| Primary query types | Multi-dimensional/keyword/full-text, geo, aggregations | Search + analytics, custom scoring/analyzers | Industry/product search, retrieval, relevance by edition |
| Read-after-write | Search index is **eventually consistent** | Refresh/index lag | Depends on pipeline/edition; must measure |
| Deep ranking | Limited compared to dedicated search engines depending on workload | Deeper customization with analyzers/scoring/query DSL | Editions offer industry-specific search/ranking capabilities |
| Operational skills | Tablestore API/index schema | ES mappings, shards, heap, Kibana | OpenSearch edition/schema/API/ranking setup |
| Billing | Data table + search index + reads/writes/storage | Cluster compute/storage + ingest/ops | By corresponding edition/resources/requests |
| Data migration | Potentially fewer pipelines if tables are in Tablestore | Needs ingest/CDC/rebuild | Needs data source sync/connector/rebuild |

**Rule of thumb:** If **key or filter queries** suffice, do not add a search engine; if you need full-text/fuzzy matching and the source table is Tablestore, PoC Search Index first; if you need **strong relevance ranking, complex language analyzers, or log analytics**, evaluate dedicated Elasticsearch/OpenSearch.

### 9.1 An Important Risk: Aggregated Numbers from Indexes

Tablestore has SQL mapping modes where the optimizer **selects a search index when coverage is sufficient**; this index is eventually consistent, and certain aggregates can be **approximate**. When exact accounting figures are needed immediately after writing, configure consistency/accuracy per the docs and choose a query path with appropriate semantics; do not claim every COUNT/SUM from a search index is authoritative.

Similarly, Elasticsearch/OpenSearch is generally not the canonical financial source. "End-of-period" revenue reports should rely on RDS/data warehouses with clearly defined consistency; search can power near-real-time dashboards with a **lag indicator**.

## 10. Multi-Datastore Architecture Without Losing Control

Example e-commerce service:

~~~mermaid
flowchart LR
  WEB["Web / Mobile"] --> API["Spring Boot API on ACK"]
  API --> DB["RDS: orders/payments source of truth"]
  API --> DOC["MongoDB: product catalog source"]
  API --> CACHE["Tair: product detail TTL cache"]
  API --> SEARCH["OpenSearch/Elasticsearch: catalog search projection"]
  API --> FEED["Tablestore: audit/feed/telemetry"]
  DB --> OUT["Transactional Outbox"]
  OUT --> MQ["MQ / EventBridge / CDC"]
  DOC --> MCHANGE["Mongo change streams"]
  MCHANGE --> MQ
  MQ --> UPDATE["Projection workers"]
  UPDATE --> SEARCH
  UPDATE --> CACHE
~~~

**Read flow:** Search for products via the search engine to obtain a list of IDs, then optionally read MongoDB/Tair for **authoritative or near-authoritative price/stock** as required. **Write flow:** Update the canonical store, emit an outbox/change event, and update read models asynchronously; do not hope that "calling three databases simultaneously guarantees all commit."

### 10.1 Avoid Dual Writes Without a Shared Transaction

A broken architecture:

~~~text
1. API writes to RDS successfully
2. API write to Elasticsearch fails
3. API returns 500 and client retries
4. RDS incurs another side effect while search is still missing the document
~~~

Better approach:

~~~text
1. Begin transaction on canonical database
2. Update record + INSERT outbox event in the same transaction
3. Commit transaction successfully
4. Worker/MQ reads outbox, publishes/syncs index
5. Consumer UPSERTs search with a stable document ID and version
6. Acknowledge/checkpoint after projection write succeeds
7. Background reconciliation detects drift and rebuilds when needed
~~~

If MongoDB is canonical, evaluate **change streams and resume tokens**; if RDS, evaluate **transactional outbox** or **DTS/CDC** depending on supported source/destination types. **DTS does not support every database pair and region by default**; verify the compatibility matrix, failure modes, and billing before committing.

### 10.2 At-Least-Once Delivery and Idempotent Projections

Events can be redelivered after retries/restarts. Consumers need:

- **Stable document IDs:** e.g., `product_id`, never generating a new ID on every retry.
- **Monotonic version or normalized `updated_at`:** ignore older events arriving after newer ones.
- **Versioned UPSERT/replace:** avoid string concatenation that easily produces duplicates.
- **Dead-letter/failure destination:** store schema/permission error events with a replay workflow.
- **Backfill/reindex procedure:** create a new index from canonical data, compare counts/samples, and switch aliases under a change plan.
- **Track sync lag:** latest change timestamp at canonical vs. timestamp applied in search.

Do not push full personal information into search indexes if search does not need it; index only permitted fields, define **delete propagation** rules, and manage retention.

### 10.3 Choosing Consistency Levels per Requirement

| Operation | Is Lag Acceptable? | Recommended Source |
| --- | --- | --- |
| Product details with 30-second TTL | Potentially, depending on info | Tair cache + Mongo/RDS canonical |
| Final price at checkout | Usually **cannot** accept stale cache | Canonical DB transaction/check |
| Search results for newly listed product | Few seconds lag acceptable if UX allows | Search index + indexing status |
| Balance, redeemed reward points | Must enforce invariants and transactions | RDS/engine meeting consistency needs |
| Historical device telemetry | Eventual/range by timestamp can be reasonable | Tablestore/Lindorm with retention |
| Legal audit / data loss recovery | Needs specific durability/retention | Canonical audit store + immutable backup policy |

Do not slap a single **strong** or **eventual** label onto an entire product. Specify the **operation, index/path, read/write concern, replica topology, and cache path**.

## 11. HA, Consistency, and Recovery by Product

Each datastore handles faults, preserves data, and serves replica reads differently. "Managed," "replica," and "multi-zone" **do not mean data cannot be lost** when an application deletes data by mistake or writes faulty logic.

| Product | Primary Recovery Unit | What to Check | Risks to Test |
| --- | --- | --- | --- |
| Tair | Primary/replica, cluster shards, edition-specific backups | Persistence policy, replication lag, failover, cache warm-up | Lost/evicted keys, cold-miss storm |
| MongoDB | Replica set, shards/config servers, backup/PITR | Write concern, read concern, oplog, shard availability | Failed transactions, stale secondary reads, rebalancing |
| Tablestore | Managed partitions/replication, versioning/TTL | API consistency, index sync, backup/export | Hot partitions, scan fan-out, stale indexes |
| Lindorm | Wide-table shards/replicas, engine-specific DR | Engine consistency mode, hot/cold policy, backup | Data skew, cross-engine delays |
| Elasticsearch | Shards/replicas and snapshots, cluster state | Shard allocation, zone distribution, disk watermark, snapshot | Red/yellow health, lost index/rebuild |
| OpenSearch | Edition-specific managed replicas/index retention | Sync lag, data source, rebuild, quotas | Search unavailable, ranking drift |

### 11.1 RPO/RTO and Canonical Data Tiers

- **RPO (Recovery Point Objective):** Maximum acceptable data loss measured in time; e.g., 5-minute RPO.
- **RTO (Recovery Time Objective):** Target recovery time; e.g., 30 minutes.
- **Backup snapshots** are only useful if there is a recovery procedure and restore tests, not merely because the backup schedule shows green.
- **Replicas** improve availability but replicate accidental deletions; search replicas do not replace snapshots or canonical sources.
- **Rebuildable indexes** still need a measurable RTO; reindexing hundreds of millions of documents can take a long time and spike read costs on the canonical source.

### 11.2 Hot Data and Cold Data

Tair fits hot data needing low latency, though Enterprise storage media have different trade-offs. Tablestore/Lindorm offer TTL/tiering for massive histories. Elasticsearch has hot/warm/cold lifecycles depending on edition/version; do not keep logs indefinitely on hot data nodes. A common architecture uses **OSS for long-term data/backup storage**, paired with indexes serving only data that still needs fast search.

## 12. Security: VPC, RAM, Database Users, and Application Permissions

### 12.1 Not Every Product Authenticates the Same Way

| System | Cloud Control | Data Request Control |
| --- | --- | --- |
| Tair | RAM to manage instances, VPC/whitelist | Redis protocol password/ACL or auth mechanism supported by series |
| MongoDB | RAM to manage RDS-like instances, network whitelist | MongoDB database users/roles and TLS |
| Tablestore | RAM/STS, Control Policy, Instance Policy, Network ACL | Signed requests per RAM policy and instance/table scope |
| Lindorm | RAM administration + network | Engine-specific usernames/roles or auth per endpoint |
| Elasticsearch | RAM cluster administration, VPC/whitelist | Elasticsearch/X-Pack users and index/field RBAC |
| Alibaba Cloud OpenSearch | RAM and edition access settings | Edition-specific API credentials/permissions |

**RAM FullAccess on the control plane is not a universal database superuser**, and granting a database password does not open private networking. With Tablestore, **RAM can be the primary data-plane authorization mechanism**; with MongoDB/Tair/ES you typically need **engine-native user/password/role mechanisms**. Read the exact documentation for each product before granting permissions.

### 12.2 Secure Architecture Pattern

~~~mermaid
flowchart TB
  CLIENT["Client HTTPS"] --> ALB["ALB / API gateway"]
  ALB --> APP["Spring Boot on ACK/ECS"]
  APP --> ROLE["RAM role / RRSA / STS for cloud APIs"]
  ROLE --> OTS["Tablestore API via narrow policy"]
  APP --> SECRET["KMS / Secrets Manager"]
  SECRET --> CREDS["Managed/temporary DB/Redis/Search credentials"]
  CREDS --> MONGO["MongoDB private VPC"]
  CREDS --> TAIR["Tair private VPC"]
  CREDS --> ES["Elasticsearch private VPC"]
  APP --> AUDIT["Logs / ActionTrail / CloudMonitor"]
~~~

**Never store secrets in Dockerfiles, Git, CI logs, or public URLs.** Use IAM/STS for cloud APIs where supported; grant database accounts privileges scoped only to the required database/collection/index. Separate production/staging accounts. With ACK, control **ServiceAccounts, RBAC, RRSA**, and secret mounts; do not let every Pod read all Redis credentials.

### 12.3 Network and Encryption Checklist

1. Choose the right **region and VPC/vSwitch** matching ECS/ACK/FC; prefer **private endpoints**.
2. Restrict **security groups, IP whitelists, and network ACLs** to exact source CIDRs and target ports.
3. Never use **0.0.0.0/0** or public endpoints for sensitive data just to troubleshoot connection errors.
4. Enable **TLS** and verify CA/hostname per service/client; do not disable verification just to "make it work."
5. Enable **encryption at rest/KMS** and backups per data classification; verify engine/edition support.
6. Separate read-only/reporting roles from write/admin roles; audit policy/index/role changes.
7. Implement **secret rotation**, periodically review access, and test login/authorization from unauthorized sources.

### 12.4 Search Can Leak Data via Indexes

Search indexes often hold copies of database records. A field hidden in the UI may still exist in **`_source`/search APIs** or logs. Therefore, you must:

- Define **field-level indexing/return policies** and PII data minimization.
- Exclude emails, tokens, card numbers, and sensitive addresses from search if unnecessary.
- Enforce **backend tenant/owner authorization filters**, never relying solely on client-submitted filter variables.
- Delete or hide data upon user request; update indexes, caches, and snapshots/retention per policy.
- Configure ES X-Pack RBAC/custom users; avoid using the **`elastic` superuser** in runtime applications.

## 13. Sizing: Measure Query Volume Instead of Just Looking at GB

### 13.1 Cache Hit Ratio and Database Load

Assume an API receives **2,000 reads/s**, mostly product lookups:

~~~text
If Tair hit ratio = 90%:
  Cache hits = 2,000 × 0.90 = 1,800/s
  DB fallbacks = 2,000 × 0.10 = 200/s

If Tair outage:
  DB fallbacks can surge near 2,000/s (10× normal miss load)
~~~

**Risk:** The DB and connection pool may not survive a 10× load spike. Design **throttling, fallback policies, stale caches, rate limits, and warm-up**. If a cache miss triggers an I/O-heavy RDS SELECT, a 90% hit rate may still miss your target.

### 13.2 Wide-Column: Calculate Raw Ingest Before Indexing/Replication

Assume IoT ingests **10,000 events/second** with an average **500-byte payload**:

~~~text
Raw ingest = 10,000 × 500 = 5,000,000 B/s ≈ 5 MB/s
Daily = 5 MB/s × 86,400 s = 432,000 MB ≈ 432 GB/day
30 days ≈ 12.96 TB raw payload
~~~

This is a **raw payload lower bound**, before adding primary keys, attribute encoding, replicas, multi-versions, indexes, metadata, backups, compression, and operation charges. With 90-day retention, raw volume approaches **38.9 TB** before overhead or compression. Choose TTL, partition key distribution, and query capacity within peak windows.

### 13.3 MongoDB: Indexes and Shard Keys

A 200 GB collection with 8 secondary indexes can consume far more space than data-only size while increasing write amplification. Do not estimate with a fixed ratio without **`indexStats` and representative sample data**.

Measure:

- Read/write QPS by query shape and p95/p99.
- Index hits and documents examined.
- Primary CPU, IOPS, disk latency, and memory working set.
- Replica lag, write concern failures, and failover duration.
- Distribution across shard keys, chunk moves, and hot shards.
- Average/max BSON document size and array growth.

### 13.4 Search Engine: Indexed Data Differs from Source Size

Search disk usage depends on mappings, analyzers, token counts, `doc_values`, stored fields, shards/replicas, and compression. Estimate:

~~~text
Total usable indexed data ≈ Primary index bytes × (1 + replica_count)
                          + cluster metadata / translogs / snapshots / headroom

Do not equate raw JSON size with index disk bytes.
Do not run data nodes close to disk watermarks.
~~~

**Too many shards** consume heap/cluster state; overly large shards slow down rebalancing/recovery. Benchmark **query concurrency, indexing throughput, p95/p99, memory, and disk**, not just one pretty demo search query.

## 14. Cost: Total Cost of Ownership (TCO)

| Product | Key Billable Dimensions | Easily Overlooked Items |
| --- | --- | --- |
| Tair | Instance capacity/type, edition/storage media, backup/traffic per plan | Warm idle memory, shard/replica overhead, persistence |
| MongoDB | Instance/node class, replicas/shards, disk, backup, and transfer | Extra secondary indexes, change stream consumers, PITR |
| Tablestore | Instance/storage, reads/writes, secondary/search index usage | Fan-out scans, index writes, multi-version storage |
| Lindorm | Compute/storage/engine capacity, tiered storage, data transfer | Multi-engine resources, cross-region replication |
| Elasticsearch | Data/master/Kibana nodes, disk, snapshots, traffic | Replicas, Logstash, high heap/storage overhead |
| OpenSearch | Edition/instance/compute-storage/queries or QPS quota per product | Data sync, ranking features, vector indices |
| Multi-store pipeline | MQ/DTS/EventBridge/FC/OSS/logging | Duplicate storage, reindexing, incident/on-call, and reconciliation |

### 14.1 A Comparison Formula

~~~text
TCO_month =
    Compute_and_reserved_capacity
  + Primary_storage_and_replica_bytes
  + Index_and_snapshot_storage
  + Read_write_search_requests
  + Network_transfer_and_private_connectivity
  + CDC_MQ_DTS_EventBridge_processing
  + Backup_DR_and_logging
  + Operations_incident_and_migration_cost
~~~

**Do not compare the price list of a single Tair node with a single MongoDB node** when the workload truly demands three replicas, a search index, and CDC. Only compare **identical workloads, regions, SLOs, retention, HA, throughput, and measurement periods**. For hourly provisioned clusters, stopping requests **does not stop billing**; usage-billed services like Tablestore can also incur instance/storage/index charges.

### 14.2 Unit Economics

- **Cache:** USD per 1 million cache hits and DB reads avoided; factor in cache-miss storm costs.
- **Document:** USD per 1 million document queries + writes at the same index coverage, plus backups.
- **Wide-column:** USD per 1 million writes + range reads + TB-month retention, including indexes.
- **Search:** USD per 1 million searches at p95 SLO with the same index size and freshness; includes indexing, replicas, snapshots.
- **Pipeline:** USD per 1 million events synced **successfully**, not merely ingested.

Measure these units using actual bills and usage metrics; **do not assign hypothetical Alibaba Cloud prices without product terms**.

## 15. Evidence-Driven Selection Process

### Step 1 — Write a Workload Profile

~~~yaml
# Internal evaluation sheet, NOT an Alibaba Cloud API payload.
workload: product-catalog-search
region: ap-southeast-1
source_of_truth: mongodb
data_classification: internal
traffic:
  reads_per_second_peak: 6000
  writes_per_second_peak: 100
  p95_search_latency_ms: 150
  max_search_index_lag_seconds: 5
data:
  documents_millions: 12
  average_document_bytes: 1200
  growth_percent_per_month: 8
queries:
  - exact_product_id
  - category_price_filters
  - full_text_with_typo_tolerance
  - brand_facets
recovery:
  search_rto_minutes: 30
  canonical_rpo_minutes: 5
security:
  private_vpc: true
  audit_required: true
~~~

The figures in this sheet are **business assumptions**, not provider SLAs. Before production, confirm with business stakeholders that this lag and RPO/RTO are acceptable.

### Step 2 — Eliminate Options Failing Hard Requirements

A candidate advances only if it:

- Is supported in the target **region/account/edition**.
- Meets the **consistency and data protection** requirements of business operations.
- Supports the access patterns/queries without requiring full scans under high load.
- Provides private access/least privilege, backup/restore, and required metrics.
- Has a scaling and mitigation plan for hot keys, hot partitions, and shard/index lag.

For the example profile: **MongoDB** can hold the catalog, **Tair** caches GET by ID, and **Elasticsearch/OpenSearch** serves search UX; **Tablestore Search Index** is worth testing if considering changing the canonical model to Tablestore. There is no reason yet to buy Lindorm solely because document counts are high.

### Step 3 — Score After PoC

| Criterion | Illustrative Weight | Score 1 | Score 5 |
| --- | --- | --- | --- |
| Access pattern fit | 30% | Heavy scans / expensive custom queries | Direct and stable queries |
| Consistency/recovery | 20% | Fails RPO, untested restores | Passing backup/restore drills |
| Latency/peak throughput | 20% | SLO FAIL | Meets SLO even under bursts |
| Security/operations | 15% | Requires public exposure/broad permissions | Full VPC, IAM, logs, alerts |
| Total cost | 15% | Over budget | Good, predictable cost per operation |

Scores are decision aids, **not to be used to mask hard FAIL conditions** such as inaccurate account balances, unauthorized public exposure, or missing restore plans.

### Step 4 — Compare Under Realistic Workloads

1. Load representative sample data: average/p99 sizes, tenant/hot-key distributions, accented and unaccented Vietnamese.
2. Run steady load, bursts, and 5–10× peaks; measure request success, p95/p99, and timeouts.
3. Inject controlled faults in the lab: cache outage, Mongo failover, Tablestore index lag, search shard failure.
4. Measure **evictions, hot partitions, scanned rows, shard skew, sync lag, and relevance**.
5. Test backup/restore, reindexing, RBAC, and access from non-whitelisted clients.
6. Pull bills/usage, calculate cost per million successful requests, and draft a risk register.

### Step 5 — Production Readiness Gate

~~~text
GO when:
  Latency/throughput SLOs are measured at steady + peak
  No unapproved public endpoints or excessive permissions exist
  Business freshness and consistency meet thresholds
  Backup/rebuild + recovery drills have evidence
  Sync lag, errors, hot key/partition, and disk alerts are active
  TCO and on-call owners are approved
~~~

## 16. Runbook: Layered Troubleshooting for Cache, Document, Wide-Column, and Search

| Symptom | Suspected Layer | What to Check |
| --- | --- | --- |
| Sharp drop in Tair hit ratio | TTL batch, cache key change, eviction | TTL histogram, used memory, releases |
| RDS overloaded when cache fails | Cache stampede/cold misses | DB fallback QPS, timeouts, rate limiter |
| Tair reports ERR illegal address | Incorrect source IP whitelist | Actual ECS/ACK source IP, VPC, whitelist |
| Tair TCP connects but AUTH fails | Redis credentials/TLS | Auth mode, user/password, certificate |
| Redis CLUSTER CROSSSLOT | Multi-key operation across slots | Hash tags, CLUSTER KEYSLOT, proxy capabilities |
| Slow Mongo query | Missing index or oversized documents | explain, scanned docs, latency/IOPS |
| Mongo sharded cluster still has hotspot | Shard key/tenant skew | Shard key distribution, mongos routing |
| Mongo reads stale data | Secondary read/replica lag | Read preference/concern, replication metrics |
| Tablestore read costs spike | Query scan fan-out/missing index | Row-key design, operation counts, indexes |
| Tablestore just wrote but search misses it | Search index eventual consistency | Index sync/lag, query path |
| Lindorm wide-table hotspot | Row-key partition skew | Partition metrics, key distribution |
| Elasticsearch cluster yellow/red | Unassigned shards, lost primary | Cluster health, disk, shard allocation |
| ES disk watermark | Too many indices/replicas, storage growth | Shard sizes, lifecycle, disk alarms |
| Search misses newly created product | CDC pipeline/index refresh lag | Outbox offsets, document ID/version |
| Incorrect Vietnamese search results | Analyzer/synonym/normalizer | Analyze API, query dataset, and expected results |
| OpenSearch API 403 or 429 | Auth/edition/quota | IAM, endpoint, rate limits, SDK |
| Bill rises with no traffic | Warm instances, search nodes, index/snapshot storage | Billing details, retention, resource cleanup |

### 16.1 Diagnostic Order

~~~text
Account + region + product + instance + edition + version
  ↓
Network: VPC, DNS, whitelist, endpoint, TLS
  ↓
Authentication/authorization: RAM or database user/index role?
  ↓
Workload: query shape, key, p95/p99, QPS, error rate?
  ↓
Engine: memory, CPU, heap, shards, partitions, replica/index lag?
  ↓
Correctness: source of truth, cache/index version, checkpoint?
  ↓
Recovery: bounded retry, fallback, restore, reindex, rollback?
~~~

**Never fix issues by opening 0.0.0.0/0, granting database superuser to every app, disabling TLS, or deleting production indexes without backups.**

### 16.2 Tair Whitelist and TLS Specifics

Tair documentation updated **24/08/2026** notes that ungranted IPs are denied by default; whitelists or ECS security group associations can be used depending on configuration. **Removing an IP from the whitelist may only affect new connections**, while existing persistent sessions remain active until closed. During an access revocation incident, handle **credentials, connection pools, and active sessions**, not just the whitelist.

Tair supports **password-only, username/password, and VPC password-free** modes depending on configuration; password-free carries specific constraints and requires security review. **TLS** configuration varies by edition/topology, may change endpoints, and **restarts the instance causing a brief interruption**. Verify the TLS documentation for the exact edition, CA, and client behavior before enabling in production.

## 17. Hands-On Labs: Evaluating Four Workloads

**Environment:** A team developing Spring Boot on ACK in Singapore. RDS holds orders, OSS holds images, cache/document/search resources are in **lab**, and all data is synthetic. Do not provision production clusters or buy long-term plans solely for exercises.

### Lab A — Tair to Accelerate Product Details

1. Define a workload of **1,000 GET/s**, **30 UPDATE/s**, p95 under 50 ms; canonical data resides in RDS/MongoDB.
2. Choose an appropriate Tair edition, configure **VPC/private endpoint, whitelist, and auth/TLS** per instance.
3. Perform a GET cache miss followed by a 60-second SETEX; measure two consecutive accesses and TTL.
4. Update the canonical record then DEL the cache key, verifying the next request reads the new version.
5. Run a bounded test of 100 concurrent requests on the same freshly expired key and observe the miss storm.
6. Add **singleflight/TTL jitter**, and compare p95/p99 and DB fallback QPS.
7. Simulate a cache outage: verify bounded fallback and circuit breaker prevent backend flooding.

**Deliverables:** hit rate, DB reads avoided, stale-read window, memory usage, errors when Tair disconnects, and cost estimate.

### Lab B — MongoDB Documents for Catalog

1. Create a **products** collection with clothing/electronics categories having different attributes.
2. Choose small embedded variants and references for unbounded reviews/events.
3. Create a compound index `(category, price)`, run queries with/without the index, and inspect **`explain("executionStats")`**.
4. Observe response time and `docsExamined` on a skewed dataset.
5. Test lagged secondary reads and describe required read/write concerns.
6. For a hypothetical scale-out workload, propose a shard key and explain how to measure skew.
7. Design a change stream consumer updating search, checkpointing resume tokens, and replaying idempotently.

**Deliverables:** document schema, index rationale, query plans, chosen topology, rollback/backup plan, and what data should not be embedded.

### Lab C — Telemetry on Tablestore or Lindorm

1. Assume **1,000 devices**, each emitting **1 event/second**, retained for **30 days**.
2. Design a primary key for **24-hour per-device history** queries with time ordering.
3. Analyze hot partitions when one tenant generates 80% of events and how to bucket.
4. Explain how primary-key queries differ from queries on unindexed attributes.
5. For Tablestore, compare local/global/search indexes on consistency and cost; for Lindorm, explain why to choose the wide-table engine vs. time-series engine.
6. Calculate raw ingest if each event is 250 bytes:

~~~text
1,000 events/s × 250 bytes × 86,400 seconds
= 21,600,000,000 bytes ≈ 21.6 GB/day
30 days ≈ 648 GB raw payload, excluding indexes, versions, replicas, and compression.
~~~

**Deliverables:** key design, read/write capacity, TTL/retention, index strategy, and cost estimate with measurable overheads.

### Lab D — Product Search on Elasticsearch/OpenSearch

1. Create a dataset of **10,000 synthetic products**, including accented/unaccented Vietnamese, synonyms, brand names, and typos.
2. Define queries for **exact category, full-text name, price range, brand facets**, and expected results.
3. On an Elasticsearch lab, test **`text` vs. `keyword` mappings** and suitable analyzers.
4. For commercial OpenSearch, use its **specific API/edition**—do not send raw Elasticsearch DSL without verifying compatibility.
5. Sync inserts/updates/deletes from the canonical store and measure **index freshness**.
6. Test a search engine outage: ensure the API degrades search gracefully while still serving checkout from the canonical DB.
7. Evaluate **precision@k, recall@k, and click relevance** alongside p95 search latency.

**Deliverables:** product/edition choice, index schema docs, query relevance, sync pipeline, TCO, and reindex rollback plan.

### 17.1 Lab Evaluation Criteria

| Criterion | Needs Work | Passing |
| --- | --- | --- |
| Product rationale | Only says "fast/cheap" | Includes access patterns, consistency, and SLOs |
| Data model/indexes | No key/schema explanation | Includes query plans or key distribution |
| HA/recovery | Only says "managed" | Includes failover, backup/rebuild, and RPO/RTO |
| Security | Public or admin permissions | Private VPC, least privilege, TLS |
| Correctness | Ignores staleness/duplicates | Includes idempotency, versions, reconciliation |
| Cost | Compares unit price only | Includes usage model, TCO, monitoring |

## 18. Scenario Exercises and Guided Answers

### A. E-Commerce Site with 20,000 Reads/Second

The product catalog lives in MongoDB, receiving **20,000 requests/second** for product details and 50 updates/second; text search is not part of this endpoint.

1. Choose Tair, MongoDB, or a search engine for the acceleration tier and explain why.
2. At a 95% hit rate, how many DB reads/second remain?
3. During a Tair outage, how many reads/second could hit the DB before backpressure?
4. Design invalidation when prices change to prevent charging wrong prices at checkout.
5. Propose key TTL, jitter, and alerts.

**Hint:** 20,000 × 5% = **1,000 DB reads/s**; during cache loss it can approach **20,000/s**. Final pricing at checkout must validate against the canonical source; cached product details are only for fast reads.

### B. Catalog with 100 Product Types and Varying Attributes

One category has size/color/material, another has CPU/RAM/battery, and each product has several variants. The app needs category + price-range filtering, lookup by product ID, and later full-text typo search.

1. State the advantages of the MongoDB document model over a table with many nullable columns.
2. When to embed variants vs. separate reviews?
3. Design indexes for category/price and the search layer.
4. Is Elasticsearch needed immediately in phase one with only 5,000 products?
5. If moving to a sharded cluster, which metrics validate the shard key?

**Hint:** A flexible schema represents attributes cleanly; index by query shape, PoC RDS/Mongo text capabilities before adding a search service if the workload is small. Separate reviews when growth is unbounded.

### C. IoT 10,000 Events/s with 90-Day Retention

A sensor system writes 500-byte events, querying by device/time-range with minimal text queries.

1. Choose Tablestore, Lindorm, MongoDB, or Elasticsearch as the primary source.
2. Calculate raw bytes/day and for 90 days.
3. Identify hot partition risks and key design.
4. If queries by location/temperature are needed later, what must be added?
5. Should you spin up a full-text engine solely for device ID lookups?

**Hint:** 10,000 × 500 × 86,400 = **432 GB/day raw**; 90 days ≈ **38.88 TB raw**. Wide-column/time-series storage is the primary candidate, adding search only if query requirements demand it; partitioning and TTL are critical.

### D. Search Does Not Show a Newly Created Product

MongoDB has written a new product and the detail API returns it by ID, yet search does not show it in the first 3 seconds.

1. Why should you not conclude MongoDB lost data?
2. Distinguish change stream lag, MQ backlog, and Elasticsearch refresh lag.
3. What UX is suitable when a newly created product is not yet in search?
4. How do you prevent an older update event from overwriting a newer document?
5. Propose a reconciliation and reindexing procedure.

**Hint:** The search index is an eventual projection; use stable IDs/versions, monitor lag, and serve the detail API from canonical storage. Provide a fallback or "indexing" status if the business accepts it.

### E. Tablestore Search Index Returns Different COUNT Than Base Table

A report uses SQL mapping optimized via a search index. After a large batch update, `COUNT` is lower than the base table.

1. Explain eventual consistency and index lag.
2. When should strong-consistency data-table queries be used?
3. Why do query plans/accuracy flags affect results?
4. Should this `COUNT` be used to settle customer payouts?

**Hint:** Never use an eventual index to settle financial transactions; query the canonical path with required consistency, or use a warehouse/reporting job with explicit snapshots/epochs.

### F. Cache and Search Both Have Network Errors

A new deployment misconfigures the Tair whitelist and ES RBAC. The app returns 500 for both catalog and checkout pages even though RDS is healthy.

1. Why should security exceptions not be swallowed or "fixed" by opening public access?
2. Design fallbacks: product details fall back to canonical DB with limits; search returns 503 with a clear message.
3. How should circuit breakers/rate limits prevent DB overload?
4. Which metrics distinguish auth, network, query, and dependency outage errors?

**Hint:** Isolate dependencies by business criticality, enforce specific allowlists, restore credentials/roles via pipeline; checkout should prioritize correctness and availability per SLO.

## 19. Common Misconceptions

| Misconception | More Accurate Reality |
| --- | --- |
| "NoSQL is always faster than SQL." | Speed depends on **access patterns, indexes, workload, partitioning, and hardware** |
| "Redis/Tair has replicas so cached data is never lost." | Eviction, TTL, failover, and logic bugs can still lose or corrupt data |
| "Cache-aside is automatically consistent with RDS." | Invalidation is not atomic with DB commits; you must define a stale window |
| "MongoDB is schemaless so validation is unnecessary." | You still need data contracts, indexes, schema versions, and migrations |
| "MongoDB does not support transactions." | Transactions exist on appropriate topologies/versions, with cost and limits |
| "Adding shards fixes every slow MongoDB query." | Shard keys, indexes, and query plans remain decisive |
| "Wide-column means one giant JSON blob." | The data model uses primary keys, sparse attributes, versions/TTL, and range access |
| "Tablestore SQL has full ACID/JOINs like RDS." | It provides a SQL query interface with limits and path-dependent consistency |
| "Global secondary indexes and local indexes always have the same consistency." | Tablestore local is synchronous/strong, while global is asynchronous/eventual per docs |
| "Search indexes return newly written records immediately." | Indexing pipelines have lag/refresh intervals; freshness must be measured |
| "Elasticsearch and Alibaba Cloud OpenSearch are the same engine." | Two distinct products; also do not confuse commercial OpenSearch with the open-source project of the same name |
| "A search index can be the sole source for payments." | Use a canonical database supporting transactions/invariants |
| "A 60-second cache TTL means everyone always sees data within 60 seconds." | TTL only caps an entry's lifetime; concurrent fills/invalidation can cause staleness and must be verified |
| "Enabling replicas provides disaster recovery." | Replicas do not replace backups/PITR/restore drills and multi-region DR |
| "Private endpoints mean authentication is unnecessary." | VPC, whitelists, database users/roles, TLS, and auditing are separate layers |
| "Serverless databases always cost zero when idle." | Storage, reserved capacity, indexes, snapshots, and resources may still incur charges |
| "Finding one product in a demo is enough to evaluate search." | Measure relevance across query sets, typos, Vietnamese, latency, and cost |

## 20. Pre-Production Operational Checklist

- [ ] Written a **workload profile** with queries, peak QPS, p95/p99, data volume/growth, and retention.
- [ ] Explicitly defined the **canonical source of truth** vs. rebuildable caches/read models.
- [ ] Defined **consistency requirements per operation/index**, not just per product.
- [ ] PoC'd basic RDS/indexes before adding multiple NoSQL services.
- [ ] Tair has TTL, eviction policy, hot-key handling, cache-miss protection, and monitoring.
- [ ] For Tair, auth/whitelist/private VPC/TLS match the edition, with tested reconnect and incident revocation.
- [ ] MongoDB has document boundaries, validation, query-aligned indexes, and replica/shard key review.
- [ ] MongoDB backup/restore, read/write concerns, transaction limits, and change stream resume handling are addressed.
- [ ] Tablestore/Lindorm key distribution/partitioning verified with realistic data; no severe hot partitions.
- [ ] Tablestore local/global/search indexes chosen by consistency/freshness; no eventual `COUNT` for immediate accuracy needs.
- [ ] Lindorm engine/API compatibility, scaling, and storage tiers PoC'd if migrating HBase/Cassandra.
- [ ] Search engine has mappings/analyzers, ranking metrics, aliases/reindex rollback, and lifecycle retention.
- [ ] Accurately distinguished Elasticsearch from Alibaba Cloud OpenSearch and each edition's APIs.
- [ ] Search index has ingestion/CDC pipeline, stable document IDs, version checks, retries, and reconciliation.
- [ ] Search stores only query-needed data and enforces **tenant/field-level authorization**.
- [ ] All data planes use VPC, least privilege, secret management, TLS, and auditing; no public exposure just to fix timeouts.
- [ ] RPO/RTO approved and **backup/restore/reindex drills tested**, not just replication.
- [ ] Dashboards and alerts cover cache miss storms, Mongo slow queries, wide-table hotspots, shard health, and indexing lag.
- [ ] Bounded retries, circuit breakers, timeouts, backpressure, and degradation are in place when a datastore fails.
- [ ] Verified **cost per 1 million transactions**, replication/index copies, network, CDC, logging, and retention.
- [ ] Unnecessary lab/PoC resources cleaned up properly, with owners and budget alerts configured.

## 21. Official Reference Documentation

The Alibaba Cloud sources below were verified against information published through **11/2026**. Re-check **region, edition, version, compatibility, limits, and pricing** in your account before configuring production.

### Tair and Redis-Compatible Cache

- [Tair — What is Tair (Redis OSS-compatible)?](https://www.alibabacloud.com/help/en/redis/product-overview/what-is-apsaradb-for-redis) — Redis compatibility and editions.
- [Tair — Product selection guide](https://www.alibabacloud.com/help/en/redis/product-overview/select-an-apsaradb-for-redis-instance/) — DRAM, NVM, ESSD, HA, and cost trade-offs.
- [Tair — Configure IP whitelist](https://www.alibabacloud.com/help/en/redis/user-guide/configure-whitelists) — default deny, source IP, and SG association.
- [Tair — Enable TLS encryption](https://www.alibabacloud.com/help/en/redis/user-guide/enable-tls-encryption) — edition/version support, certificates, and restart caveats.
- [Tair — Authentication methods](https://www.alibabacloud.com/help/en/redis/user-guide/logon-methods) — password-only, username/password, and VPC password-free.
- [Tair — Redis 4.0 EOS](https://www.alibabacloud.com/help/en/redis/product-overview/end-of-full-support-for-redis-4-0) — end of service on 25/09/2026.

### MongoDB Document Store

- [ApsaraDB for MongoDB — Features and capabilities](https://www.alibabacloud.com/help/en/mongodb/product-overview/functions-and-features) — standalone, replica set, sharding, HA, and security.
- [ApsaraDB for MongoDB — Sharded cluster instances](https://www.alibabacloud.com/help/en/mongodb/product-overview/sharded-cluster-instances) — mongos, shards, config server.
- [ApsaraDB for MongoDB — Product architecture](https://www.alibabacloud.com/help/en/mongodb/product-overview/architecture/) — backup/HA/monitoring services.
- [ApsaraDB for MongoDB — Change streams best practices](https://www.alibabacloud.com/help/en/mongodb/use-cases/change-stream-introduction-and-best-practices) — CDC and resume mechanisms.

### Tablestore and Lindorm Wide-Column

- [Tablestore — Wide Column Model](https://www.alibabacloud.com/help/en/tablestore/overview-of-widecolumn/) — row/column/time, primary keys, TTL.
- [Tablestore — Secondary and search index selection](https://www.alibabacloud.com/help/en/tablestore/use-cases/index-selection-best-practices) — local/global consistency and query coverage.
- [Tablestore — Search Index overview](https://www.alibabacloud.com/help/en/tablestore/table-store-service/search-index-introduction-of-tablestore/) — inverted index, query/aggregation/geo.
- [Tablestore — Choose SQL query method](https://www.alibabacloud.com/help/en/tablestore/select-a-query-method-when-i-use-sql-to-query-data) — strong/eventual mapping and index routing.
- [Tablestore — Authorization management](https://www.alibabacloud.com/help/en/tablestore/table-store-service/access-control-of-tablestore/) — RAM, Control Policy, Network ACL, Instance Policy.
- [Lindorm — What is Lindorm?](https://www.alibabacloud.com/help/en/lindorm/product-overview/product-introduction-overview) — multi-model architecture, compatible APIs.
- [Lindorm — Engines and selection](https://www.alibabacloud.com/help/en/lindorm/product-overview/select-data-engines) — wide-table, time-series, search, streaming.
- [Lindorm — Architecture](https://www.alibabacloud.com/help/en/lindorm/product-overview/architecture) — LindormTable partitioning, replicas, and storage.

### Search, Derived Data, and Recovery

- [Alibaba Cloud Elasticsearch — Product overview](https://www.alibabacloud.com/help/en/es/product-overview/what-is-alibaba-cloud-elasticsearch) — Lucene/Elastic Stack and use cases.
- [Alibaba Cloud Elasticsearch — High availability](https://www.alibabacloud.com/help/en/es/product-overview/high-availability) — replication, zones, backup.
- [Alibaba Cloud Elasticsearch — Access control](https://www.alibabacloud.com/help/en/es/security-and-compliance/access-control-methods-for-elasticsearch-clusters) — VPC/whitelist, authentication, X-Pack RBAC.
- [Alibaba Cloud Elasticsearch — Snapshot backup and restore](https://www.alibabacloud.com/help/en/es/user-guide/create-automatic-snapshots-and-restore-data-from-automatic-snapshots) — backup/retention limits.
- [Alibaba Cloud OpenSearch — Product introduction](https://www.alibabacloud.com/help/en/open-search/what-is-opensearch-2) — industry search, retrieval, vector/AI editions.
- [Data Transmission Service — Supported databases](https://www.alibabacloud.com/help/en/dts/product-overview/supported-databases/) — supported source/destination pairs.
- [Data Transmission Service — Synchronization scenarios](https://www.alibabacloud.com/help/en/dts/user-guide/data-synchronization-scenarios) — full + incremental sync, migration, and CDC.
