# Change Data Events, Outbox, and Resynchronization Mechanisms

## Scope and Objectives

In the **DATABASE_ENGINE_KEY_VALUE_REDIS** module, Redis can serve as a cache for Strings/Hashes, a store for Sets/Sorted Sets, or an event channel built on Streams. Such data is typically derived from a **source of truth** such as PostgreSQL/MySQL. When the origin data changes, copies in Redis may not keep up immediately. If each service updates Redis arbitrarily, applications easily run into stale caches, lost events, stale-version overwrites, and untraceable state.

This lesson in the **Data Consistency** chapter explains how to reliably emit change data events using a **transactional outbox**, transport events through Redis Streams or a message broker, handle duplicates and out-of-order delivery, and build **resynchronization (reconciliation/anti-entropy)** mechanisms to detect and repair drift after failures.

After this lesson, learners can:

1. Explain why writing to the DB and emitting an event directly can lose events even when every individual command succeeds.
2. Design an outbox written **in the same DB transaction** as the business mutation.
3. Describe relays/CDC, Redis Streams consumer groups, ACK mechanisms, retries, pending entries, and dead-letter handling.
4. Distinguish event IDs, per-entity versions, commit ordering, and guarantees such as **at-least-once**, *idempotency*, and *eventual consistency*.
5. Choose among **invalidation**, **versioned updates**, or **rebuilding** Redis copies.
6. Establish procedures for replay, reconciliation scans, lag measurement, failure drills, and bringing data back to consistency per SLOs.

> **Core assumption:** A relational database is the source of truth for product data; Redis holds a read-serving copy. Examples use self-managed PostgreSQL and Redis Open Source. Redis Enterprise/Cloud, other queue providers, and applications using Redis as the primary data store will have different operational choices. SQL/CLI examples are illustrative; verify versions, permissions, and environment configuration before running in real systems.

## 1. The Problem: Source Data Changes, Redis Has Not

Suppose an e-commerce application stores products in the `products` table and caches product details in Redis:

```text
SQL:   products(id=123, price_vnd=15_000_000, version=7)
Redis: product:{123}:value -> {"id":123,"priceVnd":15000000,"version":7}
```

When the price changes to 14,000,000 VND, SQL commits version 8. Without invalidating Redis, however, the API continues returning v7 until the cache TTL expires, eviction removes it, or another actor repairs it.

Consistency in this design does not necessarily mean every copy updates within the same nanosecond. What must be clarified is the **consistency contract**:

| Question | Example decision |
|---|---|
| Which data source is the truth? | Committed records in the SQL DB. |
| Which copies tolerate staleness? | Category-page caches may be stale by a few seconds. |
| Which data must read the latest version immediately? | Checkout billing prices must be verified against the primary source. |
| Maximum desired propagation time? | SLO: 99.9% of changes applied to cache within 5 seconds. |
| What if Redis/broker fails? | DB writes still complete per policy; outbox stores events for replay, cache falls back to TTL/fallback. |
| What if backlog exceeds SLO? | Alert, reprocess, reconcile, or route reads to the DB for sensitive data. |

Distinguish these concepts:

- **Strong consistency:** read paths must satisfy tighter guarantees on ordering/versions; asynchronous cache-aside does not provide this automatically.
- **Eventual consistency:** when new updates cease and components keep operating, copies are expected to converge toward the source data.
- **Propagation lag:** the interval from DB commit until a copy or read mechanism observes the change.
- **Reconciliation:** comparing source and copy to detect drift and then repairing it, without relying solely on received events.
- **Idempotency:** reprocessing the same event produces no additional erroneous effects.

For TTL-based caches, expiration bounds copy lifetime, **but does not guarantee every change is reflected immediately** and cannot replace reconciliation when Redis also holds materialized views or other state.

## 2. Why Emitting Events Right After DB Writes Is Not Enough

A common implementation:

```text
BEGIN
UPDATE products SET price = ...
COMMIT
redis.XADD("product-events", ...)
```

Here there are **two independent transactional systems**. Once the DB commits, if the process crashes before `XADD`, the event is never emitted. SQL is at v8 while Redis remains at v7.

Reversing the order does not solve it either:

```text
redis.XADD("product-events", ...)
BEGIN
UPDATE products SET price = ...
COMMIT
```

A consumer may receive the event **before** the DB commits and read v7; or the DB rolls back while event v8 was already published. Redis `MULTI/EXEC` and Lua also cannot make a PostgreSQL `COMMIT` part of a Redis transaction.

```mermaid
sequenceDiagram
  participant A as Application
  participant D as SQL DB
  participant R as Redis Stream
  A->>D: UPDATE + COMMIT v8
  D-->>A: Success
  Note over A: Process crash
  A-xR: XADD event v8
  Note over D,R: DB v8 but no event
```

Core insight: **for a DB change and event-emission intent to coexist or roll back together, the emission intent must be persisted inside the DB transaction itself**. That is the purpose of the transactional outbox.

## 3. Transactional Outbox Architecture

Add an `outbox_events` table in the same transactional database as `products`. Inside **a single SQL transaction**, write both the business mutation and the outbox row. After commit, a relay or CDC connector forwards events to Redis Streams / a broker. Consumers update caches or other projections.

```mermaid
flowchart LR
  W["Java write API"] -->|"BEGIN / UPDATE / INSERT outbox / COMMIT"| DB[("SQL DB")]
  DB --> P["products"]
  DB --> O["outbox_events"]
  O --> RELAY["Outbox relay or CDC"]
  RELAY -->|"XADD"| STREAM[("Redis Stream")]
  STREAM --> CONSUMER["Consumer group"]
  CONSUMER -->|"DEL / versioned refresh"| CACHE[("Redis cache")]
  READ["Read API"] -->|"GET"| CACHE
  READ -->|"cache miss / fallback"| P
```

### 3.1. Example Schema and Mutation in the Same Transaction

A minimal schema can include:

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    price_vnd BIGINT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id BIGINT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    schema_version INT NOT NULL DEFAULT 1,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    status TEXT NOT NULL DEFAULT 'NEW',
    attempts INT NOT NULL DEFAULT 0,
    available_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_owner TEXT,
    lease_until TIMESTAMPTZ,
    published_at TIMESTAMPTZ
);

CREATE INDEX idx_outbox_dispatch
    ON outbox_events (status, available_at, created_at);
```

When a price-update request runs, the application generates a unique `event_id` and uses **one SQL connection/transaction**:

```sql
BEGIN;

UPDATE products
SET price_vnd = 14000000,
    version = version + 1,
    updated_at = now()
WHERE id = 123
RETURNING id, price_vnd, version;

-- Example: UPDATE returns version = 8.
INSERT INTO outbox_events (
    event_id, aggregate_type, aggregate_id,
    aggregate_version, event_type, schema_version, payload
) VALUES (
    '05bd4210-d496-4643-8bc7-dd108bb65463',
    'product', 123, 8, 'ProductPriceChanged', 1,
    '{"productId":123,"priceVnd":14000000,"version":8}'
);

COMMIT;
```

In a real application, never hardcode version 8: read the value from `UPDATE ... RETURNING` within the **same transaction** and use SQL parameters. Verify that UPDATE actually modified **exactly one row**. If inserting into the outbox fails, the transaction rolls back the price change too. Once SQL commits successfully, the outbox row exists and can be retried after an application restart.

`version` must increase monotonically **per product** under the same SQL locking / optimistic locking mechanism. `created_at` timestamps, event publication time, and Redis Stream IDs **do not replace** business versions: machine clocks, parallel transactions, and dispatch ordering can differ from record commit ordering.

In production designs, add a unique `request_id` to make write APIs idempotent when callers retry without knowing whether the previous transaction committed. Event ID and request ID solve two distinct problems: **event ID identifies an emitted event**, whereas request ID identifies a business request.

### 3.2. Event Contract

An event should contain sufficient data for identification, versioning, and traceability:

```json
{
  "eventId": "05bd4210-d496-4643-8bc7-dd108bb65463",
  "eventType": "ProductPriceChanged",
  "schemaVersion": 1,
  "aggregateType": "product",
  "aggregateId": "123",
  "aggregateVersion": 8,
  "occurredAt": "2026-11-29T02:00:00Z",
  "traceId": "request-7e4c",
  "payload": {
    "priceVnd": 14000000
  }
}
```

Key fields:

| Field | Purpose |
|---|---|
| `eventId` | Detect already-processed events and trace retries. |
| `aggregateType` / `aggregateId` | Identify which entity changed and determine affected cache keys/projections. |
| `aggregateVersion` | Prevent applying older data after newer data for the same entity. |
| `eventType` | Distinguish create, update, delete, relationship changes, etc. |
| `schemaVersion` | Upgrade consumers while still handling older formats. |
| `occurredAt` | Observability and analysis; **do not** use as the sole ordering key. |
| `traceId` | End-to-end tracing from request → DB → relay → consumer. |
| `payload` | May hold ID/version (for invalidation) or data needed for refresh. |

Include only the data consumers truly need in the payload; avoid placing tokens, secrets, or PII without appropriate protections. Design versioning and schema evolution so older consumers do not corrupt projections when encountering newer events.

### 3.3. Polling Relay and CDC

There are two common ways to read the outbox.

**Polling:** a background process periodically fetches unpublished events, using a claim mechanism so multiple workers do not process the same row simultaneously. In PostgreSQL, `FOR UPDATE SKIP LOCKED` can claim eligible rows.

```sql
-- Batch-claiming transaction pseudocode; add full retry/lease-expiry handling.
BEGIN;
WITH picked AS (
    SELECT event_id
    FROM outbox_events
    WHERE
      (status IN ('NEW', 'RETRY') AND available_at <= now())
      OR (status = 'CLAIMED' AND lease_until <= now())
    ORDER BY created_at, event_id
    FOR UPDATE SKIP LOCKED
    LIMIT 100
)
UPDATE outbox_events AS e
SET status = 'CLAIMED',
    lease_owner = 'relay-1',
    lease_until = now() + INTERVAL '30 seconds',
    attempts = attempts + 1
FROM picked
WHERE e.event_id = picked.event_id
RETURNING e.*;
COMMIT;
```

After **committing the claim**, the relay publishes to the stream and then updates the event to `PUBLISHED` matching both `event_id` and `lease_owner`. If publishing fails, schedule a retry with backoff, record the error, and let the lease expire if the process dies. Lease TTL must account for batch processing time and renewal policy; never hold a DB transaction or row lock open across long network calls. Do not immediately delete outbox rows after publishing if replay or auditing is still required.

**CDC (Change Data Capture):** a connector reads committed changes from the WAL/binlog and emits events per configuration. CDC reduces polling overhead, but requires operating replication slots/offsets, initial snapshots, schemas, and reprocessing. CDC does not automatically provide exactly-once across SQL and Redis; consumers must still be idempotent.

### 3.4. Relay Failure Table

| Where failure occurs | State | Handling |
|---|---|---|
| DB UPDATE fails | Business data and outbox roll back together | Return business error; do not emit phantom events. |
| SQL COMMIT finishes, relay has not run | Outbox stays `NEW` | Relay reads and publishes later. |
| Relay publish times out | Unknown whether stream received it | Retry with same `eventId`; consumer handles duplicates safely. |
| `XADD` succeeds, relay crashes before marking `PUBLISHED` | Stream has event while outbox remains claimed/retry | Safe to republish; use `eventId` to deduplicate. |
| Marked `PUBLISHED`, consumer fails | Event is in stream; projection may not be updated yet | Use pending/retries; maintain metrics and reconciliation. |
| Redis stream lost/trimmed before consumer read | Event may no longer exist in stream | Replay from retained outbox or reconcile from DB; adjust persistence and retention. |

`PUBLISHED` only means the relay wrote the event to the transport channel under its acknowledgement policy—**it does not mean** all downstream consumers have finished processing.

## 4. Using Redis Streams to Distribute Changes

Redis Streams provide `XADD`, `XREADGROUP`, `XACK`, `XPENDING`, and `XAUTOCLAIM` to build an event log and operate via consumer groups. Unlike Pub/Sub (where messages have no retention for disconnected subscribers), Streams retain events for later reading and track pending states.

### 4.1. Creating a Stream, Group, and Publishing

CLI example (run in a test environment):

```bash
# Create group on a new stream; 0 means read existing entries as well.
redis-cli XGROUP CREATE product:change-events cache-projectors 0 MKSTREAM

# Relay publishes event following agreed schema.
redis-cli XADD product:change-events '*' \
  eventId 05bd4210-d496-4643-8bc7-dd108bb65463 \
  aggregateType product \
  aggregateId 123 \
  aggregateVersion 8 \
  eventType ProductPriceChanged \
  schemaVersion 1

# New consumer reads messages NOT YET delivered to any consumer in the group.
redis-cli XREADGROUP GROUP cache-projectors worker-1 \
  COUNT 10 BLOCK 2000 STREAMS product:change-events '>'
```

Creating a group with `$` starts from the **end of the stream** and skips existing events. Choose `0` or `$` based on your bootstrap/replay strategy—never treat them as equivalent.

In Redis Cluster, `XADD` to a stream key routes to the node owning that hash slot. A single system-wide stream can become a hot key / hot shard at high throughput; streams can be partitioned by entity group or logical shard, though consumers must then manage multiple streams and per-aggregate ordering.

### 4.2. ACK, Pending Entries, and Consumer Recovery

After `XREADGROUP`, entries enter the group's **Pending Entries List (PEL)**. Consumers should call `XACK` only once the required effect has been successfully applied or it is verified that the message was already processed.

```bash
# Inspect group pending summary.
redis-cli XPENDING product:change-events cache-projectors

# Reclaim messages from a dead worker if idle long enough.
redis-cli XAUTOCLAIM product:change-events cache-projectors worker-2 \
  60000 0-0 COUNT 100

# ACK message after successful processing.
redis-cli XACK product:change-events cache-projectors 1700000000000-0
```

The ID in `XACK` is illustrative; use the actual ID returned by `XREADGROUP`/`XAUTOCLAIM`. After a consumer crashes, unACKed messages may be reprocessed by another consumer. This requires **idempotent** processing.

`XREADGROUP ... >` reads newly undelivered events; it does not automatically resolve old pending items. You need a workflow to recover pending entries, back off, and handle *poison messages*. For schema errors or repeated failures, route to a durable dead-letter queue (DLQ) supporting replay; only ACK from the main group after DLQ persistence/investigation is secured per policy.

**Retention:** `XTRIM` or `MAXLEN` can delete entries before slow consumers read them; a consumer may even retain pending IDs while the underlying entry is gone. Base retention on maximum lag, backlogs, and replay needs—never trim blindly just to save RAM.

**Persistence and failover:** Redis Streams live in Redis, so real durability depends on RDB/AOF, disk sync, replication, failover, and operational setup. Receiving an `XADD` reply does not mean the message is stored on all replicas or immune to power loss. Therefore, **SQL outbox + retries + reconciliation** is the real safety chain when recovering from Redis losses.

### 4.3. Which Strategy Should Consumers Use to Update the Cache?

| Strategy | What the consumer does | Pros and limitations |
|---|---|---|
| **Invalidate** | `DEL product:key` on change | Simple, idempotent; subsequent reader misses and reads DB. Still subject to stale-fill races. |
| **Refresh / update** | Read DB then `SET key value EX ttl` | Keeps cache warm; costs DB reads and must guard against stale-version overwrites. |
| **Projection** | Update Hash/Sorted Set/materialized view | Serves fast queries; must handle all event types, versions, deletes, rebuilds, and cross-entity dependencies. |
| **Versioned key/guard** | Compare per-entity version and apply only valid events | Prevents several out-of-order bugs at the cost of extra complexity and metadata/TTL management. |

To start, **invalidation** with a sensible TTL is usually chosen. When low latency or multi-entity views are needed, move to versioned updates/projections with a full rebuild path. Never treat a standalone `DEL` as atomic with the SQL DB.

## 5. At-Least-Once Delivery, Idempotency, and Event Ordering

### 5.1. "Delivered Once" Is Not the Same as "Processed Exactly Once"

Suppose a consumer processes event v8 successfully, then crashes before `XACK`. The group redelivers that event. If the handler directly increments a monetary counter, processing twice corrupts totals. The design needs **effectively-once effects** on the target data even when an event is delivered multiple times.

Three distinct concepts:

- **At-most-once:** events can be lost; no active redelivery.
- **At-least-once:** attempts redelivery until processed, duplicates possible; guarantee depends on retention, persistence, retry logic, and replay sources.
- **Exactly-once effect:** within a defined effect scope, repeating an event does not alter the outcome; typically achieved via idempotency keys, version guards, and appropriate transactions/atomic operations. Not an automatic guarantee across SQL, Redis, and all consumers.

Do not run `SETNX processed:eventId` and apply Redis side effects in two separate steps assuming safety: if the process dies after `SETNX` before updating the projection, retries skip it and the change is never applied. When the target is **purely in Redis**, use Lua/atomic operations that perform **check and effect together**. When the target is SQL, the dedup ledger and projection mutation must sit in **the same SQL transaction**.

### 5.2. Per-Aggregate Version Is More Reliable Than Timestamps

Example:

```text
DB product 123:
    transaction A commits version=8
    transaction B commits version=9

Stream/consumer:
    event v9 arrives first
    event v8 arrives second
```

If the consumer runs `SET` with payload v8 after v9, the copy regresses. For per-entity data, the application should emit a **monotonically increasing version** incremented inside the SQL transaction. Handlers accept a version only if it is not older than the applied watermark/projection.

Do not assume Redis Stream ID order equals SQL commit order across all entities. A single SQL transaction can touch multiple entities; per-aggregate versions do not establish a global total order across entities. If the business requires consistent snapshots across multiple records, a dedicated protocol or architecture is required.

### 5.3. Lua Example Blocking Stale Events and Stale Cache Fills

Use two Redis keys in the **same hash slot** in Redis Cluster:

```text
product:{123}:value     # JSON with version
product:{123}:minver    # highest known version watermark
```

When the consumer receives event version v8, a script can raise the watermark and delete the cache atomically:

```lua
-- KEYS[1]: product:{123}:value
-- KEYS[2]: product:{123}:minver
-- ARGV[1]: aggregateVersion from event
-- ARGV[2]: watermark TTL, milliseconds
local incoming = tonumber(ARGV[1])
local known = tonumber(redis.call('GET', KEYS[2]) or '-1')

if incoming <= known then
    return 0 -- stale/duplicate event must not regress version
end

redis.call('SET', KEYS[2], tostring(incoming), 'PX', ARGV[2])
redis.call('DEL', KEYS[1])
return 1
```

Every reader wanting to fill the cache must also use **a script checking the watermark and writing data atomically**:

```lua
-- KEYS[1]: product:{123}:value
-- KEYS[2]: product:{123}:minver
-- ARGV[1]: version of record read from DB
-- ARGV[2]: JSON payload
-- ARGV[3]: cache value TTL (milliseconds)
-- ARGV[4]: watermark TTL (milliseconds)
local incoming = tonumber(ARGV[1])
local known = tonumber(redis.call('GET', KEYS[2]) or '-1')

if incoming < known then
    return 0 -- reader fetched old copy before new event arrived
end

redis.call('SET', KEYS[1], ARGV[2], 'PX', ARGV[3])
redis.call('SET', KEYS[2], tostring(incoming), 'PX', ARGV[4])
return 1
```

Once event v8 arrives and watermark is 8, a slow reader carrying version 7 is blocked from repopulating the cache. Once a v9 reader fills the cache, a late v8 event will not delete v9. All write paths touching these two keys must follow the same protocol.

**Limitations that must be explicitly stated:**

1. Before event v8 arrives, the system **still has a stale window** after DB commit. This is not strong consistency.
2. If the watermark expires via TTL or is evicted, the barrier disappears; watermark TTL must exceed value TTL and cover maximum reader, event, and replay latencies. No finite TTL protects against unbounded delay.
3. If Redis loses data due to failover/restore, rebuild from SQL; do not treat a lost watermark as evidence.
4. Both keys share the `{123}` hash tag so the script executes on a single Redis Cluster slot.
5. Versions must genuinely be monotonic and unique per aggregate; simple numeric comparison is suitable only when versions fit accurately within the Lua/runtime numeric range.
6. Cache fills must fetch version and payload from the **same source snapshot**. If reading a lagging SQL replica, account for replica lag as well.

When zero stale reads are permitted, do **not** rely solely on this script: use a read path with a stronger consistency contract, such as querying the SQL primary or checking versions against the authoritative source before returning.

## 6. Resynchronization: Repair Mechanisms Independent of the Event Stream

Even with an outbox and retries, Redis caches can still diverge from the DB due to logic bugs, trimmed events, consumer bugs, bad credentials, schema version changes, failovers, or restoring old snapshots. A resilient system needs **reconciliation**.

Three complementary modes exist:

### 6.1. Read Repair

On cache miss, the application reads the DB and fills Redis; if the cached payload/schema fails validation, it can discard and reload. With versioned caches, the application can cross-check DB versions when required by business rules or during sampling.

This is inexpensive for hot keys, but **never fixes** stale keys nobody reads, and does not detect staleness if reads blindly serve cache hits without verification.

### 6.2. Event Replay / Catch-Up

When a consumer restarts, it re-reads pending items via `XPENDING`/`XAUTOCLAIM` and processes new events via `XREADGROUP`. If the stream lost history, events can be re-emitted from the **retained outbox** or a CDC/broker source with sufficient retention.

Maintain clear checkpoints:

- Relay checkpoint: SQL events successfully published to the stream per policy.
- Consumer checkpoint: ACKed stream IDs or applied per-aggregate watermarks.
- Reconciliation checkpoint: partitions, ID ranges, or source versions already compared.

Never conflate these distinct checkpoints into one "synced" number. If outbox rows were deleted after publishing, the stream no longer has the events, and no CDC log exists for replay, **the only option left is rebuilding the copy from origin data**.

### 6.3. Periodic Reconciliation (Anti-Entropy)

An independent job scans product ranges using **partition/keyset pagination**, fetches versions and verifiable fields from SQL, and compares them against Redis:

```text
for batch in sql.scanByPrimaryKey(lastId, batchSize):
    for product in batch:
        cached = redis.GET(product.cacheKey)
        if cached is missing:
            continue               # cache-aside permits misses
        if cached.schema_invalid or cached.version != product.version:
            redis.DEL(product.cacheKey)    # or version-guarded refresh
            recordDrift(product.id, cached.version, product.version)
    saveReconciliationCheckpoint(batch.lastId)
```

This is pseudocode: production jobs must handle deleted IDs, tenant scope, dependent keys such as lists/rankings, QPS limits, and concurrent mutations during the scan. If a row is updated while the job reads, a single comparison does not form a DB-wide snapshot; recheck or catch it on the next pass.

An often effective approach is to **invalidate drifted keys** and let readers refill from SQL, avoiding the risk of the job writing stale JSON back. When Redis holds long-lived projections (Sorted Sets/Hashes), a full **rebuild** mechanism is needed rather than relying on read misses.

**Deleted records:** if the DB no longer has a product, the job must know to delete its cache. Scanning only the DB will not see deleted rows and cannot list IDs to delete. Use tombstones/delete events, deletion logs, or bounded namespace scans of Redis keys under a safe operational procedure. Avoid `KEYS *` in production; if scanning keys, use rate-limited `SCAN` and understand it does not provide a consistent snapshot.

### 6.4. Full Rebuild After Major Data Loss

When Redis is restored from an old snapshot or projections suffer widespread corruption:

1. Identify the source of truth, affected entities/projections, and a trustworthy timestamp/offset.
2. If Redis is purely a speed-up cache, clear the relevant namespace on a controlled plan and accept a **cold cache**; protect the DB with rate limiting/prewarming.
3. If Redis holds materialized views, build a **new copy** from a checkpointed SQL snapshot—e.g. under a new key prefix/version—while the old view keeps serving per SLO.
4. Capture events starting from the snapshot watermark, replay them, and enforce versioning until lag falls within threshold.
5. Switch traffic/namespace to the new copy using coordinated cutover; verify counts, checksums/versions, and business samples.
6. Retain rollback capability for a defined window and clean up the old copy once verified.

Do not treat comparing Redis key count against SQL row count as sufficient: cache-aside only stores accessed keys, key expirations/evictions are normal, and projections may aggregate multiple rows or create multiple keys per entity.

### 6.5. Choosing Strategies by Redis Data Type

| Copy | On event | When resynchronization is needed |
|---|---|---|
| Product String/Hash cache | `DEL` key or version-guarded refresh | Read repair; compare versions, delete drifted caches |
| Set of IDs by category | Update membership or invalidate list | Recompute membership from SQL; verify permissions/tenant scope |
| Sorted Set leaderboard | `ZADD`/`ZREM` with ordering/version control | Rebuild ranking from source and compare scores/top-N |
| Redis Streams event feed | Consumer ACKs properly; retry pending | Replay from retained outbox/CDC; avoid trimming away needed history |
| Counters used for business decisions | Only with a consistent update protocol | Recompute from transaction source; never double-count duplicate events |
| Short-lived TTL cache | Invalidate when data changes | Waiting out expiry may be acceptable if SLO permits |

## 7. Designing the Lifecycle for Each Failure Scenario

```mermaid
flowchart TD
  A["SQL COMMIT + outbox"] --> B{"Relay publish succeeded?"}
  B -->|No| C["Keep retry/lease, alert on backlog"]
  C --> B
  B -->|Yes| D["Redis Stream"]
  D --> E{"Consumer apply succeeded?"}
  E -->|No| F["Pending / retry / DLQ"]
  F --> E
  E -->|Yes| G["XACK and record metrics"]
  G --> H["Periodic reconciliation against SQL"]
  H --> I{"Drift detected?"}
  I -->|Yes| J["Invalidate / refresh / rebuild"]
  I -->|No| K["Continue monitoring"]
```

| Scenario | Common cause | Handling direction |
|---|---|---|
| SQL committed, relay down | Service stopped, expired credentials | Outbox retains events; resume polling/CDC upon recovery. |
| Relay publishes duplicates | `XADD` finished before marking `PUBLISHED` | Same `eventId`; consumer deduplicates / version-guards. |
| Consumer crashes before `XACK` | Accumulated pending entries | `XPENDING`/`XAUTOCLAIM`; idempotent apply. |
| Event v9 arrives before v8 | Multiple relays/partitions/retries | Per-aggregate version; do not regress projection. |
| Redis failover or loss of recent AOF | Messages/caches may vanish | Rely on retained outbox for replay/reconciliation/rebuild. |
| New event schema | Old consumer fails to parse | Schema versioning, backward-compatible rollout, DLQ and fix. |
| Lagging DB read replica | Refresh reads old data | Read SQL primary or use version/lag checks. |
| Stale cache from late reader fill | Race around invalidation | TTL + watermark/version guard or stronger read path. |
| Consumer hits "poison" event | Malformed format, invalid data | Bounded retries, durable DLQ, alert and fix root cause. |
| Outbox grows unbounded | Broken relay or missing retention | Monitor backlog, plan partitioning/archival after confirming replay horizon. |

Unbounded retries can create CPU-burning loops and block subsequent events. Use backoff, classify transient vs. data errors, send to dead-letter queues, and schedule operational remediation per SLO.

## 8. Metrics to Verify Copies Have Converged

"Consumer is running" is not enough to prove data is right. Measure at least:

| Metric | Interpretation | When abnormal |
|---|---|---|
| `outbox_pending_count` | Number of NEW/RETRY/CLAIMED events not yet published | Slow relay, broken leases, or Redis failure. |
| `outbox_oldest_age_seconds` | Age of the oldest unpublished event | Risk of breaching propagation lag SLO. |
| `relay_publish_errors_total` | `XADD`/transport failures | Network/auth/Redis state issues. |
| `stream_group_pending` | Delivered messages not yet `XACK`ed | Slow/dead consumers or failing events. |
| `stream_oldest_pending_age` | Pending too long | Needs reclaim/DLQ intervention. |
| `event_duplicate_total` | Duplicate events deduplicated | Track retries; minor rises are normal after failover. |
| `event_out_of_order_total` | Events with version lower than watermark | Dispatcher/consumer ordering skew. |
| `apply_latency_seconds` | Latency commit → apply | Computed from reliable timestamps; mind clock skew. |
| `reconciliation_drift_count` | Keys/projections found incorrect | Event gaps, logic bugs, or old snapshot restores. |
| `reconciliation_last_success` | Last successful reconciliation timestamp | Reconciliation stalled or overdue. |
| `cache_stale_read_total` | Observations of incorrect copy versions | Consistency contract violation. |

If the SLO requires 99.9% of product changes reflected within 5 seconds, you must **measure end-to-end** from DB commit to projection application. `XADD` latency only measures the relay, and `XACK` only measures consumer execution; for cache-aside invalidation, API visibility also depends on reader fills and versioning.

You can run **canary** probes: mutate a test record with a request ID, inspect DB and cache versions through the real API, and record convergence time. Do not abuse canaries as a substitute for wide sampling reconciliation and testing across entity types.

Specific thresholds must fit traffic and business requirements—for example, alerting if the oldest event exceeds 30 seconds, pending does not drop for 5 minutes, or drift in a 0.1% sample exceeds baseline. These are **illustrative examples**, not built-in Redis defaults.

## 9. Java Spring Flow Example: Writing Outbox in One Transaction

Pseudo-implementation using Spring Boot / Spring JDBC; `DataSourceTransactionManager` applies the same SQL resource to both the update and the outbox insert:

```java
import java.util.UUID;
import org.springframework.dao.EmptyResultDataAccessException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductWriteService {
    private final JdbcTemplate jdbc;

    public ProductWriteService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public long changePrice(long productId, long newPriceVnd) {
        Long version;
        try {
            version = jdbc.queryForObject(
                """
                UPDATE products
                SET price_vnd = ?, version = version + 1, updated_at = now()
                WHERE id = ?
                RETURNING version
                """,
                Long.class, newPriceVnd, productId
            );
        } catch (EmptyResultDataAccessException notFound) {
            throw new IllegalArgumentException("Product does not exist", notFound);
        }

        UUID eventId = UUID.randomUUID();
        String payload = "{\"productId\":" + productId
            + ",\"priceVnd\":" + newPriceVnd
            + ",\"version\":" + version + "}";

        jdbc.update(
            """
            INSERT INTO outbox_events (
                event_id, aggregate_type, aggregate_id, aggregate_version,
                event_type, schema_version, payload
            ) VALUES (?, 'product', ?, ?, 'ProductPriceChanged', 1,
                      CAST(? AS jsonb))
            """,
            eventId, productId, version, payload
        );

        return version;
    }
}
```

**Notes on the example:** `@Transactional` only works properly when invoked through a Spring proxy, with an appropriate transaction manager, and when both statements target the same SQL data source. This illustrative snippet omits negative-price checks, currency bounds, caller authorization, event schema validation, SQL row-count checks, and request idempotency; those belong in production code.

Never call `XADD` directly inside the transaction assuming it will roll back with the DB. An independent relay reads committed outbox rows via the claim/CDC mechanisms in Section 3.

### 9.1. Consumer Logic Sketch

```java
void handle(ProductChangedEvent event, String streamId) {
    try {
        // Receiving an event multiple times is normal.
        // applyVersionedInvalidation executes atomic check+DEL
        // in Redis using the same key/hash slot for value and watermark.
        applyVersionedInvalidation(
            event.productId(),
            event.aggregateVersion()
        );

        redis.xack("product:change-events",
                   "cache-projectors", streamId);
    } catch (RetryableException ex) {
        // Do not XACK; retry via backoff/reclaim.
        metrics.increment("consumer.retryable_error");
    } catch (InvalidSchemaException ex) {
        // Persist durably to DLQ with eventId and cause,
        // then ACK per operational policy.
        deadLetterDurably(event, streamId, ex);
        redis.xack("product:change-events",
                   "cache-projectors", streamId);
    }
}
```

This is **orchestration pseudocode in Java**, not an exact API for every version of Lettuce, Jedis, or Spring Data Redis. Production implementations must handle uncertain state after timeouts: invalidation may have run while `XACK` failed, so retries must be safe. Also handle Redis disconnects before DLQ/ACK finishes and avoid letting a failing block stall an entire partition.

## 10. Practice: Emitting Events and Self-Healing After Failures

**Context:** PostgreSQL stores product 123 v7. Redis cache holds v7 with a 300-second TTL. The Java app updates price to v8 and writes an event in the SQL outbox; the relay publishes to a Redis Stream; the consumer invalidates or refreshes the cache. Perform steps in staging without disrupting production services.

### Part A — Normal Flow

1. Prepare `products`, `outbox_events`, and a sample product. Record baseline cache, DB, and relay/consumer metrics.
2. Send a price-update request. Verify that in the **same SQL transaction**, version incremented v7 → v8 and exactly one outbox event was created.
3. Wait for the relay to publish `XADD` and observe the Stream ID; verify the consumer processed the right event ID and called `XACK` afterward.
4. Check that the Redis key was invalidated or updated to v8 per strategy. Send an API read request and record time from commit until v8 is observed.

### Part B — Fault Injection

5. **Stop the relay** before updating to v9. Confirm DB and outbox still commit while Redis remains unchanged; restart the relay and measure catch-up time.
6. Let the relay publish v9, then **kill it before marking `PUBLISHED`**. Let it republish and prove the consumer is idempotent.
7. Kill the consumer after applying v9 but **before `XACK`**. Use `XPENDING`/`XAUTOCLAIM` in the test environment and verify replay causes no drift.
8. Deliver event v11 before v10. Verify the version guard: the final copy must not regress to v10.
9. Pause a reader after it reads DB v11, then commit v12 and invalidate, then release the reader to fill. Observe stale repopulation and how the watermark from Section 5 blocks it once event v12 is applied.
10. Simulate stream loss while **keeping the outbox**; verify replay from the saved source, or run DB–Redis reconciliation. Practice without deleting production data.
11. Reconcile a range of IDs and record evidence of mismatched key counts, repair actions, and post-repair metrics.

### Part C — Evidence Table

| Milestone | DB version | Outbox status | Stream / PEL | Cache version | Conclusion |
|---|---|---|---|---|---|
| T0: baseline | 7 | — | No new events | 7 | Starting state |
| T1: commit | 8 | NEW | Not published | 7 | Temporarily stale |
| T2: relay | 8 | PUBLISHED | Entry v8 | 7 | Waiting for consumer |
| T3: consumer ACK | 8 | PUBLISHED | ACKed | Miss or 8 | Applied |
| T4: API read | 8 | PUBLISHED | Stable | 8 | Converged |

Values in the table are illustrative. Real figures must come from logs with trace IDs, SQL queries, Redis command outputs, and metrics.

**Passing criteria:** update and event commit atomically in SQL; relay retries after restart; consumer handles duplicate/out-of-order events safely; pending items are not forgotten; replay or reconciliation exists when stream history is lost; propagation lag and drift metrics are measured; rebuild/cold-cache runbooks and consistency limits are documented.

### Self-Check Questions

1. Why can the sequence `UPDATE DB; COMMIT; XADD` still lose events?
2. Which problem does writing events to a SQL outbox in the same transaction solve, and which does it **not** solve?
3. When `XADD` succeeds yet the relay fails to mark `PUBLISHED`, how must the next run handle it?
4. Why must consumers be idempotent even though Redis Streams have PEL and `XACK`?
5. Does `XREADGROUP ... >` automatically process old pending entries after a worker crashes?
6. When can event timestamps not be used as an ordering substitute for `aggregateVersion`?
7. Why may keeping events solely in Redis Streams be insufficient for recovery after AOF loss or trimming?
8. After a Redis cache key is deleted by a new event, how can an old reader refill a stale value?
9. How do read repair, event replay, periodic reconciliation, and full rebuild differ in purpose?
10. Can a system have 0 pending events while caches are still wrong? Which metric detects this?
11. If SQL deletes a product, can a job scanning only the `products` table find every cache key that needs deletion?
12. Does an outbox row marked `PUBLISHED` prove the end API already reflects the change?

## References

- [Redis — Streams](https://redis.io/docs/latest/develop/data-types/streams/): Stream data model and consumer groups.
- [Redis — XADD](https://redis.io/docs/latest/commands/xadd/): adding entries to a stream.
- [Redis — XREADGROUP](https://redis.io/docs/latest/commands/xreadgroup/): reading entries via consumer groups and pending state.
- [Redis — XACK](https://redis.io/docs/latest/commands/xack/): acknowledging processed entries.
- [Redis — XPENDING](https://redis.io/docs/latest/commands/xpending/) and [XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/): inspecting and reclaiming pending entries.
- [Redis — Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): RDB/AOF and limitations to account for when storing events.
- [Debezium — Outbox Event Router](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html): CDC architecture with outbox.
- [PostgreSQL — SELECT](https://www.postgresql.org/docs/current/sql-select.html): `FOR UPDATE SKIP LOCKED` for job claiming.
- [Spring Framework — Declarative transaction management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): SQL transactions in Java applications.
