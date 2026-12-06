# Choosing a Strategy by Consistency and Durability Requirements

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **read consistency** (*consistency*), **data freshness** (*freshness*), and **post-write durability** (*durability*); understand why cache speed cannot substitute for these guarantees.
- Specify requirements for a write path: who holds the canonical source, when success can be returned, and whether stale data or data loss on failure is tolerable.
- Compare **cache-aside with invalidation**, **write-through**, **write-around**, and **write-behind/write-back** from the angles of transactions, synchronization, network partitions, and failure recovery.
- Choose suitable strategies for display info, prices, inventory, financial transactions, and aggregate stats.
- Recognize what Caffeine, Redis, and Spring Cache support; avoid confusing cache policies with source-of-truth transactional guarantees.
- Design fault tests and metrics to verify performance, freshness, durability, and capacity prior to rollout.

## 1. Starting Point: Cache Serves Performance, Canonical Source Owns Correct Data

In a **DATA_CACHING** system, applications use caching to lower latency and data source load while managing cache keys, TTL, eviction, invalidation, stampede prevention, distributed caching, and memory cost. However, **choosing a write strategy** starts from business constraints, not from picking Redis or Caffeine.

Suppose a system has a Pricing service database and a Redis cache holding `price:tenant-9:product-42`:

| Store | Assumed Role | What Happens When This Store Fails |
| --- | --- | --- |
| Pricing database | **Canonical source** with transactions and configured durability | Requires data recovery procedures, failover, and transaction outcome resolution |
| Redis | **Copy** for fast reads | Causes cache misses; system reloads from source if source is healthy |
| Per-instance Caffeine | Optional local copy | Cache vanishes on process restart; instances can diverge |

If Pricing wrote **120,000 VND** to the canonical source yet cache still returns **100,000 VND**, that is a **consistency/freshness** issue. If the system replied “saved price 120,000 VND” yet after a crash neither the canonical source nor any recoverable record retains anything above 100,000 VND, that is a **durability** issue. The two often travel together, yet are not identical.

**Core rule:** know *where authority resides*, *which event proves a write succeeded*, and *how stale copies may get* before optimizing cache writes.

## 2. Understanding the Three Requirements: Consistency, Freshness, and Durability

### 2.1. Consistency Guarantees What Readers Can Observe

Commonly referenced guarantee levels:

| Guarantee | Behavioral Interpretation | Example |
| --- | --- | --- |
| **Eventual consistency** | Once new writes stop and sync works, copies eventually converge | Catalog page may display an old description for an acceptable window |
| **Bounded staleness** | Stale values may exist within a defined, measurable bound | Displayed price may lag by at most a specific SLA threshold |
| **Read-your-writes** | After a user writes successfully, their own subsequent reads reflect that change per contract | User updating address sees the new address on the profile page |
| **Monotonic reads** | A reading session never sees data regress to an older version than already seen | After seeing `version=8`, never reverts to seeing `version=7` in the same session |
| **Strong consistency / linearizability** | A read after a completed write must see state aligned with global time order for that object | Decisions based on balances must reflect all confirmed transactions |

These names describe **desired contracts**. Merely setting TTL or using shared Redis does not achieve strong consistency. For instance, right after commit, the read path can still hit old values until invalidation completes.

**Freshness** is typically measured as the lag between when the canonical source changes and when copies reflect it. Even a newly loaded cache entry can still be stale if it came from a lagging database replica or a read started pre-commit. Hence **entry age** does not equal **data age relative to the canonical source**.

### 2.2. Durability Answers “After Reporting Success, Can Data Be Lost?”

*Durability* refers to whether confirmed changes remain recoverable across failure classes assumed in the design: process crashes, node power loss, network failures, server failures, or simultaneous component failures. Explicitly state the **protected failure scope**; there is no blanket truth like “storing in RAM is durable”.

Ways to express this:

- **Acknowledgement boundary:** when may the API return `200 OK` or write success?
- **RPO (Recovery Point Objective):** maximum acceptable data loss during incident recovery, e.g. in time or data volume.
- **RTO (Recovery Time Objective):** target duration to restore service under agreed conditions.
- **Recovery path:** do records live in transaction logs, WAL, outbox, durable message logs, synchronous replicas, or elsewhere? Which component can replay?

Local Caffeine is not considered a durable store. Redis offers persistence and replication options, yet **a successful Redis write does not inherently equal durability across every failure mode**. Snapshots, AOF, and replication carry different data-loss, performance, and failover profiles; verify real config and guarantees. Never equate a successful Redis `SET` with a durable business database transaction commit.

### 2.3. Other Requirements Shaping the Decision

- **Write latency:** can users wait for both a source write and cache sync?
- **Read/write ratio:** read-heavy/write-light data or continuous updates?
- **Disconnect resilience:** when cache fails, can the API still write to the database; when the database fails, may writes buffer temporarily or must they reject?
- **Scale:** how many instances, dependent keys, and entries subject to eviction?
- **Event ordering:** is there risk of delayed old updates overwriting newer ones?
- **Operational cost:** does the team run durable queues, replay, reconciliation, dead-letters, and alerting?

## 3. Four Common Write Strategies

Assuming the **database is the canonical source** and cache is only a copy, the table compares strategies conceptually:

| Strategy | Primary Write Path | Read Path | Strengths | Risks / Limits |
| --- | --- | --- | --- | --- |
| **Cache-aside + invalidate** | Commit source, then delete related cache keys | Hit from cache; miss reads source and refills | Relatively simple; avoids recomputing every value on write | Stale window, invalidation failures, read-fill vs evict races |
| **Write-through** | Coordinated write path updates source and cache copy | Usually reads cache first | Cache refreshes proactively after changes | No atomic commit across two systems without special design; complex error handling |
| **Write-around** | Write straight to source; skip updating cache on write, optionally evict stale copies | Miss reads source and caches per policy | Keeps write-heavy/rarely-read data out of cache | Still stale if stale keys go unevicted; first read post-write misses |
| **Write-behind / write-back** | Write intermediate state (typically cache/queue) then flush to source asynchronously | May read newly written state from front tier | Lowers write latency, batches changes | Unpersisted window at source; prone to loss or reordering without durable log/queue |

**Naming note:** references may describe write-through or write-behind with slightly varying details. When designing a system, explicitly state **operation order, durable storage point, and success return point** rather than relying solely on strategy names.

### 3.1. Cache-Aside: Write Canonical Source First, Delete Cache Afterward

Typical write path:

```mermaid
sequenceDiagram
    participant U as Client
    participant A as API
    participant D as Database
    participant K as Cache
    U->>A: Update product
    A->>D: UPDATE in transaction
    D-->>A: Commit succeeded
    A->>K: Invalidate related keys
    K-->>A: Delete outcome
    A-->>U: Response per write contract
```

The benefit is **keeping the canonical source as the durable write target**, sparing the cache from handling every write. If a product is rarely read, it need not occupy cache RAM right after an update.

At least three situations require handling:

1. Database committed, cache not yet deleted: other requests can still see the old price.
2. Database committed, cache delete failed: old price can persist until TTL expires or recovery runs.
3. A cache-miss read fetched the old copy **pre-commit**, then wrote it to cache **after deletion finished**: cache gets re-infected with stale data.

Thus “commit then evict” is a **sensible risk-reduction strategy**, not an atomic transaction across database and cache. For stricter needs, combine with transactional outbox/CDC, consumer retries, versioning, and source reads for critical decisions.

### 3.2. Write-Through: Updating Source and Cache in One Write Path

A concrete flow might look like:

```text
write(request):
    validate(request)
    source.commit(newValue)      // durable change at source
    cache.put(key, newValue)     // refresh copy
    return acknowledgement
```

Here, the app **refreshes the cache immediately** after source commit instead of only evicting. If all writes pass through this mechanism error-free, the next read hits the new value directly, avoiding the initial miss. Yet:

- **Source commits then cache put fails:** source is new while cache may stay old.
- **Cache put before source commit:** if source transaction rolls back, cache can hold never-valid data.
- **Concurrent writers:** late put from an older writer can overwrite a newer copy without ordering or atomic version checks.
- **Aggregate projection values:** writers do not always hold enough context to recompute exact values.
- **ACK timing:** awaiting both source and cache raises write latency and complicates partial failures; returning right after source commit leaves cache updates best-effort, requiring matching consistency contracts.

Write-through delivers strong consistency only when **the coordinating mechanism actually enforces it**. A pair `database.commit(); redis.set(...)` cannot become an atomic cross-system transaction by itself.

### 3.3. Write-Around: Avoid Pushing Every Write into the Cache

When workloads write often yet rarely re-read, updating cache on every write wastes CPU, network, and RAM. Write-around can:

1. Commit changes to the canonical source.
2. **Avoid proactively inserting the new value into cache**.
3. If an old entry exists, **invalidate it or enforce policies blocking stale returns**.
4. Let actual reads refill data when beneficial.

In cache-aside apps, writing source then evicting cache can be viewed as a form of write-around. Terminology overlaps; what matters is **not accidentally retaining stale copies**.

For example, shipment logs written continuously while lookups query only a small subset by `shipmentId`: skip pushing every new record to cache; let real reads decide which keys stay resident.

### 3.4. Write-Behind: Fast Write First, Push to Source Later

A simple write-behind flow accepts writes into cache or a buffer, returns success right away, and uses workers to write the source later:

```mermaid
sequenceDiagram
    participant U as Client
    participant A as API
    participant B as Buffer or cache
    participant W as Writer worker
    participant D as Durable database
    U->>A: Update counter
    A->>B: Temporary write
    B-->>A: Accepted
    A-->>U: Early ACK
    Note over B,D: Window uncommitted in database
    B-->>W: Pull update to process
    W->>D: Commit update
    D-->>W: Succeeded
```

Write-behind lowers write latency and enables coalescing many increments into one source write. In return, at the moment of **early ACK**, the database may **not yet hold the change**.

If the buffer lives only in RAM, process/node crashes before flush lose acknowledged writes. Adding persistence, replication, or a durable queue lowers risk yet requires **proving exactly where durability holds prior to ACK**. If a durable log is the authoritative record while the database builds asynchronously from the log, the architecture has shifted to a log-based source of truth; document database and cache roles accordingly.

Write-behind requires addressing:

- **Ordering:** concurrent writes to the same key follow rules, e.g., preventing older versions overwriting newer ones.
- **At-least-once and idempotency:** workers can reprocess after timeouts; increments need `eventId`/dedup or dedicated guarantees to avoid double counting.
- **Backpressure:** when the queue fills, do you reject, throttle, or drop data? Policies must be explicit.
- **Eviction:** evicting cache from RAM **must never lose unflushed writes**. Using an ordinary evictable cache as the sole write queue is dangerous.
- **Permanent failures:** invalid records or DB constraint violations need bounded retries, dead-letters, investigation, and reconciliation.
- **Read-after-write:** do users reading from another node see newly ACKed state? If source is unupdated, special rules are required.

For balances, confirmed orders, or critical access grants, **never ACK from a volatile cache** when the business demands source durability. Write-behind fits only when delayed source persistence is permissible, recovery is tested, and operational cost is justified.

## 4. Turning Requirements into a Decision Table

Never pick a strategy from “Redis is fast”. Draft a **write contract**:

| Question | Clear Example Answer | Impact on Choice |
| --- | --- | --- |
| What is the canonical source? | Billing's PostgreSQL | Never ACK success just because Caffeine holds the value |
| After ACK, can changes be lost? | Zero loss of completed transactions within system guarantee scope | Needs durable commit at authoritative source |
| What must the writer read next? | Must see the change immediately | Read source directly or track session min-version |
| How long may others see old data? | Displayed price allows brief measured lag | Cache-aside + invalidation + TTL/reconciliation may fit |
| When cache is unavailable? | API can still write directly to database | Cache is an optimization, not a prerequisite for durable writes |
| When database is unavailable? | API rejects write confirmation | Avoid returning false success when source did not commit |
| Write load vs read load? | 100,000 counter increments/min, aggregate read once/sec | Consider batch/aggregation; use write-behind only with adequate guarantees |
| Who owns retries/events? | Writer records outbox, cache consumer retries and alerts | Defines unsynced window and recoverability |

**There is no universal matrix saying “cache-aside = weak consistency, write-through = strong consistency”.** Strength comes from **implementation, commit ordering, coordination, and read paths**, not merely the strategy label.

## 5. Examples of Choosing Strategies by Data Type

| Data Type | Primary Requirement | Starting Choice | Why |
| --- | --- | --- | --- |
| Product descriptions | Read-heavy, write-light; brief staleness tolerated | **Cache-aside + post-commit evict**, fallback TTL | Easy to apply; source controls canonical data |
| Displayed page prices | Heavy reads; changes should surface fairly fast | **Source-first invalidation** with events/outbox, lag monitoring | Cuts read load while tracking and repairing divergence |
| Checkout price | Must not rely on stale cached price when finalizing payment | **Transactional source read/write**, cache display-only | Decouples business decisions from stale cache |
| Reserved inventory | High contention, zero overselling | **Atomic conditional ops at source** | TTL or cache hits cannot prevent overselling |
| Just-edited user profile | Needs read-your-writes; other readers tolerate short lag | Source-first + evict; writer's session reads source when needed | Satisfies writer experience even before global invalidation converges |
| View counters | High write load; lag or minor loss acceptable per policy | **Batch/aggregation**, consider write-behind with durable buffer | Cuts write amplification when data-loss risk is approved |
| Account balances or ledger entries | Strict durability, ordering, and correctness | **Authoritative transactional/ledger source**, cache excluded from success ACKs | Must never lose transactions on volatile cache/queue failure |

The final row **does not ban all caching** in financial systems: caches may still serve reference views. What must be guarded is that balance updates or ledger postings never depend on copies lacking required guarantees.

### Balancing Two Reader Groups

A Pricing API updates a price and returns the new response to an admin. While invalidation events propagate, shoppers can still see the old price in cache. If the contract states:

- **Admin who just wrote:** must read the new price right away.
- **Shoppers browsing:** stale data tolerated within a finite window.
- **Checkout:** must confirm the accepted price at Pricing source.

We can design three distinct read paths instead of forcing one TTL or cache rule across every need. That preserves display performance without sacrificing transaction correctness.

## 6. Acknowledgement Timing Is the Most Important Decision

Suppose write-through writes to the database then Redis:

```text
T1: database commit succeeds
T2: Redis SET or DEL times out
T3: API must respond to client
```

Never treat T2 as “the update rolled back”: the database **already committed**, while Redis may or may not have applied the command. If the API returns an error and the client retries a **non-idempotent** operation, business effects risk executing twice.

The design must specify:

1. **ACK on canonical source:** return success after source commit, treating cache sync as a post-commit task with retry/outbox; accept the contracted stale window.
2. **ACK on both source and cache:** client gets success only after both succeed; still handle partial failure since no default atomic rollback exists. Fits specific needs, yet adds no stronger failover guarantees.
3. **ACK on durable queue/log:** accept writes once commands reach a sufficiently durable event log; database updates asynchronously. Explicitly declare the queue/log as the **authoritative durable write point**, and design replay, dedup, versioning, and “processing” client states.

If data must be guaranteed immediately in the database, option (3) may violate the contract even with high queue durability: the database has not committed when the client receives success. Clearly distinguish “accepted for processing” from “transaction completed”.

## 7. Failure Windows and Recovery Approaches

| Failure Point | Possible State | Appropriate Response |
| --- | --- | --- |
| Before source commit | Canonical data unchanged | Roll back, return appropriate error; do not emit invalidation as completed |
| After commit, before invalidation | Source new, cache may be old | Durable events/outbox and retries; fallback TTL; measure lag |
| Invalidation timeout | Unknown whether delete reached cache | Bounded idempotent retries and verification per workflow |
| Reader loads old price and caches after invalidation | Cache re-infected with stale copy | Version/generation, atomic conditional writes, or source freshness checks |
| Cache write-through fails post-commit | Source new, cache not yet updated | Separate cache error from commit status; re-invalidate/reconcile |
| Unpersisted write-behind buffer lost | ACKed changes may vanish | Never use this ACK for durability-critical data; use durable logs and crash tests |
| Write-behind worker redelivers | Could apply write twice | EventId/idempotency or safely designed update semantics |
| Read source is a lagging replica | Refill from secondary reads stale value | Read primary when needed, version checks, or adjust contract |
| Multi-instance cache | Local caches differ across processes | Fan-out invalidation or shared cache scope; TTL/reconciliation |
| Eviction before flush | Unflushed writes may vanish | Separate durable pending log from evictable cache; backpressure |

### Notes on Redis Persistence and Replication

Redis can use snapshots or append-only files alongside replica replication; each config carries distinct latency and data-loss characteristics. Even with those enabled, **never equate a successful Redis write with the sync, durability, and failover guarantees of a transactional business source**. Replication ACKs also carry narrow semantics: a replica receiving a write does not mean all copies fsynced or that failover can never lose writes.

Pragmatic rule: if Redis is designed as a **cache**, allow cached data to be lost and refillable from the canonical source. If Redis carries **sole unlosable data**, it is no longer “just a cache”; evaluate Redis as a primary data store under dedicated durability requirements.

## 8. What Do Caffeine, Redis, and Spring Cache Support?

| Technology | Useful Capabilities | What Must Be Designed Outside |
| --- | --- | --- |
| **Caffeine** | JVM RAM cache; TTL, eviction, cache loaders, per-key concurrent compute in appropriate APIs | Does not survive restarts; does not sync across instances; does not commit with DB |
| **Redis** | Shared cache, TTL, key read/delete commands, memory caps and eviction, persistence options | Does not know DB commits; replication/failover have limits; cross-Redis–DB transactions need custom architecture |
| **Spring Cache** | `@Cacheable`, `@CacheEvict`, `@CachePut`, and `CacheManager` abstractions | Does not implement durable write-through/write-behind; transaction vs cache advice ordering must be verified |

### Spring Cache: Example Where Source Confirms Writes

The snippet below illustrates **commit source first, signal cache deletion post-commit**. It fits source-first when cache is a copy; it is **not** crash-resilient right after commit if relying solely on in-memory events:

```java
record PriceChanged(String tenantId, long productId) {}

@Service
class PricingWriteService {
    private final PriceRepository repository;
    private final ApplicationEventPublisher events;

    PricingWriteService(
            PriceRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void changePrice(String tenantId, long productId, BigDecimal price) {
        if (price.signum() < 0) {
            throw new IllegalArgumentException("Price must be nonnegative");
        }
        if (repository.updatePrice(tenantId, productId, price) != 1) {
            throw new IllegalArgumentException("Product not found");
        }
        events.publishEvent(new PriceChanged(tenantId, productId));
    }
}

@Component
class PriceCacheInvalidator {
    private final CacheManager cacheManager;

    PriceCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void invalidate(PriceChanged event) {
        Cache cache = Objects.requireNonNull(
            cacheManager.getCache("displayPrice"));
        cache.evict(event.tenantId() + ":" + event.productId());
    }
}
```

Assumptions here:

- An active Spring transaction exists and `changePrice` runs through the Spring proxy; all other write paths must emit changes per contract too.
- Read keys for `displayPrice` exactly match `tenantId:productId`; if price varies by market or currency, expand keys and invalidation scope.
- `AFTER_COMMIT` actually runs after the managed transaction commits; post-commit listener errors **do not roll back the database transaction**.
- With multi-instance Caffeine, the listener clears only the receiving instance's local cache; fan-out or a different model is needed.

If losing invalidations is unacceptable, persist a **transactional outbox** in the same DB transaction as the price change, paired with publisher/consumer retries instead of internal events alone. When building an outbox, ensure events are written **only when UPDATE succeeds**, handle duplicates, and retain state for inspection/recovery.

### Why Not Just Use `@CachePut`?

`@CachePut` forces method execution and typically writes the result to cache afterward. It helps in some copy-updating flows, yet **does not create an atomic transaction across database and cache**. Alongside `@Transactional`, inspect interceptor ordering, rollback behavior, and proxy calls. If an update affects multiple projections, one `@CachePut` call also will not refresh every related entry.

### Pseudocode for a Better-Defined Write-Behind Path

Instead of treating Caffeine as a durable write queue, model it as:

```text
acceptChange(command):
    validate(command)
    event = durableLog.append(commandId, key, value, sourceVersion)
    waitUntilDurabilityPolicySatisfied(event)
    return ACCEPTED_FOR_PROCESSING

backgroundWorker:
    for event in durableLog.readUncommitted():
        applyIdempotentlyToSource(event)
        markProcessedAfterSourceCommit(event)
        updateOrInvalidateReadCacheWithVersionChecks(event)
```

**Meaning:** clients receive “accepted and durably stored for processing” per log policy, **not “database completed the change”**. The contract must define pending/completed/failed states, per-key ordering, `eventId`, crash recovery, and queue saturation behavior. If “write succeeded” must mean “database committed”, never return `ACCEPTED_FOR_PROCESSING` as the final outcome.

## 9. Step-by-Step Decision Workflow

### Step 1: Identify Canonical Source and ACK Point

Write a testable statement, such as: **“Return success for balance changes only after the ledger transaction commits under system durability policy.”** Or: **“View events are accepted once durably appended to the log; dashboards update later.”**

Without defining ACK semantics, comparing write strategies is meaningless.

### Step 2: Specify Post-Write Read Requirements

Clarify whether the writer must see changes immediately, how long others may see stale copies, and whether reads require consistent multi-key snapshots. Never force identical guarantees across all read paths: page content, checkout totals, and permission checks can differ.

### Step 3: Inventory All Write Paths and Possible Failures

Cover APIs, batches, admin tools, migrations, CDC, and failovers. Document DB commit followed by cache timeout, post-commit crashes, duplicate/out-of-order events, and read-fill races.

### Step 4: Eliminate Strategies Violating Mandatory Constraints

If **zero acknowledged changes may be lost within the chosen guarantee scope**, rule out any ACK occurring while writes live only in volatile RAM cache. If **every reader must read fresh data immediately post-commit**, plain cache-aside with async invalidation is insufficient; stronger read/coordination paths are needed.

### Step 5: Pick the Simplest Approach Meeting the Contract

- Read-heavy, write-light, bounded staleness tolerated: try **cache-aside + post-commit invalidation + fallback TTL**.
- Write-heavy, rarely re-read: **write-around** or cache only truly hot subsets.
- Need proactive cache refresh and can absorb sync cost: consider **write-through** with partial-failure rules.
- Can defer source writes, with durable log, replay, backpressure, and explicit ACK contract: consider **write-behind**.
- Business decisions needing strong transactions: **read/write authoritative source**; cache can assist display without authorizing decisions.

### Step 6: Optimize Only After Measuring

Measure latency, hit ratio, source QPS, cache size, evictions, and especially **how long stale data persists** plus **data loss under fault tests**. Raising hit ratio while corrupting checkout prices is not an improvement.

## 10. Condensed Decision Table

| Priority Guarantee | Design Direction | What Must Be Verified |
| --- | --- | --- |
| Immediate durable source write | Source-first: commit source then invalidate/update cache | ACK sent only post-commit; cache error never misreports write state |
| Read-your-writes | Read source or enforce session minimum version | Post-write reads never revert to stale cache/replica |
| Bounded staleness | Retried invalidation + TTL + version reconciliation | p95/p99 staleness under thresholds in defined conditions |
| Notifications survive app crashes | Transactional outbox/CDC with consumer retries | Crash after commit leaves event intact for processing |
| Very fast writes, async source updates | Write-behind on durable queue/log with backpressure | Post-ACK, replayable; duplicates and failover handled cleanly |
| Zero tolerance for cache-driven bad decisions | Transactional source / atomic check at decision time | Stale cache cannot bypass business preconditions |

## 11. Fault Testing to Evaluate Real Guarantees

Build a test environment capable of deliberately **blocking, delaying, or failing** each boundary. Happy-path testing cannot differentiate write strategies.

| Scenario | Fault Injection | Outcome to Observe |
| --- | --- | --- |
| Source rollback | Update then force transaction rollback | No change confirmed; no bogus fresh cache values |
| Cache fails post-commit | Redis timeout on invalidate/write-through | Source retains true state; retry/reconciliation and accurate API response |
| Process crash post-commit | Kill instance before sending event | With outbox, event persists and processes on recovery |
| Reader writes old copy | Reader loads v1, writer commits v2 and evicts, reader puts v1 | Detects stale-refill; version guards protect if contract requires |
| Contending writers | Intentionally reorder v2/v3 events | Refresh never regresses versions |
| Redis failover | Force role switch and simulate lagging replica | Persistence/replication matches assumptions; cache refills safely |
| Write-behind crash pre-flush | ACK then kill node while pending queue non-empty | ACKs defined as durable replay cleanly; or loss limits exposed clearly |
| Write-behind duplicate retry | Worker times out after source commit, reruns event | Ledger entries/counters never double when logic requires once-only effect |
| Queue full | Block source, surge queue writes | Backpressure, RAM/disk bounds, and clear error/pending states |
| Multi-instance Caffeine | Write via A, read on B | B meets published invalidation or staleness policy |
| Prolonged source outage | Shut down DB while read/write traffic continues | Cache fallback serves stale only if permitted; writes never falsely ACK |

During durability tests, compare both **source state** and **states the app acknowledged to clients**. Checking final values after an “error-free” run proves nothing about crash durability.

## 12. Metrics Supporting Decisions and Operations

| Group | Metrics | Meaning |
| --- | --- | --- |
| Read performance | Cache hit/miss ratio, API p95/p99, source QPS | Does caching lower latency and source load? |
| Write performance | Write latency p95/p99, source commit latency, cache update latency | How much time does the write strategy add? |
| Freshness | Commit-to-invalidation lag, stale response/version mismatch rate | How long do copies diverge from source? |
| Durability | ACKed writes lacking durable commit per contract, unflushed events, backlog time | Are confirmed writes at risk of loss? |
| Recoverability | Retry count, dead-letters, oldest pending event age, time to converge | Does the system converge and expose problems post-fault? |
| Load and capacity | Cache memory, evictions, queue bytes, write buffer age | Risk of OOM or losing pending writes via eviction? |
| Session consistency | Read-your-writes violations, version regressions | Do clients see data move backward? |

For write-behind, also track **ACKed writes not yet applied at source**, oldest record age, and allowed backlog thresholds. For cache-aside, measure both **failed invalidation rate** and **actual staleness duration**, since even successful evictions face stale-refill races.

Interpret RPO/RTO metrics through real fault tests. Never declare “RPO equals 0” just because replicas or AOF exist without proving survival across node/zone loss, failovers, and interrupted ACKs.

## 13. Hands-On Exercise: Designing for Three Workloads

An e-commerce system has three data groups:

1. **Catalog:** 800,000 products, mostly detail reads; only a small share has descriptions edited daily. Old descriptions are acceptable within an agreed window.
2. **Order:** every order must persist durably before returning “order placed”, involves concurrent inventory updates, and the buyer must immediately see exact status.
3. **View counter:** tens of thousands of views per second; reports tolerate minutes of lag, and the business accepts or forbids minor count loss depending on policy.

Create a table with columns **canonical source, ACK point, read-after-write requirement, stale allowance, strategy, recovery mechanism, metrics**. Answer:

1. Why does Catalog usually suit cache-aside + post-commit invalidation better than write-through caching on every edit?
2. May you confirm an order solely on a successful `SET redis:order:...` if Redis acts as a cache? Why?
3. For view counters, if minor loss is acceptable, does RAM-only write-behind meet requirements? What measurements and loss limits must be published?
4. If policy changes to **zero loss of ACKed view counts**, how must the ACK point or storage change?
5. When invalidation consumers lag 90 seconds, shoppers see old prices while Checkout still verifies new prices at Pricing: which flaw is a display freshness issue and which would be a transaction correctness issue?
6. A read request loads v1 before a writer commits v2, then writes v1 to cache after the writer evicted: which write strategy is affected, and how must it be controlled?

**Hints:** For Catalog, canonical source plus outbox/CDC can manage edits while Redis/Caffeine serve copies; Orders require an authoritative transactional source; View counters need explicit loss limits before choosing RAM buffers or durable logs. Never evaluate solely by average latency: test crashing right before flush.

## 14. Pre-Finalization Checklist for Write Strategies

- [ ] Designated data owner, canonical source, and permitted write paths.
- [ ] Defined **what ACK means**, and which source must commit before returning success.
- [ ] Explicit requirements for read-your-writes, monotonic reads, max staleness, and decisions needing strong consistency.
- [ ] Defined acceptable data loss, RPO/RTO, and failure classes within guarantee scope.
- [ ] Compared cache-aside, write-through, write-around, and write-behind against real workloads.
- [ ] Never use volatile caches as the sole store for writes confirmed as durable.
- [ ] Handled rollbacks, post-commit cache timeouts, and “uncertain outcome” states.
- [ ] For invalidation, have fallback TTL, retry/outbox/CDC, and accurate dependent key scope.
- [ ] For refresh/write-through, accounted for out-of-order events, version regression, and multiple projections.
- [ ] For write-behind, have contracted durable queue/log, idempotency, backpressure, and crash replay.
- [ ] Distinguished shared Redis, local Caffeine, and multi-tier caches.
- [ ] Critical business decisions are validated by a source with proper guarantees.
- [ ] Measured latency, source load, staleness, pending writes, retries, evictions, memory, and consistency violations.
- [ ] Tested concurrent reads/writes, failovers, partial failures, and post-incident recovery.

## Conclusion

Choosing a cache write strategy is a decision about **data contracts**: who holds authority, when write acknowledgements take effect, how stale data may become, and which failures must never lose confirmed changes. **Cache-aside** and **write-around** suit durable canonical sources with read-driven caching; **write-through** requires managing cross-store partial failures; **write-behind** is safe only up to the buffer/log's actual durability and recovery mechanisms. Caffeine, Redis, and Spring Cache help execute the strategy without replacing transactions, synchronization, and reconciliation. Only after injecting faults and measuring freshness, durability, latency, and capacity can you conclude the cache optimizes the system per business requirements.
