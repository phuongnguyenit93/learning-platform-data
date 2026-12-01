# Maintaining Consistency Across Multiple Representations of the Same Data in NoSQL

## 1. Why does query-driven design often create multiple copies of data?

In NoSQL, data is commonly **organized around how the application reads and writes it**, rather than assuming a single normalized structure serves every query. To make a screen respond fast, a system may:

- Store the primary product in a document collection.
- Put selected product fields into a cache for fast reads.
- Build a search document with normalized fields or vector embeddings.
- Embed product name and price inside order line items to record transaction history.
- Maintain counters or summary tables by category, day, or seller.

These storage patterns place the same piece of information in multiple locations. The upside is **faster reads for targeted query patterns**; the risk is **representations drifting out of sync**.

Suppose product `P101` has the following name and price:

```json
{
  "productId": "P101",
  "name": "Hardcover Notebook",
  "priceVnd": 120000,
  "category": "stationery",
  "active": true,
  "version": 7
}
```

The application uses these representations:

```text
                         +------------------------+
                         | MongoDB: products      |
                         | P101, version=7        |
                         | priceVnd=120000        |
                         +------------------------+
                            |       |        |
                   sync     |       |        | snapshot at purchase
                            v       v        v
                +---------------+ +---------------+ +---------------------+
                | Redis cache   | | Search index  | | Order snapshot      |
                | product:P101  | | catalog:P101  | | order.items[].price |
                +---------------+ +---------------+ +---------------------+
                      |                 |
                      v                 v
                Product details    Search results
```

When the product price changes from **120,000** to **145,000 VND**, the question is not only "how do we write to MongoDB?" but also:

1. How must the cache and search index change?
2. What if the update succeeds in MongoDB yet fails in the search index?
3. If two updates arrive at the search system **out of order**, could data revert to the old price?
4. For how long might users see the stale price?
5. Should the price inside **already-paid orders** change to the new price?

This is the problem of **maintaining consistency across denormalized representations**.

## 2. Distinguishing replicas, derived projections, and historical snapshots

Not every pair of identical values in two places must stay synchronized forever. First clarify **the meaning of each representation**.

| Representation | Purpose | Must reflect current data? |
|---|---|---|
| `products` in MongoDB | Source managing product name, price, and status | Yes; authoritative source for these fields |
| `product:P101` in Redis | Cache serving detail pages | Yes; may lag within allowed bounds |
| `catalog:P101` in search index | Fast catalog search and filtering | Yes; typically updated asynchronously |
| Product counts by category | Read model/aggregate for dashboards | Yes; may lag per SLA |
| `orders.items[].unitPriceAtPurchase` | Unit price at order placement time | **No**; must preserve transaction history |

**Key insight:** `unitPriceAtPurchase` and `products.priceVnd` may be equal when an order is placed, yet carry **different semantics** afterward. Updating old orders whenever product prices change corrupts history.

We can divide data into three categories:

- **Source of truth:** where the application decides the current value of a business attribute.
- **Projection / materialized view:** data transformed from the source to answer a specific query group, rebuildable from the source or a reliable event log.
- **Immutable snapshot:** captures point-in-time facts such as purchase price, shipping address, or contract terms. Does not sync with current values unless governed by a controlled historical-amendment workflow.

Design bugs often begin when teams lump all of these together as "replicas" and apply one uniform update policy.

## 3. Assigning data ownership per field

A system with multiple collections/services does not require a single database to own every field. What must be clear is that **each business value has an authoritative source**.

Example:

| Field or value | Owner | Derived representations |
|---|---|---|
| Product title/description/list price | Catalog service, `products` collection | Detail cache, search index |
| Sellable inventory | Inventory service or designated inventory store | "In stock" badge on page, search cache/filter |
| Finalized order price | Order service, `orders` document | Invoices, order history |
| Daily total revenue | Computed from eligible transactions | Dashboards/analytics |
| Document read permissions | Identity/authorization service or ACL authority | Search index and permission-metadata caches |

Never let the catalog service, a search worker, and a cache job all independently "adjust" the current price. If three write paths can decide three different values, the system has no way to tell whom to trust on conflict.

A practical principle:

> **One business field has one authoritative source; multiple read representations merely reflect that source's decision.**

This principle does not preclude multi-writer models or CRDTs; however, if a domain needs multiple writers, it must define **conflict resolution rules** rather than assuming sync happens automatically.

## 4. "Consistency" must be defined by real requirements

Several requirement tiers:

### 4.1. Strong consistency at business decision points

When processing checkout, the system must not let two orders sell the same last unit of stock if the business rule is "no overselling." When transferring money, it must not approve two debits exceeding the balance limit.

Such invariants must be guarded by atomic operations, conditional writes, transactions, or appropriate coordination protocols **at the authoritative source**. How fast or slow a search index updates can never replace an inventory check at order confirmation.

### 4.2. Eventual consistency for read models

After a price change at the source, the search projection may hold the old price for a few seconds and then converge to the new price once sync events succeed.

This is **eventual consistency**, yet "eventual" does not mean guaranteed self-healing after every failure. Durable queues, retries, stuck-event detection, and reconciliation are required to achieve convergence in practice.

### 4.3. Read-your-writes in user experience

An admin edits a product name, immediately reloads the detail page, and expects to see the new name. If the page reads from a lagging Redis/search index, the admin may think saving failed.

You can satisfy this by returning **the updated value from the source** after writing, or reading from the authoritative source for newly edited admin views. Another option is a **version barrier**: serve from the projection only once `projection.version >= writtenVersion`, otherwise fall back.

### 4.4. Freshness bounds by time and business impact

No single lag threshold fits every field:

- Product display name: a few seconds of lag may be acceptable depending on product.
- View-count statistics: a few minutes of lag may be fine.
- Access-revocation state: usually must be enforced immediately on the authoritative read path.
- Checkout price and final stock: must be verified at order confirmation time.

Therefore document **the maximum acceptable lag per read model**, when to fall back, and who is accountable when thresholds are breached. Never dismiss any lag as "fine because NoSQL is eventual consistency."

## 5. Why writing directly to two places easily breaks consistency?

A deceptively simple implementation:

```text
Update product API:
  1. UPDATE MongoDB products
  2. SET Redis product cache
  3. UPDATE search index
  4. Return HTTP 200
```

This is **application-level dual-write / multi-write**. Each step is independent and does not share a single transaction across MongoDB, Redis, and the search engine.

### Failure scenario 1: source write succeeds, derived write fails

```text
T0: products[P101].price = 120000, version = 7
T1: MongoDB updates price = 145000, version = 8   OK
T2: Network call to search index errors            FAILED
T3: HTTP handler times out

Result:
  MongoDB:      145000 / v8
  Search index: 120000 / v7
```

The client may retry, yet retrying the API can cause unintended operations without idempotency. If the handler returns success right after MongoDB, the search index can lag silently with no tracking.

### Failure scenario 2: events arrive out of order

```text
Source: v7 -> v8 (145000) -> v9 (138000)

Worker A sends v8, network stalls
Worker B sends v9, succeeds
Worker A retries v8, succeeds late

With unconditional overwrites:
Search index ends up at v8, contradicting source v9
```

Retries alone are **not enough**. The system must enforce **ordering and versioning** so an older version never overwrites a newer one.

### Failure scenario 3: partial field updates

The search index has the title `"Hardcover Notebook A5"` while the new price is overwritten by a stale event. If multiple pipelines mutate individual fields without version/ownership rules, a record can become a **hybrid of multiple points in time**.

### Failure scenario 4: source deleted yet cache/index remains

A product is hidden or a document's permissions are revoked, yet search results keep returning stale data. For sensitive data, this stops being a minor UI lag and becomes an **access-control vulnerability**.

Because of these failure modes, for critical data never treat a sequence of `save()` calls across multiple systems as a transaction.

## 6. Common synchronization strategies

| Strategy | How it works | Pros | Limits |
|---|---|---|---|
| Synchronous update in same transaction | Write source and derived view in one transaction scope | Can guarantee joint commit/rollback | Applies only within scopes the datastore genuinely supports |
| Transactional outbox | Atomically write source + outbox message; worker publishes to readers | Never loses "intent to sync" on process crash | Needs relay, idempotency, retries, and ordering management |
| Change Data Capture (CDC) | Stream committed changes from source database | Minimal app changes; database acts as event source | Must manage resume/offsets, snapshots, schemas, and capture behavior |
| Write-through cache | Write source and cache in one request flow | Cache updates quickly | No cross-system transaction; races/failures still occur |
| Cache-aside + invalidation | Write source, delete cache; reload on miss | Simple, often practical | Races and stale windows unless controlled |
| TTL / cache expiration | Cache expires naturally and reloads | Caps typical lifetime of stale values | Insufficient for strong consistency or immediate revocation |
| Periodic reconciliation | Compare derived view against source and repair | Catches drift missed by prior failures | Fixes only after delay; requires clear comparison rules |
| Recompute / backfill | Rebuild projection from source or event history | Recovery, migrations, schema changes | Resource-intensive; must handle concurrent live updates |

In practice, reliable systems usually **combine several approaches**: an authoritative source, transactional outbox or CDC to publish changes, idempotent consumers, cache invalidation, and background reconciliation.

## 7. Transactional outbox: writing source and "intent to update" together

The core solution: **do not force an API request to update MongoDB and the search index simultaneously**. Instead, commit **source data** and **a pending event record (outbox)** within a transaction on the source itself.

```text
                    Same transaction at source database
                         +-----------------------+
API update P101 -------> | 1. UPDATE products    |
                         | 2. INSERT outbox      |
                         +-----------------------+
                                    |
                                    | commit succeeds
                                    v
                            Outbox relay / CDC
                                    |
                              Event broker
                               /         \
                              v           v
                       Cache projector   Search projector
                              |           |
                              v           v
                            Redis     Search index
```

If the transaction **commits**, both the product update and the event record exist. If it **rolls back**, no source change is finalized and no outbox message exists for that change.

**Crucial condition:** this atomicity holds when **source and outbox are written inside a transaction supported by the datastore**. In MongoDB, multi-document/collection transactions require an appropriate topology such as a replica set or sharded cluster. A standalone MongoDB instance not configured for multi-document transactions cannot replicate this pattern intact.

If the application embeds pending events inside the same source document to leverage single-document atomicity, control document size and event cleanup; **never let an outbox array grow without bound**.

### Example source and event structure

```javascript
// products (source document)
{
  _id: "P101",
  name: "Hardcover Notebook A5",
  priceVnd: 145000,
  category: "stationery",
  active: true,
  version: 8,
  updatedAt: ISODate("2026-11-14T08:00:00Z")
}

// outbox (pending event record)
{
  _id: "product:P101:v8",
  aggregateType: "Product",
  aggregateId: "P101",
  aggregateVersion: 8,
  eventType: "ProductChanged",
  eventSchemaVersion: 1,
  occurredAt: ISODate("2026-11-14T08:00:00Z"),
  state: {
    productId: "P101",
    name: "Hardcover Notebook A5",
    priceVnd: 145000,
    category: "stationery",
    active: true
  }
}
```

**Why do events carry versions and sufficient state?**

- `aggregateId` identifies the entity the event belongs to.
- `aggregateVersion` distinguishes newer vs. older events for the same product.
- `eventSchemaVersion` lets consumers handle event-structure evolution.
- `state` contains the fields projectors need to build read views; carrying appropriate "full state" lets consumers **upsert** without guessing outcomes from a patch chain missing an event. You do not have to include sensitive source-only fields in events.
- Event `_id` anchors deduplication; business-level request deduplication is still needed.

This example assumes **a sequential version stream per product**. Under concurrent writers, design version allocation and transactions so two commits can never claim the same version of the same product.

## 8. MongoDB example: conditional update and outbox emission

First, insert a source document in `products`:

```javascript
db.products.insertOne({
  _id: "P101",
  name: "Hardcover Notebook",
  priceVnd: 120000,
  category: "stationery",
  active: true,
  version: 7,
  updatedAt: ISODate("2026-11-13T08:00:00Z")
});
```

We want to update price and name when the current version equals 7. An atomic **single-document** operation can use a version predicate:

```javascript
const result = db.products.updateOne(
  { _id: "P101", version: 7 },
  {
    $set: {
      name: "Hardcover Notebook A5",
      priceVnd: 145000,
      updatedAt: new Date()
    },
    $inc: { version: 1 }
  }
);

printjson(result);
```

If `matchedCount = 1`, the version condition matched at update time; a concurrent operation that bumped the version yields `matchedCount = 0`. The business layer decides whether to re-read, report conflict, or retry per requirements—never overwrite blindly.

The snippet above **only updates the source**; it does not yet implement an outbox. For safe outbox creation, both operations must live inside the same transaction:

```text
PSEUDOCODE (MongoDB transaction on appropriate replica set/sharded cluster)

BEGIN TRANSACTION

  update products where (_id = "P101" AND version = 7)
    set name = "Hardcover Notebook A5",
        priceVnd = 145000,
        updatedAt = timestamp
    increment version by 1

  IF updated_document_count != 1:
    ROLLBACK and report CONFLICT

  insert into outbox:
    eventId = "product:P101:v8"
    aggregateId = "P101"
    aggregateVersion = 8
    eventType = "ProductChanged"
    state = post-update fields used by projections

COMMIT with suitable durability/write concern
```

**These two examples show two distinct designs:** when implementing an outbox, do not run `updateOne` outside the transaction and then run a pseudo-transaction to update **a second time**. Put the conditional update itself inside the transaction together with the event insert.

Production applications also need:

- Transactions/sessions managed by the MongoDB driver.
- Handling uncertain commit errors and transient error retries per driver guidance.
- Request idempotency keys if clients may replay the same operation.
- Reporting API success only after confirming source commit occurred.
- Relay/outbox cleanup mechanisms that never drop unpublished events.

A MongoDB transaction does not turn Redis or search-index writes into part of the same ACID transaction. Those systems still update **asynchronously** from committed events.

## 9. CDC: capturing changes from the source instead of emitting events directly

**Change Data Capture (CDC)** observes committed changes in the source database. It can replace or complement an outbox relay.

For example, **MongoDB change streams** let applications observe inserts/updates/deletes on a collection or database in supported topologies. The change stream uses MongoDB's native replication mechanics to stream events; consumers must persist **resume tokens** durably to resume after failures.

Diagram:

```text
MongoDB products
       |
       | change stream (insert/update/delete)
       v
CDC consumer + saved resume token
       |
       +--> update search projection
       +--> invalidate Redis cache
       +--> metrics / reconciliation state
```

**Note event-data limitations:**

- Change events may contain deltas rather than always holding the full document at commit instant.
- Depending on configuration, `fullDocument` modes like `updateLookup` may return the current document at lookup time, **not necessarily the exact point-in-time snapshot of that event** if multiple updates occur closely.
- Never assume resume tokens work indefinitely: resumability depends on change history availability (oplog retention) and deployment conditions.
- Across schema changes, collection swaps, or backfills, consumers need matching sync rules.

Thus, **an outbox explicitly recording business state/versions** and **CDC from storage operations** have different strengths. Choose based on source capabilities and requirements for ordering, metadata, and replay.

## 10. Consumers must be idempotent: reprocessing must not corrupt data

Event delivery systems usually choose **at-least-once** delivery: events may arrive **more than once** due to retries, consumer restarts, or acknowledgment failures.

Suppose a consumer receives:

```text
ProductChanged(P101, version=8, price=145000)
ProductChanged(P101, version=8, price=145000)  // duplicate
```

If the consumer executes "set full product state at version 8", repeating it does not alter the value. Yet if the event says "increment total revenue by 145000", processing twice adds it twice.

**Idempotency** means reprocessing the same logical message causes no extra erroneous state changes. Common techniques:

1. Use `eventId` to record processed events.
2. Store `lastAppliedVersion` per entity in the read model.
3. Use absolute state upserts instead of unguarded increments where business semantics permit.
4. For counters/derived events, deduplicate by event ID within an appropriate atomic scope.

### Version-guarded apply rule

For `P101`'s search document, this can be expressed as:

```text
apply(event):
    current = searchProjection.get(event.aggregateId)

    if current exists and current.version >= event.aggregateVersion:
        return ALREADY_APPLIED_OR_STALE

    searchProjection.conditionalUpsert(
        id      = event.aggregateId,
        version = event.aggregateVersion,
        fields  = transform(event.state),
        only_if_stored_version_is_lower = true
    )
```

This is **pseudocode for desired behavior**, not a universal API across all search engines.

**Critical point:** reading the version and then writing in two independent requests **is not safe** if two workers can write concurrently. Ensure "apply only if newer version" is enforced atomically by the target datastore, or ensure at most one worker writes a given entity at a time with proper ordering/recovery rules.

If the search engine supports external versioning or compare-and-set semantics, leverage it; otherwise choose another strategy to prevent write races. Even if events are ordered inside a queue, retries and parallel processing branches can still cause out-of-order writes if designed carelessly.

## 11. Per-entity event ordering matters more than global ordering

A system with millions of products rarely needs strict global ordering across every event. What usually must hold is:

\[
\text{P101: }v_7 \rightarrow v_8 \rightarrow v_9
\]

While events for `P202` can run in parallel without waiting for `P101`.

A partitioned broker can route events by `productId` so events for the same product land in the same partition. However, broker ordering **does not replace** versions and idempotency, because reprocessing, worker handoffs, async downstream writes, and backfills still occur.

### When a version is missing

Suppose the search index is at `v7` and receives `v9` before `v8`. If `v9` carries **full state**, applying `v9` directly can be valid for a "current state" read model; when `v8` arrives later, it is ignored as older.

If events carry only **deltas** such as "increment stock by 2" or "modify a field depending on the prior state", skipping `v8` corrupts results. You must detect version gaps, wait for/replay the missing event, or pull the latest snapshot from the source.

**Full-state events and delta events have different application semantics.** Never apply one naive replay logic to both.

### Behavior on write failure

If a consumer fails to apply `v8` because the search engine temporarily errors, never silently mark `v8` complete and drop it. Use bounded retries with backoff, persist failure state, and alert when thresholds exceed limits. Unrecoverable events can move to a **dead-letter queue (DLQ)** for controlled inspection and remediation.

## 12. Caching: invalidation, updates, and race conditions

**Cache-aside** is a common pattern:

```text
GET product:P101
    |
    +-- cache hit --> return cache
    |
    +-- cache miss --> read MongoDB --> write Redis --> return result
```

When updating a product, one option is **cache invalidation**:

```text
UPDATE MongoDB products[P101]
COMMIT
     |
     +--> event ProductChanged(P101, v8)
                   |
                   v
            DEL product:P101
```

The next read sees a cache miss and reloads fresh state from the source. However, invalidation alone does not guarantee stale data is never served.

### Race between cache miss and invalidation

```text
T0 Reader A cache miss
T1 Reader A begins reading source version 7
T2 Writer commits source version 8
T3 Invalidation deletes cache P101
T4 Reader A writes stale version 7 back into cache
```

Result: the cache can be **repopulated with stale data right after invalidation**.

Mitigations depending on requirements:

- Appropriate TTL: bounds typical duration of stale values.
- Versioned cached values or versioned keys: write to cache only if version is not older than existing; comparison must be atomic under contention.
- Request coalescing / coordinating reads and cache fills to minimize races.
- After writes, prefer reading directly from the source for requests needing read-your-writes.
- For sensitive data or strict consistency needs, **never rely on cache as the final decision point**.

### Versioned cache keys

You can store:

```text
product:P101:v8 -> {name, priceVnd, ...}
product:P101:currentVersion -> 8
```

Reading `currentVersion` and then fetching the versioned key avoids overwriting the same key with stale data, yet only works properly when **currentVersion** is updated in order and read/write points are coordinated. It also adds TTL management and cleanup cost for old version keys. This is a technique, not an automatic consistency mechanism.

## 13. Read-your-writes: avoiding "saved yet still stale" UI

Suppose an admin updates product `P101` from version 7 to version 8, yet the admin page reads from a search index still at version 7.

Options:

**Option A — return the updated document from the source.** The API returns the new payload and version 8 after commit. The UI uses that response for the recently edited area. Public pages can continue reading projections per SLA.

**Option B — read source based on role/context.** Admin detail pages query MongoDB directly for fields needing immediate consistency instead of relying on the search index.

**Option C — wait for the projection to catch up.** The API or UI passes `expectedVersion = 8` and considers the read model fresh only when `projection.version >= 8`. If not reached before timeout, fall back to source or show a syncing indicator.

An API might return:

```json
{
  "productId": "P101",
  "name": "Hardcover Notebook A5",
  "priceVnd": 145000,
  "version": 8,
  "syncStatus": "PENDING_PROJECTION"
}
```

`syncStatus` is an application-designed API contract example, not an auto-generated MongoDB field. If the UI displays "saved", clarify whether that means **source committed** or **synced to all read views**.

## 14. Handling derived data during schema changes

A projection designed for a specific query should be evolvable when UI/search needs change. Suppose the old search index used:

```json
{
  "productId": "P101",
  "title": "Hardcover Notebook",
  "priceVnd": 120000
}
```

The new version needs `normalizedTitle` and `categoryPath`:

```json
{
  "productId": "P101",
  "title": "Hardcover Notebook A5",
  "normalizedTitle": "hardcover notebook a5",
  "categoryPath": ["office", "stationery"],
  "priceVnd": 145000,
  "sourceVersion": 8
}
```

Never update the mapper and assume old entries convert themselves. A **rebuild/backfill** workflow typically includes:

1. Define the new schema/index version and transformation from source.
2. Create the new read model/index in parallel without overwriting the live one.
3. Scan the source with an appropriate snapshot/checkpoint and populate the new index.
4. Capture concurrent live changes occurring during backfill so none are lost.
5. Catch up to the checkpoint/version before switching read traffic.
6. Compare counts, sample documents, freshness, and permissions; cut over reads per deployment policy.
7. Clean up the old index only after a safe rollback window.

The tricky part is **live writes running while old data is scanned**. If a backfill write at version 7 lands after live event version 8, the projection regresses. Compare-and-set by `sourceVersion` must apply during rebuilds too.

## 15. Deletions, permission revocations, and "tombstones"

**Delete** events demand more care than renaming a title. If a product is discontinued or a document is removed, caches/search indexes can keep serving stale entries without propagation.

An event:

```json
{
  "eventId": "product:P101:v10",
  "aggregateId": "P101",
  "aggregateVersion": 10,
  "eventType": "ProductDeleted",
  "deletedAt": "2026-11-14T10:00:00Z"
}
```

A **tombstone** is a versioned marker indicating an entity was deleted/hidden. It prevents the scenario:

```text
v10: delete -> search removes record
v9: late update arrives -> search recreates deleted record
```

If the target store physically wipes both the record and its version, the consumer needs another way to remember **tombstone versions** or guarantee stale events cannot resurrect deleted entities. Rules must consider event retention, replays, and whether IDs can ever be reused.

For sensitive data, **deletions or permission revocations** must satisfy security and legal requirements across caches, search indexes, derived views, and backups per policy. Standard eventual consistency may fail immediate revocation rules. Block access on the authoritative path while derived stores finish cleaning up.

## 16. Reconciliation: detecting and repairing drifted representations

No asynchronous pipeline should rely purely on hope that every event succeeded. Build **reconciliation**:

```text
Periodically:
  sample or scan source products
      |
      +--> compare version/hash/key fields with search index
      +--> compare cache metadata if appropriate
      |
      +--> mismatches --> repair/rebuild
      +--> missing records --> re-index
      +--> extra/deleted records --> remove or tombstone
```

### How to detect drift

- **Version comparison:** `source.version` vs. `projection.sourceVersion`. If the projection is lower, it may be lagging.
- **Checksum/hash comparison** over projected fields: catches mapper bugs even when versions match.
- **Count and ID-set comparison:** finds missing or orphaned entries.
- **Event-lag checks:** spots stuck consumers even when no explicit error alerts fire.
- **Synthetic business-scenario queries:** verify product status, pricing, permissions, and key search results.

### Point-in-time comparison

While the source keeps changing, scanning "source at 10:00" and "index at 10:05" can show differences even in a healthy pipeline. Reconciliation must define **version/checkpoint cutoffs**, allowed lag windows, and safeguards against false positives from in-flight updates.

### Repair policy

If a projection is **built entirely from the source**, the safe repair is **recomputing the read view from authoritative source values** and writing at the latest version. Never back-propagate search-index values into the source. For aggregates or multi-source events, define recomputation rules matching business state and timing.

## 17. Monitoring and lag bounds

Measure metrics tied to user impact and real pipeline health:

| Metric | Meaning | Warning sign |
|---|---|---|
| `outbox_pending_count` | Committed events not yet published/completed | Growing continuously |
| `oldest_pending_age` | Age of the oldest stuck event | Exceeds allowed threshold |
| `consumer_lag_seconds` | Sync delay from source to read model | Spiking or failing to drain |
| `projection_version_gap` | Version gap per entity between source and projection | Persistent gap |
| `retry_count` and `dlq_count` | Errors and events needing manual handling | Sustained climb |
| `reconciliation_mismatch_rate` | Fraction of read views mismatching source per spec | Rising even without consumer errors |
| `cache_stale_read_rate` | Fraction of sampled reads seeing stale versions | Exceeds UX threshold |
| `rebuild_progress` | Percentage of new index backfilled and caught up | Stalled or falling behind |

An example service objective:

> 99% of product name/price changes appear in search within 10 seconds; exceeding 60 seconds triggers alerts and recovery procedures.

This is only an **illustrative SLO**. Real thresholds depend on business rules, update rates, load, cost, security, and system capacity. For checkout price validation, never substitute search-projection SLOs for checking live pricing at the source.

## 18. Querying across multiple representations: know the source of each result

A single request may combine data from multiple places:

```text
Search index -> IDs, summary title, category, score
Redis        -> detail page cache
MongoDB      -> current price/stock/terms at source
Order store  -> locked price of past orders
```

When rendering search results, slight lag on some fields may be fine. Yet when a user adds to cart or checks out, the system must verify **price and inventory at the authoritative source**.

### Avoid mixing versions in the same UI view

If the title comes from search index v8 while the price comes from cache v7, the user sees a hybrid state that was never committed together. You can:

- Return all display fields from one projection updated atomically by version.
- Include `sourceVersion` in results to detect or guard version mismatches.
- Read directly from the source for UI sections requiring synchronized accuracy.
- Avoid joining co-dependent fields from two sources lacking a shared consistency point.

**Do not confuse UI consistency with transactional consistency.** Even when a user views a version-consistent snapshot, checkout still needs re-validation at commit time to prevent races with other buyers.

## 19. Choices that cannot replace each other

### 19.1. Does CQRS solve consistency automatically?

**CQRS (Command Query Responsibility Segregation)** separates write handling (commands) from read paths (queries). It lets you tailor read models to queries, yet **does not synchronize data automatically**. You still need event propagation, versioning, error recovery, and appropriate consistency guarantees.

### 19.2. Is event sourcing mandatory?

**Event sourcing** stores a log of domain events as the source to reconstruct state. It is a distinct architectural choice, not a prerequisite for maintaining search projections. A system can still keep current MongoDB documents as the source and use outbox/CDC to update derived views.

If using event sourcing, define event versioning, replay, snapshots, compatibility, and invariants. An event log helps rebuild read models, yet replaying old events into external systems with side effects must be carefully guarded.

### 19.3. Do CRDTs apply to every field?

**CRDTs** enable certain data types to converge under distributed updates via deterministic merge rules. An additive counter may fit better than arbitrary state overwrites; yet product titles, checkout prices, or access permissions require unidirectional business decisions. You cannot take counter merge rules and apply them to all data.

### 19.4. Is last-write-wins always safe?

Picking the record with the "latest" timestamp when syncing two writers suffers clock skew, late-arriving events, and lost updates. **Last-write-wins** is a conflict-resolution policy with trade-offs, not a guarantee of business correctness. With a sequential write source, source-assigned versions are usually clearer than timestamps generated independently across machines.

## 20. Solution selection matrix by requirement

| Requirement | Consistency level to prioritize | Typically reasonable approach |
|---|---|---|
| Display product name/description | Can be eventual | Cache and search projection from source, events + reconciliation |
| Multi-field search and sorting | Can be eventual per SLO | Query-optimized materialized view/index, versioned updates |
| Admin page just edited a product | Read-your-writes | Return source after write, or version barrier/fallback |
| Daily revenue statistics | Periodic lag acceptable | Aggregate from valid transactions, dedup and reconciliation |
| Locked price inside an order | Preserve historical snapshot | Immutable transaction snapshot, never updated by current prices |
| Selling the last unit in stock | Strong invariant at commit | Atomic stock check/decrement at source, never rely on cache |
| Document read permissions | Must protect accurately at read time | Authoritative authorization; safe ACL sync and revocation |
| Widely cached public data | Bounded staleness | TTL, invalidation, cache-stampede protection |
| Major read-model schema change | Zero lost updates during cutover | Backfill + live change capture + versioning + cutover |

## 21. Workflow for designing a new projection

When a team wants to add a read model to accelerate queries, follow these steps:

**Step 1 — Document the access pattern.** Which keys are queried, what filters/sorts apply, what are target load and latency?

**Step 2 — Specify source of truth and derived fields.** Which service owns each field, and which fields are immutable snapshots?

**Step 3 — Define the consistency contract.** How much lag is allowed? Which queries require the source? Is read-your-writes needed? Must security fields sync immediately?

**Step 4 — Design events.** Each event carries ID, aggregate ID, version, schema version, operation type, and minimal required payload; specify full-state vs. delta.

**Step 5 — Choose reliable delivery.** Transactional outbox, CDC, or topology-appropriate mechanism; never use unguarded dual writes for critical data.

**Step 6 — Design the projector.** Idempotency, version guards, per-entity ordering, retry/backoff, DLQ, deletes/tombstones, and schema-error handling.

**Step 7 — Design reads.** Where does the UI read for sufficient freshness? How does fallback work when the projection lags? Is the source re-checked before committing transactions?

**Step 8 — Plan backfill and cutover.** Build the index, catch up on live updates, reconcile, and only then shift read traffic.

**Step 9 — Monitor and repair.** Set lag SLOs, version gaps, DLQs, reconciliation, alerts, and recovery runbooks.

**Step 10 — Test failure scenarios.** Disconnect the index after commit, send duplicate events, reverse event order, crash consumers, roll back transactions, deliver deletes before stale updates, and verify actual behavior.

## 22. Scenario exercises

### Exercise 1 — Distinguish synced data from historical snapshots

Product `P101` renames from "Old Notebook" to "New Notebook". The data appears in the catalog, Redis cache, search results, and three already-paid orders.

Classify where the current name must be reflected and where the purchase-time name must be preserved. Explain why a single unconditional update event cannot overwrite every place storing the name.

### Exercise 2 — Spot dual-write bugs

An API sequentially writes to MongoDB and then writes to the search index. MongoDB succeeds, yet the HTTP request to the search index times out. The client retries.

List the risks, propose transactional outbox/CDC, and explain why **simple retries** guarantee neither uniqueness nor ordering of results.

### Exercise 3 — Out-of-order events

The search index is at `v7`. Consumer B already applied `v9`, then consumer A receives `v8` again. Write the apply decision rule for **full-state events**. Then explain why the same rule fails for **delta events** if an intermediate version is skipped.

Suggested behavior to guard:

```text
if incoming.version <= stored.version:
    ignore
else:
    apply according to event semantics
```

Comparison and write must be atomic or carefully coordinated.

### Exercise 4 — Cache invalidation race

A reader reads `v7`, a writer commits `v8` and deletes the cache, and then the reader writes `v7` back into Redis. Propose two mitigations and explain why TTL only bounds staleness rather than eliminating the race.

### Exercise 5 — Migrating a search index to a new schema

The search team adds `categoryPath`. They scan all of MongoDB to build the new index over 90 minutes while products keep changing.

Design the steps for backfill, capturing post-start updates, applying versions, reconciliation, alias/read cutover, and rollback. State the risk if a `v7` backfill record overwrites a `v8` live event.

### Exercise 6 — Freshness and authorization checks

An internal document in tenant `T01` is revoked from the `support` group. The search index updates ACLs with a 30-second lag. Explain why "30-second eventual consistency" may be unacceptable and what authorization layer is needed when returning document content.

## 23. Conclusion

**Query-driven design** in NoSQL frequently leads to **denormalization, caching, and materialized views** so each read path performs efficiently. In return, the same information can exist in multiple places updated at different times.

To maintain consistency intentionally:

1. Distinguish **authoritative sources, derived projections, and historical snapshots**.
2. Define consistency levels required per operation and per field.
3. Avoid unrecoverable **dual writes**; use transactions within supported boundaries paired with outbox/CDC for external targets.
4. Design **event IDs, versions, per-entity ordering, and idempotency** so replays or delayed writes never regress data.
5. Handle cache races, deletes/tombstones, schema migrations, and access control.
6. Implement **lag observability, reconciliation, and backfills** to detect and repair drift after incidents.

The goal is not forcing every read model to sync instantaneously at any cost, but **knowing precisely which views may lag, for how long, and by what mechanisms the system reliably converges**—while keeping critical business decisions at an authoritative source capable of protecting correctness.
