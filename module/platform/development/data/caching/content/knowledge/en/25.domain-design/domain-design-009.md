# Choosing Data Permitted to Be Stale in Each Business Flow

> **Module:** DATA_CACHING · **Chapter:** Business Design
>
> Caches reduce latency and load on source databases/APIs by serving stored copies. Yet the most important question is not “How many seconds should the TTL be?” but **at this specific business step, which data is allowed to be stale, how stale, and what must happen if freshness cannot be verified?** The very same `price` or `inventory` field may tolerate brief staleness when browsing a catalog yet **must never serve as final truth** when charging money or reserving stock. Therefore, cache policies must start from **business flows and invariants**, and only then translate into keys, TTL, eviction, invalidation, Caffeine, Redis, Spring Cache, and HTTP caching.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Classify **each data element and step** in a flow into reference data, bounded-staleness data, read-your-writes data, and data requiring verification at an authoritative source.
2. Write testable **freshness contracts**: data scope, max staleness, revision requirements, cache/source failure behavior, affected parties, and measurement points.
3. Distinguish **entry age**, **snapshot age**, **commit-to-visible latency**, and **replication/event lag**, understanding why setting a TTL alone never guarantees an absolute staleness cap.
4. Identify stale values, stale membership, stale ordering, stale permissions, and read-your-writes failures across multi-step workflows.
5. Choose among **cache-aside**, **stale-while-revalidate**, **read-through**, **cache bypass**, **version/min-revision**, **conditional writes**, and **fail closed** according to real risk.
6. Separate Caffeine L1, Redis L2, Spring Cache, DB replicas, and HTTP/CDN: freshness at one tier does not prove other tiers are fresh.
7. Design cache keys, TTLs, event invalidation, retries, and source fallbacks around permissions, tenants, transactions, and source capacity.
8. Build Java/Spring examples and test/metrics plans proving **business correctness**, not merely hit ratios.

**Guiding question:** “If this cached copy lags behind a freshly committed change, is the consequence merely an unrefreshed UI, or can it cause wrong decisions, financial loss, data leaks, or broken uniqueness?”

## 2. “Permitted to Be Stale” Does Not Mean “Permitted to Be Wrong Forever”

A cached entry is a photograph of state known at some point in time. It can be:

- **Valid for an older snapshot:** product description revision 17 was committed, yet the source is now at revision 18.
- **Wrong about set membership:** a discontinued item still appears inside `availableProducts`.
- **Wrong about permissions:** a user’s approval rights were revoked, yet `canApprove=true` remains cached.
- **Inconsistent across sources:** price comes from catalog revision 18, promotion from revision 16, and shipping rules from another config.
- **Too stale for action decisions:** displayed stock says 3, while only 1 remains at checkout.

### 2.1. Same data, two different decisions

| Flow | Data used | Stale copy acceptable? | How to protect the invariant |
| --- | --- | --- | --- |
| Product browsing page | Indicative display price | Yes within published freshness budget | Present properly in context; do not commit checkout price |
| Order confirmation | Final price to charge | **Never rely on arbitrary cached prices** | Authoritative pricing/quoting, check expiry/version, commit transaction |
| Search results | “In stock” signal for ranking | Slight staleness okay if UI permits | At order placement, verify/reserve inventory at source |
| Stock reservation | Sellable quantity | Never commit solely from cache | Conditional update/transaction or reservation service |
| Revenue dashboard | Overview for monitoring | Few minutes lag okay if labeled “updated at…” | Never treat dashboards as settlement ledgers |
| Payment approval | Balance/limit at write time | Never rely on non-transactional caches | Verify and write inside the authoritative system |

Budgets like “10 seconds”, “1 minute”, or “5 minutes” in this lesson are **design-exercise assumptions**, not universal SLO recommendations. Real targets require business owner approval based on risk, compliance, and operational cost.

### 2.2. Stale valid for display does not mean valid for action

A page may display “about 12 items” or “low stock” from cache. Clicking **Buy Now** must never assume that quantity remains exact. At commit time, workflows must verify sources and handle state changes between **viewing** and **buying**.

## 3. Classify Data by Consequence Severity

Never label an entire endpoint “cacheable” or “uncacheable” before separating the fields and decisions that endpoint backs.

| Data class | Examples | Typical acceptable staleness | Starting policy |
| --- | --- | --- | --- |
| **Reference/discovery** | Public descriptions, images, articles, recommendations | Per UI budget, seconds to minutes | Cache with TTL/validators/invalidation; controlled staleness |
| **Statistical observation** | Analytics, aggregates, leaderboards | Per published reporting window | `asOf` snapshots, surface lag, avoid transactional decisions |
| **Session-owned data** | Edits the user just saved | Usually needs **read-your-writes** | Min-revision/version tokens or post-write cache bypass |
| **High-risk decisions** | Quotes, final prices, limits, orderable stock | Must satisfy defined currency at decision time | Read/write at source, verify quotes/versions, conditional operations |
| **Access/security rights** | Roles, account locks, consent, policy revocations | No stale positive auth if it grants revoked access | Authoritative checks or fail closed; tight revocation controls |
| **Coordination/uniqueness state** | Locks, idempotency, reservations, quotas | Needs atomic protocols and anti-replay | Transactions/conditional writes/fencing; never best-effort cache alone |

**Subtle asymmetry:** a stale **deny** locks out a newly granted user—an availability/UX issue. A stale **allow** after revocation can be a security breach. The two failure directions do not carry equal weight.

### 3.1. Even “low risk” needs explicit bounds

If a catalog permits 60 seconds of staleness, specify **60 seconds measured from where**: from when the source snapshot was created, when the cache filled, or when the external commit occurred? Different origins yield wildly different behavior under replica lag and batch refreshes. Never write “TTL 60s => data is at most 60s old” without proving loaders always read sufficiently fresh sources.

## 4. Define at Least Four Kinds of Freshness

### 4.1. Cache entry age

`cacheEntryAge = now - cachedAt`. Time since a value entered L1/L2. If a loader read a replica lagging 30 seconds and wrote the cache 1 second ago, entry age is just 1 second while data already lags **31 seconds or more** behind the DB primary.

### 4.2. Observed snapshot age

`snapshotAge = now - sourceSnapshotAsOf`, where `sourceSnapshotAsOf` reliably stamps the snapshot of **all contents** in the value. If an aggregated row joins un-synchronized dependencies, `product.updatedAt` alone may misrepresent the whole query’s snapshot.

### 4.3. Commit-to-visible latency

`commitToVisible = firstCompliantReadTime - commitTime` for a source event across a defined reader scope. Check across every pod/tenant/query because Redis L2 invalidation does not stop still-fresh Caffeine L1 or browser caches from serving old copies.

### 4.4. Replication and event lag

`replicaLag`, `CDC/outboxLag`, `invalidatedAt`, and `HTTP max-age` can stack along the path. Short Redis TTLs do not keep miss loaders from reading lagging replicas; invalidations hitting Redis do not mean L1s or CDNs updated.

~~~mermaid
flowchart LR
    W["DB COMMIT rev42"] --> R["Replica catches up"]
    W --> E["Outbox/CDC event"]
    E --> L2["Redis L2 updates/deletes key"]
    L2 --> L1["Caffeine L1 across pods"]
    L1 --> H["HTTP/CDN/browser refresh"]
    R --> M["Cache miss loader reads source"]
    M --> L2
~~~

**Technical takeaway:** TTL, snapshot age, and commit-to-visible are **different measurements**. Define SLAs in business terms first, then state exact formulas, measurement points, and clock/transaction assumptions per tier.

## 5. Writing Freshness Contracts per Business Step

A freshness contract actionable for coding and testing must answer:

1. **Who reads?** Public visitor, order owner, admin, fraud engine, or batch analytics?
2. **Why read?** Indicative display, allow/deny decision, suggestion, or irreversible write?
3. **What data unit?** Single field, entity, ordered list, count, multi-table projection, or multi-service snapshot?
4. **Stale by what criterion?** Snapshot age bound, commit-to-visible bound, minimum revision, session consistency, or active transaction?
5. **What if unmet?** Strong source read, skip caching result, labeled degraded response, or reject operation?
6. **Security constraints?** Must permissions/tenant/currency/visibility re-run on every cache hit?
7. **How to prove it?** Metrics, alerts, race tests, fault injection, and acceptance criteria?

### 5.1. Reviewable contract template

| Field | Example for catalog list |
| --- | --- |
| `Workflow` | User browsing public catalog |
| `DataScope` | Product title + thumbnail + “estimated” status by locale/tenant |
| `SourceOfTruth` | Catalog DB primary or versioned published snapshot |
| `StalenessModel` | Bounded eventual: post-commit, all pods observe new dataset revision within hypothetical 30s budget |
| `OnCacheMiss` | Load snapshot from proper source with coalescing and bulkheads |
| `OnCacheUnavailable` | Read source within concurrency budget; never turn errors into NotFound |
| `OnSourceUnavailable` | Serve stale only under dedicated stale-if-error policy; else degraded/503 |
| `AfterWrite` | Client that just edited a product requires at least committed revision |
| `Observability` | Stale violation rate, per-pod commit-to-visible, DB QPS, p99, cache hit/miss |
| `Owner` | Product/catalog owner approves, SRE confirms source capacity |

A contract table for **checkout** looks completely different: final price and stock require quoting/reservation/conditional transactions; caches serve UI hints only, never confirming orders from stale copies.

### 5.2. Never assign one “stale allowance” to a whole HTTP response with mixed risk

~~~json
{
  "productId": 982,
  "title": "Work Desk",
  "displayPrice": 899000,
  "availableLabel": "In stock",
  "canPurchaseNow": true
}
~~~

The first three fields can serve as display hints under a published freshness contract. `canPurchaseNow`, if interpreted as a **guaranteed order acceptance**, cannot share the same cache TTL. Shape responses more explicitly:

~~~json
{
  "productId": 982,
  "display": {
    "title": "Work Desk",
    "indicativePrice": 899000,
    "availabilityHint": "In stock",
    "catalogRevision": 41
  },
  "checkout": {
    "requiresFreshQuote": true,
    "requiresInventoryReservation": true
  }
}
~~~

This is an **illustrative API design**, not a fixed schema. Separating “potentially stale hints” from “transaction guarantees” keeps both code and clients from misreading assurance levels.

### 5.3. “Policy as data” example

Maintain a reviewable table or typed config per workflow:

~~~yaml
workflow: catalog.browse
dataScope: product-cards
freshness:
  model: bounded-eventual
  maxCommitToVisible: 30s  # learning assumption, must be measured and approved
fallback:
  cacheUnavailable: bounded-source-read
  sourceUnavailable: degraded-with-label
invariants:
  - never-use-display-inventory-to-confirm-order
  - validate-authorization-before-serving-cache
owner: catalog-team
~~~

Never paste YAML into code and treat comments as technical enforcement. Enforce clauses via deadlines, revisions, metrics, integration tests, and runbooks, with clear **owners**, change gates, and rollbacks.

## 6. From Workflow Steps to Authoritative Decision Points

### 6.1. Purchase flow

~~~mermaid
flowchart TD
    B["Browse catalog"] --> S["View product detail"]
    S --> C["Build cart"]
    C --> Q["Request time/version-bound quote"]
    Q --> V{"Quote still valid?"}
    V -->|No| Q2["Reprice and request confirmation"]
    V -->|Yes| R["Atomically reserve inventory"]
    R --> X{"Reservation succeeded?"}
    X -->|No| Y["Notify out of stock / alternatives"]
    X -->|Yes| P["Process payment per authoritative source"]
    P --> O["Commit order / idempotent result"]
    B -. "Cache title, images, indicative price" .-> S
    S -. "Cached availability is hint only" .-> C
~~~

**Boundary:** Descriptions, images, recommendations, and ratings can cache. Transaction prices lock via **signed/versioned/expiring quotes** that get verified; stock uses source reservations/conditional decrements. Never assume “Redis says `stock=5`” guarantees 5 units can be sold.

### 6.2. Permission administration flow

~~~text
Admin revokes user U's rights at T0.
Admin API COMMITs policy revision 62.

User U sends approve action at T1.
  - Relying only on Caffeine "canApprove=true" rev61:
    action may be wrongly accepted.
  - If policy contract demands revoke effective at commit:
    verify at authority/revision fence/fail closed.
~~~

Reading role labels on a profile page tolerates brief caching; **authorizing actions** must meet strict security policies. Stale denies after grants hurt UX; stale allows after revokes expose data or unauthorized mutations.

### 6.3. Reporting flow

A “Today’s Revenue” dashboard may pull snapshot `asOf=10:00` and display at `10:04` if business owners approve the lag. Closing books or settling payouts **must never** treat dashboard numbers as a ledger. When lagging, show **timestamps/snapshot generations** and “updating” markers; there is no need to hide indicative metrics during slow warehouse syncs when viewers understand they are provisional.

### 6.4. Customer support flow

Shipment tracking timelines may lag a few minutes, yet **refund decisions** must verify order state machines, policy eligibility, and idempotent claims at the source. Agents viewing stale timelines should see `lastUpdatedAt`; mutating actions verify the latest revision/expected state.

### 6.5. Actions read back immediately need dedicated semantics

After saving an address, a subsequent GET returning the old address for seconds violates **read-your-writes** even when fleet-wide contracts permit eventual consistency. Protect post-write sessions by passing minimum revisions in sessions/responses, bypassing stale L1, or routing reads to sources at or past the committed transaction. Never wave it away with “10s TTL is fine for all users”.

## 7. Three Guarantees Commonly Needed in One Product

| Guarantee | Meaning | Implementation options | Limitation |
| --- | --- | --- | --- |
| **Bounded eventual consistency** | Post-commit, new copies appear within a measured budget | TTL/hard age + invalidation events/CDC + bounded lag | Definition must cover L1/L2/HTTP and replicas |
| **Read-your-writes** | Caller who just wrote reads at least their committed revision | Revision tokens, primary routing, cache bypass/version check | Does not ensure other callers see it instantly |
| **Monotonic reads** | Within a session, readers never regress to older revisions after seeing newer ones | Track highest observed version, reject lower cached values | Requires well-ordered revisions for that scope |
| **Authoritative decision** | Decisions match transactional/source state at write time | Conditional updates, reservations, unique constraints, optimistic locking | Caching alone provides no transactional guarantees |

These terms are not interchangeable. “All pods converge within 30s” is an **operational SLO**, not linearizability. “After I update, I see my update” is session consistency, not instant visibility across everyone else’s lists.

### 7.1. Minimum revisions need matching comparison domains

`revision=54` for tenant 42 cannot compare directly to `revision=54` for tenant 84; pricing versions cannot compare to inventory versions. Across multi-source aggregates, define explicit generation/version vectors or snapshot publication protocols rather than comparing raw integers from independent systems.

### 7.2. Client-side limits

Returning `updatedAt` or `revision` helps clients identify what snapshot they see. Yet wall clocks drift across hosts; source-managed transactional revisions are more reliable. Clients cannot force Redis/replicas to emit newer revisions merely by sending a number; the server must **validate and fall back** when caches fall short.

## 8. Choose Cache Strategies by Workflow, Not Framework

### 8.1. Fresh hits, stale hits, and authoritative reads

~~~text
Request reaches CatalogReader
    |
    +-- Validate identity/tenant/permissions at boundary
    |
    +-- Inspect read contract:
          |
          +-- Display / bounded stale?
          |     -> L1/L2 cache hit meets policy -> return snapshot
          |     -> cache miss/expired -> bounded loader
          |
          +-- Require minimum revision?
          |     -> cache hit rev >= minRevision -> usable
          |     -> lower cache rev -> bypass/refresh from adequate source
          |
          +-- Final business decision?
                -> use transactional source/conditional command
                   per business protocol, not just cached read
~~~

**Never equate “reading from primary” with safe transactions:** reading primary at T0 and writing at T1 still races. Ordering requires reservations, conditional updates, or commit-time checks. Cache bypass fixes only half of stale-read hazards.

### 8.2. Cache-aside on display paths

On cache miss, query source DB/API and store into Caffeine or Redis with TTL. Simple and fits reconstructable data. Yet if loaders hit lagging replicas, TTL fails to bound commit lag. If a loader starts pre-commit and puts post-invalidation, stale snapshots re-enter the cache.

### 8.3. Stale-while-revalidate (SWR)

SWR serves entries past **soft** expiry within a bounded window while refreshing asynchronously. Fits low-risk discovery/aggregation to smooth p99, provided you define:

- Soft TTL: when background refresh triggers.
- Hard deadline: when stale copies **must stop** being served.
- On slow/failed refresh: how long stale may serve and whether labels appear.
- Per-key single-flight/coalescing and source bulkheads.
- Immediate bypass/eviction if permissions or transaction state change.

### 8.4. Stale-if-error does not mean infinite staleness

When Redis or DB fails, public catalog pages may return stale snapshots **within an approved budget** to preserve availability. For revoked permissions, limits, or balances, “source failed so return last cached value” can be a security/financial bug. Distinguish via **explicit policy**, never `catch (Exception)` returning caches across controllers.

### 8.5. Cache-through or write-through does not make source updates atomic

Write-through updates cache alongside the source, yet Redis and DB rarely share one transaction. Never assume “cache updated” guarantees every reader sees the revision across pods, retries, and partitions. Sensitive data needs authoritative commits and conditional protocols; cache synchronization is a secondary step that can fail.

### 8.6. Quick-selection table

| Flow/step | Suitable mechanism | What must never be assumed |
| --- | --- | --- |
| Public catalog display | Cache-aside + TTL + versioned invalidation | TTL always bounds age since DB commit |
| Personalized search suggestions | Checked-scope cache, short TTL; weigh privacy | Query-only shared keys prevent data leaks |
| Analytics dashboards | Snapshot generation + as-of watermark + bounded SWR | “Refresh succeeded” means all sources share one revision |
| View order right after edit | Min-revision token / bypass if needed | Fresh L2 means all pods’ L1s are fresh |
| Quote calculation | Pricing authority + quote ID/expiry/version | UI cached prices can authorize payment |
| Stock reservation | Conditional source update/reservation | Redis `GET stock` proves sellability |
| Revoked permission checks | Authoritative policy + fail closed when unverified | Stale cached `allow` remains usable |
| Cache outage during UI load | Bounded source fallback with timeouts/bulkheads | Fail-open is always safe and sources scale infinitely |

## 9. Designing Keys and Values Around Freshness Contracts

Keys identify **whose copy of what**, while value metadata identifies **which snapshot**. Both must align with domain scope.

### 9.1. Keys by business identity and variant

~~~text
catalog-card:v4:tenant42:product982:locale=vi
catalog-list:v5:tenant42:category=desk:sort=price:page=0:epoch=77
pricing-quote:v2:quoteId=Q123             (lookup only, never sole price authority)
report:sales:v3:tenant42:dataset=2026-12-05:generation=18
~~~

These examples do not prescribe one syntax; production must escape/canonicalize inputs or use deterministic `KeyGenerator`s. Keep tokens, emails, PII, and secrets out of raw keys when monitoring/Redis CLIs can inspect them.

### 9.2. Values must carry trustworthy freshness metadata

~~~json
{
  "payload": {"productId": 982, "title": "Work Desk"},
  "sourceRevision": 77,
  "snapshotAsOf": "2026-12-05T03:00:00Z",
  "cachedAt": "2026-12-05T03:00:01Z",
  "dataScope": "catalog-product-card",
  "schemaVersion": 4
}
~~~

`snapshotAsOf` is meaningful only when stamped from a **trustworthy source snapshot** with well-defined clock/transaction semantics. If “updated at” comes from a cache writer reading a lagging replica, that field proves nothing. Use monotonic revisions when clocks are untrusted, or combine both per contract.

### 9.3. Query membership caching and versioned namespaces

`products?available=true` can change even when a newly eligible ID was absent from prior results. Evicting by product ID misses filter/page/top-N updates. Embed a **tenant/dataset epoch** in query keys so related queries shift cleanly to a new namespace upon publish:

~~~text
Pre-ETL:  catalog-list:v5:tenant42:epoch76:filterF1
Post-ETL: catalog-list:v5:tenant42:epoch77:filterF1
~~~

Epochs must come from sufficiently fresh sources/metadata. If Pod A caches `epoch76` past SLA, it keeps hitting the old namespace. Old keys consume memory until TTL/eviction; plan capacity and churn caps.

### 9.4. Negative caching and access control

Short negative caching of `Missing` helps absorb non-existent ID probes against cache penetration; yet `CREATE` must invalidate `Missing`, and replica lag causing false `NotFound` must avoid negative caching. `403` is not `404`: never share cached `Missing` to hide permission failures or leak existence. Authorize before cache hits, separating **deny/allow** from source unavailability.

## 10. TTL Is an Implementation Parameter, Not the Policy Itself

### 10.1. Illustrative per-flow budgets (for illustration only)

| Data and step | Soft TTL | Hard TTL / max snapshot age | Extra mechanism needed |
| --- | --- | --- | --- |
| Public product card | 20 seconds | 90 seconds | Event invalidation, source→client lag monitoring |
| Recommended lists | 1 minute | 5 minutes | Dataset/model generation, refresh coalescing |
| Reporting dashboard | 2 minutes | 15 minutes | `asOf` watermark, “syncing” badge |
| Just-updated address | Never rely on TTL alone | Caller’s min revision | Read-your-writes |
| Final checkout price | Never use cache TTL as guarantee | Quote/transaction authority | Reprice/verify quote inside command |
| Transaction approval permission | Never serve stale allow | Policy authority | Fail closed / revocation guard |

Never copy these numbers straight into production. In particular, “hard TTL” measures only **entry age since cache fill** unless lag-free source loading is proven. Achieving a 30s commit-to-visible SLO requires verifying replication, CDC, L1, CDN, and refresh paths—not merely setting Redis `EX 30`.

### 10.2. TTL jitter and burst loads

Keys sharing identical TTLs expire simultaneously, causing Redis/Caffeine miss bursts and DB spikes. Apply per-key jitter where supported, single-flight hot keys, bulkhead loaders, and bounded refreshes—yet **never stretch hard stale windows** for hit ratios without business sign-off.

### 10.3. Expiration is not invalidation

- **TTL** limits damage from dropped invalidation events when loaders read accurate sources.
- **Invalidation** accelerates visibility of post-commit updates.
- **Revisions/epochs** let readers detect whether cached copies match active generations.
- **Conditional source operations** protect invariants at write time.

No single mechanism replaces the others across multi-service, multi-replica, multi-tier systems.

## 11. Correctness Across Caffeine, Redis, DB, and HTTP Tiers

~~~mermaid
flowchart LR
    B["Browser/private HTTP cache"] --> CDN["CDN/shared HTTP cache"]
    CDN --> API["Spring API"]
    API --> L1["Caffeine L1 on each pod"]
    L1 --> L2["Shared Redis L2"]
    L2 --> R["DB read replica / materialized view"]
    R --> DB["Authoritative DB primary"]
    W["Business writer"] --> DB
    DB --> E["Outbox / CDC / revision feed"]
    E --> L2
    E --> L1
    E --> CDN
~~~

Event arrows indicate **architectural intent to build**; an outbox does not automatically notify every tier or purge every client. Each tier has an independent cache lifecycle:

| Tier | Stored data | When source commits a new version |
| --- | --- | --- |
| Per-pod Caffeine L1 | Hot DTOs/queries in heap | `@CacheEvict` on Pod A does not clear Pod B’s L1 |
| Shared Redis L2 | Shared entries/versions | Can invalidate keys, yet in-flight writes/replica lag cause stale refills |
| Hibernate persistence context/L2/query cache | ORM-region entities/queries | External SQL/ETL bypasses ORM lifecycle callbacks |
| HTTP/CDN/browser | Stored HTTP responses, ETags, `max-age` | Purging CDN does not force fresh browsers to hit origin |
| DB replica/search index | Async replicated/indexed read copies | Cache misses can still load stale snapshots post-primary-commit |

### 11.1. Invalidation delivery can drop or lag

A Spring service can emit `ProductChanged(tenant42,id982,revision77)` after commit. Redis Pub/Sub fans out fast yet offline subscribers drop events; reliable convergence requires outboxes/durable event logs, checkpoints, reconciliation, or SLA-aligned TTL/hard age caps. Handlers must handle duplicates/reordering and never **decrement** current epochs on old events.

### 11.2. Post-commit deletes still race

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant C as Cache
    participant D as DB
    participant W as Writer
    R->>C: GET K
    C-->>R: miss
    R->>D: SELECT snapshot rev76
    D-->>R: rev76
    W->>D: COMMIT rev77
    W->>C: EVICT K
    C-->>W: OK
    R->>C: PUT K=rev76 after eviction
    Note over C: Stale rev76 resurrects
~~~

To prevent this, use **versioned keys/epochs**, min-revision checks, or separate revision fences; `SET NX` after bare eviction still lets an old loader fill an empty key. Where eventual staleness is allowed, enforce bounded TTLs and monitor stale windows.

### 11.3. Cache errors are not cache misses

A Redis GET timeout does not mean “key absent”. Services allowing fail-open on public catalogs may bypass Redis and query the DB **within source budgets**, never converting timeouts into `Missing` and 404s. For permissions, stale cached `allow` is never a valid fallback during policy-authority outages.

### 11.4. Source fallbacks must protect capacity

When Redis goes down, all requests turning into fake misses can exhaust DB connection pools. Apply source bulkheads, deadlines, hot-key single-flight, jittered backoff, load shedding, and business-defined degraded responses. Never track Redis hit rate in isolation while ignoring p99, source QPS, and stale breaches.

## 12. Spring Cache: Handy for Display, Needs Separate Boundaries for Strong Reads

### 12.1. Snapshot DTO example

~~~java
// Java 17 - illustrative model
import java.time.Instant;

public record CatalogCard(
        long tenantId,
        long productId,
        String locale,
        String title,
        long displayPriceCents
) {}

public record CachedSnapshot<T>(
        T payload,
        long sourceRevision,
        Instant sourceSnapshotAsOf,
        Instant cachedAt
) {}
~~~

`sourceRevision` is comparable within a scope (e.g., tenant/dataset) when the source defines ordering; `cachedAt` marks only cache-fill time; `sourceSnapshotAsOf` must carry well-defined source semantics. Keep DTOs immutable and free of managed JPA entities mutable outside the cache.

### 12.2. Cached reader for display paths

~~~java
// CatalogRepository.java - application interface, not a Spring API.
public interface CatalogRepository {
    CachedSnapshot<CatalogCard> loadPublicCard(
            long tenantId, long productId, String locale);
}
~~~

~~~java
// CachedCatalogReader.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CachedCatalogReader {
    private final CatalogRepository source;

    public CachedCatalogReader(CatalogRepository source) {
        this.source = source;
    }

    @Cacheable(
        cacheNames = "publicCatalogCards",
        key = "#p0 + ':' + #p1 + ':' + #p2",
        unless = "#result == null"
    )
    public CachedSnapshot<CatalogCard> readCached(
            long tenantId, long productId, String locale) {
        return source.loadPublicCard(tenantId, productId, locale);
    }
}
~~~

Cache-aside example for **public, low-risk data**, backed by L1/L2 managers configured with separate TTLs and eviction. Parameter names may lack debug metadata in SpEL, so `#p0`, `#p1`, `#p2` mark order explicitly. If `locale` varies in case or formatting, normalize at a trusted boundary consistently across reads and evictions.

**Limitation:** `@Cacheable` method bodies **skip execution on hits**. Placing auth, min-revision checks, domain TTLs, or “no stale” rules **inside the body alone** lets hits bypass them. Enforce access and freshness gates on a facade bean callers must traverse, or manage caches explicitly for stronger flows.

### 12.3. Policy gate running on every cache hit

~~~java
// DisplayPolicy.java
import java.time.Duration;

public record DisplayPolicy(
        Duration maxCacheEntryAge,
        long minimumRevision
) {
    public DisplayPolicy {
        if (maxCacheEntryAge.isNegative()
                || minimumRevision < 0) {
            throw new IllegalArgumentException("Invalid policy");
        }
    }
}
~~~

~~~java
// SnapshotFreshnessGate.java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class SnapshotFreshnessGate {
    private final Clock clock;

    public SnapshotFreshnessGate(Clock clock) {
        this.clock = clock;
    }

    public boolean usableForDisplay(
            CachedSnapshot<?> snapshot, DisplayPolicy policy) {
        if (snapshot == null || snapshot.cachedAt() == null) {
            return false;
        }
        Instant now = clock.instant();
        Duration entryAge = Duration.between(
                snapshot.cachedAt(), now);
        return !entryAge.isNegative()
                && entryAge.compareTo(
                        policy.maxCacheEntryAge()) <= 0
                && snapshot.sourceRevision()
                        >= policy.minimumRevision();
    }
}
~~~

**Do not overread this example:** it validates only **entry age** and known minimum revisions; **it does not prove the snapshot lags the DB by at most `maxCacheEntryAge`**. Without knowing the latest minimum revision, cached rev76 passes checks even after DB commits rev77. Bounding commit lag requires source versions, invalidation/replica lag bounds, and end-to-end tests.

### 12.4. Separating mandatory facade from cached method

~~~java
// CatalogReadGuard.java - implemented by application.
public interface CatalogReadGuard {
    void requireAccess(long principalId, long tenantId);
}

// VersionAwareCatalogSource.java
public interface VersionAwareCatalogSource {
    CachedSnapshot<CatalogCard> readPrimaryAtLeast(
            long tenantId,
            long productId,
            String locale,
            long minimumRevision);
}
~~~

~~~java
// CatalogDisplayFacade.java
import org.springframework.stereotype.Service;

@Service
public class CatalogDisplayFacade {
    private final CatalogReadGuard guard;
    private final CachedCatalogReader cache;
    private final VersionAwareCatalogSource source;
    private final SnapshotFreshnessGate gate;

    public CatalogDisplayFacade(
            CatalogReadGuard guard,
            CachedCatalogReader cache,
            VersionAwareCatalogSource source,
            SnapshotFreshnessGate gate) {
        this.guard = guard;
        this.cache = cache;
        this.source = source;
        this.gate = gate;
    }

    public CatalogCard view(
            long principalId,
            long tenantId,
            long productId,
            String locale,
            DisplayPolicy policy) {

        // Must execute for BOTH hits and misses.
        guard.requireAccess(principalId, tenantId);

        CachedSnapshot<CatalogCard> candidate =
                cache.readCached(tenantId, productId, locale);
        if (gate.usableForDisplay(candidate, policy)) {
            return candidate.payload();
        }

        CachedSnapshot<CatalogCard> current =
                source.readPrimaryAtLeast(
                        tenantId, productId, locale,
                        policy.minimumRevision());

        if (current.sourceRevision() < policy.minimumRevision()) {
            throw new IllegalStateException(
                    "Primary read did not satisfy revision contract");
        }

        // This fallback path does NOT blindly put into cache:
        // revision fences / key epochs must be handled separately.
        return current.payload();
    }
}
~~~

`VersionAwareCatalogSource` and `CatalogReadGuard` are **application-defined interfaces**, not Spring classes. This illustrates enforcing access and freshness outside caching proxies; production needs NotFound handling, overload guards, response mapping, telemetry, and `Clock`/`SnapshotFreshnessGate` bean wiring.

**Trade-off:** when candidates are stale, fallback reads the source yet **does not refresh the cache**, so subsequent requests still hit the source. Build dedicated repair paths: invalidate/advance epochs, write into versioned keys, and coalesce loads. Never blindly call `cache.put(key,current)` from arbitrary requests lest late writes regress revisions.

### 12.5. When to skip `@Cacheable` on a path?

When per-request logic evaluates **client minimum revisions, deadlines, hard stale limits, fallback budgets, and source snapshots**, `@Cacheable` hides too much detail. Use `CacheManager/Cache` directly or a typed cache adapter returning explicit states:

~~~text
HIT_ACCEPTABLE(value, revision, asOf)
HIT_TOO_OLD(value, revision, asOf)
MISS
CACHE_UNAVAILABLE(errorClass)
SOURCE_UNAVAILABLE(errorClass)
AUTHORITATIVE_NOT_FOUND
~~~

Use `@Cacheable` only where every hit obeys the contract or an outer facade enforces additional checks reliably.

## 13. Strong Write Points: Conditional Commands Protect Invariants

Order placement transactions require **never overselling** and **never using unconfirmed prices**. Browse-time price/stock caches cannot enforce those invariants.

### 13.1. SQL conditional reserve

~~~sql
-- Example RDBMS supporting transactions and row-level updates.
BEGIN;

UPDATE inventory
   SET available = available - :quantity,
       revision = revision + 1
 WHERE sku = :sku
   AND available >= :quantity;

-- Application checks affected row count == 1.
-- If 0: rollback or handle unavailable/out-of-stock.
-- If 1: write reservation/order state in the same transaction
--       when they share the transactional source.

COMMIT;
~~~

Checking `available >= quantity` **inside the source update** avoids unsafe check-then-act races:

~~~text
Thread A: GET cached stock=1
Thread B: GET cached stock=1
Thread A: accept order 1
Thread B: accept order 1
=> oversells without a conditional source operation
~~~

A single-source DB transaction does not enroll external payment gateways in the same atomic commit. Multi-service flows still require reservation expiry, idempotency, sagas/compensation, and uncertain-payment handling per business rules.

### 13.2. Spring service calling the source—not caches—to decide

~~~java
// InventoryRepository.java
public interface InventoryRepository {
    // Returns true only when the source conditional mutation
    // actually reserved quantity.
    boolean reserveIfAvailable(
            long tenantId, long skuId,
            long quantity, String requestId);
}
~~~

~~~java
// InventoryReservationService.java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public final class InventoryReservationService {
    private final InventoryRepository inventory;

    public InventoryReservationService(
            InventoryRepository inventory) {
        this.inventory = inventory;
    }

    @Transactional
    public void reserve(
            long tenantId, long skuId,
            long quantity, String requestId) {
        if (quantity <= 0 || requestId == null
                || requestId.isBlank()) {
            throw new IllegalArgumentException("Invalid request");
        }
        boolean reserved = inventory.reserveIfAvailable(
                tenantId, skuId, quantity, requestId);
        if (!reserved) {
            throw new IllegalStateException(
                    "Inventory not available for reservation");
        }
    }
}
~~~

Here, **`reserveIfAvailable`’s implementation must enforce `requestId` idempotency within the same transactional source** (e.g., unique constraints on reservation IDs). Outer `@Transactional` alone creates no distributed guarantees, does not stop replays if the repository merely decrements stock, and does not span transactions outside Spring’s `DataSource`.

### 13.3. Quotes may cache for lookup, yet must be verified on use

Quotes carry `quoteId`, `tenantId`, `priceVersion`, `currency`, `expiresAt`, and signatures/authority references. Checkout must verify expiration, caller/order ownership, current policy, and pricing authority—**never merely reading a cached DTO and trusting `valid=true`**.

**Reference flow:** `catalog displayPrice` → `request quote` → `verify quote + reserve inventory` → `pay idempotently`. Final charges come from verified quotes/authorities, never TTL-governed display data.

### 13.4. Avoid unprotected check-then-write

Never write:

~~~java
if (cachedStock > 0) {
    orderRepository.createOrder(); // Wrong without atomic reservation.
}
~~~

Even if `cachedStock` refreshed right before the check, another thread can claim the item before `createOrder`. Push business invariants into **conditional writes, unique constraints, transactions, or reservation protocols**, keeping caches strictly for read optimization.

## 14. Read-Your-Writes and Monotonic Reads After Mutations

### 14.1. Returning min revision in write responses

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "productId": 982,
  "committedRevision": 77,
  "status": "UPDATED"
}
~~~

Clients can subsequently request:

~~~http
GET /api/products/982 HTTP/1.1
X-Min-Revision: 77
~~~

`X-Min-Revision` is an **illustrative design header**, not a standard HTTP header. Servers must validate token scope/identity/expiry, never let client numbers bypass authorization, and follow:

~~~text
1. AuthN/AuthZ, tenant scope.
2. Check cached entry revision >= minRevision?
     Yes -> usable if all other guards pass.
     No  -> bypass/refresh from sufficiently fresh source.
3. If replica lags -> route primary or wait within deadline.
4. If unmet -> return clear error/retryable state, never serve
   an older revision pretending read-your-writes held.
~~~

A single min-revision token does not guarantee **cross-entity/dataset consistency** when independent sources keep independent versions. Aggregates need snapshot/generation tokens spanning the full scope or dedicated protocols.

### 14.2. Client/session monotonic reads

If a client already saw revision 77 on an earlier request, hitting a different pod afterward must not regress to rev76 under monotonic contracts. Clients or gateways can carry highest-seen revisions; servers verify cached values and fall back to sources. Never rely solely on sticky sessions: deploys, restarts, and failovers route users to pods with stale L1.

### 14.3. External writers and permissions

After an admin revokes permissions, access checks must not rely purely on token/role caches updated by best-effort events. Enforce policy-authority checks or appropriately consistent revision fences/denylists. When verification fails, **fail closed** on sensitive actions instead of falling back to cached `allow`.

## 15. Decisions When Caches, Sources, or Event Pipelines Fail

A policy is complete only when it specifies **what the system does when freshness cannot be guaranteed**. “Prioritize availability” never justifies fabricating bad business state.

### 15.1. Failure matrix by business point

| Failure | Catalog/UI | Dashboard | Checkout/Reservation | Permission checks |
| --- | --- | --- | --- | --- |
| Redis GET timeout | May read source within budget; never treat as 404 | Serve labeled old snapshot within hard limit | Never use cache to confirm prices/stock | Never turn timeouts into allow |
| Cache miss | Load source with load protection | Load published materialized snapshot | Call authority/conditional command | Authoritative policy check |
| DB primary error | Approved degraded/stale or 503 | Serve published snapshot with `asOf` and warning | Never proceed with unguaranteed transactions | Fail closed or strong fallback authority |
| DB replica lag | Usable within stale budget; track revision | Serve published watermarked snapshot | Bypass replica/use primary/proper protocol | Never decide from lagging replicas |
| CDC/outbox lag | Serve caches within measured bounds; alert | Display “syncing” | Never rely on lagging query caches | Never permit stale authorization |
| Caffeine L1 stale | Refresh/bypass when age/min-rev fails | Serve generation-compliant snapshots | Never let L1 decide commitments | Invalidate/bypass right at action boundary |
| Post-commit cache evict fails | Rely on TTL/repair, track stale budget | Reconciliation and watermarks | Committed DB transactions never auto-“undo” | Correctness incident if revoked allow persists |
| Source timeout with cached `Missing` | Do not reuse `Missing` if confirming recent CREATE | Mark data incomplete | Never treat “missing” as commit decision | Never infer deny/allow from errors |

### 15.2. Do not let fallbacks crush the source

If Redis L2 goes down, 50 pods falling back simultaneously to the DB for hot keys exhausts connection pools. That is a fleet-wide **cache stampede**: missing caches or synchronized expirations flood the source. Fail-open reads require:

1. **End-to-end deadlines**: cache attempts plus source fallbacks fit inside one request SLA.
2. **Source bulkheads**: cap concurrent loads per pod and cluster-wide.
3. **Single-flight**: coalesce same-key loads per JVM, adding distributed coalescing if warranted.
4. **Retry budgets and jittered backoff**: prevent drivers, apps, gateways, and clients from multiplying attempts.
5. **Load shedding**: return explicit errors/degraded responses past capacity instead of unbounded queueing.
6. **Hard stale policies**: use stale-if-error strictly on approved workflows, never indefinitely.

### 15.3. Safety when cache write outcomes are unknown

A Redis timeout on `SET/DEL` does not prove the command failed to execute. On best-effort caches, drop failed fills or re-invalidate/reconcile by revision; on idempotency keys, locks, and quotas, blind retries duplicate side effects or delete another owner’s state. Use conditional source operations, idempotency, and fencing. Post-commit cache errors never roll back DB commits.

### 15.4. Source outages change what “acceptable staleness” means

Allowing 10-minute dashboard lag during normal operation does not authorize showing 2-hour-old numbers unlabeled when the warehouse stalls for 2 hours. Define an explicit **outage policy**: whether stale snapshots display, which warning labels appear, when figures hide, when errors return, who gets alerted, and the hard time cutoff.

## 16. Designing Event-Driven Invalidation Around Business Meaning, Not Just Keys

### 16.1. Business events state what changed

~~~json
{
  "eventId": "evt-8c7f",
  "type": "CatalogProductChanged",
  "tenantId": 42,
  "productId": 982,
  "datasetRevision": 77,
  "affectedScopes": [
    "catalog-card",
    "catalog-list",
    "category-summary"
  ]
}
~~~

This illustrates **invalidation scoping**; avoid copying unnecessary sensitive identifiers onto message brokers. `datasetRevision` works only when a canonical authority maintains monotonic per-tenant/dataset revisions. Derive `affectedScopes` from domain dependencies rather than guessing from IDs seen in old caches.

### 16.2. Why “delete product ID” is insufficient

A price edit can move a product into or out of filters, reshuffle top-N lists, and shift paginated pages. Whenever a product was **absent from a cached list**, reverse indexes keyed by old list members miss it. For search/lists/counts/aggregates, invalidate via dataset/category epochs or complete dependency graphs.

### 16.3. Emit invalidations after commit

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as DB Primary
    participant O as Outbox/CDC
    participant C as Cache Consumers
    W->>DB: BEGIN + UPDATE + revision advance
    W->>DB: INSERT outbox event (when writer cooperates)
    W->>DB: COMMIT
    DB-->>W: committed revision77
    O->>DB: Read committed outbox / change log
    DB-->>O: revision77 event
    O->>C: Invalidate / advance epoch
    C-->>O: apply/checkpoint or retry
~~~

When external ETL/SQL scripts write outside the app, app-written outboxes **miss** those changes. Use DB-level CDC, triggers/revision protocols, or governance forcing all writes through one protocol—and always test external writes bypassing ORM.

### 16.4. Event ordering and duplicates

Event revision 78 can arrive before 77 across partitions or retries. Consumers must never lower epochs from 78 to 77 or re-PUT stale DTOs from late messages. Use monotonic comparisons/checkpoints, idempotent handlers, and **source generation/lineage IDs** in case backup restores reset counters. Pure Redis Pub/Sub lacks replay for offline pods; add reconciliation/TTLs or durable logs.

### 16.5. Policy version changes also need handling

When a workflow tightens from “5-minute stale allowed” to “30-second max”, Caffeine/Redis entries cached under the old policy may linger for 4 minutes. Enforcing policies at the **reader gate** immediately rejects overly aged entries; relying solely on write-time TTL leaves old entries live. For security/revocation shifts, plan explicit purges/epochs/bypasses instead of waiting for old TTLs to drain.

## 17. Measuring Freshness by Business Effectiveness, Not Hit Ratio Alone

### 17.1. Balanced dashboards track both availability and correctness

| Group | Metrics/observations | Question |
| --- | --- | --- |
| Cache | L1/L2 hits, misses, evictions, expirations, refresh latency | Is caching really cutting load? |
| Source | DB/source QPS, pool saturation, p95/p99, retry counts | Are fallbacks overloading sources? |
| Freshness | Source revision gap, snapshot age, commit-to-visible | Serving data staler than contracted? |
| Session | Read-your-writes breaches, per-session revision regressions | Do writers see older copies post-write? |
| Security | Accepted revoked permissions, bypassed policy checks | Are stale allows causing breaches? |
| Business | Checkout quote mismatches, rejected reservations, reprices | Did UI snapshots disrupt transactions? |
| Events | Outbox/CDC lag, oldest pending, dropped events, checkpoints | Are pods converging cleanly? |
| Content | Search membership/order/count mismatches | Do cached queries match sets and orders? |
| HTTP | Browser/CDN freshness, `Age`, revalidations, purge lag | Are clients stuck on stale copies past backend updates? |
| Capacity | Caffeine heap/GC, Redis bytes/evictions, lingering epochs | Are multi-version histories inflating cost? |

### 17.2. Verifiable definition of commit-to-visible

~~~text
T0  DB COMMITs domain event revision77.
T1  Change feed/outbox observes event.
T2  Redis/epoch invalidation applies.
T3  Every JVM local L1 learns epoch77 or expires past hard stale age.
T4  Synthetic/canary reads across serving paths
    stop returning revision76 against contract.

Observed SLO latency = T4 - T0, for the same data scope.
~~~

If an idle pod receives zero traffic, never assume it converged merely because no stale read was observed. Use canary probes, consumer watermarks, or explicit heartbeats to verify fleet coverage.

### 17.3. High hit rates are never enough

~~~text
Case X:
  cache hit = 99.5%
  low API p99
  recently revoked role gets stale allow for 45 seconds
=> Correctness failure despite gorgeous hit rate.

Case Y:
  cache hit = 91%
  API p99 within SLO
  checkout always reprices/reserves at source
  catalog staleness stays within budget
=> Far healthier business design.
~~~

Separate **hit ratio**, **source-load reduction**, **API latency**, **stale violation rate**, and **business invariant violations**. Even a “high HTTP 304 rate” does not automatically mean origins skipped DB queries.

### 17.4. Keep metric label cardinality bounded

Never put raw user IDs, unbounded tenant IDs, product IDs, quote tokens, cache keys, or private info in Prometheus labels. Use `workflow`, `data_class`, `cache_layer`, `policy_type`, `result=hit/too_old/error`, and age/revision-gap buckets. Investigate specifics via sampled, redacted, access-controlled traces.

## 18. Testing Freshness Policies with Business Scenarios

A test proving “`@Cacheable` calls repository once, skips second call” tests only mechanical plumbing. It **proves neither sufficient freshness** nor intact business invariants. Test policy gates, transactional sources, multi-pod invalidation, and concurrent schedules.

### 18.1. Policy tests with a fixed `Clock`

~~~java
// SnapshotFreshnessGateTest.java - JUnit 5, Java 17.
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class SnapshotFreshnessGateTest {
    @Test
    void rejectsExpiredEntryAndOldRevision() {
        Instant now = Instant.parse("2026-12-05T03:02:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        SnapshotFreshnessGate gate =
                new SnapshotFreshnessGate(clock);

        CatalogCard card = new CatalogCard(
                42L, 982L, "vi", "Work Desk", 899_000L);

        CachedSnapshot<CatalogCard> oldAge =
                new CachedSnapshot<>(
                        card, 77L,
                        Instant.parse("2026-12-05T02:59:00Z"),
                        Instant.parse("2026-12-05T03:00:00Z"));

        assertFalse(gate.usableForDisplay(
                oldAge, new DisplayPolicy(
                        Duration.ofSeconds(30), 77L)));

        CachedSnapshot<CatalogCard> recentButOldRevision =
                new CachedSnapshot<>(
                        card, 76L, now.minusSeconds(5),
                        now.minusSeconds(3));
        assertFalse(gate.usableForDisplay(
                recentButOldRevision,
                new DisplayPolicy(
                        Duration.ofSeconds(30), 77L)));

        CachedSnapshot<CatalogCard> acceptable =
                new CachedSnapshot<>(
                        card, 77L, now.minusSeconds(8),
                        now.minusSeconds(5));
        assertTrue(gate.usableForDisplay(
                acceptable,
                new DisplayPolicy(
                        Duration.ofSeconds(30), 77L)));
    }
}
~~~

This test verifies only **gate logic** on cache age and minimum revision. It does **not** prove `sourceSnapshotAsOf` reflects latest commits or DB replicas reached that version. Pair with DB/source integration tests to prove end-to-end bounds.

### 18.2. Race: cached value written after invalidation

~~~text
Reader A:
  cache miss product 982
  SELECT rev76
  [Barrier before cache PUT]

Writer B:
  UPDATE product 982; COMMIT rev77
  EVICT old cache entry / publish epoch77

Reader A:
  release barrier -> PUT rev76

Reader C:
  GET with minimumRevision=77
  Expected: never serve rev76.
~~~

Use latches/barriers/fake repositories to enforce the **exact schedule**. `Thread.sleep(100)` cannot guarantee the race triggers. With versioned keys, verify A puts only into `epoch76` while C reads `epoch77`. With revision fences, verify fences are not deleted alongside cache entries.

### 18.3. Two competing order requests

~~~text
DB primary inventory = 1.
Buyer A and Buyer B both view cached stock=1.
Both call reserve(quantity=1).

Expected:
  - Source conditional operation succeeds for at most one request.
  - Other request receives valid out-of-stock/conflict response.
  - Zero overselling even though both cache hits saw 1.
  - Idempotent replay with same requestId never deducts twice.
~~~

Test against a real database or faithful concurrency harness. Mocking a repository that returns true twice proves nothing about inventory invariants.

### 18.4. Permission revocation and authority failure

~~~text
T0 cache permission: user U canApprove=true (rev61).
T1 admin COMMITs revoke (rev62).
T2 U calls approve on a pod that missed invalidation.
T3 policy source times out.

Expected:
  - Action is not accepted from cached allow rev61.
  - When authority cannot verify, fail closed.
  - Record stale allow attempt, authority timeout, and response.
~~~

Also test **grants**: stale cached denies can block new grants; address via read-your-writes/UX contracts rather than leaving users locked out.

### 18.5. Read path through Spring proxy

For Spring Cache, run integration tests pulling beans from `ApplicationContext`; calling `new CachedCatalogReader(...)` skips `@Cacheable`. Verify auth guards run on hits, facades still reject cached revisions below minimum, and fallbacks never blindly write stale source copies back.

### 18.6. Test matrix by data class

| Test | What to prove |
| --- | --- |
| Browse product cache hit within stale budget | Returns allowed content with matching labels/contract |
| Browse product cache hard expired | Refreshes or rejects; never serves stale forever |
| Lagging source replica post-epoch bump | Never caches rev76 under `epoch77` when `minRevision=77` required |
| User edits profile then GETs | Read-your-writes: never regresses to lower revision |
| User moves from Pod A to Pod B | Monotonic session reads never drop revision |
| Product changes category | Query membership, sort, page/count match snapshot |
| Warehouse dashboard lag | Shows `asOf`/watermark or proper degraded/error state |
| Quote changes between browse and checkout | Reprices or rejects old quote; never bills UI cache |
| Concurrent inventory reservation | Source never oversells; replays with same `requestId` don’t repeat |
| Redis GET error | Bounded fallback; never turns errors into NotFound |
| Late outbox/CDC event | Measures commit-to-visible; alerts past budget |
| Duplicate/out-of-order events | Never lowers epoch or serves stale snapshots |
| Pod B Caffeine L1 offline | Redis invalidation does not auto-refresh B; test reconcile/TTL |
| CDN purged yet browser still fresh | HTTP `max-age`/ETag stays inside business stale budget |
| Positive/negative caches on CREATE/DELETE | Never retains wrong Found/Missing past contract |
| Source error with stale copy | Stale-if-error used only on approved workflows |
| Schema/representation upgrade | Old keys/versions never misread as new projections |
| Permission revoked | Never authorizes actions from cached allow |

### 18.7. Fault injection must measure source load after cache failures

Run representative multi-pod load; inject Redis unavailability, delayed CDC, replica lag, DB timeouts, and post-epoch cold caches. Measure API p99, source QPS, pool saturation, retries, stale violation rates, and recovery time **after** Redis turns healthy. Never run destructive fault injection in production without formal approval.

## 19. Practical Scenarios: Choosing Data Permitted to Be Stale

### A. Catalog card shows 45-second-old data

An app configures Caffeine `expireAfterWrite(60s)`. A user browses a product 45 seconds after an admin renamed it in the DB; the cache still serves the old name.

**Decision:** If UX approved eventual staleness for **public descriptions** with a commit-to-visible budget exceeding 45s, it is acceptable; if the budget is 30s, it is a breach. Inspect event delivery, L1 age, HTTP caching, and replica lag. Never treat “60s TTL” as a universal answer or proof of SLA compliance.

### B. Display price used directly at checkout

Catalog cached `displayPrice=899000`, while pricing authority just switched to `price=929000`. Checkout reads the cached card and charges `899000` because “the customer saw that price”.

**Decision:** Separate **indicative prices** from **valid committed quotes/offers**. Checkout must validate quotes/expiry/policy, notify price changes, and request confirmation per contract. Never treat display caches as price authority. If the business intentionally honors shown prices, issue an authoritative persisted quote/offer rather than relying on accidental cache staleness.

### C. Displayed stock is 1 while two buyers check out

Two users both read cached `available=1` from Redis. One completes checkout; the second attempts to order because their screen has not refreshed.

**Decision:** Bounded-stale **availability hints** are fine during browsing, yet `reserve` must check/decrement inventory atomically at the source. The second buyer receives out-of-stock/conflict per contract—never overselling. Shrinking TTLs alone never fixes commit-time races.

### D. Approval right revoked while cache keeps allow

Admin revokes U’s rights; Pod B’s Caffeine missed the event and keeps `canApprove=true`. U submits an approval to B.

**Decision:** Security violation—never accept cached `allow` if policy demands revocations apply by commit. Verify against policy authority or strong revocation/fencing mechanisms, failing closed if unverifiable. Short TTLs only shrink windows without enforcing the invariant.

### E. Profile just edited yet GET returns stale copy

Client PUTs an address and gets `committedRevision=27`; the next GET hits another pod returning `revision=26`.

**Decision:** Read-your-writes violation even when fleet-wide eventual consistency is allowed. Pass session min-revision tokens, reject caches under 27, route to primary/caught-up read models, or return deadline-bounded retryable responses.

### F. Dashboard shows “today’s revenue” while warehouse lags 12 minutes

Dashboard contracts permit up to 15 minutes lag. Batch ETL yields `asOf=09:48` when opened at `10:00`.

**Decision:** Display with explicit `asOf` and “estimated” status while within bounds; never use it for settlements or payouts. If the warehouse stalls 2 hours, trigger a dedicated **outage policy** rather than serving infinitely stale metrics.

### G. `ACTIVE` list wrong after external SQL update

An ETL flips product C from `INACTIVE` to `ACTIVE`; cached query previously held `[A,B]`, omitting C. The worker evicts only entity ID C.

**Decision:** Stale query membership. Invalidate by dataset/tenant epoch or broader dependency scopes since C never appeared in prior list members. Test membership, order, counts, and pagination—not just per-ID fields.

### H. Redis holds new epoch yet loader reads lagging replica

DB primary committed catalog rev42; Redis epoch is 42. A miss loader queries a lagging replica at rev41 and caches the result under key `epoch42`.

**Decision:** Correct versioned keys still fail if the source snapshot is stale. Loaders must satisfy minimum revisions (wait within deadline on replica, route to primary, or reject fill). Only then do epochs reliably block stale writes.

### I. Negative 404 cache lingers after CREATE

An unused ID caches `Missing` for 60 seconds. Seconds later the product is created successfully, yet immediate API reads still return 404 from negative cache.

**Decision:** On CREATE, invalidate negative keys and affected lists/searches, or read with `minRevision`/read-your-writes. Never cache `Missing` from lagging replicas or timeouts; separate authoritative NotFound, source errors, and permission errors.

### J. Source fails while public landing page has 4-minute-old copy

Landing page allows 30s soft TTL and approved 5m hard stale-if-error. Redis and DB fail; Caffeine holds a 4-minute snapshot.

**Decision:** Serve a degraded response labeled “data may be outdated”, emit metrics/alerts, and keep refresh limits if public content is non-sensitive. Past the hard limit, stop serving stale just to keep returning HTTP 200. If urgent safety notices or new policies belong on the page, exclude those from stale fallback.

### K. Shipment tracking lags while agent processes refund

UI shipment timeline lags 3 minutes. The agent sees “in transit” while authority already recorded delivery and different refund rules apply.

**Decision:** Timelines work as informational views with `lastUpdatedAt`, yet refund commands must check authoritative state machines, policies, and idempotency before committing. Never base refunds solely on cached snapshots.

### L. Caffeine L1 stale while Redis L2 and DB are fresh

Pod A holds rev76; writer invalidated Redis and Pod B’s Caffeine after rev77 commit, yet A dropped the Pub/Sub message. Requests hitting A still hit rev76.

**Decision:** Multi-tier caches converge at different speeds. Pair durable events/reconciliation, hard ages, and reader minimum revisions, measuring per pod; never treat “Redis key deleted” as proof the whole fleet updated.

### M. Clock skew makes snapshot age negative

One node stamps `cachedAt` with a clock 20s ahead of the reader pod. `now - cachedAt` turns negative, tricking gates into thinking the entry stays fresh into the future.

**Decision:** Treat negative ages as invalid metadata or measure with monotonic clocks within one process; alert on clock skew. Across nodes, source revisions/generations are far safer than bare wall clocks. Never trust client-supplied timestamps.

### N. CDC lags while cache hit stays 99.8%

During ETL imports, CDC lags 90 seconds; services return stale lists from Redis while keeping p99 low.

**Decision:** Track stale violations/commit-to-visible per dataset scope. If policy caps lag at 30s, switch read paths to fresh sources/bypass cache or degrade rather than celebrating hit rates. Fast systems returning wrong data violate contracts.

### O. Read-your-writes for writer only; others stay eventual

An editor saves rev100 and immediately reads rev100 via a min-revision token. Other users on other pods still see rev99 briefly under eventual consistency budgets.

**Decision:** **Valid** when contracts explicitly distinguish writer read-your-writes from global commit-to-visible. Measure and test both; never label the whole system “strongly consistent” just because writers see their own writes.

### P. Freshness policy tightens while old-TTL entries linger

Previously dashboards allowed 15-minute snapshots; compliance now requires 3 minutes. Existing Redis keys written with 15-minute TTLs remain live.

**Decision:** Enforce the **new gate at readers** or purge/bump epochs/migrate before declaring the new policy active. Updating write-time TTL config alone leaves old entries exposed. Check `policyVersion` and sweep entries violating the new hard age.

## 20. Checklist for Selecting Data Permitted to Be Stale per Flow

### 20.1. Identify actual business decisions

- [ ] Mapped the flow from **view** → **select** → **confirm** → **commit**, marking hint-only caches vs. authoritative source points.
- [ ] Classified every field/projection into reference, bounded-stale, read-your-writes, session-monotonic, or authoritative decision.
- [ ] Asked business owners the **consequences** of staleness (UX, money, permissions, safety, legal, ops).
- [ ] Kept final prices, stock reservations, balances, approval rights, and idempotency state out of best-effort caches despite high read frequency.
- [ ] Got owner sign-off on policies and numeric budgets; illustrative timings never copied blindly.

### 20.2. Testable freshness contracts

- [ ] Each flow specifies source of truth, data scope, dependencies, tenant/visibility, and owner.
- [ ] “Max staleness” defined unambiguously as **entry age**, **source snapshot age**, or **commit-to-visible**, never mixing clocks.
- [ ] Defined `minRevision`, source generations, and multi-entity/table coherence requirements where needed.
- [ ] Defined writer read-your-writes/monotonic reads separately from global eventual visibility.
- [ ] Defined explicit policies for **cache unavailable**, **source unavailable**, **lagging replicas**, and **lagging invalidation**.
- [ ] Stale-if-error specifies hard deadlines, degraded labels, and behavior once no usable snapshot remains.
- [ ] Negative caching stores only authoritative NotFound within proper scope/TTL and invalidates on CREATE/DELETE.
- [ ] Authorization runs at boundaries covering **both hits and misses**, never solely inside `@Cacheable` bodies.

### 20.3. Architecture, keys, TTL, and invalidation

- [ ] Keys capture identity, tenant, locale, projection, auth scope, filters/sorts, and version/epoch whenever output depends on them.
- [ ] Cached values hold trustworthy metadata (source revision/generation, optional `asOf`), not just fresh `cachedAt`.
- [ ] TTL/eviction matches cost and stale budgets, accounting for lagging-replica loads extending staleness.
- [ ] Dependency graph maps source mutations to entity, query, list, count, and aggregate caches.
- [ ] Event invalidation/outboxes/CDC capture real commits, including external ETL/SQL writes if present.
- [ ] Consumers handle duplicates/out-of-order events, retries, and never decrement epochs on late events.
- [ ] Addressed stale repopulation from pre-commit reads putting post-invalidation via versioned keys/fencing or contract-bounded staleness.
- [ ] Separate convergence plans cover per-JVM Caffeine L1, Redis L2, Hibernate, and HTTP/CDN; clearing one tier never implies all are fresh.
- [ ] Old epochs have TTL/capacity cleanup; wide invalidations avoid uncontrolled source stampedes.

### 20.4. Source writes and failure handling

- [ ] Checkout uses quote authority and inventory reservations/conditional writes, never committing from cached displays.
- [ ] Security/permission checks never fail-open to allow when sources are unreachable.
- [ ] Mutation retries carry request/transaction idempotency so ambiguous timeouts never duplicate side effects.
- [ ] Source bulkheads, deadlines, retry budgets, and load shedding protect origins on mass Redis/HTTP cache failures.
- [ ] Redis GET timeouts, DB 500s/timeouts, and 403s never convert into authoritative NotFound.
- [ ] Post-commit eviction failures are monitored/repaired; never pretend a committed DB transaction rolled back.
- [ ] Policy/TTL tightening handles pre-existing entries and lingering cached versions.

### 20.5. Testing, metrics, and operations

- [ ] Fixed-`Clock` unit tests verify policy gates across entry age, revisions, and clock skew.
- [ ] Concurrency tests pit two writers against 1 unit of stock with zero overselling.
- [ ] Read-your-writes tests across two pods and `minRevision` never serve older revisions.
- [ ] Revoked permission/authority-failure tests confirm actions never run from stale allow.
- [ ] Barrier tests confirm late post-invalidation fills safely without relying on sleeps.
- [ ] Tests cover CDC/invalidation lag, external SQL, replica lag, offline Caffeine L1, and browser/CDN TTLs.
- [ ] Tests cover cache GET error fallbacks, source overload protection, and stale-if-error hard deadlines.
- [ ] Dashboards track p95/p99, L1/L2 hits/misses, source QPS, event lag, snapshot age, stale violations, and business invariant violations.
- [ ] Metric labels stay low-cardinality—zero raw keys, PII, tokens, or private data.
- [ ] Runbooks exist for rollbacks, cache bypass, outbox/CDC replays, and epoch reconciliation when freshness budgets break.

### 20.6. Four final sign-off questions

1. **If this cached copy is 30 seconds old, what breaks?** Merely a UI label, or a business command violating invariants?
2. **Who guarantees fresher truth?** DB primary, quote/reservation authority, policy engine, or a reliably versioned read model?
3. **If updates fail to reach caches, when does the system notice and stop serving stale data?** Have TTL, CDC lag, L1/HTTP caches, and read-your-writes all been accounted for?
4. **When sources cannot be verified, what happens?** Labeled stale, budgeted fallback, retry, fail closed, or reject the transaction?

**Remember:** In DATA_CACHING, **acceptable staleness is a business decision**, not a framework-default TTL. A copy good enough for **viewing** is rarely good enough for **approving, reserving stock, or charging money**. Model freshness contracts per step, guard writes at authoritative sources, use revisions/epochs and invalidation to curb staleness, control failure fallbacks, and measure **correctness, freshness, latency, source load, and capacity** end to end.
