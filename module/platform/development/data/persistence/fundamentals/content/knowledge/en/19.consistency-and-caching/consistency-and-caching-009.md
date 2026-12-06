# Consistency Across Primary Tables, Derived Data, and Search Indexes

A Java service may store products in a `products` table, maintain an aggregate table for admin screens, and simultaneously feed product names and descriptions into a search engine. When a user lowers a price from 200,000 to 180,000 VND, data in all three places may **not change at the exact same instant**. If search still returns the old price, or a deleted product keeps appearing in results, the system faces a **consistency issue between primary data sources and derived data**.

Not every temporary divergence is a design flaw: a system can accept *eventual consistency* for search while still enforcing **strong transactions** for placing orders, reserving stock, or billing. The core task is defining the correctness contract, maximum tolerable lag, change-propagation mechanism, recovery when events duplicate or arrive out of order, and how to detect prolonged drift.

This lesson belongs to the **Consistency and Caching** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**. Learners connect knowledge of Java persistence, schemas, transactions, isolation, concurrency, connection management, error handling, and performance tuning to build data pipelines that can be reasoned about, tested, and operated.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **source of truth**, **derived data**, caches, materialized views, and **search indexes**.
2. Explain the difference between consistency within **one transaction in the same DBMS** and consistency across multiple systems.
3. Identify scenarios involving stale data, lost events, duplicate delivery, out-of-order arrival, and indexes retaining deleted documents.
4. Design updates to primary data and an outbox within the same transaction, followed by asynchronous sync to a search engine.
5. Use **event IDs**, **aggregate versions**, idempotency, and newer-version acceptance rules to prevent backward overwrites.
6. Choose strategies for deletes/tombstones, backfills/reindexing, drift detection, and data repair.
7. Design read APIs with explicit contracts for *freshness*, post-write consistency, and behavior when search slows down.
8. Measure sync lag, event backlogs, projection errors, and divergence across data sources.

## 2. Four Concepts Not to Conflate

### 2.1. Primary Table: Source of Truth

The **source of truth** is where the system chooses to keep authoritative state for a given kind of data. Example:

~~~sql
CREATE TABLE products (
    id          BIGINT PRIMARY KEY,
    name        TEXT NOT NULL,
    price       NUMERIC(14, 2) NOT NULL CHECK (price >= 0),
    is_deleted  BOOLEAN NOT NULL DEFAULT FALSE,
    version     BIGINT NOT NULL DEFAULT 0,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

If `products` is defined as the source of truth, critical business decisions—such as at what price an order is accepted—must rely on rules and transactions tied to this source (or a business-confirmed order price snapshot). Never treat an asynchronously lagging search result as the final basis to charge money or issue invoices.

**A source of truth need not be a single table.** In complex domains, authoritative state may span multiple tables and constraints inside one database. Clearly specify **who has write authority** and **which data may be reconstructed**.

### 2.2. Derived Data: Computed or Transformed from the Primary Source

Derived data can be:

- A `product_search_projection` table holding normalized search text.
- A `daily_sales_summary` table holding daily aggregated revenue.
- An order-count summary table by status.
- API-optimized read values, such as DTOs joining multiple tables.
- Caches holding query results or partial entities.
- Documents inside a full-text search engine.

What they share is that data **can logically be rebuilt** from the authoritative source given the rules and necessary facts. Rebuildability must be designed realistically: if a projection depends on historical data that was purged and is no longer retained at the source, a rebuild will be incomplete.

### 2.3. DBMS B-Tree Indexes Differ from External Search Indexes

A **relational index** such as a PostgreSQL B-tree on `products(name)` is a DBMS-managed structure. Table mutations and index updates normally share that DBMS's transaction/recovery mechanics under its query and isolation semantics.

An **external search index**, such as a document collection for full-text search, has its own lifecycle, write API, refresh mechanism, replicas, network errors, and processing latency. It **does not automatically** participate in PostgreSQL transactions.

| Artifact | Purpose | Typical Update Mechanism | Same Transaction as Primary Table? |
|---|---|---|---|
| B-tree index on `products` | Speeds up filters, JOINs, matching sorts | Maintained by DBMS during table writes | Usually shares DB atomicity/transactional visibility |
| Standard relational `VIEW` | Logical query definition over other tables | Computed on view query | Reads under DB transaction semantics |
| Dedicated projection table in same DB | Optimized reads, fewer JOINs/recomputations | Application SQL, triggers, or jobs | **Possible** if same transaction; not automatic |
| Materialized view | Persists precomputed results for fast reads | Refreshed per DBMS policy | Does not auto-sync on every source mutation |
| JVM/Redis cache | Fast value access | TTL, invalidation, write-through, or async | Usually **no** shared transaction with primary table |
| External search index | Full-text, ranking, filtering, faceting | Indexing API/CDC/event pipeline | Usually **no** shared transaction |

The word “index” alone is not enough to infer consistency guarantees. A **DB index** is part of DBMS storage mechanics; an **external search index** is typically a derived copy with its own sync contract.

### 2.4. Cache Is Not a Source of Truth Unless Designed as Such

If Redis keeps `product:42 -> price=200000` while the primary table updated to `180000`, the Redis value is a **stale copy** under cache-aside or the chosen update policy. You must define when and how the cache is refreshed or cleared.

Never assume a short-TTL cache is “consistent enough” for every operation: TTL only caps an entry's lifetime per cache policy, never guaranteeing zero stale values right after commit, especially under concurrent requests.

## 3. Running Example: Product Updates and Search

An e-commerce system holds data in three forms:

~~~text
PostgreSQL (primary source)
  products(id, name, price, is_deleted, version, updated_at)
           |
           +----> Projection table in PostgreSQL (if needed)
           |
           +----> Outbox / CDC ---> Search index
                                     product document {
                                       id, name, price,
                                       searchableText, version
                                     }
~~~

A seller renames product ID 42:

~~~text
Before update:
  products:      id=42, name="Wooden Table",     version=7
  search index:  id=42, name="Wooden Table",     version=7

After COMMIT in PostgreSQL:
  products:      id=42, name="Oak Wooden Table", version=8
  search index:  id=42, name="Wooden Table",     version=7

After sync succeeds:
  products:      id=42, name="Oak Wooden Table", version=8
  search index:  id=42, name="Oak Wooden Table", version=8
~~~

**The interval in between is a temporary inconsistency window.** If the search screen shows stale data for a brief product-approved window, the system still complies with its contract. If the UI promises “rename and see it immediately in search,” the flow above **does not yet satisfy it** and needs another mechanism.

### 3.1. Defining Each Screen's Contract

| User Flow | Suggested Consistency to Consider |
|---|---|
| Save product name/price | Confirm only after primary source transaction commits |
| View just-edited product details | Read from primary source or endpoint guaranteeing fresh value |
| System-wide product search | Eventual consistency with clearly disclosed lag bound |
| Place order, verify stock and price | Re-verify authoritative data inside business transaction |
| Near-real-time summary reports | Needs lag SLA and recomputation rules for late-arriving data |
| Critical audit logs | Usually requires durable events consistent with business writes or equivalent |

Contracts must be agreed upon with product owners and operations—never delegated by default to an ORM library or search engine.

## 4. Guarantee Levels to Distinguish

### 4.1. Atomicity Within One Database Transaction

When updating the primary table and a **projection table inside one database transaction**, the DBMS can commit both or roll back both:

~~~sql
BEGIN;

UPDATE products
SET name = 'Oak Wooden Table',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = 42;

UPDATE product_search_projection
SET name = 'Oak Wooden Table',
    searchable_text = 'oak wooden table',
    version = version + 1
WHERE product_id = 42;

COMMIT;
~~~

A simple illustrative example: it assumes the projection row exists, shared the same pre-update version, and the app verifies **updated row counts**. In practice, guard against missing projection rows, mismatched versions, or second-step failures. Wrapping in a transaction avoids half-commits on error, yet **does not prove projection logic itself is bug-free**.

If projections are maintained by DB triggers, triggers can join the source transaction (depending on DBMS and design); in exchange, logic leaks into the DB, becomes harder to test/manage, and slows every write. With a non-materialized `VIEW`, data is computed on query with no copy to sync.

### 4.2. Eventual Consistency Across Systems

When PostgreSQL and a search engine are two separate systems, they typically **do not share one ACID transaction**. With asynchronous sync, we usually adopt:

- Primary source transaction commits successfully first.
- Changes become durable events or work items.
- Event processors may lag, fail, and retry.
- The search index **converges toward correct state** provided required events succeed, ordering is resolved, and drift repair exists.

Eventual consistency **does not guarantee convergence** if the pipeline drops events permanently, workers halt, updates apply out of order, or the index stops accepting writes. Claiming convergence requires delivery guarantees, deduplication, conflict resolution, deletion handling, and recovery.

### 4.3. Freshness Differs from Durability and Correctness

Three distinct questions:

1. **Durability:** was the intent to update the projection persisted durably, or only held in RAM/thread queues?
2. **Freshness:** how close to current time is the data version reflected by the projection?
3. **Correctness:** even after catching up on every event, do transformation rules, mappings, filters, and deletion logic yield accurate results?

A search index updated one second ago can still be **wrong** if the worker indexed under the wrong tenant or applied flawed price mapping. Optimizing latency never substitutes for verifying correctness.

### 4.4. Commonly Referenced Consistency Types

- **Read-your-writes:** after a successful write, the same user reading back sees their own result per contract.
- **Monotonic reads:** once observing a newer version, subsequent reads do not unexpectedly revert to older versions from unstable routing/mechanisms.
- **Eventual consistency:** copies eventually converge when mutations stop and sync mechanisms operate properly.
- **Strong/transactional consistency:** observations and updates obey concrete transactional/isolation guarantees; never use the word “strong” without context.

Read-your-writes on a detail API can be provided by reading the primary table post-commit, even while full-text search remains eventually consistent. You do not need to force the entire system into one identical guarantee when business needs differ.

## 5. Why Dual-Writing Directly to Two Systems Easily Causes Drift

A seemingly natural implementation:

~~~text
1. UPDATE products in PostgreSQL
2. COMMIT PostgreSQL
3. Send HTTP PUT /search-index/products/42
4. Return success
~~~

At least three failure points exist:

- **DB commit succeeds, app crashes before step 3:** no durable signal tells workers search needs updating.
- **DB commit succeeds, search API errors:** primary data is new, index is old; logging and moving on leaves divergence lingering.
- **Search updates before DB commit, DB rolls back:** the index reflects a change that never became valid primary state.

Reversing to “search first, DB second” does not provide atomicity either: one side failing still leaves inconsistent state.

This is the **dual-write problem**. Adding `try/catch` or calling two APIs inside a Java `@Transactional` method does not put PostgreSQL and a search index into one shared transaction.

~~~mermaid
sequenceDiagram
    participant A as Java API
    participant P as PostgreSQL
    participant S as Search service
    A->>P: UPDATE products
    P-->>A: COMMIT success
    Note over A: Application can crash here
    A-xS: Index product (failed to send)
    Note over S: Search document still holds old version
~~~

If strong cross-system consistency is truly mandatory, evaluate supported distributed coordination protocols or a different architecture. Most search pipelines choose **source transaction + durable event log + derived processing**.

## 6. Transactional Outbox: Linking Source Commit to Sync Intent

**Transactional outbox** writes outgoing events/tasks **inside the same transaction as the primary data change**. It closes the “DB committed yet sync intent wasn't recorded” gap within that database's scope.

### 6.1. Illustrative Schema

PostgreSQL:

~~~sql
CREATE TABLE product_outbox (
    event_id        UUID PRIMARY KEY,
    product_id      BIGINT NOT NULL,
    product_version BIGINT NOT NULL,
    event_type      TEXT NOT NULL,
    payload         JSONB NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    delivered_at    TIMESTAMPTZ,
    claimed_until   TIMESTAMPTZ,
    claim_token     UUID,
    attempt_count   INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX idx_product_outbox_pending
    ON product_outbox (created_at, event_id)
    WHERE delivered_at IS NULL;
~~~

Column roles:

- `event_id` is a **unique event identifier**, used to recognize redeliveries.
- `product_id` points to the source aggregate/row.
- `product_version` increments whenever the source changes.
- `event_type` describes the operation, e.g., `ProductChanged` or `ProductDeleted`.
- `payload` carries enough info for consumers to sync or know how to fetch right data.
- `delivered_at` tracks **relay** status; not proof that all search replicas refreshed and new queries definitely see the data.
- `claimed_until` and `claim_token` let workers coordinate lease-based claiming.
- `attempt_count` supports observability and retry limits.

In a multi-tenant system, include `tenant_id` and enforce tenant isolation from source through projections, caches, and search indexes. This schema omits tenant to keep the transaction focus clear.

### 6.2. One Transaction Updating Both Source and Outbox

~~~sql
BEGIN;

UPDATE products
SET name = 'Oak Wooden Table',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = 42
  AND is_deleted = FALSE
RETURNING id, version;

-- Assume it returns (42, 8); app uses the actual returned version.

INSERT INTO product_outbox (
    event_id, product_id, product_version, event_type, payload
) VALUES (
    '00000000-0000-4000-8000-000000000808',
    42,
    8,
    'ProductChanged',
    '{"productId":42,"version":8}'::jsonb
);

COMMIT;
~~~

The example uses fixed ID/version literals after showing the result for illustration. In real code, the version written to outbox **must come from the successful update**, never guessing `version + 1` from pre-race reads.

If inserting into outbox fails, the transaction must roll back the name change too. If DB commit succeeds, **sync intent remains in the outbox** even if the service crashes before calling search.

### 6.3. Overall Flow

~~~mermaid
flowchart LR
    W["Write API / Java service"] --> T["DB transaction"]
    T --> P["products: source"]
    T --> O["product_outbox"]
    O --> R["Relay / worker"]
    R --> Q["Search API"]
    Q --> I["Search index"]
    R --> M["Ack / retry / metrics"]
    P --> C["Reconciliation / rebuild"]
    C --> I
~~~

The diagram depicts **logical relationships**, not that every arrow is an atomic step. Product and outbox writes are atomic inside the DB; relay–search communication and acking back to the DB happen outside that transaction.

## 7. Java JDBC Example Preserving Proper Write Boundaries

Assuming `products` and `product_outbox` reside in the same PostgreSQL database, an application service can rename a product and insert an event in one JDBC transaction.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class ProductWriteService {
    private final DataSource dataSource;

    public ProductWriteService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long renameProduct(long productId, String newName)
            throws SQLException {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Product name is blank");
        }

        try (Connection connection = dataSource.getConnection()) {
            boolean previousAutoCommit = connection.getAutoCommit();
            Throwable primaryFailure = null;

            try {
                connection.setAutoCommit(false);

                long version;
                try (PreparedStatement update = connection.prepareStatement(
                        """
                        UPDATE products
                        SET name = ?,
                            version = version + 1,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE id = ? AND is_deleted = FALSE
                        RETURNING version
                        """)) {
                    update.setString(1, newName);
                    update.setLong(2, productId);

                    try (ResultSet rows = update.executeQuery()) {
                        if (!rows.next()) {
                            throw new IllegalStateException(
                                "Product missing or deleted");
                        }
                        version = rows.getLong("version");
                    }
                }

                try (PreparedStatement outbox = connection.prepareStatement(
                        """
                        INSERT INTO product_outbox (
                            event_id, product_id, product_version,
                            event_type, payload
                        ) VALUES (
                            ?, ?, ?, 'ProductChanged',
                            jsonb_build_object('productId', ?,
                                               'version', ?)
                        )
                        """)) {
                    outbox.setObject(1, UUID.randomUUID());
                    outbox.setLong(2, productId);
                    outbox.setLong(3, version);
                    outbox.setLong(4, productId);
                    outbox.setLong(5, version);
                    outbox.executeUpdate();
                }

                connection.commit();
                return version;
            } catch (SQLException | RuntimeException failure) {
                primaryFailure = failure;
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            } finally {
                try {
                    connection.setAutoCommit(previousAutoCommit);
                } catch (SQLException restoreFailure) {
                    if (primaryFailure != null) {
                        primaryFailure.addSuppressed(restoreFailure);
                    } else {
                        throw restoreFailure;
                    }
                }
            }
        }
    }
}
~~~

This example **illustrates the transaction/outbox mechanism**, not a complete production service. Takeaways:

1. `UPDATE ... RETURNING version` succeeds only if the source row still satisfies conditions, returning the exact new version.
2. `INSERT product_outbox` uses **the same connection and same transaction**; no need to call search from this method.
3. `commit()` concludes the atomic write unit. `Connection.close()` in `try-with-resources` returns the lease to the pool when using a pooled `DataSource`.
4. On failure, the service rolls back and preserves secondary rollback exceptions in `suppressed` rather than masking the root cause.
5. If the network drops during `COMMIT`, transaction outcome may be **uncertain**. Clients/services need command IDs and idempotency/reconciliation when commands can be resent. Never blindly retry every `SQLException`.
6. When resetting `autoCommit`/closing fails, distinguish **cleanup errors** from **commit errors** instead of concluding changes were not saved. Framework transaction managers can help manage these branches in real systems.

In Spring, annotating the application service with `@Transactional` while both the update repository and outbox repository join **the same transaction manager** achieves the same goal. Never execute external HTTP indexing inside this transaction.

## 8. Relay: At-Least-Once Delivery and Idempotency

Outbox persists delivery intent durably, yet there is no default atomic commit spanning **the search API** and **PostgreSQL's delivered flag**.

Example:

~~~text
1. Relay fetches event E8 from outbox.
2. Relay sends E8 to search index -> search accepts.
3. Relay crashes before marking delivered_at.
4. Relay restarts and sends E8 a second time.
~~~

This is **at-least-once delivery**: the same event may be delivered multiple times. Real contracts must ensure reprocessing **causes no wrong results**, rather than assuming *exactly once* across all systems.

### 8.1. Never Hold a DB Transaction Across Long Network Calls

Wrong approach:

~~~text
BEGIN
 SELECT ... FOR UPDATE SKIP LOCKED
 Call search API for 10 seconds             <- still holding DB transaction
 UPDATE outbox SET delivered = true
COMMIT
~~~

This holds DB connections and row locks while waiting on the network, hurting throughput and risking pool exhaustion.

A common worker design:

1. **Claim** a batch of events using a short transaction and a lease/correlation token.
2. Commit the claim transaction; release database locks.
3. Call the search API outside any transaction.
4. On success per indexing contract, record ack/`delivered_at` matching the still-valid token.
5. On failure, retry with backoff; if the lease expires, events can be reclaimed.

Illustrative claim query in PostgreSQL:

~~~sql
BEGIN;

WITH picked AS (
    SELECT event_id
    FROM product_outbox
    WHERE delivered_at IS NULL
      AND (claimed_until IS NULL OR claimed_until < CURRENT_TIMESTAMP)
    ORDER BY created_at, event_id
    LIMIT 20
    FOR UPDATE SKIP LOCKED
)
UPDATE product_outbox AS o
SET claim_token = '00000000-0000-4000-8000-000000000999'::uuid,
    claimed_until = CURRENT_TIMESTAMP + INTERVAL '30 seconds',
    attempt_count = attempt_count + 1
FROM picked
WHERE o.event_id = picked.event_id
RETURNING
    o.event_id, o.product_id, o.product_version,
    o.event_type, o.payload, o.claim_token;

COMMIT;
~~~

After indexing succeeds, acking should condition on `event_id` and `claim_token`:

~~~sql
UPDATE product_outbox
SET delivered_at = CURRENT_TIMESTAMP,
    claimed_until = NULL,
    claim_token = NULL
WHERE event_id = :event_id
  AND claim_token = :claim_token
  AND delivered_at IS NULL;
~~~

`:event_id` and `:claim_token` are named-parameter placeholders used by SQL libraries; with raw JDBC `PreparedStatement`, replace with `?` and bind values. Check the **affected row count**; if zero, the worker may have lost lease ownership or the event was already handled elsewhere.

**Note:** the 30-second lease example is illustrative only. If indexing can outlast the lease, renew leases or coordinate properly. Tokens prevent stale acks, yet **do not stop an old worker from calling search late**; **version checks at the search destination** remain necessary.

### 8.2. ACK Does Not Mean Search Reads See It Immediately

Many search engines distinguish “indexing API accepted/wrote the change” from “search results refreshed and are queryable.” When recording `delivered_at`, define **which phase** ack represents instead of presenting `delivered` as search-layer read-your-writes.

If the product needs to know a document is queryable, track refresh/visibility status per engine capabilities or read from the primary source for post-write screens.

## 9. Out-of-Order Events: Why Versions Are Essential

Two consecutive product edits:

~~~text
DB:
  E8: product 42, version 8, name="Oak Wooden Table"
  E9: product 42, version 9, name="Premium Oak Wooden Table"

Due to network/retries, E9 reaches search before E8.
~~~

If the search index only applies “last write wins by **event arrival order**”:

~~~text
T1: apply E9 -> search version 9, newer name
T2: apply E8 -> search version 8, older name
~~~

The final state **regresses in version**, even though every event delivered successfully.

### 9.1. Version-Based Convergence Rule

One strategy gives each search document a `source_version`. The consumer applies updates only if the incoming version is **greater than** the stored version, via **atomic compare-and-write at the destination** or search-engine versioning features:

~~~text
function apply(event):
    current = indexed source_version for product_id

    if event.version < current:
        ignore as stale
    else if event.version == current:
        treat as duplicate / verify idempotency
    else:
        atomically upsert newer document / delete tombstone
~~~

This pseudocode states the **logical contract**. Real implementations must prevent two workers from reading an old version concurrently and overwriting each other; a non-atomic **read-then-write** in the consumer is insufficient. Use conditional updates, external versioning, compare-and-set, key-based partitioning, or equivalent engine-provided sync primitives.

### 9.2. Versions Must Scope to the Right Data Unit

A `product_version` incrementing monotonically per **each product** works for ordering edits to that product. It does not establish a global order across all products or between products and other aggregates.

If a product's search document combines multiple sources (`products` + `categories` + `inventory`), `product_version` alone cannot tell whether the product document went stale when a category was renamed. Design one of:

- Re-emission streams for affected products.
- Version vectors/watermarks for dependent sources if needed.
- Or workers reading **current authoritative state** and rebuilding the document from related tables, with backward-overwrite guards on write.

Never use timestamps as a shortcut replacement for versions: multi-host clocks, precision limits, delayed events, and retries prevent timestamps from reliably reflecting commit order.

### 9.3. Store Only ID in Events or Full Snapshots?

**Minimal event**:

~~~json
{
  "eventId": "e-8",
  "productId": 42,
  "version": 8,
  "type": "ProductChanged"
}
~~~

Workers query current product state from DB. Pros: tiny payloads and projections built from latest state. Cons: extra queries, source state may already reach version 9 before processing event 8, and version checks on write remain required.

**Snapshot-carrying event for indexing**:

~~~json
{
  "eventId": "e-8",
  "productId": 42,
  "version": 8,
  "type": "ProductChanged",
  "document": {
    "name": "Oak Wooden Table",
    "price": "180000.00",
    "isDeleted": false
  }
}
~~~

Pros: easy replay of exact point-in-time content, fewer source queries. Cons: larger payloads, event schema evolution, personal data/secrets duplicated in more places, and documents may lack fields from other tables.

Both options need **idempotency, ordering handling, and schema versioning**. Pick based on projection needs, load, and data policies—never treating one as universally right.

## 10. Deletes, Tombstones, and the Risk of “Resurrecting” Products

Record deletion is special because after a hard delete, workers may **no longer read source state** to know the search document must be deleted.

~~~text
1. Product 42 has source_version=9 in search.
2. Source deletes product 42, emits E10: ProductDeleted.
3. Search deletes document 42.
4. E9 redelivers late -> search upserts product 42.
5. Product 42 reappears despite source deletion.
~~~

If the search system retains no version marker of the delete, an old event can recreate the deleted document.

### 10.1. Soft Deletes and Tombstones

Common approaches:

- **Soft delete** in the source table: `is_deleted = true` and increment `version`. Workers see the deleted status and remove or hide the document.
- **Tombstone event**: emit `ProductDeleted(productId, version)` so consumers apply versioned deletes.
- **Tombstone in projection**: keep a tiny record of ID and deletion version long enough to reject older events.
- **Rebuild from current source**: when rebuilding the entire index, omit deleted rows.

Search engines may have internal version/tombstone mechanisms with fixed retention periods. **If deletion markers are purged before stale events can arrive**, anti-“resurrection” protection breaks. Coordinate event retention, replay capability, tombstone lifetimes, and version-application rules.

### 10.2. Deleting Sensitive Data Is Not Just Deleting One Document

When personal data deletion is required, inspect every replica: primary source, outbox payloads, logs, backups, caches, indexes, dead-letter queues, and temporary reindex copies. Tombstone/versioning strategies aid correctness yet must comply with system data-retention and erasure obligations.

Do not retain old event snapshots containing sensitive data indefinitely solely for replay. Event schemas and retention must obey data policies from the start.

## 11. Change Data Capture (CDC) and Event-Driven Projections

Besides outbox polling, **Change Data Capture** (CDC) reads committed mutations from database transaction logs, such as PostgreSQL logical decoding/WAL or MySQL binlog.

Common flow:

~~~text
App writes DB transaction
        |
        v
Database transaction log
        |
        v
CDC connector
        |
        v
Event stream / queue
        |
        v
Projection worker -> search index
~~~

### 11.1. What Does CDC Solve and Not Solve?

CDC avoids manual table polling and lets streams resume from log offsets after failures. Yet it does not place the search index into the DB transaction.

Design carefully for:

- **Initial snapshot:** capture existing data before streaming changes.
- **Offsets/checkpoints:** know how far the connector read and how to resume after errors.
- **Log retention:** ensure the connector never falls far enough behind to lose needed log segments.
- **Transaction boundaries:** never emit uncommitted writes as effective changes.
- **Ordering:** maintain or restore per-aggregate order; partition streams by `product_id` where appropriate.
- **Schema evolution:** column/type changes must not break running consumers.
- **Duplicates/replays:** idempotent consumers tolerating redelivered messages.

If an app infers business events purely from source-table CDC, an `UPDATE` might not express **business intent** or multi-table transaction relationships. You can pair **outbox + CDC**: write business events to outbox in the transaction, then let CDC stream outbox changes. Both techniques complement each other.

### 11.2. Never Promise Unfounded Absolute Ordering

An event stream can preserve order within one partition yet offer no global order across partitions. Parallel workers can also commit results to search in a different order than received.

Database commit order, event emission order, delivery order, and index refresh order **are not guaranteed to match**. Converging by `aggregate_version` with atomic destination writes removes reliance on unguaranteed end-to-end ordering assumptions.

## 12. Derived Data Inside the Same DB: Views, Materialized Views, Projection Tables

Not every project needs an external search engine. For moderate query sets, most derived data can stay inside the DBMS.

### 12.1. Standard Views

~~~sql
CREATE VIEW active_products AS
SELECT id, name, price
FROM products
WHERE is_deleted = FALSE;
~~~

A regular `VIEW` is a query definition; querying it reads source tables under transactional semantics. There is no separate copy to sync. It aids SQL reuse without automatically making heavy queries fast.

### 12.2. Materialized Views

~~~sql
CREATE MATERIALIZED VIEW product_price_bands AS
SELECT
    CASE
        WHEN price < 100000 THEN 'LOW'
        WHEN price < 500000 THEN 'MID'
        ELSE 'HIGH'
    END AS price_band,
    COUNT(*) AS product_count
FROM products
WHERE is_deleted = FALSE
GROUP BY 1;
~~~

Materialized views persist computed results as of creation/refresh time. In PostgreSQL, **`REFRESH MATERIALIZED VIEW`** runs per policy; source updates do not automatically update materialized view rows on every transaction.

~~~sql
REFRESH MATERIALIZED VIEW product_price_bands;
~~~

`REFRESH MATERIALIZED VIEW CONCURRENTLY` has its own prerequisites (such as a matching unique index on the materialized view and PostgreSQL rules). Never assume this option is always usable or instantaneous.

The freshness contract of a materialized view is **its schedule and last successful refresh**, not per-record synchronous updates.

### 12.3. Synchronously Updated Projection Tables

Example:

~~~sql
CREATE TABLE product_search_projection (
    product_id      BIGINT PRIMARY KEY REFERENCES products(id),
    name            TEXT NOT NULL,
    searchable_text TEXT NOT NULL,
    price           NUMERIC(14, 2) NOT NULL,
    source_version  BIGINT NOT NULL
);
~~~

If transactions modifying `products` also update `product_search_projection` accurately before commit, both tables share **common atomicity guarantees**. However:

- Every write path to source data (APIs, jobs, migrations) must update the projection or rely on proper triggers.
- Complex projections slow down write transactions.
- Buggy derivation formulas still write bad data atomically.
- Missing projection rows may require `INSERT ... ON CONFLICT DO UPDATE` with explicit version rules.
- Schema/formula changes require backfills and legacy-data testing.

**Atomicity does not automatically equal correctness.** Correct transactions never substitute for sound transformation logic and update policies.

## 13. Read Experience While the Search Index Lags

Suppose the product-update API returns success with `version = 8`, yet the search index is still at `version = 7`. There are multiple ways to shape the read contract.

### 13.1. Post-Write Reads from Primary Source

The API returns the updated object directly, or the detail endpoint `GET /products/42` queries PostgreSQL so the new name appears right away. Full-text search screens can show a notice like “Updating search results.”

Pros: avoids blocking writes on search. Cons: the same product briefly looks updated on detail pages while stale in search listings.

### 13.2. Explicit Sync Status

The API can return:

~~~json
{
  "productId": 42,
  "sourceVersion": 8,
  "writeStatus": "COMMITTED",
  "searchVisibility": "PENDING"
}
~~~

`COMMITTED` means only that the primary source transaction finished. `PENDING` means search has not yet confirmed required visibility—never promising full-text queries immediately see the update.

If workers record `indexed_version` per product, UI/APIs can show progress. Clarify whether `indexed_version` means **index API accepted**, **replica refreshed**, or a query confirming visibility—never conflate those three into one vague status.

### 13.3. Bounded-Timeout Wait Until Version Visible

An API can request “wait until search sees at least version 8,” then return results or a pending status after a short timeout. This improves user-perceived freshness, provided you have:

- A signal reflecting **real search visibility**.
- Timeouts preventing unbounded HTTP requests/DB connections.
- Bounded polling and load controls.
- Explicit timeout responses, never pretending sync finished.

Never hold PostgreSQL write transactions open while waiting on external search. Source transactions must commit first so relays can pick up events.

### 13.4. Never Use Search as Final Check for Sensitive Operations

When a user selects a product from search results, checkout must re-verify price, stock, and status at the authoritative source within proper transaction boundaries. Stale search results must never directly trigger fulfillment or billing.

Also guard **access-control safety**: if a search index lags on permission/tenant membership updates, it could return documents a user is no longer allowed to see. For sensitive data, apply consistent authorization checks on the serving path or sync permissions tightly within security SLAs—never assume eventual consistency is fine for permission changes.

## 14. Reindexing, Backfilling, and Recovering Divergent Data

Even pipelines with solid retries need **full rebuild** mechanisms when changing mappings, adding fields, fixing projection bugs, or detecting index drift.

### 14.1. Why “Delete Index and Reload” Rebuilds Can Lose Updates?

Scenario:

~~~text
T0: start reading all products for rebuild.
T1: product 42 read at version 8.
T2: app updates product 42 to version 9.
T3: index rebuild writes snapshot version 8.
T4: rebuild finishes without catching up T2 changes.
~~~

If event version 9 is not processed properly on the new index, the rebuild **regresses to version 8**. Even fast rebuilds create consistency holes if snapshots are not coordinated with change streams.

### 14.2. Safe Blue-Green Rebuild Strategy

A general approach:

1. Create a **new index** with a new schema version/name, not yet serving primary queries.
2. Establish a snapshot/CDC mark or mechanism capturing mutations occurring during backfill.
3. Load data from the authoritative source into the new index with `source_version`.
4. Replay or resume the change stream from the matching mark; handle duplicates/reordering via version checks.
5. Verify record counts, sample contents, versions, and lag; require explicit “caught up” criteria.
6. Switch search aliases/routers to the new index via supported mechanisms, with a rollback plan.
7. Monitor post-cutover, deleting the old index only after verification and retention buffers expire.

If snapshots lack a stream-consistent mark, design a tail-scan/reconciliation pass at the end. Never cite “CDC is running” alone as proof no mutations were missed.

### 14.3. Reconciliation: Comparing and Fixing Drift

Periodically or after incidents, compare primary source and projection:

- Fetch IDs, delete flags, and source versions.
- Check corresponding documents in search/projections.
- Detect **missing**, **stale** (older version), **extra** (absent in source), and **incorrect** (wrong content/mapping despite matching version).
- Queue repairs with rate limits and track outcomes.
- When search shows a higher version than source, investigate source-of-truth rules before blindly overwriting.

Matching `source_version` alone **does not prove all fields indexed cleanly**. Checksums/canonical representations of relevant fields, sample audits, and mapping tests help catch transformation bugs.

Reconciliation matters because at-least-once delivery and idempotency handle transport failures, yet **cannot fix buggy projection logic**.

## 15. Resilience: Transient Errors, Poison Events, and Dead Queues

### 15.1. Classifying Projection Worker Errors

| Error | Examples | Appropriate Response |
|---|---|---|
| Transient | Search server unavailable, network drop, rate limit | Bounded retries, exponential backoff + jitter |
| Version conflict | Event 8 arrives after event 9 | Ignore old event per version/idempotency rules |
| Invalid data | Payload missing required fields, bad schema | Quarantine, alert, fix serializer/mapping |
| Auth/credentials | Search credentials expired | Ops alert, rotate credentials, avoid tight retry loops |
| Source data gone | Product hard-deleted | Handle delete/tombstone per contract, never resurrect |
| Config/mapping error | Search field type mismatches data | Fix mapping and consider reindexing |

### 15.2. Dead-Letter Queue (DLQ)

When an event fails after reasonable retries, move it to a **dead-letter queue** or durable error state. A DLQ is not a “trash bin”: it requires ownership, alerts, triage workflows, replay capabilities, and data policies.

Without a DLQ, one poison event can block an entire partition or loop retries forever. If a DLQ drops events without repairing projections, the system may never converge. Thus **reconciliation and remediation** are essential.

### 15.3. Do Not Mistake Duplicates for Invalid Outcomes

Receiving the same event twice is normal under at-least-once delivery. Idempotent consumers accept or ignore duplicates without corrupting state. Only anomalous duplicates (e.g., two different event IDs sharing a version with conflicting payloads) need deep investigation.

## 16. Monitoring: Measure Convergence, Not Just Events Sent

A proper dashboard separates **pipeline health**, **sync lag**, and **data correctness**.

| Metric | Meaning |
|---|---|
| Outbox backlog count | Number of unfinished events |
| Oldest undelivered event age | Age of oldest pending event; crucial signal when backlog is small yet stuck |
| Source commit → index accepted lag | Time from source commit until search API accepts |
| Source commit → search visible lag | Time until search queries actually observe the version |
| Retry count / failure rate | Transient error levels and retry pressure |
| DLQ count / oldest age | Events needing manual/system remediation |
| Projection version gap | Version delta between source and derived documents |
| Missing / extra / stale rate | Reconciliation outcomes on samples or full scans |
| Rebuild progress / catch-up lag | Backfill status and safe cutover readiness |
| Search indexing throughput | Worker/destination capacity vs. source mutation rate |
| End-user freshness complaints | Real-world indicator when UI breaches contract |

### 16.1. Setting Data Freshness SLOs

A product requirement might state: “99% of product name updates appear in search within 10 seconds.” Measure **actual visibility latency**, not merely `outbox.delivered_at` or acked event counts.

The 10-second figure here **is only an SLO example**, not a technical default. Depending on domain, price, permission, stock, or sensitive changes may require tighter SLOs or primary reads.

### 16.2. Impact-Driven Alerts

Useful alerts typically include:

- Backlog/oldest age continuously exceeding threshold.
- Zero events synced while the source receives writes.
- Spiking failure, retry, or DLQ rates.
- Reconciliation finding stale/extra/missing rates above error budgets.
- Processing throughput trailing event-generation rate over sustained periods.
- Index mapping/alias cutover failures or rollback signs.

Avoid alerting solely on total event counts: during traffic spikes, backlogs can grow briefly yet still drain inside SLO. **Backlog age and actual visibility lag** usually provide better context.

## 17. Choosing Architecture by Requirements

| Condition / Need | Approach Worth Considering | Limits to Verify |
|---|---|---|
| Query computable from primary tables, not too heavy | SQL query or `VIEW` | Query cost and indexing |
| Projection in same DB, must commit with business write | In-transaction update or triggers | Every write path must preserve invariants |
| Large aggregations, minutes of lag acceptable | Materialized view + refresh | Refresh schedule, backfills, locks, resources |
| Read cache, brief staleness acceptable | Cache-aside + TTL/invalidation | Stale-fill races, permissions, fallbacks |
| Full-text search, eventual consistency acceptable | Outbox/CDC + search index | Retries, ordering, deletes, visibility SLO |
| Search must reflect writes immediately | Authoritative reads or bounded wait on version | Load, latency, visibility contract |
| Projections spanning multiple aggregates | Rebuild from source + version/dependency tracking | Cannot rely on single-table version alone |
| Multi-replica/region and multi-writer | Explicit ownership/conflict design; may need different architecture | Never assume wall-clock last-write-wins |
| Sensitive access-controlled data | Read-path authorization / strict permission sync | Eventual search staleness can leak data |

No single architecture fits all. Choose after deciding **authoritative source**, **tolerable stale window**, **fault tolerance**, **operational cost**, and **rebuildability**.

## 18. Testing Concurrent Schedules and Failure Modes

Good integration tests deliberately trigger scenarios happy paths miss.

### 18.1. High-Priority Cases

1. **DB rollback:** `products` updates in transaction yet outbox insert fails; verify both source change and outbox roll back together.
2. **Crash after commit:** source and outbox commit, Java service stops before calling search; after relay restarts, index catches up.
3. **Index succeeds, ack fails:** event redelivers, projection stays accurate with no bad side effects.
4. **Out of order:** E9 applies before E8; index does not regress from version 9 to 8.
5. **Two concurrent workers:** lease expires mid-way, old worker sends late; search-side conditional version update blocks stale overwrite.
6. **Delete after upsert:** E10 delete runs before late E9 update arrives; deleted document does not reappear.
7. **Backfill concurrent with writes:** data mutates during rebuild; new index reaches valid state after catch-up.
8. **Poison event:** schema-invalid payload; worker does not retry endlessly, alerts fire, remediation exists.
9. **Slow search refresh:** `delivered_at` is set yet search queries miss it; API does not falsely report visible.
10. **Multi-table related updates:** category or stock price changes; derived document rebuilds properly from all needed sources.
11. **Access-permission changes:** stale search results do not expose data beyond security contract.
12. **Network drop on `COMMIT`:** test command idempotency and reconciliation rather than blind retries.

### 18.2. Sample Expectations Table

| Execution Schedule | Primary DB | Outbox/Stream | Search Index | Expectation |
|---|---|---|---|---|
| Normal commit write | Version 8 | E8 durably persisted | 7 → 8 | Converges |
| Write rollback | Remains version 7 | No committed E8 | Remains 7 | Never indexes uncommitted changes |
| E8 delivered twice | Version 8 | Duplicate E8 | Version 8 | No duplicated side effects |
| E9 then E8 | Version 9 | Out of order | Version 9 | No backward overwrite |
| Delete E10 then upsert E9 | Deleted at version 10 | Late E9 | Deleted/tombstone 10 | No resurrection |
| Search temporarily down | Version 11 | E11 backlog | May remain 10 | Alert and retry/reconcile |
| Rebuild from older snapshot | Version 12 | Has tail events | New index 12 | No lost mutations during rebuild |

Tests should assert **final states** and **permitted intermediate states**, not only that a worker invoked a mock search client. Where possible, test with production-matching DBMS and search engines, controlling ordering via barriers/latches to reproduce races.

## 19. Self-Check Exercises

### Exercise 1: Source of Truth or Projection?

The `products` table holds official prices, while the search index holds a price copy for filtering. After a seller lowers a price from 200,000 to 180,000 VND, search still holds 200,000 for three seconds. Which price should checkout use?

**Hint:** Read/verify the authoritative price per business rules at checkout, never trusting stale search prices. Three seconds of lag may be acceptable for search UI if the contract says so.

### Exercise 2: Dual-Write

An application `COMMIT`s PostgreSQL then calls the search API. After commit, it crashes before calling search. What keeps the system in sync?

**Hint:** Write outbox in **the same transaction** as the source change, or use durable CDC capturing all required mutations. Workers recover pending events on restart.

### Exercise 3: Duplicate Delivery

A worker sends E8, search applies it cleanly, yet the worker crashes before marking sent. E8 redelivers. Is this an outbox bug?

**Hint:** Not necessarily. At-least-once delivery can redeliver; consumers must be idempotent, checking event IDs/versions and applying state safely.

### Exercise 4: Out of Order

Search has indexed version 9 yet receives event version 8. How should it handle this?

**Hint:** Ignore the old event via an **atomic compare-and-write at the search side** or equivalent versioning mechanism. Never read version then write unconditionally.

### Exercise 5: Deletion and Reappearance

A product was deleted at version 10, yet an upsert event for version 9 redelivers afterward. How do you stop the document from resurrecting?

**Hint:** Use tombstones/versioned deletes with sufficiently long retention, or enforce destination-side versioning guards. Rebuilds must also exclude deleted records.

### Exercise 6: Materialized View

A PostgreSQL materialized view summarizes sales. The `orders` table just added a new order, yet the view still shows the old total. Does this contradict the atomicity of the order-insert transaction?

**Hint:** No. Materialized views hold results from the last refresh; they do not update automatically with every source write. Define a refresh/freshness schedule contract.

### Exercise 7: Multi-Table Projection

A search document combines `product.name` and `category.name`. Updating a category does not increment `product.version`. Is tracking `product.version` alone enough?

**Hint:** No. You need category events that rebuild affected products, or an additional version/dependency mechanism.

### Exercise 8: Search Accepted Yet Not Visible

The relay gets a success response from the indexing API and sets `delivered_at`. Immediately afterward a user searches and does not see the new product. Can we conclude the system is broken?

**Hint:** Understand the search engine's refresh contract and SLO. Indexing ACK does not necessarily mean immediate query visibility. If UI promises instant search visibility, use read-your-writes or wait on visibility.

### Exercise 9: Rebuild During Writes

A rebuild job reads snapshot version 5. Meanwhile the source advances to version 6. The job completes and switches the alias to the new index without replaying tail changes. What is the risk?

**Hint:** The new index holds stale data; pair snapshots with stream/CDC from a consistent mark and verify catch-up before cutover.

### Exercise 10: Security Risk

Document access permissions were just revoked in the database, yet the search index still allows queries under old permissions for 30 seconds. Can this be dismissed as purely a UX issue?

**Hint:** No. For sensitive documents, stale authorization can be a security vulnerability. Enforce authoritative permission checks on reads or ensure permission updates meet strict security SLAs.

## 20. Takeaways

- **Identify the source of truth before designing copies.** Primary tables hold authoritative data; projections, caches, and search indexes are representations for querying and performance.
- **DB indexes differ from external search indexes.** Relational indexes are maintained by the DBMS under DB transaction semantics; external search needs its own sync pipeline.
- **Same transaction enables shared commit/rollback.** Projections inside the same database can update atomically with the source, yet transformation logic and all write paths must remain sound.
- **Dual-write is not atomic by itself.** Outbox/CDC gives a durable path to transmit committed changes without holding DB transactions open during search calls.
- **At-least-once requires idempotency and versioning.** Duplicate events, reordered arrivals, or slow workers must never regress projection state.
- **Deletes require tombstones or anti-resurrection guards.** Especially with replays and long retention, deleting a document without tracking version lets old events bring it back.
- **Eventual consistency needs SLOs and drift repair.** Measure freshness/visibility, backlog age, DLQs, and reconciliation, while maintaining safe reindexing procedures when schemas or mappings evolve.
- **Read according to business correctness.** Search may lag, yet checkout, permissions, and sensitive actions must rely on authoritative sources/states per proper contracts.

Designing consistency across primary tables, derived data, and search indexes is not merely moving events quickly. It is **explicitly defining data ownership, preserving write intent, handling reordering and failures, and verifying convergence**. By combining source transactions, outbox/CDC, data versioning, idempotency, reconciliation, and monitoring, the Java persistence layer serves fast queries while preserving the correctness the business requires.
