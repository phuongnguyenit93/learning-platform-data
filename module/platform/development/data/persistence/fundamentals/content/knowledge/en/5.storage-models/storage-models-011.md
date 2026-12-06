# Comparing Models by Queries, Transactions, and Data Structure

## 1. The Storage Model Selection Problem

When building a Java application, developers often start with classes like `Order`, `Customer`, `Cart`, and `Payment` and ask whether to use SQL, a document database, a key–value store, or another technology. However, **object shape alone is not enough to choose a storage model**.

Suppose an e-commerce system must handle the following operations:

- Create an order with line items and reserve inventory atomically.
- Look up an order by ID; list a customer's orders over time.
- Serve shopping carts and login sessions with short lifetimes.
- Search products by typo-tolerant keywords and facets.
- Recommend users or products based on multi-hop relationships.
- Store millions of time-stamped telemetry measurements.
- Aggregate revenue by day, category, and region.
- Store product images and PDF invoices.

These operations differ in **query patterns**, **transaction requirements**, **data relationships**, **freshness**, **scale**, and **lifecycle**. A single model may satisfy several or many needs, yet rarely optimizes every scenario at the same cost.

This lesson **compares storage models along three primary axes** and applies them to designing Java persistence boundaries:

1. **Queries:** Is data looked up by key, filtered by attributes, joined, traversed across relationships, queried as time series, searched full-text, or analytically aggregated?
2. **Transactions:** Which data must succeed or roll back together? Do updates need atomicity across multiple records, partitions, or systems?
3. **Data structure:** Is the data best expressed as tables/rows, documents, key–value pairs, partitioned column groups, vertices/edges, time series, analytical columns, or blobs?

Beyond those three axes, you must still evaluate **durability, isolation, concurrency, security, backups, schema evolution, performance, and operability**. Those factors determine whether a technical choice holds up in production.

## 2. Distinguishing Data Model, DBMS, and Physical Layout

A **storage/data model** is how data is conceptualized and structured for operations. A **DBMS** is the software implementing query, write, protection, and operational features. **Physical design** covers indexes, partitioning, replication, compression, and concrete tuning.

For example:

- PostgreSQL is a relational DBMS, yet also supports `JSONB`, full-text indexes, and time-series extensions.
- A document DBMS may support multi-document transactions; that does not turn every operation across documents into a transaction by default.
- Search engines typically store data in *inverted indexes* for filtering and ranking, without replacing the transactional source of truth for orders.
- Cassandra-style "wide-column" and OLAP "columnar analytics" both mention columns, yet serve **different goals and access patterns**.

Thus, there is no rule that "NoSQL = no transactions" or "SQL = does not scale". Real capabilities always depend on the **specific DBMS, version, topology, configuration, and access pattern**.

### 2.1. OLTP vs. OLAP

| Characteristic | OLTP — Transaction Processing | OLAP — Analytical Processing |
|---|---|---|
| Primary workload | Many small operations reading/writing specific records | Scanning, filtering, and aggregating large datasets |
| Typical requirements | Accurate orders, non-negative stock, fast commits | Multi-dimensional revenue reports, trend comparisons |
| Queries | By ID, indexes, bounded joins | `GROUP BY`, aggregations, large-scale joins |
| Updates | Frequent, requiring concurrency control | Typically batch/stream ingestion, specialized update mechanics |
| Common structures | Rows and relations, document aggregates | Columnar layouts, fact and dimension tables |

A single system can use SQL for both OLTP and OLAP. However, running long analytical scans on the same resources serving live transactions can cause CPU, I/O, and memory contention; measure load and consider isolating workloads.

## 3. Comparison Table of Common Models

The notes below describe **typical characteristics**, not uniform guarantees across every product in a category.

| Model | Suitable Queries | Characteristic Structure | Favorable Transaction Scope | Watchouts |
|---|---|---|---|---|
| **Relational** | Key lookups, filters, joins, aggregations, conditional updates | Tables, rows, columns, keys, relations | Multiple rows/tables in one DB transaction | Schemas, indexes, and joins must match workload |
| **Document** | Reading/writing whole aggregates, filtering nested attributes | JSON/BSON-like documents, collections | Single-document ops are simple; multi-document depends on DBMS | Data duplication, cross-document updates, oversized documents |
| **Key–value** | `GET/SET` by key, TTL, counters, fast lookups | Key → value or small structure | Single-key ops or engine-atomic commands | Arbitrary queries, relationships, and durability need scrutiny |
| **Wide-column / partition-oriented** | Known queries by partition key and clustering order | Partitioned rows, clustering keys, column groups | Typically narrow-scope ops; batches/LWT depend on engine | Hot partitions, off-key queries, consistency trade-offs |
| **Graph** | Multi-hop traversals, path finding, many-to-many links | Vertices, edges, properties | Graph mutations per engine transaction support | Full scans, supernodes, traversal cost |
| **Time-series** | By device/source and time window; rollups | Timestamp + tags + measurements | Series ingestion per engine mechanics | High cardinality, late data, retention |
| **Search index** | Full-text, relevance ranking, autocomplete, faceting | Inverted indexes and searchable docs | Index updates have distinct semantics | Sync lag and divergence from transactional source |
| **Columnar / analytical** | Column scans, large-scale aggregations and analytics | Columnar blocks, partitions, fact/dimension tables | Optimized for ingest/analytics; transactional writes vary by engine | Not suited by default for instant order mutations |
| **Object/blob storage** | Read/write files by object key, stream large content | Bucket, object key, bytes, metadata | Single-object API ops; no shared ACID tx with DB | Access control, versioning, cleanup, metadata consistency |

**How to read this table:** "Suitable" means structure and access patterns align with the model—not that one engine is always faster than another. A well-indexed relational DB handles key lookups very fast; a well-indexed document DB can handle complex filters too.

## 4. Comparing by Queries: From Business Questions to Access Paths

To pick a store, start with **the most important queries**, not just how objects look in Java.

| Question | Desired Access Path | Models Worth Considering |
|---|---|---|
| Find order `ORD-123` | Primary key | Relational, document, key–value |
| List customer's 20 newest orders | Filter `customer_id`, sort `created_at` | Relational with composite index; indexed document; wide-column modeled by customer |
| Find all orders with SKU X in 30 days | Join or SKU/date index | Relational, materialized read model |
| Fetch active shopping cart by session | Key lookup, TTL | Key–value or DB with appropriate TTL |
| Search "tai nghe khong day" matching product titles | Full-text/tokenization/relevance | Search engine or suitable full-text feature |
| Find friends-of-friends linked to account owner | Multi-hop traversal | Graph, or SQL recursive query if scale/complexity fits |
| Fetch device temperatures over 24 hours | Filter `device_id` + time range, rollup | Time-series or time-partitioned/indexed table |
| Total revenue by day, category, and region | Scan/aggregate many rows | Columnar analytics, warehouse, or relational at modest scale |
| Download invoice PDF | Look up object key then stream bytes | Object storage; metadata in database |

### 4.1. Specify Access Patterns Beyond Feature Names

"We have an orders page" is too vague for index design. Specify:

- Which columns do queries filter on?
- Are sorting, pagination, row limits, or joins involved?
- How many records are read/written per second?
- How much does data grow per day?
- Is read-after-write visibility required immediately?
- Is tenant/user authorization enforced?
- What are target p95/p99 latencies and query frequencies?

Example query by customer and time:

```sql
SELECT id, status, created_at
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

An index to consider:

```sql
CREATE INDEX ix_orders_customer_created
ON orders (customer_id, created_at DESC, id DESC);
```

Indexes must match query plans and real data. Simply asking "should orders use NoSQL or SQL?" skips the core question: **which access paths must be supported?**

### 4.2. Never Extrapolate One Access Path to All Needs

A store optimized to fetch a document by `id` may struggle when filtering across seven arbitrary fields, joining another table, and grouping by month. Conversely, an indexed relational DB may not be ideal for very deep social graph traversals.

When conflicting query styles hit the same data, keep the **authoritative source** in one model and build **derived read models/indexes** in another. Manage sync lag and rebuild paths rather than creating multiple independent sources of truth.

## 5. Relational Model: Preferred When Invariants Span Multiple Records

In an RDBMS, data lives in tables, rows, and key-linked relations. SQL provides conditional queries, joins, aggregations, constraints, and transactions per DBMS capabilities.

### 5.1. Order and Inventory Example

```sql
CREATE TABLE stock (
    sku TEXT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('NEW', 'CONFIRMED', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE order_lines (
    order_id UUID NOT NULL REFERENCES orders(id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    sku TEXT NOT NULL REFERENCES stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Key characteristics:

- `PRIMARY KEY` identifies rows.
- `FOREIGN KEY` maintains links between orders and lines.
- `CHECK` guards positive quantities and non-negative inventory.
- Transactions let creating an order, adding lines, and reserving stock execute all-or-nothing in a single transactional source.
- SQL supports joins, customer filtering, revenue sums, and more.

### 5.2. A Conditional Write

```sql
UPDATE stock
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
```

Proceed only when **one row** is affected. In PostgreSQL, row-level concurrency on `UPDATE` coordinates competing writers so the predicate is evaluated properly under the active isolation level.

Updating stock, inserting the order, and inserting lines must share **the same transaction** when business logic demands all-or-nothing execution. Using SQL statements separately does not put them in one transaction: JDBC must manage `Connection` and `autoCommit`; frameworks need properly scoped transaction managers.

### 5.3. When Relational Fits

- Rich relationships and joined queries.
- Invariants spanning multiple rows/tables.
- Strict concurrency control, locking, constraints, and transactions.
- Evolving ad hoc operational queries needing flexible SQL.
- Structured operational reporting.

**Trade-offs to weigh:** at extreme scale or multi-region distribution, replication, partitioning, and distributed transactions carry overhead. Do not assume one DB handles every query and volume; measure load, tune indexes/schemas, and add read replicas or separate analytical stores when warranted.

## 6. Document Model: Grouping Data Read and Written Together

Document databases store potentially nested documents, often JSON/BSON-like. The central idea is defining **aggregate boundaries**: which fields and collections are typically read, validated, and updated together?

Example order document:

```json
{
  "_id": "ORD-123",
  "customerId": "CUS-9",
  "status": "NEW",
  "createdAt": "2026-04-10T09:30:00Z",
  "lines": [
    {"lineNo": 1, "sku": "BOOK-01", "quantity": 2, "unitPrice": "19.90"},
    {"lineNo": 2, "sku": "PEN-02", "quantity": 1, "unitPrice": "4.50"}
  ]
}
```

When screens mostly fetch **an entire order's details** by ID, document layout eliminates application-level joins.

However, if `BOOK-01` stock sits in a shared document across all orders, updating an order and updating stock touch **multiple documents**. Single-document atomicity does not commit two documents together unless multi-document transactions are supported and configured.

### 6.1. Embedded or Referenced?

| Structure | Consider When | Risks |
|---|---|---|
| **Embed** order lines in order | Lines belong strictly to one order, are read together, and have bounded count | Document growth; cross-order SKU queries need suitable indexes/strategies |
| **Reference** customer from order | Customers exist independently and are referenced by many orders | Fetching requires extra queries, engine-supported lookups, or app joins |
| **Embed** shipping address at order time | Need a historical snapshot even if customer moves | Duplicated data; must define update and retention rules |
| **Reference** product catalog | Current price/name managed centrally | Reading current catalog must never alter historical order prices |

**Denormalization** serves read patterns well, provided you track which fields are historical snapshots and which sync from an authoritative source.

### 6.2. Transactions in Document Databases

Many document DBs support atomic single-document operations and some provide multi-document transactions. Capabilities, limits, isolation, overhead, and topology rules **vary by product**. Never claim "document databases lack ACID", nor assume a `save(document)` call covers unrelated documents.

When invariants like "total reserved <= available stock" span multiple documents, check whether the engine offers conditional updates, transactions, or quota allocation primitives. Checking quantities in Java objects and saving two separate documents does not stop races.

## 7. Key–Value: Key-Based Access and Short-Lived Data

Key–value stores map `key → value`. Values may be strings, bytes, or engine-native structures like hashes, lists, or sets.

Example temporary cart:

```text
Key:   cart:user-42
Value: {"items":[{"sku":"BOOK-01","quantity":2}]}
TTL:   1800 seconds
```

In a Redis-like store:

```text
SET cart:user-42 "{\"items\":[{\"sku\":\"BOOK-01\",\"quantity\":2}]}" EX 1800
GET cart:user-42
```

These commands illustrate storing JSON under a key. TTL defines retention inside that store, not a system-wide deletion policy.

### 7.1. Strengths

- Fast lookups when the exact key is known.
- Ideal for caches, sessions, rate limits, short-lived tokens, and ephemeral state.
- Some engines support atomic counter increments or data-structure mutations.
- Offloads repetitive read traffic from primary databases.

### 7.2. Known Limitations

- With only `cart:user-42`, queries like "all carts holding product X" are unnatural without extra indexes/structures.
- Survival across restarts depends on persistence/snapshot/log configuration.
- Atomicity on **one key** does not imply multi-key or cross-system transactions.
- Caches can evict entries, expire TTLs, or go stale; never rely on them as the sole guardian of financial/stock invariants.

For instance, reading `stock:BOOK-01 = 1` from cache and letting two orders proceed causes overselling unless guarded by a conditional write at the authoritative source.

## 8. Wide-Column / Partition-Oriented: Designing Tables from Queries and Partition Keys

Cassandra-style wide-column systems organize data so the **partition key** determines the data group and **clustering keys** order rows inside each partition. The model encourages designing tables around **known query paths**.

Suppose an app reads a customer's recent events for a day. Illustrative CQL:

```sql
CREATE TABLE order_events_by_customer_day (
    customer_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id timeuuid,
    event_type text,
    order_id uuid,
    PRIMARY KEY ((customer_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

Primary query:

```sql
SELECT occurred_at, event_id, event_type, order_id
FROM order_events_by_customer_day
WHERE customer_id = :customer_id
  AND event_day = :event_day
LIMIT 50;
```

This syntax is Cassandra/CQL, **not PostgreSQL SQL**. Because the query supplies both `customer_id` and `event_day`, it hits a single targeted partition instead of scanning the cluster.

### 8.1. Questions You Must Answer

- If one customer emits millions of events per day, will a partition grow too large or hot?
- To query by `order_id` instead of customer/day, do you need another query table or access path?
- Do you need arbitrary joins or strong cross-partition transactions?
- What write/read semantics, conditional writes, consistency levels, and conflict-resolution rules apply?
- How do replica lag and late-arriving records affect timelines?

This model handles high write volume and key-scoped queries well, yet **does not replace transactional databases** where financial invariants span multiple records. Some engines provide conditional mutations or transactions with specific scope/latency trade-offs; inspect exact guarantees.

### 8.2. Wide-Column Is Not Columnar OLAP

A partition-keyed wide-column store has different goals from analytical stores packing **values per column** contiguously for scanning and compression. Both share the word "column", yet differ by workload: fetching 50 events for one customer vs. summing across billions of events.

## 9. Graph: Representing and Querying Multi-Hop Relationships

The graph model uses **vertices (nodes)**, **edges (relationships)**, and properties. It fits when core questions ask **how objects connect across multiple hops**.

Social network example:

```text
(User A)-[:FOLLOWS]->(User B)
(User B)-[:FOLLOWS]->(User C)
(User A)-[:LIKES]->(Product P)
```

Illustrative Cypher query recommending users followed by friends:

```cypher
MATCH (u:User {id: $userId})-[:FOLLOWS]->(friend:User)
      -[:FOLLOWS]->(candidate:User)
WHERE candidate <> u
  AND NOT (u)-[:FOLLOWS]->(candidate)
RETURN candidate.id AS userId, count(DISTINCT friend) AS mutualCount
ORDER BY mutualCount DESC
LIMIT 20;
```

SQL can represent links with join tables and recursive queries too. Graphs become compelling when **multi-hop traversals, flexible link structures, and path results** sit at the product's core.

### 9.1. Graphs Do Not Eliminate Consistency Concerns

- Every edge creation/deletion needs authorization and integrity checks.
- Some graph DBs offer ACID transactions; others provide different scopes and guarantees.
- Traversing vertices with massive edge counts (*supernodes*) can degrade performance severely.
- For massive revenue rollups, columnar models beat graph traversals.
- If a graph is populated from orders in another DB, build sync pipelines handling dropped/duplicate events and full rebuilds.

Choose graph databases when **relationships are the primary query target**, not merely because data contains foreign keys.

## 10. Time-Series: Time-Ordered Queries with High Ingest and Retention

Time-series data typically comprises:

- **Timestamp**: when an event occurred or was observed.
- **Tags/Dimensions**: source, device, tenant, region, metric type.
- **Measurements/Fields**: numeric values, metrics, status flags.

Example:

```text
device_id = sensor-17
recorded_at = 2026-04-10T09:30:00Z
temperature_c = 23.8
site = warehouse-a
```

Illustrative SQL table:

```sql
CREATE TABLE sensor_readings (
    device_id TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL,
    temperature_c NUMERIC(6, 2) NOT NULL,
    site TEXT NOT NULL,
    PRIMARY KEY (device_id, recorded_at)
);

SELECT date_trunc('hour', recorded_at) AS hour_bucket,
       AVG(temperature_c) AS avg_temperature
FROM sensor_readings
WHERE device_id = :device_id
  AND recorded_at >= :from_time
  AND recorded_at < :to_time
GROUP BY hour_bucket
ORDER BY hour_bucket;
```

This PostgreSQL SQL illustrates the temporal model; specialized time-series engines or extensions add automatic time-chunking, compression, continuous aggregates, and retention policies.

### 10.1. Requirements That Shape Time-Series Models

- Frequent, mostly time-ordered writes, with occasional **late-arriving** data.
- Queries scoped by time window and device/source.
- Minute/hour/day rollups; keeping raw samples shorter than rollups.
- Explicit retention and downsampling policies.
- Cardinality control: putting random per-request IDs into tags explodes series counts and index bloat.
- Idempotency for retried readings and collision rules for identical timestamps.

Not all data containing `created_at` needs a time-series database. If orders are mostly accessed by ID, a timestamp column on a relational table suffices.

## 11. Search Index: Keyword Lookup and Relevance Ranking

Full-text search solves a different class of questions from exact lookups:

- Tokenization, case folding, and diacritic normalization.
- Multi-term, prefix, and typo-tolerant matching.
- Relevance-ranked results.
- Filtering, faceting, and autocomplete.

A product titled "Tai nghe chống ồn không dây" may need to appear when a shopper searches "tai nghe bluetooth"; `WHERE name = ?` handles this poorly. Search engines or DB full-text features fit much better.

**Search indexes are typically derived read replicas**, not authoritative transactional sources for stock, payments, or permissions.

### 11.1. Freshness Is Part of the Contract

Suppose the primary DB commits a price change, and a worker emits an index-update event. Briefly, search results show the old price. To prevent charging wrong prices, the checkout API must validate price and stock against the authoritative source at order time rather than trusting search hits blindly.

Search queries can return IDs and summaries, after which the app fetches authoritative fields per freshness rules. Enforce authorization carefully; filtering results only after retrieval wastes work and risks leaking metadata if misimplemented.

### 11.2. Safe Synchronization

Use outbox/events or change data capture (CDC) to update indexes. Workers must handle duplicate and out-of-order events using **versions or authoritative reads**, and support **full reindexing from source** if an index corrupts or engines change.

Never write "update DB then call search API" assuming two systems commit atomically. Crashing between DB commit and search call drops the update unless a durable replay mechanism exists.

## 12. Columnar Analytics: Optimizing Large-Volume Aggregations

Columnar analytical stores excel when queries read a few columns across vast row counts, such as:

```sql
SELECT date_trunc('day', created_at) AS order_day,
       region,
       SUM(total_amount) AS revenue
FROM order_fact
WHERE created_at >= :start_time
  AND created_at < :end_time
GROUP BY order_day, region
ORDER BY order_day, region;
```

In an OLAP warehouse, transactional events load into fact/dimension tables. Columnar layout scans only needed columns and compresses homogeneous data well, depending on engine and schema.

However, analytical stores may **lag updates**, follow batch refresh schedules, and should never decide whether a live customer order is valid.

### 12.1. Choosing by Query Profile

- **OLTP:** "What is order `ORD-123`'s current status? Can we decrement stock by 2?"
- **OLAP:** "What was the cancellation rate by region, week, and category over the past 12 months?"

These questions differ in scan volume and real-time correctness needs. Once analytical scans hurt transactional latency, offload aggregations to a columnar store with reliable ingestion, mutation/delete handling, and documented data lag.

## 13. Object Storage: Large Content and Metadata

Images, videos, PDFs, exports, and archives typically belong in object/blob storage accessed by key.

Example:

```text
Object key: invoices/2026/04/ORD-123.pdf
Content type: application/pdf
Size: 182744 bytes
Checksum: ...
```

A relational DB can store metadata:

```sql
CREATE TABLE invoice_files (
    invoice_id UUID PRIMARY KEY,
    order_id UUID NOT NULL REFERENCES orders(id),
    object_key TEXT NOT NULL UNIQUE,
    content_type TEXT NOT NULL,
    checksum TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

**Core challenge:** databases and object stores lack a shared ACID transaction. Uploading the file and failing to insert metadata leaves an orphaned object. Inserting metadata first and failing upload leaves a broken pointer.

A clean workflow:

1. Create a request and `PENDING_UPLOAD` row in the DB.
2. Upload the object under a stable key/ID with checksums and access policies.
3. Verify the object exists and is valid.
4. Commit `AVAILABLE` status in the DB.
5. Run cleanup jobs for orphaned objects/metadata and safe retries.

Design around the store's actual API and consistency model. Also cover download authz, signed URLs, encryption, retention, versioning, and backups. Knowing an object key does not grant permission to access it.

## 14. Concrete Comparison: One System, Multiple Data Shapes

Divide responsibilities into **authoritative sources of truth** and **derived read models**:

| Data / Feature | Candidate Model | Role | Rationale |
|---|---|---|---|
| Orders, order lines, sellable stock | Relational | Authoritative write source | Constraints, multi-row/table transactions, lookups, and joins |
| Ephemeral carts, sessions | Key–value with TTL | Ephemeral state / cache | Key lookup, explicit expiration |
| Product catalog with category-varying attributes | Document or relational + JSONB | Catalog source, invariant-dependent | Flexible aggregates and attribute queries |
| Catalog search | Search index | Read replica | Tokenization, ranking, faceting |
| Network-based product recommendations | Graph when traversal dominates | Read model / graph feature | Multi-hop traversal |
| Device metrics / log measurements | Time-series | Temporal source or analytics | High ingest, time ranges, rollups, retention |
| Long-term revenue rollups | Columnar analytics | Derived data | Multi-dimensional scans and aggregations |
| Product images, PDF invoices | Object storage + metadata DB | Durable file source | Large binary storage and distribution |

This is **one reference design**, not a mandatory blueprint. Small apps can serve catalogs, basic full-text search, and reporting from PostgreSQL initially. Add extra engines only when **query patterns, scale, SLAs, or operating costs** prove benefits outweigh sync and maintenance complexity.

### 14.1. Why Not Have Two Simultaneous Sources of Truth?

Writing `stock.available` independently to PostgreSQL and a document store causes divergence if one succeeds, one fails, or events arrive out of order. Allowing both to approve sales breaks inventory invariants.

Specify clearly:

- Which store **owns decisions and commits** for each change.
- Which stores merely **reflect** state to speed up reads.
- Maximum tolerable sync lag per replica.
- Rebuild steps when a replica drifts or is lost.
- Whether to reject requests when the authoritative store is unavailable.

## 15. Transaction Boundaries When Combining Models

A PostgreSQL transaction does not span Redis, a search engine, object storage, or a message broker. When updating an order and publishing an event must commit together, use a **transactional outbox**:

```sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE id = :order_id AND status = 'NEW';

-- Must verify affected row count equals 1.
INSERT INTO outbox_events
    (event_id, aggregate_id, event_type, payload)
VALUES
    (:event_id, :order_id, 'OrderConfirmed', :payload_json);

COMMIT;
```

This sketch assumes `outbox_events` exists and parameters are valid. Real code rolls back or returns an idempotent result if `UPDATE` affects != 1, and guards stock/payment invariants within the same transaction when needed.

After commit, a worker reads the outbox, publishes events, and updates search, caches, or analytics:

```mermaid
flowchart LR
    C["Java service"]
    subgraph T["Primary DB Transaction"]
        DB[("Orders + Stock")]
        OUT[("Outbox")]
        DB --> OUT
    end
    P["Publisher / CDC"]
    B["Broker / log"]
    SEARCH[("Search index")]
    CACHE[("Cache / read model")]
    OLAP[("Analytics store")]

    C --> T
    OUT --> P --> B
    B --> SEARCH
    B --> CACHE
    B --> OLAP
```

The guarantee is that **business state mutation and event-publish intent** commit atomically together. Downstream updates happen asynchronously and can be retried.

### 15.1. Failures to Plan For

| Failure Point | Consequence | Handling |
|---|---|---|
| Before DB commit | Transaction rolls back | Never acknowledge success prior to commit |
| After DB commit, before publisher reads | Read model stale | Event remains in outbox for worker retry |
| After broker receives event, before worker marks sent | Event published twice | Idempotent consumer keyed by `event_id` or version |
| Out-of-order events | Read model overwrites newer state with older | Version/order checks, fetch from source, or rebuild |
| Search/index corrupted | Search fails or shows stale data | Reindex from authoritative source; monitor lag |
| Cache TTL expires | Cache miss, higher DB load | Rate limiting, TTL jitter/single-flight, load monitoring |
| DB commit timeout | Client unsure if commit succeeded | Query/idempotency; never blindly issue a new command |

Distributed systems do not achieve "exactly once" across all stores from an outbox alone. Design **at-least-once delivery** with idempotent consumers, or use equivalent guarantees only where a specific product truly provides them.

### 15.2. Consistency vs. Availability Trade-Offs During Network Partitions

When distributed nodes lose connectivity, the system must choose between continuing to serve operations or rejecting them to preserve promised consistency semantics.

In the CAP theorem, *consistency* refers to **linearizability of read/write behavior**, not ACID Consistency. CAP does not mean systems permanently pick "two out of three" in normal operation; trade-offs bite during a **network partition**.

For instance, an inventory reservation service should reject writes when it cannot verify authoritative stock rather than letting two partitioned zones oversell the last item. A content feed might tolerate stale reads to remain available.

Never infer consistency/availability properties across broad labels like "SQL", "NoSQL", or "document" without knowing topology, quorum settings, and product configuration.

## 16. Java: Organizing Persistence by Contracts Rather Than One Generic API

When an app spans multiple models, repositories should express **the real work and guarantees** of each data store.

Authoritative order read/write contract:

```java
import java.util.List;
import java.util.Optional;
import java.util.UUID;

record OrderSummary(UUID id, String status) {}
record CustomerOrdersQuery(UUID customerId, int limit, String cursor) {}

interface OrderStore {
    Optional<OrderSummary> findById(UUID orderId);
    List<OrderSummary> listByCustomer(CustomerOrdersQuery query);

    // Confirming an order must guard invariants in the source transaction.
    boolean confirmIfNew(UUID orderId, UUID commandId);
}
```

Search interface with a different contract:

```java
record ProductHit(String productId, String title, double relevanceScore) {}

interface ProductSearch {
    List<ProductHit> search(String query, int limit);

    // Index may lag behind catalog source.
    // Never use relevanceScore for business decisions.
}
```

Ephemeral cache contract:

```java
import java.time.Duration;
import java.util.Optional;

interface SessionCache {
    Optional<byte[]> get(String sessionKey);
    void put(String sessionKey, byte[] data, Duration ttl);
    void invalidate(String sessionKey);
}
```

Crucially, **never assume all three interfaces share identical transactions, durability, or freshness**. Order-placement services must use the authoritative store; search and cache optimize reads under their own contracts.

### 16.1. When to Decouple Domain and Storage

Java entities, DTOs, documents, keys, and SQL rows do not have to map one-to-one.

A domain `Order` might persist across `orders` and `order_lines`, render via a JSON DTO, index as a search document, and export as multiple OLAP rows. Each representation serves a distinct role. Define mappers and events explicitly to avoid leaking internal fields or corrupting monetary/status semantics.

### 16.2. Beware the "Generic CRUD Repository"

An abstraction offering only `save(Object)` and `findById` hides vital differences:

- Cache `save` writes temporarily with an expiring TTL.
- ORM `save` may only flush inside an uncommitted transaction.
- Object-store `save` might upload bytes while DB metadata remains unconfirmed.
- Search-index `save` may not become searchable immediately.
- Document-store `save` may be atomic for one document while leaving others untouched.

Good abstractions tell callers **when an action succeeds** and **what guarantees accompany it**. For sensitive business operations, explicit methods like `reserveStockIfAvailable` beat a vague `save(stock)`.

## 17. Comparing by Non-Functional Criteria

Even when two models answer the same queries, compare operational characteristics.

| Criterion | Questions to Verify |
|---|---|
| **Correctness & isolation** | Do constraints and transactions span the invariant scope? How are lost updates/write skew prevented? |
| **Durability** | What does commit acknowledgement guarantee? How are WAL/snapshots/replication/quorums configured? |
| **Latency** | What are p95/p99 latencies of core queries under real load and concurrency? |
| **Throughput** | How many successful requests/sec before locks/CPU/IO/network saturate? |
| **Data scaling** | Does data scale by tenant, key, event, timestamp, or links? Are hot partitions/supernodes possible? |
| **Availability** | When a node/zone fails or networks partition, which operations stay available? |
| **Schema evolution** | How are fields/indexes added or altered, migrated, and read across legacy records? |
| **Security** | How are tenant/row/doc/object authz, encryption, audits, and secrets enforced? |
| **Backup/restore** | Are RPO/RTO proven in drills? Does restore require multi-version replay/migration? |
| **Operational cost** | Engine count, team expertise, monitoring, on-call burden, upgrades, licensing, and storage duplication? |

"More specialized engines" is not a virtue by itself. Each new engine adds failure modes, credentials, backups, monitoring, migrations, and another synchronization pipeline.

### 17.1. Be Careful with Benchmarks

Benchmarks only matter when comparing identical **workloads and guarantees**:

- Same record count, sizes, and key distribution.
- Same read/write ratio, selectivity, and join/traversal depth.
- Same concurrency and network latency.
- Same consistency, durability, and acceptable data-loss bounds.
- Same warm/cold cache, indexing, and compaction handling.
- Report **successful** throughput alongside p95/p99 latency and error rates.

Comparing an asynchronous-write database against one waiting for durable WAL/quorum commits by latency alone produces misleading conclusions.

## 18. Model Selection Workflow in a Java Project

### Step 1 — List Entities and Authoritative Data

For orders, decide where decisions happen—for instance, PostgreSQL for order state, stock, and payments; catalog might live in the same DB or a dedicated source depending on rules.

### Step 2 — Write Out Key Queries and Frequencies

Do not stop at entity lists. Write 5–10 concrete queries with filters, sorts, pagination, SLAs, and data sizes.

### Step 3 — State Invariants and Transaction Scopes

Examples:

- No negative stock.
- Each `request_id` takes effect at most once.
- Confirmed orders must contain valid line items.
- Monetary entries cannot duplicate or imbalance ledgers.

If an invariant spans tables, prefer a single transactional source that enforces it cleanly. If it spans independent systems, design state machines, sagas, or reconciled coordination.

### Step 4 — Pick the Authoritative Model Before Read Models

Start with what protects business correctness. Add search, cache, graph, or OLAP only when concrete queries prove the need. Derived stores must have update and rebuild paths.

### Step 5 — Design Keys, Schemas, and Indexes Around Queries

- Relational: primary/foreign keys, constraints, composite indexes, isolation.
- Document: aggregate boundaries, embed vs. reference, field indexes.
- Key–value: key naming, TTLs, size caps, eviction rules.
- Wide-column: partition/clustering keys, partition bounds, query-first design.
- Graph: edge types, direction, traversal depth, supernodes.
- Time-series: timestamps, tag cardinality, partitions/rollups/retention.
- Search: field mappings, analyzers, filters, reindexing.
- Columnar: facts/dimensions, partitions, ingestion and freshness.

### Step 6 — Test Against Failures and Concurrency

Simulate mid-write rollbacks, commit-timeout retries, concurrent writers, duplicate events, replica lag, stale caches, search lag, and backup restores.

### Step 7 — Measure Load and Operations Before Expanding

If a relational DB meets latency, throughput, correctness, and operational simplicity goals, it may be the right choice. When benchmarks expose bottlenecks in full-text search, analytics, or traversals, consider adding specialized models with clear boundaries.

## 19. Practice Scenarios

### Exercise A — Choosing an Authoritative Order Store

A service must:

1. Create an order with multiple line items.
2. Decrement inventory.
3. Prevent overselling.
4. Return the created order immediately.
5. Emit an event to an email service.

Select the primary storage model, define invariants and transaction boundaries, and propose an event-emission path that avoids lost updates if the service crashes midway.

### Exercise B — Polymorphic Attribute Catalog

A catalog holds books, apparel, and phones. Each category has distinct attributes; users search by name and filter by price, brand, and specs.

Compare:

- Relational tables with shared columns and attribute tables.
- `JSONB` columns or documents per product type.
- A search index for keyword queries and faceting.

Specify the authoritative write path, needed indexes, and how to prevent stale search prices during checkout.

### Exercise C — Per-Device Events

One million devices send temperature readings every minute. Users query a device's 24-hour chart and regional hourly averages.

Choose the model/partition key, retention, and rollup policies; explain the impact of late or duplicate readings. Analyze why tagging each reading with a unique `request_id` causes excessive cardinality.

### Exercise D — Multi-Hop Relationship Queries

A recruiting app finds candidates referred through multi-hop connections. Contrast relational join tables + SQL against a graph with `KNOWS`/`REFERRED` edges. When does a graph help, and when do traversals turn expensive?

### Exercise E — Separating Reporting from OLTP

A system handles high transactions/sec while end-of-day revenue reports scan hundreds of millions of rows, spiking API p99 latency.

Propose a pipeline feeding an analytical store without losing events, handling order updates/cancellations, and surfacing data lag on dashboards.

### Exercise F — Multi-Model Recovery

PostgreSQL is restored from backup while the search index and Redis still hold pre-crash data. How does the system determine true state?

Describe choosing the authoritative source, invalidating/rebuilding caches, reindexing search, handling already-emitted events, and reconciling state to the recovery point. Specify RPO/RTO and operations to pause during uncertainty.

### Hint

For each scenario, reason in order: **core queries → invariants → transaction boundaries → structures/keys/indexes → source and derived models → freshness, retries, backups → benchmarks and fault testing**. Never conclude from SQL/NoSQL labels alone.

## 20. Common Misconceptions

**"NoSQL has no transactions."** Transaction capabilities vary by engine and scope; some document stores support multi-document transactions, and some key–value stores offer atomic commands or scripts.

**"SQL cannot store JSON or flexible data."** Several RDBMSs offer JSON types, query expressions, and indexes. Pick models by invariants and workload, not product stereotypes.

**"One document equals one Java object."** Object graphs, aggregate boundaries, and storage documents are distinct concepts; map deliberately.

**"Graphs are always faster than SQL for relationships."** SQL joins or recursive queries may suffice; graphs shine when traversals dominate and benchmarks confirm gains.

**"Wide-column and columnar analytics are the same model."** One optimizes partition-keyed lookups; the other optimizes columnar scans and aggregations at scale.

**"Having replicas prevents data loss."** Asynchronous replication can lose primary-acknowledged writes; backups and restores remain essential.

**"Caches are fast, so make them the primary store."** Caches involve eviction, TTLs, and staleness; they do not protect financial/stock invariants by default.

**"An outbox updates every system exactly once."** An outbox persists publication intent atomically with the source transaction; publishers and consumers must still handle duplicates and reconcile.

**"Pick the fastest engine from a generic benchmark."** Altering durability/consistency, query patterns, or dataset sizes changes outcomes. Benchmark your real workload, tail latency, and guarantees.

## 21. Storage Model Selection Checklist

1. Have you documented **5–10 core queries** with filters, sorts, pagination, frequencies, and SLAs?
2. Which data is the **authoritative source**, and which is a cache, search index, or read model?
3. Which invariants must hold **after every commit**? How many rows, documents, keys, or systems do they span?
4. Does the chosen DBMS support transactions, constraints, isolation, and retries **across the required scope**?
5. Do keys, indexes, partitions, traversals, and formats align with real access paths?
6. Are there risks of hot partitions, supernodes, oversized documents, N+1 queries, or excessive indexes?
7. Are read-your-writes, replica lag, and derived-data freshness requirements explicit?
8. If combining models, are outbox/CDC, idempotency, versioning, and consistent rebuilds in place?
9. Can schemas, legacy records, archives, backups, and restores survive across multiple app versions?
10. Where are tenant/user authorization, encryption, auditing, retention, and deletion enforced?
11. Have you measured p95/p99 latency, successful throughput, I/O/index costs, and concurrency behavior?
12. Can the team reliably operate, monitor, back up, and troubleshoot every added engine?

**Key takeaway:** a good storage model is one that **fits the queries you must run, protects mutations that must be atomic, and accurately represents data structure and lifecycle**. In Java, build persistence boundaries from business invariants, choose the authoritative source first, and add specialized read or analytical models only when concrete needs justify them.
