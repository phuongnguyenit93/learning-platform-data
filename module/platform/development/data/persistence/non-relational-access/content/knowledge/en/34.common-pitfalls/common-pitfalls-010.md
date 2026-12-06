# Assuming Search Indexes or Derived Replicas Are Always Synchronized With the Source

## 1. Where Does the Mistake Lie?

In Java applications using MongoDB, Redis, Cassandra, Neo4j, or search engines like OpenSearch/Elasticsearch, the same business information often lives in multiple places:

- MongoDB stores product catalogs, orders, or accounts as the **source of truth**.
- Redis holds caches, leaderboards, or session state; some entries can be rebuilt from the source, while others may be primary data.
- OpenSearch/Elasticsearch maintains indexes for full-text search, filtering, and sorting.
- Cassandra may store query-specific read tables, such as order history per customer.
- Neo4j may maintain relationship projections like “which products a customer bought” for recommendations.

Each replica has its own query goal, update mechanism, and visibility timing. When a write to the source succeeds, that **does not prove** every derived copy has updated. Concluding “all systems hold identical data” is only valid under an explicit consistency contract and verification mechanism.

Suppose at 10:00:00 a Java service updates MongoDB: product `P42` drops in price from 120,000 to 95,000 VND and goes off-sale. OpenSearch still serves the old document until 10:00:18, and the Redis cache has not expired yet. Users can still discover the product at the old price or see a Buy button. If the ordering service trusts pricing and sellability from the search index, it risks mischarging or accepting invalid orders.

The problem goes beyond “a few seconds of delay”. It can also cause lost updates, state regressions to older versions, deleted records reappearing, or derived tables drifting indefinitely without detection and repair.

## 2. Distinguishing Data Sources, Replicas, and Consistency Levels

The “source of truth” must be defined **per entity and per attribute**. MongoDB might be authoritative for product prices, whereas a payment service or ledger owns payment status. A derived replica never becomes authoritative merely because it answers queries fast.

| Store / Data Type | Typical Role | Why Can It Drift From Source? | Safe Usage |
| --- | --- | --- | --- |
| Primary MongoDB collection | Persists validated business data | Primary/secondary replication lag on replica reads, or multi-system failure | Pick read/write concerns per need; check business preconditions at source |
| OpenSearch/Elasticsearch | Search, filtering, suggestions | Event pipeline lag and index refresh intervals | Resolve IDs and render lag-tolerant UI; re-validate critical fields at source |
| Redis cache | Reduces source read load | Delayed invalidation, long TTLs, cache-fill races, mixed versions | Bound TTL by sensitivity, use versioned keys/invalidation, fall back to source |
| Cassandra read model | Partitioned/per-customer query tables | Async sync, partial write failures, non-global event ordering | Define acceptable lag and reconcile per partition |
| Neo4j graph projection | Relationships and graph traversals | Delayed events, missed deletes, node identity drift | Treat graph as a projection; verify security/transactional edges at source |

Frequently confused consistency terms:

| Term | Practical Meaning | What Is Not Guaranteed |
| --- | --- | --- |
| **Eventual consistency** | Once mutations stop, if the pipeline keeps running properly and drains backlog, replicas eventually converge | No default convergence time bound; if events drop or consumers stall, replicas never converge |
| **Read-your-writes** | After a user writes, their subsequent read sees at least the version they wrote | Does not exist automatically when reading via async search indexes |
| **Monotonic reads** | A reading session does not “step backward” from a newer seen version to an older one | Absent when requests hit replicas/caches at varying lag |
| **Strong consistency / linearizability** | Reads after a completed write observe real-time ordered state within the system providing that guarantee | Never spans MongoDB + Redis + search + Neo4j automatically |
| **Event received** | Consumer or broker accepted the message | Does not mean index write succeeded, index refreshed, or search queries see it |

In particular, *index write succeeded* and *document becomes searchable* can still be two distinct moments in search engines with periodic refresh intervals.

## 3. Scenarios That Create Drift

### 3.1. Non-Atomic Dual-Writes Across Two Stores

```mermaid
sequenceDiagram
    participant API as Java API
    participant DB as MongoDB (source)
    participant Search as Search index (derived)
    API->>DB: Update P42 to version 8
    DB-->>API: Success
    API->>Search: Update P42 to version 8
    Search--xAPI: Timeout / network error
    Note over DB,Search: MongoDB is at v8; search stays at v7
```

There is no default shared ACID transaction across MongoDB and a search engine. Reversing the write order (search first, MongoDB second) does not fix it: the source can still reject the write after the index already changed. If the Java process crashes between calls, the second write may never happen.

### 3.2. Duplicate, Out-of-Order, or Queued Events

CDC streams or message brokers typically offer *at-least-once* delivery, so consumers must tolerate duplicate events. Under parallel processing, events for the same entity can apply out of order unless partitioned and version-checked.

Suppose the source commits:

| Event | Product Version | Price | Sellable? |
| --- | ---: | ---: | --- |
| E21 | 21 | 120,000 | Yes |
| E22 | 22 | 120,000 | No |
| E23 | 23 | 95,000 | No |

Search receives **E23 → E21 → E22**. With blind overwrites, the index ends up showing 120,000 and off-sale even though the source has 95,000. If E23 carries only the *price delta* rather than a full snapshot, skipping E21/E22 during fresh indexing even leaves sellability missing; design event payloads and version-gap handling explicitly.

### 3.3. Deletes and TTLs Not Propagated Completely

Dropped delete events leave deleted documents showing up in search results. Conversely, if search physically deletes a document and then receives a late `UPSERT` event, the deleted record resurrects. In Redis, key TTL expiration does not delete data in other stores. Nor do Cassandra or cache TTLs reliably emit business-grade delete events across all configurations.

Access revocation, hiding products, and personal-data erasure are scenarios where stale projections cause far worse damage than stale display text.

### 3.4. Backfills and Live Traffic Overwriting Each Other

When rebuilding an index from a 09:00 snapshot, the backfill job may encounter `P42` at version 7 after the live event stream already advanced `P42` to version 8. Unconditional backfill overwrites push search backward. Conversely, scanning without capturing changes made during the scan leaves the new index missing updates as soon as it goes live.

### 3.5. Reading Multiple Projections and Assuming One Transaction

A page may pull product names from search, prices from Redis, and stock from MongoDB. Each answer was valid at a different instant, **not at a unified snapshot**. Never treat that composite view as a consistent transaction—especially not for pricing, stock reservation, or authorization.

## 4. Designing a Recoverable Update Pipeline

A widely used pattern is the **transactional outbox**: persist business data and an outbound event inside the same source transaction; a background publisher forwards events to a broker, and consumers update indexes. Where reliable database change logs exist, CDC can replace or complement outbox depending on needs.

```mermaid
flowchart LR
    A["Java API"] -->|"Single transaction at source"| B["MongoDB: products + outbox"]
    B --> C["Outbox publisher / CDC"]
    C --> D["Message broker"]
    D --> E["Idempotent indexer"]
    E --> F["Search index"]
    D --> G["Cache invalidator"]
    G --> H["Redis"]
    D --> I["Graph projector"]
    I --> J["Neo4j / Cassandra read model"]
    K["Reconciliation and replay"] --> E
    K --> G
    K --> I
```

The core benefit: once the source transaction commits, the information needed to publish the event is durably persisted alongside it. Crashed publishers can resume. This **does not create end-to-end exactly-once** across database, broker, and targets; consumers must still handle idempotency, partial failures, retries, and convergence checks.

### 4.1. Java Example: Updating MongoDB With an Outbox

Assume a MongoDB deployment supporting multi-document transactions, a `long version` field on products, and collections `products` and `outbox` participating in the same transaction. Both mutations commit or abort together:

```java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.FindOneAndUpdateOptions;
import com.mongodb.client.model.ReturnDocument;
import org.bson.Document;

import java.util.Date;
import java.util.UUID;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public final class ProductService {
    private final MongoClient mongoClient;
    private final MongoCollection<Document> products;
    private final MongoCollection<Document> outbox;

    public ProductService(
        MongoClient mongoClient,
        MongoCollection<Document> products,
        MongoCollection<Document> outbox
    ) {
        this.mongoClient = mongoClient;
        this.products = products;
        this.outbox = outbox;
    }

    public void changePrice(String productId, long newPriceVnd) {
        if (newPriceVnd < 0) {
            throw new IllegalArgumentException("Price must be non-negative");
        }

        try (ClientSession session = mongoClient.startSession()) {
            session.withTransaction(() -> {
                Document updated = products.findOneAndUpdate(
                    session,
                    eq("_id", productId),
                    combine(
                        set("priceVnd", newPriceVnd),
                        inc("version", 1L)
                    ),
                    new FindOneAndUpdateOptions()
                        .returnDocument(ReturnDocument.AFTER)
                );
                if (updated == null) {
                    throw new IllegalArgumentException("Unknown product");
                }

                outbox.insertOne(session, new Document()
                    .append("_id", UUID.randomUUID().toString())
                    .append("aggregateId", productId)
                    .append("aggregateVersion", updated.getLong("version"))
                    .append("eventType", "PRODUCT_UPSERT")
                    .append("payload", new Document("priceVnd", newPriceVnd)
                        .append("sellable", updated.getBoolean("sellable")))
                    .append("createdAt", new Date())
                    .append("published", false)
                );
                return null;
            });
        }
    }
}
```

This illustrates source writes and outbox insertion, omitting authorization checks, business retries, request idempotency, broker publishing, and outbox cleanup. Configure transaction support, appropriate write concerns, identifier keys, and outbox indexes. In production, tie event IDs stably to the business operation before any retry that starts a new transaction; never publish messages or call external systems inside a transaction callback that the driver can re-run.

An **outbox publisher** reads unpublished events, sends them to the broker, and marks them published only after broker acknowledgment. If it crashes after broker ACK yet before marking published, the same event re-sends on restart—so indexers must tolerate redelivery.

### 4.2. Event Contracts That Detect and Prevent Stale Overwrites

Example event sent through a broker:

```json
{
  "eventId": "d8be0f2d-5fe5-4b4d-a660-9a2d10a592c7",
  "aggregateType": "Product",
  "aggregateId": "P42",
  "aggregateVersion": 23,
  "operation": "UPSERT",
  "payload": {
    "name": "Mechanical Keyboard",
    "priceVnd": 95000,
    "sellable": false
  },
  "sourceCommittedAt": "2026-11-29T10:00:00Z"
}
```

A strong contract separates:

- `eventId`: identifies **one event** for deduplication.
- `aggregateId`: routes the same entity to the same partition/worker stream when possible.
- `aggregateVersion`: monotonically increasing **per entity at the source**, used to handle delayed or out-of-order events; never rely solely on wall-clock timestamps from different machines for ordering.
- `operation`: `UPSERT` or `DELETE`; delete messages must still carry identity and version.
- `payload`: clearly defined as a **full projection snapshot** or **delta**. For deltas, consumers must detect version gaps and replay/fetch from the source.
- `sourceCommittedAt`: measures lag and aids investigation, never replacing version-based ordering.

**Indexer processing rules (pseudocode):**

```text
handle(event):
    current = projection.get(event.aggregateId)

    if event.eventId already processed:
        acknowledge(event)
        return

    if current exists and event.aggregateVersion <= current.version:
        acknowledge(event)    # duplicate or stale event
        return

    if event is delta and version gap detected:
        route to backfill/replay flow, do not apply blindly
        return

    projection.atomicCompareAndApply(
        key = event.aggregateId,
        onlyIfVersionLessThan = event.aggregateVersion,
        fullSnapshotOrDelete = event.payload,
        newVersion = event.aggregateVersion
    )
    acknowledge(event)
```

Version checks and updates must be **atomic at the target**; if two consumers read the same stale version and write concurrently, a plain Java `if` check fails to protect data. Use target-native conditional versioning or serialize per key while guarding against consumer rebalances.

For deletes, keep a **versioned tombstone** or equivalent guard so late `UPSERT` events cannot resurrect deleted records. When rebuilding from latest source state, full-snapshot events let indexers adopt newer versions even after skipped events—provided side effects are handled and business rules do not rely on missed intermediate deltas.

### 4.3. When to Replace Outbox With CDC

CDC tails committed database change logs and forwards them to brokers/indexers. In MongoDB, change streams support streaming updates under proper environment and oplog settings; manage resume tokens and log retention windows. Cassandra, Redis, and Neo4j vary in CDC/event capabilities; never assume a single uniform CDC API or infinite replay retention.

Pick outbox when you need explicit **business event semantics** (e.g., `PRODUCT_UNPUBLISHED`) committed atomically with source writes. Pick CDC to avoid coupling every write path to explicit event emission and when you accept interpreting raw log mutations. In either case, plan for retention expiration, schema changes, and extended consumer outages.

## 5. Reading Data Properly for Each Business Requirement

Not every screen demands the same freshness. Search tolerating measured lag can use projections; checkout, payments, authorization checks, and balance updates usually require verifying against the source of truth.

| Business Case | Recommended Read Path | Rationale |
| --- | --- | --- |
| Keyword product search, recommendations | Search index for IDs and lag-tolerant display | Optimized for search; never assume prices/stock are up-to-the-second |
| Final price check before checkout | Read and verify price/promotions at pricing source | Avoids locking in stale indexed prices |
| Reserve/deduct inventory, place order | Verify and mutate at inventory source with proper concurrency control | Stock invariants cannot rely on async projections |
| Access permission checks | Authoritative permission store or proven consistent mechanism | Stale ACLs can leak data after revocation |
| Order history lookup | Cassandra read model showing “as of…” indicator; source fallback if needed | Small lag acceptable if expectations are communicated |
| Purchase-graph recommendations | Neo4j projection | Derived relationships can update asynchronously |

For **read-your-writes**, write APIs can return the committed `aggregateVersion`. When reloading, the read API checks whether the projection has reached that version; if not, it either reads the source directly or waits briefly before returning a “syncing” state. For search targets, verify documents are **actually query-visible**, since an indexed version may not appear until the next refresh.

Example API interaction:

```text
PATCH /products/P42
=> 200 OK, { "version": 23, "priceVnd": 95000 }

GET /products/P42?minVersion=23
=> if projection ready: serve from projection
=> if not yet: read MongoDB, or return 202 / syncing state
   per agreed API contract
```

Never treat `202 Accepted` as “source updated” if the API itself is still processing asynchronously. Clearly specify what committed, what is syncing, and what the user is guaranteed to observe.

## 6. Redis Cache: Invalidation Still Has Race Conditions

The `cache-aside` pattern reads cache, queries the DB on miss, and deletes the cache key after DB writes. Yet a race remains:

```mermaid
sequenceDiagram
    participant R as Reader
    participant DB as MongoDB
    participant W as Writer
    participant C as Redis
    R->>C: GET product:P42 (miss)
    R->>DB: Read product v7
    W->>DB: Write product v8
    DB-->>W: Commit succeeded
    W->>C: DEL product:P42
    C-->>W: Deleted
    DB-->>R: Return earlier read v7
    R->>C: SET product:P42 = v7
    Note over C: Cache holds v7 after writer already invalidated
```

TTLs bound how long stale cache entries survive, yet give zero guarantee of immediate freshness post-write. Delayed double-deletes reduce race probability without replacing consistent design and measurement.

Depending on requirements, consider:

- Store `sourceVersion` alongside values and update cache only if newer via an atomic Redis compare-and-set.
- Include version or generation in keys (`product:P42:v23`) and swap pointers conditionally while cleaning old keys.
- Re-verify critical attributes at the source before finalizing transactions.
- Use finite TTLs and source fallbacks on Redis errors; rate-limit misses to avoid *cache stampedes* on concurrent expirations.
- Ensure invalidations are reliably delivered with retries, while recognizing plain invalidation alone still leaves small staleness windows.

Version numbers must originate at the source of truth; per-instance JVM counters do not produce globally valid versions across replicas.

## 7. Rebuilding Projections and Fixing Data Drift

**Reindexing/rebuilding** is an essential capability because pipelines fail, mappings evolve, or consumers miss events past retention. A safe rebuild workflow includes:

1. Capture a reconcilable source snapshot/checkpoint and plan how to capture mutations occurring **during** the scan.
2. Build the new projection in a fresh namespace/index/table; never delete the live projection upfront.
3. Scan the source in small batches with checkpoints and rate limits; stamp every record with its version so backfill never overwrites newer live events.
4. Apply post-checkpoint events in parallel or run a bounded catch-up pass, detecting gaps and deletes.
5. Reconcile record counts, business totals, and spot-checked records; validate mappings, queries, latency, and processing errors.
6. Switch read aliases/routes to the new projection only once completeness and freshness criteria pass; keep alias rollback ready and monitor post-cutover.

In OpenSearch/Elasticsearch, aliases enable atomic read cutovers; ensure refresh timing, checkpoints, and event ordering align with cutover. In Redis caches, switching namespaces/versions and controlled warming usually beats mutating keys in place. In Cassandra or Neo4j, plan new read tables/graph schemas and verify relationships and partitions explicitly.

**Periodic reconciliation** goes beyond comparing total document counts:

| Check | What It Catches |
| --- | --- |
| Source vs. projection ID counts grouped by status | Missing or stray records |
| `sourceVersion` vs. `indexedVersion` per ID | Present yet stale records |
| Hash/checksum over projection-contract fields | Wrong field content despite matching version |
| `DELETE` / tombstone and TTL checks | Deleted records lingering or resurrected |
| Business totals and counts by group | Aggregation drift, transform bugs, or missing partitions |
| Sample search queries and graph traversals | Broken mappings, analyzers, or edges despite raw data presence |

Canonicalize serialization before hashing (field order, numeric formats, timezones, null/missing); never compare raw JSON when two stores serialize differently. Projections deliberately omit or transform fields, so reconcile against the **derived projection contract** rather than demanding identical raw documents.

For sensitive data, indexes and replay logs create extra copies of PII. Enforce retention, access controls, erasure propagation, and log redaction; never dump full sensitive payloads into logs just to debug lag.

## 8. Observing Lag and Sync Failures

Where lag is acceptable, define **maximum lag per business requirement** (e.g., general search updates within seconds; permission revocations checked immediately at source). Never apply one number across all entities.

Recommended metrics:

| Metric | Meaning | Watch Out For |
| --- | --- | --- |
| `outbox_pending_count` and oldest pending age | Source committed, events not yet dispatched | Separate healthy bursts from stalled publishers |
| `consumer_lag` per partition/queue | Unprocessed events waiting | Global averages can hide one wedged partition |
| `projection_apply_errors_total` / retries / DLQ | Transformation or target write errors | Build DLQ repair/replay tools, not just alerts |
| `source_version - indexed_version` on sample entities | Version drift | Never subtract versions across unrelated entities |
| `oldest_unapplied_event_age` | How long a change stayed unreflected | Catches stalled pipelines even during low traffic |
| `reconciliation_mismatch_count` | Records failing contract parity | Distinguish transient propagation lag from stuck drift |
| `search_visibility_latency` (p95/p99) | Source commit to queryable visibility | Includes index refresh delay, not just write latency |

System clocks differ across hosts. Measure lag using reliable timestamps, synchronized clocks, and/or end-to-end observation markers—never substitute clock timestamps for version-based ordering. At low traffic, queue lag looks zero even if the pipeline died; use end-to-end heartbeat/canary probes that verify query visibility.

Example operational SLO: at least 99% of product edits become searchable within 10 seconds, and every failed event has a replay path. That is an example format; set real thresholds from product needs, load, and capacity.

## 9. Runbook When Search or Replicas Drift

Suppose users see `P42` on sale in search while MongoDB already shows `sellable=false`:

1. **Scope the incident:** identify affected IDs, `sourceVersion`, `indexedVersion`, `eventId`, timestamps, affected record count, and business impact.
2. **Contain risk:** for price, stock, permissions, or deletes, temporarily fall back to the source during transaction confirmation or filter sensitive results; pause projection-driven features if needed.
3. **Trace the pipeline:** compare the source record against outbox/change streams, broker offsets, consumer logs, DLQs, index writes, and search visibility time.
4. **Classify root cause:** unpublished event, duplicate/out-of-order message, mapping error, halted consumer, lost delete, or backfill overwriting newer state.
5. **Controlled repair:** fix consumer/mapping bugs, replay missing events, or rebuild from source using version guards so stale events cannot overwrite newer state. Never blindly “retry all” when side effects exist.
6. **Confirm convergence:** verify affected IDs, reconcile counts and invariants, check live search visibility, and monitor as traffic stabilizes.
7. **Prevent recurrence:** add network-fault/idempotency tests, lag/mismatch alerts, retention checks, runbooks, and rebuild drills.

At every step, keep data owners and sources of truth clear. Manually patching an index while a broken pipeline keeps running will simply get overwritten; fix the root cause or pair repairs with checkpointed replays.

## 10. Bad Practices vs. Better Alternatives

| Bad Practice | Impact | Better Approach |
| --- | --- | --- |
| Write MongoDB then search in the same request assuming a transaction | One succeeds while the other fails | Outbox/CDC + idempotent consumers + lag monitoring |
| Only retry HTTP on indexer failures | Duplicate/out-of-order events overwrite newer state | Stable event IDs, source-incremented versions, atomic conditional updates |
| Use multi-host timestamps to pick latest state | Clock skew reverses updates | Per-aggregate version/sequence or proven ordering |
| Assume ID presence in index means full sync | Document content may hold stale version | Compare versions, logical checksums, and search visibility |
| Drop and recreate live index in place | Downtime and missed updates during scan | Parallel rebuild, catch-up, reconcile, then alias cutover |
| Delete cache right after write and claim strict consistency | Concurrent readers refill stale cache after `DEL` | Version-aware writes, TTLs, source fallback for critical reads |
| Authorize or check out strictly off search index | Stale prices or revoked permissions | Re-verify at authoritative source before committing |
| Skip deletes assuming “TTL will expire it” | Deleted records linger or resurrect | Versioned delete events and tombstones; test deletes/replays |
| Monitor only queue depth | Misses mis-mapped data or stuck index refreshes | Measure visibility latency, mismatches, and end-to-end canaries |

## 11. Hands-On Exercise for Java NoSQL Applications

**Context:** An e-commerce system uses MongoDB for products, OpenSearch for search, Redis for detail cache, and Neo4j for recommendation graphs. A Java service processes updates:

- `v51`: product `P42` priced at 120,000 VND, `sellable=true`.
- `v52`: product hidden, `sellable=false`.
- `v53`: price updated to 95,000 VND; still `sellable=false`.
- Broker delivers events in order `v53, v51, v52, v53`.
- Meanwhile, Redis still holds `v51`, and Neo4j has not yet removed recommendation edges to `P42`.

Answer:

1. What happens if the search consumer blindly overwrites on each received event? Is “last delivered wins” reliable?
2. Assuming full-snapshot events, write the `aggregateVersion` rule ensuring the index retains `v53`; explain why check-and-write must be atomic.
3. If events carry only changed fields, can `v53` arriving first build a valid projection? How should gaps or source snapshot fetches work?
4. A user clicks “Buy Now” while Redis holds `v51`. Which attributes must the ordering service verify, and where?
5. If a true delete event arrives before an older upsert event, what must be stored so the product stays deleted?
6. Propose at least three metrics and a drill scenario proving the pipeline recovers after a 30-minute indexer outage.

**Solution hints:** with full snapshots, the consumer applies `v53` and ignores `v51`, `v52`, and duplicate `v53`; Redis and Neo4j must refresh or be filtered against the source for critical decisions. With delta events, `v53` alone cannot reconstruct missing fields from `v52`; route to replay or rebuild from a source snapshot. All checkout confirmations must verify sellability and price at the authoritative source.

## 12. Key Takeaways

A search index, cache, or read model is a **point-in-time projection of data** carrying an explicit usage contract and lag profile. Consistency never appears automatically merely because multiple stores share an ID. Java applications must define the authoritative source per decision, record changes replayably, guard version ordering, handle idempotency and deletes, measure true query visibility lag, and maintain reconciliation/rebuild workflows when copies drift.

For decisions intolerant of stale data—such as payments, inventory, and authorization—verify at the source or use proven consistency within exact bounds; never turn an “eventual” guarantee into a “permanently synchronized” assumption.
