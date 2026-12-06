# Choosing a Data Store Based on Trends Instead of Access Patterns

A Java development team might hear that **NoSQL scales easily**, **document databases are flexible**, **vector databases are the future of AI**, or **search engines return results blazingly fast**. Those claims can hold under specific conditions, yet turn into a design pitfall when used instead of the more important question: **how does the application actually read and write data, with which invariants, at what load and risk?**

For instance, an ordering service needs to atomically create an order, insert order lines, decrement inventory, and block duplicate writes. Picking a store merely because it is labeled "cloud-native" or "schema-less" can force the team to hand-roll solutions for transactions, joins, uniqueness, and consistency that a familiar RDBMS already handles well. Conversely, forcing a transactional database to run complex full-text queries or scan hundreds of billions of analytical events also pushes a tool outside its sweet spot.

This lesson belongs to the **Design Pitfalls** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. In Java persistence, the goal is making decisions grounded in **data models, queries, indexes, transactions, isolation, concurrency, durability, security, backups, schema evolution, and performance** rather than technology hype or anecdotal habits. Examples use PostgreSQL and Java JDBC/Spring Data conceptually. Exact features, limits, and costs vary by product version and managed offering; verify empirically under concrete conditions.

## 1. Learning Objectives

After this lesson, you can:

1. Recognize **technology-first design**: picking a store category before understanding access patterns.
2. Capture workloads through measurable read/write operations rather than buzzwords like "big data".
3. Distinguish **OLTP, cache, search, analytics, time-series, graph, document, and vector retrieval** by access goals.
4. Evaluate **atomicity, consistency, durability, availability, latency, throughput, growth, security, and recoverability** before choosing.
5. Compare strengths and weaknesses of **RDBMS, document stores, key-value, wide-column, graph, search indexes, analytical warehouses, and vector indexes** without declaring any single technology "best".
6. Use SQL, indexes, queries, and transaction boundaries to substantiate a fit.
7. Design **proof-of-concept/benchmark** tests with acceptance criteria, representative data, and realistic load.
8. Account for costs of **polyglot persistence**, synchronization, dual writes, CDC/outbox, operations, and migrations.
9. Write a **decision record** helping the team explain, re-evaluate, and swap choices if real workloads change.

## 2. Mistakes Begin With the Wrong Question

Discussions often start like this:

> "The new app should use NoSQL because it's faster than SQL."

> "Data is JSON-shaped, so ditch relational databases."

> "AI is coming, so put everything in a vector database."

> "We need scale, so shard everything from day one."

These statements omit **data units**, **queries**, **transactions**, **critical invariants**, **load distribution**, **growth**, **acceptable data loss**, and **team operational capacity**.

Anything called "NoSQL" lacks a single shared feature set: key-value, document, wide-column, and graph stores have vastly different access models, consistency, indexing, and transactions. Conversely, PostgreSQL does far more than primary-key `SELECT`s; it supports composite indexes, `JSONB`, full-text search, partitioning, and rich data types. Comparing technologies with just two labels—**SQL vs. NoSQL**—is inadequate.

### 2.1. Shifting From Technology Questions to Business Questions

| Catchy but Vague Question | Testable Question |
|---|---|
| "Does NoSQL scale better?" | "What peak ops/sec, record size, hot-partition count, and growth rate are expected?" |
| "Isn't a document DB more flexible?" | "Are aggregates normally read/written whole, or do queries join/filter across many relations?" |
| "Isn't Redis faster than a DB?" | "Which read path is being accelerated? On cache miss/failover, what is the authoritative source?" |
| "Can a search engine replace SQL?" | "Do we need full-text relevance ranking, or transactions/unique constraints/immediate updates?" |
| "Should every relationship use a graph DB?" | "Are queries truly variable-depth multi-hop traversals over large graphs?" |
| "Do vector indexes replace all search?" | "Do we need semantic similarity, or exact filters, permissions, and freshest state?" |
| "Must we shard before launch?" | "Does a well-indexed/partitioned/scaled single instance already meet SLOs?" |

**Principle:** technology is a hypothesis to test, not an immutable premise.

## 3. What Do "Access Patterns" Include?

An **access pattern** is more than an existing SQL query. It describes **who accesses which objects, by which keys or predicates, how much is read/written, required freshness, volume, and invariants to preserve**.

A useful specification covers at least:

- **Operations:** point lookups, range scans, joins, conditional updates, bulk ingest, aggregations, traversals, full-text, or nearest-neighbor search.
- **Access keys:** ID, `tenant_id`, time range, status, foreign keys, text terms, graph nodes, vectors.
- **Frequency:** average requests/sec, peak, read/write ratio, bursts.
- **Sizes:** row, payload, result set, total storage, retention.
- **Latency:** p50/p95/p99 and deadlines, never averages alone.
- **Freshness:** read-your-writes vs. tolerating seconds/minutes of lag.
- **Correctness:** multi-row/multi-table transactions, `UNIQUE`, `FOREIGN KEY`, `CHECK`, isolation, idempotency.
- **Operations:** HA, restores, RPO/RTO, monitoring, ACLs, encryption, multi-region.
- **Evolution:** migrations, backfills, new access rules, query changes over 6–24 months.
- **Cost:** team expertise, managed services, network, storage, read/write amplification, portability.

### 3.1. Sample Access-Pattern Inventory Table

| ID | Flow | Data | Access Shape | Illustrative Target Load | Consistency |
|---|---|---|---|---|---|
| AP-1 | Create order | `orders` + `order_items` | Multi-row write using `operation_id` | 300 orders/s peak | Atomic, zero duplicate writes |
| AP-2 | View order | `orders` + `items` | By `tenant_id` + `order_id` | 2,000 req/s peak | Read-your-writes for placing customer |
| AP-3 | List orders | `orders` | `tenant` + `status`, `created_at desc` | 900 req/s peak | Stable pagination |
| AP-4 | Search products | `catalog` | Full-text + filters + ranking | 1,500 req/s peak | Bounded indexing delay OK |
| AP-5 | Click events | `events` | Time-ordered append | 20,000 events/s peak | Idempotency/retention |
| AP-6 | Weekly report | `orders` + `events` | Multi-month aggregates | 20 queries/min | Minutes of ETL lag OK |
| AP-7 | Similar items | `embeddings` | Similarity + tenant authz | 100 req/s | Lagging index updates OK |

**All numbers are hypothetical illustrations of defining requirements**, not benchmarks or product recommendations. This table shows one commerce service has **multiple access shapes**, which do not all belong in a single store type.

### 3.2. Never Record Only Average Load

A system averaging 50 requests/sec can spike to 2,000 requests/sec during a flash sale. Benchmarking only averages leads to wrong decisions on indexes, partitioning, pools, and node counts.

Also capture:

- Peak rates and burst durations.
- Hot-row skew: 5% of SKUs taking 80% of writes can create severe lock contention.
- p95/p99 row sizes rather than averages alone.
- Query mix: 95% point lookups plus 5% massive scans can still saturate CPU.
- Tenant skew: one enterprise tenant can outweigh thousands of tiny tenants.

## 4. From Workload to Data Model

Good storage choices start by modeling **entities, invariants, and access paths**.

Ordering example:

~~~text
Customer (id, tenant_id)
        |
        | 1-n
        v
Order (id, tenant_id, operation_id, status, created_at)
        |
        | 1-n
        v
OrderItem (order_id, sku, quantity, price)

Inventory (tenant_id, sku, available_quantity)
~~~

Business rules may require:

1. An order belongs to exactly one tenant.
2. Every `order_item` belongs to an existing order.
3. One `operation_id` processes once per defined deduplication protocol.
4. Never oversell stock under concurrent transactions.
5. Order and items commit/roll back together.
6. Order lists filter by tenant, time, and status.
7. Customers immediately see their order right after API confirmation.

When **most operations depend on constraints and transactions spanning related entities**, an RDBMS is a **strong first candidate to evaluate**—not because "SQL is always good", but because native primitives align with those requirements.

If catalog items are typically read as **self-contained documents** with attributes varying by category, a document store may be a candidate for the **catalog read model**. Still check how often multi-document updates, indexes, and joins arise.

### 4.1. Aggregate Boundaries Differ From Tables or Collections

An **aggregate** is a domain consistency boundary: which objects must change together as one business unit. It **does not automatically align** one-to-one with a SQL table or a single document.

For instance, an order with a dozen line items fits inside one document if mostly read/written whole; yet having millions of child records, independent line-item updates, cross-child queries, and stock constraints makes embedding awkward.

Never decide **embed vs. reference** merely because "document DBs prefer embedding"; decide based on lifecycle, size, mutation frequency, and real atomicity needs.

## 5. Which Problems Do Different Data Stores Solve?

This table compares **store categories**, not asserting every product lacks or supports a feature absolutely. Modern DBMSs frequently span capabilities beyond their core label.

| Store Type | Fits Well When | Verify Carefully |
|---|---|---|
| **Relational OLTP** | Relations, joins, constraints, multi-row/table transactions, mixed queries | Indexes, locks, contention, partitions, query plans, scale |
| **Document database** | Document aggregates, varying schemas, whole-document reads/writes | Joins, multi-document transactions, document size growth, cross-aggregate queries |
| **Key-value store** | Key lookups, sessions/caches, simple counters or state | Non-key queries, TTL, eviction, durability, replication |
| **Wide-column / distributed partitioned store** | High-scale key-partitioned writes, predefined queries, wide distribution | Hot partitions, partition keys, consistency levels, ad hoc queries, read repair |
| **Search engine/index** | Full-text, ranking, faceting, filtering, relevance | Near-real-time indexing, unique constraints, authoritative writes, consistency |
| **Time-series database** | Time-ordered data, continuous ingest, retention, downsampling | High cardinality, late-arriving data, updates/deletes, business joins |
| **Graph database** | Multi-hop traversals, paths, variable-edge relations, community detection | Unbounded traversals, super-nodes, scale, consistency |
| **Columnar/analytical warehouse** | Large scans/aggregates, BI/OLAP, batch queries | Point updates, low-latency OLTP, small-write transactions |
| **Vector index/database** | Approximate nearest neighbor, semantic retrieval | Recall, filters, freshness, ACLs, embedding versions, exact matching |
| **Object storage** | Files, blobs, snapshots, backups, analytical object datasets | Small transactions, predicate queries, foreign keys, lookup latency |

One store can support multiple query styles, and managed services often bundle indexes, caches, and pipelines. Thus **categories suggest candidates to test, never replacing benchmarks**.

### 5.1. RDBMS Is Not Disqualified Just Because Data Is JSON

PostgreSQL provides **`JSONB`** and matching indexing for suitable queries. When an entity needs both strong foreign keys/transactions and flexible extension attributes, keeping attributes in `JSONB` alongside structured columns can work cleanly. Still, `JSONB` does not exempt you from schema design, indexing, validation, versioning, or sensitive-data protection.

Conversely, picking PostgreSQL out of SQL habit and stuffing hundreds of billions of events into one unpartitioned table without retention or proper indexes is **technology-first design** in reverse.

### 5.2. One Product Does Not Represent Its Entire Category

Examples:

- Document DBs may support multi-document transactions in certain topologies, yet you must measure overhead and limits.
- Key-value services may offer conditional writes/transactions within limits without becoming relational databases with arbitrary joins.
- Search engines support document updates and optimistic versioning without safely serving as primary transactional ledgers for all domains.
- PostgreSQL offers full-text and vector extensions depending on setup, often enough initially without operating another separate cluster.

**Never evaluate using slogans like "has transactions" vs. "no transactions"**; examine transactions **across which keys/documents/partitions**, at what isolation, during failovers, and at target load cost.

## 6. When Does a Relational Model Usually Fit?

Applications with **foreign keys**, uniqueness, tenant-scoped joins, multi-entity transactions, and evolving business queries typically benefit from relational OLTP.

PostgreSQL schema example:

~~~sql
CREATE TABLE orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    operation_id TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('CREATED', 'PAID', 'CANCELLED')),
    total_amount NUMERIC(14, 2) NOT NULL
        CHECK (total_amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (tenant_id, operation_id)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(14, 2) NOT NULL
        CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
~~~

This schema proves several DB-level invariants:

- An order cannot hold a negative `total_amount`.
- Repeated `operation_id` within the same tenant is blocked by `UNIQUE`.
- Order items cannot reference a nonexistent order.
- `line_no` cannot duplicate within an order.

These are **the example's constraints**, not every business check. Total-matches-lines validation, tenant permissions, valid state transitions, and retry idempotency must still be designed.

### 6.1. A Query Must Match a Specific Access Pattern

Users list **PAID** orders for tenant 7, newest first:

~~~sql
SELECT id, status, total_amount, created_at
FROM orders
WHERE tenant_id = ?
  AND status = ?
ORDER BY created_at DESC, id DESC
LIMIT ?;
~~~

Candidate index for this query shape:

~~~sql
CREATE INDEX orders_tenant_status_created_id_idx
ON orders (tenant_id, status, created_at DESC, id DESC);
~~~

The index fits because **equality predicates on `tenant_id` and `status`** precede the sort columns. **Creating an index never guarantees the DB uses it**: optimizers weigh statistics, skew, table size, returned rows, and selectivity. Indexes also increase `INSERT`/`UPDATE` and storage overhead.

**`?` markers are JDBC placeholders**, not literal console SQL syntax. When running directly in PostgreSQL, bind via prepared statements or substitute concrete test values.

### 6.2. Searching by Tenant Without Filtering Status

The index above is not necessarily optimal for:

~~~sql
SELECT id, status, total_amount, created_at
FROM orders
WHERE tenant_id = ?
ORDER BY created_at DESC, id DESC
LIMIT ?;
~~~

Because `status` sits between `tenant_id` and `created_at` in the composite index, rows across multiple statuses may not satisfy the desired `ORDER BY` directly. Depending on workload, you might add:

~~~sql
CREATE INDEX orders_tenant_created_id_idx
ON orders (tenant_id, created_at DESC, id DESC);
~~~

**Never add both indexes out of habit.** Count real queries, inspect `EXPLAIN`/latency, and weigh write costs first. This shows **even choosing the right DB still requires designing access paths**, not just picking the PostgreSQL label.

### 6.3. Keyset Pagination at Scale

Large `OFFSET` values make the database scan past prior rows. Ordered by **`created_at DESC, id DESC`**, the app can use keyset seeking:

~~~sql
SELECT id, status, total_amount, created_at
FROM orders
WHERE tenant_id = ?
  AND status = ?
  AND (created_at, id) < (?, ?)
ORDER BY created_at DESC, id DESC
LIMIT ?;
~~~

Tuple comparison here matches descending order on both columns and seeking "less than cursor" lexicographically. Derive the cursor from the prior page's last row, handle timestamps/IDs consistently, and understand how concurrent inserts/updates affect pagination. **Keyset does not guarantee an immutable snapshot across requests**; it is simply a far better access strategy for deep pagination.

## 7. Invariants and Transactions Matter More Than Product Names

Suppose checkout must:

1. Create order.
2. Insert `order_items`.
3. Decrement inventory.
4. Insert outbox event `OrderCreated`.
5. Commit together.

If all live in one PostgreSQL database, wrap them in **one transaction** so they commit/roll back together. The "never oversell" invariant needs a conditional `UPDATE` plus checking affected row counts.

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - ?
WHERE tenant_id = ?
  AND sku = ?
  AND available_quantity >= ?
RETURNING available_quantity;
~~~

If **no row returns**, stock is insufficient or SKU/tenant does not exist per query; the service classifies per contract. If inventory updates must commit with the order, never run statements in separate autocommits.

### 7.1. What If Data Spans Multiple Stores?

If orders live in a relational DB, inventory in a document DB, and outbox in another service, **one local JDBC transaction cannot commit atomically across all of them**. Sagas, outboxes, idempotency, and compensating protocols work around this, adding complexity and intermediate states.

That complexity can be worthwhile when domains have genuinely divergent requirements at large scale. However, **never split stores across services merely because each team wanted a trendy database**.

### 7.2. Durability Is an Independent Constraint

A cache or memory-oriented store may offer configurable persistence/replication, yet never assume it meets RPO/RTO or durability equivalent to a transactional database without verifying write paths, snapshots, WAL/AOF, failovers, and backups.

For every choice, ask explicitly:

- On JVM/process crash, which records must survive?
- On DB host or zone loss, what is the RPO?
- Do we need immediate post-COMMIT reads from replicas?
- How do we restore an accidentally deleted record?
- Are there independent backups/retention and restore drills?

**Durability, consistency, and availability involve trade-offs across tools and configs**, which must be documented before choosing.

## 8. Document Databases: Flexibility Still Requires Modeling

Document databases fit when objects are typically read/written as **self-contained aggregates**, schemas vary across subtypes, and queries are well known upfront.

Product catalog example:

~~~json
{
  "productId": "P-101",
  "tenantId": 7,
  "name": "Bluetooth Headphones",
  "category": "electronics",
  "attributes": {
    "color": "black",
    "batteryHours": 24,
    "bluetoothVersion": "5.3"
  }
}
~~~

This document fits **productId -> whole product** lookups nicely, especially when attributes vary per category. Yet "looks like JSON" is not enough to pick a document DB.

### 8.1. Questions to Answer

- What is the expected maximum document size?
- Are updates partial or full-document replacements?
- Which fields need indexes and combined predicates?
- How frequent are cross-document joins/aggregations?
- Which invariants need cross-document transactions?
- How are tenant, status, time, and authorization predicates enforced?
- How are document versions/migrations, validation, and backfills handled?
- How are older documents handled when adding fields?
- Which consistency/transaction guarantees hold under the chosen deployment?

**Schema-less does not mean schema-free.** Java still decodes documents, checks required fields, handles missing/null values, migrates versions, and preserves compatibility.

### 8.2. When Embedding Becomes a Bottleneck

An order document embedding millions of continuously appended **shipment events** grows oversized, triggers write contention, or breaches document size limits. When queries primarily access time-ordered events, consider separate tables/collections with partitioning/indexes. Conversely, orders with a handful of lines always read together embed nicely.

### 8.3. Benchmarks Must Cover Real Queries

Benchmarks fetching only by `productId` miss multi-attribute filters, sorting, pagination, aggregations, and partial updates. Measure a **representative query mix**, never point lookups alone.

## 9. Key-Value Stores and Caches: Fast, Yet Are They the Source of Truth?

Key-value stores excel at caching, short-lived sessions, rate limiting, and pure key lookups. Always separate **caches** from **systems of record**.

~~~text
Java API
   |
   +-- Cache GET product:123
   |      |
   |      +-- HIT -> return per freshness policy
   |      +-- MISS -> read authoritative DB, populate cache
   |
   +-- Authoritative database
          -> transactions, constraints, backups, restores
~~~

Cache-aside reduces read load while introducing invalidation, TTLs, stale reads, cache stampedes, eviction, network failures, tenant isolation, and serialization issues.

### 9.1. Pitfall: Updating Cache Before Database Commit

~~~text
SET cache:inventory:SKU-1 = 0
      |
      v
UPDATE inventory in database -> fails
      |
      v
Cache and database contradict each other
~~~

Never treat a **successful cache `SET`** as proof the DB transaction committed. Define invalidation, idempotency, or outbox/CDC-driven read models with explicitly accepted eventual consistency.

### 9.2. When Key-Value Serves as Source of Truth

This can be sound when operations are genuinely key-centric and the store supports needed conditional writes, durability, replication, backups, and consistency. Never assume an eviction/TTL cache automatically shares the RPO/RTO of an operational store.

## 10. Search Indexes: Retrieval Differs From Transactions

Product search often demands relevance ranking, language analyzers, synonyms, typo tolerance, and color/price/brand facets. Search engines make strong **read-optimized indexes**, yet usually should not serve as the sole source for orders, inventory, or balances without analyzing atomicity, uniqueness, and freshness.

~~~text
PostgreSQL (source of truth)
    |
    +-- Transaction creates/updates catalog
    +-- Outbox/CDC/indexer
                |
                v
          Search index
                |
          Full-text / ranking
                |
                v
             Search API
~~~

### 10.1. Indexing Lag Is Part of the Contract

A newly edited product may not appear in search immediately. If admin screens require **read-your-writes**, read the authoritative store, show an "indexing" badge, or wait on checkpoints within a deadline.

### 10.2. Search Does Not Auto-Solve Dual Writes

~~~text
COMMIT PostgreSQL -> succeeds
Update search index -> network timeout
~~~

Source committed while indexing failed leaves search missing updates. A common solution is **transactional outbox/CDC + idempotent consumers**, monitoring lag and supporting full rebuilds.

For modest search needs, test PostgreSQL full-text/trigram first before operating a separate search cluster. Once relevance, linguistics, facets, and load exceed SLOs, a dedicated engine earns its keep. Measure instead of picking by brand name.

## 11. Time-Series and Event Ingestion

A telemetry system records:

~~~text
(device_id, timestamp, temperature, status, tenant_id)
~~~

Typical queries:

- Read one hour of samples for a device.
- Aggregate min/max/average by minute, day, and tenant.
- Retain raw 30 days, rollups one year.
- Handle late-arriving or duplicate events.
- High-rate ingest with defined retention.

Time-series DBs offer partitioning/chunking, compression, and retention/downsampling. Yet PostgreSQL partitioning or extensions can also satisfy many load tiers; verify with real numbers.

### 11.1. Hard Questions

- Append-only or must old rows be updated/deleted?
- How frequent are late and out-of-order events?
- Where is deduplication by `event_id` enforced?
- How high is label/tag and tenant cardinality?
- Can time-range queries leverage index/partition pruning?
- How often must queries join to OLTP orders/customers?
- How do retention and recovery compare for raw vs. rollups?

**Never confuse an event warehouse with an order-processing store just because both carry timestamps.**

### 11.2. Event Streaming Differs From Point-Lookup Databases

Message logs like Kafka excel at event transport, replay, and decoupling, yet do not natively serve keyed account-balance queries, foreign keys, or multi-table transactions. Event sourcing is a distinct architecture requiring projections, ordering, idempotency, and rebuilds; never force Java services to scan millions of messages just to compute one current state.

## 12. Graph, Vector, and OLAP: Separate Data Shapes From Operations

### 12.1. Graph Databases

Graph engines shine when queries truly require **multi-hop traversals**, paths, diverse edge types, and runtime-variable depths—for example, fraud rings, shortest paths, blast-radius discovery, or relationship tracing.

Yet merely having foreign keys in tables does not justify a graph DB: RDBMSs handle fixed-depth joins very well. Benchmarks must measure **branching factors, graph density, super-nodes, depths, mutation rates, and memory**; unbounded traversals touching million-edge super-nodes remain expensive anywhere.

### 12.2. Vector Indexes/Databases

Vector retrieval finds near neighbors in embedding space, fitting semantic search, RAG, and recommendations.

Yet **nearest neighbor does not replace exact filters and access controls**. Approximate search trades **recall vs. latency**; model versions, dimensions, ACLs, and document updates/deletes must all be managed.

One clean architecture uses PostgreSQL for metadata/ACLs, a vector index for candidate retrieval, and strict permission filtering before returning items. At suitable scales, PostgreSQL with a vector extension can handle both. Never move transactional orders into a vector store just because an app adds semantic search.

### 12.3. Columnar/OLAP Analytical Warehouses

Multi-year revenue dashboards scanning hundreds of millions of transactions fit columnar warehouses far better than hammering the OLTP primary.

~~~text
Order DB (OLTP)
    |
    +-- Checkpointed CDC / ETL / Batch
                |
                v
        Analytical warehouse
                |
          GROUP BY / BI / OLAP
~~~

Questions to ask:

- How much reporting lag is acceptable?
- How does ETL handle corrections, updates, and duplicates?
- Is PII masked and protected during replication?
- Will source schema changes break downstream pipelines?
- Which reports need live transactional snapshots vs. eventual consistency?

Never run heavy scans on the OLTP primary merely to avoid a second tool; equally, never spin up a warehouse if a few tiny `COUNT`/`SUM` queries easily meet SLOs.

## 13. Polyglot Persistence: Every Added Store Adds a Protocol

**Polyglot persistence** works nicely when each store serves a clear access pattern, yet each added store brings extra failure modes, monitoring, backups, permissions, and sync pipelines.

~~~mermaid
flowchart LR
    API["Java Order / Catalog API"] --> DB["Relational authoritative DB"]
    DB --> OUTBOX["Transactional outbox"]
    OUTBOX --> PIPE["Dispatcher / CDC"]
    PIPE --> SEARCH["Search read index"]
    PIPE --> OLAP["Analytical warehouse"]
    API --> CACHE["Key-value cache"]
    CACHE -. "miss / invalidate" .-> DB
~~~

Every arrow must answer:

- If source commits and consumer fails, who retries?
- Which ID deduplicates repeated events?
- Is per-entity/tenant ordering preserved?
- Are checkpoints and idempotent replays supported?
- When an index corrupts, can it rebuild from source?
- What is the max allowed staleness per API contract?
- When PII deletes on source, when do replicas/caches/indexes delete?

**Running multiple drivers in one JVM does not create an atomic transaction across datastores.**

### 13.1. Dual Writes Are Not One Transaction

Example:

~~~java
orderRepository.save(order);  // DB COMMITted.
searchClient.index(order);    // Network timeout.
~~~

Now source updated while search missed it. Reversing the order lets search show orders that DB later rolls back. Standard fix:

1. Write order and **outbox event** in the same source transaction.
2. Dispatcher forwards committed events to search/analytics.
3. **Idempotent** consumers handle `event_id`, ordering, and versions.
4. Track lag/backlogs and maintain rebuild procedures.
5. Publish consistency contracts for UIs/APIs.

Outbox narrows dual-write gaps yet **does not guarantee end-to-end exactly-once**: consumers must handle redeliveries.

### 13.2. Do Not Shove Every Operation Onto a Queue for Trendiness

Queues reduce coupling yet can force APIs to return **"request accepted"** instead of **"order placed"**. When checkout requires immediate confirmation, design state machines, reservations, idempotency, and compensations. Never inject eventual consistency where business rules demand synchronous commits.

### 13.3. Define One Source of Truth per Invariant

Letting both PostgreSQL and a search index mutate order statuses independently creates intractable conflicts. Standard rule: **one authoritative source per invariant**, with rebuildable projections. Multi-master can work in special cases only with explicit conflict resolution and failure models.

## 14. Java Persistence Boundaries: Domains Should Not Depend on DB Brand Names

Define repositories around **business access contracts**, not arbitrary features a backend happens to expose.

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Optional;

public record OrderSummary(
        long id, String status, Instant createdAt) {}

public interface OrderQueryRepository {
    Optional<OrderSummary> findByTenantAndId(
            long tenantId, long orderId);

    List<OrderSummary> listRecent(
            long tenantId,
            String status,
            Instant beforeTime,
            long beforeId,
            int limit);
}
~~~

In Java, **JDBC/Spring JDBC** gives explicit SQL; **JPA/Hibernate** manages entities yet demands vigilance over lazy loading, N+1, and flushing; Spring Data/specialized clients simplify store access without erasing differences in consistency, indexing, or transactions.

### 14.1. "Just Swap Drivers to Switch DBs" Is Usually False

Two backends sharing CRUD can still diverge on:

- Uniqueness and multi-object transactions.
- Joins, aggregations, sorting/pagination.
- Conditional updates and affected row counts.
- Retryable errors, timeouts, unknown commit outcomes.
- Decimals, timestamps, JSON, identity mapping.
- Backups, failovers, CDC, security, auditing.
- Cost models, partitioning, indexing, query planners.

Abstractions lower coupling yet never make stores equivalent. Switching backends requires verifying **repository contracts**, data migrations, and workload benchmarks.

### 14.2. Generic Repositories Can Hide Costs

A generic **`findAll()`** invites Java to pull millions of rows to filter in memory, or triggers full-cluster scatter/gather scans on partitioned stores. Instead, make repositories express **query shapes, tenant predicates, projections, pagination, and result limits**.

Never pick a store because "Spring has a starter", nor assume ORMs build optimal indexes: repository abstractions never replace access-pattern design.

## 15. How Queries Evolve Over Time

Day one an app looks up only by ID. Six months later it needs time-range filters, permissions, analytics, full-text, or multi-relation reports. You cannot predict everything, yet ask:

- Will ad hoc queries and relationships grow rapidly?
- Do optional attributes vary wildly?
- Can OLAP split from OLTP later?
- Would the current partition key cause new queries to fan out across all shards?
- Can read models be exported/rebuilt when switching technologies?
- Are Java adapters overly coupled to proprietary backend APIs?
- Can migrations/indexes/backfills run gradually without downtime?
- Can the team operate the new technology reliably?

A flexible store helps when access patterns are still settling. Yet **hypothetical future needs never justify building a complex distributed system on day one**.

## 16. Evidence-Based Data Store Selection Process

A sound process never starts with vendor logo slides. It starts with **critical business flows**, invariants, and metrics the team will own in production.

### Step 1 — Identify Authoritative Systems and Data Units

List:

- Which objects are **sources of truth**: orders, inventory, accounts, catalog, telemetry.
- Who may create/edit/delete and within which tenant scopes.
- Which units must commit atomically.
- Business impact if data is lost or restored to an older timestamp.
- Which data is merely rebuildable projections/caches.

Never pick a cache as source of truth for fast lookups if the business cannot tolerate evictions or failover loss.

### Step 2 — Document Read/Write Access Patterns

For every operation, record:

1. Exact query/command or pseudo-query.
2. Partition/shard/tenant key and predicates.
3. Payload size, result size, read/write ratio.
4. Average, peak, and burst throughput.
5. p95/p99 SLOs and deadlines.
6. Required freshness/consistency/durability.
7. Growth and retention.
8. Expected near-term query additions.

Never rely on "10 million users scale" as a single number: **10 million accounts tell nothing about concurrent transactions, hot keys, or heavy queries**.

### Step 3 — Set Hard Exclusion Gates

Some requirements **cannot be traded away for other strengths**. Examples:

- Half-written money transfers are unacceptable.
- Tenant-isolated reads and mandatory audits are required.
- RPO/RTO and restore drills must pass.
- Retry idempotency must hold.
- Data residency, encryption, and retention rules apply.
- The DB/driver must be supportable by the team or approved vendors.

These are **gates**. A blazing-fast store failing transaction or backup gates must be disqualified as primary source of truth, even if point-lookup benchmarks run in 1 ms.

### Step 4 — Pick a Small Set of Justified Candidates

For an ordering workload:

- Candidate A: PostgreSQL relational OLTP, indexed by tenant/status/time.
- Candidate B: document store with order-aggregate schemas and transaction strategy.
- Candidate C: key-value/wide-column if queries are almost purely keyed and partition scale is truly needed, with proven consistency boundaries.

Do not POC 20 products. Pick 2–3 viable candidates, including the **simplest option the team already operates well**.

### Step 5 — Benchmark With Representative Data and Failure Modes

Run actual business commands and queries—not trivial `GET` or `INSERT` loops. Include:

- Parent/child write transactions with constraints.
- Tenant/status/time list queries and keyset pagination.
- Read-after-write, retries/duplicate IDs.
- Multi-tenant skew and hot keys.
- Concurrency and peak bursts.
- Appropriate backups/restores and failovers.
- Schema migrations, adding indexes, backfills.
- Error handling/recovery and operations.

### Step 6 — Choose With Documented Trade-Offs

State why chosen, accepted downsides, re-evaluation metrics, team ownership, and scaling triggers. Decisions must be reviewable rather than resting on one engineer thinking "the new tech looks cool".

## 17. Evaluation Matrices: Never Turn Scores Into Fake Truth

A matrix helps compare options, yet never turn qualitative capabilities into an unverified 9.5/10 score.

| Criterion | Evaluation Question | Evidence Needed |
|---|---|---|
| Access fit | Do key queries have efficient indexes/paths? | Query plans, latency, rows scanned |
| Atomicity | Does the whole business unit commit/roll back? | Integration tests and fault injection |
| Data integrity | How are `UNIQUE`, constraints, conditional updates handled? | Race tests, duplicate tests |
| Consistency | How do read-after-write and replica freshness behave? | Consistency tests, lag metrics |
| Scalability | Peak throughput on real data and skew? | Load tests p95/p99, bottlenecks |
| Durability | RPO/RTO, backups, WAL, restores? | Restore drills and reports |
| Security | Tenant isolation, roles, encryption, audits? | Access tests and policy reviews |
| Operability | Can the team deploy/monitor/upgrade/recover? | Runbooks, failure drills |
| Schema evolution | Do field/index changes disrupt traffic? | Migration rehearsals |
| Cost | Total cost of ownership as load grows? | TCO model and forecasts |
| Portability | Can data export/migrate without loss? | Export/rebuild proof |
| Java ecosystem | Drivers, transaction managers, tracing? | Integration tests and support policy |

### 17.1. Distinguish Gates From Preferences

Example:

- **Gate:** creating order + items + inventory must be atomic in one DB, or use an approved alternative protocol.
- **Gate:** restore drill meets RPO/RTO targets.
- **Preference:** lower p99 or lower cost once gates pass.

If a candidate fails a gate, never award extra speed points to "offset" data-loss risk.

### 17.2. Weights Are Allowed When Assumptions Are Declared

Suppose a team weighs correctness 35%, query fit 25%, performance 20%, operations 15%, cost 5%. That is an **illustrative priority scheme**, not a universal formula. Revisit when workloads or risk profiles shift.

Another workload might weigh latency or TCO higher while still requiring all data-safety and compliance gates to pass.

## 18. Real POCs/Benchmarks: Test Workloads and Consistency

### 18.1. Sample Scenario for an Order Service

Suppose (**hypothetical** numbers) requirements are:

- 300 create-order/s peak, averaging 4 items per order.
- 2,000 point reads/s and 900 list queries/s.
- p99 create-order under 150 ms, list page under 120 ms.
- Up to 20 million current orders; 70% traffic from top 10% large tenants.
- Zero duplicate `operation_id` writes or itemless orders.
- Immediate post-COMMIT reads on confirmation API.
- Backups/restores meeting business-approved RPO/RTO.

A proper POC seeds expected tenant/status/time distributions—including **hot tenants** and burst peaks—rather than sequential inserts into empty tables.

### 18.2. Functional Correctness Scenarios

Measure more than latency:

1. Submit identical operation ID from two competing requests.
2. Fault on inserting the second item; confirm parent and items roll back.
3. Update stock on the same SKU across concurrent transactions; verify non-negative.
4. Read immediately after write via the published client route.
5. Test failover/reconnects, SQLSTATE handling, and unknown `COMMIT` outcomes.
6. Measure latency with full indexes, heavy WAL, and active autovacuum.
7. Test backup and restore in an isolated environment.

**If a candidate fails required invariants, never mark the POC "passed" because throughput looks high.**

### 18.3. PostgreSQL Scenario: Inspect Real Plans

On a fixture matching target scale and skew:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, status, total_amount, created_at
FROM orders
WHERE tenant_id = 7
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

**`EXPLAIN ANALYZE` actually executes the statement.** `SELECT` changes no data, whereas running it on DML alters rows unless wrapped in controlled test transactions.

Inspect:

- Actual rows, estimated rows, and estimation gaps.
- Index scan vs. seq scan and planner reasoning.
- Buffers hit/read, I/O, rows removed by filter.
- Planning/execution times, data footprint.
- Stability across small vs. huge tenants.

Never test on a 20-row table and extrapolate to 20 million rows to pick a database.

### 18.4. Metrics With Clear Units

| Metric | What It Measures |
|---|---|
| **orders/s** | Orders committed successfully per second |
| **rows written/s** | Total row writes across tables |
| **query p50/p95/p99** | Latency per query path |
| **error/timeout rate** | Failure and deadline breach rates |
| **connection/pool wait** | Time waiting to borrow connections |
| **lock wait/deadlock** | Transaction contention |
| **CPU/disk/network/WAL** | Resource consumption |
| **replication lag** | Stale read / failover exposure |
| **backup & restore duration** | Measured RTO |
| **bytes stored per business record** | Write amplification / index / storage overhead |
| **cost per workload window** | Real cost at target load |

**Lower TPS is not automatically worse** if batching multiple rows per transaction; **high rows/s is useless** if business p99 breaches SLOs or invariants fail.

## 19. Bad Benchmarks Pick the Wrong Database

Common POC mistakes:

| Bad Benchmark Practice | Consequence |
|---|---|
| Reading only by ID | Misses multi-predicate/join query costs |
| Inserting only into an empty DB | Hides index maintenance, WAL, vacuum, retention costs |
| Uniform small payloads | Hides large documents or hot partitions |
| Steady load without peaks or multi-tenancy | Hides skew and lock contention |
| Comparing a beefy managed cluster to a tiny single node | Biases technology conclusions via unfair hardware |
| Caching enabled on one option, off on another | Benchmarks cache instead of the database |
| Skipping full transactions | Underreports true business latency |
| Skipping result verification | Inflates throughput via dropped writes or missing rows |
| Ignoring backup/failover cost | Artificially cheap estimates |
| Skipping warm-ups and repeated trials | Skewed by cold caches, checkpoints, GC |
| Reporting averages while hiding p99 | Conceals tail latency and timeouts |
| Skipping schema migrations | Leaves operational evolution untested |

**Benchmarks must be fair on business targets**, not necessarily identical raw hardware specs. What matters is the cost and resources each option needs to satisfy the exact same functionality and SLOs.

### 19.1. Test Failures and Replays

A store sustaining 10,000 writes/s when healthy may fail if failovers drop transactions the business requires to be durable. Verify recovery and invariants under:

- Transaction timeouts.
- Node restarts or lost connectivity.
- Lagging or promoted replicas.
- Coexisting old/new schema versions.
- Duplicate or temporarily missing outbox deliveries.
- Restores and data reconciliation.

**Correctness under failure is part of POC results**, never something deferred until after signing the contract.

## 20. Case Study: Choosing Stores for a Java E-Commerce App

Suppose an application needs:

- Customers placing orders and viewing by ID.
- Staff filtering orders by tenant/status/date.
- Catalogs with flexible product attributes.
- Keyword product search.
- Click/view event collection for reporting.
- Potential future semantic search.

Never say "we're e-commerce, so put everything in a document DB." Analyze unit by unit.

### 20.1. Orders and `order_items`

Requirements: atomic order + lines, tenant-scoped `UNIQUE` operation ID, foreign keys, concurrent transactions, filtered/paginated queries. **Sensible starting candidate:** PostgreSQL relational OLTP with access-pattern indexes and integration tests.

This does not claim PostgreSQL wins at every scale. If real load outgrows a single node, evaluate partitioning, vertical scaling, read replicas, sharding, or another distributed store **grounded in bottleneck evidence**, rather than jumping straight to the most complex architecture.

### 20.2. Catalog

Requirements: lookup by product ID, updating optional attributes, filtering by category and tenant. Two viable options:

- **PostgreSQL core columns + `JSONB`** for optional attributes, indexed per query.
- **Document database** if aggregates are self-contained, schemas shift frequently, and document queries fit cleanly.

Evaluate join needs, multi-document updates, tenant filtering, indexing, schema evolution, and TCO. Never pick a document DB solely because API payloads use JSON.

### 20.3. Search

Requirements: full-text, ranking, synonyms, facets. Test PostgreSQL full-text first if scope is modest. Once relevance/latency exceeds SLOs, add a dedicated search index fed by outbox/CDC.

The search index is a **rebuildable projection**; never let order status updates write directly to search as a competing source of truth.

### 20.4. Clickstream/Analytics

Requirements: heavy appends, short raw retention, daily/tenant aggregates. Feed through an event pipeline into object/time-series storage and query via an analytical warehouse. Know peak ingest, late events, PII, and acceptable reporting lag.

Never run massive analytical aggregations on the transaction-critical primary during peak hours if doing so degrades checkout SLOs.

### 20.5. Recommendations / Semantic Search

Only when real requirements and data exist, benchmark vector similarity, recall, and ACLs. Options include PostgreSQL vector extensions or specialized indexes. Manage embedding versions and updates/deletes; never migrate transactional orders into a vector store.

### 20.6. Phase-One Designs May Need Fewer Stores Than Expected

A **simple yet extensible** architecture:

~~~text
                 Java Services
                      |
            +---------+---------+
            |                   |
      PostgreSQL OLTP      Optional Cache
       authoritative       read acceleration
            |
        Outbox events
            |
            +--> Search projection (only when genuinely needed)
            +--> Analytics pipeline (when reporting load demands)
            +--> Vector projection (when feature validated)
~~~

Initially, PostgreSQL plus solid monitoring/backups suffices if all access patterns meet SLOs. Auxiliary stores enter **when backed by evidence** with clear rebuild-from-source paths, never on hype.

### 20.7. Picking the Right Store Does Not Eliminate Design Bugs

Even on PostgreSQL, you can still fail by:

- Skipping indexes on hot tenant/status/time predicates.
- Loading `order_items` via ORM N+1 queries.
- Holding transactions open across HTTP calls.
- Omitting unique operation IDs and retrying blindly on unknown `COMMIT`s.
- Skipping migrations/backups/restore drills.
- Running long analytical reports on the primary at peak traffic.

**Choosing the right store category is just the starting point; access paths, transaction boundaries, and operations determine actual correctness.**

## 21. Total Cost of Ownership (TCO) and Operations

Sticker price per GB or request is a tiny piece of cost. Total cost includes:

| Cost Category | Question |
|---|---|
| Compute/requests | How many nodes/CPUs/throughput needed at p99/peak? |
| Storage | Replicas, indexes, WAL, snapshots, tiering, compression |
| Network | Cross-AZ/region replication, egress, ETL |
| Backups/retention | Independent vaults, encryption, restore drills |
| Migration | Legacy data conversion, dual-writes, backfills, downtime |
| Operations | Upgrades, failovers, monitoring, incident response |
| Developer productivity | Debugging queries, transactions, mappings, SDKs |
| Security/compliance | IAM, key rotation, audits, data residency |
| Data movement | CDC/outbox, pipelines, replays, schema versioning |
| Lock-in | How costly/slow is switching products later? |

A store with low per-request pricing requiring a dedicated ops team, ETL pipelines, and three copies can **cost more** than a managed PostgreSQL instance meeting the same SLOs.

Conversely, a specialized store can save hugely at large scale when query/retention shapes match. Decide on **cost at projected workload and growth**, never generic slogans like "managed = cheap" or "open source = free".

### 21.1. Account for Failure Costs

- When an index needs rebuilding, how long does it take and who handles on-call?
- When primary dies, is failover safe within RPO?
- When a shard runs hot, can load be split without downtime?
- When backups corrupt, do restore drills catch it early?
- When deleting user data, can all replicas/backups/indexes comply?

An option with fast average latency yet no runbooks or tested restores carries high operational risk.

## 22. Planning Store Migrations If Initial Choices Stop Fitting

Even right initial choices can be outgrown as access patterns evolve. Plan **evolvability**, without over-engineering distributed architectures on day one.

### 22.1. Migration Is Never Simply Export Then Import

Moving from PostgreSQL to a document store can require:

1. Defining new document/aggregate models and access keys.
2. Migrating historical data, counting, and reconciling values.
3. Building indexes, replacement constraints, or app-level validation.
4. Updating Java repository adapters and transaction boundaries.
5. Syncing live mutations occurring during backfill.
6. Checking tenant isolation, authz, and sensitive data.
7. Testing failovers, timeouts, unknown `COMMIT`s, and retries.
8. Orchestrating cutovers, rollback plans, and cleanup.

While two backends run live, dual-writes drift easily; rely on CDC/outbox, idempotency, and phased reconciliation.

### 22.2. Verified Migration Pattern

~~~text
Current source of truth
          |
          +-- Checkpointed snapshot/backfill
          |
          +-- CDC/outbox capturing ongoing changes
                     |
                     v
              Target datastore
                     |
               Compare data
                     |
             Shadow reads/queries
                     |
            Canary read traffic
                     |
             Controlled cutover
                     |
          Decommission after rollback window
~~~

Never write independently to two sources of truth without a conflict-resolution protocol. During canaries, run shadow reads comparing target against source without **letting target results drive business decisions** until acceptance checks pass.

### 22.3. Stop or Rollback Triggers

- Data mismatch rates exceed thresholds.
- p99 or error rates breach SLOs.
- Event backlogs fall behind.
- Tenant/ACL tests fail.
- Backup/restore targets fail.
- Retries/unknown commit outcomes cannot be handled safely.
- Operational costs exceed approved budgets.

**Design rollback windows upfront**, especially once apps write fields the legacy store cannot represent.

## 23. Security, Tenant Isolation, and Compliance Are Mandatory Access Patterns

Approve a store only after answering:

1. Is every tenant query enforced at the right access point?
2. Does the store offer roles/policies/permissions matching our authz model?
3. Who can access backups, replicas, and search projections?
4. Are encryption in transit/at rest, key management, and rotation supported?
5. Are user/service actions audited and traceable to transactions?
6. Is PII redacted/masked in caches, analytics, vector indexes, and logs?
7. Must certain data stay pinned to regulated regions?
8. Are policy-mandated deletions/retention consistent across all copies?

### 23.1. Search and Vector Indexes Must Never Bypass ACLs

Retrieval indexes can return candidates spanning tenants. If services filter permissions **only after** logging snippets or embedding metadata, unauthorized data leaks beforehand.

Push tenant/ACL filters into retrieval queries and **re-verify permissions before returning results** via trusted sources as appropriate, while testing stale indexes lagging behind permission revocations.

### 23.2. Partitioning Is Not Authorization

Setting `shard_key = tenant_id` does not automatically keep one tenant from reading another's rows. Java queries, authz checks, connection routing, row-level security (if used), and integration tests must align.

Missing a tenant predicate or misrouting shards causes a **data leak**, not merely higher latency.

### 23.3. Backups and Recovery Are Part of Store Selection

Managed DBs with auto-backups whose restorability is untested provide insufficient durability evidence. Test restores to target timestamps, measure RPO/RTO, and audit encryption, access controls, and retention. Never compare store costs purely on write throughput while ignoring recovery.

## 24. Signs of Trend-Driven Technology Choices

| Claim / Design | Flaw | Corrective Question |
|---|---|---|
| "Everyone uses NoSQL to scale." | Lacks workload/consistency model | What are the real queries and peak loads? |
| "JSON data belongs in a document store." | Confuses serialization with storage design | How are aggregates read/written and joined? |
| "Redis is fast—use it as the primary DB." | Ignores durability/eviction/restore | What are RPO/RTO and tolerable losses? |
| "Elastic/search is enough for orders." | Confuses search indexes with transaction ledgers | Where live `UNIQUE`, transactions, and immediate updates? |
| "Store all documents in a vector DB." | Ignores ACLs, exact match, source of truth | What exact role does the embedding index serve? |
| "Lots of relations means we need graph." | Ignores actual traversal shapes | Do queries traverse variable multi-hop depths? |
| "Shard upfront for future scale." | Adds complexity prematurely | What is the current bottleneck and trigger threshold? |
| "Every microservice picks its favorite DB." | Multiplies semantics, dual-writes, ops burden | Which access pattern does each store solve? |
| "ORM makes queries fast." | N+1/indexes/transactions do not vanish | What do `EXPLAIN` and query counts show? |
| "Cloud managed handles all backups." | Unmeasured restores/RPO | Have restore drills and WAL/manifests been verified? |
| "Benchmark by reading one key fast." | Misrepresents business workload | What are common and critical read/write paths? |
| "Add indexes to fix every query." | Increases write cost and storage | Which index serves which exact predicate/sort? |
| "DB too slow? Add a cache." | Masks bad queries/locks and adds stale reads | What is the underlying plan/transaction bottleneck? |
| "Read replicas always have latest data." | Ignores replication lag | What is the read consistency contract? |
| "Switching DBs is just changing a dependency." | Ignores semantics, schemas, query differences | Where are contract tests and migration plans? |
| "Every data store has identical transactions." | Scopes/levels/durability vary | Which keys commit together, at what isolation? |
| "With an event broker, no DB needed." | Confuses event logs with queryable read models | Where are current-state queries served? |
| "We'll figure out ops later." | Backups, IAM, and incidents carry huge cost | Who owns SLOs, on-call, and restores? |

The shared flaw is **substituting product marketing highlights for proof of meeting concrete business requirements**.

## 25. Case-Based Exercises

### Exercise 1 — Choosing by the NoSQL Label

A team expects 200 orders/s peak needing atomic order + lines + stock decrement, yet wants a key-value store because ID reads are super fast. What must be verified before choosing?

**Hint:** transaction scope, conditional writes, consistency, uniqueness, tenant/status/time list queries, recovery, and end-to-end business p99. Fast point lookups are insufficient.

### Exercise 2 — Does JSON Require a Document DB?

A catalog stores category-specific attributes, yet also joins with inventory and pricing, filters by tenant, and carries strict relations. Must the team migrate off PostgreSQL to a document DB?

**Hint:** No. Compare PostgreSQL columns + `JSONB` against document models, indexes, and real queries; split out a catalog read model only with clear payoff.

### Exercise 3 — Redis as Primary Store

An app stores e-wallet balances in an eviction/TTL-enabled cache. Losing one cache node erases balances. Is this merely a performance bug or a data bug?

**Hint:** If the cache was the sole store, it is a severe durability failure. You need an authoritative source of truth, transactions, backups/restores, and RPO-compliant failover.

### Exercise 4 — Delayed Search Updates

After updating a product name in PostgreSQL, search API misses the new name for 3 seconds. Is this always a bug?

**Hint:** Depends on freshness contract. Eventual consistency may be fine for public search; admin read-your-writes needs primary reads or UX adjustment. Measure indexing lag.

### Exercise 5 — Two Stores for One Business Action

A service writes orders to DB A and inventory to DB B; after A commits, B times out. Can the overall action be considered atomic?

**Hint:** Not via a single local JDBC transaction. Use Sagas, reservations, compensations, idempotency, or rethink data boundaries.

### Exercise 6 — Adding a Graph DB

Tables `customers`, `customer_orders`, and `orders_items` have relations, yet queries are mostly fixed two-hop joins. Is a graph DB warranted?

**Hint:** Not yet justified. Measure existing SQL joins; graph DBs fit better when queries involve variable multi-hop traversals at sufficient graph scale/depth.

### Exercise 7 — Vector Search and ACLs

Semantic search returns a high-scoring document whose tenant metadata has not synced yet. May the API return the snippet before checking permissions?

**Hint:** No. Enforce ACLs against a trusted source before exposing content; stale indexes pose security risks, not just search-quality issues.

### Exercise 8 — Insert-Only Benchmarks

A team benchmarks 100,000 `INSERT`/s against an empty DB and declares it ready for checkout. What is missing?

**Hint:** Real transactions, parent/child constraints, contention, index costs, p99, `SELECT` queries, backups/restores, failures/retries, and representative skew.

### Exercise 9 — Peaks and Tenant Skew

A DB averages 500 req/s, yet 3 giant tenants drive 80% of load hitting hot partitions. What should be examined?

**Hint:** Key distribution, index/partition design, hot-key contention, peak bursts, per-tenant p99—not blindly adding nodes.

### Exercise 10 — Analytical Warehouse

A revenue report scanning 200 million rows slows down checkout APIs. Should all transactions move into the warehouse?

**Hint:** Usually no; keep transactions on OLTP, evaluate queries/indexes/replicas, and offload heavy reports to an analytical read model/ETL. Track freshness and reconciliation.

### Exercise 11 — Swapping Drivers

An app swaps `OrderRepository` to target a document store, whereas previously it relied on foreign keys and parent/child transactions. Unit tests still pass. Ready to deploy?

**Hint:** No. Run contract/integration tests covering invariants, transactions, queries, migrations, backups, and error handling on the new backend.

### Exercise 12 — Automated Backups

A managed datastore takes daily snapshots, yet nobody has tested restoring. Can you claim a 30-minute RTO?

**Hint:** No. RTO must be measured end-to-end via restore drills; also check RPO, recovery points, decryption keys, and permissions.

### Exercise 13 — Cost Analysis

Two options achieve identical p99 and correctness on representative load. Option A has cheaper compute yet requires self-managing clusters and CDC; Option B is a pricier managed service. How do you compare?

**Hint:** TCO covers on-call, backups, migrations, security, networking, incident recovery, engineering hours, and scaling—not raw compute rates alone.

### Exercise 14 — When to Switch Technologies?

PostgreSQL meets current SLOs, yet a team wants to migrate immediately to a distributed database expecting 100 million users someday. What evidence is required?

**Hint:** Concrete query/peak projections, measured bottlenecks, simpler scaling paths, cost/failure modes, and concrete migration triggers. Projected user count alone is insufficient.

### Exercise 15 — Unknown Data After `COMMIT`

Java sends `COMMIT`, loses network, checks a replica seeing no order, and retries with a new `operation_id`. What can go wrong?

**Hint:** The primary may have committed while the replica lagged. Retrying with a new ID can duplicate writes. Use stable IDs, authoritative reconciliation, and proper consistency reads.

### Exercise 16 — Freshness Requirements

An app needs immediate read-after-write yet relies on an eventually consistent search index for responses. What are the options?

**Hint:** Read primary, wait for index checkpoints within a deadline, or adjust the UX/API contract. Never promise strong consistency the architecture cannot deliver.

## 26. Architecture Decision Record (ADR) Template

An **Architecture Decision Record** keeps datastore choices reviewable later. Brief template:

~~~text
ADR-007: Transactional Store for Order Service

Status: Proposed / Accepted / Superseded
Decision Date: YYYY-MM-DD
Owner: Order Platform Team

Context:
- 300 create-order/s peak, 2,000 point reads/s.
- Queries on tenant + status + time; 20M orders projected.
- Order + items + inventory must preserve invariants.
- Target p99 create-order 150 ms.
- Mandatory RPO/RTO, tenant isolation, and auditing per policy.

Options:
A. Relational PostgreSQL with indexes and backups.
B. Document store with matching transactions/constraints.
C. Distributed key-value with redesigned data model.

Exclusion Gates:
- No half-written orders permitted.
- Must handle duplicate operation_id and unknown COMMITs.
- Restore drill meets targets.
- Tenant isolation proven via tests.

Evidence:
- Workload traces/fixtures and peak benchmarks.
- Query plans, p95/p99, lock waits, error rates.
- Transaction/failover/restore tests.
- TCO and operational readiness.

Decision:
- Select A as order authoritative source
  IF empirical measurements pass gates/SLOs.
- Search/analytics remain rebuildable read projections.
- Never treat caches as primary data sources.

Trade-offs:
- Must manage indexes, lock contention, WAL/backups.
- May require partitioning/sharding if workload grows further.
- Async projections carry indexing lag.

Review Triggers:
- p99 or error rates persistently breach SLOs.
- Capacity/lock hot spots unsolvable via indexes/scaling.
- Query workload shifts substantially.
- RPO/RTO or data compliance mandates change.

Verification Plan:
- POC, integration tests, restore drills, canary.
- Periodic review against production telemetry.
~~~

This is a **conditional template**, not a pre-approved decision; replace example numbers with real ones. Good ADRs also document **rejected options** and why, rather than simply naming one database.

### 26.1. Pre-Signoff Checklist

- [ ] Inventoried read/write operations and peak load.
- [ ] Defined mandatory atomicity/consistency/durability rules.
- [ ] Listed candidates passing exclusion gates.
- [ ] Ran POCs using skewed data and representative queries.
- [ ] Tested failures, retries, failovers, and backup/restores.
- [ ] Accounted for TCO and on-call operational ownership.
- [ ] Planned schema migrations and tenant security.
- [ ] Justified every datastore beyond the primary source of truth.
- [ ] Defined staleness contracts and idempotency for projections.
- [ ] Established review triggers and verification criteria.

Not every team needs a 20-page ADR. What matters is **anticipating risks, setting evaluation criteria, and gathering verifiable evidence**.

## 27. Summary

**Choosing a data store based on trends instead of access patterns** starts with a technology name and tries to force domains, queries, and transactions to fit it. A sound approach moves from **access patterns -> invariants and SLOs -> candidate stores -> POCs with representative data/load -> failure and restore tests -> decisions with explicit trade-offs**.

RDBMSs are strong default candidates for relational transactions, constraints, and mixed queries; document, key-value, search, time-series, graph, vector, and analytical stores each shine when **real query patterns** prove their value. No single storage engine fits all data, nor must every app juggle multiple stores just to look modern.

In Java, design **business-driven persistence boundaries**, write repository methods tailored to concrete queries, scope transactions properly, monitor SQL and errors, prove backups/restores, and respect consistency contracts when adding projections. **Never let labels like "SQL", "NoSQL", "cloud-native", or "AI-ready" substitute for evidence of accurate data, fast enough queries, and recoverable systems.**
