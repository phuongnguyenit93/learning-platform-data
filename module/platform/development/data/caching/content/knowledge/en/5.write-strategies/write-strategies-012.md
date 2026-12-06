# Designing Reconciliation Mechanisms When Source and Cache Diverge

> **Chapter:** Write Strategies  
> **Module:** DATA_CACHING  
> **Purpose:** Build processes to detect, classify, and repair divergence between authoritative data sources and cache tiers, ensuring latency and load gains never trade away data accuracy or freshness.

## Learning Objectives

After this lesson, you will be able to:

1. Describe forms of **data divergence** between database and cache: stale cache, missing cache, extraneous cache, version mismatch, wrong tenant scope, or semantically non-equivalent values.
2. Distinguish **divergence detection** via change events, read-time checks, sampling, or periodic reconciliation scans.
3. Design a reconciliation mechanism with a **clear source of truth**, version identification, safe repair algorithms, load limits, and recoverability.
4. Explain why merely deleting cache or rewriting values is insufficient to prevent old data from returning under concurrent requests.
5. Apply principles across **Redis, Caffeine, and Spring Cache**, while monitoring consistency, repair time, and operational cost.

## 1. What Is Cache Reconciliation and Why Is It Needed?

Suppose a system stores product names in PostgreSQL and keeps copies in Redis for faster API reads. An admin renames a product, the PostgreSQL transaction commits successfully, yet the Redis update command times out. Subsequent requests still receive the old name.

**Reconciliation** is the process of determining whether the state a cache serves conforms to the **state recognized by the data source** and the freshness contract; if not, the system performs a controlled action to return the cache to a valid state.

Reconciliation does not always mean “overwriting Redis with the DB value”. Sometimes the right action is:

- **Invalidate** an old entry and let the next read reload it.
- **Refresh** the entry with a new version from the source.
- **Ignore** because current divergence still lies within the allowed stale window.
- **Quarantine or bypass cache** when value safety cannot be proven.
- **Investigate key/permission scoping bugs**, rather than patching isolated records.

Within DATA_CACHING, reconciliation complements cache keys, TTL, eviction, invalidation, and write strategies. It becomes vital when caches are distributed, replicated, or when changes traverse multiple independent systems.

### Concepts to Align On

| Concept | Meaning |
| --- | --- |
| **Authoritative source** (source of truth) | Where valid business state is decided; typically the primary database/transaction |
| **Cached copy** | Copy, projection, or derived result that can be reloaded |
| **Freshness** | Time gap from a source change until the system serves a matching copy |
| **Divergence** | Cache differs from source under the evaluated criteria |
| **Consistency contract** | Explicit promise: who reads which version, max allowed staleness, on which operations |
| **Reconciliation** | Detecting, deciding, and handling divergence per contract |
| **Repair** | Action fixing an affected entry or group of entries |

**Not every cache miss is an error.** Expired or evicted entries can be normal behavior. Only when the system expects the cache to hold a value yet finds it missing do we classify it as a *missing entry needing investigation or re-warming*. Conversely, a cache hit does not guarantee accurate data.

## 2. Defining Exactly What “Divergence” Means

Suppose the source returns a record:

```json
{
  "tenantId": "t-42",
  "productId": "p-17",
  "revision": 28,
  "name": "Wooden desk"
}
```

The cache can exhibit various states:

| State in Cache | Interpretation | Usually Appropriate Action |
| --- | --- | --- |
| Copy at same revision 28, equivalent content | Valid per comparison criteria | Keep entry |
| Copy at revision 27, source is 28 | Stale cache | Invalidate or refresh, depending on requirements |
| No key | Cache miss/eviction/TTL | Usually let read-through/load handle; do not assume error |
| Revision 29 while source is 28 | Anomalous state—possibly wrong snapshot comparison, version reset, or ordering bug | Investigate; avoid blind overwrite with 28 |
| Revision 28 yet differing payload | Possible serialization, projection, or inconsistent-data bug | Compare against canonical schema and verify |
| Key belonging to another tenant | Key-construction or authorization bug, data-leak risk | Stop serving entry, isolate scope, fix root cause |
| Still “not found” after new record created | Stale negative cache | Invalidate/increment version of negative marker |
| Entry remains after source deletion | Stale delete or old loader wrote back | Invalidate or write versioned tombstone |

A cache may store a **projection** (DTO, JSON) rather than an identical DB row. Reconciliation criteria must then be defined over the **results the API is allowed to return**, rather than mechanically comparing raw DB bytes with cache bytes.

For example, the source has an internal admin column `updated_at` omitted from cache; omitting it does not make the cache wrong. Conversely, omitting `tenantId` or a price-determining field makes the cache wrong even if most fields match.

## 3. Start with a Correctness and Freshness Contract

Before writing a reconciliation job, answer:

1. **Which source is authoritative?** Transactional database, published snapshot, upstream service, or event stream?
2. **What is the reconciliation unit?** A record by ID, a tenant/locale list, a rule set, or a versioned computation result?
3. **Which change point is recognized?** Successful transaction commit, snapshot publication, or upstream revision confirmation?
4. **Acceptable latency?** Post-commit, how long may old copies remain visible?
5. **Consequence of wrong data?** Merely a wrong display label or impact on pricing, stock, permissions, or payments?
6. **What if the source cannot be checked?** Keep serving stale within bounds, skip cache, return error, or enter read-only mode?

Three commitment examples:

| Data | Example Contract | Reconciliation Direction |
| --- | --- | --- |
| UI label catalog | Stale up to 5 minutes post-commit | TTL combined with sampled audits and repairs |
| Pricing rules | All new calculations must see new rules within 5 seconds | Event-driven invalidation/versioning, lag tracking, block expired versions |
| Payment limits | Decisions must never rely on wrong cached copies | Authoritative read/write with transactional controls; cache display-only |

A job running every 10 minutes **cannot by itself satisfy** a 5-second contract. Periodic jobs act as a safety net for dropped events, while the primary update path must fulfill short freshness bounds.

## 4. Root Causes of Divergence

Divergence arises for many reasons even when each component appears “healthy” individually:

- **Partial dual-write failure:** DB commits then Redis update fails, or cache updates before DB then transaction rolls back.
- **Lost/delayed change notifications:** process dies after DB commit; message broker lags, consumer errors, or events get dropped.
- **Out-of-order events:** revision 29 processed before revision 28; old copy overwrites new copy.
- **Slow stale loader:** cache miss reads revision 28; meanwhile DB commits revision 29; loader writes revision 28 right after cache was repaired.
- **Multi-tier caching:** Redis L2 is fresh while Caffeine L1 on one replica retains an old copy.
- **Schema/logic changes:** DTO from an older app version remains in cache; algorithm or feature-flag change alters results.
- **Bad keys:** missing tenant/locale/permissions, ambiguous encoding, or namespace collisions across groups.
- **Deletions:** cache retains payload after DELETE; negative cache still reports “not found” after INSERT.
- **External sources:** upstream mutates data without notifying all app write paths.
- **Clocks and TTL:** expiry and app clocks differ; some layers allow stale fallback past intended windows.

```mermaid
flowchart TD
    A["Data source changes"] --> B["DB commit / snapshot published"]
    B --> C{"Change notification reaches everywhere?"}
    C -- "Yes" --> D["Invalidation / version update"]
    C -- "No or delayed" --> E["Cache may diverge"]
    D --> F{"Can stale loader or writer overwrite?"}
    F -- "Yes" --> E
    F -- "No" --> G["Cache in valid state"]
    E --> H["Detect divergence"]
    H --> I["Conditional reconciliation"]
    I --> G
```

TTL bounds an entry's lifetime, yet cannot fix bad keys, ensure instant visibility of updates, or prevent all races. Reconciliation must work alongside key design, invalidation, and version management.

## 5. Metadata Needed for Safe Reconciliation

If cache stores only raw payload, comparing against the DB may require reading and recomputing everything. Whenever possible, attach explicit metadata, for example:

```json
{
  "schemaVersion": 3,
  "tenantId": "t-42",
  "entityId": "p-17",
  "sourceRevision": 28,
  "projectionVersion": "product-detail-v3",
  "payload": {
    "name": "Wooden desk",
    "description": "..."
  }
}
```

Field meanings:

- `sourceRevision` is a revision/sequence issued or recognized by the **authoritative source**, typically monotonic per entity.
- `schemaVersion` and `projectionVersion` specify how the stored value is interpreted. When DTO-building logic changes, old-version entries must be handled.
- `tenantId/entityId` catch miscomputed keys; they do not replace authorization checks.
- `payload` is the read-serving copy. A checksum of its **canonical representation** can be attached when payload comparisons are costly.

**Never use each server's wall clock as a “revision” without reliable rules.** Clocks drift across hosts or events arrive late. A DB `updatedAt` also is not inherently monotonic under concurrent writes or re-imports. Without clean revisions, pick a different comparison strategy and document its limits explicitly.

A **per-entity** revision is insufficient when comparing multi-table aggregations. Category listings may require a snapshot version, tenant generation, or a vector of dependent revisions. An app-assigned single revision can hide changes in joined tables.

## 6. Ways to Detect Cache Divergence

No single detector fits every workload and correctness tier.

### 6.1. Event-Driven Detection

When the source commits a change, an event carries the entity identifier and revision. Consumers compute affected keys and invalidate or refresh them.

```text
Database transaction
  -> commit record + outbox event
  -> event publisher
  -> consumer
  -> invalidate / repair affected cache keys
```

**Strength:** reacts near real time without scanning the entire cache periodically.

**Limit:** every write path must emit events; deliveries can duplicate, lag, or arrive out of order. With an outbox, saving events and business data in one transaction avoids losing emission intent on post-commit crashes, yet consumers still handle idempotent replay and lag.

### 6.2. Read-Time Checks (Read Validation / Read Repair)

On select requests or when divergence is suspected, the app reads the revision from the source and compares against cache before returning. If cache is stale, invalidate/refresh.

- Useful for data demanding tight freshness or after suspected sync loss.
- Incurs source read cost inside the request path; checking every read forfeits most source-offload benefits.
- **Read repair fixes only keys that are read**, missing unrequested keys.

When strict correctness is mandatory, the read path may need to **bypass cache completely** or verify revisions against the source every time. That is a business-guarantee choice, not a free cache optimization.

### 6.3. Shadow Comparison (Sampling)

Sample a small fraction of cache hits, also read the source in a monitoring branch, and compare.

- Quantifies mismatch rate per data group/tenant or version.
- Avoids multiplying source load on **every** request.
- Exhibits sampling bias: unread keys, cold keys, or low-traffic tenants may be skipped.
- Must cap total shadow reads to avoid hurting the DB during traffic spikes.

For fair comparison, record the source's **timestamp and revision**. If the source changed between the cache reply and the shadow read, a “difference” may reflect valid brief lag.

### 6.4. Periodic Batch Reconciliation (Scheduled Audit)

A job pages through keys, entities, or snapshots; compares with the source, repairs mismatches, and checkpoints progress to resume cleanly.

- Works well as a safety net for dropped events, silent drift, or external writers.
- Requires batch sizing, rate limits, concurrency caps, retries, and per-tenant fairness.
- Scanning DB and Redis concurrently **does not yield a single atomic snapshot**. If data mutates mid-scan, use race-safe algorithms or re-verify.

**Note:** Redis `SCAN` iterates key space incrementally without being a point-in-time snapshot; it can return duplicates or miss keys modified mid-scan. Never treat a Redis scan as sole proof that “all source data was checked”. Scanning the source table with controlled cursors/revisions usually suits structured data better.

### 6.5. Anomaly Signal Monitoring

Metrics such as sudden cache miss spikes, pending event counts, Redis errors, sampled mismatches, slow TTL refreshes, or stale responses served to users **flag suspicion**. They do not replace comparing source state against cache state.

| Detection Method | Detection Speed | Cost | Common Blind Spots |
| --- | --- | --- | --- |
| Event-driven | Near real time when pipeline healthy | Proportional to changes | Dropped events, consumer failures, wrong key scope |
| Read validation | Whenever key is read and checked | Adds source reads | Unaccessed keys |
| Sampling | Per sample rate | Configurable cap | Biased toward hot keys |
| Periodic audit | Per schedule/batch | Can be high on full scans | Slow detection, non-simultaneous snapshot |
| Metric/anomaly | Per metric pipeline | Usually low | Indicates symptoms only; does not prove divergence |

## 7. Choosing the Repair Action: Delete, Refresh, Version, or Isolate

Once divergence is confirmed, overwriting cache with a new value is not always the best step.

### Invalidate Then Reload on Read

For an old key, delete the entry so the next request loads fresh source data. Easy to implement and frees repair jobs from constructing complex DTOs.

**Conditions:** invalidation must reach all related keys/tiers; stale loaders must not re-insert expired copies. For hot data, concurrent misses can cause a cache stampede.

### Refresh with New Value

The job reads authoritative data, builds the projection, and publishes the fresh cache copy. Avoids cold misses post-repair, fitting hot keys.

**Conditions:** the read snapshot must still be current when published; publish must check revision/generation appropriately. If the job reads revision 28 while a writer commits 29, it must never overwrite 29 with 28.

### Versioned Keys / Generation Switch

Store results under versioned keys:

```text
catalog:{tenantId}:{locale}:revision-28
catalog:{tenantId}:{locale}:revision-29
```

Readers obtain the **current version** via a reliable mechanism and fetch the matching key. Old entries expire/evict naturally; readers must never keep using old versions past freshness limits.

This avoids two revisions colliding on the same slot, at the cost of extra keys and lifecycle management. Crucially, if the “current version” pointer itself is cached inaccurately, versioned keys alone do not guarantee consistency.

### Bypass / Quarantine Cache on Anomalies

When mismatches impact pricing, access permissions, or critical correctness, route affected keys straight to the authoritative source, temporarily disable caching, or return errors per contract. Cap DB load in fallback mode and define explicit exit criteria.

## 8. Safe Per-Record Reconciliation Workflow

Suppose the source is PostgreSQL, cache is Redis, and each product carries a DB-monotonic revision. A reconciliation worker can follow this conceptual flow:

1. **Select scope:** tenant, entity ID, projection version, and dependent key list; verify worker permissions.
2. **Read source:** fetch current data and DB-committed revision.
3. **Read cache:** fetch payload and metadata, distinguishing normal cache misses from corrupt/mismatched entries.
4. **Semantic comparison:** check tenant, entity ID, schema/projection version, source revision, and critical fields.
5. **Decide:** keep if valid; invalidate if cache is stale; refresh if warming is needed; quarantine and alert if scope/permissions mismatch.
6. **Conditional write:** prevent lower versions from overwriting higher versions; use atomic cache operations and also protect cache-loader paths.
7. **Verify result:** re-read or sample-check per risk tier; record outcome/attempts as metrics and audit logs free of sensitive payloads.
8. **Retry or escalate:** if source/cache is unreachable, store idempotent work with backoff; never mark repaired without evidence.

```mermaid
flowchart TD
    A["Receive event / pick audit key"] --> B["Read revision + projection from source"]
    B --> C{"Source read succeeded?"}
    C -- "No" --> X["Bounded retry / alert; do not guess values"]
    C -- "Yes" --> D["Read cache metadata"]
    D --> E{"Cache matches identity + schema + valid revision?"}
    E -- "Yes" --> F["Keep intact; record reconciled"]
    E -- "No" --> G{"Divergence kind?"}
    G -- "Stale or missing" --> H["Version-guarded invalidate / refresh"]
    G -- "Wrong tenant, anomalous payload" --> I["Quarantine, alert, investigate"]
    H --> J["Re-verify / track lag"]
    I --> J
    J --> K["Finish with explicit status"]
```

Adapt to context: if a key is missing from normal eviction, re-populating immediately is unnecessary; if data was deleted, repair may write a versioned tombstone or delete and prevent stale reappearance.

## 9. Critical Race: Reconciliation Can Re-Corrupt Data

A subtle failure:

```mermaid
sequenceDiagram
    participant Job as Reconcile job
    participant DB as Database
    participant Writer as Writer
    participant Cache as Cache
    Job->>DB: Read product revision 41
    DB-->>Job: Payload revision 41
    Writer->>DB: Commit revision 42
    Writer->>Cache: Publish revision 42
    Cache-->>Writer: OK
    Job->>Cache: Put revision 41 (arrives late)
    Note over Cache: If blind put, cache regresses to revision 41
```

**Never use an unconditional “read DB → SET Redis” pattern** under concurrent writers or loaders. Enforce one or more consistency barriers:

- **Atomic version comparison:** permit writes only when revision is higher (or equal with equivalent content) than current entry, inside one atomic Redis operation.
- **Versioned keys:** each revision gets its own slot; readers follow source-confirmed revisions.
- **Generation/fencing tokens:** load/repair jobs may publish only while belonging to a valid generation.
- **Pre-publish source re-check:** helpful, yet standalone checks still race after the check read; never rely on it alone for strong guarantees.
- **Protect every cache write path:** writers, read-through loaders, scheduled refreshes, repair workers, and event consumers must all follow the same rule.

### When the Cache Key Is Currently Empty

Even “write only if revision is no older than current entry” has a gap:

1. Revision 42 entry gets evicted; cache is now empty.
2. Very old event revision 41 arrives.
3. Comparing against an empty slot permits writing revision 41.
4. Readers can receive the old copy.

To close this, keep a **trusted revision fence surviving eviction**, or have consumers query current source revision before materializing; also guard the read path against serving stale revisions past freshness bounds. A short-TTL tombstone/version marker is not an absolute barrier after it expires.

### Record Deletion and Recreation by Old Loaders

On DELETE, the deletion revision should also be recognized. Deleting the Redis key without retaining deletion version metadata lets a loader that read pre-DELETE put the deleted record back. Versioned tombstones, generation checks, and read-loader coordination limit or eliminate this race.

Reconciliation must put **correctness first**; a repair succeeds only when it opens no path for old data to return.

## 10. Pseudocode: State-Controlled Reconciler

The following is algorithmic illustration, not a ready-made library. Interfaces like `SourceRepository` and `VersionedCache` must be implemented by the application under verified correctness rules.

```java
public enum RepairOutcome {
    MATCHED,
    CACHE_MISSING,
    INVALIDATED,
    REFRESHED,
    SOURCE_UNAVAILABLE,
    IDENTITY_MISMATCH,
    RETRY_REQUIRED
}

public RepairOutcome reconcile(ProductKey key) {
    // Read a versioned snapshot from the authoritative source.
    SourceSnapshot source;
    try {
        source = sourceRepository.loadCurrent(key);
    } catch (TemporarySourceException e) {
        return RepairOutcome.SOURCE_UNAVAILABLE;
    }

    CacheEnvelope current = cache.peek(key);

    if (current == null) {
        // Possibly TTL/eviction; do not treat as data corruption by default.
        return RepairOutcome.CACHE_MISSING;
    }

    if (!current.keyIdentityMatches(key)) {
        // Never serve or blindly overwrite potential cross-tenant data.
        alertIdentityMismatch(key);
        return RepairOutcome.IDENTITY_MISMATCH;
    }

    if (current.isEquivalentTo(source)) {
        return RepairOutcome.MATCHED;
    }

    // Method must atomically delete ONLY if the CURRENT entry still has
    // the exact identity/version just observed; never delete a newer
    // revision just published by another writer.
    boolean removed = cache.invalidateIfSameEntry(key, current);

    return removed ? RepairOutcome.INVALIDATED
                   : RepairOutcome.RETRY_REQUIRED;
}
```

**Assumptions to implement explicitly:**

- `SourceSnapshot` can represent **deleted records** too, with an appropriate delete revision. Never use ambiguous `null` to conflate “source error”, “not found”, and “unauthorized”.
- `isEquivalentTo(...)` must compare semantically: schema, tenant, projection, revision, and business fields; never raw bytes containing irrelevant metadata.
- `invalidateIfSameEntry` must be **atomic** with its comparison. In Redis, implement via server-side atomic operations; separate `GET → compare → DEL` races. In Caffeine, apply compare-and-remove matching the cache API.
- The example deliberately **invalidates** rather than publishing the source payload just read; that avoids one race class without replacing version fences on **read-through load paths**.
- Production use requires retry/backoff, timeouts, exception classification, metrics, idempotency, and deadlines.

If choosing refresh instead, publishing APIs need stronger conditions than `cache.put`, and empty-cache reappearance risks must still be guarded as analyzed above.

## 11. Redis: Atomic Operations Prevent Deleting New Copies by Mistake

Suppose Redis stores cache envelopes in hashes with fields `revision` and `payload`. To delete *only if* the entry remains at the observed stale revision, a simple Lua script helps:

```lua
-- KEYS[1]: specific cache key, computed and tenant-checked by application
-- ARGV[1]: revision of stale entry just read
local current = redis.call("HGET", KEYS[1], "revision")

if current == false then
    return 0 -- key already gone: nothing to delete
end

if current == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end

return 0 -- someone changed the entry: do not delete newer copy
```

Server-side execution keeps **check-then-delete** atomic for this key. In Redis Cluster, multi-key scripts must obey hash-slot rules; the script above touches one key.

**Limitations of the example:**

- Comparing `revision` alone can be insufficient if two projection types or generations share revisions; separate namespaces or verify identity/content tokens per actual design.
- This script does not solve DB–Redis dual-writes, prevent old loaders from refilling after deletion, or ensure all Caffeine L1s invalidated.
- If cache values are not Redis hashes (e.g., JSON/binary strings), use a compatible operation interface; `HGET` does not apply to string keys.
- You can use an entry identifier (etag/version token) representing the exact observed copy instead of comparing full payloads; define token issuance cleanly without accidental reuse.

For bulk repairs, prefer bounded-complexity commands, small batches, and rate limits. Never run `KEYS *` in production to “reconcile the whole system”; even `SCAN` requires load throttling and understanding that it is not an immutable snapshot.

## 12. Caffeine L1 and Redis L2: Where Must Reconciliation Happen?

A multi-tier architecture:

```text
API instance A --------> Caffeine L1 (A) ----\
API instance B --------> Caffeine L1 (B) -----+--> Redis L2 --> DB
API instance C --------> Caffeine L1 (C) ----/
```

Redis may already be accurate while Caffeine on instance B retains a stale copy. If reconciliation checks only Redis against DB, both can look “clean” while users still get stale data from B.

**Viable mechanisms:**

1. When source changes, send versioned invalidation events to **every** instance holding L1.
2. Each instance processes events idempotently, preventing old events from overwriting newer versions; keep appropriate TTLs as a defense layer.
3. If an instance misses events due to disconnect, on recovery it **resyncs generation/version** or flushes potentially stale scopes.
4. Reconciliation should measure state observed from each tier, or at least *stale served* on request paths rather than Redis state alone.
5. When tight freshness is needed without reliable L1 guarantees, bypass L1 for those data groups or verify versions before reading.

Note that “broadcast invalidate sent” does not mean every instance received it. The freshness contract must define how slow/offline instances are handled while users can still route requests to them.

Spring Cache offers `@Cacheable`, `@CacheEvict`, `@CachePut`, or `CacheManager`, yet these abstractions **do not by default** implement outboxes, revision fencing, multi-tier reconciliation, or cross-instance event broadcasting. Build those capabilities in the appropriate service/provider layer.

## 13. Reconciling Aggregations and Computed Results

An entry may represent a computed result:

```text
shipping-estimate:{tenant}:{zone}:{packages}:{rulesVersion}
```

The result depends on `rulesVersion`. If rule v17 is an immutable snapshot and the algorithm has not changed, v17 entries may still be valid **for v17** even after the system moves to v18. Reconciliation should verify which version active requests use, rather than flagging every v17 entry as corrupt and wiping it immediately.

For aggregate query caches—such as “active products by tenant/locale”—state can change when:

- A product is added/deleted.
- Publication status changes.
- Name or translation changes.
- Visibility permissions change.
- Filtering/sorting logic or projection schema changes.

Hence you need a **dependency map**: which events affect which keys, and which global version or snapshot accurately represents the result. Checking one record's revision is insufficient.

### When Are Checksums Useful?

Computing a checksum from source and cache over the same **canonical representation** quickly detects differing payloads. However:

- Data types, field ordering, number formatting, Unicode normalization, and nulls must match consistently.
- Matching checksums provide probabilistic evidence per algorithm strength, not an absolute proof.
- Payload hashes do not verify tenant, access permissions, or revision if excluded from the hashed scope.
- For high-impact reconciliation, compare revisions or explicit identities/semantics directly per design.

## 14. Designing High-Load Periodic Reconciliation Jobs

Never run an unbounded loop reading the entire DB and Redis in one pass. An operable job needs structure:

| Component | Design Approach |
| --- | --- |
| **Entity enumeration source** | Indexed DB or snapshot feed with clear cursor/partitioning |
| **Checkpointing** | Persist tenant, partition, cursor, processed snapshot/generation |
| **Batching** | Moderate page sizes; avoid long-lived transactions |
| **Throttling** | Cap DB/cache QPS, worker count, bytes/sec |
| **Retries** | Exponential backoff with jitter for transient errors; retry cap |
| **Idempotency** | Re-running same key/event never corrupts source or rewrites old copies |
| **Monitoring** | Count scanned/mismatched/repaired/failed and backlog age |
| **Pause/resume** | Checkpoints and safe cancellation to avoid restarting from zero |
| **Permissions/privacy** | Keep sensitive payloads out of metric labels and broad logs |
| **Scalability** | Shard by tenant or ID range while protecting hot shards |

### Snapshots and Scan Races

If a job scans via ID cursor while the DB receives continuous writes, one page may be checked before a record updates and another after. That result **is not a consistent snapshot** unless the DB provides one and the algorithm uses it properly.

Two paths:

- Use a **consistent snapshot/version** or DB-guaranteed read point if cost is acceptable.
- Accept best-effort scanning using per-entity revisions, conditional comparisons, and letting the next pass catch remaining drift.

For very short freshness targets, scheduled scans should only supplement as monitoring/repair; event-driven invalidation or version-aware read paths remain primary.

### Weighted Reconciliation Priority

To reduce load, prioritize:

- Keys with recent writes lacking cache-update confirmation.
- Hot keys affecting high request volumes.
- Data groups with strict freshness mandates.
- Keys flagged mismatched during sampling.
- Tenants recovering from event-delivery outages.

Still avoid checking *only* hot keys: a cold key holding wrong authorization-related data can still pose danger the moment it is accessed again.

## 15. When Data Is Deleted or Absent

Reconciliation using merely “DB returns null → delete Redis” can be insufficient. Distinguish:

- **DB lacks record because it was deleted:** may have a delete revision/tombstone.
- **DB returns nothing because caller lacks permission:** authorization failure, not non-existence.
- **DB error/timeout:** insufficient evidence to delete cache or conclude deletion.
- **Negative cache:** entry caching “record absent” with TTL. If a new record is created, the negative entry must be invalidated/updated.

For instance, a delete event at revision 30 can arrive before a replayed update event at revision 29. Simply calling `DEL` without a generation/version marker allows event 29 to repopulate the deleted payload.

Solutions include versioned tombstones, versioned namespaces, and pre-publish checks against current source state. Tombstones have lifecycles too: once a tombstone expires, **a very late old event** can still cause resurrection without other publish guards.

## 16. Reliability: Events, Retries, and What “Repaired” Means

A practical reconciliation system should use explicit job states:

```text
DETECTED
  -> QUEUED
  -> CHECKING_SOURCE
  -> REPAIRING
  -> VERIFYING
  -> RESOLVED / RETRY_PENDING / ESCALATED
```

Never increment “repair success” merely because a `DEL` or `SET` command was sent. Success has distinct levels:

1. **Command acknowledged by cache:** operation on the specific key/tier succeeded.
2. **Entry matches on re-check:** metadata/revision is accurate at the inspected tier.
3. **Read-serving contract satisfied:** all tiers and request paths sit within required freshness/consistency.

Level 1 does not imply level 3. Document exact success criteria in dashboards and runbooks.

### Event Delivery Guarantees

Transactional outboxes typically produce **at-least-once** delivery when configured with retries. Consumers must therefore:

- Deduplicate events by ID/revision.
- Prevent regression when events arrive out of order.
- Discard stale events or fetch current revision from source.
- Route unrecoverable messages to dead-letter/quarantine.
- Track event lag, retry counts, oldest event age, and checkpoints.
- Support safe replay after consumer fixes.

An event carrying only “new data snapshot at creation time” may already be stale by replay time; if using events to refresh cache, guard against stale publishes.

## 17. Monitoring, SLOs, and Alerting

Without metrics, reconciliation cannot tell whether cache is drifting or misses are merely normal.

| Suggested Metric | Interpretation | Notes |
| --- | --- | --- |
| `cache_reconcile_checked_total` | Entries/snapshots checked | Tag by cache name, data group |
| `cache_reconcile_mismatch_total` | Mismatches by type | Never put raw keys/PII in labels |
| `cache_reconcile_repaired_total` | Repairs passing verification criteria | Separate invalidate/refresh/bypass |
| `cache_reconcile_failed_total` | Reconciliation/repair failures | Group by source/cache/version/timeout |
| `cache_reconcile_backlog_age_seconds` | Age of oldest pending task | Detects lagging consumers/jobs |
| `cache_revision_lag` | Revision gap when scale is meaningful | Irregular increments may not map linearly to time |
| `cache_stale_age_seconds` | Time from commit while stale copies still served | Requires reliable clocks/markers |
| `cache_reconcile_duration_seconds` | Duration of one reconciliation | Track p50/p95/p99 and tail |
| `cache_reconcile_source_qps` | DB/upstream traffic generated by job | Keep within source budget |
| `cache_hit/miss/eviction` | Overall cache behavior | Never equate hit rate with correctness |

Example testable SLO:

> 99.9% of committed config changes are reflected across all cache-serving read paths within 10 seconds; expired copies are never used in pricing-affecting operations.

To measure this SLO, capture **commit time**, **time valid copy is served**, and a representative sample. It cannot be proven from a “Redis SET succeeded” metric alone.

Alert on: abnormal mismatch spikes, overdue backlogs, source connection pools nearing saturation from shadow reads, staleness breaches, or a replica losing event sync for long. Dashboards should distinguish detection lag, repair lag, and user-observed lag.

## 18. Evaluating Effectiveness and Cost of Reconciliation

Reconciliation adds DB/API reads, CPU, memory, bandwidth, and cache operations. Calculate a **reconciliation budget** so it does not defeat source offload.

Illustrative calculation:

- System serves 100,000 cache hits/second.
- Sampling 0.1% of hits for DB comparison yields roughly 100 shadow checks/second theoretically.
- If each check executes 2 DB queries, cost is roughly 200 queries/second before accounting for retries, bursts, and query shape.

This is a hypothetical example; real sample rates depend on existing load, DB headroom, observation windows, and per-group risk. Fixed percentage sampling can overtax the source during multi-fold traffic surges. Enforce a **global QPS budget** and auto-pause when the source is strained.

### Do Not Trade Performance for Bogus Metrics

If a job compares an old DB snapshot against an updated cache, mismatch rates inflate falsely. If cache payloads normalize differently from the DB, raw JSON comparisons trigger false positives. If sampling covers only hot keys, mismatch rates do not represent the full key space. Document statistical scope and measurement assumptions.

## 19. Phased Rollout Plan

Suitable rollout process for a data group:

1. **Specify contract:** select authoritative source, key scope, dependencies, stale limits, and error impact.
2. **Attach revision/schema metadata:** add to source records or recognized snapshots, and cache envelopes where appropriate.
3. **Standardize write path:** DB transactions, outbox/events if used, invalidate/refresh rules, and version fencing.
4. **Observe before auto-repairing:** deploy bounded shadow comparisons, classify mismatches, verify false-positive rate.
5. **Pilot small-scope repair:** pick one tenant/canary, run conditional invalidation, verify backfills and races.
6. **Add periodic job:** checkpoints/batching/throttling/idempotency as a safety net for missed events.
7. **Expand gradually:** widen scope as mismatches fall and DB QPS/tail latency remain within budget.
8. **Chaos drills:** kill Redis, delay consumers, replay old events, crash post-commit, drop events on one L1 replica.
9. **Set SLOs and runbooks:** define when to bypass cache, alert routing, and when to rebuild or roll back.

**Safety rule:** start in *detect-only* mode whenever possible; enable auto-repair only after validating classification logic, versioning, and behavior under common races.

## 20. Comprehensive Example: Redis L2, Caffeine L1, and Per-Tenant Config

A service architecture:

- PostgreSQL stores display config per tenant by `tenantId + locale`, with `revision`.
- Three API instances, each with Caffeine L1.
- All three read shared Redis L2.
- Admins edit config a few times/day; API receives heavy reads.
- Contract: within at most **10 seconds** post-commit, all reads must see the new config.

### Proposed Design

**Write path:**

1. In DB transaction, bump revision and insert outbox event.
2. Post-commit, attempt revision-checked invalidate/refresh on Redis.
3. Consumers process events by revision, notify each replica's L1; handle duplicates and reordering.
4. If a replica missed events, it detects generation changes on reconnect or via a poll interval fast enough to satisfy the 10-second bound.
5. API reports “applied” only matching actual sync semantics; if incomplete, return accurate status and guard the read path.

**Read path:**

- Verify keys carry tenant/locale and enforce authorization.
- If L1 matches current generation, serve fast.
- If L1 is stale or unverifiable within bounds, skip/invalidate L1 and read Redis or source.
- If missing in Redis, load from DB and populate with a version guard preventing regression.

**Reconciliation:**

- Shadow compare a small QPS-capped fraction of reads.
- Periodic job scans recently modified tenants/locales plus a sample of remaining keys.
- When L1 is stale while Redis is fresh, invalidate L1; when Redis is stale against DB, invalidate/refresh Redis then notify L1.
- Track `reconcile_backlog_age`, `mismatch_by_layer`, `stale_age`, and failed repairs.

**Verification point:** prove via load testing and fault injection that an instance missing events never keeps serving stale config past 10 seconds. If the read path allows unbounded L1 use without generation verification, the design **violates** the commitment even if Redis and periodic jobs are healthy.

## 21. Hands-On Exercise: Designing Post-Incident Reconciliation

A retail system has:

- PostgreSQL DB as authoritative source; each product has a monotonic revision.
- Redis caches product info and display inventory; Caffeine holds an L1 tier.
- The outbox consumer stopped for 8 minutes; upon recovery it receives both old and new events.
- Redis holds 200,000 keys; only 15% are read frequently.
- Requirements: product names may lag up to 2 minutes; display inventory may lag 15 seconds, while **order confirmation** must check authoritative stock.

### Questions

1. Why is simply restarting the consumer and replaying every event in arrival order insufficient?
2. Classify risks for three cases: Redis revision 10 / DB revision 12; Redis revision 14 / DB revision 12; evicted key.
3. Choose two complementary detection methods and state load bounds.
4. Design repair so event revision 11 never overwrites cache revision 12.
5. If a record was DELETED at revision 13, how do you stop a loader that previously read revision 12 from recreating the entry?
6. To prove the 15-second limit for display stock across L1/L2, which timestamps must be measured? When unverifiable, what should the API do?
7. If the job checks only the top 15% of keys, what risk remains?

### Reference Hints

- **Replay:** events may duplicate/reorder; need idempotency and version guards, or read current revision from DB before materializing.
- **Revision lower than source:** sign of staleness; invalidate/refresh per contract. **Revision higher than source:** investigate snapshot/version domain or write bugs; do not blindly overwrite. **Missing key:** usually valid eviction miss.
- **Detection:** near-real-time event-driven + QPS-capped sampling or scheduled audits; full-key scheduled audit alone cannot guarantee a 15-second SLA.
- **Repair:** conditional ops by revision/generation protecting writers, event consumers, and read loaders; when entries vanish, use a durable version fence rather than comparing only against cached state.
- **DELETE:** use delete revisions/tombstones or versioned keys with rules blocking stale loader publishes; expiring tombstones require handling very late events.
- **Measurement:** from DB commit until real reads on each replica return valid copies; monitor stale-served and temporarily bypass cache if freshness fails. Order confirmation always checks authoritative inventory.
- **Checking only hot keys:** misses stale cold keys, especially when accessed again long afterward; run budgeted sampled or full scheduled audits.

### Acceptance Checklist

- [ ] Defined source of truth, key scope, and distinction between cache miss and wrong cache.
- [ ] Reliable revision/generation comparable within the right data scope.
- [ ] Every write, load, refresh, and repair path enforces anti-regression rules.
- [ ] Strategy covers deleted keys, negative caches, and delete tombstones.
- [ ] Monitoring spans multiple cache tiers and instances missing events.
- [ ] Reconciliation includes QPS caps, batching, retries, checkpoints, and idempotency.
- [ ] Repair verification criteria and metrics exist for stale/mismatch/repair lag.
- [ ] Tested crashes, out-of-order event replays, slow loaders, and Redis timeouts.
- [ ] Measured extra source load from reconciliation and impact on API p95/p99.
- [ ] Safe bypass/fallback mode when mandatory freshness cannot be verified.

## Conclusion

Reconciliation between source and cache is an **operational correctness-maintenance mechanism**, encompassing divergence detection, choosing repair actions, guarding against races, and verifying outcomes. Event-driven invalidation reacts fast; read validation or sampling catches drift on read paths; periodic audits catch missed edge cases. Each has limits, so choose based on freshness contracts and resource budgets.

Sound design goes beyond “detect mismatch then rewrite Redis”. It uses the right authoritative source, meaningful revisions/generations, conditional updates, deletion management, Caffeine/Redis/Spring Cache coordination, and observable real repair latency. Done properly, reconciliation lets caches lower latency and source load while preserving correctness, freshness, and capacity.
