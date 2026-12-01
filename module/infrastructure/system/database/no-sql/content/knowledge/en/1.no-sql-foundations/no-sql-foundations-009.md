# Roles of Primary Store, Cache, Search Engine, and Derived Data Sources

An application can use MongoDB, Redis, OpenSearch, and another NoSQL database simultaneously. This does not necessarily mean the application stores four peer copies of data. Each system can assume a **different role**: holding authoritative data, accelerating reads, serving search queries, or building a data view computed from another source.

This is a key part of **NoSQL thinking**: choosing where to store data by responsibility and access pattern, not merely by labels like "document," "key–value," "wide-column," or "graph." **NoSQL is a family of technologies/data models; architectural roles are determined by how the application uses each system.** A product like Redis or MongoDB can fulfill different roles across different systems.

## 1. Distinguishing the Four Roles by Data Ownership

| Role | Question the System Answers | Is the Data Authoritative? | When Data Is Lost, How Is It Handled? | Prominent Requirements |
| --- | --- | --- | --- | --- |
| **Primary store (system of record)** | What is the current, accepted business state? | **Yes**, for the data it owns | Recover from replicas, logs, and backups; business loss may occur if unrecoverable | Correctness, durability, update rules, recovery |
| **Cache** | Can a stored result be returned faster? | Typically **no** | Clear/re-warm or read from primary source | Low latency, TTL, stale eviction, load control |
| **Search engine / index** | Which records match keywords, filters, and relevance? | Typically **no** for core business records | Reindex from primary source or a reliable event stream | Text analysis, indexing, ranking, flexible querying |
| **Derived data source (derived store / read model)** | What is the data transformed, combined, or aggregated to serve a view? | Typically **no** for source events/records | Recompute, resync, or replay events from source | Optimized read model, freshness, synchronization, rebuildability |

These questions help define roles before picking technologies:

1. **Who holds authority over the true value?** If two copies disagree on a product's price, account balance, or order status, which system wins?
2. **Can this store be wiped and rebuilt?** If yes, from which source and how long does it take?
3. **Where does the write path go?** Where must a business write succeed before the application confirms to the user?
4. **How much sync lag is acceptable?** Is a result lagging by 200 ms, 30 seconds, or several minutes acceptable for each screen?

"Primary" here means **primary for a specific data domain**. A system can use one primary store for the product catalog, another primary store for transactions, and multiple secondary stores for reads. There need not be a single database serving as source of truth for the entire application.

## 2. Primary Store: Where Business State Is Decided

### 2.1. Responsibilities

The primary store holds data the business must preserve: customer profiles, products, orders, authoritative events, or device states. It typically ensures:

- **Controlled writes:** validating update conditions, permissions, constraints, versions, or appropriate transactions.
- **Durability:** an acknowledged write must meet configured storage commitments; requires replica, backup, restore, and disaster recovery strategies.
- **Traceability:** knowing who changed what, when, and identifying which version of data is accepted.
- **Accurate reads at decision points:** operations like confirming final price, reserving stock, or deducting inventory must read/write from a source with sufficient consistency guarantees.

For instance, a catalog service may use **MongoDB** as the primary store for product documents:

~~~json
{
  "_id": "product-42",
  "name": "Wooden Desk",
  "price": 1490000,
  "currency": "VND",
  "categoryId": "furniture",
  "version": 7,
  "updatedAt": "2026-10-01T09:00:00Z"
}
~~~

When a seller updates the price, the API writes to the authoritative record; the system only reports success after the write satisfies defined consistency/durability conditions. For concurrent writes, a conditional update on **version** can prevent an older request from overwriting a newer one:

~~~text
UPDATE product-42
SET price = 1390000, version = 8
ONLY IF version = 7

If current version is already 8 or 9:
  → report conflict or reload before editing.
~~~

This is a **concurrency-control concept**, not universal syntax for every NoSQL engine. Exact implementation depends on each database's capabilities (e.g., conditional writes, compare-and-set, transactions, or atomic updates).

### 2.2. Choosing Technology by Business Rules

- **Document databases** like MongoDB suit entities with nested structures, commonly read as documents, with updates that can align to document boundaries.
- **Key–value stores** like DynamoDB suit workloads where access patterns, access keys, scaling requirements, and conditional writes are explicitly designed upfront.
- **Wide-column stores** like Cassandra are often considered for high write throughput and predictable partition/key lookups, with consistency tuned to needs.
- **Graph databases** like Neo4j can serve as the primary store for relationships when the business genuinely owns and mutates those relationships there.

Do not deduce that "NoSQL lacks transactions" or "NoSQL is always eventually consistent." Transaction guarantees, atomicity, read/write consistency, and recoverability **vary by product, operation, configuration, and deployment**. If an invariant spans multiple records, verify precisely whether the system can protect it.

**Tell-tale sign:** if wiping this store leaves no reliable source to reconstruct accepted transactions, it is acting as a primary store.

## 3. Cache: Speeding Up Reads, Accepting Temporary Data

A cache holds results retrievable elsewhere, usually keyed simply. For example, **Redis** caches frequently viewed product details to reduce MongoDB read load:

~~~text
product:42 → {"name":"Wooden Desk","price":1490000,"version":7}
TTL: 60 seconds
~~~

A typical read request follows the **cache-aside** pattern:

~~~text
getProduct(id):
    result = cache.get("product:" + id)
    if result exists:
        return result

    product = primaryStore.get(id)
    if product does not exist:
        return NOT_FOUND

    cache.set("product:" + id, product, ttl = 60 seconds)
    return product
~~~

For updates, a common approach is **write primary store first, then invalidate cache**:

~~~text
updateProduct(id, newPrice, expectedVersion):
    primaryStore.updateConditionally(id, newPrice, expectedVersion)
    emit signal / invalidate cache["product:" + id]
    return primaryStore write result
~~~

This describes the business flow; **writing to primary and deleting cache are not automatically atomic**. If cache deletion fails, the cache can serve stale data until TTL expires or another sync mechanism repairs it. Choose a strategy based on stale-data tolerance:

| Strategy | How It Works | Trade-Offs |
| --- | --- | --- |
| **Cache-aside** | Application reads cache; on miss, reads primary and populates cache | Easy to adopt, requires handling misses and invalidation |
| **Read-through** | Cache layer invokes loader automatically on miss | Simplifies app code but depends on cache/adapter capabilities |
| **Write-through** | Writes through cache layer while synchronously updating durable store per contract | Adds write latency; must understand partial failure cases |
| **Write-behind / write-back** | Writes to cache first, flushes to durable store later | Can speed up writes yet raises data-loss/lag risk; unsuitable by default for critical transactions |

Common operational issues:

- **Stale cache:** TTL is a relative expiration bound, not instant freshness. Event-driven invalidation, versioning, or reading back from primary reduces drift.
- **Cache stampede:** many requests simultaneously missing a popular key overload the primary store. Mitigate with request coalescing, short single-flight locks, jittered TTLs, or cache warming.
- **Cache penetration:** repeated lookups for non-existent keys. Mitigate with short-TTL negative caching and rate limiting, depending on the case.
- **Cache eviction / outage:** entries can vanish before TTL due to memory eviction policies; applications need a primary fallback path and load shedding if cache fails.
- **Related data changes:** one source value may appear under many cache keys; track dependent keys or use version/namespace prefixes to avoid stale remnants.

**A product is not locked into one role:** Redis has persistence mechanisms and data structures enabling it to act as a primary store in some problems. Whenever Redis holds data that cannot be reconstructed elsewhere, evaluate it as a **primary store** for durability, data loss, backups, and recovery; never assume Redis automatically means "just a cache."

## 4. Search Engine: Optimizing "Which Records Are Relevant?"

Primary stores excel at lookups by ID, key, partition, or known predicate sets. Users, however, often want to:

- Search "small wooden desk for bedroom" without typing the exact product title.
- Filter by price, category, attributes; sort by relevance.
- Fuzzy match, tokenize, normalize accents/diacritics, apply synonyms, autocomplete, and compute facets.

A **search engine** such as Elasticsearch or OpenSearch organizes data to answer these queries. It builds an **inverted index** (mapping tokens to documents containing them), alongside structures for filtering, aggregation, and ranking.

For example, from the primary store:

~~~json
{
  "id": "product-42",
  "name": "Wooden Desk",
  "description": "Compact desk for bedroom use",
  "price": 1490000,
  "category": "furniture"
}
~~~

The system indexes search documents with selected/enriched fields tailored for querying. When a user searches "small bedroom desk," the engine returns IDs, relevance scores, and snippets; the API uses those IDs to load details.

**What must stay separated:** a search index is usually only a **query-serving copy**, updated asynchronously after the primary store changes. Therefore:

1. Results may briefly show a newly hidden/deleted product or an old price.
2. Relevance scores are not business truth rules.
3. During purchase, reservation, or payment, **re-verify price, access rights, status, and stock from the authoritative source**.
4. If the index is corrupted or lost, you must be able to **reindex** from primary or retained historical data.

A search engine can be designed as the primary store for certain search/log datasets, yet then you must deliberately take on **primary-store** responsibilities for storage, backups, and consistency. Supporting document writes/deletes does not automatically make an engine the source of truth for an entire business domain.

## 5. Derived Data Sources: Building New Views from Source Data

**Derived data** is data **produced from one or more authoritative sources** via transformation, aggregation, enrichment, or re-sorting. In architecture, a "derived data source" is often called a **derived store, materialized view, projection, or read model**, depending on design.

For example, the catalog holds source data per product, yet the seller dashboard needs:

~~~json
{
  "sellerId": "seller-9",
  "activeProductCount": 132,
  "minimumPrice": 99000,
  "categories": ["furniture", "lighting"],
  "lastCatalogUpdate": "2026-10-01T09:00:00Z"
}
~~~

This summary **is not a source product**. It is computed across many products. Storing it separately lets the seller page do one read instead of scanning and aggregating hundreds of documents on every request.

Common derived forms:

- **Read models for CQRS:** read-only models structured differently from command-handling models; e.g., a document pre-combining order, customer, and shipping status to render a tracking screen.
- **Summary tables/documents:** product counts, daily revenue, activity statistics by seller or region.
- **Denormalized copies:** combining data from multiple sources to optimize a single query or screen.
- **Relationship or recommendation graphs:** building edges/recommendations from authoritative events and entities.

**A search index is also a form of derived data** when built from source data. We still name "search" separately because its goals and query mechanics are specialized. Similarly, a cache can hold precomputed values, yet differs by **lifecycle contract**: caches are freely evictable, whereas read models are maintained longer-term with explicit update and rebuild pipelines.

### 5.1. How Are Derived Copies Updated?

Three common approaches:

| Update Method | Example | Limits to Remember |
| --- | --- | --- |
| **Scheduled batch** | Recompute sales metrics every night | Easy to implement; stale between runs |
| **Change Data Capture (CDC)** | Stream committed changes from primary store | Requires tracking offsets, ordering, schema changes, and initial snapshot seeding |
| **Business events** | ProductUpdated, OrderPaid processed by consumers | Must guarantee reliable event publishing and safe reprocessing |

A classic bug:

~~~text
1. Write succeeds in primary store.
2. Call message broker to publish ProductUpdated.
3. Application crashes before step 2.
→ Primary changed, yet search/read model never receives the event.
~~~

A common solution is the **transactional outbox**: write business data and an outbox record **within the same transaction boundary supported by the primary store**, then a separate worker forwards outbox entries to the message broker. This closes the gap between committing data and recording intent to publish; it **does not automatically guarantee exactly-once consumption**. Consumers must handle duplicate deliveries and out-of-order messages.

Example event with identity and version:

~~~json
{
  "eventId": "evt-901",
  "eventType": "ProductPriceChanged",
  "productId": "product-42",
  "version": 8,
  "price": 1390000,
  "occurredAt": "2026-10-01T09:01:00Z"
}
~~~

A consumer can track the latest applied version per product and ignore duplicate/stale events. However, for **delta** events (such as "decrement 1 unit"), you cannot casually skip missing versions: you must detect gaps, re-read snapshots, or replay full history. **Idempotency**, per-entity ordering, bounded retries, dead-letter queues, and **backfill/rebuild** capabilities are integral to derived-store design.

### 5.2. Consistency Between Primary Source and Derived Copy

If an order is written to the primary store at **10:00:00** and the read model receives the event at **10:00:02**, the summary screen can lag by two seconds. That delay is **synchronization lag** (replication/projection lag); this is an illustrative example, not a fixed SLA.

Specify freshness by business need:

- View count analytics: a few minutes of lag may be acceptable.
- Newly created orders list: should provide **read-your-writes** or temporarily read from primary so users see their own actions.
- Stock / reservations / payments: validate conditions directly at the authoritative store with sufficient atomicity/transactions.

A read model that is fast yet lags by 3 seconds may be great for a dashboard while completely unsuitable for deciding whether to sell the last item.

## 6. End-to-End Flow: An E-Commerce Application

Suppose an application uses:

- **MongoDB** as the primary store for the product catalog.
- **Redis** caching details of frequently viewed products.
- **OpenSearch** for full-text search, filtering, and ranking.
- **A derived NoSQL collection** storing statistics by seller and category.

~~~mermaid
flowchart TD
    W["Product update API"] --> P[("MongoDB\nPrimary store")]
    P --> O["Outbox / CDC"]
    O --> E["Change stream"]
    E --> S[("OpenSearch\nSearch index")]
    E --> V[("NoSQL projection\nSeller stats")]
    E --> I["Cache invalidation message"]
    I --> C[("Redis\nDetail cache")]
    R["Detail read API"] --> C
    R -->|"Cache miss: read source"| P
    Q["Search API"] --> S
    D["Summary page API"] --> V
~~~

What happens when a seller updates a product's price:

1. The API validates preconditions and writes the new price and version to **MongoDB**. This is the authoritative business step.
2. Outbox/CDC pushes the committed change to the stream. The indexer updates **OpenSearch**, the projection builder updates statistics, and the invalidation event evicts the corresponding cache key.
3. During the sync window, a **search** request may still return the old price while a **direct read from the primary store** already sees the new price.
4. When a customer clicks buy, the application fetches the accepted price and order conditions from the **authoritative source**, never relying solely on index or cache contents.

A pragmatic division of responsibility is: **authoritative writes at primary; frequent reads via cache; keyword queries via search; aggregated views via projections**. Every store does not need the same data model or the same consistency guarantees.

## 7. Designing for Failures and Recovery

| Incident | Primary Impact | Appropriate Response |
| --- | --- | --- |
| Cache expires, evicts, or Redis briefly goes down | Slower reads; load spikes on primary | Controlled fallback, load shedding, cache warming |
| Search index lags behind updates | Search results briefly stale/missing | Monitor indexing lag, retry/reindex, re-verify data at transaction time |
| Projection consumer stalls | Dashboards/read models lag | Monitor consumer lag, handle retries/DLQ, replay from checkpoint or backfill |
| Duplicate or out-of-order events | Risk of double counting or backward state overwrites | Use event IDs, version/offset checks, idempotent updates, gap recovery |
| Primary store fails or loses data | Direct impact on business correctness and integrity | Planned failover, backup/restore, verify RPO/RTO and recoverability |

**RPO (Recovery Point Objective)** is the maximum acceptable data loss upon recovery; **RTO (Recovery Time Objective)** is the target recovery time. These two metrics are especially critical for the primary store because caches, search indexes, and projections **cannot automatically replace** lost authoritative history.

Do not only monitor whether servers are "running." For replicated/derived stores, track **newest data age, queue/consumer lag, retry counts, dead-letter queue counts, reindex duration**, and drift between projections and primary. A system still returning HTTP 200 while serving severely stale derived data can still fail product requirements.

## 8. Choose Roles First, Databases Second

When designing a feature, follow this sequence:

1. **Identify entities and invariants:** which data must never be lost, and which conditions must always hold?
2. **Assign ownership of each dataset:** which service/store may accept mutation commands? Where do other stores get their copies?
3. **List read paths:** ID lookup, key lookup, text search, multi-attribute filtering, aggregation, relationship traversal?
4. **Define required freshness:** which operations allow eventual consistency, and which need the latest committed data?
5. **Design sync and recovery:** cache invalidation, outbox/CDC, idempotency, reindexing, rebuilds, backups.
6. **Pick products last:** MongoDB, DynamoDB, Redis, Cassandra, Neo4j, OpenSearch… based on real capabilities and expected workload, not on "which NoSQL is fastest."

### Confusions to Avoid

- **"Redis is always a cache."** False: role depends on whether data can be rebuilt and on storage guarantees.
- **"OpenSearch already holds all fields, so we can drop the primary store."** Invalid deduction: query power does not replace invariants, transactions, and recovery policies of an authoritative store.
- **"Once written to the database, every screen must show it immediately."** Untrue when async caches, indexes, or projections exist; specify freshness explicitly.
- **"Derived data is just temporary data."** Not necessarily: projections can be long-lived and product-critical, yet need rebuild and reconciliation procedures from source.
- **"Each role requires a separate technology."** Not required: one technology can serve multiple roles as long as responsibility boundaries and guarantees are clear.
- **"Every copy must be strongly consistent."** Strong sync overhead may be unnecessary for search/analytics; yet never use stale copies to decide transactions requiring strict accuracy.

## 9. Scenario Exercise

A booking system has three screens: **(A)** confirming room availability and reserving a room, **(B)** searching rooms by location and amenities, **(C)** counting monthly bookings. The room detail page is viewed very frequently.

Identify the role and consistency level for each requirement:

| Requirement | Appropriate Role | Reason |
| --- | --- | --- |
| (A) Reserve room, prevent two guests double-booking | **Primary store** with suitable conditional writes / transactions | Enforces business invariants that must hold at commit time |
| (B) Search rooms by description and filters | **Search index** | Supports tokenization, relevance, multi-filtering; re-verify availability before booking |
| (C) Count bookings per month | **Derived projection / aggregation** | Computed from booking events, optimized for dashboard reads; tolerates published lag |
| Frequent reads of detail page | **Cache** in front of primary store | Cuts latency/load; requires TTL and invalidation when price or content changes |

The deciding question is: **"If the stores give different answers, which store has authority to decide this business action?"** The answer can differ for each data type and usage flow. Recognizing that boundary lets you harness NoSQL's strengths while preserving system correctness.
