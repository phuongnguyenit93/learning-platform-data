# Synchronizing Operational Data with Search, Vector, or Analytical Stores

## 1. Why Does One System Keep the Same Data in Multiple Places?

Suppose an e-commerce application manages products in a transactional database. The application must simultaneously satisfy these requirements:

- Reliably update product prices, names, sales statuses, and inventory.
- Search products by keywords, typos, filters, and relevance.
- Recommend products by the semantic meaning of descriptions or user queries.
- Analyze revenue, conversion rates, and inventory levels by day, category, and region.

Each workload has a different query pattern. A relational or document database may fit **writing and governing business data**, whereas full-text search engines, vector databases, and analytical warehouses have indexing and storage layouts optimized for specialized questions.

Example architecture:

~~~text
                    Application / API
                           |
                    Operational writes
                           |
                           v
                  Primary source database
                  (Product, Order, ...)
                           |
                      Data changes
                           |
                   CDC / Outbox / Events
                           |
                   Durable event stream
                           |
            +--------------+---------------+
            |              |               |
            v              v               v
      Search index   Embedding pipeline  Analytics pipeline
            |              |               |
            v              v               v
      Search store     Vector store     Analytical store
      Keywords, filters Similarity      SQL/OLAP, reports
~~~

Key point to clarify: **the three downstream stores are projections (read models) derived from the primary source**. They may hold full or partial copies, reshape structures, join extra fields, split text into chunks, or aggregate numbers.

Data synchronization is not merely “copying a record elsewhere.” The system must define:

1. Where does the **source of truth** live?
2. How are changes in the source detected?
3. How are changes transformed for each target store?
4. How are errors, duplicate events, late arrivals, and out-of-order events handled?
5. Do source deletions properly delete or invalidate every downstream copy?
6. How do we verify the target store is fresh, complete, and consistent enough to serve requests?

This lesson uses a product catalog example to explain principles applicable across NoSQL documents, search engines, vector databases, and analytical stores. Specific products such as MongoDB, Elasticsearch/OpenSearch, vector stores, or data warehouses differ in capabilities and APIs; technology examples only illustrate the mechanisms.

## 2. Distinguishing the Operational Source from Derived Stores

### 2.1. The Source of Truth Decides Business State

Suppose product `P100` has data:

~~~json
{
  "productId": "P100",
  "name": "Wireless headphones",
  "description": "Active noise cancellation, 30-hour battery",
  "priceCents": 149900,
  "currency": "USD",
  "stock": 12,
  "status": "ACTIVE",
  "version": 17
}
~~~

When `P100` sells out, decrementing stock must follow business rules in the inventory source. The source database commits the update first, and only afterward do specialized stores receive the change.

**Search or vector stores should not serve by default as the authority for stock availability or final checkout prices.** An index may not yet reflect the newest commit; search results reflect a synchronized version of the data, not a live transactional commitment.

Analytical stores also typically lag behind the source and may aggregate differently from transactional records. If a few minutes of dashboard lag is acceptable, document that explicitly; if a workflow requires immediate financial settlement, never read from an aggregation table with unbounded lag.

### 2.2. Read Models Can Have Different Schemas from the Source

Product records in the source may be normalized or split across entities:

~~~text
products:      product_id, name, description, category_id, status
prices:        product_id, currency, price_cents
inventory:     product_id, available_units
categories:    category_id, category_name
~~~

For search, a search document can combine fields:

~~~json
{
  "productId": "P100",
  "title": "Wireless headphones",
  "searchableText": "Wireless headphones. Active noise cancellation, 30-hour battery",
  "categoryName": "Audio",
  "priceCents": 149900,
  "available": true
}
~~~

For semantic search, a vector store may need only `productId`, text chunks, embeddings, and filter metadata. For analytics, an OLAP store may hold sales facts by time, category, and region.

**One business entity does not necessarily map to one identical row or data type across every store.** That transformation creates specialized performance while introducing synchronization responsibilities.

### 2.3. Replication Is Not Read-Model Synchronization

| Concept | Primary purpose | Example |
|---|---|---|
| Database replication | Keep copies for fault tolerance, availability, and sometimes read scaling | A collection replicated across multiple replicas |
| Read-model synchronization | Reshape data into a structure optimized for a query pattern | `products` → search document with analyzed fields |
| Event streaming | Distribute change streams or events to consumers | ProductUpdated consumed by multiple pipelines |
| ETL/ELT | Extract, transform, and load data for analytics | Orders → sales facts and product dimensions |
| Reindex/rebuild | Reconstruct a derived store from source or event history | Build a new search index with an updated schema |

Primary database replication protects internal database resilience, yet **never automatically builds** full-text fields, vector embeddings, or analytical rollups.

## 3. Common Synchronization Patterns

### 3.1. Direct Dual Writes

The most intuitive approach:

~~~text
API updateProduct
   |
   +--> Write source database
   |
   +--> Write search index
   |
   +--> Return response
~~~

The advantage is seemingly simple initial code. Yet consider this failure:

1. Source database write succeeds.
2. Search index write fails due to a network error.
3. The API times out or does not know what status to return.

Now the product changed in the source while remaining stale in search. Reversing the write order risks search showing data that never committed in the source.

Even when both calls succeed, another concurrent update can interleave and land **out of order**:

~~~text
Request A: write source v18 -------- slow search write --------> search v18
Request B:      write source v19 -> write search v19
~~~

If A finishes writing to search after B and the sink performs no version check, search reverts to v18. Dual writes without recovery and ordering controls break easily under concurrency and partial failures.

**Applications can use dual writes at small scale if they accept the risk and have self-healing repair jobs**, yet never treat “calling two APIs in sequence” as an atomic transaction.

### 3.2. Periodic Batch Polling

For example, running every 5 minutes:

~~~sql
SELECT *
FROM products
WHERE updated_at >= :last_sync_time;
~~~

Then writing matching rows to search/vector/analytics.

Advantages:

- Simple to implement when strict freshness is not required.
- Can load large batches efficiently using bulk APIs.
- Fits periodic reporting schedules well.

Drawbacks:

- Target data lags by at least one polling interval, often more.
- Filtering on `updated_at` easily misses rows due to timestamp resolution ties, clock skew, late-committing transactions, or overlapping batch runs.
- **Hard deletes** leave no row behind for `WHERE updated_at ...` queries to detect.
- Large scans can put heavy load on the source database.
- Retries and partial batch failures still need separate handling.

If using incremental polling, adopt **safe watermarks/cursors**, deterministic pagination, overlap windows, or a more reliable change feed. Never mark “now” as fully processed before confirming rows actually succeeded downstream.

### 3.3. Change Data Capture (CDC)

**CDC** captures changes already committed to the source database and emits them as events. Depending on the engine, CDC reads transaction logs, oplogs, or database-provided change streams.

~~~text
Application -> Source database
                    |
             Change log / CDC
                    |
                Connector
                    |
               Event broker
                    |
          Search / Vector / Analytics
~~~

Examples of CDC capabilities:

- Relational databases offer connectors reading database-supported transaction logs.
- MongoDB offers change streams backed by replica set / sharded cluster oplogs in supported configurations, with resume tokens for consumers.
- Some managed databases provide native event streams or change feeds.

CDC reduces the need to modify application write paths to emit events, yet requires understanding **whether before/after images exist, how deletes are captured, checkpointing, log retention, ordering guarantees, and source load limits**.

CDC reflects storage mutations, not always full **business intent**. Updating three columns might represent a single “PublishProduct” action, while raw CDC only reports changed rows. Pipelines must know how to assemble and interpret them.

### 3.4. Transactional Outbox

An **outbox** fits when an application must commit business data and a change message **in the same transaction** on a transactional source.

~~~text
          Same transaction at source
       +-----------------------------------+
       | UPDATE products                   |
       | INSERT outbox_events              |
       | COMMIT                            |
       +-----------------------------------+
                          |
                     Outbox relay
                          |
                    Event broker
                          |
                  Consumers / sinks
~~~

If the transaction commits, both business state and the outbox record exist together. If it rolls back, both disappear. A relay later publishes outbox rows to the broker.

This closes **the gap between “DB write succeeded” and “event publish failed”** as long as the outbox shares the transaction. However, the relay can still publish duplicates after a crash, and consumers can still reprocess duplicates. An outbox **does not automatically deliver end-to-end exactly-once semantics**.

When the primary database lacks suitable multi-record transactions, evaluate alternatives: CDC, durable event logs with their own guarantees, or idempotent designs paired with reconciliation; never assume an outbox is atomic in every NoSQL engine.

### 3.5. Comparison Table

| Sync pattern | Typical freshness | Benefits | Challenges |
|---|---|---|---|
| Direct dual write | Potentially near-instant | Simple start, few moving parts | Partial failures, retries, out-of-order writes |
| Periodic polling | Minutes/hours per schedule | Simple, bulk-friendly | Lag, hard deletes, watermarks, scan load |
| CDC / change stream | Typically near real-time | Captures committed changes | Connector infra, log retention, ordering/checkpoints |
| Transactional outbox | Typically near real-time | Binds events to source transactions | Relay, duplicates, event schemas, operations |
| Snapshot + stream | Supports bootstrap and live sync | Seeds historical data then streams deltas | Ensuring zero gap between snapshot and stream |

Freshness depends on more than event delivery. Search may wait for index refresh, vectors must compute embeddings, and analytics may wait for streaming/batch windows, so **end-to-end lag** often exceeds broker delivery time.

## 4. Transactional Outbox Example from a Transactional Source

Consider a PostgreSQL source to illustrate outbox atomicity. Similar ideas apply to other engines whose transaction model meets the prerequisites.

### 4.1. Simple Schema

~~~sql
CREATE TABLE products (
    product_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    price_cents BIGINT NOT NULL,
    status TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id TEXT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);
~~~

`aggregate_id` identifies the entity, `aggregate_version` lets consumers order changes for that entity, and `event_id` uniquely identifies the message.

### 4.2. Updating Product and Outbox in One Transaction

The SQL below illustrates the pattern: the app begins a transaction, updates `P100` while incrementing its version, reads back the new state, and writes the event. Assume `:event_id` is a unique UUID and all parameters are validated.

~~~sql
BEGIN;

UPDATE products
SET name = :new_name,
    description = :new_description,
    version = version + 1,
    updated_at = now()
WHERE product_id = :product_id
RETURNING product_id, name, description,
          price_cents, status, version, updated_at;

-- The application uses RETURNING data as the event payload.
INSERT INTO outbox_events (
    event_id, aggregate_type, aggregate_id,
    aggregate_version, event_type, payload
)
VALUES (
    :event_id, 'Product', :product_id,
    :new_version, 'ProductChanged', :payload_jsonb
);

COMMIT;
~~~

These are **two statements inside one transaction**, not a standalone script runnable without binding values from `RETURNING`. If `UPDATE` matches no product, the app must roll back or handle it explicitly rather than emitting a spurious change event.

Every write path in the application that alters synchronized attributes must **follow the outbox convention**. If another service updates `products` directly without writing to the outbox, derived stores will miss the change.

### 4.3. Relay and Publication Confirmation

The relay reads unpublished outbox events, sends them to the broker, and records publication progress.

~~~text
Read outbox event E
     |
     v
Send E to broker
     |
     +--> broker ACKs
              |
              v
       Mark E published
~~~

If the relay crashes **after the broker receives E yet before marking E published**, E will be sent again. Real designs accept **at-least-once delivery** across multiple hops and rely on consumer idempotency.

Outboxes also require multi-worker coordination, work partitioning, retries, retention/cleanup, and backlog monitoring. You can poll the outbox with a relay or tail `outbox_events` with a CDC connector depending on tooling and operational skills.

## 5. Designing Event Contracts for Multiple Target Stores

An event should carry enough context for consumers to process **the right entity, version, and mutation type**.

Example:

~~~json
{
  "eventId": "d341e6b6-7ce6-47b0-a197-ae7f45afac54",
  "eventType": "ProductChanged",
  "schemaVersion": 2,
  "aggregateType": "Product",
  "aggregateId": "P100",
  "aggregateVersion": 18,
  "occurredAt": "2026-11-14T08:30:00Z",
  "operation": "UPSERT",
  "data": {
    "productId": "P100",
    "name": "Wireless noise-canceling headphones",
    "description": "Active noise cancellation, 30-hour battery",
    "priceCents": 149900,
    "currency": "USD",
    "status": "ACTIVE",
    "categoryId": "audio"
  }
}
~~~

Fields to plan carefully:

| Field | Role |
|---|---|
| `eventId` | Identifies the event for logging and deduplication where needed |
| `aggregateId` | Source entity ID; used as routing key and ID in read models |
| `aggregateVersion` | Distinguishes older vs. newer state for the same entity |
| `eventType` / `operation` | Distinguishes insert, update, delete, or domain event |
| `schemaVersion` | Lets consumers handle multiple data-contract versions |
| `occurredAt` | Canonical timestamp when the change occurred |
| `data` | Payload sufficient to update read models or reference source reloads |

### 5.1. Full Snapshot or Field-Level Deltas?

A **full-state event** carries the full state needed for a projection:

~~~json
{
  "aggregateId": "P100",
  "aggregateVersion": 18,
  "operation": "UPSERT",
  "data": {
    "name": "Wireless noise-canceling headphones",
    "status": "ACTIVE"
  }
}
~~~

If the sink always replaces the document when a newer version arrives, redelivery is easy to handle. However, if the target record also needs `description`, `category`, and `price`, the payload above is **insufficient** to rebuild it completely.

A **delta event** carries only changed fields:

~~~json
{
  "aggregateId": "P100",
  "aggregateVersion": 18,
  "operation": "PATCH",
  "changedFields": {
    "name": "Wireless noise-canceling headphones"
  }
}
~~~

Deltas are compact, yet require consumers to already hold prior state and apply events strictly in order. Missing a single delta corrupts the projection. For pipelines needing easy replay and resilience to late events, full-state events or **fetch-latest-by-ID** are easier to recover—though direct source fetches add source load and race risks.

### 5.2. Per-Aggregate Ordering

On a key-partitioned broker, using `aggregateId` as the message key routes all events for one product to the same partition and preserves order **within broker/producer guarantees**.

Never assume global ordering across partitions. Changes from two different source tables will not share one `aggregateVersion` unless the application explicitly coordinates versioning.

### 5.3. Event Time, Commit Time, and Processing Time

Three distinct timestamps:

- **Event time:** when the business event occurred.
- **Commit time:** when the source transaction committed (if recorded).
- **Processing time:** when the consumer processed the event.

A late event can carry an old event time alongside a recent processing time. Using processing time to decide “which update is newest” fails; state updates should rely on versions, source sequences, or explicit domain rules.

## 6. From Primary Source to Full-Text Search Store

### 6.1. Which Fields Should a Search Index Hold?

A search engine like Elasticsearch or OpenSearch might store:

~~~json
{
  "productId": "P100",
  "title": "Wireless noise-canceling headphones",
  "bodyText": "Wireless noise-canceling headphones. Active noise cancellation, 30-hour battery.",
  "categoryId": "audio",
  "categoryName": "Audio",
  "priceCents": 149900,
  "available": true,
  "sourceVersion": 18
}
~~~

Fields are **transformed for search**:

- `title` and `bodyText` are analyzed into searchable terms.
- `categoryId` and `available` serve exact filtering.
- `priceCents` serves range filters and sorting.
- `sourceVersion` prevents stale overwrites.
- Fields from multiple source tables can be combined into one search document.

Search indexes do not need sensitive user data, transaction details, or every raw column.

### 6.2. Stable Document ID Rules

If a product always has `productId = P100`, its search document should use a deterministic ID, such as `products/P100`.

~~~text
Source: Product P100 (v18)
             |
             v
Search document ID: P100, sourceVersion: 18
~~~

Consumers can then perform an **upsert by document ID** on each version. Never generate a new random search ID on every change event, or duplicate documents will accumulate per product.

### 6.3. Prevent Older Events from Overwriting Newer Events

Suppose two events exist:

~~~text
ProductChanged(P100, version=18)
ProductChanged(P100, version=19)
~~~

Network delays may deliver v19 before v18. If the sink overwrites unconditionally:

~~~text
Index at v19
    |
Late v18 arrives
    |
Index reverts to v18  <-- bug
~~~

Consumers need a guard: **accept updates only when the incoming version is newer than the stored version**, enforced via sink optimistic concurrency / conditional updates or serialized per-entity ordering. Checking versions only in a single worker's memory fails under multiple workers and concurrent retries.

Elasticsearch offers external versioning and optimistic concurrency depending on API. Check your product version's exact API semantics—especially around deletes and recreating deleted documents.

### 6.4. Search Visibility Also Depends on Refresh

An event may be written to the search index yet remain invisible to search queries until an index refresh completes:

~~~text
Source commit -> Event emitted -> Consumer update -> Index refresh -> Search visible
      T0             T1               T2              T3
~~~

**Search freshness** should be measured from `T0` to when queries actually return the updated state `T3`, not merely broker consumer lag.

### 6.5. Deleting or Hiding Products

Two distinct business flows exist:

1. Product changes to `status = INACTIVE`: keep the search document if needed, yet filter it out of public queries.
2. Product is deleted per data policy: remove the document from search or apply agreed erasure handling.

Events must distinguish `UPSERT`, `DEACTIVATE`, and `DELETE` explicitly rather than forcing consumers to guess from missing fields. Once deleted, stale earlier events could “resurrect” the search document; keep version markers/tombstones or resurrection guards spanning the replay horizon.

## 7. From Primary Source to Vector Store

### 7.1. What Is a Vector Index For?

Traditional search relies mostly on keywords and filters; vector search uses **embeddings** representing content in numeric space. Two passages close in meaning lie close together under the chosen metric and model.

Illustrative example:

~~~text
"Noise-canceling headphones for office use"
       |
       v
Embedding model
       |
       v
[0.12, -0.08, 0.31, ...]  (illustrative)
       |
       v
Vector store / ANN index
~~~

The vector store may be a dedicated vector database or vector search inside a search/document/relational engine. It stores vectors, IDs, and metadata, typically supporting top-k nearest-neighbor search with metadata filters.

**Vectors are derived data** computed from content and an embedding model version. They never replace authoritative names, prices, permissions, or business statuses at the source.

### 7.2. Vector Pipelines Differ from Search by Computing Embeddings

~~~text
ProductChanged(P100, v18)
            |
            v
    Normalize content
            |
            v
   Split into chunks (if needed)
            |
            v
     Compute embeddings
            |
            v
   Upsert vectors + metadata
            |
            v
   Mark version published
~~~

One document can produce **multiple vectors**:

~~~text
P100
  |
  +--> P100/chunk-0
  +--> P100/chunk-1
  +--> P100/chunk-2
~~~

When content changes, chunk count may shrink from three to two or grow to four. Upserting new chunks without deleting obsolete ones leaves stale passages behind in the vector store.

Therefore, the pipeline must track **the set of chunks belonging to a version** and clean up obsolete chunks.

### 7.3. Vector IDs and Version Metadata

Structured IDs:

~~~text
productId / contentVersion / chunkIndex
P100      / 18             / 0
P100      / 18             / 1
~~~

Metadata might include:

~~~json
{
  "productId": "P100",
  "sourceVersion": 18,
  "embeddingModelVersion": "embedding-v3",
  "chunkerVersion": "split-v2",
  "chunkIndex": 0,
  "categoryId": "audio",
  "tenantId": "T1",
  "visibility": "PUBLIC"
}
~~~

A vector depends on at least:

- Original or normalized source content.
- Chunking rules and field selection.
- Embedding model version.
- Filter and authorization metadata.
- Vector metric/index (cosine, dot product, Euclidean, etc., per model and engine).

Changing embedding models can shift vectors into **incompatible vector spaces**, so old and new embeddings must never be mixed blindly into one index with comparable distances.

### 7.4. Race Conditions When Embedding Is Slow

Suppose:

~~~text
T0: receive v18, start calling embedding API (takes 20s)
T1: receive v19, start embedding (takes 2s)
T2: v19 writes to vector store
T3: v18 finishes late and overwrites newer data
~~~

Even if the event broker guarantees arrival order, **asynchronous embedding jobs finish at varying speeds**. Ordering events at ingestion time alone is not enough.

Check **`sourceVersion` at publish time**, not just at job start. One pattern:

1. Write vectors for a version under version-scoped IDs.
2. Only after all chunks succeed, mark the new version **active**.
3. Switch the active version via an atomic version check or serialized coordinator.
4. Queries filter strictly to vectors belonging to the currently published version.
5. Garbage-collect old version vectors once the new version is live.

This relies on atomic filtering/state switching in the vector store. If the sink lacks atomic version swaps, manage a separate metadata/manifest layer or bound the mixed-version window.

### 7.5. From Source Fields to Text for Embedding

Suppose a product has:

~~~json
{
  "name": "Noise-canceling headphones",
  "description": "30-hour battery, active noise cancellation",
  "color": "black",
  "priceCents": 149900
}
~~~

Normalized text for embedding:

~~~text
Product: Noise-canceling headphones.
Description: 30-hour battery, active noise cancellation.
Color: black.
~~~

Not every field belongs in the embedding. Price and stock change frequently and serve **exact filtering**, so keep them in metadata or verify them at the source. Embedding fast-changing numeric fields forces constant vector recomputation.

Practical rule:

- **Semantically meaningful text** → embedding.
- **Attributes for exact filtering** → metadata filters.
- **Critical real-time values** → verify against the business source at action time.

### 7.6. Vector Search Must Respect Access Control

Suppose a tenant T1 user may see only T1 documents. Even with similar embeddings, vector queries must never return T2 content.

Filter `tenantId`, `visibility`, and ACLs in metadata, while verifying **filters execute reliably in the search pipeline**, both before and after candidate retrieval as needed. Access revocations at the source must sync promptly or be re-checked in the application layer.

Stored vectors and chunk text can still carry sensitive data. Personal-data erasure must cover **vectors, metadata, chunk payloads, caches, and related exports** under applicable policies.

### 7.7. Hybrid Search and Consistency

A search API can blend keyword + vector retrieval:

~~~text
         User search query
                  |
           +------+------+
           |             |
     Keyword search   Vector search
           |             |
           +------+------+
                  |
           Merge / rerank
                  |
       Filter ACLs and status
                  |
     Verify fresh critical data
                  |
               Results
~~~

The search index might sit at `sourceVersion = 19` while vectors lag at v18 due to embedding latency. Uncoordinated fusion can show new price alongside an old description. That brief skew may be acceptable for recommendations, yet must be scoped and handled explicitly wherever version consistency matters.

## 8. From Primary Source to Analytical Store (OLAP / Warehouse)

### 8.1. Goals Differ from Search Stores

Analytical stores typically answer:

- Total daily revenue by region.
- Cancellation rate by shipping method.
- Hourly in-stock product counts by category.
- Growth, cohorts, retention, and long-term trends.

These queries **scan, group, and aggregate large record sets**, very different from reading one product by ID or finding top-k similar vectors.

An analytical store might organize tables as:

~~~text
fact_order_items
  order_id, product_id, customer_id,
  quantity, amount_cents, event_time, status

dim_product
  product_id, category_id, brand, effective_from, effective_to

dim_customer
  customer_id, region, segment

aggregate_daily_sales
  day, region, total_orders, gross_amount_cents
~~~

Source transaction rows become facts; product attributes become dimensions; pre-aggregated rollups accelerate dashboards.

### 8.2. ETL, ELT, and Streaming Ingestion

- **ETL:** extract, transform, then load into the target.
- **ELT:** load raw/semi-raw data, then transform inside the analytical warehouse.
- **Streaming:** read events continuously and update facts/aggregates near real time.
- **Batch:** load on hourly/daily schedules when higher latency is acceptable.

A lakehouse/warehouse architecture often separates layers:

~~~text
CDC / Event stream
        |
        v
Raw change log / Bronze
        |
        v
Normalize, deduplicate, interpret CDC / Silver
        |
        v
Facts, Dimensions, Aggregates / Gold
        |
        v
Dashboards and reports
~~~

Names like Bronze/Silver/Gold are just one layering convention. What matters is preserving **source lineage, versions, timestamps, and transformation rules** so analytical outputs remain verifiable.

### 8.3. State Snapshots vs. Event History

Two very different needs:

1. **Current-state analytics:** how many units of P100 are in stock right now, and what is its current status?
2. **Historical analytics:** what was P100's price on November 1, and what prices applied to that month's revenue?

Overwriting a single `products_current` table answers the first question, yet fails historical questions unless another store retains changes over time.

For history, retain an **event log** or build effective-dated dimensions (**slowly changing dimension Type 2** in data warehousing):

~~~text
product_id | category | valid_from | valid_to
P100       | audio    | 2026-01-01 | 2026-10-01
P100       | premium  | 2026-10-01 | null
~~~

A report on “revenue by category at the time of sale” must join facts with the dimension effective at transaction time, or snapshot category directly inside the fact per contract. Joining all past orders against today's latest category silently rewrites history.

### 8.4. Upserts, Deletes, and Late-Arriving Data

Analytical consumers may receive the same order event multiple times on retries. If every `OrderPaid` delivery increments revenue blindly, duplicates inflate totals.

Use a fact table keyed on a stable business key:

~~~text
(order_id, order_item_id) -> idempotently updated fact row
~~~

Then aggregate from deduplicated facts, or use stream-processing mechanisms supporting proper updates/retractions. For status transitions, define **when revenue is recognized**; adding on arbitrary status updates double-counts when events do not represent new revenue.

When orders refund or cancel, reflect accounting rules explicitly: append adjustment events, flip fact status, or record negative amounts per contract. Never erase all historical traces if reports must remain auditable.

**Late-arriving** events can fall into an already-closed daily window. Pipelines need policies for updating aggregates, window watermarks, partition recomputation, or adjustment entries. Never promise that end-of-day dashboards will never change without specifying lateness cutoffs.

### 8.5. Event Time, Watermarks, and Analytical Freshness

Consider an event:

~~~json
{
  "orderId": "O100",
  "eventTime": "2026-11-13T23:55:00Z",
  "ingestedAt": "2026-11-14T00:10:00Z",
  "amountCents": 12000
}
~~~

If reports group by transaction date, group by **eventTime** in the defined business time zone—not by pipeline ingestion time. Watermarks help streaming engines estimate when event-time progress is complete enough within tolerated lateness.

Events arriving past the watermark may need an exception lane or backfill adjustments. **Watermarks do not make past data 100% complete automatically.**

## 9. Initial Synchronization: Snapshots Plus Continuous Streams

When standing up a new search index, you cannot simply start listening to new events from now on if the source already holds millions of products.

Coordinate four steps:

1. **Snapshot:** capture existing state at a defined consistent point or boundary.
2. **Change stream:** capture all mutations occurring while the snapshot runs and loads.
3. **Catch-up:** apply changes not yet reflected.
4. **Cutover:** switch live reads only once the read model is complete and fresh enough.

~~~text
Primary source: [ existing data ] + [ ongoing changes ... ]
                        |                     |
                        v                     v
                    Snapshot          CDC/Event stream
                        |                     |
                        +----------+----------+
                                   |
                              Merge by ID
                              and version
                                   |
                           Complete read model
~~~

### 9.1. Risk of Gaps Between Snapshot and Stream

A dangerous approach:

~~~text
T0: start SELECT across all products
T1: a product changes
T2: SELECT finishes
T3: start listening to CDC
~~~

The change at T1 may appear neither in the snapshot's final state nor in the stream starting at T3—creating a **gap** of lost updates.

Use a coordinated snapshot + CDC protocol anchored to a consistent log offset/LSN/checkpoint rather than stitching two unlinked phases manually.

### 9.2. Stale Snapshots Must Not Overwrite Newer Stream Changes

Suppose a snapshot holds `P100 v18`, while the stream already applied `P100 v19` to search before the snapshot batch finished writing.

Unconditional snapshot writes revert the index to v18. Both **snapshot** and **stream** writes must obey the exact same version/ordering guard at the sink.

If the source lacks a version field, use valid source CDC offsets/sequences or introduce proper versioning before rollout. Avoid comparing `updatedAt` timestamps casually when clock skew and out-of-order commits occur.

### 9.3. Handling IDs Deleted During a Snapshot

A product appears in the snapshot, then gets deleted moments later. The delete event arrives before the snapshot upsert lands. Without a “deleted at newer version” marker, the snapshot recreates the deleted product.

One solution retains **tombstones / version markers** long enough to block stale upserts. Another anchors snapshots to a provable log position and replays in order, or reconciles against source before cutover. Exact mechanics depend on the engine.

## 10. Delivery Guarantees: At-Most-Once, At-Least-Once, and Exactly-Once

### 10.1. Three Guarantees

- **At-most-once:** an event may be lost on failure, yet is never redelivered along that path.
- **At-least-once:** retries delivery until acknowledged; consumers must handle duplicates.
- **Exactly-once:** a guarantee defined strictly within a **specific scope** of a system/protocol—not magic turning every database, broker, and search/vector sink into one distributed transaction.

Many streaming engines support internal exactly-once state within their pipeline, yet **calling external sinks over HTTP/APIs** remains bounded by what the sink supports. Production pipelines typically pair at-least-once delivery with **idempotent upserts and version guards**.

### 10.2. Is Event ID Alone Enough to Prevent All Bugs?

No. `eventId` detects redelivery of the same event. Yet two **distinct** events can still arrive out of order for the same product:

~~~text
E18 -> P100 v18
E19 -> P100 v19
~~~

Deduplicating by `eventId` prevents **the same event from applying twice**. Checking `aggregateVersion` prevents **an older event from overwriting newer state**. The two concerns are related yet distinct.

### 10.3. Version-Guarded Upsert

Pseudocode for a sink holding latest state:

~~~text
function applyProductEvent(event):
    id = event.aggregateId
    incomingVersion = event.aggregateVersion

    current = sink.readMetadata(id)

    if current exists and incomingVersion <= current.sourceVersion:
        return ACK_IGNORED_OLD_OR_DUPLICATE

    if event.operation == "DELETE":
        sink.markDeletedOrDeleteWithVersionGuard(
            id, incomingVersion
        )
    else:
        document = transformForSink(event.data)
        sink.upsertIfVersionNewer(
            id, document, incomingVersion
        )

    return ACK_APPLIED
~~~

This is **requirements pseudocode**, not literal SDK syntax. Splitting `readMetadata` and `upsert` without atomicity races under concurrent workers; version checks must be enforced **atomically** by the sink or serialized per entity key.

### 10.4. Never ACK Before Target State Is Durable

A safe consumer acknowledges an event/offset only after:

- The sink commits the write under required durability;
- Or the event is handed off to a durable retry mechanism taking ownership;
- Or the event is provably older/duplicate under deterministic rules.

ACKing before writing risks losing events on crash. Writing before ACKing risks reprocessing on crash—which is why idempotency is foundational.

## 11. Deletions: The Easiest Case to Miss

### 11.1. Soft Delete vs. Hard Delete

**Soft delete** updates status in the source:

~~~json
{
  "productId": "P100",
  "status": "DELETED",
  "version": 20
}
~~~

Consumers can delete the document from search/vector or filter it out via metadata depending on requirements. In analytics, non-sensitive historical fields may remain per policy.

**Hard delete** removes the source row entirely. Polling “rows with recent `updatedAt`” finds nothing to signal the deletion. You need explicit **DELETE events**, CDC/change streams capturing deletes, or dedicated deletion detection.

### 11.2. Deletes Must Propagate to Every Read Model

~~~text
DELETE Product P100 at source
           |
           v
       ProductDeleted
           |
     +-----+----------+-------------+
     |                |             |
     v                v             v
 Search delete    Vector delete   Analytics policy
     |                |             |
 index/docs      vectors/chunks  delete/mask/retain history
~~~

For vectors especially, one product may span many chunks and embedding versions. Deleting a single vector ID misses sibling vectors for the same `productId`.

### 11.3. Preventing Post-Delete “Resurrection”

Suppose a sink processes:

~~~text
T1: DELETE(P100, version=20)
T2: late UPSERT(P100, version=18)
~~~

If `DELETE` physically erases the record along with all version metadata, late `UPSERT v18` recreates the document. Retain version guards, tombstones, deleted-ID sets, or ordered replay/cutover controls.

Tombstone retention must exceed **event retention, replay/backfill windows, and deletion timelines**. Too short a tombstone lets very late events resurrect records.

### 11.4. Protecting Personal Data

Operational data may contain personal user information. When syncing to search, vectors, and analytics, determine:

- Which fields genuinely need copying?
- Which stores retain verbatim text, caches, or snapshots?
- Could chunks or embeddings encode sensitive content?
- Which exports, object stores, or backups hold copies?
- How do deletion and access-revocation flows reach every system?
- How is completion of deletion/masking verified against policy?

Never assume “deleted in the primary DB” means deleted across every derived store. Nor should you assume embeddings are automatically anonymous; sensitivity and obligations depend on source data, content, and policy.

## 12. Rebuilding Read Models on Schema, Analyzer, or Model Changes

### 12.1. Why Are Rebuilds Needed?

Common triggers:

- Search needs a new mapping or analyzer.
- A new `categoryName` field must be backfilled into existing documents.
- Chunking upgrades from `split-v1` to `split-v2`.
- Embedding model upgrades change vector dimensions or embedding space.
- An aggregation bug miscalculated historical revenue.
- Reconciliation uncovers missed events during a past outage.

Fixing the consumer going forward **does not fix historical records**. You need backfills, reindexing, or replay to rebuild affected data cleanly.

### 12.2. Blue–Green Indexes and Traffic Cutover

A rollout pattern for search:

~~~text
                    Event stream
                         |
             +-----------+-----------+
             |                       |
             v                       v
       products_v1              products_v2
       (currently serving)      (building anew)
             |                       |
           Alias                Snapshot + catch-up
             |                       |
          Search API          Measure completeness/lag
                                     |
                              Cutover criteria met
                                     |
                           Switch alias to v2
~~~

Search engines provide specific index/alias operations; verify atomic alias swaps, concurrent live writes, and cluster capacity. The goal is **reading from the new index only once complete and fresh**.

Never approve cutover from document counts alone: matching counts can still hide wrong content, stale versions, or undeleted records.

### 12.3. Regenerating Embeddings

When upgrading embedding models:

1. Define `embeddingModelVersion`, dimensionality, metric, and normalization rules.
2. Create a new target namespace/index or isolated version tag.
3. Read source content via tracked snapshot/replay boundaries.
4. Generate new embeddings for all required documents/chunks.
5. Ingest live changes arriving during the build.
6. Validate completeness, search quality, and lag bounds.
7. Cut search queries over to the new embedding set.
8. Retire old vectors safely on schedule.

Never mix embeddings from two different models into one index solely because dimensions match. Two models can occupy incompatible vector spaces.

### 12.4. Rebuilding Analytics and Metric Definitions

If past revenue reports included unpaid orders, fix the **metric definition** and recompute history. Updating consumers only for future events leaves past months inconsistent.

Version pipeline transforms, calculation rules, effective dates, and rebuild paths from facts or raw events. Critical reports should reconcile against authoritative financial figures.

## 13. Multi-Source Projections and Versioning

Suppose a search document combines:

~~~text
Product (name, description)
Category (category name)
Pricing (current price)
Inventory (in-stock flag)
~~~

These four pieces may live in four tables or four services, each with its own version:

~~~text
productVersion  = 18
categoryVersion = 7
priceVersion    = 45
stockVersion    = 206
~~~

`productVersion` cannot version the whole search document if price changes independently without incrementing `productVersion`.

### 13.1. Two Ways to Assemble Projections

**Approach A — rebuild the whole document from sources on every event:** on Product/Price/StockChanged, the projector queries current sources and builds a full document.

Benefit: simple merge logic when source reads are fast and consistent snapshots exist. Drawback: extra read load, potential cross-service timestamp skew, latency, and worker races.

**Approach B — projector maintains partial component state:** store component state per `productId`, apply updates per source, and emit assembled search documents.

Benefit: avoids hammering upstream sources on every event. Drawback: must track per-source versions, seed snapshots, handle missing events, handle deletes, and reconcile.

### 13.2. Component Version Vectors or Defined Snapshots

Projection metadata can track:

~~~json
{
  "productId": "P100",
  "versions": {
    "product": 18,
    "category": 7,
    "price": 45,
    "stock": 206
  }
}
~~~

This merely illustrates **per-component version tracking**, not a full distributed vector-clock algorithm. Upon receiving `PriceChanged(priceVersion=44)`, the projector knows price is stale without comparing against `productVersion`.

If strict cross-service snapshot consistency is required, component versions alone do not suffice; you need cross-source snapshots/transactions or explicit tolerance for bounded skew.

### 13.3. Price and Stock Need Dedicated Safeguards

In many products, a few seconds of description lag is harmless, whereas **inventory and checkout prices** must be verified at the authoritative service when placing orders.

A sensible split:

- Search/vector handles **product discovery**.
- Detail APIs refresh critical attributes when needed.
- Checkout always enforces **price, eligibility, stock, and transactions** per business invariants.

Not every read model needs synchronous perfection if critical fields are re-read from the source before sensitive actions.

## 14. Monitoring Lag and Sync Quality

### 14.1. “Consumer Lag = 0” Is Not Enough

A pipeline spans multiple stages:

~~~text
T0  Source transaction commit
T1  CDC/outbox captures change
T2  Broker receives event
T3  Consumer starts processing
T4  Sink acknowledges write
T5  Data visible in target queries
~~~

Distinct metrics:

- `T1 - T0`: change-capture lag.
- `T3 - T2`: queue/consumer lag.
- `T4 - T3`: transform, embedding, or sink write time.
- `T5 - T4`: refresh/visibility lag.
- `T5 - T0`: **end-to-end freshness**.

Vectors incur embedding latency and analytics waits for aggregation windows, so broker offset lag alone hides true user-facing staleness.

### 14.2. Recommended Metric Suite

| Group | Suggested metrics | Question answered |
|---|---|---|
| Source/CDC | Capture lag, connector errors, remaining log retention | Are changes failing to be captured? |
| Broker | Consumer lag, oldest unprocessed event age, retry counts | Is there a growing backlog? |
| Projector | Events/sec processed, transform latency, duplicates/out-of-order | Is processing keeping up? |
| Search | Indexing errors, refresh/visibility lag, version mismatches | Does search reflect fresh writes? |
| Vector | Embedding latency, job failures, active model/version, orphan chunks | Do vectors match current content? |
| Analytics | Watermarks, late events, fact reconciliation, job duration | How complete and fresh are dashboards? |
| Data quality | Missing IDs, schema errors, count/hash mismatches, delete debt | Are records missing or stale? |
| Availability | DLQ depth, retry backlog, sink/API errors | Can the pipeline recover from errors? |

Break down metrics by **tenant, collection/table, partition, event type, pipeline, and sink** where helpful. Global averages easily mask a stalled tenant or partition.

### 14.3. SLIs/SLOs for Synchronized Data

Illustrative SLO for search:

> Over a 30-day window, at least 99.9% of valid source-committed product updates must appear accurately in search queries within 30 seconds, excluding predefined maintenance exceptions.

Measuring this SLO requires **probing target query visibility by version**, not merely logging consumer ACKs.

Vector SLOs may allow longer budgets for embedding inference; analytical SLOs may track watermarks or daily report cutoffs. Set targets based on **product agreements**, not arbitrary universal thresholds.

### 14.4. Alerting on Drift and Lost Updates

Alert conditions should include:

- Consumer making zero progress for a defined duration.
- Oldest unprocessed event age exceeding threshold.
- Rising mapping/schema failures.
- Persistent embedding job backlog.
- Search writes succeeding while query visibility stalls.
- Missing or version-mismatched record counts exceeding bounds.
- Deletions exceeding permitted erasure deadlines.

A dashboard showing only “requests/s” never proves synchronization is healthy.

## 15. Error Handling, Retries, and Dead Letter Queues

### 15.1. Classify Errors Before Retrying

**Transient errors:** network timeouts, overloaded sinks, connection drops; retry with exponential backoff, jitter, and bounded attempts/time.

**Data errors:** malformed schemas, missing required fields, vector dimension mismatches, invalid IDs; blind retries never succeed until data or code is fixed.

**Business errors:** source product deleted, disallowed state, missing foreign references; decide explicitly whether to drop, wait for enrichment, or route for manual handling.

### 15.2. Dead Letter Queue (DLQ)

A DLQ holds events that fail normal processing after exhausting retry policies:

~~~text
Event -> Consumer -> Transform/Write
                     |
                     +--> Success -> Ack
                     |
                     +--> Transient error -> Bounded retry
                     |
                     +--> Unrecoverable error -> DLQ + alert
~~~

Each DLQ entry should preserve:

- Event ID, aggregate ID, and version.
- Event payload or secure reference to payload.
- Consumer/sink name, error code, and failing stage.
- Timestamp, attempt count, and tracing metadata.

**Routing to a DLQ does not mean target data is accurate.** It isolates poison messages so healthy events keep flowing, while creating an operational obligation to fix and replay them. Monitor DLQ depth and age for critical data.

### 15.3. Retries Must Be Idempotent

Suppose a sink commits a write, yet the HTTP response drops; the consumer assumes failure and retries. An `UPSERT product by stable ID and version` handles that retry safely—unlike “insert a new random ID” or “add revenue again.”

Never perform non-idempotent additive writes from an at-least-once consumer without deduplication or transactional protection.

## 16. Data Reconciliation

Even pipelines with CDC, retries, and version guards can drift due to bugs, manual admin edits, lost checkpoints, schema shifts, or accidental deletes. Run **reconciliation** independently of the live stream.

### 16.1. Comparing by ID and Version

A reconciliation pass:

1. Fetch source IDs within a partition or time range.
2. Fetch corresponding IDs from the sink.
3. Identify missing IDs, extra IDs, and version mismatches.
4. For mismatched IDs, rebuild projections from the authoritative source.
5. Log counts, root causes, repair durations, and post-repair checks.

Example:

| Product ID | Source version | Search version | Finding |
|---|---:|---:|---|
| P100 | 19 | 19 | Versions match |
| P101 | 7 | 6 | Search lagging/stale |
| P102 | 10 | — | Missing from search |
| P103 | Deleted v22 | 21 | Search retains stale record |

**Matching versions do not prove full content accuracy** if a transform had a bug or a secondary reference source lagged. Supplement with checksums/hashes of normalized fields, chunk/manifest counts, or business totals.

### 16.2. Never Trust Document Counts Alone

Two stores with 1 million documents each can still differ on 100,000 IDs. One missing record plus one orphaned record yields identical total counts.

Validate using **IDs, versions, critical fields, deletion markers, and visibility scope**, combining periodic full sweeps with risk-based sampling.

### 16.3. Self-Healing from the Authoritative Source

When search holds stale state, replay events or read source state to rebuild target documents. For vectors, purge stale chunks and regenerate embeddings under the right model version. For analytics, rerun transforms from raw events or backfill facts/aggregates.

Repair jobs must enforce **version guards against backward overwrites** and leave audit trails. Never let a repair job accidentally re-import legally deleted records from old snapshots.

## 17. Reference Architecture for Search, Vector, and Analytics

A complete architecture might look like:

~~~text
                           Product API
                                |
                    Transaction / Validation
                                |
                                v
                     Primary source database
                                |
                           CDC / Outbox
                                |
                                v
                      Durable Event Stream
                                |
              +-----------------+--------------------+
              |                 |                    |
              v                 v                    v
      Search Projector   Vector Projector      Analytics Ingest
              |                 |                    |
        Enrich/Mappings   Text + Chunking       Raw change log
              |                 |                    |
        Version-guard     Embedding model        Facts/Dimensions
              |                 |                    |
              v                 v                    v
         Search Index       Vector Store         OLAP/Warehouse
              |                 |                    |
              +--------+--------+                    |
                       |                             |
               Hybrid Search API                Dashboards
                       |
             Check ACL / business data
                       |
                 User-facing result

      Shared operational services:
      Metrics + Tracing + Retry/DLQ + Reconciliation + Rebuild
~~~

### 17.1. How Does a Product Name Change Flow Through?

1. API validates the request and updates `P100`'s name at the source.
2. Outbox/CDC emits the change with ID and version.
3. Search projector receives the event and rebuilds `title` and `bodyText`.
4. Vector projector sees embedded text changed and generates fresh chunks/embeddings.
5. Analytics pipeline updates the product dimension if reports require the new name.
6. Each sink confirms its write; metrics track when updates **actually become query-visible**.
7. On projector errors, events retry or enter DLQ; reconciliation catches lingering drift.

### 17.2. How Does an Inventory Change Flow Through?

When `stock` drops from 12 to 0:

- Inventory source records authoritative state.
- Search updates `available = false` so the product disappears from “in-stock” filters.
- Vector **skips recomputing embeddings** because embedded descriptive text did not change, updating only metadata if filters read `available`.
- Analytics updates inventory snapshots or emits inventory delta facts per model.
- Checkout still checks the inventory source directly to prevent overselling.

Thus, not every event requires **rebuilding every projection from scratch**. Pipelines can inspect **change type** and update only affected parts.

### 17.3. How Does a Product Deletion Flow Through?

- Source records the deletion or status transition.
- Delete event carries ID and version.
- Search deletes or hides the document.
- Vector deletes or invalidates all associated chunks/versions.
- Analytics applies history retention/erasure rules by data class.
- Reconciliation verifies no unauthorized copies remain active.
- Tombstones/version guards prevent stale events from recreating deleted records.

## 18. Designing Sync Flows from Concrete Requirements

Specify each sink before building pipelines:

| Question | Search | Vector | Analytics |
|---|---|---|---|
| Source data | Products, categories, prices, status | Descriptions, content, access metadata | Orders, events, products, customers |
| Target unit | Document by ID | One/many embeddings per entity/chunk | Facts, dimensions, aggregates |
| Transformations | Analyzers, field merging, mappings | Text cleanup, chunking, embedding | Cleaning, joins, rollups, windows |
| ID/version | `productId` + source/component version | `productId` + content/model/chunk version | Business key + event/version |
| Updates | Upsert/partial update | Re-embed on text change; metadata-only when safe | Fact upserts, SCD history, recomputation |
| Deletes | Delete/hide + anti-resurrection | Delete chunks/metadata + manifests | Retention, audit, and data policies |
| Target freshness | Seconds to tens of seconds (example) | Seconds/minutes per inference (example) | Minutes/hours or reporting cycles |
| Reconciliation | IDs, versions, searchable fields | IDs, chunk counts, model version, ACLs | Counts, sums, watermarks, fact accuracy |

Latencies in the table are illustrative and must become measurable SLOs matched to product needs.

### 18.1. Which Sync Strategy Should You Pick?

**Scenario A — Small dataset, infrequent updates, 1-hour lag acceptable:** periodic batch exports work well, provided deletes, watermarks, replays, and reconciliation are handled.

**Scenario B — Product search needs updates within seconds:** CDC or outbox + streaming fits well, paired with version guards and search visibility monitoring.

**Scenario C — Embedding generation is slow:** event stream + job queue/workers for embeddings, tracking model versions and atomic publish/read version switching.

**Scenario D — Reports require historical auditability:** ingest raw events/CDC into durable storage and build facts/dimensions/aggregates with backfills and late-event handling.

**Scenario E — Multiple independent sources:** define per-field authority, component versions, and merge rules; never assume one scalar event version governs the entire projection.

## 19. Misconceptions to Avoid

**“Once committed at the source, search has the new data immediately.”** Not always. CDC, brokers, consumers, index refreshes, and transforms all introduce latency.

**“Using Kafka or a broker gives automatic exactly-once across every store.”** False. Guarantees have strict boundaries; external sinks still see retries, duplicates, and races.

**“Having an eventId eliminates out-of-order updates.”** Event IDs deduplicate single events, whereas event versions/ordering protect against stale overwrites.

**“Snapshotting first and listening to the stream afterward is safe.”** Changes occurring in between are lost. Use consistent CDC/snapshot anchors or verified catch-up.

**“A single timestamp is enough to decide which change is newer.”** Not under clock skew, out-of-order commits, multiple source services, or coarse timestamps. Prefer explicit versions/sequences.

**“Vector indexes only need to upsert new embeddings.”** Insufficient when chunk counts shift, model versions change, or old chunks must be deleted.

**“Embeddings contain no sensitive data because they are just numbers.”** False; govern source inputs, metadata, access paths, and erasure policies.

**“Search and vectors can decide final purchase eligibility.”** Unsafe for read models that can lag. Critical transactions must check the authoritative store.

**“Matching document counts across two stores proves sync is accurate.”** False; verify IDs, versions, critical fields, and delete markers.

**“Fixing consumer code automatically fixes historical data.”** No. Past records need backfills, replays, or versioned rebuilds.

**“Sending errors to a DLQ means they are handled.”** No. DLQs still require repair, replay, and backlog monitoring.

## 20. Practice Exercises

### Exercise 1: Dual-Write Failure

An API updates price in the database successfully, then times out calling search. The API returns an error and the client retries. The retry generates a new event while the seller updates the price again.

**Question:** What divergences can occur, and what design reduces the risk?

**Hint:** Prevent older events from overwriting newer prices, handle partial updates, and deduplicate. Use outbox/CDC from the source, stable IDs/versions, and conditional upserts in search—never blind unguarded retries.

### Exercise 2: Calculating Freshness

A product commits at source at 10:00:00, enters the broker at 10:00:02, starts consumer processing at 10:00:07, writes to sink at 10:00:09, and becomes searchable at 10:00:11.

**Question:** What is the end-to-end freshness lag, and why should broker consumer lag not be reported as the final answer?

**Hint:** From 10:00:00 to 10:00:11 is **11 seconds**. Broker lag omits capture, processing, sink write, and refresh visibility delays.

### Exercise 3: Out-of-Order Vector Updates

Event v8 takes longer to embed than v9. V9 finishes writing first, and v8 finishes afterward.

**Question:** If vector IDs are just `productId` and upserts have no version guard, what happens?

**Hint:** V8 overwrites v9. Use source/content versions, publish-time checks, or version-scoped vectors with safe active-version switching.

### Exercise 4: Deletes and Snapshots

Product v20 is deleted and the delete reaches search. A lagging snapshot batch later pushes v18.

**Question:** What invariant prevents recreating the record?

**Hint:** Reject snapshot v18 when the sink holds a v20 tombstone/delete. Version guards and consistently anchored snapshot + CDC are essential.

### Exercise 5: Analytics Duplicates

A pipeline receives `OrderPaid(orderId=O1, amount=100)` twice and adds 100 to `daily_sales` each time.

**Question:** How is the metric wrong, and how do you fix it?

**Hint:** Total increases by 200 instead of 100. Deduplicate by event ID and maintain idempotent facts keyed by business key, aggregating from normalized state or using proper update/retraction semantics.

### Exercise 6: Choosing Read Models

An online learning platform needs: keyword course search, course recommendations by lecture content, and a monthly completion-rate dashboard.

**Question:** How do these three needs differ in derived data structures?

**Hint:** Search holds course documents and full-text indexes; vectors hold content chunks/embeddings with model versions; analytics holds learning facts, timestamps, learners, and monthly rollups. Identifiers, updates, deletes, and SLOs differ per sink.

### Exercise 7: Multi-Source Search Document

One search document needs `name` from Product, `price` from Pricing, and `available` from Inventory. Product is v7, Pricing v12, Inventory v88.

**Question:** Can a single `sourceVersion = 7` block all stale events?

**Hint:** No. Each component has its own version; track component versions, merge rules, or clearly defined snapshots.

### Exercise 8: Planning a Rebuild

A team upgrades from 384-dimensional to 768-dimensional embeddings while the old store serves live production traffic and source data keeps updating.

**Question:** Outline a plan that drops zero live changes.

**Hint:** Provision a new index/namespace, snapshot with a CDC anchor, compute new embeddings, catch up on stream events, verify completeness and quality, switch queries, and retire the old index once safe—never mixing incompatible embedding spaces.

## 21. Conclusion

Synchronizing primary operational data to search, vector, or analytical stores is a pattern for **building specialized read models over shared business data**. Search optimizes for keywords and filters; vectors optimize for semantic similarity; analytics optimizes for history, aggregations, and reporting. These stores typically update via CDC, outboxes, event streams, or batches rather than acting as primary transaction logs.

A reliable sync architecture solves **complete change capture, stable IDs and versions, idempotency, update ordering, deletions, snapshots/replays, rebuilds, and reconciliation**. Measure freshness from source commit to actual query visibility at the target; consumer ACKs or low broker lag alone never prove target data is right.

When designing, start from **the authoritative source of each field and the accuracy/freshness requirements of each query path**, then choose matching sync pipelines and target schemas. Done well, specialized NoSQL models complement one another while preserving recoverability and explainability.
