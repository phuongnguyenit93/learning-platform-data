# Reconciling and Repairing Divergence Without Turning Cache into Source of Truth

> **Chapter:** Consistency and Caching  
> **Scope:** `DATA_PERSISTENCE_FUNDAMENTALS` — understanding data models, schemas, queries, indexes, transactions, isolation, and concurrency control; designing Java persistence boundaries, connection-error handling, schema evolution, security, backups, and performance.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **authoritative data sources** (*system of record / source of truth*) from **caches**, read copies, and derived data, establishing the proper reconciliation direction.
2. Identify causes of cache divergence: missed invalidations, delayed updates, out-of-order events, lagging replicas, deletions/recreations, and race conditions.
3. Design reconciliation workflows by key, version, and business values; distinguish genuine drift from cache misses, different snapshot timestamps, and inconclusive results.
4. Repair divergence via **conditional invalidation** or reloading from the database, never overwriting the authoritative source with stale cache content.
5. Use transactions, transactional outboxes, TTLs, version/fencing, and concurrency tests to shrink divergence windows in Java applications.

## 1. First Principle: Cache Is a Copy, Not an Arbiter

Suppose a Java service manages product selling prices. PostgreSQL stores approved prices and versions for each product; Redis holds price copies for fast read responses.

- **PostgreSQL** is the authoritative source for **currently effective prices** in this system.
- **Redis** is derived data that may be missing, expired, deleted, updated late, or experience connection errors.
- **Business services** must enforce write rules, authorization, and transactions on the database; Redis must never independently decide whether a new price is valid.

If DB holds `price = 120000` while cache holds `price = 100000`, the right fix is **fetching from DB to invalidate or rebuild the cache**. Never take `100000` from cache to “restore” DB to the old price simply because the two disagree.

```mermaid
flowchart LR
    W["Price update command"] -->|"Transaction checking auth & version"| DB[("PostgreSQL<br/>Authoritative source")]
    DB -->|"Read committed version"| Loader["Cache loader"]
    Loader -->|"Populate copy"| Cache[("Redis<br/>Cache")]
    Reader["Price read API"] --> Cache
    Cache -->|"Cache miss: read DB"| DB
    Recon["Reconciliation job"] -->|"Read authoritative state"| DB
    Recon -->|"Compare, conditional delete / request reload"| Cache
```

**Explicit exception:** PostgreSQL is not the source of truth for every piece of data in every system. Actual payment capture status may belong to an external payment gateway; identity may belong to an IAM system. When reconciling those domains, identify **who owns the business truth**. This lesson designates PostgreSQL as the authoritative source for *product prices*; cache has no authority to alter DB reality.

### 1.1. Distinguishing Artifacts Often Loosely Called “Cache”

| Component | Nature | Typical Consistency Mechanism |
| --- | --- | --- |
| Redis/Caffeine cache-aside | Discardable and reloadable copy | TTL, invalidate, rehydrate, versioning, reconciliation. |
| JPA first-level cache (persistence context) | Managed entity state within one context | Flush/clear/refresh, transactions, and snapshots. |
| PostgreSQL read replica | Replicated database copy | Replication lag, LSN/timeline, and failover policy. |
| Search index or read model | Derived data serving queries differently than source reads | Event/CDC replay, rebuild, and watermarks. |
| Browser/CDN cache | Copy at user side or content delivery tier | `Cache-Control`, `ETag`, purge, and distribution lag. |

Never assume these tiers share the same invalidation mechanism. Deleting a Redis key does not mutate a JPA snapshot in another transaction, nor guarantee CDN purge completion.

## 2. Defining “Divergence” Based on Data Contracts

Before comparing, specify **cache key**, **payload schema**, **read source**, and **staleness tolerance**.

Example cache entry:

```text
Key:   catalog:price:v1:tenant:7:product:88
Value: {"version":12,"price":120000.00,"status":"ACTIVE"}
TTL:   5 minutes (example, not a mandatory rule)
```

Where:

- `tenant_id` and `product_id` identify the object and authorization boundary; never drop `tenant_id` from the key if IDs are only unique per tenant.
- `v1` is the **cache format version**, not the DB row version.
- `version = 12` is the data version incrementing when price or product status changes.
- `price` is a decimal price; never use `float`/`double` to compare monetary amounts.
- `status` indicates whether the product is active or deactivated/soft-deleted.
- TTL bounds **maximum entry lifetime if expiration is configured**, yet does not mean data stays accurate throughout TTL or right after expiration.

Consistency rules must be explicit. For example, catalog pages may tolerate display prices lagging briefly, while **prices used to finalize orders or check quotas must be verified inside a DB transaction**. If a flow requires *read-your-writes*, read primary directly, return the write result's price, or use tokens/versions to await cache catch-up.

### 2.1. Not Every Cache Miss Is Divergence

| Observation | Initial Assessment | Appropriate Action |
| --- | --- | --- |
| DB has row version 12, cache also version 12 with matching payload | Matches at check time | No change. |
| DB has version 12, cache has version 10 | Cache is stale | Conditionally invalidate or reload from DB. |
| DB has version 12, cache has version 12 yet price differs | Bad payload/serialization or corrupted write | Invalidate observed copy; investigate writers and canonicalizers. |
| DB has row, cache has no entry | **Normal cache miss** | Populate only on demand or proper warming. |
| DB deleted or soft-deleted, cache returns active copy | Stale copy | Invalidate per delete/tombstone protocol; block stale resurrection. |
| Cache version 13, DB read shows only version 12 | Cannot infer cache is authoritative | Check whether reading primary vs. lagging replica, tenant/key versions, and event order. |
| Cannot read DB or Redis | **INCONCLUSIVE** | Never treat cached price as proof DB is wrong; never alter authoritative source. |

Value comparisons require matching currencies, rounding rules, normalization, and schema versions. `120000.0` and `120000.00` are numerically equal even though JSON strings differ. Without consistent canonicalization, reconcilers emit false alerts.

## 3. Sample Schema: Authoritative Data and Change Trail in the Same Transaction

In PostgreSQL:

```sql
CREATE TABLE product_price (
    tenant_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    price NUMERIC(18, 2) NOT NULL CHECK (price >= 0),
    status TEXT NOT NULL CHECK (
        status IN ('ACTIVE', 'INACTIVE', 'DELETED')
    ),
    version BIGINT NOT NULL DEFAULT 1 CHECK (version > 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, product_id)
);

CREATE TABLE price_cache_outbox (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    db_version BIGINT NOT NULL,
    event_type TEXT NOT NULL CHECK (
        event_type IN ('PRICE_CHANGED', 'PRICE_DELETED')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    delivered_at TIMESTAMPTZ
);

CREATE INDEX ix_price_cache_outbox_pending
ON price_cache_outbox (event_id)
WHERE delivered_at IS NULL;

INSERT INTO product_price
    (tenant_id, product_id, price, status, version)
VALUES
    (7, 88, 100000.00, 'ACTIVE', 1);
```

`price_cache_outbox` ensures **DB writes and invalidation intent commit atomically**. Notice no foreign key links outbox to `product_price`, because deletion events must remain even if the origin row is physically deleted. Soft deletes preserve version history, or a separate tombstone/generation table can be used when hard deletion is mandatory.

### 3.1. Every Price Change Must Record Both Version and Outbox

Example request changing price to `120000.00` when the client read version 1:

```sql
BEGIN;

WITH changed AS (
    UPDATE product_price
    SET price = 120000.00,
        version = version + 1,
        updated_at = now()
    WHERE tenant_id = 7
      AND product_id = 88
      AND version = 1
    RETURNING tenant_id, product_id, version
)
INSERT INTO price_cache_outbox
    (tenant_id, product_id, db_version, event_type)
SELECT tenant_id, product_id, version, 'PRICE_CHANGED'
FROM changed
RETURNING event_id, db_version;

-- Application must confirm exactly one row inserted into outbox.
-- If no row, UPDATE mismatched version/key: handle conflict.

COMMIT;
```

The `changed` CTE outputs rows only when the DB update actually succeeds; `INSERT ... SELECT` into outbox runs in **the same transaction**. If outbox insertion fails, the transaction must roll back the price update too. If zero rows return, the app must not report success—likely stale version or missing product.

After commit succeeds, authoritative state is `version = 2`, `price = 120000.00`, plus one undelivered event. Workers process events to invalidate cache. If Java loses connection during commit and outcome is unknown, re-query data/request by stable key rather than assuming rollback from a network error.

**Why not simply call `redis.delete(key)` right after `UPDATE`?** If DB commits and the process dies before Redis deletion, the cache stays stale. If deleting before commit and DB rolls back, cache misses needlessly; worse, a reader can reload stale state before the write commits. Outbox durably records emission intent alongside data, though consumers still must handle **at-least-once** delivery and potentially unguaranteed arrival order across architectures.

## 4. Divergence Paths and Race Conditions

### 4.1. Lost Invalidation After Commit

1. Service commits version 2 price to PostgreSQL.
2. Service prepares to delete Redis key, yet process crashes.
3. Redis keeps serving version 1 until TTL expires or repair runs.

**Fix:** outbox/CDC or durable event emission, delivery retries, and reconciliation jobs catching entries living stale longer than permitted. Never overwrite DB from Redis just to make “both match.”

### 4.2. Reader Reloads Stale Data After Invalidation Already Ran

An easily overlooked race:

```mermaid
sequenceDiagram
    participant A as Reader A
    participant DB as PostgreSQL
    participant W as Writer
    participant C as Redis
    A->>C: GET key → miss
    A->>DB: SELECT price version 1
    W->>DB: UPDATE and COMMIT version 2
    W->>C: DEL key
    A->>C: SET key = version 1
    Note over C: Cache holds stale copy despite just being invalidated
```

Combining **cache-aside + post-commit delete** alone gives no absolute guarantee against old entries returning. Mitigate with TTL, retrying outbox, and reconciliation jobs; for stricter needs, implement **fencing/version watermarks** or atomic version comparisons before letting a reader populate cache.

A **version watermark** stored separately in Redis can reject fills with `version < latestCommittedVersion`, yet the watermark itself must update reliably and never disappear prematurely via TTL/eviction. While DB events are in flight, the cache can still be stale; evaluate sync lag and never replace primary reads for strongly consistent actions.

### 4.3. Out-of-Order Events

Transactions emit events for versions 4 and 5. Due to retries/parallel consumers, version 5 may be processed before version 4. If a consumer blindly “updates cache with event payload,” version 4 overwrites version 5.

Safe approaches:

- Prefer **invalidate-only events** when feasible so cache loaders fetch current DB state.
- If updating cache directly from events, enforce **monotonic version** comparisons atomically so only newer versions apply; deletes need tombstones/generations.
- Events must identify `tenant_id`, `product_id`, and version. Never use app timestamps as sole ordering when multiple nodes have independent clocks.
- Events can duplicate; handlers must be idempotent. Mark outbox delivered only after an agreed delivery outcome; crashing between publish and mark still triggers redelivery.

### 4.4. Replica Lag and Mismatched Observation Points

A job reads price from a read replica at version 10 while cache already holds version 11 from primary. If reconciliation treats the replica as instantaneous truth and deletes or overwrites cache, it makes things worse.

For high-consistency checks, read **primary** or verify replicas reached an appropriate watermark/LSN before concluding. Also remember two `SELECT`s under `READ COMMITTED` can observe different commit instants; when scanning millions of rows, document snapshot/lag and report scope explicitly.

### 4.5. Deleting Data Then Reusing Keys

If `product_id = 88` is deleted and recreated, the new version might restart at 1 while an old cache/event still carries version 25. Simple version comparison breaks: **reused IDs** make old records look falsely “newer.”

Use non-reused identifiers, **record generation/incarnation**, or durable tombstones recording final versions to block stale resurrection. Soft deletes with monotonically increasing versions work when aligned with data policies. For security-mandated deletions, TTLs and backups/retention must obey erasure obligations too.

## 5. Reconciliation Flow Without Reversing the Source of Truth

**Goal of reconciliation:** find existing cache entries that no longer match authoritative data within policy scope; then repair cache safely, record evidence, and flag unresolvable discrepancies.

A sequential workflow:

1. **Select scope:** tenant, object type, cached key set, time range, or sample. Missing cache keys are normal; never force-load the entire DB into cache.
2. **Capture observed cache entry:** read key and **full raw value**/version at check time.
3. **Read authoritative DB:** query matching tenant/id on primary or a source with verified freshness. If DB is unavailable, classify `INCONCLUSIVE`.
4. **Canonicalize and compare:** match cache schema, currency, status, generation ID, and version. Separate version mismatches from payload corruption.
5. **Choose repair:** for stale/corrupted entries or missing DB rows, perform **conditional deletion** so newer entries written concurrently by another process are not wiped. Never update DB using cache data.
6. **Controlled reload:** let cache-aside loaders repopulate on next miss, or warm from authoritative source if needed with version/fencing per consistency needs.
7. **Record outcomes and verify:** log `MATCH`, `EVICTED`, `RACED`, `INCONCLUSIVE`, checked counts, error rates, drift duration, and involved versions. Post-repair reads can verify under the same policy.

```mermaid
flowchart TD
    A["Read cache key K"] --> B{"Cache has entry?"}
    B -- "No" --> M["MISS: normal, do not edit DB"]
    B -- "Yes" --> C["Read authoritative DB by tenant + ID"]
    C --> D{"DB read succeeded?"}
    D -- "No" --> U["INCONCLUSIVE: do not infer"]
    D -- "Yes" --> E{"Version + payload match?"}
    E -- "Match" --> F["MATCH"]
    E -- "Mismatch / DB row missing" --> G["CAS: delete if cache still matches observed copy"]
    G --> H{"Deleted?"}
    H -- "Yes" --> I["EVICTED: loader can reload from DB"]
    H -- "No" --> J["RACED: re-read / evaluate later, no blind delete"]
```

**Never rely on total row counts or single aggregate checksums to prove every key is accurate.** Two distinct datasets can share identical counts, and hashes only work when data is canonicalized, properly scoped, and hashed independently. Reconciliation needs key/version-level evidence for critical invariants.

### 5.1. Scanning Many Keys

In Redis, never run `KEYS *` on a large production instance to dump all keys; use `SCAN` with rate limits, cursors, and prefix filters, accepting its semantics over a mutating keyspace. `SCAN` **does not provide an atomic snapshot**; it can return duplicates, miss changing keys, or skip keys expiring mid-scan. Reconcilers must tolerate those traits and run periodically.

To scan the authoritative DB across a stable range, PostgreSQL can paginate via keyset:

```sql
-- Illustrative keyset pagination: substitute appropriate parameters.
SELECT tenant_id, product_id, price, status, version
FROM product_price
WHERE (tenant_id, product_id) > (7, 0)
ORDER BY tenant_id, product_id
LIMIT 500;
```

Use the last row's key as the batch cursor. On continuously changing tables, batches do not share one snapshot; if point-in-time certification is required, intentionally design snapshots/watermarks while weighing long-transaction costs. When running under `READ COMMITTED`, label reports **best-effort per batch**, never claiming a single point-in-time DB snapshot.

## 6. Repairing Cache with Compare-and-Delete Instead of Blind Delete

Suppose a job read cache version 10 and DB version 12. Before the job deletes it, another reader populates cache with version 12. If the job runs unconditional `DEL key`, it wipes the newly accurate entry. This does not corrupt DB, yet causes unnecessary cache misses and DB load.

A cleaner method is **atomic compare-and-delete**: delete only if the Redis key's current value **still equals the exact raw string the job observed**.

Redis supports checking and deleting inside one Lua script:

```lua
-- KEYS[1]: cache key
-- ARGV[1]: exact raw value observed earlier
local current = redis.call('GET', KEYS[1])
if current == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

Returns `1`: observed entry deleted; `0`: key vanished or changed, leaving newer data intact.

**Limitation:** compare-and-delete only guards the race between **reading cache** and **deleting cache**. It does not prove DB stayed unchanged right after the job's read, nor block an old reader from writing stale data after deletion. Stricter freshness still needs version-aware loading, outbox/CDC, and DB fallbacks.

### 6.1. Java Example: Repair Only Redis, Never Write Back to PostgreSQL

Java 17+ example with Spring JDBC, Spring Data Redis, and Jackson. `CachePrice` models the JSON payload from Section 2. Code compares `BigDecimal` numerically and deletes only if the key retains the exact observed raw string:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.RedisScript;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

record DbPrice(BigDecimal price, String status, long version) {}
record CachePrice(BigDecimal price, String status, long version) {}

enum ReconcileOutcome {
    MISS, MATCH, EVICTED, RACED_OR_REMOVED, INCONCLUSIVE
}

@Service
public class PriceCacheReconciler {
    private static final RedisScript<Long> DELETE_IF_UNCHANGED =
        RedisScript.of("""
            local current = redis.call('GET', KEYS[1])
            if current == ARGV[1] then
                return redis.call('DEL', KEYS[1])
            end
            return 0
            """, Long.class);

    private final JdbcTemplate jdbc;
    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;

    public PriceCacheReconciler(
            JdbcTemplate jdbc,
            StringRedisTemplate redis,
            ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.redis = redis;
        this.mapper = mapper;
    }

    public ReconcileOutcome reconcile(long tenantId, long productId) {
        String key = "catalog:price:v1:tenant:" + tenantId
                   + ":product:" + productId;
        String observed = redis.opsForValue().get(key);
        if (observed == null) {
            return ReconcileOutcome.MISS;  // Cache is not required to hold an entry.
        }

        // This datasource must query authoritative primary,
        // never a lagging replica without a watermark.
        List<DbPrice> rows = jdbc.query("""
            SELECT price, status, version
            FROM product_price
            WHERE tenant_id = ? AND product_id = ?
            """,
            (rs, i) -> new DbPrice(
                rs.getBigDecimal("price"),
                rs.getString("status"),
                rs.getLong("version")),
            tenantId, productId);
        DbPrice db = rows.isEmpty() ? null : rows.get(0);

        if (db != null) {
            try {
                CachePrice cached =
                    mapper.readValue(observed, CachePrice.class);

                // If cache version exceeds DB read, investigate
                // source/replica/generation rather than writing back to DB.
                if (cached.version() > db.version()) {
                    return ReconcileOutcome.INCONCLUSIVE;
                }
                if (cached.version() == db.version()
                        && cached.price().compareTo(db.price()) == 0
                        && Objects.equals(cached.status(), db.status())) {
                    return ReconcileOutcome.MATCH;
                }
            } catch (JsonProcessingException | NullPointerException error) {
                // Malformed payloads are treated as entries to invalidate;
                // emit serialization error metric, never alter DB data.
            }
        }

        Long removed = redis.execute(
            DELETE_IF_UNCHANGED, List.of(key), observed);
        return Long.valueOf(1L).equals(removed)
                ? ReconcileOutcome.EVICTED
                : ReconcileOutcome.RACED_OR_REMOVED;
    }
}
```

**Assumptions and notes:**

- The schema has primary key `(tenant_id, product_id)` so `rows` holds at most one row. If no DB row exists, the observed cache entry is marked for invalidation; physical deletes/tombstones need anti-resurrection guards as in Section 4.5.
- `StringRedisTemplate` uses JSON-formatted Redis **string values**. If a project uses Redis hashes or binary serializers, adapt the script and codec to the actual format.
- The script compares **raw bytes/strings** rather than cache version so it will not delete another concurrently updated entry. If the exact same payload was rewritten identically after observation, deleting it still does not corrupt DB; at worst it causes a cache miss.
- Never hold a long database transaction while doing Redis network I/O; this code runs a short read query followed by cache CAS. Hence the result is **best-effort as of read time**, not a cross-system snapshot commitment.
- If DB or Redis reads fail/timeout, callers must classify `INCONCLUSIVE` and retry boundedly; never swallow exceptions and report `MATCH`. Retry loops and full metrics are omitted to keep the algorithm clear.
- `NullPointerException` in the parse branch only illustrates payloads missing fields; in production use explicit schema validation and error codes rather than broad catches as data validation.
- The cache-repair path **contains no `UPDATE product_price` statement**. If source data is found violating internal DB invariants, build a separate authorized source-repair workflow with business evidence—never defaulting to cache values.

### 6.2. When to Reload Immediately?

After `EVICTED`, two choices exist:

1. **Lazy rehydrate:** let the next read request miss and reload from DB; suits less-accessed data.
2. **Controlled warm-up:** reload from DB for hot products with concurrency limits and version checks to prevent overwriting newer entries.

Never reload using the same cache payload just flagged bad. If the cache loader can hit a lagging read replica, verify freshness per contract or query primary; otherwise, a job that just evicted version 10 could reload version 10.

## 7. Transactional Outbox and Handling Duplicate Messages

Outbox links **DB mutations** to **cache notification intent** without requiring distributed transactions across PostgreSQL and Redis.

Flow:

1. Service writes `product_price` and `price_cache_outbox` inside **the same transaction**.
2. Worker picks undelivered outbox rows and emits events / invalidates cache.
3. Worker marks delivered only after agreed transport outcome; dying after send yet before marking means events can **be sent twice**.
4. Idempotent consumer/invalidator uses `tenant_id`, `product_id`, `db_version`; out-of-order events must never overwrite newer versions with older payloads.
5. Periodic reconciliation still catches link failures or cache-aside races that single messages cannot fix.

Example batch queue query:

```sql
BEGIN;

SELECT event_id, tenant_id, product_id, db_version, event_type
FROM price_cache_outbox
WHERE delivered_at IS NULL
ORDER BY event_id
FOR UPDATE SKIP LOCKED
LIMIT 100;

-- Worker processes each event per chosen delivery protocol.
-- After valid delivery outcome, UPDATE delivered_at per event.
-- On failure, ROLLBACK or persist controlled retry state.

COMMIT;
```

This is an **algorithmic skeleton**, not a production worker. Never hold DB transactions/row locks while calling Redis or message brokers with unbounded latency. Production designs typically use **claims/leases and processing states**, lease timeouts, retry/backoff, and moving unprocessable errors to investigation queues. `SKIP LOCKED` keeps workers from colliding on locked rows within a transaction, yet does not by itself guarantee exactly-once processing.

An increasing `event_id` does not necessarily equal observable commit order across overlapping transactions; avoid using outbox IDs alone as business versions. Per-product `db_version` or generation tokens govern old-vs-new arbitration.

## 8. Protecting Business Invariants: Never Decide Transactions from Cache

A price cache can accelerate display, yet if an order must apply the **currently effective price** and prevent expired prices from finalizing, the service must verify information via transactions/business rules in the DB.

Example price-lock operation with optimistic versioning:

```sql
BEGIN;

SELECT price, status, version
FROM product_price
WHERE tenant_id = 7 AND product_id = 88
FOR UPDATE;

-- Verify product ACTIVE, tenant access,
-- and buyer-accepted price/version per policy.
-- Then write order/order_line with the confirmed price
-- inside the same transaction.

COMMIT;
```

**Never** accept a price from Redis and save it straight into an order bypassing authoritative checks. If policy honors a previously shown price (e.g., a 15-minute valid quote), persist **a conditional quote with version and expiration** in a durable store and process orders against that quote. Cache remains a speed aid, never price authority.

Likewise, inventory, balances, credit limits, permissions, and “book a seat at most once” rules must be guarded by constraints/conditional updates/locking inside transactions. Cache may display approximate info, never act as the sole gatekeeper for unbreakable invariants.

## 9. Handling Tricky Edge Cases During Repair

| Situation | Safe Action | Action to Avoid |
| --- | --- | --- |
| Cache stale, DB has newer price | Delete observed entry via CAS, reload from DB on demand. | `UPDATE` DB back to cached price because the two disagree. |
| Cache holds valid data yet TTL expired | Accept cache miss, bounded rehydrate. | Treating miss as proof DB data is corrupt. |
| DB/primary unreadable | Mark `INCONCLUSIVE`, bounded retry, trigger explicit fallback policy. | Using cache to confirm critical write operations. |
| Replica lags cache by one version | Wait on watermark/read primary, check event order. | Overwriting newer cache version with older replica query. |
| Outbox event arrives late or duplicated | Idempotent invalidation or version check before applying. | Unconditionally writing stale event payloads. |
| Product deleted | Use soft delete/tombstone/generation to block stale resurrection. | Deleting key once assuming no slow readers exist. |
| Product changes tenant/cache identifier | Invalidate both old and new keys with metadata-rich events, check auth. | Cross-tenant cache reads because only `product_id` was used. |
| Serializer or cache schema migration drift | Version cache schemas, provide compatible readers or wipe & reload. | Force-casting old payloads and treating them as authoritative. |

### 9.1. Cache Stampede and Load Limiting During Repair

Deleting many keys simultaneously can send thousands of requests straight to the DB (*cache stampede*). Apply rate limits, selective warming, request coalescing/single-flight, TTL jitter, or stale-while-revalidate **strictly on APIs permitting staleness**.

When latest reads are mandatory for business decisions, never use stale-while-revalidate as an ad-hoc exception. Separate approximate display endpoints from transactional confirmation/write endpoints; that is part of consistency-contract design.

### 9.2. Personal Data and Access Rights

Keys must include sufficient tenant/user scope; sensitive data should be minimized or encrypted per policy, use proper TTL/retention, and check authorization before serving. Never run `KEYS *` or log PII-bearing payloads into reconciliation logs. A cache holding data whose access was revoked must never let an API skip authorization checks just because the entry exists.

## 10. Measuring and Operating Reconciliation

A reconciliation system must measure **duration and scope of divergence**, not merely count key deletions:

| Metric | Meaning and Notes |
| --- | --- |
| `cache_hit_ratio` / `cache_miss_ratio` | Cache efficiency; high hits never prove data accuracy. |
| `reconcile_checked_total` | Keys actually verified; distinguish full scans, sampling, and event-driven checks. |
| `reconcile_mismatch_total` | Keys with version/payload drift per defined criteria. |
| `reconcile_inconclusive_total` | Cases where DB/Redis were unreadable or lacked freshness. |
| `reconcile_evicted_total` / `reconcile_raced_total` | Observed entries deleted vs. changed mid-repair. |
| `outbox_oldest_pending_age` | Age of oldest undelivered event; early sign of stale-cache risk. |
| `cache_staleness_seconds` | Estimated lag from source commit until cache reflects new copy, measured against reliable source data. |
| `db_load_during_repair` | DB CPU/IO, connections, lock waits, and queries during reconciliation/warming. |

Set **freshness SLOs** per use case—for example, display prices may lag within a defined window while checkout always verifies DB. Metrics must track latency distributions (not just averages), outbox backlogs, and inconclusive counts.

Reconcilers must not automatically “turn alerts green” by wiping every key when DB times out: that neither proves prices correct nor protects the DB from stampeding upon recovery. Pause/throttle when widespread errors or authoritative-source degradation appear.

## 11. Essential Concurrency and Failure Tests

Key test scenarios:

| Scenario | How to Simulate | What Must Hold |
| --- | --- | --- |
| Lost invalidation after commit | Commit DB, stop worker right before Redis delete | Outbox keeps event for retry; reconciliation catches stale cache. |
| Reader reloads old version after delete | Pause reader after DB `SELECT` version 1; writer commits version 2 and invalidates; reader `SET`s version 1 | Test exposes race; version/fencing or reconciler/TTL handles per SLO. |
| Repair job deletes while reader loaded newer copy | Read cache version 1; swap cache to version 2; run compare-and-delete with version 1 raw value | Must not delete version 2. |
| Event version 5 arrives before event version 4 | Reorder event delivery | Must not overwrite version 5 with version 4 payload. |
| Cache errors while DB healthy | Disconnect Redis during reads | Explicit fallback policy; business transactions still verify against DB. |
| Primary DB unreadable | Cut connection during reconciliation | `INCONCLUSIVE`, never write DB from cache, never report PASS. |
| Soft delete product | Mark `DELETED` and bump version | Must stop serving `ACTIVE` from stale cache past freshness bound. |
| Same product ID across two tenants | Write different prices for two tenants | Cache keys and queries never mix tenants or leak cross-tenant data. |
| Cache schema changes v1 → v2 | Deploy new cache version alongside old | Separate namespaces/codecs; unreadable payloads handled safely. |
| Repeated scan or expiring keys | Scan Redis repeatedly while keys vanish mid-scan | No false error alerts, no deleting/overwriting newer values. |

**Test steps must synchronize execution timing** (barriers/hooks/test proxies) to reproduce races. Launching two threads “roughly together” does not prove CAS or cache-aside safety.

## 12. Hands-On Exercise: Product Price Changed Yet Cache Did Not

**Context:** PostgreSQL has product 88 for tenant 7 at `120000.00`, version 12. Redis still holds `100000.00`, version 10. Two Java services serve reads concurrently; an outbox worker can redeliver events.

**Implementation requirements:**

1. Create `product_price` and `price_cache_outbox` schemas. Keep unique key `(tenant_id, product_id)` and increment version on price or status mutations.
2. Write the price-change service in a single transaction, writing an outbox event together. If outbox insert fails, never commit the price change.
3. Write cache-aside reads: try Redis; on miss, read authoritative DB and cache with TTL. Document the limitation when a reader already read an older version before writer commit.
4. Write a reconciliation job reading cached payloads, checking DB, and running Lua compare-and-delete; **zero `UPDATE` statements on `product_price` inside the job**.
5. Construct a concurrent schedule: job reads cache version 10, reader fills version 12, job executes CAS delete. Verify the new entry is not deleted.
6. Simulate event version 12 arriving before version 11; verify the consumer does not overwrite version 12 with version 11 payload.
7. Simulate unavailable DB while Redis holds a stale entry; force reconciliation to report `INCONCLUSIVE` rather than altering DB from cache.
8. Test soft deletes and new cache schemas, adding metrics for stale age, outbox backlog, and failed reconciliations.

**Expected Results Table**

| Situation | Outcome |
| --- | --- |
| DB version 12, cache version 10 | Observed cache entry deleted or reloaded from DB; DB price untouched. |
| Cache miss | Not reported as divergence by default; lazy load from DB permitted. |
| Cache upgraded to version 12 before job deletes version 10 | CAS leaves newer value intact. |
| DB read times out | `INCONCLUSIVE`; never use cache to repair DB. |
| Outbox event sent twice | Idempotent consumer, never overwrites newer data with older data. |
| Same `product_id` across two tenants | Keys and data never intersect. |
| Soft delete and reload | Never revives stale `ACTIVE` state from slow readers once freshness policy is enforced. |

**Self-Check Questions**

1. Why, upon seeing Redis at `100,000` and PostgreSQL at `120,000`, must you never default to updating DB from cache?
2. How does a cache miss differ from a stale cache? Why should reconciliation avoid initializing every missing key?
3. A reader reads DB version 1 and pauses, writer commits version 2 and deletes cache; what happens if the reader then executes `SET` version 1?
4. Which race does Lua compare-and-delete protect against? Which race does it **not** protect against?
5. Why can an event be redelivered even after a worker successfully ran Redis delete?
6. When cache shows version 13 while DB reads version 12, what factors must be checked before drawing conclusions?
7. Why can deleting a product and reusing the same ID break version checks?
8. Should order finalization completely trust cached prices? If honoring an earlier quote is allowed, where must that rule be protected?
9. When running `SCAN` on Redis under heavy writes, why cannot the returned key list be treated as a snapshot?
10. Which metrics should be monitored to catch prolonged cache staleness or reconciliation jobs overloading PostgreSQL?

## Takeaways

**Cache is derived data, not an authoritative source.** Reconciliation starts by identifying the truth owner, picking the right scope and observation point, comparing both versions and payloads, and **repairing only the cache** when proven stale or corrupted. When the DB is authoritative, never write cache back to DB and never use cache as the sole safeguard for business invariants.

In Java, combine transactions for data changes and outboxes, cache-aside with explicit staleness bounds, atomic compare-and-delete to avoid wiping fresh entries, and periodic reconciliation/monitoring. Whenever the authoritative source cannot be read or version order cannot be determined, report **inconclusive** instead of assuming the cache is right. Designed this way, caching boosts performance without seizing authority over data correctness.
