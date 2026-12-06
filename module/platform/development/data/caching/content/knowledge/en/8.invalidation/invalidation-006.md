# Using Keyspace Versioning to Replace a Data Generation

## Learning Objectives

After this lesson, you will be able to:

- Explain **keyspace versioning** (*namespace generation/version*) and how it stops the new read path from referencing a large set of old cache keys.
- Distinguish **data generation**, **cache key/value schema version**, **source record version**, and **TTL**.
- Design the active generation pointer, commit-to-switch ordering, non-regression rules, and key naming by tenant and data domain.
- Analyze race conditions, in-flight requests, out-of-order events, lagging read replicas, and recovery when the generation store loses data.
- Apply this approach with Redis, Caffeine, and Spring Cache without mistaking generation switching for an atomic cross-system transaction.
- Calculate the cost of retaining multiple generations, mitigate post-switch cache stampedes, and build metrics/tests verifying correctness, freshness, latency, and capacity.

## 1. Why Is Deleting Individual Keys Sometimes Infeasible?

In the **DATA_CACHING** module, caching reduces latency and origin load while controlling correctness, freshness, capacity, and invalidation. For a single product-detail key, you can run `DEL product:42` when Catalog updates product 42. However, a broad change sometimes affects **hundreds of thousands or millions of keys**:

- Changing the search ranking formula can invalidate every `search:{filter}:{sort}:{page}` page.
- Changing currency conversion rules or tax tables can affect numerous products/markets/currencies.
- Updating customer segmentation rules renders segment-based recommendation caches invalid.
- Deploying a new calculation makes cached values computed under the old formula disallowed.

Without knowing every affected key, "scan Redis and delete by pattern" both struggles to guarantee coverage and creates heavy scan-and-delete load. Deleting millions of keys at once can also trigger a **cache stampede** during refill.

One alternative is **embedding a generation number into every key of the same data group** and switching to a new generation upon broad changes:

```text
Before change:
  search:g41:tenant-9:vi:<queryHash>  -> results under old rules

After change:
  search:g42:tenant-9:vi:<queryHash>  -> results under new rules

Active generation pointer:
  search:generation:tenant-9 = 42
```

Keys under `g41` **can still remain in memory** until TTL expiration or cleanup, yet requests looking up via the `g42` pointer stop reading them. This is **logical invalidation**, not immediate physical deletion.

**Core idea:** instead of finding and deleting every key of a generation, update **one active generation identifier** and let new keys live in a separate space. The standout benefit is that switching generations does not scale directly with the number of old keys; reload and cleanup costs must still be budgeted separately.

## 2. Distinguishing Three Commonly Confused Version Types

| Version Type | Example | What Does It Represent? | When to Increment? |
| --- | --- | --- | --- |
| **Schema/key-format version** | `search:v3:...` | Key representation or value structure | When deploying incompatible encoding/serialization or schema changes |
| **Namespace generation** | `search:v3:g42:...` | Which generation of copies is currently permitted for reads | When discarding an entire cache set computed under old rules/source |
| **Source record version** | `productId=42, sourceVersion=108` | Committed change order of a record or aggregate at the source | Whenever the record/aggregate undergoes an effective change per source rules |

**TTL** is not a version type: it is a time limit for reusing/retaining an entry. A `g42` copy can still expire via TTL and require reloading; a `g41` entry with remaining TTL must still not be used once the active generation is `g42`.

To avoid confusion, design keys with explicit fields:

```text
catalogSearch:v3:t9:g42:locale-vi:sort-price:q-b8a4...
               ^^    ^^  ^^^
           key schema  tenant generation
```

Extra dimensions such as locale, region, currency, segment, or tenant must accurately reflect value dependencies. Never omit tenant or permissions merely to shorten keys. Generation names also need clear scope: `g42` for tenant-9 does not necessarily mean the same thing as `g42` for tenant-10.

## 3. Model of One Generation Pointer and Many Data Entries

Suppose Catalog Search works as follows:

```mermaid
flowchart TD
    U[Search request] --> G[Read tenant's active generation]
    G --> K[Build key: search:v3:tenant:generation:queryHash]
    K --> C{Cache hit?}
    C -->|Yes| R[Return result]
    C -->|No| S[Read source / search service]
    S --> P[Cache result under selected generation key]
    P --> R
    W[Catalog Search rule update] --> D[Commit data source]
    D --> E[Emit generation switch event]
    E --> G
```

Two distinct entities must be managed:

1. **Generation pointer:** identifies the active generation of a data group, e.g., `catalogSearchGeneration(tenant-9)=42`.
2. **Data entries:** actual keys embedding the generation in their names and search values inside.

Basic lookup algorithm:

```text
readSearch(tenant, query):
    current = generationStore.current("catalogSearch", tenant)
    key = cacheKey(schemaVersion=3, tenant, current, canonical(query))
    value = cache.get(key)
    if value exists and is still valid:
        return value

    loaded = source.search(tenant, query)
    cache.put(key, loaded, ttl)
    return loaded
```

When replacing a generation:

```text
switchGeneration(tenant):
    record committed source change
    update active generation from 41 to 42 monotonically
    do not DEL all search:g41:... keys
    new lookups choose search:g42:...
```

**Distinguish effectiveness for in-flight requests.** A request that read pointer 41 before the switch may still return a `g41` copy after the pointer becomes 42. Thus, switching generations sets a **cutover point for lookups starting to observe the new pointer**, not an automatic guarantee that every in-flight response is `g42` from the instant of the switch. If the business prohibits that, re-check the pointer/version before responding or read from a stronger-consistency source.

## 4. What Does Switching Generations Actually Invalidate?

| Operation | Effect | What Remains Unsolved |
| --- | --- | --- |
| Increment pointer `g41 → g42` | Readers using the active generation switch to new keys | Requests holding `g41` from earlier may still proceed |
| Skip deleting old keys | Avoids mass deletion directly on the write path | `g41` RAM stays occupied until cleanup/TTL/eviction |
| Cache miss at `g42` | Readers fetch results via the new source path | If the read source lags, stale values can be loaded **into `g42` keys** |
| TTL on every generation | Old keys are gradually reclaimed | Does not cap instantaneous memory while `g41` and `g42` coexist |
| Sync pointer across all instances | Limits readers picking old generations | Delay window exists if pointers are cached locally or sent via async events |

This method excels when **exact per-key invalidation is too hard** or **one change affects an entire namespace**. If only a single product changes its name, rotating the generation for all 2 million search keys can cost far more than dependency-based invalidation, tuned TTLs, or smaller cache structures.

## 5. Choosing Generation Scope: Do Not Refresh Too Broadly

A generation should match **a data domain sharing the same invalidation reason**. Common choices:

| Scope | Example Pointer | Pros | Cons |
| --- | --- | --- | --- |
| Application-wide | `app:generation` | Simple to implement | One small change can miss nearly every cache |
| Per-domain | `catalogSearch:generation` | Separates search from pricing and inventory | Still affects multiple tenants unnecessarily |
| Per-tenant/domain | `catalogSearch:generation:t9` | Isolates per customer | Requires managing many pointers |
| Per-region/locale | `catalogSearch:generation:t9:vi` | Leaves other locales intact when one changes | Higher pointer cardinality; mapping must be exact |
| Per-index/rule set | `searchRules:generation:campaign-17` | Cuts only the relevant group | Increases dependency tracking and schema migration complexity |

Choose based on **blast radius**: how many keys turn into misses on each pointer bump? If an update affects thousands of keys in a domain, generation fits; if it affects one detail key, direct eviction is usually cheaper.

**Never put a random `requestId` or per-request timestamp into generation.** Doing so turns every read into a brand-new namespace, completely destroying cache hit ability.

## 6. Updating the Pointer After Commit: Relationship to the Authoritative Source

If a generation represents the validity of **a business change**, define who owns it and when it increments:

- Uncommitted data/rule changes: the old generation remains active.
- Committed change: valid basis to rotate generation.
- Post-commit signaling failure: needs a continuation or recovery mechanism rather than being lost permanently.

### Basic Pattern: Commit Source, Then Update Generation

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Source database
    participant GS as Generation store
    participant R as Reader
    participant C as Cache
    W->>DB: Update rules and COMMIT
    DB-->>W: Commit succeeds
    W->>GS: Switch generation 41 → 42
    GS-->>W: Confirmed
    R->>GS: Read active generation
    GS-->>R: 42
    R->>C: GET search:g42:...
    C-->>R: Miss, load from new source
```

**Risk window:** between database commit and pointer update, requests can read `g41`. If updating the pointer fails, old keys continue being served until recovery. This is **eventual consistency** unless stronger architectural guarantees exist; do not call it an atomic transaction across the database and Redis.

### More Durable Pattern: Store Generation and Data Changes in the Source Transaction

When feasible, store `catalog_generation` in **the same database and transaction** as the search rules:

```sql
BEGIN;

UPDATE search_rules
SET ranking_algorithm = :newAlgorithm
WHERE tenant_id = :tenantId;

UPDATE catalog_generation
SET generation = generation + 1
WHERE tenant_id = :tenantId
RETURNING generation;

INSERT INTO outbox(event_id, tenant_id, event_type, payload)
VALUES (:eventId, :tenantId, 'CatalogGenerationChanged', :payload);

COMMIT;
```

This is **SQL pseudocode** using `RETURNING` syntax compatible with databases that support it; real implementations must verify row counts, transaction isolation, schema, tenant predicates, and event validity. With multiple writers, source-level coordination/versioning is needed so generation increments are not lost and rules are not updated out of order.

With this pattern:

1. The database holds the **committed authoritative generation**.
2. The transactional outbox retains the notice event so consumers update pointers in Redis or across instances.
3. Consumers must update pointers **non-decreasingly**, handle duplicate or out-of-order events, and support reconciliation against the database.
4. Because Redis pointers update asynchronously, **readers using Redis still lag behind** the authoritative pointer. If stricter guarantees are needed, readers require an authoritative generation check or a suitable session/version mechanism.

Outbox prevents losing post-commit notification intent; it **does not make new readers see the right generation instantaneously**. SLOs must cover `commit → pointer update` latency.

## 7. Preventing Pointer Regression and Reuse

This requirement is frequently overlooked: **generation is an ordinal identifier, not an in-RAM counter that resets**.

Example:

1. Redis holds `search:g41:...` and `search:g42:...`; pointer is 42.
2. The pointer gets deleted or Redis fails over to an old replica.
3. The application "sees no pointer" and defaults back to `g41`.
4. Surviving `g41` keys suddenly **become valid again on the read path**.

This is an **ABA / generation-reuse bug**. Never default a missing pointer back to an old value when the active pointer cannot be read.

Mitigations:

- **Durable authoritative source** for generation, such as a transactional record in the database; when the pointer cache is empty, recover from the authoritative source or temporarily **bypass the cache**.
- **Monotonic increments:** workers must not apply generation 42 after recording 43. In Redis, conditional check-and-update on the pointer key must be atomic (e.g., Lua script or appropriate CAS protocol).
- **Never reuse old identifiers** after restarts, rollbacks, restores, or code version changes. If monotonic counters cannot be guaranteed in every scenario, consider **non-repeating generation IDs** issued by an authoritative source alongside an ordinal version when comparison is needed.
- **Separate pointer TTL from entry TTL:** never let generation metadata expire on its own and regenerate with an old default. If the pointer lives in an evictable cache, ensure a reliable recovery path.
- **Detect regressions:** track `generation_regression_attempt` metrics, log `eventId`/`sourceVersion`, and alert when consumers receive older events.

In Redis, `INCR` on a key increments atomically **within that Redis instance**, yet by itself **does not prove durability across restarts/failovers or transactional atomicity with the business database**. If the Redis pointer mirrors a database generation, blind `SET` updates from events risk regression under out-of-order delivery; check conditions atomically.

## 8. Implementing the Read Path With Spring Cache

The following example uses Spring Cache abstraction to cache search results under the **generation read when lookup starts**. It assumes `GenerationProvider` fetches the generation from a trusted source per contract and throws (or forces bypass) if the generation cannot be determined; it never returns a previously used default generation.

```java
interface GenerationProvider {
    long currentSearchGeneration(String tenantId);
}

record SearchQuery(String canonicalHash, String locale) {}

@Service
public class CatalogSearchService {
    private final GenerationProvider generations;
    private final CacheManager cacheManager;
    private final CatalogSearchRepository repository;

    public CatalogSearchService(
            GenerationProvider generations,
            CacheManager cacheManager,
            CatalogSearchRepository repository) {
        this.generations = generations;
        this.cacheManager = cacheManager;
        this.repository = repository;
    }

    public SearchPage find(String tenantId, SearchQuery query) {
        // Caller is already authenticated and authorized for this tenant.
        long g = generations.currentSearchGeneration(tenantId);
        String key = "v3:t:" + tenantId + ":g:" + g
            + ":l:" + query.locale()
            + ":q:" + query.canonicalHash();

        Cache cache = Objects.requireNonNull(
            cacheManager.getCache("catalogSearch"));
        SearchPage hit = cache.get(key, SearchPage.class);
        if (hit != null) {
            return hit;
        }

        SearchPage value = repository.search(tenantId, query);

        // Optional per policy: skip caching if the pointer already moved.
        // Optimization/garbage reduction only; does NOT create atomic consistency.
        if (generations.currentSearchGeneration(tenantId) == g) {
            cache.put(key, value);
        }
        return value;
    }
}
```

Names like `SearchPage`, `CatalogSearchRepository`, `GenerationProvider`, and imports are hypothetical application components; this snippet illustrates **embedding generation into keys**, not a linearizable or production-ready template. Note:

- **Canonicalize queries:** hashing is meaningful only if it includes every filter/sort/page affecting results. If permissions or currency change results, include them in the key too.
- **Do not confuse Spring Cache keys with physical Redis keys:** `CacheManager` may prepend a cache-name prefix and apply its serializer. Readers and observability tools must share the same convention.
- **No transaction across pointer/cache/source:** even when re-checking generation before `cache.put`, the pointer can advance right after the check. A `g41` entry then gets written and ignored by new `g42` readers; whether a `g41` response may be returned to a request started before the switch must be specified.
- **Stale read sources:** if `repository.search` queries an index not yet updated after commit, old values can still be put **under the new generation key**. You need a readiness barrier or matching `sourceVersion`, not key rotation alone.
- **TTLs and capacity** are configured on the Caffeine/Redis provider, not derived from key-building code.

### Why Not Just Modify `@Cacheable`?

Another option is using Spring SpEL to inject generation into `@Cacheable` keys. However, that usually solves only **naming**. When you need retries, source-versioned loading, index-readiness checks, metadata-failure fallbacks, or multi-tier coordination, explicit orchestration like the example makes consistency boundaries easier to test. Either way, never let a method self-invoke and expect Spring proxies to apply `@Cacheable`.

## 9. Redis: Generation Pointers and Data Keys

Example Redis key layout:

```text
catalogSearch:currentGeneration:t9             -> "42"
catalogSearch:v3:t9:g42:vi:q-b8a4               -> "<value>"
catalogSearch:v3:t9:g41:vi:q-b8a4               -> "<old value>"
```

With Redis cache-aside:

1. Readers fetch the active generation pointer per contract.
2. Build the key embedding generation and result parameters.
3. `GET` the data key; on miss, read source, populate cache with TTL and required version checks.
4. When a generation-switch event applies, **only the pointer changes**; old keys do not need synchronous deletion.

The Redis commands below illustrate the case where **a single authority issues generations and Redis is the designated store for them**:

```redis
INCR catalogSearch:currentGeneration:t9
GET catalogSearch:currentGeneration:t9
```

**Do not blindly adopt this `INCR` pattern as a durability guarantee:** if the authoritative generation lives in the database, consumers must publish the committed generation value rather than incrementing per event arrival (events can duplicate). Repeating `INCR` on a duplicate event erroneously jumps an extra generation. If Redis loses the pointer or fails over, restore the authoritative value before resuming use.

### Redis Cluster and Load Distribution

In Redis Cluster, multi-key transactions/commands are constrained by hash slots. Never put the same global hash tag on every key just to operate on pointers and values in one command; that funnels traffic onto a single hot shard. Since the read flow typically reads the pointer and then reads the key in two logical steps, evaluate whether co-location in one slot is even necessary and balance against load distribution. Writing/reading a single pointer key can also make its shard hot if every request reads the pointer; consider short-term pointer caching or lower read frequency **only when the business accepts the pointer's stale window**.

## 10. Local Caffeine, Multiple Instances, and Two-Tier Caching

Suppose Product API runs three instances A, B, and C:

| Architecture | Generation Issue | Control Mechanism |
| --- | --- | --- |
| Independent local Caffeine | A knows `g42` while B still uses `g41` if metadata is stored locally | Broadcast generation updates to all instances or look up a sufficiently fresh pointer |
| Shared Redis cache | Readers share the pointer, yet Redis pointer may lag behind source | Define update-propagation SLO and source reconciliation |
| Caffeine L1 + Redis L2 | L1 holds `g41`; L2 already switched to `g42` | Read path **must select generation first** before checking L1, or invalidate L1 on pointer change |
| Redis Cluster | Pointer may sit on a hot shard; data keys distributed | Measure pointer QPS, cache metadata per policy, and mind hash slots |

Key principle: **the read path must not take a cache hit from L1 before knowing which generation to use**, if L1 holds un-generationed keys or stale pointer metadata.

If pub/sub broadcasts generation switches, offline instances miss notices. On startup or reconnect, reconcile with the authoritative generation. Caching pointers locally with a short TTL lowers latency yet introduces **switch detection lag**, which must count toward the freshness budget. Never treat transient pub/sub messages as durable delivery guaranteed to reach every instance.

## 11. Common Race Conditions

### 11.1. Reader Populates Old Generation After Switch

| Time | Reader R | Writer W |
| --- | --- | --- |
| T1 | Reads pointer `g41`, cache miss | — |
| T2 | Starts reading search results | Commits new search rules |
| T3 | Waiting on source | Switches pointer to `g42` |
| T4 | Writes result to key `search:g41:...` | — |
| T5 | New reader reads pointer `g42` | — |

With generation-tagged keys, the entry R writes at T4 **is never looked up by new readers selecting `g42`**. This beats deleting a single un-versioned key only for a reader to overwrite that exact key. However, R may still **return the stale response** at T4; if the contract forbids that, re-check the pointer before responding or re-read the source, with retry caps if the pointer changes rapidly.

### 11.2. Loading Old Data Into the **New Generation**

More dangerous:

1. Writer commits new rules and emits generation bump to `g42`.
2. Search index or read replica still holds results under the old rules.
3. Reader sees `g42`, misses, reads the lagging secondary source, and caches old results under **`g42`**.
4. Stale results are served repeatedly under the new generation.

Changing generation **does not prove the read source is ready**. When the source is an asynchronously built index, you may need to:

- Publish `g42` only once index generation 42 is complete and ready to serve.
- Embed `indexVersion` or `sourceVersion` in responses; cache only when it meets the threshold.
- Cut readers over to a pre-built new snapshot/index (*blue-green index*) before incrementing the pointer.
- Refuse caching or fall back to another source when version is insufficient, rather than polluting `g42` with old data.

### 11.3. Duplicate or Out-of-Order Events

Suppose a consumer receives `GenerationChanged(43)` and then `GenerationChanged(42)` due to retries or network reordering:

```text
RIGHT:  current = max(current, incoming)
WRONG:  current = incoming  // can regress 43 → 42
```

`max` here describes logic; when multiple workers write the same pointer, execute check-and-update **atomically**. If generations are UUIDs rather than monotonic numbers, use event/commit sequence numbers or compare-and-swap from the authoritative source to identify the newer version.

### 11.4. Business Rollback and Deployment Rollback

If new rules perform poorly and you need to revert to **old rule content**, treat it as a **new business change** with a new generation (`g43`), rather than pointing back to `g41` to reuse old cache entries. `g41` keys may have been populated under another environment, already expired partially, or been polluted by outdated state. Code schema rollbacks also need compatibility planning and proper generation increments so stale data is not unexpectedly revived.

## 12. Capacity: Old Generations Do Not Vanish Immediately

Logical invalidation solves **synchronous deletion complexity**, yet **does not free RAM immediately**. If a cache holds 800,000 entries averaging 1.25 KiB/entry:

\[
800{,}000 \times 1.25\ \text{KiB}
= 1{,}000{,}000\ \text{KiB}
\approx 976.6\ \text{MiB}
\]

If a new generation fills to the same scale before the old generation's TTL expires, two generations together can require **around 1.91 GiB**, excluding other overhead outside the assumption. This is an illustrative sizing calculation, not an exact Redis or JVM memory prediction.

| Cost | Why It Appears | Mitigation |
| --- | --- | --- |
| Coexisting `g41` and `g42` | Old keys still have TTL; new keys fill in | Headroom; finite TTLs, batched cleanup |
| `g42` cold-start misses | Hot keys lack entries in the new generation | Selective warm-up, bounded refill concurrency |
| Cache stampede | Many requests miss simultaneously after switch | Single-flight, backpressure, bounded batches, TTL jitter if suitable |
| Elevated bandwidth / CPU | Reloading search results or large projections | Partition groups, load on demand, admission control for rare queries |
| Harder observability | Multiple generations live side by side | Per-generation metrics, old TTLs, and namespaces; avoid per-key labels |

In Redis, `maxmemory` and eviction policies still apply. If `g41` consumes enough RAM that `g42` entries are evicted continually, the system enters **churn**: `g42` keys get loaded and immediately evicted, causing relentless misses. You can shorten old-generation TTLs via controlled mechanisms when keys are identifiable, or clean up gradually after switching.

**Never run `KEYS search:g41:*` on large production Redis instances** for bulk deletion. When cleanup is needed, use rate-limited `SCAN` with `UNLINK` or low-blocking deletions supported by the provider. `SCAN` is not a globally consistent snapshot; keys may appear/disappear mid-scan, so cleanup must be idempotent and safe to re-run. On Redis Cluster, run per relevant node/shard.

If old-generation keys all have finite TTLs, **manual cleanup may be unnecessary**, letting expiration/eviction reclaim them gradually. Still, measure peak memory and prevent old versions from persisting indefinitely.

## 13. When to Use Generations vs. Key-Level Deletion?

| Situation | Starting Choice Worth Considering | Rationale |
| --- | --- | --- |
| Editing one product's description | Evict detail key, invalidate known projections | Small impact; no need to chill the whole namespace |
| Changing the entire ranking algorithm | **Bump search generation** | Huge numbers of search results become stale simultaneously |
| Changing value serialization/schema | **Bump key schema version**; bump generation if logic changed | Prevent reading incompatible old values |
| Adjusting pricing policy for one market | Per-market/tenant generation or group invalidation | Isolate the change, shrink blast radius |
| Inserting a new record | Invalidate relevant lists/indexes or use suitable generation | Inserts can affect queries without enumerating all keys |
| Revoking access permissions | Enforce permissions at authority; invalidate/bypass per policy | Eventual-consistency generations do not ensure instant revocation |
| Small system, few keys | Delete affected keys directly | Simpler than managing pointers and tracking generations |

If generations rotate more frequently than the cache takes to warm up, most requests miss. That can make caching **lose its net benefit** even though each bump is fast. Forecast bump frequency, working set, and refill QPS before adopting it.

## 14. Operations: Designing Explicit Generation-Switch States

For major changes, break the workflow into phases:

1. **Prepare:** confirm data/rules/indexes for the new generation are built and ready. Do not flip the pointer until the new source can serve accurately.
2. **Commit/publish:** record the authoritative generation and commit related changes; announce the new generation per contract.
3. **Switch:** update the active pointer with a non-regressing operation; readers pick keys of the new generation.
4. **Warm-up:** load a bounded set of hot keys without overloading the source. If pre-loading is required, warm up the new generation before the switch under an unexposed namespace.
5. **Observe:** monitor pointer lag, cache hits, source QPS, latency, memory, version mismatches, and errors.
6. **Retire:** gradually clean up old generations or wait for TTL; keep minimal operational records for tracing and recovery.

For **blue-green search indexes**, readiness timing of the new index is critical. If the cache pointer flips before the new index finishes building, `g42` refills can cache incomplete results; labeling them `g42` does not make them right. Separate states `PREPARING`, `READY`, and `ACTIVE`, permitting transition to `ACTIVE` only from `READY`.

When recovering from a mistaken generation switch, create **a new generation with verified data/rules** rather than reverting the pointer backward. Procedures need an owner, business rollback criteria, capacity headroom, and the ability to block cache refills if the source is unready.

## 15. Key Metrics and Alerts

| Metric | Meaning | What to Check When Abnormal |
| --- | --- | --- |
| `generation_current` per domain/tenant in bounded scope | Active generation in use | Are any instances picking an old generation? |
| `generation_pointer_lag_ms` | Authoritative commit until readers see new pointer | Are consumers/outbox lagging or local pointer caches too sticky? |
| `generation_regression_attempts` | Old events attempting to regress pointer | Are event ordering and CAS/`max` working? |
| `cache_hits/misses_by_generation` | Hit ratio and cold start of new generation | Are hot keys warmed and retained long enough? |
| `source_load_qps`, `source_latency_p95/p99` | Post-switch origin load | Is there a stampede or overly broad reload? |
| `cache_memory_used`, `eviction_rate` | Cost of holding multiple generations concurrently | Are old generations consuming too much RAM? |
| `old_generation_key_estimate` | Unreclaimed old-generation key count | Are TTL/cleanup executing as planned? |
| `refill_version_mismatch` | Load source does not satisfy active generation | Is replica/index lagging or generation mapping wrong? |
| `active_generation_conflicts` | Requests seeing unexpected multiple generations | Is metadata cache out of sync across instances? |

Do not use **full cache keys, `productId`, or query hashes** as metric labels: series cardinality can explode. Investigate specific keys via sampled logs or traces while protecting sensitive data. If pointers live in multiple stores, sample-measure pointer drift against the **authoritative generation**; never claim "all instances are always fresh" just from counting emitted events.

### Phased Observation

To evaluate a switch, plot over time:

- Rate of published generation bumps and consumer adoption speed.
- Hit ratio declining on `g41` and miss/hit trends shifting on `g42` during warm-up.
- Database/search index QPS and p95/p99 latency over 5–30 minutes post-switch, depending on workload.
- RAM/eviction rate while two generations coexist.
- Share of responses returning source versions lower than required by `g42`.

A fast bump operation does not imply **total system performance recovery time after a generation switch** is also fast.

## 16. Testing Concurrency and Data-Loss Scenarios

1. **Normal bump:** `g41` holds thousands of keys; switch to `g42` and confirm new readers stop querying `g41` keys.
2. **In-flight read during switch:** reader holds `g41` before bump, writer switches to `g42`; verify response behavior matches contract.
3. **Slow reader put:** reader fetches `g41` before bump and puts into `g41` after bump; confirm `g42` keys are unpolluted.
4. **Lagging read source:** reader sees `g42` while search index still holds `g41` state; verify readiness/version gate.
5. **Out-of-order events:** consumer receives 43 then 42; pointer must not drop back to 42.
6. **Duplicate events:** same `g42` event delivered twice; must not advance to 43 just by counting deliveries.
7. **Lost pointer:** delete Redis pointer or trigger failover; system recovers cleanly from authoritative source or bypasses, **never defaults to `g41`**.
8. **Worker crash after commit:** outbox holds the record; after restart, system resumes publishing generation.
9. **Multi-instance Caffeine:** A knows `g42`, B still holds pointer `g41`; measure convergence time and SLO.
10. **Two rapid switches:** `g41 → g42 → g43`; never accidentally use `g42` once `g43` is active.
11. **Switch near memory limit:** `g41` still occupies RAM while `g42` misses heavily; measure evictions, source QPS, and headroom.
12. **Business rollback:** revert to old logic under a new generation, never reuse old keys.
13. **Simultaneous schema and generation change:** `v2:g41` and `v3:g42` keys do not mis-decode during rolling deploys.
14. **Tenant isolation:** rotating tenant-9's generation does not cause unnecessary misses for tenant-10; keys never mix data.
15. **TTL/cleanup:** after expected cleanup horizon, old-generation keys are reclaimed without scans causing excessive load.

## 17. Lab Exercise: Changing the Search Algorithm

An e-commerce site serves 50 tenants. Each tenant has roughly 20,000 commonly cached search result combinations across Redis and Caffeine L1 on four API instances. Average entry size is **1 KiB payload** plus **0.25 KiB metadata and key overhead** under sizing assumptions. Search entry TTL is 15 minutes; the system updates its ranking algorithm a few times per day.

**Tasks:**

1. Design a key containing `schemaVersion`, `tenantId`, `generation`, locale, and query hash, and explain query canonicalization.
2. Calculate entry count if all combinations across 50 tenants are cached: **1,000,000 entries**. Compute one generation's budget at **1.25 KiB/entry**: roughly **1,220.7 MiB** (excluding headroom beyond assumptions).
3. If two generations fill concurrently before the old TTL expires, estimate demand near **2,441.4 MiB** before headroom, replication, and local Caffeine copies. Explain why each node/cache tier must be sized individually.
4. Propose where the authoritative generation and Redis pointer live, the outbox/consumer flow, non-regression rules, and recovery if Redis loses the pointer.
5. When a new algorithm commits while the index is still building, should you bump immediately? Explain using ready/switch states or index versions.
6. Draw an R/W timeline proving an old reader can write **`g41`** after the pointer becomes **`g42`**, and explain why it does not automatically overwrite **`g42`**.
7. Design warm-up for only the top 5% hot combinations with bounded concurrent batches to avoid a cache stampede.
8. Define metrics for pointer lag, `g42` miss rate, source QPS, two-generation memory, out-of-order events, and version mismatches.
9. When `g42` ranking proves buggy and you want to revert to old logic, why deploy the verified logic under **generation `g43`** instead of pointing back to `g41`?

**Hint:** When changing ranking globally, bumping the namespace avoids hunting down millions of keys; in return, Redis and Caffeine retain old entries until TTL/cleanup. Correct results depend on **the source returning `g42`-consistent results**, non-regressing pointers, and readers actually adopting the new pointer.

## 18. Design Checklist

- [ ] Clear justification for replacing **a large key group** rather than evicting a few affected keys.
- [ ] Distinct separation between namespace generation, schema version, source version, and TTL.
- [ ] Keys include required tenant/context and properly scoped generation identifiers.
- [ ] **Authoritative generation source** exists; never fall back to an old default when metadata is lost.
- [ ] Generation rotates only on committed changes; use outbox/CDC and retries where needed.
- [ ] Consumers handling duplicate/out-of-order events **never decrease the pointer**.
- [ ] New source/index is genuinely ready before readers of the new generation are permitted to populate data.
- [ ] In-flight requests, races putting into old generations, and loading old data into new generations are documented.
- [ ] Multi-instance Caffeine, shared Redis, and all cache tiers converge on the same generation within SLA.
- [ ] Old entries have TTL/cleanup, multi-generation headroom, admission control, and bounded warm-up.
- [ ] Business rollbacks do not reuse old generations without strict controls.
- [ ] Pointer lag, generation regressions, miss rate, source load, memory, and stale/version mismatches are measured.
- [ ] Tested for failover, lost pointers, duplicate events, rapid double bumps, TTLs, and tenant isolation.

## Conclusion

**Keyspace versioning** logically replaces an entire generation of cached data by rotating **the active generation pointer**, rather than locating and deleting every key in the old generation. It is especially valuable for search results, aggregated projections, or sweeping rule changes, yet does not by itself solve lagging read sources, in-flight requests holding old generations, out-of-order events, or the memory cost of coexisting generations. To apply it safely with Redis, Caffeine, and Spring Cache, pair an authoritative generation source, non-regressing update rules, source readiness/version gates, TTLs and cleanup plans, fault testing, and metrics tracking freshness, latency, origin load, and capacity.
