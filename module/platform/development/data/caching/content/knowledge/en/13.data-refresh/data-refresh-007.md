# Preventing Multiple Processes from Warming the Same Dataset Concurrently

## 1. Why Does Cache Warm-Up Become a Concurrency Problem?

In the **DATA_CACHING** module, caches reduce latency and source load while still requiring control over correctness, freshness, and capacity. **Cache warming** is proactively populating data expected to be heavily read before live traffic arrives. Common scenarios include after deploying a new release, a cluster restart, or ahead of a major campaign when the application wants catalogs, configurations, popular products, or aggregations pre-populated.

Suppose a service runs **8 Spring Boot instances**, each JVM having Caffeine L1 and the cluster sharing Redis L2. At startup, each instance runs a task to "preload 50,000 popular products." Without coordination, all eight processes fetch the list, read the database, and write to Redis simultaneously. Redis ends up holding one copy per key, yet the authoritative source absorbed massive duplicate reads.

That is **concurrent warm-up**: multiple independent processes warming **the exact same dataset** or data generation simultaneously. The damage includes amplified DB QPS, connection-pool pressure, slower startups, cache write contention, and the risk of a slow process overwriting newer values with stale ones.

Never declare "the cache is warm" just because keys appeared. A proper warm-up must answer:

- **Which dataset?** Dataset, tenant, locale, schema version, and source version must have clear identifiers.
- **Who loads?** One owner or explicitly owned shards; redundant processes do not repeat the work.
- **How is it loaded?** Bounded concurrency, batching, QPS, and memory; resilient to partial failures.
- **When may it be used?** Is the dataset complete and valid per contract before marking `READY`?
- **What if data changes mid-load?** Old workers must never publish over newer versions.

Key insight: **process locking only curbs duplicate work; version protection and publication semantics are separate problems.**

## 2. Quantifying Duplicate Loading and Distinguishing Miss Causes

Suppose **N = 50,000 keys** must be warmed and **P = 8 processes** boot simultaneously. If every process loads everything independently with no cache hits and one source read per key, source load approaches:

\[
Q_{\mathrm{duplicate}} = P \times N = 8 \times 50{,}000 = 400{,}000.
\]

If only one worker runs once, ideal load is **50,000 reads**, cutting the amplification factor from 8 down toward 1. This is an illustrative calculation, not a benchmark: batch queries, retries, cache hits, and source mutations change real numbers.

| Phenomenon | Root Cause | Priority Mitigation |
| --- | --- | --- |
| **Concurrent warm-up** | Multiple processes independently loading **the same dataset** | Task deduplication, leader/lease, owned sharding |
| **Hot-key cache stampede** | Many requests missing **a single key** together | Per-key single-flight, atomic loader, or suitable lock |
| **Expiration avalanche** | Many keys hitting TTL close together | TTL jitter, scheduled refresh, and source load caps |
| **Scan pollution** | Bulk loading keys unlikely to be re-read | Hot-set selection, batch bypass, or proper admission |
| **Stale resurrection** | Old loader SETs after invalidation / newer version publish | Generation, version, and conditional publish |
| **Cache penetration** | Repeatedly querying non-existent keys | Negative caching, input validation, rate limiting |

Caffeine's **single-flight** coalesces concurrent requests for the same key within one JVM, yet does not solve "eight processes all loading 50,000 keys." Conversely, locking the whole batch does not stop live user requests from missing keys not yet loaded.

Beyond total source reads, monitor **peak QPS**. Even a single worker loading too aggressively can saturate the database; deduplication must go hand in hand with rate limiting.

## 3. Timeline: Why an Atomic `SET` Is Still Insufficient

A buggy implementation runs the same function on every instance:

~~~java
// Anti-pattern: every instance executes this.
void warmOnStartup() {
    for (String key : repository.listPopularKeys()) {
        ProductDto product = repository.load(key);
        redisTemplate.opsForValue().set(key, product);
    }
}
~~~

~~~mermaid
sequenceDiagram
    participant A as Instance A
    participant B as Instance B
    participant C as Redis
    participant D as Authoritative source
    A->>D: Fetch hot key list
    B->>D: Fetch same list
    A->>C: GET K1
    B->>C: GET K1
    C-->>A: MISS
    C-->>B: MISS
    A->>D: LOAD K1
    B->>D: LOAD K1
    D-->>A: v1
    D-->>B: v1
    A->>C: SET K1 = v1
    B->>C: SET K1 = v1
    Note over C,D: Duplicate source reads despite atomic SET
~~~

An even worse race can happen:

~~~text
T1: A reads product 42 = v1, pauses before SET.
T2: Authoritative source commits product 42 = v2.
T3: B reads v2 and SETs v2.
T4: A wakes up and SETs v1.
T5: Cache holds v1 even though source is at v2.
~~~

Redis executing each `SET` atomically on the server **does not make the `GET → DB → SET` sequence a cross-system transaction**. Two processes can both read the source and write out of order.

## 4. Defining a Warm-Up Task Precisely Enough

Without defining **the unit of work**, locks become either too coarse or too narrow.

~~~text
dataset       = popular-products
tenant        = t7
locale        = vi-VN
schema        = v3
sourceVersion = 1842
taskId        = warmup:popular-products:t7:vi-VN:v3:1842
~~~

Two workers handling **the same `taskId`** duplicate work if targeting the same source snapshot. However, two workers loading **versions 1842 and 1843** are not necessarily duplicates: the newer version must publish over the older one.

Identifiers should include dimensions that truly change output: dataset, tenant, locale, filter/scope, schema, source snapshot/version, and shard if partitioned. Never put credentials or sensitive raw tokens into keys.

Operational invariants:

1. **Ownership:** each task or shard has at most one recognized owner while a lease holds under normal coordinator operation.
2. **Completeness:** never mark `READY` before passing mandatory data verification checks.
3. **Monotonic publication:** old workers never roll the active pointer back to a lower version.
4. **Recoverability:** a dead worker never leaves permanent locks or fake `READY` states.
5. **Bounded load:** shard count, source QPS, entry count, and memory stay within budget.
6. **Correctness:** warm-up never breaks versioning, tenant isolation, or invalidation semantics.

You cannot prove these invariants simply by counting keys in Redis at the end of a job.

## 5. Comparing Three Coordination Strategies

| Strategy | How It Operates | Best Fit | Risks to Manage |
| --- | --- | --- | --- |
| **Single leader/owner** | One process warms the whole dataset/version | Moderate sets, simpler operations | Long job; lost lease; single bottleneck |
| **Owned shards** | Hash or range split; each shard has one owner | Large sets needing bounded parallel load | Duplicate/missing shards, aggregate `READY`, total QPS |
| **Deduplicated job queue** | One job ID per dataset/version; workers claim and retry | Long jobs, checkpoints, multiple triggers | At-least-once delivery, ack/retry, idempotency, fencing |

You can also use a **dedicated data pipeline** to build cache snapshots instead of having every application instance run warm-up at startup. Applications then read published snapshots or load a small local hot set from Redis.

Never promise "exactly once" across crashes, network partitions, or retries: a more realistic goal is **preventing duplicate loads in normal paths, supporting idempotent retries, and rejecting stale publications**.

## 6. Job States and the `READY` Boundary

A job should have observable states:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> WARMING: Ownership claimed
    WARMING --> VERIFYING: Batches written
    VERIFYING --> READY: Complete data, version verified
    WARMING --> FAILED: Error or lost ownership
    VERIFYING --> FAILED: Verification failed
    FAILED --> WARMING: Retry / takeover
    READY --> RETIRED: Newer generation published
    RETIRED --> [*]
~~~

**`WARMING` is not `READY`.** Having 12,000/50,000 entries `SET` does not mean readers may treat the snapshot as complete.

Readers can: stay on the **previously published generation**, fall back to the source for missing keys within rate limits, or return not-ready if the data contract demands a complete snapshot. Explicitly document the partial-read policy instead of marking success as soon as the job begins.

A `READY` state should bind to **dataset, `sourceVersion`, generation ID, shard count, and verification outcome**—never use a single global boolean across all tenants or versions.

## 7. Redis Lease: Claiming Load Ownership by Task ID

One coordination option uses Redis **`SET NX PX`** for a lease:

~~~redis
SET warmup:lock:popular-products:t7:vi-VN:v1842 "unique-owner-token" NX PX 30000
~~~

**`NX`** writes only if the lock key is absent; **`PX 30000`** sets a 30-second expiry. The owner token must be unique per acquisition attempt—never a shared constant string across workers.

Logic flow:

~~~text
if activeVersion >= requestedVersion:
    return ALREADY_READY

if not tryAcquireLease(taskKey, token, leaseTtl):
    return ALREADY_RUNNING

try:
    if activeVersion >= requestedVersion:  # re-check AFTER acquiring lease
        return ALREADY_READY
    loadAndVerify(targetVersion)
    publishIfNewer(targetVersion)
finally:
    releaseOnlyIfTokenMatches(token)
~~~

**Why re-check `READY`?** A and B can both see unfinished state; A grabs the lease first, finishes, and releases; B acquires the lease next. Without re-checking state, B repeats A's entire job.

### Never `DEL` Another Owner's Lock

Once A's lease expires, B can acquire the same lock key. If A runs an unconditional `DEL lockKey`, A deletes B's lock. Release must **compare the token and delete atomically**:

~~~lua
-- KEYS[1] = lock key; ARGV[1] = owner's token
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Conceptual Spring Data Redis example:

~~~java
String token = UUID.randomUUID().toString();
Boolean acquired = redisTemplate.opsForValue().setIfAbsent(
        lockKey, token, Duration.ofSeconds(30));

if (!Boolean.TRUE.equals(acquired)) {
    return; // Another process owns the task.
}
try {
    // Re-check READY; warm under load limits; verify before publish.
} finally {
    // Execute Lua compare-token-and-delete, NEVER unconditional DEL.
}
~~~

This is **not a complete production implementation**: it omits lease renewal, ownership tracking, durable job state, version/fencing, and retries. With asynchronous Redis replication/failover, master promotion can drop lock state; never treat a single Redis lease as an absolute consensus lock.

## 8. Lease Expiration Does Not Stop an Old Worker

~~~text
T0: A acquires 30-second lease, warms snapshot v1842.
T1: A loads 15,000 keys then hits a 40-second GC pause.
T2: A's lease expires; B claims the same task and begins warming.
T3: B finishes and publishes version v1842 or v1843.
T4: A resumes and tries to write/publish remaining results.
~~~

Two workers can **actually run simultaneously** even while the locking system records only one owner at a time. Therefore:

- Split long jobs into small batches with timeouts and checkpoints.
- When **renewing leases**, extend only if the token still matches ownership; if lost, stop publishing and exit cleanly.
- **Do not rely solely on workers stopping themselves:** pauses or network drops prevent them from knowing the lease lapsed.
- Enforce **fencing/versioning** at the write destination, especially when publishing the active generation.
- Size lease TTLs to cover one unit of work with an upper bound; picking p99 latency only reduces probability rather than eliminating every outlier.
- Track `lease_expired`, `renew_failed`, and post-lease overlap counts.

Safe token-checked unlock **does not stop A from `SET`ting stale data**. It only protects the lock key from being deleted by an expired owner.

## 9. Fencing Tokens, Source Versions, and Non-Regression Rules

Suppose W1 is loading version **1842** while W2 already loaded and published **1843**. If W1 finishes late and writes `active=1842`, readers roll back to stale data.

**Fencing** means the receiver checks a trusted monotonic order/generation before accepting a write. Checking the lease only at job start is insufficient.

~~~text
candidateVersion = 1843
candidateGeneration = gen-1843-run-b

publish:
    require candidateGeneration is VERIFIED_READY
    require candidateVersion > currentActiveVersion
    atomically update currentActiveVersion and activeGeneration
~~~

Conceptual Redis script updating **two metadata keys on the same Redis server/slot**:

~~~lua
-- KEYS[1] = active version, KEYS[2] = active generation pointer
-- ARGV[1] = numeric candidate version, ARGV[2] = generation ID
-- Caller must have already verified candidate readiness.
local current = redis.call("GET", KEYS[1])
if current and tonumber(current) >= tonumber(ARGV[1]) then
    return 0
end
redis.call("SET", KEYS[1], ARGV[1])
redis.call("SET", KEYS[2], ARGV[2])
return 1
~~~

The script updates metadata atomically inside Redis, yet does not merge DB and Redis into one transaction. In Redis Cluster, keys used by one script must reside in **the same hash slot**. Moreover, versions must **increase monotonically from an authoritative source or reliable generator**; local JVM timestamps fail under clock skew, and a higher generation number alone does not prove its contents are fresher.

If the source snapshot lacks consistent versioning or publishers pick arbitrary version values, fencing can still accept an outdated dataset.

## 10. Write to a Staging Generation Before Swapping the Active Pointer

Writing directly into live serving keys exposes readers to mixed old/new versions mid-run. When consistent snapshots are required, use **generation namespaces**:

~~~text
# Currently serving
catalog:{t7:vi-VN}:gen:1842:product:42
catalog:{t7:vi-VN}:gen:1842:product:43
catalog:{t7:vi-VN}:active-version      -> 1842
catalog:{t7:vi-VN}:active-generation   -> gen:1842

# Warming into unpublished staging
catalog:{t7:vi-VN}:gen:1843:product:42
catalog:{t7:vi-VN}:gen:1843:product:43
catalog:{t7:vi-VN}:gen:1843:product:44
~~~

~~~mermaid
flowchart LR
    A["Reader"] --> P["active-generation = 1842"]
    P --> O["Serving dataset v1842"]
    W["Warm-up worker"] --> N["Write dataset v1843 to staging"]
    N --> V["Verify key count, checksum, source version"]
    V -->|"READY, newer version"| S["Atomic pointer swap"]
    S --> P2["active-generation = 1843"]
    P2 --> N
~~~

Key details:

1. **Completeness:** verify key/chunk counts and checksums per contract—not just that the loop threw no exceptions.
2. **Entry lifetime:** if a batch takes 10 minutes yet initial keys have a 5-minute TTL, early keys expire **before `READY`**. Size TTLs for build time plus serving time, or refresh post-publish.
3. **Grace period:** in-flight requests that already read the old pointer continue safely; do not delete v1842 at the instant of swap.
4. **Orphan staging:** crashed workers leave unpublished keys; clean them with TTL/GC without deleting the active generation.
5. **Pointer in L1:** Caffeine may cache the old active pointer; control pointer TTL/invalidation explicitly.
6. **Completeness semantics:** partial datasets with per-key fallback can be valid if explicitly documented; never fake full completeness.
7. **Publish control:** one authoritative step decides the active generation, checking version before advancing the pointer.

Generation staging prevents old workers from mutating new-generation keys, yet **does not automatically make source snapshots consistent**.

## 11. Source Mutates Mid-Scan: Snapshots, CDC, or Best Effort

A warm-up can run for minutes while the source keeps mutating:

~~~text
T0: Worker reads product A = v1.
T1: Admin updates A to v2.
T2: Worker reads product B at the newer state.
T3: Worker publishes a set mixing old A and new B.
~~~

If the system needs a **point-in-time consistent dataset**, scattered individual reads do not constitute a snapshot. Pick an appropriate strategy:

- **Database snapshot:** use source snapshot/export mechanisms with explicit consistency guarantees; avoid holding giant long transactions if they strain the DB.
- **Snapshot + changelog/CDC:** load baseline at mark S, then apply post-S changes up to a controlled watermark before publishing.
- **Best-effort warm-up:** accept per-entry freshness variance backed by TTL/invalidation and fallback; never label it an atomic snapshot.
- **Authoritative read on decision paths:** checkout pricing, inventory holds, and permissions must read/write authoritatively at the source of truth.

**A generation ID created at job start is not automatically a source snapshot version.** To block stale publications, source versioning must have well-defined semantics.

## 12. Sharding Instead of Locking the Whole Dataset for Hours

For huge datasets, one global owner loads too slowly. Shard with a stable hash function:

~~~text
dataset = popular-products
version = 1843
shardCount = 32
shardOf(key) = stableHash(canonicalKey) mod 32
taskId = warmup:popular-products:1843:shard:07
~~~

~~~mermaid
flowchart TD
    J["Generation 1843"] --> Q["32 shard tasks"]
    Q --> W1["Worker A: subset of shards"]
    Q --> W2["Worker B: subset of shards"]
    Q --> W3["Worker C: subset of shards"]
    W1 --> R["Redis staging v1843"]
    W2 --> R
    W3 --> R
    R --> V["Verify required shards"]
    V -->|"READY"| P["Publish generation"]
~~~

Each shard tracks state `PENDING`, `LEASED`, `COMPLETED`, `FAILED`, storing attempt, owner, checkpoint, entry count, and checksum. Retries must be idempotent. The hash function must be stable across app/language versions—never use runtime-dependent default hashes.

**Enforce a cluster concurrency budget:** 32 shards running concurrently can overload the source worse than one worker. For example, define 32 logical shards yet allow only **2–4 active shards** at once based on source capacity.

The publisher must verify **all required shards** finished—never mark the whole generation `READY` simply because "the last shard just finished."

## 13. Spring Boot: Do Not Let Every Instance Run Its Own Warm-Up Schedule

A common operational mistake is placing warm-up logic in `@PostConstruct` or a `@Scheduled` method on every instance. Across multiple JVMs, each JVM runs its own lifecycle and scheduler.

~~~java
@Component
public class NaiveWarmup {
    @Scheduled(cron = "0 0 * * * *")
    public void everyHour() {
        // Wrong if the goal is one job cluster-wide:
        repository.findAllPopular().forEach(this::putToCache);
    }
}
~~~

Here, **8 instances can launch 8 jobs at the exact same second**. No annotation in that snippet grants cluster-wide ownership.

An alternative architecture separates **scheduler → job store → workers → publisher**:

~~~text
Scheduler:
    sourceVersion = authority.latestCommittedSnapshotVersion()
    createJobIfAbsent(dataset, tenant, locale, sourceVersion)
    createMissingShardTasksIfAbsent(job)

Worker:
    claim one shard with lease
    recheck shard state
    load batches from source at bounded rate
    write to generation staging
    persist checkpoint and verified result
    mark shard COMPLETE

Publisher:
    verify all required shards COMPLETE and source version is eligible
    reject stale / partial generations
    atomically advance active generation pointer
~~~

The job store can be a database, queue, or coordinator with durable storage and **deduplication by task ID**. Queue-delivered jobs can be redelivered after crashes, so workers must be **idempotent** rather than assuming exactly-once delivery.

If using Redis leases directly instead of a job store, add TTL control, lease renewal, ownership-loss detection, and fencing. Putting `synchronized` on a Java method only synchronizes threads on **the same JVM monitor**, never blocking other instances.

### Example Code Organization

~~~java
@Scheduled(fixedDelay = 60_000)
public void pollWarmup() {
    WarmupTask task = planner.findEligibleTask();
    if (task == null) return;

    // coordinator.claim(task) must be cluster-wide atomic.
    Optional<Lease> claim = coordinator.claim(task);
    if (claim.isEmpty()) return;

    try {
        // Confirm task is not yet READY after acquiring the claim.
        if (planner.isReady(task)) return;
        warmer.loadBatchesWithRateLimit(task, claim.get());
        verifier.assertReady(task);
        publisher.publishIfNewer(task, claim.get());
    } finally {
        coordinator.releaseIfOwned(claim.get());
    }
}
~~~

This is **architectural Java pseudocode**, not a standalone compilable snippet. `planner`, `coordinator`, `warmer`, `verifier`, and `publisher` require detailed contracts. In particular, `publishIfNewer` must perform an atomic version check at the receiver rather than trusting the earlier `isReady` check.

In Kubernetes, `CronJob.concurrencyPolicy: Forbid` prevents overlapping **Jobs managed by that same CronJob**, but does not coordinate across different CronJobs, clusters, application processes, or manual triggers. When multiple triggers can initiate warm-up, a reliable deduplication layer remains necessary.

## 14. Caffeine L1 and Redis L2: Which Tier Needs Cluster-Wide Warming?

**Caffeine** is local to each JVM. Even though Caffeine provides atomic per-key get-or-load within one cache instance, JVMs have independent caches. **Redis** is shared, so avoiding redundant source queries per instance to populate Redis is critical.

~~~mermaid
flowchart LR
    J["Scheduler / job owner"] --> W["Warm-up workers"]
    W --> D[("Authoritative source")]
    W --> R[("Published Redis L2")]
    A1["App A"] --> C1["Caffeine L1 A"]
    A2["App B"] --> C2["Caffeine L1 B"]
    C1 -->|"MISS"| R
    C2 -->|"MISS"| R
    R -->|"Bounded MISS"| D
~~~

Distinguish clearly:

- **Warm Redis L2:** once per dataset/version, or by owned shards, via coordinated workers.
- **Warm Caffeine L1:** each JVM can load **a small hot subset** from already-ready Redis if local traffic benefits. All 8 JVMs do not need to preload all 50,000 keys.
- **On-demand L1 miss:** use `Caffeine Cache.get(key, loader)` to coalesce concurrent misses in the same JVM. If the loader reads Redis L2, other instances can still miss Redis together if the generation is not ready yet.
- **Spring Cache:** `@Cacheable(sync = true)` depends on provider support and coordinates only within that scope; it never creates a cluster-wide warm-up lock.

When warming directly via `RedisTemplate` while reads use Spring Cache's `RedisCacheManager`, **align namespace, serializer, key prefix, TTL, and value types**. Never assume using the same Redis automatically means manual `SET`s are readable by `@Cacheable`.

## 15. TTL, Eviction, and Invalidation During a Warm Run

Even when a single worker warms the dataset, cache lifecycle bugs can still arise:

**1. Synchronized expiration.** If 50,000 entries are `SET` nearly simultaneously with an exact 300-second TTL, a miss wave can strike roughly five minutes later. **TTL jitter** spreads expiration times, provided TTLs remain within acceptable freshness budgets.

**2. Staging entries expire before publication.** A batch takes 10 minutes while early entries have a 5-minute TTL: verifying "wrote 50,000 entries" does not guarantee 50,000 remain alive at `READY`. Size TTLs for build + serve duration, re-verify before publish, or refresh post-publish.

**3. Capacity eviction.** Redis `maxmemory` or Caffeine `maximumSize`/`maximumWeight` can evict entries before TTL. Never warm low-reuse data so aggressively that it evicts active user working sets.

**4. Source mutates mid-warm.** A worker may load old values after an invalidation event arrived. Source generations, version checks, CDC, or direct authoritative reads on decision paths may be required; delayed double-deletion only narrows certain races without giving absolute guarantees.

**5. Multi-tier active pointers.** After Redis swaps `active-generation`, Caffeine or CDNs may still hold the old pointer. Define grace periods, pointer TTLs, invalidation messages, and max allowed staleness.

**6. Never treat cache as the system of decision.** Checkout prices, inventory reservations, or revoked permissions must verify against the authoritative source with proper transactions/conditional updates; good warm-up does not replace business correctness.

## 16. Load Control: Even One Worker Can Saturate the Source

Locks or job deduplication only reduce **duplicate workers**, not **loading speed**.

| Resource | Safeguard | Metric |
| --- | --- | --- |
| Database | Indexed batch queries, source QPS & concurrency caps | DB QPS, CPU, connection pool, query p99 |
| Upstream API | Semaphores, quotas, timeouts, jittered retry backoff | 429/503s, latency, retry count |
| Redis | Pipelining and bounded batch sizes | Command QPS, latency, bandwidth, `evicted_keys` |
| JVM | Streaming/pagination; avoid `findAll()` on large sets | Heap, GC pause, OOM, queue depth |
| Worker pool | Cap cluster-wide active shards | Active workers, job queue length |
| Read fallback | Single-flight, circuit breakers, request quotas | Miss QPS, source fallback QPS, API p99 |

For instance, define 32 logical shards yet allow only **2 shards running concurrently**. Each shard uses 200-key batches and rate-limits source reads. Numbers illustrate configuration, not universal optima.

If source data mutates during traversal, **offset pagination** can duplicate or skip rows. Use stable ordering, keyset pagination, snapshots/watermarks, or source-supported scans to verify completeness.

Multiple workers retrying simultaneously after a source error can trigger a **retry storm**. Enforce retry caps, backoff/jitter, checkpoints, and observable `FAILED` states; never restart all 50,000 keys automatically on every transient error.

## 17. Worker Crashes, Lost Leases, and Recovery Scenarios

| Failure | Risk | Handling to Consider |
| --- | --- | --- |
| Worker dies after 10,000/50,000 keys | Incomplete staging; stalled task | Durable checkpoint, lease expiry, shard retry; not `READY` |
| Owner pauses past lock TTL | Two workers load concurrently | Token-checked renewal, publish fencing, idempotent jobs |
| Redis failover drops lock | Multiple workers claim ownership | Coordinate at SLA-appropriate durability; never rely on locks alone for version safety |
| Redis `SET` fails on some keys | Gaps in staging | Per-batch verification, completeness checks, bounded retries |
| Source timeout or error | Incomplete/delayed reads | Keep old active; mark `FAILED`/`PARTIAL`; never fake `READY` |
| Version 1843 arrives while 1842 warms | Old worker publishes late | Monotonic version check at publish target |
| Shard finishes with bad checksum | Readers see corrupted/incomplete data | Re-verify from source; exclude shard from completed set |
| Staging keys expire or evict | `READY` points to missing keys | Sufficient TTL, capacity planning, existence checks |
| Caffeine holds stale pointer | Some JVMs read prior generation | Invalidations or short pointer TTL; maintain grace period |
| Worker disconnects mid-write | Unknown if `SET` succeeded | Idempotent retries per namespace/version; verify actual state |
| Orphan generations after failed runs | Redis bloat evicting hot keys | Generation cleanup/TTL without removing active or in-use versions |

**Not receiving an ACK does not prove an operation failed.** On network timeouts, a worker may not know whether Redis applied the `SET`. Keep staging writes deterministic and idempotent by namespace/version rather than assuming "no response means never written."

For high-impact jobs, manage job state and retries in storage that **persists across restarts**; in-memory per-JVM timers cannot guarantee recovery.

## 18. Metrics Proving Anti-Duplication Works

| Metric | What It Must Explain |
| --- | --- |
| Warm-up jobs started by dataset/version | How many times was the same task triggered? |
| Leases acquired / rejected | Did redundant processes skip the job promptly? |
| Active workers / shards | Did total parallelism stay within budget? |
| Source requests / batches | How many source DB/API reads did one warm run generate? |
| **Duplicate load factor** | How many times over logical necessity was the source read? |
| Warm-up duration p95/p99 | Did batches finish before traffic needed them? |
| Expected vs. verified keys / bytes | Is the `READY` dataset complete per contract? |
| Rejected stale publishes | Did old workers try reverting active to a lower version? |
| Lease expiries / renewal failures / retries | How stable is ownership, and how much work was lost? |
| Redis evictions / used memory / capacity | Did warm-up fill cache and displace the hot set? |
| Caffeine/Redis hits, API p95/p99 | Did users actually benefit? |
| Stale-read count, invalidation lag | Are published copies sufficiently fresh? |

A diagnostic ratio:

\[
\mathrm{Duplicate\ load\ factor}
= \frac{\text{actual source loads during warm-up}}
{\text{minimum planned loads to build the dataset}}.
\]

For example, eight instances each loading 50,000 entries yields a factor near **8** under 1-read-per-entry assumptions; with clean job deduplication and zero retries, the factor approaches **1**. When loaders batch queries, keep numerator and denominator consistent in records or batches.

Never put high-cardinality product IDs, request IDs, or task IDs in metric labels. Use dataset type, status, shard class, region, or tenant tier; keep specific IDs in access-controlled logs/traces.

## 19. Intentional Concurrency Tests

### A. Two Instances Receive Warm Command Simultaneously

1. No new generation is `READY`.
2. Both A and B observe non-`READY` state.
3. Use a barrier so both try to claim the lease for `taskId` simultaneously.
4. Verify under normal Redis conditions only one instance acquires ownership; B does not start loading the same dataset.
5. After A publishes and releases the lease, let B re-check: B sees `READY` and **does not reload**.

### B. A Loses Lease, B Claims Ownership, Then A Resumes

1. A loads half the dataset then pauses past the lease TTL.
2. B acquires a new lease, loads, and publishes the new version.
3. Release A so it tries to write metadata or publish the old version.
4. Verify **active does not roll back**, and A does not delete B's lock.
5. Measure re-loaded source items to quantify duplicate work under this failure mode.

### C. Two Generations Overlap

1. W1 warms source version 1842.
2. Source commits 1843; W2 loads and publishes 1843 first.
3. W1 finishes late and tries to publish 1842.
4. Verify old publish is rejected; readers stay on generation 1843.
5. Verify generation 1842 keeps a grace period for requests already holding the old pointer.

### D. Missing Entry or Staging TTL Expires Early

1. Configure a job expecting 10,000 entries; simulate one `SET` failure.
2. Verify the verifier blocks marking the dataset complete.
3. Retry only the failed shard from its checkpoint rather than reloading everything needlessly.
4. Make the batch run longer than early keys' TTL; verify readiness checks catch missing keys.

### E. Source Mutates Mid-Warm-Up

1. Start loading A=v1 then pause the worker.
2. Source updates A=v2 and adds B.
3. Resume the worker; verify against snapshot/CDC or best-effort contract.
4. Critical decision paths still verify at the authoritative source.

### F. Redis L2 and Caffeine L1

1. Warm Redis L2 once.
2. Boot two JVMs, loading only a hot subset from Redis into local Caffeine.
3. Publish a new generation; verify neither JVM holds the old pointer past budget.
4. Compare source QPS, Redis QPS, cache hits, evictions, and API p99 before/after.

Use barriers/latches and a fake source counting invocations or hooks at `SET`/publish—**never just sleep randomly hoping a race manifests**. Assert final state, version ordering, load counts, and reader-observed results.

## 20. Design Case: Eight-Instance Rollout Warming 20,000 Hot Keys

A retail system runs 8 Spring Boot instances, per-JVM Caffeine L1, shared Redis L2, and a product DB. Out of 200,000 products, only 20,000 frequently accessed keys need pre-warming.

**Initial state:** every instance runs `warmPopularProducts()` at startup, causing DB QPS spikes. Occasionally a slow worker writes an old copy after a price update, hurting freshness.

Implementation plan:

1. Scheduler creates a single task keyed by **dataset + tenant + locale + sourceVersion**.
2. Split into **8 shards** via stable hash; run at most **2 shards concurrently** per DB budget.
3. Workers claim shards via leases with retries/checkpoints, batch loading, and rate limits.
4. Write into **generation-scoped Redis staging**; never overwrite active generation mid-load.
5. Use source snapshots/versions or an explicit best-effort policy to handle mid-load updates.
6. Verify key counts/checksums and entry TTLs; mark `READY` only after required shards finish.
7. Publisher uses conditional swap, advancing the pointer strictly to newer versions.
8. Each JVM's Caffeine pulls only a hot subset from `READY` Redis rather than querying the full DB dataset.
9. Retain the prior generation for a grace period, clean orphan staging keys, and maintain contract invalidations.
10. Measure duplicate load factor, DB QPS, Redis evictions, time-to-`READY`, hit rate, stale reads, and API p95/p99.

Expected outcome is reduced duplicate work and eliminating late stale generation overwrites. **Never promise exact percentage QPS/latency reductions** before running experiments under real traffic.

## 21. Architecture Contract for Pre-Deployment Review

~~~yaml
# Design document example, NOT direct Spring configuration
dataset: popular-products
sourceOfTruth: product-service
identity: [tenantId, locale, schemaVersion, sourceVersion]
targetCache: redis-L2
localCache: caffeine-L1-hot-subset-only
warmup:
  trigger: deployment-or-new-source-version
  jobId: dataset-plus-identity
  execution: sharded-workers-with-leases
  shardCount: 8
  maxConcurrentShards: 2
  ownerCheck: unique-lease-token
  recovery: durable-checkpoint-and-idempotent-retry
  lostLease: do-not-publish-stale-results
publication:
  target: versioned-staging-namespace
  require: verified-ready
  versionRule: monotonic-authoritative-sourceVersion
  atomicPointerSwap: true
  oldGeneration: reader-grace-period
consistency:
  snapshotPolicy: explicit
  invalidation: after-source-commit
  criticalDecisionReads: authority
capacity:
  entryTtl: sufficient-for-warm-and-serving
  sourceRateLimit: enabled
observe:
  - duplicate-load-factor
  - source-qps
  - warmup-completeness
  - stale-publish-rejected
  - cache-evictions
  - request-p99
~~~

Decision checklist:

1. **Are two workers truly doing the same task?** Are dataset/version/shard identifiers complete?
2. **Who is the owner and how does ownership expire?** Are tokens, timeouts, renewals, and retries safe?
3. **Can an old worker keep running after losing its lease?** Is publish fencing in place?
4. **How is a `READY` dataset verified?** Are partial batches prevented from publishing?
5. **Where does version come from?** Is data inside a generation consistent with that version?
6. **Is there a cluster-wide rate limit?** What is total concurrency across workers and read fallbacks?
7. **Are TTLs and memory sufficient?** Are the first staging keys still alive at `READY`?
8. **How do L1 and L2 differ?** Are DB loads accidentally multiplied by JVM count?
9. **Can the workflow recover from crashes and failovers?** Are job state, checkpoints, and orphan cleanup clear?
10. **Do metrics prove the benefit?** Are source QPS, stale-read count, and API p99 tracked?

## 22. Self-Check Questions

1. Why can a `@Scheduled` method in eight Spring Boot instances trigger eight loads of the same dataset?
2. What does Redis `SET ... NX PX` solve, and which race does it fail to solve when an owner pauses past the lease?
3. Why must you re-check `READY` **after** acquiring a lease?
4. Whose lock can an unconditional `DEL` accidentally delete?
5. Can a local timestamp act as a reliable fencing token across multiple JVMs? Why?
6. W2 publishes v1843 before W1 publishes v1842: what condition must the receiver check?
7. Out of 50,000 expected keys, are 49,999 keys enough for `READY`? What contract determines the answer?
8. Warm-up takes 10 minutes while entry TTL is 5 minutes: what happens to early-loaded keys?
9. Why should Redis L2 be warmed once while Caffeine L1 can load a per-JVM hot subset?
10. Are 64 shards always faster than 8 shards? Which DB and Redis limits matter?
11. Can a read replica source produce a stale snapshot even with only one worker loading?
12. Design a test where A loses its lease, B publishes a new version, and A attempts to publish the old version.
13. Why does having a single normal leader not imply the entire workflow executes exactly once?
14. Which metric measures duplicate-work reduction better than cache hit rate alone?

## 23. Conclusion: Coordinate Loading and Control What Gets Published

**Preventing multiple processes from warming the same dataset concurrently requires both work coordination and result version protection.** Leases or job queues prevent duplicate loads under normal operation. Checkpoints, idempotent retries, and durable job state enable crash recovery. Fencing/generations stop stale workers from publishing over newer data. Rate limiting, TTLs, eviction, and observability protect the authoritative source and memory.

In **DATA_CACHING**, Redis suits sharing published datasets; Caffeine suits local hot sets and per-JVM atomic loading; Spring Cache requires inspecting actual providers and write paths rather than treating annotations as cross-instance warm-up coordinators.

**Successful warm-up is not merely having many keys in cache—it is having the right dataset, the right version, bounded source cost, crash recoverability, and measurable gains in latency and operational load.**
