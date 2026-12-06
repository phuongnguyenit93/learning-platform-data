# Cleaning Up Unreferenced Keys After Version Changes

> **Chapter:** Invalidation  
> **Module:** DATA_CACHING  
> **Focus:** Reclaiming storage left behind by old cache key versions without accidentally deleting data still used by the application, while protecting correctness and performance across multi-version service deployments.

## Learning Objectives

After this lesson, you will be able to:

1. Identify **orphaned cache keys** after changing schemas, algorithms, projections, or namespace versions.
2. Distinguish **no longer referenced** from **infrequently accessed**, **TTL-expired**, and **stale data**.
3. Design a cache-version lifecycle with explicit transition states: creating new keys, coexistence, stopping writes, stopping reads, and cleaning old keys.
4. Compare cleanup methods: natural TTL, generation/namespace rotation, reference manifests, conditional deletion, and Redis `SCAN` combined with `UNLINK`.
5. Avoid accidental deletions during rolling deployments, rollbacks, lagging consumers, old jobs, multi-tier caches, and concurrent operations.
6. Measure reclaimed bytes, deletion rate, Redis/DB load cost, cache miss rate, and post-cleanup safety.

Caching reduces source-lookup latency, yet every key-representation change can leave behind thousands to millions of entries the new application no longer reads. When those keys carry long TTLs or no TTL, they keep occupying memory and can evict hot keys. **Cleaning up old keys is a lifecycle and correctness activity**, not simply finding strings with an old version suffix and deleting them.

## 1. Why Does Versioning Create Orphaned Keys?

Suppose a product API initially uses:

```text
product:v2:{tenantId}:{productId}
```

After adding multi-language support, the new key includes `locale`:

```text
product:v3:{tenantId}:{productId}:{locale}
```

Once the new application reads/writes only `v3` keys, `v2` keys may no longer have any caller. Yet they remain inside Redis or Caffeine until they expire, get evicted, or are deleted.

With 500,000 `v2` keys averaging 1.5 KiB per entry for key/value and metadata as measured by Redis:

\[
500{,}000 \times 1.5\ \text{KiB} \approx 732.4\ \text{MiB}
\]

That is substantial storage **before** accounting for runtime overhead, fragmentation, and replicas. A capacity-bounded Redis cluster may start evicting needed `v3` keys even though `v2` data delivers zero value.

However, if an older application replica is still running and reading `v2`, those keys **are not truly orphaned** within the active system. Deleting early triggers mass misses, DB reloads, or errors in the old version if it is no longer compatible with source data.

### Three Questions First

- **Who can still read old keys?** Running app versions, batch jobs, workers, consumers, admin tools, or rollback builds.
- **Who can still write old keys?** An un-upgraded service, delayed queues, retried jobs, or in-flight requests.
- **When is there proof they stopped?** Not solely from when deployment started or recent `GET` counts.

## 2. Orphaned Keys Are Not the Same as Expired Keys

| State | Meaning | Safe to Delete Immediately? |
| --- | --- | --- |
| **No longer referenced** | No valid read/write path will use the key per verified plan | Can schedule cleanup once rollback and in-flight windows close |
| **Infrequently accessed** | Few hits observed recently | Not necessarily; may serve rare yet important workflows |
| **TTL-expired** | Entry no longer temporally valid per provider | Provider can self-reclaim; physical deletion may not be instant |
| **Stale data** | Source changed while cache retains old copy | Needs invalidation/refresh per freshness contract, even for new-version keys |
| **Namespace switched** | New app stops looking up old keys under new prefix | Does not prove no old clients remain |
| **Evicted** | Entry dropped under capacity policy | Normal cache miss; does not prove cleanup is sufficient |

An entry with a 30-day TTL may lose all callers on day two. Conversely, a `v2` key may still be read by old clients after 30 days if the system still supports an older API version.

**Operational definition:** label keys *cleanup-eligible* only after confirming scope, retention policy, all readers/writers, and rollback conditions.

## 3. Distinguishing Version Types in Keys

A prefix like `v3` is often too ambiguous. It can carry different meanings:

| Version Type | When It Changes | Example |
| --- | --- | --- |
| **Key format/schema version** | Key fields, escaping, or canonicalization change | `keyfmt-v3` |
| **Value schema/projection version** | Serialization or DTO contents change | `projection-v5` |
| **Algorithm/rules version** | Computed results change due to formulas/rules | `rules-v17` |
| **Dataset snapshot/version** | Source data published under a new snapshot | `catalog-snapshot-2026-12` |
| **Deployment/build version** | Application code changes | `release-2026.12.05` |
| **Generation/epoch** | Deliberately isolating a key set and moving readers to a new set | `generation-42` |

Not every deploy needs a cache namespace change. Rotating versions on every build when data and computation didn't change creates needless orphaned keys, lowers hit rate, and spikes warm-up load.

Conversely, when **value semantics change** or an old key layout risks tenant collisions, changing the namespace/key format is an essential isolation safeguard to avoid serving wrong data. Old-key cleanup follows verified cutover—it never substitutes for fixing key logic.

### Example of Clear Version Naming

```text
cache:product:keyfmt-v3:projection-v2:t42:p17:vi-VN
cache:shipping:keyfmt-v4:rules-v17:t42:zone3:12packages
```

This convention helps operators tell which version needs cleanup. Longer keys also occupy more memory, so keep prefixes concise yet clear and measure real usage rather than adding every version type when unused.

## 4. Lifecycle of a Cache Namespace

A namespace should have explicit management states rather than just "old" and "new":

1. **PLANNED:** define new key/value format, TTL, migration, and rollback plan.
2. **ACTIVE_WRITE:** new version has writers and readers, potentially alongside the old version.
3. **READ_ONLY_LEGACY:** old keys still serve readers, while old write paths are stopping or narrowing.
4. **DRAINING:** stop routing new requests to old readers; wait for in-flight requests/jobs and the rollback window.
5. **RETIRED:** verified no valid consumers remain for the old namespace.
6. **CLEANUP_PENDING:** eligible for cleanup, deletion not yet run.
7. **CLEANED:** reclaimed to target with evidence/metrics, without assuming every single key vanished if TTLs or exceptions remain.

```mermaid
flowchart LR
    A["PLANNED"] --> B["ACTIVE_WRITE"]
    B --> C["READ_ONLY_LEGACY"]
    C --> D["DRAINING"]
    D --> E{"Readers / writers / rollback window finished?"}
    E -- "No" --> D
    E -- "Yes" --> F["RETIRED"]
    F --> G["CLEANUP_PENDING"]
    G --> H["CLEANED / VERIFIED"]
```

No caching tool automatically tracks these states. They belong to application deployment and operations.

### Crucial Invariant

> A version may transition to *RETIRED* only when every code path creating or using keys of that version has stopped or is safely controlled.

In particular, if operators can still roll back from the new release to the old release, deleting all old keys might not corrupt data, yet can trigger a rollback cache-miss storm. Some systems retain old keys for a reasonable window or accept rollbacks with controlled warm-up.

## 5. Safe Wait Window Before Starting Cleanup

You cannot decide simply by "deploy finished + 1 hour." Consider:

- Rolling deployment: how long old pods/instances remain alive.
- Max duration requests can run while holding old key references.
- Batch jobs, consumers, or queues with large lag.
- Retries and dead-letter replays that may re-run old code/logic.
- Rollback policies and cache-warming needs when reverting.
- External clients directly accessing the cache (if architecture permits).
- Failover, snapshot restore, or backup procedures that may resurface old entries.

When every duration has a **known upper bound**, a minimum wait budget can be written as:

\[
T_{\text{wait}} \ge
\max(T_{\text{rollout}},T_{\text{inflight}},T_{\text{consumer-lag}},T_{\text{rollback}})
+ T_{\text{safety}}
\]

This is only a planning formula. If a worker can hang unboundedly, a queue can replay months later, or rollbacks are un-bounded, **you cannot deduce a safe cleanup time merely by adding durations**. Switch mechanisms: build version-aware consumers, fence old writers, enforce deadlines, or design rollback strategies that read from origin.

### Timing Example

A system replaces `product:keyfmt-v2:*` with `product:keyfmt-v3:*`:

- Rollout finishes in at most 30 minutes.
- Old requests take at most 5 minutes.
- Consumer backlog is monitored and bounded to 45 minutes.
- Policy permits rollback for 2 hours.

Even once the new release runs on 100% of replicas, **retention must cover at least the 2-hour window** plus a suitable safety margin, and only when worker/consumer bounds truly hold. Never treat fixed numbers as universal rules for every system.

## 6. Classifying Cleanup Strategies

Multiple mechanisms can work together:

| Strategy | How It Works | When Appropriate | Limitations |
| --- | --- | --- | --- |
| **Natural TTL** | Old keys expire via configured TTL | Entries have finite TTLs and count does not cause immediate memory pressure | Occupies RAM long after disuse; fails if TTL is absent |
| **Namespace/version change** | New readers use new prefix/generation | Key or value meaning changed | Only isolates old keys; **does not delete them** |
| **Deferred cleanup job** | Job clears old prefix after confirming no old readers | Many old keys; need controlled memory reclamation | Needs rate limits and safety conditions |
| **Manifest/index** | Record list of keys per generation and references | Need exact group deletion; large key count | Index itself can drift; adds write/memory overhead |
| **Versioned pointer** | Track active generation pointer; other generations become cleanup candidates | Datasets/snapshots with explicit versions | Pointer must be trustworthy; handle rollbacks and old readers |
| **Capacity eviction** | Provider drops entries on memory shortage | Safety net against full cache | Cannot tell orphaned keys from hot keys; not a cleanup plan |

**Rule:** assign default TTLs to regenerable keys and add active cleanup when old data exceeds memory budgets, without blindly wiping everything just because a prefix doesn't match the latest release.

## 7. TTL Is the First Line of Defense

Suppose `v2` keys always carry a 10-minute TTL from write time. Once all `v2` writers stop, entries with finite TTLs stop being valid after the appropriate TTL interval.

However:

1. If one `v2` writer is still running, it can **create or extend** keys, pushing expiration forward.
2. With `expire-after-access` in local caches, frequently read keys live longer than expected.
3. If Redis keys lack expiry (`PTTL = -1`), TTL never reclaims them.
4. Expired entries can temporarily consume memory before physical backend reclamation.
5. Old-version keys with long TTLs may outlast memory budgets or span multiple deployments.

When creating new keys, set **TTLs per data group** and consider maximum TTL caps. Version-immutable data may live longer if reuse is high, yet still requires eviction to bound capacity.

### Inspecting TTL Before Cleanup

```redis
PTTL cache:product:keyfmt-v2:t42:p17
TTL cache:product:keyfmt-v2:t42:p17
```

Redis returns `-1` when a key exists with **no expiry**, and `-2` when the key is gone. Never mistake `-1` for "one second left." Measuring the share of old-version keys with no TTL exposes prolonged memory leaks.

**Warning:** shortening TTLs en masse on old keys before rollout finishes causes old replicas to miss, reload heavily, and spike DB load. Use TTL changes only as part of a safe transition plan.

## 8. Designing Namespaces for Accurate Cleanup

A cleanup-friendly key structure:

```text
cache:product:keyfmt-v3:{tenantId}:{productId}:{locale}
```

Allows targeting a clean namespace:

```text
cache:product:keyfmt-v2:*
```

Yet prefixes alone are insufficient if key construction is unmanaged:

- Another service may accidentally share the same prefix.
- A `v2` key may belong to data required to stay longer for business reasons.
- Unescaped special characters in tenant/IDs can make patterns match more broadly than intended.
- A `v2` segment mid-key might be a **data version**, not a cache format version.
- On Redis Cluster, keys span hash slots and nodes; one node does not represent the entire cluster.

**Standardize:** cache name, key format version, environment, tenant scope, zero sensitive data in key names, value type, and TTL policy. Document **patterns permitted for cleanup** alongside who/what authorizes state transitions.

### Avoid Prefix-Reuse Collisions

Never reuse `keyfmt-v2` for a new format just because a counter wrapped or a rollback occurred. If old keys survive, two formats share identical names and trigger deserialization/display bugs. Use meaningful versions or non-reusable generations over the cache's lifetime.

## 9. Safe Version-Migration Architecture

A deployment pattern needing no old-key reads after completion:

```mermaid
sequenceDiagram
    participant Deploy as Release coordinator
    participant Old as v2 Application
    participant New as v3 Application
    participant Redis as Redis
    participant DB as Origin
    Deploy->>New: Deploy v3 with new namespace
    New->>Redis: GET keyfmt-v3
    Redis-->>New: Miss
    New->>DB: Load and verify revision
    DB-->>New: Valid version
    New->>Redis: SET keyfmt-v3 TTL
    Deploy->>Old: Drain v2 requests/workers
    Old-->>Deploy: v2 readers/writers stopped
    Deploy->>Deploy: Rollback window closes and verified
    Deploy->>Redis: Rate-limited cleanup of keyfmt-v2
    Redis-->>Deploy: Counters/ack
```

Separate three activities:

1. **Switch readers** to new keys.
2. **Stop writers** producing old keys.
3. **Clean old storage** after safety verification.

Never merge all three into one deploy step without rollback and observability. Separating phases makes it easy to halt cleanup if unexpected old-version requests appear.

## 10. Redis: Why Not Use `KEYS` for Bulk Deletion?

Dangerous approach:

```redis
KEYS cache:product:keyfmt-v2:*
```

`KEYS` scans the entire keyspace in a way that can severely block large Redis instances. Never use it for production cleanup, even with an apparently specific pattern.

A better approach without a manifest is **incremental `SCAN`**, processing small batches and freeing memory asynchronously via `UNLINK`:

```text
SCAN cursor MATCH cache:product:keyfmt-v2:* COUNT 200
  -> receive new cursor + batch of keys
  -> verify group is still eligible for cleanup
  -> UNLINK selected keys (in small batches)
  -> throttle rate by CPU, latency, and memory
  -> loop until cursor = 0
```

**Understand exact semantics:**

- `COUNT 200` is a **work hint**, not a guarantee of returning exactly 200 keys.
- A batch may return 0 keys even when the cursor is not yet 0.
- Keys can appear more than once across the scan; deletion must be idempotent.
- Concurrent key changes mean `SCAN` is not an immutable snapshot.
- A scan guarantees observing elements present throughout the entire cycle; **never assume every key created/removed mid-scan is handled consistently**.
- On Redis Cluster, scan across relevant primaries/partitions using cluster-aware tools/drivers; scanning one node misses the rest of the cluster.

`UNLINK` removes key names from the keyspace and reclaims memory asynchronously where suitable, reducing blocking for large values compared to synchronous `DEL` in certain cases. It does not mean OS RAM drops immediately by total `MEMORY USAGE`, as allocators/RSS may retain arenas.

**Never issue an unbounded multi-key delete**: batch operations and monitor response times, pending-free queues, memory, CPU, and replication/persistence lag.

## 11. Redis: Dry-Run Workflow Before Deleting

A cleanup job should support **observe-only (dry-run) mode** before enabling deletion:

1. Confirm namespace `keyfmt-v2` is in `RETIRED` state per deployment record.
2. Log context: active release, old replica count, consumer lag, rollback window expiry.
3. Use bounded `SCAN` to sample keys matching the pattern.
4. Inspect metadata: prefix, tenant scope, TTL, value type, embedded envelope version.
5. Measure counts and estimate reclaimable bytes from `MEMORY USAGE` on a controlled sample.
6. Cross-check against any **retained key** allowlist/exceptions.
7. Confirm QPS headroom, Redis latency, and origin capacity in case misses occur.
8. Switch to execute mode only after checks and prerequisites pass.

Example safe operational log:

```text
job=cleanup-v2
mode=dry-run
namespace=cache:product:keyfmt-v2
redis_cluster=cache-prod-eu
retired_state=verified
sampled_keys=10000
estimated_total_keys=480000
estimated_reclaimable_mib=720
legacy_reader_count=0
legacy_writer_count=0
cleanup_permitted=false
reason=rollback_window_not_finished
```

All values are illustrative. Never print raw keys containing user identifiers or tokens into logs. To investigate a key, use access-controlled hashes/trace IDs instead of pushing sensitive data into metric labels.

## 12. Deletion Must Check Validity at Execution Time

A common race:

1. `SCAN` job discovers keys under the `v2` prefix.
2. A `v2` rollback process starts reusing that namespace.
3. Job runs `UNLINK` based on stale scan results.
4. Active `v2` caches get deleted while serving requests, spiking misses and origin load.

Worse, checking version only before starting the scan does not prevent changes **between check and deletion**. Use generation management/leases/writer fencing or strong state checks right during deletion.

Measures to apply:

- **Deployment invariants:** prohibit launching old versions once a namespace enters cleanup. On rollback, use a new generation or halt cleanup via coordination.
- **Generation tokens:** cleanup jobs and deployment coordinators share a state version; jobs abort if the token changes.
- **Fence write rights:** old writers are blocked on write/config paths before deleting the namespace.
- **Canary:** clean a narrow slice and verify zero legacy reads/writes before widening.
- **Delete only keys owned by the old namespace:** avoid loose patterns like `product:*:v2:*` when other groups collide.

Under strict concurrency requirements, state checking and deletion should belong to an atomic/synchronized mechanism **coordinated with the key-creating system**, rather than reading a Redis flag and calling `UNLINK` separately. Redis Lua is atomic only across operations inside Redis; it cannot stop an external app process from starting an old release.

## 13. Pseudocode Example for a Bounded Cleanup Worker

The pseudocode below is intentionally provider-agnostic to clarify sequence. `scanBatch`, `unlinkBatch`, and `generationStillRetired` must be implemented safely by the application.

```java
public CleanupReport cleanup(CleanupPlan plan) {
    plan.requireApprovalAndVerifiedRetirement();

    String cursor = "0";
    long examined = 0;
    long removed = 0;

    do {
        // Check version-transition state and eligibility to continue.
        if (!registry.generationStillRetired(
                plan.namespace(), plan.retirementToken())) {
            throw new CleanupPausedException("Generation reactivated");
        }

        ScanBatch batch = redis.scanBatch(
            cursor, plan.exactOldPrefix() + "*", 200);
        cursor = batch.nextCursor();

        for (String key : batch.keys()) {
            if (!plan.matchesExactNamespace(key)) {
                continue;
            }

            examined++;

            if (plan.dryRun()) {
                reportSampleWithoutRawKey(key);
                continue;
            }

            // Delete only when no allowed exceptions/readers apply.
            if (plan.isAllowedToDelete(key)) {
                removed += redis.unlink(key); // 0 or 1 per outcome
                rateLimiter.acquire();
            }
        }

        metrics.recordProgress(examined, removed);
    } while (!"0".equals(cursor));

    return new CleanupReport(examined, removed);
}
```

**Important pseudocode limits:**

- It illustrates ordering, **not atomic retirement-to-delete guarantees**. Checking state before a batch still leaves a race window against rollbacks or old writers. Production systems need invariants blocking namespace reactivation during cleanup or proper fencing.
- `rateLimiter.acquire()` sits after deletion here; real implementations should throttle **before issuing commands** and budget `SCAN` calls too.
- `UNLINK` returns unlinked key counts; that does not mean exact measured RAM drops immediately.
- On Cluster, `scanBatch` must track cursors per node/partition rather than naively using a single cluster-wide cursor.
- `COUNT` is not a guaranteed return size; never use an empty batch as the loop termination condition.
- Add checkpoints, backoff retries, time budgets, cancellation tokens, telemetry, and alerts if keys keep reappearing unexpectedly.

In production, run tested external schedulers/CLIs with dry-run and rate limits; never launch full-Redis cleanup scans inside HTTP request handlers.

## 14. Cleaning Up via Manifest or Per-Version Index

When key counts are huge or exact deletion is required, you can maintain a management structure:

```text
cache:gen:42:keys  -> key set belonging to generation 42
cache:gen:43:keys  -> key set belonging to generation 43
cache:gen:current  -> 43
```

Idea: whenever creating an entry in generation 42, record the key's identity in the manifest set. Once generation 42 retires, a job iterates the manifest to clean that exact set.

**Pros:**

- Avoids scanning every Redis key just to locate the old namespace.
- Easy to gauge entry counts per generation when the manifest is kept accurate.
- Easy to schedule and checkpoint cleanup.

**Cons and risks:**

- Every entry write updates both cache and manifest, causing write amplification and extra memory.
- Writing the key successfully while manifest registration fails leaves keys orphaned.
- Evicted or TTL-expired keys remain in the manifest, creating nonexistent targets.
- Manifests can grow huge, turning into hot keys with costly iteration/updates.
- If a manifest is lost or inconsistent, fall back to prefix scans or reconciliation.

When accuracy matters, enforce atomicity/repair between manifest and cache inside Redis, or accept best-effort manifests paired with periodic audits. Never assume a large Redis set guarantees "holding only currently existing keys."

## 15. Redis Cluster: Cleanup Is Not a Single-Node Scan

In Redis Cluster, keys distribute across hash slots and primary nodes. Calling `SCAN` on one connection to one node iterates only that node's keyspace per command semantics.

Cluster-aware cleanup requires:

1. Enumerating target primary nodes/partitions at start time using valid admin tools/drivers.
2. Managing cursors and progress **per node**, never one shared cursor.
3. Handling topology changes mid-scan: slot migrations, failovers, node restarts.
4. Throttling QPS/CPU per node and cluster-wide.
5. Halting or rescanning portions when full namespace coverage cannot be proved.
6. Monitoring per-node memory; cluster-wide averages can hide one nearly full shard.

If namespaces use Redis hash tags like `{tenant-42}` to pin a group to one slot, remember hash tags affect **key placement**, not automatic expiration or deletion on generation bumps. Never pin an entire module's data to one hash slot solely to simplify cleanup, as that creates hot shards.

## 16. Caffeine and Multiple JVM Instances

Caffeine is a JVM-local cache. When changing key formats:

```text
Instance A: old Caffeine v2 in heap
Instance B: new Caffeine v3
Instance C: draining Caffeine v2
Redis L2:   Both keyfmt-v2 and keyfmt-v3
```

Cleaning Redis does not clear Caffeine L1. Each instance has its own lifecycle and TTLs.

Handling:

- Once an old instance terminates completely, its Caffeine memory is reclaimed by the process lifecycle.
- New instances will not load the old namespace if new key formats are cleanly partitioned.
- If a single JVM holds **both** cache names/namespaces, invalidate the old cache once old readers stop. `invalidateAll()` in Caffeine or `Cache.clear()` in its adapter affects only that cache scope.
- When update events exist, avoid conflating source-change invalidation with old-generation cleanup.
- Never treat Redis cleanup as proof L1 caches are clean; track memory/entries and read paths per instance.

### Spring Cache Notes

Spring Cache relies on cache names and keys defined via `@Cacheable`, `@CachePut`, or `@CacheEvict`/`CacheManager`. Example isolating cache names by schema:

```java
@Cacheable(cacheNames = "product-details-v3",
           key = "#tenantId + ':' + #productId + ':' + #locale")
public ProductDto readProduct(
    String tenantId, String productId, String locale) {
    return repository.load(tenantId, productId, locale);
}
```

Switching cache names from `product-details-v2` to `product-details-v3` avoids mixing incompatible value schemas. When `RedisCacheManager` prepends cache-name prefixes, inspect **the exact prefix generated by your serializer/manager** before planning cleanup. Keys like `product-details-v2::*` are illustrative only, not guaranteed in all configurations.

`cacheManager.getCache("product-details-v2").clear()` carries provider-specific semantics and costs, potentially sweeping broadly or running configured scans. Never run it in production without verifying scope, Redis impact, and whether old readers still exist.

## 17. "Unreferenced" Keys That Must Still Be Retained

Some scenarios call for **intentional retention**:

- **Rollbacks:** operations must be able to revert to an old release within a defined window.
- **Serving legacy API versions:** un-migrated clients remain on paths served by older caches.
- **Replay jobs:** jobs running legacy logic remain permitted for audits.
- **Immutable snapshots:** calculations under old `rulesVersion` or `datasetVersion` are still requested to reproduce history.
- **Controlled debugging:** preserved entries kept to investigate an active incident, if security and retention policies allow.

In these cases, never conclude "differs from current version = orphaned." Maintain a **reference registry/manifest or policy** specifying which versions remain active for which flows and for how long.

Crucially, business data needing long-term retention must not rely solely on caches: caches evict and are not durable storage. When historical reconstruction is required, an authoritative store must persist the corresponding snapshots/versions.

## 18. Orphaned Data Risks Beyond Memory

Cleanup goals go beyond reclaiming RAM:

1. **Privacy/permission leaks:** old keys may hold sensitive identifiers or legacy schemas requiring deletion compliance.
2. **Serializer incompatibility:** old apps misreading new keys (or vice versa) trigger decoding failures.
3. **Cache pollution:** orphaned keys consume capacity, evicting hot new keys and raising DB load.
4. **Higher backup/replication overhead:** bloated key counts burden persistence and replica sync.
5. **Harder incident triage:** old namespaces mixed with new ones obscure metrics and admin inspection.
6. **Untested rollback paths:** wiping keys without checking fallback/warm-up causes unexpected latency spikes on rollback.

**Security rule:** when data deletion is mandated by legal or security policy, never treat cache TTL as the sole deletion mechanism if data persists in replicas, backups, logs, or L1. Use an approved, verified deletion process across all relevant storage locations.

## 19. Accurately Measuring Reclaimed Capacity

After deleting 100,000 keys, Redis memory does not automatically drop by the exact sum of their `MEMORY USAGE`. Metrics mean different things:

| Metric | What to Understand |
| --- | --- |
| Keys matching old prefix | Scale of cleanup candidates; `SCAN` is not an immutable snapshot |
| Keys successfully `UNLINK`ed | Keys removed from keyspace; some may have vanished earlier |
| Sampled `MEMORY USAGE` | Estimated per-key/value memory per Redis accounting |
| `used_memory` | Memory tracked by Redis, including non-dataset overhead |
| `used_memory_rss` | OS resident memory; allocators/fragmentation can delay drops |
| Eviction count | Whether eviction pressure eased for active keys |
| Post-cleanup cache hits/misses | Whether cleanup caused surprise misses for old readers |
| DB/API origin QPS | Whether deleted keys triggered origin reloads |
| Redis latency and CPU | Whether the job slowed request lookups |
| Replication/persistence lag | Whether deletes strained replication or AOF/RDB writes |

**Estimate reclaimable bytes before deleting**:

\[
M_{\text{eligible}} \approx K_{\text{eligible}}
\times E[B_{\text{per-entry}}]
\]

Expected per-entry size must come from a sample **representative of old-version keys**, not the overall Redis average if namespaces store vastly different payloads.

**Measure after cleanup:** compare memory over time under comparable load, accounting for memory not yet returned to the OS. Never claim "reclaimed X MiB" solely from key count × theoretical size; distinguish estimates from real measurements.

## 20. How Cleanup Can Cause a Cache Stampede

Suppose 40 `v2` replicas remain live and a job deletes 200,000 `v2` keys in 10 seconds. Every replica keeps serving `v2` requests, triggering thousands of concurrent misses and DB reloads. The fallout can outweigh the RAM cost of orphaned keys.

**Mitigations:**

- Confirm **zero `v2` readers remain** before deleting.
- If emergency early deletion is forced, cap batch/QPS rates and prepare origin defenses.
- Use per-instance single-flight/request coalescing for hot keys; coordinate across instances if needed.
- Cap concurrent loads and apply DB/API timeouts.
- Never wipe an entire namespace at once while old clients linger; clean per tenant or verified slice.
- Track DB QPS, p95/p99 latency, and error rates; auto-pause the job if thresholds breach.

For keys the new app truly stopped accessing, deletion causes no direct misses. Rollouts, rollbacks, and rare read paths are why you prove it rather than guessing.

## 21. Phased Post-Version-Change Cleanup Plan

A reliable operational workflow:

### Phase A — Pre-Release Design

1. Define namespace versioning and new-key creation rules.
2. Ensure new keys carry proper TTLs/eviction rather than living forever by default.
3. Inventory all old-namespace readers and writers, including workers and jobs.
4. Plan rollback paths and temporary memory budget while both versions coexist.
5. Define cleanup metrics and auto-pause thresholds.

### Phase B — Cutover

1. Roll out application reading/writing the new namespace.
2. Monitor whether any instance still reads/writes old keys.
3. Drain legacy workers/jobs and old backlogs with deadlines.
4. Observe `v3` hits/misses and memory growth across both key sets.
5. Do not run cleanup before cutover state is verified.

### Phase C — Eligibility Verification

1. Confirm zero valid `v2` readers/writers remain.
2. Close the rollback window, or ensure rollback uses the new namespace/reloads from origin.
3. Run dry-run `SCAN` or manifest reconciliation.
4. Review estimated bytes, deletion rate, and per-tenant risks.
5. Approve a versioned, scoped cleanup plan.

### Phase D — Throttled Cleanup

1. Canary-clean a small batch of eligible keys.
2. Monitor QPS, latency, errors, memory, and unexpected misses.
3. Ramp batch size carefully within defined thresholds.
4. Checkpoint progress per shard/node with idempotent retries.
5. Pause immediately if legacy readers/writers appear or generation state shifts.

### Phase E — Verification and Closure

1. Run a follow-up scan/audit once stable if needed.
2. Confirm no paths regenerate old keys.
3. Record key counts and memory, distinguishing actual vs. estimated figures.
4. Verify hit rates and DB load post-cleanup.
5. Mark namespace `CLEANED` with evidence and decision log.

You cannot replace this entire workflow with a single broad delete command and expect safe recovery from data loss or origin overload.

## 22. Lab Exercise: Versioning the Search-Result Cache

A Spring Boot system has:

- Shared Redis L2 across 12 instances, each with Caffeine L1.
- `v4` keys: `search:keyfmt-v4:{tenant}:{filterDigest}`.
- `v5` keys: `search:keyfmt-v5:{tenant}:{locale}:{filterDigest}:{indexVersion}`.
- 800,000 `v4` keys, sampled `MEMORY USAGE` averaging 1.2 KiB/entry.
- `v4` TTL is 30 days; some older keys lack TTL due to a past misconfiguration.
- `v5` rollout takes 40 minutes; rollback is permitted for 3 hours.
- One queue consumer can lag on events up to 90 minutes.
- Redis Cluster spans multiple primaries.
- System must keep API p95 within budget while avoiding DB read spikes.

### Questions

1. Why shouldn't you delete all `search:keyfmt-v4:*` keys as soon as the first `v5` instance starts?
2. Which conditions must be checked before marking namespace `v4` as `RETIRED`?
3. Estimate `v4` key dataset memory in MiB from the average measurement; why isn't this the exact RSS bytes freed after deletion?
4. Should you rely on natural TTL, active cleanup, or both?
5. Design a safe scan-and-delete plan on Redis Cluster.
6. If one Caffeine L1 instance still holds `v4` entries, does cleaning Redis free that heap memory?
7. If an old worker unexpectedly resumes writing `v4`, what should the cleanup job do?
8. List metrics and automatic pause conditions for cleanup.

### Reference Hints

**1.** Old instances remain live during rolling deployment, rollback window, and 90-minute consumer lag. Early deletion causes misses or faulty interactions with active `v4` workers.

**2.** Verify all old readers/writers drained, rollback window closed or safe rollback exists, old backlogs finished, and no uncontrolled path generates `v4` keys. Never rely solely on "no `GET`s for 5 minutes."

**3.** Estimated dataset size:

\[
800{,}000\times 1.2\ \text{KiB}
=960{,}000\ \text{KiB}\approx 937.5\ \text{MiB}
\]

This estimates sampled `MEMORY USAGE`; RSS, allocator arenas, replication buffers, and global overhead do not shrink 1:1.

**4.** Natural TTL gradually reclaims bounded keys; active cleanup handles 30-day keys and missing-expiry keys once eligible. Throttle load and never delete before transition completes.

**5.** Dry-run and sample by namespace; track cursors per primary, use small batches, `SCAN MATCH` paired with `UNLINK` and rate limits; checkpoint progress, handle topology changes, and run final verification. Patterns must be exact, with zero new-generation keys reusing that prefix.

**6.** No. Redis and Caffeine store separately; live Caffeine instances rely on TTL/invalidation or process termination. Once `v4` instances stop, their cache memory is reclaimed with the process.

**7.** Pause cleanup immediately, alert, and investigate the old writer path; do not keep scanning under broken assumptions. Deployment/fencing must prevent retired namespaces from reactivating uncontrolled.

**8.** Redis p95/p99 latency, CPU, `used_memory`/RSS, replication lag, `unlink`/`scan` QPS, DB QPS, cache hit/miss rates, legacy reader/writer counts, reclaimed memory, `v4` key count, and job errors. Pause on renewed `v4` activity, origin overload, latency budget breaches, or retirement-state changes.

## 23. Acceptance Checklist for Old-Version Cleanup

- [ ] Key format/schema/rules/dataset/generation versions precisely defined.
- [ ] All old-key readers and writers, including jobs/consumers/replays, inventoried.
- [ ] Retention policy and rollback window explicitly documented.
- [ ] Verified zero valid consumers remain before marking `RETIRED`.
- [ ] Cleanup plan uses narrowly scoped prefixes/manifests free of sensitive data.
- [ ] Dry-run completed with key samples, sizes, TTLs, and estimated reclaimable bytes.
- [ ] Redis scanned via bounded methods; `KEYS` prohibited across production.
- [ ] On Redis Cluster, handles all nodes, cursors, and topology changes.
- [ ] Batch caps, rate limits, checkpoints, retries, and pause triggers configured.
- [ ] Mechanisms block old writers or rollbacks from breaking cleanup invariants.
- [ ] Accounted for Caffeine L1, Redis L2, and other cache/replica tiers.
- [ ] Tested canary, miss-storm resilience, and data-source recovery.
- [ ] Measured actual reclaimed memory plus changes in hit rate, source QPS, and latency.
- [ ] Verified zero old-key regeneration after completion.
- [ ] Audited/logged cleanup scope, results, and operational decisions.

## Conclusion

Changing cache key versions is essential to isolate incompatible formats, rules, and values, yet leaves behind **keys no longer referenced by the new application**. These can bloat capacity, trigger evictions, raise operational cost, and obscure observability.

A sound cleanup process verifies **no valid readers/writers remain**, respects rollout and rollback windows, uses TTLs/manifests or bounded `SCAN`–`UNLINK`, defends against races, and re-verifies memory alongside data-source impact. Managing version lifecycles as part of invalidation allows **DATA_CACHING** systems to cut latency and origin load while maintaining correctness, freshness, and capacity budgets.
