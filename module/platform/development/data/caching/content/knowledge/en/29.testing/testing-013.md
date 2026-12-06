# Reconciling Cached Data Against the Origin Without Excessive Load

## Learning objectives

After this lesson, you will be able to:

- Clearly state the **purpose, scope, and limitations** of cache-to-source reconciliation (*cache-to-source reconciliation*).
- Distinguish **mandatory synchronous checks on the transaction path** from **asynchronous shadow sampling**, and explain why neither replaces the other.
- Design comparison outcomes around **versioning, existence/deletion state, tenant scope, serializer/schema, and freshness contracts** rather than naive `Objects.equals`.
- Choose per-request, per-key, or stratified sampling strategies, mitigate hot-key skew, and calculate QPS budgets, query counts, and verification cost.
- Isolate verification work from request paths using timeouts, bounded queues, bulkheads, token buckets, per-key cooldowns, and single-flight coalescing.
- Configure Caffeine, Redis, and Spring Data read ports that **bypass the cache layer under test**, avoiding accidental self-comparison.
- Measure discrepancy rates across **comparable samples**, separating confirmed violations, acceptable lag, origin unavailability, and inconclusive outcomes.
- Test races, replica lag, stale refills, negative caching, multi-tenancy, load scaling, and outages using fixtures with deterministic event ordering.

## 1. Why reconcile cached data against the origin?

In the **DATA_CACHING** module, cache keys, TTL, eviction, invalidation, stampede protection, and distributed caching reduce latency and origin load. Local JVM Caffeine and shared Redis can serve tens of thousands of reads per second, yet systems can still return **the right key with the wrong value**:

- A writer commits, yet the invalidation event gets dropped or delayed.
- One JVM's Caffeine L1 holds a stale value even though Redis L2 already executed `DEL`.
- A Redis replica missed a `SET`/tombstone prior to failover.
- A loader started pre-commit and populated stale data **after** invalidation (*stale refill*).
- A cache key omits tenant, locale, currency, or permission scope.
- Serializer or DTO mapping changes alter reloaded values non-equivalently.
- Physical TTL gets accidentally extended when promoting entries from Redis into Caffeine.
- Negative caches keep returning `NOT_FOUND` after a record was created.

A dashboard showing `cache_hit_ratio = 99%` **misses every one of these failures**: it only reports whether entries matched lookup key semantics at the measured tier. Controlled reconciliation builds an **independent evidence sample** verifying correctness and freshness of served entries.

### Match the question to the right tool

| Question | Appropriate tool |
| --- | --- |
| Did the cache return a value? | Hit/miss counters |
| Is the value still inside its hard deadline? | Eligibility predicate checked at lookup time |
| Does the cache match the origin at a comparable point? | Shadow read / version and projection reconciliation |
| Is an older entry still policy-compliant? | Bounded staleness, version floor, revocation policy |
| Can a transaction commit safely? | **Authoritative origin** enforcing transactions, constraints, and authZ |
| Is the entire cache 100% in sync? | Sampling cannot prove this; requires dedicated protocols/guarantees |

**Reconciliation is a detection and drift-measurement tool, never permission to trust unverified cache data on critical business decisions.**

## 2. Verification goals must be defined as invariants

Before launching a reconciliation job, state explicit contract rules.

Public Catalog example:

```text
Scope = tenant t9, locale vi, product 42
Cache sourceVersion = 117
Source currentVersion = 118
Cache loadedAt = 10:00:00
Source commitAt = 10:00:15
Policy: public descriptions permit up to 60s staleness
Now = 10:00:35
```

Here **the cache differs from the origin**, yet serving the older snapshot remains **contractually valid** up to the grace bound. Classify this as `ALLOWED_STALE`, not immediately `CRITICAL_CORRUPTION`.

Conversely, if a product was unpublished and policy mandates immediate removal, a still-accessible cached entry constitutes a `POLICY_VIOLATION` even 5 ms late. At Checkout, cached inventory hints must never authorize stock reservations even on a 1-unit mismatch.

### Example per-domain contracts

| Domain | Source owner | Staleness allowed? | What reconciliation checks |
| --- | --- | --- | --- |
| Public product description | Catalog | Yes, up to policy limit | Version, field projection, publish flag |
| Display pricing | Pricing | Conditionally | Region/currency/policy version, `validUntil` |
| Displayed stock count | Inventory | Conditionally | Hint/`loadedAt`; never used for reservations |
| Order status | Order | Tightly bounded | State transitions, operation ID/version |
| Personalized feed | Recommendation | Usually yes | User/scope/model version, privacy |
| Roles/permissions | AuthZ owner | Sensitive; normally none for actions | Live grants/revocations per policy |
| Balances / transaction quotas | Ledger/Promotion | Never stale on writes | Enforced at owner; audit monitors only |

**No single default TTL fits all domains.** Expiry and staleness caps must be signed off by each data owner based on stale-read blast radius.

## 3. Mandatory read checks vs shadow verification

```mermaid
flowchart LR
    U[GET public product] --> P[Policy / authorization]
    P --> C[Caffeine L1 / Redis L2]
    C --> R[Serve valid cached value]
    R -.async sample.-> Q[Verifier queue]
    Q --> B[Budget + per-key cooldown]
    B --> S[(Authoritative read API)]
    S --> D[Classify compare result]
    D --> M[Metrics/alerts/audit]
    U2[POST reserve stock] --> I[Inventory owner transaction]
    I --> O[Accept/reject command]
```

On the **Catalog read path**:

1. Application authenticates the caller and enforces scope/permissions.
2. Cache entries pass TTL, `sourceVersion` floor, and business-validity predicates.
3. Once served, the app may emit **a verification candidate**.
4. The verifier gate checks sampling dice, remaining budget, and recent per-key cooldown.
5. Selected jobs query the origin independently and classify discrepancies.
6. End-user response latency **never waits** on the verification job unless a custom use case specifically requires it.

On **write/reserve/charge paths**: stock, permission, quota, and commit invariants always execute inside the authoritative owner transaction. Seeing "99.99% of sampled cache reads matched" **never** justifies skipping transactional guards.

### When is synchronous verification required?

An API contract promising fresh reads — e.g., demanding `minimumVersion=118` — must uphold that guarantee directly on the **read path**: bypass cache below floor, query an up-to-date origin/replica, or fail/defer. Asynchronous shadow sampling cannot enforce synchronous read guarantees, so never treat high sample accuracy as an excuse to drop synchronous checks.

## 4. Which source is genuinely authoritative?

Comparing against the wrong source builds **false confidence**.

```text
Spring @Cacheable method:
  cache GET => v117
  verifier calls same @Cacheable method => v117
  comparator: EQUAL
```

That never queried the database — the verifier just compared the cache against **itself**.

Reconciliation reads must traverse a dedicated port bypassing the cache tier being audited:

- Call an independent repository or client completely outside the production `@Cacheable` path.
- Know that `@Transactional(readOnly=true)` does not automatically force primary routing, strong isolation, or bypass of ORM L1 persistence caches; inspect routing proxies and persistence contexts explicitly.
- When reading replicas, account for replay lag — never assume a replica holds the current authoritative version if contract demands latest.
- If owners expose `GET /internal/products/{id}?version=...`, verify that internal API **bypasses projection caches**, enforces auth/ACLs, and stays within budgets.
- Never compare Caffeine L1 against Redis L2 and call it "origin-reconciled": both caches can agree on stale or corrupted values.

### Three source read paths

| Read path | Suitable for | Limitations |
| --- | --- | --- |
| Primary / authoritative read API | Checking live current version per owner guarantee | Expensive; still races with concurrent writes |
| Read replica with commit/replay position | Auditing eventual consistency and lag | Triggers false mismatch noise when lagging |
| CDC / event log / read model | Catching pipeline drift and version gaps | Projections can share bugs; needs clear origin proof |

**Field-level ownership** matters too: Catalog owns product titles, Pricing owns prices, and Inventory owns stock counts. Never compare a composite multi-owner DTO against a single table and declare records broken.

## 5. Meaningful comparisons, not raw JSON string equality

Sound comparisons align on:

1. **Identity/scope:** tenant, resource ID, locale, currency, and user/policy scope.
2. **Schema/representation:** both sides follow matching field contracts.
3. **Existence state:** `FOUND`, `NOT_FOUND`, `TOMBSTONE`, `UNPUBLISHED`/`REVOKED`.
4. **Source version:** owner-issued revision, sequence, or generation.
5. **Business validity:** `validUntil`, `hardExpiresAt`, and access rights.
6. **Canonical projection:** values normalized under business equivalence rules.
7. **Timing context:** when the cache loaded, when the origin read occurred, and commit timestamp if known.

Example:

```json
{
  "tenantId": "t9",
  "productId": 42,
  "locale": "vi",
  "sourceVersion": 117,
  "name": "Bàn gỗ",
  "published": true
}
```

Avoid comparing raw JSON strings whenever:
- Serializers emit keys in arbitrary order.
- Decimals `1.0` and `1.00` mean the exact same monetary value.
- UTC timestamps and offset timestamps represent the same `Instant`.
- Fields are volatile like `viewCount` or `generatedAt`.
- One side carries debug-only metadata fields.
- Business semantics ignore JSON array ordering while serialized lists reorder.

Instead, map both snapshots into a **canonical DTO** and compare domain-meaningful fields. Identical `sourceVersion` with differing canonical fields signals mapping bugs or corruption — still check ownership and schema rules before declaring an incident.

## 6. Classification outcomes must carry clear operational meaning

```text
MATCH
  Version and projection match within a comparable snapshot.

ALLOWED_STALE
  Cache trails source yet remains inside the freshness contract.

OVERDUE_STALE
  Source holds a newer version and cache breached allowed lag / hard deadline.

SAME_VERSION_DIFFERENT_PAYLOAD
  Identical sourceVersion on both sides, yet canonical fields diverge.

REVOKED_OR_DELETED_STILL_SERVED
  Source confirms resource is unpublished/revoked, yet cache still serves it against policy.

CACHE_AHEAD_OR_SOURCE_BEHIND
  Cache version > source read version; suspect replica lag, rollback, or failover — investigate before crying corruption.

SCOPE_OR_SCHEMA_MISMATCH
  Tenant, locale, currency, policy, or schema incompatible.

INCONCLUSIVE
  Source timeout, untrusted source read, missing timestamps, concurrent updates, or non-comparable projections.

SKIPPED_BUDGET
  Check skipped due to rate cap, cooldown, or full queue.
```

Never toss `INCONCLUSIVE` outcomes into the denominator of **conclusive comparisons** as `MATCH`. Conversely, never hide how often the origin was unreachable — prolonged outages otherwise make mismatch rates look deceptively low.

### Standard rate convention

\[
\mathrm{ConfirmedMismatchRate}=
\frac{\mathrm{confirmed\ violations}}
{\mathrm{comparable\ verifications}}.
\]

Only **conclusive comparable pairs** belong in this denominator; always report `eligible candidates`, `sampled`, `attempted`, `inconclusive`, `skipped`, and sampling coverage alongside it. **A sample mismatch rate never guarantees zero errors outside the sample.**

## 7. Read-timing races between cache and origin

A version difference does not prove a broken cache pipeline:

```mermaid
sequenceDiagram
    participant C as Cache
    participant V as Verifier
    participant DB as Source
    participant W as Writer
    V->>C: Read cached snapshot v117
    C-->>V: v117
    W->>DB: COMMIT v118
    V->>DB: Read current
    DB-->>V: v118
    Note over V: Different versions; apply freshness policy
```

If the user received `v117` before `v118` committed, and the verifier read `v118` **after** the commit, seeing `v117 != v118` does not mean the user saw bad data. Under eventual consistency, `v117` may even stay valid for 30 seconds post-commit.

### Avoiding false temporal inferences

- Record `cacheReadAt`, `sourceReadAt`, and `sourceVersion` on both sides.
- Use trustworthy source-emitted `commitAt` or commit order to bound staleness age.
- Never use `now - cached.loadedAt` alone to compute lag against a **newer commit** — it measures entry age, not when the origin actually changed.
- If concurrent updates mutate multi-query reads mid-audit, take a consistent snapshot/version or classify `INCONCLUSIVE`.
- For strict non-regressing reads, enforce request `minimumVersion` directly **on the read path** rather than relying on delayed audits.
- Because invalidation messages can arrive out of order, enforce monotonic version floors/generations instead of trusting network delivery sequence.

## 8. Sampling plans: three strategies and their biases

**Per-request Bernoulli sampling:** each eligible read draws selection probability `p`.

- Scales cleanly with traffic: averages `p × readQPS` checks before caps kick in.
- Hot keys get checked frequently — **accurate** when estimating *the fraction of requests seeing bad data*.
- **Biased** if estimating *the fraction of distinct keys corrupted*, because hot keys dominate weights.

**Consistent per-key sampling:** select a subset of keys via hash modulo/range over a rotation period.

- Useful for keyspace audits and avoiding redundant hot-key checks.
- Cold or unvisited keys inside the slice may never run.
- Static hash masks miss the rest of the keyspace forever — rotate slices or epochs intentionally.

**Stratified sampling:** partition traffic across namespaces, endpoint classes, tenant tiers, payload sizes, origin owners, hot/cold tiers, or risk levels.

- Prevents low-volume critical endpoints from getting drowned out by massive public catalogs.
- To reconstruct **overall traffic** mismatch rates, re-weight by stratum population shares or report per stratum.
- Never leak unbounded tenant/user IDs into metric labels.

### Match sampling design to the question

| Question | Appropriate sampling |
| --- | --- |
| What % of read requests experience discrepancies? | Per-request traffic-weighted sampling |
| What % of cached keys hold errors? | Per-key sampling with known keyspace inclusion |
| Which namespace exhibits the most drift? | Stratified by namespace/risk |
| Are hot-key mismatches widespread? | Hot-key weighted + per-key cooldown |
| How many entries breach hard deadlines? | Check local TTL metadata first; query origin selectively |
| Are revoked permissions leaking? | **Mandatory synchronous authZ** + active tests; sampling only supplements monitoring |

Whenever TTL expirations and capacity evictions constantly churn keys, avoid claiming exact estimates of "% of all keys corrupted" solely from traffic-triggered reads.

## 9. Origin budgets: translating sample rates into SQL QPS

Notation:

- `R`: eligible cache-served reads/second.
- `p`: per-request selection probability.
- `k`: average origin queries **per executed verification**.
- `B`: origin QPS budget **reserved** for reconciliation after primary traffic and headroom.

Ignoring deduplication and retries:

\[
Q_{\mathrm{attempt}}=R\,p,\qquad
Q_{\mathrm{source}}\approx R\,p\,k.
\]

To keep average load inside budget:

\[
p \lesssim \frac{B}{R\,k}.
\]

### Quick calculation

```text
Cache-served public GETs: R = 20,000 requests/s
Planned sample rate:      p = 0.1% = 0.001
Queries per verification: k = 2 SQL queries
Expected sampled candidates: 20/s
Expected shadow SQL:         40/s

If the origin only allows 30 extra SQL/s:
  max average p = 30 / (20,000 * 2)
                = 0.00075 = 0.075%.
```

These calculate **mean rates only**, offering zero burst guarantees. Random draws cluster, SQL costs vary, timeouts/retries spike, and multi-pod autoscaling multiplies calls. Therefore **a probability parameter never replaces token buckets, concurrency caps, and global budgets**.

### Budgeting real origin resources

Beyond raw QPS, monitor `DB CPU/IO`, `active connections`, `query p99`, `replica replay lag`, network bytes, and competing workloads. An expensive join is not equal to a primary-key lookup — assign **weighted cost units** per query class where needed rather than counting bare SQL statements.

## 10. Multi-instance budget allocation and hard caps

With 10 Spring instances running audits, a local budget of 30 checks/s per pod permits **300 checks/s cluster-wide** — ten times the intended cap.

Sample policy:

```text
Global verification budget: 30 source queries/s
10 instances:
  local cap: 2 queries/s/instance (20/s)
  remaining: 10/s reserved for controlled background audits and bursts

Each instance:
  max in-flight source reads: 2
  bounded queue: 100 events
  request timeout: 150 ms
  zero automatic unlimited retries
```

These values are **illustrative**; tune per workload, shard, and region. Fixed per-pod local caps break during autoscaling — either dynamically rescale caps, coordinate via a global rate limiter with clear fail-closed behavior, or allocate tokens per shard/workload.

### Simple token buckets break when query costs diverge

One token = one *verification* holds only if every check has equal upper cost. If a 100-ID batch consumes far more DB capacity than a single-key `GET`, charge tokens proportional to cost units, cap batch sizes, and keep watching live DB CPU/IO.

### Never retry when budget runs out

`SKIPPED_BUDGET` is healthy operation. If queues fill or origin p99 climbs, the verifier **must drop samples**, never buffer infinitely or stall user requests. When an origin circuit breaker opens, mark outcomes `INCONCLUSIVE/DEFERRED` — never substitute `MATCH`.

## 11. Verification architecture that never blocks the read path

Serve valid cache hits immediately, then emit asynchronous candidates:

```mermaid
flowchart TD
    A[HTTP GET product] --> P[Authorization / scope]
    P --> C[Read Caffeine L1 / Redis L2]
    C --> V{Valid cache value?}
    V -->|No| O[Normal source load]
    V -->|Yes| R[Respond to caller]
    V -.immutable candidate.-> S[Sampling gate]
    S --> G{Cooldown + budget?}
    G -->|No| K[Count skipped]
    G -->|Yes| Q[Bounded verifier executor]
    Q --> D[Read authoritative source bypassing cache]
    D --> M[Compare version / policy / payload]
    M --> T[Metrics + controlled alerts]
```

**Core goal:** caller threads never wait on shadow reads. Even queueing must stay non-blocking without serializing giant JSON payloads on request threads.

Minimum safeguards:

- Candidates are **immutable DTOs**, never holding JPA managed entities or lazy proxies that break outside transactions.
- Candidates preserve verified tenant/locale/schema, `sourceVersion`, served timestamp, and the exact projection returned.
- Audit queries use dedicated pools/budgets without starving transactional connection pools.
- Queues stay bounded: drop overflow on full queue and increment `skipped_queue_full` without blocking.
- Reconciliation reads stay strictly side-effect-free — never mutating source or cache silently during comparison.
- Confirmed mismatches drive policy-governed investigation/remediation, never knee-jerk global cache wipes off a single sample.
- Logs scrub PII, retaining only bounded resource classes, versions, controlled digests, and outcomes.

## 12. Candidates and canonical projections

Example Java records for **Public Catalog**:

```java
public record ProductKey(
    String tenantId, String locale, long productId) {}

public record ProductProjection(
    long productId, String title, boolean published) {}

public record CacheSnapshot(
    String tenantId, String locale, long sourceVersion,
    Instant loadedAt, Instant hardExpiresAt,
    ProductProjection value) {}

public record VerificationCandidate(
    ProductKey key, CacheSnapshot cached,
    Instant servedAt, String endpointClass) {}
```

Never embed raw caller tokens or session identifiers inside candidates. Capture `servedAt` **the exact moment the cached snapshot is chosen for response**.

### Why capture `servedAt`?

```text
T1=10:00:10  Cached v117 served to user.
T2=10:00:11  Writer COMMITs v118.
T3=10:00:13  Verifier reads origin v118.
```

`v117 != v118` does not imply user error at `T1`: `v118` committed **after** the response went out. Comparing `servedAt` against a trusted `source.committedAt` separates post-read commits from genuine lag, keeping cross-node clock skew in mind — deterministic commit sequence numbers remain more reliable than raw wall clocks.

## 13. Bernoulli sampling with an injected RNG

```java
import java.util.function.DoubleSupplier;

public final class VerificationSampler {
    private final double probability;
    private final DoubleSupplier draw;

    public VerificationSampler(
            double probability, DoubleSupplier draw) {
        if (!(probability >= 0.0 && probability <= 1.0)) {
            throw new IllegalArgumentException("Invalid p");
        }
        this.probability = probability;
        this.draw = draw;
    }

    public boolean selected() {
        return draw.getAsDouble() < probability;
    }
}
```

Production wiring:

```java
VerificationSampler sampler = new VerificationSampler(
    0.001, () -> ThreadLocalRandom.current().nextDouble());
```

Deterministic unit test:

```java
@Test
void samplerUsesInjectedRandom() {
    assertTrue(new VerificationSampler(
        0.001, () -> 0.0004).selected());
    assertFalse(new VerificationSampler(
        0.001, () -> 0.004).selected());
}
```

This implements **per-request** sampling, giving hot keys higher selection odds. Estimating "% of distinct keys drifting" requires per-key sampling instead. Note also that adding cooldown changes true inclusion probabilities away from bare `p`; document weighting and coverage whenever computing estimates.

**Sampling probability is not a load cap.** Under sudden 10× traffic spikes, 0.1% of millions of requests still threatens the origin — enforce hard rate caps downstream of the sampler.

## 14. Per-key cooldowns and in-flight deduplication

If `product 42` handles 10,000 `GET`/s, `p = 1%` emits 100 redundant checks/s for the **exact same key**.

A local cooldown filter:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class LocalVerifyCooldown {
    private final Cache<ProductKey, Boolean> scheduled =
        Caffeine.newBuilder()
            .maximumSize(50_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .build();

    public boolean tryMark(ProductKey key) {
        return scheduled.asMap()
            .putIfAbsent(key, Boolean.TRUE) == null;
    }
}
```

**Practical caveats:**

- `putIfAbsent` deduplicates within **one JVM**, not across 10 sibling pods.
- Caffeine may evict entries prior to 20s under capacity pressure, so cooldowns never provide a hard global QPS limit.
- Failed enqueues can leave the cooldown marker active for 20s and reduce coverage; safe rollback requires **compare-and-remove** with a unique token rather than blindly invalidating concurrent tasks.
- Cooldown starts at scheduling time, not upon successful source completion.
- Suppressing hot keys distorts naive request-level sample weights; document sampling design carefully.

Adding an `inFlightByKey`/single-flight registry ensures at most one active origin verification per key inside a JVM. Redis distributed locks only reduce cross-pod duplication; lease timeouts and failovers never prove business correctness.

## 15. Bounded queues and concurrency caps

Example executor configuration:

```java
ThreadPoolExecutor verifierPool = new ThreadPoolExecutor(
    2, 2,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(100),
    threadFactory,
    new ThreadPoolExecutor.AbortPolicy()
);
```

Supply an app-managed `threadFactory` with proper shutdown lifecycle and failure logging. Never use unbounded thread pools or `CallerRunsPolicy` on HTTP threads: once the queue fills, `CallerRunsPolicy` forces the user's request thread **to run the DB query synchronously**.

```java
try {
    verifierPool.execute(() -> verifier.verify(candidate));
} catch (RejectedExecutionException rejected) {
    metrics.markSkipped("queue_full");
}
```

Never call `Future.get()` or block the caller thread on verification. If an endpoint truly requires fresh synchronous verification before responding, build an explicit read path rather than mislabeling it shadow sampling.

### Concurrency limits differ from query rate caps

Two fast threads can still fire 2,000 indexed queries/s, so `maxThreads=2` alone will not enforce a 30 SQL/s cap. Conversely, a 30/s token bucket still lets 30 stalled queries saturate a pool. **Combine QPS limiters, concurrency bulkheads, timeouts, and retry budgets.**

## 16. Multi-layer budget pipeline

```text
Cache valid hit event
  ↓
Eligibility / risk stratum
  ↓
Sampling probability
  ↓
Per-key cooldown and in-flight dedup
  ↓
Global/per-owner query budget
  ↓
Nonblocking bounded queue
  ↓
Concurrency semaphore, source timeout
  ↓
Read-only authoritative source
  ↓
Compare + emit controlled metrics
```

- **Global cap:** bounds total checks across autoscaling pods. If hosted in Redis during a Redis partition, define clear fail-closed rules (typically skip audits rather than running uncapped).
- **Per-owner cap:** separate Pricing vs Inventory budgets so Catalog audits never starve Checkout.
- **Per-shard cap:** protect hot DB partitions from concentrated verification load.
- **Adaptive sampling:** throttle `p` down automatically when DB CPU, I/O, p99, or pool wait climbs, ramping back gradually after recovery.
- **Cost units:** distinguish single-row lookups from 100-row batch joins via weighted cost tokens.
- **Emergency kill switch:** provide feature flags and circuit breakers to shed shadow audits immediately and protect primary traffic.

Overloaded verifiers must **shed samples cleanly and count skips**, never turning an observability tool into an origin outage.

## 17. Batch verification: cut round trips without unbounded scans

A batch verifier might group up to 20 product IDs for the same tenant:

```sql
SELECT tenant_id, product_id, source_version,
       published, title, committed_at
FROM catalog_product
WHERE tenant_id = :tenantId
  AND product_id IN (:ids);
```

This illustrates a Catalog-owner-approved data model; confirm `committed_at` and its semantics are genuinely maintained by the origin. Batching lowers network round trips, yet **does not compress 20 row lookups into the cost of 1 row lookup**.

- Enforce strict max batch sizes, query deadlines, and batches/s limits.
- Batch only keys sharing the same origin owner, shard, and isolation scope.
- Ensure proper index coverage; huge `IN` clauses, joins, and non-covering indexes spike DB work.
- When spanning multiple tables, enforce consistent snapshot isolation to avoid reading torn multi-commit state.
- Monitor **query counts, rows scanned, CPU, DB p99, and bytes**, not just batch call rate.
- Classify batch `NOT_FOUND` rows carefully across deletions, wrong tenants, replica lag, or malformed keys.
- Never replace sampling with periodic full-table hashes or `COUNT(*)` scans that scale linearly with total keyspace.

### Never scan Redis with `KEYS *`

`KEYS *` blocks busy Redis instances and risks exposing key metadata. Where keyspace audits are truly needed, pace incremental `SCAN` loops within namespaces under tight rate limits — remembering `SCAN` across live mutations can duplicate or skip keys, and Redis Cluster requires scanning shard by shard. Note also Caffeine's `asMap().keySet()` covers **only one JVM's memory**, never the cluster.

## 18. Source readers must bypass the cache under test

In Spring, isolate the origin reader into its own non-cached bean:

```java
@Service
public class ProductSourceReader {
    private final ProductRepository repository;

    public ProductSourceReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public Optional<ProductSourceRow> findAtSource(
            String tenantId, long productId) {
        return repository.findByTenantAndProductId(
            tenantId, productId);
    }
}
```

Implement interfaces and DTOs per project standards, verifying critical runtime details:

- The source reader **carries no `@Cacheable` annotations** and never calls cached production services.
- `readOnly=true` alone does not guarantee primary DB routing; if read-only queries route to lagging replicas, the verifier can read older state than the cache.
- JPA persistence contexts can serve cached L1 entities inside a transaction instead of issuing fresh SQL; isolate snapshots via fresh transactions or clears where needed.
- `readOnly` is not a security firewall against side effects (stored functions, triggers, interceptors); enforce read-only DB roles or scoped read-only owner APIs.
- Read multi-field entities from consistent snapshots/aggregates rather than mixing timestamps across commits.
- Never grant verifier accounts write access to "auto-fix" origin records upon mismatches.
- Lock down internal verification APIs with strict auth/tenant guards — never leave "read any record" endpoints exposed.

### What does comparing Caffeine L1 against Redis L2 show?

```text
L1 v117, Redis v118:
    Proves the two cache tiers are out of sync.
L1 v117, Redis v117:
    Both tiers agree, yet both may still be stale vs origin.
L1 v117, origin v118:
    Real discrepancy to evaluate against freshness policy.
```

Never report "origin verified" after comparing only L1 and L2. Also ensure multi-tier reads emit at most **one verification candidate** rather than firing duplicates from both wrapper and coordinator layers.

## 19. Comparators prioritize scope, existence state, and version

Evaluate checks in strict priority order:

1. Tenant, locale, resource ID, schema/representation compatibility.
2. Existence/lifecycle state: `FOUND`, `TOMBSTONE`, `UNPUBLISHED`, or `REVOKED`.
3. Equal versions: compare canonical payload fields.
4. Newer origin version: inspect commit timing, read timing, allowed staleness, and `requiredVersion`.
5. Cache version ahead of origin: suspect replica lag, wrong routing, or rollback — **never overwrite newer cache entries with older origin state**.
6. Insufficient evidence: return `INCONCLUSIVE` instead of guessing `MATCH` or crying corruption.

Illustrative Java implementation:

```java
enum VerificationOutcome {
    MATCH, ALLOWED_STALE, OVERDUE_STALE,
    SAME_VERSION_DIFFERENT_PAYLOAD,
    REVOKED_OR_DELETED_STILL_SERVED,
    CACHE_AHEAD_OR_SOURCE_BEHIND,
    SCOPE_OR_SCHEMA_MISMATCH,
    INCONCLUSIVE
}

public record SourceProduct(
    ProductKey key,
    long sourceVersion,
    Instant committedAt,
    boolean published,
    ProductProjection projection
) {}

public final class ProductComparator {
    public VerificationOutcome compare(
            VerificationCandidate sample,
            SourceProduct source,
            Duration allowedLag) {
        CacheSnapshot cache = sample.cached();
        if (!sample.key().tenantId().equals(cache.tenantId())
                || !sample.key().locale().equals(cache.locale())
                || !sample.key().equals(source.key())) {
            return VerificationOutcome.SCOPE_OR_SCHEMA_MISMATCH;
        }

        if (!source.published()) {
            // Source may have unpublished AFTER the cache response
            // was served; do not blame the earlier read.
            if (source.committedAt() == null
                    || source.committedAt().isAfter(sample.servedAt())) {
                return VerificationOutcome.INCONCLUSIVE;
            }
            return VerificationOutcome.REVOKED_OR_DELETED_STILL_SERVED;
        }

        if (cache.sourceVersion() == source.sourceVersion()) {
            return cache.value().equals(source.projection())
                ? VerificationOutcome.MATCH
                : VerificationOutcome.SAME_VERSION_DIFFERENT_PAYLOAD;
        }
        if (cache.sourceVersion() > source.sourceVersion()) {
            return VerificationOutcome.CACHE_AHEAD_OR_SOURCE_BEHIND;
        }

        // Source version is newer; commit may have occurred AFTER
        // the cached response was served.
        if (source.committedAt() == null
                || source.committedAt().isAfter(sample.servedAt())) {
            return VerificationOutcome.INCONCLUSIVE;
        }

        Instant lagDeadline = source.committedAt().plus(allowedLag);
        return sample.servedAt().isBefore(lagDeadline)
            ? VerificationOutcome.ALLOWED_STALE
            : VerificationOutcome.OVERDUE_STALE;
    }
}
```

**Limitations:** This suits a public catalog with reliable origin `committedAt` timestamps and explicit `allowedLag`; `ProductProjection` uses immutable value equality. Production implementations must also cover origin `ABSENT`/tombstones, caller `minimumVersion`, soft/hard deadlines, publish/revoke rules, and clock skew. If `committedAt` and `servedAt` lack a common trustworthy clock baseline, fall back to commit sequence numbers or classify `INCONCLUSIVE`.

A **zero-stale** service must never set `allowedLag=30s` merely to inflate its `MATCH` score.

## 20. Canonicalization and payload hashing

Raw JSON comparisons trigger false alarms:

```json
{"title":"Bàn","price":"1.00","tags":["a","b"]}
```

versus:

```json
{"tags":["b","a"],"price":"1.0","title":"Bàn"}
```

are identical if domain semantics treat `tags` as a set and normalize decimal scale — and **unequal** if tag ordering carries meaning. Define canonicalization per domain rules:

- Include only fields owned by that origin, stripping volatile metadata like `accessAt`.
- Normalize decimals, timestamps, Unicode forms, and null vs empty fields per contract.
- Sort unordered collections deterministically; preserve exact order for sequence lists.
- Track both `schemaVersion` and `canonicalizationVersion` — never compare hashes generated by incompatible codecs.
- Divergent hashes across differing `sourceVersion`s **do not prove corruption**.

To save network bandwidth and log space, both sides may compare **SHA-256 digests of canonical bytes** when sharing the exact same canonicalization scheme. Remember hashes do not prove freshness if both sides read a lagging replica, nor do they anonymize low-entropy inputs that remain guessable if logs leak.

### Never hash whole tables every minute

Scanning millions of rows repeatedly just to compute checksums saturates DB CPU/I/O and hurts live traffic. Rely on incremental versioned partitions, bounded key sampling, CDC/outbox streams, and periodic offline audits when deep checks are needed.

## 21. Negative caches, tombstones, and deletions

Finding a cached `Product 42 exists` while the origin returns `NOT_FOUND` has several possible causes:

- Record was deleted and invalidation has not arrived yet.
- Reader and verifier targeted different tenants or partitions.
- Read-replica lag or differing query filters.
- Record was unpublished and excluded by default origin queries.
- Version or namespace prefix mismatch.

Origin APIs should return **typed states**: `FOUND(version)`, `DELETED(version)`, `UNPUBLISHED(version)`, `NO_PERMISSION`, `TRANSIENT_ERROR`. Plain generic HTTP 404s cannot distinguish deletions from routing differences.

### Negative caching carries staleness risks too

```text
T0   Product 99 missing; cache writes NOT_FOUND with 30s TTL.
T10  Product 99 gets created in origin at v1.
T15  Cache still serves NOT_FOUND.
```

Depending on contract, 15s negative lag might be `ALLOWED_STALE` for public listings or a policy violation requiring immediate invalidation on publish. Sample **negative cache hits** explicitly in their own stratum with matching denominators.

Versioned `DELETED`/tombstone entries also need careful retention so a delayed loader reading `v117` never resurrects positive state over a `v118` tombstone.

## 22. Read-replica lag and failovers: when are readings trustworthy?

```text
T1 Primary origin COMMITs product v118.
T2 Redis/Caffeine still hold v117.
T3 Read replica lags at v117.
T4 Verifier reads replica v117 => matches cache.
T5 Verifier logs MATCH.
```

That `MATCH` at `T4` **does not prove caches match current truth**. When comparing against live authoritative state:

- Query the primary or owner API with strong read guarantees.
- Or wait with a bounded timeout until the replica passes `minimumVersion=118` / commit LSN.
- Track replica lag directly and classify `INCONCLUSIVE_SOURCE_STALE` when behind threshold.
- Never hammer lagging replicas in tight retry loops during lag spikes.
- Never treat Redis locks or `WAIT` as proof of origin consensus or DB durability.

### When cache sits ahead of origin read

Observing cache `v119` against origin `v118` suggests replica lag, DB rollback/misrouting, or cache poisoning. **Never overwrite `v119` blindly with `v118`.** Query the true primary owner first and repair intentionally only with verified authority.

## 23. Never let audits escalate into a cache stampede

A misconfigured verifier can pile extra origin reads right onto an active incident:

```text
Normal:
  User reads 20,000/s, 95% hit ratio.
  Verifier runs 20 reads/s.

Redis outage:
  L1 cold, user misses surge.
  Verifier stubbornly keeps firing 20/s or retrying endlessly.
  DB already overloaded; error rates escalate.
```

Operational rules:

1. Prioritize **live user origin requests** strictly over shadow audits.
2. Monitor backpressure signals: p99 latency, DB CPU, pool waits, and queue depth.
3. Automatically throttle or halt sampling during severe origin stress.
4. Count overload skips explicitly so dropped coverage stays visible.
5. Enforce strict timeouts and backoff — **never retry every failed audit**.
6. Never kick off full-keyspace scans to "check everything" right after Redis recovers.
7. Ramp sampling back slowly with jitter after incidents resolve.
8. Keep customer PII out of audit pipelines and reports.

Whenever a verified cache fault threatens critical correctness, trip **cache bypass or fail-closed mode** immediately per endpoint policy — never wait for sampling sweeps to finish.

## 24. Evidence-driven mismatch response runbook

Minimal operational workflow:

```text
1. Alert fires on rising confirmed mismatch rate.
2. Verify sample scope, tenant, schema, versions, and read timestamps.
3. Rule out origin primary switches, replica lag, outages, and clock drift.
4. Check freshness contract: ALLOWED_STALE vs confirmed VIOLATION?
5. Trace invalidation/outbox lag or Caffeine L1 vs Redis L2 divergence.
6. Inspect stale refill races, TTL resets, tombstones, and key collisions.
7. Bound impact radius; switch sensitive endpoints to bypass/fail-closed if needed.
8. Run rate-capped, version-guarded repairs scoped by sourceVersion/generation.
9. Validate recovery via independent sampling alongside origin QPS/p99.
10. Document root cause; add regression tests and refine alerts.
```

**Never auto-flush all of Redis or refresh every key** off a single mismatch: if replica lag caused the alert, a broad flush wipes healthy cache entries and slams the DB. Whenever executing repairs, enforce **atomic version fences**, idempotency, and strict tenant scoping.

Alerts must emit safe metadata only: `namespace`, `outcome`, `cacheVersion`, `sourceVersion`, `samplingPolicyVersion`, and `timeWindow` — never raw customer objects, passwords, tokens, or payloads.

## 25. Measure coverage, cost, and accuracy separately

Track at least three metric families:

**Sampling volume:**

| Metric | Meaning |
| --- | --- |
| `cache_verify_eligible_total` | Cache-served reads eligible for sampling |
| `cache_verify_selected_total` | Candidates picked by the sampler |
| `cache_verify_submitted_total` | Tasks actually accepted into the executor |
| `cache_verify_skipped_total{reason}` | Skips by cooldown, budget, queue full, circuit open |
| `cache_verify_inflight` | Concurrent verifications currently executing |
| `cache_verify_queue_depth` | Executor queue backlog |
| `cache_verify_source_requests_total` | Origin requests from audits (kept separate from user traffic) |
| `cache_verify_source_rows_total` | Origin rows scanned/fetched across batches |

**Accuracy/quality:**

| Metric | Meaning |
| --- | --- |
| `cache_verify_result_total{outcome}` | `MATCH`, `ALLOWED_STALE`, `OVERDUE_STALE`, `INCONCLUSIVE`, etc. |
| `cache_verify_age_seconds` | Snapshot age since `loadedAt` at serve time |
| `cache_verify_version_gap` | Version delta across shared owner sequences |
| `cache_verify_mismatch_confirmed_total` | Evidence-backed violations |
| `cache_verify_source_unavailable_total` | Origin unavailable (never counted as `MATCH`) |
| `cache_verify_schema_mismatch_total` | Canonicalization or schema incompatibilities |
| `cache_verify_negative_stale_total` | Negative cache drifting behind origin |
| `cache_verify_unknown_timeliness_total` | Missing trustworthy commit order or timestamps |

**Operational impact:**

| Metric | Meaning |
| --- | --- |
| `cache_verify_source_latency_seconds` | p95/p99 histogram of shadow origin reads |
| `cache_verify_cpu_seconds_total` | Measured or estimated audit CPU cost |
| `db_query_qps` / `db_cpu` | Total live DB pressure (not just audit queries) |
| `db_connection_pool_wait_seconds` | Whether audits contend for connection slots |
| `cache_verify_batch_size` | Keys/rows per audit batch |
| `cache_valid_hit_total` | Lookups passing TTL, version, and scope checks |
| `cache_stale_if_error_served_total` | Degraded stale reads explaining mismatches |
| `outbox_oldest_pending_age_seconds` | Tracks rising invalidation lag |
| `api_latency_seconds` | End-to-end p95/p99 of user requests |

Names are **suggested instrumentation patterns**, not built-in defaults in Micrometer, Caffeine, or Redis.

### Prevent secret exposure and label cardinality blowups

Keep labels strictly bounded: `namespace`, `domain_owner`, `verification_outcome`, `error_class`, `tier`, `region`, or `sample_stratum`.

Never put raw Redis keys, emails, user IDs, request UUIDs, product titles, or per-object hashes into metric labels. Store investigation details in access-controlled, pseudonymized traces/logs with strict retention policies.

## 26. Rate formulas and mandatory denominators

For a given measurement window:

```text
eligible cache-served reads = 1,000,000
selected by sampler         = 1,000
skipped after selection     = 300
submitted                   = 700
source failed/inconclusive  = 100
comparable                  = 600

Among comparable:
  MATCH                     = 565
  ALLOWED_STALE             = 25
  confirmed violations      = 10
```

Compute cleanly:

\[
\mathrm{SelectionRate}=\frac{1000}{1\,000\,000}=0.1\%.
\]

\[
\mathrm{ExecutedCoverage}=\frac{700}{1\,000\,000}=0.07\%.
\]

\[
\mathrm{ComparableRate}=\frac{600}{700}\approx85.71\%.
\]

\[
\mathrm{ConfirmedViolationRate}_{\mathrm{comparable}}
=\frac{10}{600}\approx1.67\%.
\]

**Strict current match** (`MATCH` only) gives `565 / 600 ≈ 94.17%`; including `ALLOWED_STALE` gives `(565 + 25) / 600 ≈ 98.33%` as the **policy-compliant sample ratio**. Both numbers answer different operational questions.

**Never declare "1.67% of all cache requests are wrong" unconditionally:** the 300 skipped samples may skew due to cooldowns/load caps, the 100 inconclusive checks may cluster on failing shards, and gated reads may not be uniform. Weighted population estimates across strata require tracking inclusion weights and sampling metadata explicitly.

### Statistical confidence bounds

Even in true random samples, observing `0` mismatches across `n` comparable checks **never proves zero defects across the entire cache**. For `0` violations across `n` independent representative Bernoulli draws, a classic 95% upper bound ("rule of three") estimates:

\[
p_{\mathrm{upper,95\%}}\approx \frac{3}{n}.
\]

Thus `0/300` bounds error rates around **~1%** (not 0%), and `0/3,000` bounds them around **~0.1%**. Use proper Wilson or Clopper–Pearson intervals whenever violations are non-zero, observations correlate, or sampling skews.

**Repeated hits on a hot key are not independent key-level samples.** Estimating "% of distinct keys bad" requires key-level sampling units and variance calculations rather than counting 1,000 hits on one key as 1,000 independent proofs.

## 27. Micrometer and PromQL: unambiguous outcome reporting

Emit one outcome counter per **completed verification**:

```java
public final class VerificationMetrics {
    private final MeterRegistry registry;

    public VerificationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(
            String namespace, VerificationOutcome outcome) {
        registry.counter(
            "cache.verify.result",
            "namespace", namespace,
            "outcome", outcome.name().toLowerCase()
        ).increment();
    }

    public void skipped(String namespace, String reason) {
        registry.counter(
            "cache.verify.skipped",
            "namespace", namespace,
            "reason", reason
        ).increment();
    }
}
```

Supply `MeterRegistry` and `VerificationOutcome` imports matching your stack, and lock down `namespace` and `reason` via strict allowlists. Remember `cache.verify.result` alone cannot report `eligible/selected` coverage — combine it with the pipeline counters above.

Assuming Prometheus exports:

```text
cache_verify_result_total{outcome="match"}
cache_verify_result_total{outcome="allowed_stale"}
cache_verify_result_total{outcome="overdue_stale"}
cache_verify_result_total{outcome="same_version_different_payload"}
cache_verify_result_total{outcome="inconclusive"}
```

Example PromQL computing confirmed violation ratio over comparable audits:

```promql
sum(rate(cache_verify_result_total{
  outcome=~"overdue_stale|same_version_different_payload|revoked_or_deleted_still_served|scope_or_schema_mismatch"
}[15m]))
/
sum(rate(cache_verify_result_total{
  outcome=~"match|allowed_stale|overdue_stale|same_version_different_payload|revoked_or_deleted_still_served|scope_or_schema_mismatch"
}[15m]))
```

**Note:** Ensure numerator and denominator outcome lists align with your classifier; typically treat `CACHE_AHEAD_OR_SOURCE_BEHIND` as `INCONCLUSIVE` until replica/origin state is verified rather than auto-counting a violation. Also beware zero denominators producing PromQL no-data gaps — never map missing data to `100% MATCH`.

Apply `namespace`/`domain_owner`/`stratum` filters identically across **both numerator and denominator**, summing counters before dividing rather than averaging uneven pod ratios. Use `rate()` over windows large enough to smooth counter resets across deploys.

## 28. Alerting and runbooks weighted by severity and cost

Design alerts more thoughtfully than `mismatch > 0`:

**Critical correctness alerts**
- Origin evidence confirms cached revoked/deleted entries or wrong-tenant data were served.
- Identical `sourceVersion` yet mismatched canonical fields on sensitive data.
- Cache served below requested `minimumVersion`.
- Critical business decisions acted on cache data overriding authoritative checks — escalate immediately; sampling cannot replace transaction safety.

**Thresholded consistency alerts**
- Sustained climb in `OVERDUE_STALE` within a namespace across consecutive windows.
- Rising invalidation outbox lag or widening origin/cache version gaps.
- High negative-cache staleness following content publish waves.
- Unusual L1–L2 divergence or surging stale-refill rejections.

**Verifier health alerts**
- Falling `ComparableRate` due to origin timeouts: mismatch ratios lose validity.
- Rising `SkippedBudget`/`QueueFull`: audit visibility degrading.
- Verifier QPS, DB CPU, or pool waits crossing budget caps.
- Serializer or permission errors blocking origin reads.
- Sharp shifts in sampled volume from autoscaling or traffic mix swings.

### Volume-aware alert thresholds

One mismatch out of 2 comparable checks differs statistically from 1 out of 20,000. Pair **minimum sample floors**, confidence intervals, sustained duration, and business impact — while alerting immediately on any single confirmed security violation without waiting for 100 samples.

## 29. Deterministic unit tests and fault injection

Build testable components with injectable clocks, sources, samplers, and executors:

```text
FakeClock/ManualClock:
  controls servedAt, source committedAt, and hard deadlines

FakeAuthoritativeSource:
  simulates versions, tombstones, timeouts, and replica lag

ManualExecutor:
  holds queued verification tasks to control interleaving order

ControlledSampler:
  returns deterministic values above/below p

BudgetLimiter:
  grants 0, 1, N tokens or triggers full queues

Metrics spy:
  asserts selected, attempted, comparable, skipped, and outcomes
```

### Verification test matrix

| Case | Expected outcome |
| --- | --- |
| Cache and origin share version + canonical fields | `MATCH` |
| Identical version yet divergent canonical fields | `SAME_VERSION_DIFFERENT_PAYLOAD` |
| Cache v117 vs origin v118 inside stale budget | `ALLOWED_STALE` if policy permits |
| Cache v117 beyond stale budget | `OVERDUE_STALE` |
| Origin commit occurred **after** `servedAt` | Do not mark prior response overdue |
| Cache v119 vs replica v118 | Never overwrite cache blindly; inspect replica lag |
| Origin confirms `NOT_FOUND` | Classify deleted/absent per policy |
| Origin returns 403/revoked | Block cached body on access-controlled read paths |
| Cache tenant t9 vs origin tenant t10 | `SCOPE_OR_SCHEMA_MISMATCH`; scrub t10 data from logs |
| Different canonicalization versions | Never compare raw hashes directly |
| Origin timeout | `INCONCLUSIVE`; never count as `MATCH` |
| Sampler rejects candidate | Origin never called |
| Budget exhausted | `SKIPPED_BUDGET`; origin never called |
| Queue full | `SKIPPED_QUEUE_FULL`; user request never blocks |
| 100 sampled hits on one hot key | Per-key cooldown/single-flight cuts origin calls |
| 10 pods running concurrently | Global origin cap holds despite independent local caps |
| 20-key batch query | Cost bounded within exact tenant/owner scope |
| Delayed invalidation event | `sourceVersion` gate + classifier handle drift cleanly |
| Stale `v117` loader finishes after writer `v118` | Cache fence rejects late `v117` write |
| Redis L2 outage | Verifier avoids piling load on origin; respects degrade rules |
| Redis failover rolls floor backward | Strict readers distrust lower markers |
| Verifier accidentally calls `@Cacheable` method | Integration test catches self-comparison bug |
| Origin reader accidentally routed to lagging replica | Classifies inconclusive/lag, not current `MATCH` |
| Auto-repair hits spurious mismatch | Never wipes namespaces or overwrites newer revisions |

### Proving bounded origin cost

If running 100,000 cache reads under stochastic Bernoulli `p = 0.001`, **do not assert exactly 100 origin calls** — stochastic variance breaks brittle equality checks. Test exact selection counts using a deterministic fake RNG sequence, and assert **hard rate/concurrency ceiling enforcement** on the limiter. Validate origin QPS and p99 with verifier enabled vs disabled in integration benchmarks.

### Proving cache hits never block on origin checks synchronously

Spy on the owner repository during a valid cache `GET`: verify user response returns immediately with `0` synchronous origin calls on the request thread, while running the manual executor afterward executes `1` budgeted check. Measure p99 latency to confirm audits add negligible caller overhead and never disrupt single-flight loading.

## 30. Hands-on exercise: sizing an audit budget that spares Inventory

A platform runs **10 Spring Boot instances**, Caffeine L1 + Redis L2, PostgreSQL Catalog origin, and a separate Inventory owner guarding reservations. At peak:

- `R = 20,000` eligible public Catalog cache reads/s.
- Initial target sample rate `p = 0.1%`.
- Each Catalog verification runs `k = 2` indexed SQL queries on average.
- Catalog origin gives the verifier **30 SQL/s** max headroom before p99 degrades.
- Hot key `product:42` drives 25% of traffic; remaining keys follow Zipf.
- Audits run across all 10 pods; each pod holds a 100-item queue and max 2 in-flight workers.
- Redis occasionally times out; Caffeine L1 may hold snapshots prior to `hardDeadline`.
- Catalog publishes `v118` after `v117` with occasional 45-second invalidation delays.
- Read replicas can lag 5s; Inventory write paths demand strong invariants.

**Tasks:**

1. Define precisely the request-mismatch vs key-mismatch populations.
2. Calculate expected sampled verifications/s at `p = 0.1%`.
3. Calculate expected shadow SQL/s at `k = 2`. Does it exceed the 30 SQL/s budget?
4. Compute average max `p` under the cap, and explain why average math fails to protect bursts.
5. Design local/global limiters, queues, and concurrency caps protecting the 30 SQL/s ceiling.
6. Given `product:42` at 25% traffic, why does naive per-request sampling waste origin queries? Design cooldown + stratification.
7. Wire a source reader bypassing Caffeine/Redis/`@Cacheable` that avoids lagging replicas when current truth is needed.
8. With 45s invalidation lag (`v117` cache vs `v118` origin) under a 60s Catalog stale cap, what should the comparator emit?
9. If a product unpublishes immediately, should policy keep serving `v117` for 60s?
10. Cache holds `v119` while replica returns `v118`: should the verifier write `v118` back to cache? Why not?
11. At identical version `v118`, canonical titles differ — what should the comparator return?
12. When origin queries time out, do those counts enter the denominator of `confirmed mismatch rate`?
13. Write a test proving `QueueFull` returns valid cached responses synchronously without blocking caller threads.
14. Specify metrics covering selection, submission, inconclusive, comparable, confirmed mismatches, and DB QPS/latency.
15. Given `0` confirmed mismatches in 300 independent random samples, how confident can you be?
16. Explain why 99.9% verified Catalog accuracy still forbids Checkout from skipping authoritative Inventory transactions.
17. Design recovery after origin overload: drop sampling and ramp gradually without scanning the whole keyspace.

### Worked solutions

\[
R p=20{,}000\times0.001=20\ \mathrm{candidates/s}.
\]

\[
R p k=20{,}000\times0.001\times2=40\ \mathrm{SQL/s}.
\]

40 SQL/s **exceeds** the 30 SQL/s budget. Solving for the mean bound:

\[
p_{\mathrm{max,avg}}=\frac{30}{20{,}000\times2}
=0.00075=0.075\%.
\]

Pick a lower `p` for headroom, then still enforce global hard caps, concurrency semaphores, and per-key cooldowns. On origin 503/timeouts, record `INCONCLUSIVE` and throttle sampling down. Comparing `v117` vs `v118`, emit `ALLOWED_STALE` only when domain policy permits stale reads and timestamps confirm the response stayed within the grace window; immediate unpublishes forbid continuing for 60s. With `0/300` representative independent samples, the 95% rule-of-three bounds true violations at roughly ~1%, never proving zero defects.

## 31. Pre-deployment checklist for cache–origin reconciliation

- [ ] Origin owners identified per domain field without confusing read replicas with live authority.
- [ ] Shadow verification strictly decoupled from mandatory transaction checks.
- [ ] Keys, tenants, locales, currencies, permission scopes, and schemas aligned to one contract.
- [ ] `sourceVersion`/generation, deletion/revocation flags, and deadlines captured cleanly for classification.
- [ ] Verifier never calls the same `@Cacheable` method under audit.
- [ ] Source read path uses dedicated identity/read-only rules, timeouts, and isolated connection pools.
- [ ] Comparator clearly separates `MATCH`, `ALLOWED_STALE`, `VIOLATION`, and `INCONCLUSIVE`.
- [ ] Concurrent commits occurring after `servedAt` never get blamed as confirmed violations.
- [ ] Unsynchronized container timestamps are not relied on without ordering guarantees.
- [ ] Canonical projections strip volatile fields and enforce matching schema versions.
- [ ] Negative caches and tombstones carry dedicated verification paths.
- [ ] Security/revocation enforcement relies on mandatory auth boundaries rather than audit sampling alone.
- [ ] Sampling plan (per-request / per-key / stratified) and sample weights explicitly documented.
- [ ] Per-key cooldowns and in-flight coalescing prevent hot keys from draining audit budgets.
- [ ] Hard QPS/cost caps, concurrency bulkheads, and bounded queues enforced.
- [ ] Pod autoscaling never silently multiplies the global audit budget unchecked.
- [ ] Verifiers automatically shed samples or pause during origin stress and failovers.
- [ ] Retries and batch queries count strictly against origin budgets with zero infinite retries.
- [ ] Batch queries stay indexed, size-bounded, and tenant-scoped.
- [ ] Any Redis `SCAN` audits stay rate-limited and bounded — never unbounded `KEYS *`.
- [ ] Never auto-mutate origin state, wipe whole namespaces, or overwrite newer versions off single mismatches.
- [ ] Repairs apply atomic version guards/tombstones preventing stale refills.
- [ ] Telemetry separates `eligible`, `selected`, `submitted`, `skipped`, `comparable`, and `inconclusive`.
- [ ] Mismatch ratios divide strictly by `comparable` counts without masking origin outages.
- [ ] Sample coverage and confidence bounds reported cleanly without overclaiming from zero hits.
- [ ] Metrics and logs omit raw PII, tokens, and high-cardinality cache keys from labels.
- [ ] Automated tests cover races, source routing, replica lag, Redis failovers, full queues, and origin overload.
- [ ] Dashboards chart origin QPS/CPU/p99 right beside reconciliation and hit-rate metrics.
- [ ] Runbooks document triage, blast-radius containment, and rate-limited recovery.

## Conclusion

**Reconciling cached entries against the origin exposes version drift, scoping bugs, and invalidation failures — yet delivers value only when verification itself never overloads the origin.** Across **DATA_CACHING** with Caffeine, Redis, and Spring Cache, sample intentionally, read genuinely authoritative owners over dedicated cache-bypassing ports, compare **identity–version–business policy–canonical payload** rather than raw strings, and separate `MATCH`, `ALLOWED_STALE`, confirmed violations, and `INCONCLUSIVE`. Always pair sampling probabilities with **QPS budgets, per-key cooldowns, bounded queues, concurrency bulkheads, origin timeouts, and overload backoff**, reporting coverage and statistical bounds honestly. Above all, clean audit ratios never turn caches into transactional authorities: inventory, payments, and sensitive permissions always belong to the authoritative origin.
