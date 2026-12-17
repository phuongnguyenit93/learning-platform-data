# Distinguishing Databases from Caches and Dedicated Search Engines

> **Chapter:** Database Architecture  
> **Module:** `DATABASE_FUNDAMENTALS` — foundations of database management systems, data models, SQL, transactions, concurrent access, indexing, and selecting, connecting, and operating storage components.  
> **Running Scenario:** An online store stores product records, serves heavy product-page traffic, and lets shoppers search by keywords.

A **database**, a **cache**, and a dedicated **search engine** may all store portions of the same product information. However, they solve **three different jobs**:

- **Database:** manages business data and consistent state updates.
- **Cache:** cuts access time and cost by retaining results likely to be reused.
- **Dedicated search engine:** builds index structures tailored for content matching, filtering, relevance ranking, and result navigation.

Understanding **where authoritative data lives**, **which copies may lag**, and **how failure of each component affects the business** is fundamental to choosing the right architecture.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish the roles, access methods, and consistency characteristics of databases, caches, and search engines.
2. Identify the **source of truth** in a given scenario.
3. Explain caching strategies: **cache-aside, read-through, write-through, write-behind**.
4. Understand **cache hit/miss**, **TTL**, **eviction**, **invalidation**, stale data, and **cache stampede**.
5. Describe how search engines use **inverted indexes**, text analysis, and relevance scoring.
6. Propose a write and sync pipeline from database to search index using **transactional outbox / CDC**.
7. Select the right component for SQL queries, fast lookups, text search, and analytical reports.

## 2. One Product, Three Very Different Needs

Suppose the system stores this product:

| Attribute | Value |
|---|---|
| `product_id` | `P042` |
| `sku` | `MOU-BT-042` |
| `name` | Chuột Bluetooth không dây |
| `description` | Chuột không dây, kết nối Bluetooth, pin sạc |
| `current_price_vnd` | 300.000 |
| `stock_on_hand` | 8 |
| `is_active` | `true` |

Three requests arrive at the system:

**Request A — Buy 2 mice:** The system must know the exact confirmed price, verify available stock, create the order, and deduct or reserve inventory safely across concurrent buyers. This is **transactional writing and consistency enforcement**.

**Request B — Repeatedly view the product page:** Within minutes, thousands of views hit the same product page, returning largely identical content. This is an opportunity for **caching**.

**Request C — Search "chuột bluetooth sạc pin":** The user does not know the product ID; they search by words or phrases, possibly out of order or with typos, and expect ranked results. This is a job for a **search engine**.

All three requests refer to `P042`, yet their needs for **correctness**, **freshness**, **query semantics**, and **latency** differ dramatically. Do not lump all three into "just one place to store data."

## 3. Quick Comparison Table

| Criterion | Database | Cache | Dedicated Search Engine |
|---|---|---|---|
| Core question | "What business data exists and how does it change?" | "Which results should be re-read ultra-fast?" | "Which documents best match search intent?" |
| Typical role | Authoritative source of truth | Copy / derived value for speed | Index and representation tuned for search queries |
| Data organization | Tables, documents, key-value, graphs, etc., per DBMS | Key-value, objects, pages, query results, etc. | Documents, fields, tokens, inverted indexes, etc. |
| Prominent access | Key reads/writes, SQL, joins, transactions | `GET` by key, TTL, serving repeated content | Full-text, filters, relevance, autocomplete, facets |
| Required freshness | Per DBMS guarantees and replica/transaction usage | May be stale within an accepted window | Index may lag behind source updates |
| On component data loss | Must recover from backups/logs or durable mechanisms | Typically recomputable or reloadable from source | Index can typically be rebuilt from source |
| Common techniques | Constraints, transactions, indexes, backups, replication | TTL, eviction, invalidation, cache-aside | Analyzers, inverted indexes, scoring, indexing pipelines |

These are **common architectural roles**, not rigid limits on specific products. Redis supports persistence and can act as a primary database for certain use cases. PostgreSQL supports full-text search. Some search engines support document storage and updates. Distinguish components by **the responsibility your architecture assigns to each**, not by vendor brand names.

## 4. Reference Architecture: Source of Truth, Cache, and Search Index

```mermaid
flowchart TD
    U["User / App"] --> API["API / Product Service"]

    API -->|"Read by ID: check cache"| C[("Cache<br/>product:P042")]
    C -. "cache miss" .-> API

    API -->|"Transactional read/write<br/>orders, price, stock"| DB[("Database<br/>primary data source")]
    DB -->|"Write transaction + event"| OB[("Outbox<br/>inside database")]
    OB -->|"Worker / CDC"| SW["Index synchronizer"]
    SW --> SE[("Search index")]

    API -->|"Keyword search"| SE
    API -->|"Populate / invalidate cache"| C
```

**Read-by-ID flow:** `API → cache`; if missing or unavailable, `API → database`, optionally populating cache with an appropriate TTL.

**Content-search flow:** `API → search index` to obtain candidate IDs and relevance rankings, optionally enriching from database or cache. At **checkout/payment**, always verify authoritative data within the business workflow.

**Update flow:** transaction commits authoritative changes to the database; afterward, cache entries are invalidated and events flow to the search synchronizer. Updating derived stores occurs **post-transaction** and requires retries and monitoring.

In the diagram, the **outbox lives inside the same database and commits in the same transaction as the business update**. Arrows indicate logical flow, not instant synchronous propagation across every component.

## 5. Database: Enforcing Business Truth and Rules

The database manages data that must persist reliably, support structured lookups, and update under strict business rules. Example in PostgreSQL:

```sql
CREATE TABLE products (
    product_id TEXT PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    current_price_vnd BIGINT NOT NULL
        CHECK (current_price_vnd >= 0),
    stock_on_hand INTEGER NOT NULL
        CHECK (stock_on_hand >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    version BIGINT NOT NULL DEFAULT 1,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO products
    (product_id, sku, name, description, current_price_vnd, stock_on_hand)
VALUES (
    'P042',
    'MOU-BT-042',
    'Chuột Bluetooth không dây',
    'Chuột không dây, kết nối Bluetooth, pin sạc',
    300000,
    8
);
```

Rules enforced directly by the database here:

- `product_id` is the primary key, uniquely identifying each item.
- `sku` prevents duplicates via `UNIQUE`.
- Price and stock cannot go negative via `CHECK`.
- Required columns always hold values via `NOT NULL`.

When a user orders 2 units, a safer update than "read stock then subtract" is:

```sql
BEGIN;

UPDATE products
SET stock_on_hand = stock_on_hand - 2,
    version = version + 1,
    updated_at = now()
WHERE product_id = 'P042'
  AND is_active = TRUE
  AND stock_on_hand >= 2
RETURNING product_id, stock_on_hand, current_price_vnd, version;

-- Application must confirm UPDATE returned exactly one row.
-- If no row returned, ROLLBACK and report out-of-stock / unavailable.
-- If one row returned, insert order and line items in the same transaction.

COMMIT;
```

This **illustrates atomic stock deduction**, not a full checkout flow. Real code commits only after order, line items, and all mandatory steps succeed; any failure triggers `ROLLBACK`. Prices recorded on the order must be locked inside the transactional workflow—never trust prices sent from the browser.

Mechanisms like locks, isolation levels, transactions, indexes, backups, and restores sit at the heart of **operating a DBMS**. Across NoSQL systems, equivalent capabilities vary in scope and guarantees.

### Databases Have Indexes Too

You can create a B-tree index for structured filtering:

```sql
CREATE INDEX idx_products_active_price
ON products (is_active, current_price_vnd);
```

PostgreSQL automatically creates indexes for `PRIMARY KEY` and `UNIQUE`, so do not add redundant B-trees on `product_id` or `sku`. Database indexes are **internal lookup-acceleration structures**, **not** equivalent to a standalone search engine. Still, a database can offer multiple index types, including full-text indexes.

## 6. Cache: Retaining Reusable Results to Cut Read Cost

Caches typically hold **copies**, **computed results**, or **pre-built representations**. They help when:

- Many users read the same product, catalog, or configuration.
- Expensive calculations, JOINs, or aggregations repeat frequently.
- Short staleness windows before updates appear are acceptable.
- You need to shield the database from high-frequency read load.

Caches can reside in **application process memory**, shared Redis/Memcached clusters, browsers, or CDNs. Each tier has distinct sharing scopes, lifetimes, invalidation paths, and security considerations.

### 6.1. Cache Hit, Cache Miss, and TTL

Suppose the cache key is `product:v1:P042`.

- **Cache hit:** valid entry found; system serves the cached result.
- **Cache miss:** key absent, expired, or unusable; system fetches from the source.
- **TTL (time to live):** maximum retention duration before expiration, e.g., 60 seconds.
- **Eviction:** active removal of entries by the cache (e.g., under memory pressure), even before TTL expires.

Example Redis CLI commands:

```bash
SET product:v1:P042 '{"productId":"P042","name":"Chuột Bluetooth không dây","priceVnd":300000}' EX 60
GET product:v1:P042
TTL product:v1:P042
DEL product:v1:P042
```

`EX 60` sets a 60-second expiration, not a guarantee the entry stays for a full 60 seconds: memory eviction can remove it earlier. After `DEL`, the next read must re-fetch data. Without Redis, a cache can simply be an in-memory map inside an app; the principles stay the same.

### 6.2. Cache-Aside: The Most Common Pattern

The application explicitly checks the cache and populates it on miss:

```mermaid
sequenceDiagram
    participant User as Client
    participant API as API
    participant Cache as Cache
    participant DB as Database

    User->>API: GET /products/P042
    API->>Cache: GET product:v1:P042
    alt Cache hit
        Cache-->>API: Cached value
    else Cache miss
        API->>DB: SELECT product P042
        DB-->>API: Current data
        API->>Cache: SET product:v1:P042 with TTL
    end
    API-->>User: Product details
```

Illustrative pseudocode:

```javascript
async function getProduct(productId) {
  const key = "product:v1:" + productId;

  try {
    const cached = await cache.get(key);
    if (cached !== null) return JSON.parse(cached);
  } catch (error) {
    // Cache unavailable: fall back to primary source.
    logCacheFailure(error);
  }

  const product = await db.findProductById(productId);

  if (product !== null) {
    try {
      await cache.set(key, JSON.stringify(product), { EX: 60 });
    } catch (error) {
      logCacheFailure(error);
    }
  }

  return product;
}
```

This pseudocode is not tied to a specific Node.js client. Caching `product === null` is omitted for simplicity; production systems may use **negative caching** with short TTLs to absorb repeated lookups for nonexistent IDs.

**Correctness note:** even if a cache returns data, prices and inventory used to finalize checkout must still be checked and locked against the authoritative source per business rules.

### 6.3. Other Caching Strategies

| Strategy | Who Populates/Writes Cache? | Strengths | Key Risks |
|---|---|---|---|
| **Cache-aside (lazy loading)** | App checks cache, reads DB on miss, populates cache | Caches only actually requested items; simple to implement | Stale data; cold-miss latency; requires invalidation |
| **Read-through** | Cache layer fetches from source on miss | Hides miss-handling boilerplate from app | Depends on cache–source integration support |
| **Write-through** | Writes go via cache layer, updating source and cache per policy | Cache stays updated along the write path | Higher write latency; must handle partial failures between stores |
| **Write-behind (write-back)** | Writes to cache/queue first, flushes to source later | Lowers write latency when engineered safely | Data loss for pending writes, ordering drift, complex durability |

**Write-through is not automatically an atomic transaction across DB and cache.** Across two separate systems, mid-flight network errors can still leave them out of sync. **Write-behind** especially demands durable queues, retries, deduplication, and recovery plans; never use it casually to confirm payments or reserve stock without rigorous guarantees.

### 6.4. Invalidation and Stale Data

Suppose `P042` costs 300,000 VND and is cached for 60 seconds. An admin updates the database price to 320,000 VND. Until the cache is invalidated, users may keep seeing 300,000 VND.

Three commonly combined techniques:

1. **Short TTL:** caps how long stale data normally persists when caching runs normally.
2. **Delete or update cache after DB commit:** e.g., `DEL product:v1:P042`.
3. **Versioning:** store and verify `version`/update timestamps, or embed versions into cache keys to block stale overwrites.

TTL only sets a **configured age bound**, not a guarantee that every read is fresh. Slow replicas, failed jobs, or post-invalidation races can still expose stale entries without extra guards.

Watch closely for this **race condition**:

```text
T1: API-A hits a cache miss, reads product version=4 from DB.
T2: API-B updates DB to version=5 and deletes cache.
T3: API-A finishes and writes version=4 into cache.
T4: Subsequent users receive version=4 (stale).
```

Simply doing "DEL cache after every DB write" does not eliminate all races. Depending on strictness required, solutions include version-checked cache fills, cache mutations that reject older versions, serialized key/version updates, ordered invalidation, or tolerating staleness within TTL bounds. When price/stock must be exact, **never let the cache make the final decision**.

### 6.5. Cache Stampede and Hot Keys

When a popular ("hot") product expires from cache, thousands of concurrent requests miss simultaneously and slam the database: a **cache stampede**. Mitigations include:

- **Single-flight / request coalescing:** allow only one request to reload a key while concurrent callers await its result.
- **TTL jitter:** randomize expiration times so keys do not expire in synchronized waves.
- **Stale-while-revalidate:** serve slightly stale data briefly while refreshing asynchronously (only where staleness is permitted).
- **Rate limiting and graceful degradation:** shield the database during cache loss.
- **Pre-warming:** proactively populate ultra-hot keys when needed.

Cache hit ratio can be calculated as:

\[
\text{Hit ratio}=\frac{\text{hits}}{\text{hits}+\text{misses}}
\]

A high hit ratio is only valuable if **results are business-valid** and actually reduce latency/load. Alongside hit ratio, track p95/p99 latency, miss rate, reload latency, evictions, cache errors, and DB fallback load.

## 7. Dedicated Search Engines: Content Matching and Relevance

A database answers `WHERE product_id = 'P042'` rapidly via an index. Yet for "chuột bluetooth sạc pin," the requirement is finding **multiple likely matching candidates** when the user does not know any ID.

Search engines like Elasticsearch or OpenSearch organize records as **documents** and build **inverted indexes** over text fields.

### 7.1. How Does an Inverted Index Work Intuitively?

Instead of scanning every document sequentially to check for keywords, the engine maintains a mapping roughly like:

| Processed Token | Documents Containing Token |
|---|---|
| `chuột` | `P042`, `P063` |
| `bluetooth` | `P042`, `P077` |
| `sạc` | `P042`, `P090` |
| `bàn` | `P005` |

When a user enters "chuột bluetooth," the engine looks up candidate document lists for those tokens and scores relevance rather than reading every product description one by one.

In practice, search engines run **analyzers** to turn text into tokens: normalization, tokenization, stop-word filtering, stemming/variants, etc. For Vietnamese, splitting purely on whitespace can fall short—compound terms like "không dây" and "bàn phím" carry combined meaning. Search quality depends on analyzer setup, data quality, language nuances, and relevance testing.

### 7.2. Search Is More Than Exact Substring Matching

Dedicated search engines typically support:

- **Full-text search:** matching documents by word/phrase content.
- **Relevance scoring:** ranking better matches higher, commonly via algorithms like BM25 and field weights.
- **Autocomplete and prefix search:** suggestions as users type partial words.
- **Fuzzy matching:** tolerating configurable spelling variations or typos.
- **Filters:** narrowing by category, active status, price range.
- **Facets/aggregations:** counts grouped by brand, price band, or category.

All of these require a deliberately designed **search schema, analyzers, and indexing pipeline**; installing a search engine alone does not magically produce great results.

Example document **for search and display**:

```json
{
  "product_id": "P042",
  "name": "Chuột Bluetooth không dây",
  "description": "Chuột không dây, kết nối Bluetooth, pin sạc",
  "category": "Phụ kiện",
  "is_active": true,
  "display_price_vnd": 300000,
  "source_version": 1
}
```

`display_price_vnd` is intentionally named: it is a price **for display/filtering**, which may lag behind database price updates. Checkout pricing must come from the authoritative transactional workflow.

Illustrative Elasticsearch/OpenSearch DSL query:

```json
{
  "size": 10,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "chuột bluetooth",
            "fields": ["name^3", "description"]
          }
        }
      ],
      "filter": [
        { "term": { "is_active": true } }
      ]
    }
  }
}
```

The query boosts `name` by `^3` over `description`. Actual ordering depends on mappings, analyzers, scoring, and indexed contents; you cannot deduce exact ranking from the JSON alone. Price filters may likewise reflect slight sync lag.

### 7.3. Why Might SQL `LIKE` or Standard Indexes Fall Short?

A basic SQL query:

```sql
SELECT product_id, name
FROM products
WHERE name ILIKE '%bluetooth%';
```

This works fine for small datasets and simple needs. At scale, multi-token matching, relevance ranking, typo tolerance, and faceting can get complex. Still, PostgreSQL includes **full-text search**, **GIN** indexes, and extensions such as `pg_trgm` (when installed), so a relational database can handle many search workloads effectively.

**There is no rule saying "every search feature requires Elasticsearch."** Decide based on query complexity, data volume, update rate, relevance requirements, operational cost, and benchmarks.

## 8. Synchronizing the Database and Search Index

A search index is normally a **derived representation built from source data**—never turn it into the sole decision maker for orders, checkout prices, or stock unless explicitly architected and guaranteed for that role.

Suppose an admin updates `P042` price from 300,000 to 320,000 VND:

1. App updates the database price and issues `COMMIT`.
2. Stale product cache entries are deleted or safely refreshed.
3. The search index receives the update so displayed prices and price-range filters stay accurate.
4. During sync lag, users **may still see** the old price in search results.
5. At checkout, the system **reads/locks/finalizes price from the authoritative source** and notifies the customer if the price changed.

If the DB write succeeds while the search update fails, search stays stale. If search updates first and the DB write fails, the index displays unconfirmed changes. This is the **dual-write** problem across two independent stores.

### 8.1. Why Use a Transactional Outbox?

Inside the same database transaction, update the product and insert an event into an outbox table. A worker processes events asynchronously after commit.

```mermaid
sequenceDiagram
    participant Admin as Admin
    participant API as API
    participant DB as Database + Outbox
    participant Worker as Worker / CDC
    participant Search as Search Index
    participant Cache as Cache

    Admin->>API: Update price of P042
    API->>DB: BEGIN; UPDATE + INSERT outbox; COMMIT
    DB-->>API: Success
    API->>Cache: DEL product:v1:P042
    Note over API,Cache: If cache delete fails, rely on retry/TTL
    DB-->>Worker: Committed outbox event
    Worker->>Search: Upsert P042 with source version
    Search-->>Worker: Acknowledged
    Worker->>DB: Mark event processed
```

Example PostgreSQL outbox table:

```sql
CREATE TABLE product_search_outbox (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id TEXT NOT NULL,
    product_version BIGINT NOT NULL,
    event_type TEXT NOT NULL
        CHECK (event_type IN ('upsert', 'delete')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at TIMESTAMPTZ
);

CREATE INDEX idx_search_outbox_pending
ON product_search_outbox (event_id)
WHERE processed_at IS NULL;
```

Update price and emit the event **in the same transaction**:

```sql
BEGIN;

WITH changed AS (
    UPDATE products
    SET current_price_vnd = 320000,
        version = version + 1,
        updated_at = now()
    WHERE product_id = 'P042'
    RETURNING product_id, version
)
INSERT INTO product_search_outbox
    (product_id, product_version, event_type)
SELECT product_id, version, 'upsert'
FROM changed;

-- Application verifies exactly one product was updated.
COMMIT;
```

If the transaction rolls back, **both the product update and outbox event** are aborted. Once committed, the event stays safely in the database so the worker can retry even if the search engine is temporarily down.

**An outbox alone does not guarantee exactly-once index updates.** A worker might apply an update and crash before marking `processed_at`; on restart, it replays that event. Therefore, the sync worker must be **idempotent**.

### 8.2. Handling Ordering, Replays, and Product Deletions

A solid minimal worker design needs:

- **At-least-once + idempotency:** re-applying the same event leaves the index accurate.
- **Version checks:** never allow an older event to overwrite a newer version already indexed. Use engine version controls or per-`product_id` serialization.
- **Per-entity ordering:** prevent a delayed v4 update from overwriting v5.
- **Deletion / tombstones:** when a product is discontinued or deleted, ensure delete events remove it so stale items do not linger—and older upserts cannot resurrect deleted documents.
- **Retries with backoff, dead-letter/quarantine, and alerts:** handle persistent failures instead of silently dropping events.
- **Reindexing / reconciliation:** periodically or on demand, rebuild or diff the index against the database source to heal drift.

An alternative to polling an outbox is **CDC (Change Data Capture)**, reading change streams from database logs to update the index. CDC must likewise solve ordering, initial snapshots/bootstrapping, offsets, duplicates, schema evolution, and disconnects.

**Sync latency** should be measured from source commit until the update is **searchable** in the index. When the worker finishes sending a document is not necessarily when queries see it, because search engines also have refresh intervals.

## 9. Consistency and Freshness: What Can Tolerate Delay?

Not every screen needs the same consistency level. Good architecture explicitly specifies **which data may lag, by how much, and how the system responds**.

| Scenario | Source for Final Decision | Tolerates Lagging Copy? |
|---|---|---|
| Confirming price & quantity at checkout | Database & transactional workflow | **No** for order confirmation |
| Deducting stock, processing payment | Authoritative transactional source | **No** for money/stock mutations |
| Product detail display page | DB or freshness-bounded cache | Often **yes**, per display rules |
| "Related products" recommendations | Cache/search derived data | Often **yes**, within bounds |
| Keyword search and ranking | Search index | Usually tolerates short lag |
| Reconciled revenue reports | Finalized transactional source, governed ETL | Analytical data may lag by schedule, but needs reconciliation |

**Strong consistency** within an operation or transaction lets apps rely on committed state. **Eventual consistency** means copies converge once changes propagate and apply cleanly; it neither promises **how fast** nor excuses ignored sync failures. Some flows also require **read-your-writes**: an admin editing a product expects to see their own edit right away, requiring a direct primary read or version token.

Important warning: databases themselves may use **asynchronous read replicas**, so "reading from the database" does not guarantee latest state if your query hits a replica. Know exactly where reads route and what consistency guarantees hold.

## 10. When a Component Fails

| Failed Component | Visible Impact | Common Mitigation |
|---|---|---|
| **Cache unreachable** | Cache misses spike, API slows, DB load jumps | Bounded fallback to DB, short timeouts, circuit breakers, rate limits |
| **Search engine down** | Keyword search unavailable or relevance drops | Clean error/degraded mode; simple fallback search only if designed and load-tested |
| **Primary database down** | Cannot finalize consistent writes; source reads impacted | Failover/restore per design; never finalize money/stock from stale caches |
| **Search sync pipeline stalled** | Search still responds, yet results grow stale | Monitor backlog/lag, retries, alerts, recovery, and reindexing |
| **Cache full / heavy evictions** | Hit ratio drops, DB takes extra load | Tune capacity, TTLs, key design, hot-key mitigation |
| **Out-of-order update events** | Index may revert to older values | Versioning, idempotency, per-entity ordering, reconciliation |

When the primary database fails, the app may still serve **permitted public read-only content** from caches or search; never mistake that for being able to safely complete transactions. **Read availability during faults** and **safe transactional writes** are separate requirements.

## 11. Data Protection and Operations

Never skip security and operations for caches or search indexes just because they are "only copies." They can hold the same sensitive data as the database.

**Access control:** enforce user, tenant, and role boundaries when reading from cache or search. A cache key containing only `productId` works for public items; for carts, per-customer pricing, warehouse-specific stock, or personal info, keys must incorporate full access scope or re-verify permissions before returning results.

**Sensitive data:** never push passwords, secret tokens, payment card details, or unnecessary personal data into search indexes or cached responses. Enforce retention limits and synchronized deletion/anonymization across copies.

**Recoverability:** the primary database needs backup policies and tested restores. Caches can usually reload, though you need plans against cold-cache overload. Search indexes can rebuild from source, yet rebuild duration and source load must be estimated; some systems still take search snapshots for faster recovery.

**Observability:** monitor slow DB queries, lock waits, API p95/p99 latency, cache hits/misses and evictions, search query latency, indexing errors, outbox backlogs, and **index freshness lag**. Tie alerts to user impact, not just CPU/RAM.

**Cost:** adding caches and search engines adds infrastructure, deployments, schema management, monitoring, permissions, backups, incident debugging, and testing effort. Add them only when proven necessary by requirements and measurements.

## 12. Picking the Right Tool by Query Pattern

| Application Question | Starting Choice | Why? |
|---|---|---|
| "Which orders belong to customer `C012`?" | Database with foreign keys/indexes | Structured relational lookup tied to business state |
| "Are 2 units of `P042` available to sell?" | Database with conditional update in a transaction | Needs consistent decision under concurrent writes |
| "Page `P042` is viewed thousands of times per minute?" | Cache in front of DB | Repeated reads; offloads DB read traffic |
| "Find Bluetooth rechargeable mice with fuzzy keyword matching?" | Dedicated search engine, or DB full-text index at modest scale | Needs text analysis, ranking, and filters |
| "Monthly total revenue across a full year?" | SQL / OLAP / data warehouse depending on scale | Analytical aggregation and reconciliation rules |
| "Who connects to a risky device within three hops?" | Graph DB or recursive SQL depending on data/queries | Multi-hop relationship traversal |
| "Filter active products priced under 500,000 VND?" | Indexed database, optionally cached if repeated | Structured predicates; standalone search may be unnecessary |

A **data warehouse** is likewise **not synonymous** with a cache or search engine: it optimizes multi-period/multi-source analytics and aggregations, usually with scheduled ingestion and shared metric definitions.

### When You Do Not Yet Need a Separate Cache or Search Engine

Start with a well-designed database, parameterized queries, sensible indexes, and query bounds. Measure **frequency**, **latency**, **search complexity**, and **real load**. If the bottleneck is simply a SQL query missing an index, adding a cache or search cluster masks the symptom rather than fixing the root cause while adding complexity.

Whenever adding a component, document explicitly:

1. Which DB data is the **source of truth**?
2. Which cache/index contents are **derived** from the DB, and via what pipeline?
3. How much **lag** can users tolerate?
4. When a copy is wrong, missing, or unreachable, how does the app respond?
5. What guards against duplicate events, out-of-order updates, deletions, and recovery failures?
6. How are authorization and data lifecycles enforced across every copy?

## 13. Practical Walkthrough: Price Change During Checkout

Suppose at these timestamps:

- `09:00:00`: database, cache, and search all show `P042 = 300,000 VND`.
- `09:00:02`: admin updates the database price to `320,000 VND` and commits.
- `09:00:03`: cache deletion has not completed; search index still holds the old price.
- `09:00:04`: customer clicks "Buy" from a search result displaying 300,000 VND.

**Proper handling flow:**

1. The search page may show a stale copy because it is display data.
2. The checkout API reads the authoritative current price from the database and verifies stock inside a transaction.
3. Because 320,000 VND differs from what the customer saw, the app must **notify the customer and request re-confirmation** per business policy—never silently charge more.
4. Once confirmed and stock is reserved, the system locks the order line price at 320,000 VND inside a consistent workflow.
5. Cache/index receive the update or expire; monitoring tracks lag and sync errors.

**What to avoid:** trusting a price from cache/search directly as the charge amount, or letting stale search results guarantee "in stock" without re-checking.

## 14. Exercises with Suggested Answers

### Exercise 1 — Choosing a Component

An app has 50,000 products, most traffic hits `GET /products/{id}`, descriptions rarely change, and the DB slows down at peak hours. What should you try first?

**Hint:** Inspect queries and existing indexes; if heavy repeated reads are the bottleneck, try **cache-aside** for public ID lookups with TTL and invalidation. Compare p95 latency, cache hit rate, errors, and DB load before and after.

### Exercise 2 — Is Cache a Source of Truth?

Redis cache shows `stock_on_hand = 3`, while the database inside a transaction shows `stock_on_hand = 1`. Should the system accept an order for 2 units?

**Answer:** Never rely on the cache to accept the order. Check and update inventory in the database using a consistent transactional operation; here, a request for 2 units cannot reserve stock.

### Exercise 3 — SQL Index vs. Search Engine

Why is creating a B-tree index on `product_id` insufficient to automatically handle a typo-filled query like "wireless rechargeable mouse"?

**Hint:** A key-based B-tree optimizes structured exact/range lookups. Text search needs tokenization, term matching, optional fuzziness, and relevance ranking; use appropriate full-text search in the DB or a dedicated search engine.

### Exercise 4 — Replayed Events

A worker successfully pushed "`P042` version 7" to search, then crashed before marking `processed_at`. On restart, it resends the same event. How do you prevent corruption?

**Answer:** Make updates **idempotent** and enforce source version checks; re-applying the same version produces the same result, and older versions cannot overwrite newer ones. Use retries and track storage status cleanly.

### Exercise 5 — Cache Invalidation Is Not Enough

The app deleted the cache after changing a price, yet users still receive the old price. Give one plausible reason.

**Answer:** An earlier read missed cache and read version 4 before the update; after the writer deleted the cache, that slow reader wrote version 4 back into the cache. Guard against stale version overwrites or bound staleness carefully.

### Exercise 6 — Search Engine Failure

The search engine goes down while the database stays healthy. Should customers still be allowed to check out items already in their carts?

**Hint:** Yes, **if** cart and checkout flows do not depend on search and all price, stock, and transactional checks still execute safely against the primary source. Keyword search degrades or returns errors independently.

### Exercise 7 — Authorization with Caches

Two companies share the same app. Company A's custom product price is cached under a key containing only `P042`, then Company B fetches that ID. What is the risk?

**Answer:** Cross-tenant data leakage. Cache keys and authorization checks must isolate tenants and access contexts; never let caches bypass authorization.

## 15. Summary and Key Terms

| Term | Brief Meaning |
|---|---|
| **Source of truth** | Authoritative system for a given data type or business decision |
| **Cache hit/miss** | Whether a valid record is found or missing in the cache |
| **TTL** | Time-to-live expiration limit for a cached entry |
| **Invalidation** | Removing or refreshing cached copies after the source changes |
| **Cache stampede** | Many concurrent misses flooding the source simultaneously |
| **Inverted index** | Mapping of tokens → documents containing them, foundational to full-text search |
| **Relevance** | How closely a document matches a query and its ranking order |
| **Eventual consistency** | Copies may lag and converge once synchronization completes |
| **Transactional outbox** | Recording business changes and pending events in the same DB transaction |
| **Idempotency** | Re-applying an operation/event without creating duplicate side effects |
| **Index freshness lag** | Delay from source commit until the update becomes searchable in the index |

**Core principle:** Databases own **business truth and invariants**; caches serve **low-cost repeated reads**; search engines serve **content matching and ranking**. When combining all three, design consistently across **reads, writes, synchronization, failure handling, and access control**. Add caches or search engines based on query shapes, freshness requirements, and real measurements—never solely on data size or technology hype.
