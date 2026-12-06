# Serving Stale Data on Failure Within Clear Business Limits

## Learning Objectives

After this lesson, you can:

- Distinguish **fresh data**, **past soft-refresh threshold**, **permitted to serve stale on error**, and **past hard expiration limit**.
- Explain why `serve stale on error` is a **conditional business decision**, not a `catch (Exception) { return cache; }` statement.
- Separate transient errors (timeouts, overload, lost connections) from authoritative business outcomes (NOT_FOUND, revoked, expired, out of stock).
- Design freshness policies covering `softRefreshAt`, `hardExpiresAt`, `businessValidUntil`, `requiredVersion`, tenant, and authorization scope.
- Compare **stale-if-error**, **stale-while-revalidate**, Caffeine `refreshAfterWrite`, Redis TTL, and HTTP `Cache-Control: stale-if-error`.
- Protect the source when caches/suppliers fail using single-flight, timeouts, bounded retries, bulkheads, circuit breakers, backpressure, and stale limits.
- Implement a read coordinator in Java/Spring with Caffeine/Redis separating fail-open/fail-closed per read path; test races, failovers, replica lag, and version guards.
- Measure stale serve rates, copy age, rejections from hard deadlines/permissions, cache outages, source p99, and impacts on business accuracy.

## 1. Stale Fallbacks Aid Fault Tolerance, Yet Cannot Exempt Correctness

In the **DATA_CACHING** module, caches are designed to reduce latency and source load while controlling **correctness, freshness, and capacity**. In-JVM Caffeine, shared Redis, and Spring Cache improve availability when data sources are slow or temporarily disconnected. Yet if stale data is returned unconditionally, a system can turn a "temporary error" into "making wrong decisions."

Example Catalog API:

```text
10:00:00  Database returns product description version 17.
10:00:01  Caffeine/Redis caches snapshot version 17.
10:02:00  Database times out; request asks for description.
10:02:01  API may return v17 if policy allows stale up to 5 minutes.
```

Yet for a checkout operation:

```text
10:00:00  Cache displays inventory = 1.
10:00:30  Someone else reserves the last item.
10:02:00  Inventory source times out.
10:02:01  Must NOT confirm a new order just because cache still shows 1.
```

**Core principle:** stale copies may be used for **displaying non-committal information**, while any operation requiring invariants (reserving stock, locking prices, debiting, granting access) must obey **authoritative source decisions** or proven consistency contracts.

### Two Ways to Respond to Errors

| Handling Path | On Source Error | When Appropriate? |
| --- | --- | --- |
| **Fail gracefully / serve stale** | Return old snapshot, record degraded and age | Descriptive content, recommendations, reference stats with clear stale budgets |
| **Fail closed / no stale** | Reject, wait/query status, or return controlled error | Stock reservations, payments, revoked permissions, quotas, accuracy-critical records |

Failing closed **need not always be HTTP 500**: it can be 409, 423, 429, 503, or a "processing" state per contract. What is forbidden is **reporting a transaction accepted without evidence from the source**.

## 2. Before Enabling Stale, Define What an "Error" Is

A response that is not fresh data is **not necessarily** a technical error.

| Source Call Outcome | Is It a Transient Error? | Can Stale Be Served? |
| --- | --- | --- |
| Connection timeout, reset, network partition | Possibly | Only if policy, deadline, version, and permissions still hold |
| Source returns 503 due to overload | Possibly | Yes, for stale-eligible data with finite budget |
| Circuit breaker open | Load-shedding state after prior failures | Yes with valid old copy; do not keep hammering source |
| Redis unavailable while database healthy | Cache-layer error | Try source path with bulkhead; do not blindly apply fallbacks |
| Database returns authoritative `NOT_FOUND` | No, that is a business result | **Never** resurrect a deleted resource with a stale copy |
| Source returns 403 due to revoked permissions | No, security decision | **Never** serve cached response lacking permission |
| Expired quote or out of stock | No, domain condition | Never turn a denial into an acceptance using cache |
| Parser/serializer/schema error | Usually a data/code bug | Never mask with unconditional stale; investigate and alert |
| Bad cache checksum or deserialization failure | Untrusted cache data | Reject entry and handle per source policy |
| Client sent invalid parameters (400) | No | Never substitute an old request's cache entry |
| Redis replica lagged or failover lost version marker | Cache state untrustworthy | Never use stale on paths needing monotonic/version guarantees |

### Business Outcomes Differ from Technical Exceptions

A `loadProduct(id)` method should explicitly represent `Found`, `NotFound`, `Forbidden`, and `TemporaryFailure`. If every case throws `RuntimeException` and controllers fall back to cache, a product deletion can get masked by old data.

**Do not catch all exceptions to serve stale.** Whitelist only error classes analyzed as **recoverable**, and distinguish timeouts after commits on command paths—an outcome that may be **unknown**, not proof the command never executed.

## 3. Three Age Milestones and One Business Limit

A cache entry should carry enough metadata to answer "can this still be served?":

```text
ProductSnapshot:
    sourceVersion       = 17
    sourceLoadedAt      = 10:00:00
    softRefreshAt       = 10:01:00
    hardExpiresAt       = 10:05:00
    businessValidUntil  = 10:20:00
    tenantId            = t9
    schemaVersion       = 3
```

Each field has a distinct meaning:

| Milestone | Role | What Happens After It? |
| --- | --- | --- |
| `sourceLoadedAt` | When snapshot was fetched/verified from source per convention | Computes age; does not prove latest `sourceVersion` |
| `softRefreshAt` | Milestone when refresh should occur | May serve old within allowed window while refreshing |
| `hardExpiresAt` | Final deadline of copy per freshness policy | **Must not serve** entry at or past this milestone |
| `businessValidUntil` | Independent business deadline: quote, license, announcement | **Must not exceed**, even if cache TTL remains |
| `minimumVersion` (from caller/session) | Lowest version request accepts | Entries below this must be rejected despite remaining TTL |

**Effective usability limit** is typically:

\[
T_{\text{allowed}}=\min(T_{\text{hard}},T_{\text{business}}).
\]

`now` must be **strictly less than** this limit, not less than or equal. Where business validity depends on specific dates/times, define timezones, clocks, skew tolerances, and inclusive/exclusive boundaries explicitly. For money/license data, you may need authoritative source-issued timestamps rather than trusting one JVM's clock.

### Example Reads at Various Timestamps

```text
softRefreshAt  = 10:01:00
hardExpiresAt  = 10:05:00
validUntil     = 10:04:00

10:00:30  FRESH: may return snapshot normally.
10:01:30  SOFT_STALE: may refresh; may return stale if policy allows.
10:03:00  SOURCE_FAILURE: stale-if-error may return stale if all conditions hold.
10:04:00  BUSINESS_EXPIRED: reject despite cache hardExpiresAt at 10:05.
10:05:00  HARD_EXPIRED: reject in all cases.
```

Never "reload from Redis into Caffeine" and reset `sourceLoadedAt` as if freshly read from the authoritative source. Doing so stretches real age across tiers without fresh verification.

## 4. State Machine of a Cache Entry

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> FRESH: Source load succeeded
    FRESH --> SOFT_STALE: Reached softRefreshAt
    SOFT_STALE --> FRESH: Refresh succeeded with valid version
    SOFT_STALE --> DEGRADED_STALE: Transient source failure + policy allows
    DEGRADED_STALE --> FRESH: Refresh/validation succeeded
    SOFT_STALE --> HARD_INVALID: Reached hard/business deadline
    DEGRADED_STALE --> HARD_INVALID: Reached hard/business deadline
    FRESH --> REVOKED: Invalidation/permission/domain event
    SOFT_STALE --> REVOKED: Authoritative invalidation
    DEGRADED_STALE --> REVOKED: Authoritative invalidation
    REVOKED --> ABSENT: Evict / tombstone
    HARD_INVALID --> ABSENT: Reject / evict
```

This represents **usage logic**, not necessarily physical states stored by Caffeine or Redis. An entry may still physically sit in storage past the hard deadline for reconciliation or debugging, yet **read coordinators must refuse to serve it** once `HARD_INVALID`.

There is no valid transition `REVOKED → DEGRADED_STALE`: a source-confirmed revocation must never be "undone" just because the next refresh failed.

### Known Failures vs Unknowns

If a delete or revoke event has not reached consumers yet, a cached entry can look valid by metadata even though it was revoked in truth. Thus for data requiring **immediate revocation**, cache copies **cannot be the final authority**; query authoritative authorization/domain owners or enforce contract-compliant version/fence mechanisms.

## 5. Matrix of Data Eligible for Staleness

Policies must be approved by business owners, not inferred from whether a cache has a TTL.

| Data Type | Serve Stale on Source Failure? | Mandatory Bound |
| --- | --- | --- |
| Public product description | Usually yes | Hard deadline; never return unpublished products if immediate takedown required |
| Old news, guides, FAQs | Yes | Expiration dates or retracted content |
| Aggregated analytics dashboards | Yes, must attach update timestamp | Staleness window and "data updated at..." notice |
| Product recommendations | Yes | Never promote banned/deleted items; cap recommendation age |
| View counts/ratings | Usually allowed | Never use as basis for billing/permissions |
| Reference list prices | Yes with reference label | Final checkout/quote prices from Pricing owner |
| Reference inventory | Display within bounds | Orders must reserve at Inventory owner |
| UI order status | Contract-dependent, usually short stale only | Never treat stale status as confirmed payment |
| Balances or payment status | Very limited for display, explicit age | Debits/credits/settlement from Ledger/Payment owner |
| Roles, entitlements, session revocation | Never use stale for sensitive actions | Authoritative check at decision point |
| Voucher quotas, hard-enforced rate limits | Never use stale to grant extra allocations | Conditional decrement/owner guard |
| Data subject to legal erasure policies | No | Never resurrect deleted/disallowed copies |

Two routes reading the same record can have different policies:

```text
GET /catalog/products/42
    -> May use stale description for 3 minutes.

POST /checkout/confirm
    -> Never rely on cached price/stock hints to decide.
    -> Pricing + Inventory/Order owners verify conditionally.
```

"Stale allowed for GET" **does not mean** every GET request is safe: a GET returning current entitlements or personal secrets still demands strict permissions and freshness.

## 6. Stale-If-Error Differs from Stale-While-Revalidate

Two strategies frequently conflated:

| Criterion | **Stale-If-Error (SIE)** | **Stale-While-Revalidate (SWR)** |
| --- | --- | --- |
| Primary trigger | Source/refresh call failed with fallback-eligible error | Entry crossed soft refresh threshold; serve stale during background refresh |
| Requires source failure first? | **Yes**, per SIE policy | **No**, may proactively return stale while refresh runs |
| Does request wait on source? | Usually attempts source with timeout/budget | Usually returns immediately or waits bounded |
| Benefit | Preserves availability during upstream errors | Cuts latency and load spikes during refresh |
| Risk | Masks outages and prolongs stale if uncapped | Returns old data even when source is healthy if unbounded |
| Mandatory conditions | Hard/business deadlines, whitelisted errors, version, and permissions | Same conditions + refresh orchestration/budgets |

### SIE Timeline

```text
T0   Snapshot v17 cached, soft=60s, hard=300s.
T70  Reader sees soft-stale, attempts sync refresh with 100ms deadline.
T70+100ms Source timeout classified as transient.
T70+101ms Policy permits stale-if-error, v17 still within hard deadline.
T70+102ms Returns v17 with appropriate degraded/age signal.
T301 Entry past hard deadline; all fallbacks must reject.
```

### SWR Timeline

```text
T0   Snapshot v17, soft=60s, hard=300s.
T70  Reader gets v17 immediately, triggers async refresh (single-flight).
T71  Refresh succeeds v18, writes after version guard PASSes.
T72  Next reader receives v18.
T301 If no refresh succeeded, stops returning v17.
```

Systems can combine both: SWR to cut latency normally, SIE when the source fails. Yet once **refreshes fail past the hard deadline**, the cache must fail/defer per contract—never turning `refreshAfterWrite` into a license for infinite staleness.

## 7. Serve Stale Only Without Negating Source Signals

A safe rule classifies source responses into:

```text
SourceOutcome:
    FOUND(value, sourceVersion, businessValidity)
    NOT_FOUND(resourceAbsent)
    FORBIDDEN/REVOKED
    INVALID_BUSINESS_STATE
    TRANSIENT_FAILURE(timeout, unavailable, overload)
    PERMANENT_FAILURE(schemaInvalid, unsupported, corrupt)
```

Once receiving authoritative `NOT_FOUND` for a deleted resource, never fall back to an old copy containing it. On receiving `FORBIDDEN` or revocation, **never use a cached grant** to overturn the decision.

Do not lump all 404s together: a gateway routing `404` differs from a confirmed domain `NotFound`. Standardize contracts and error classifiers across the system.

### Source Errors May Not Mean "Old Data Is Still Valid"

When the Inventory server times out after a write transaction, **the command's commit state may be unknown**. If the client retries with a new idempotency key, it can deduct stock twice. Stale responses on the read path **do not tell whether a write command succeeded or failed**.

SIE is a conditional read strategy; **never use SIE to confirm commands**.

## 8. Separating Source Errors from Cache Errors

Two error branches differ fundamentally:

```mermaid
flowchart TD
    R[Read request] --> C{Cache available and entry valid?}
    C -->|Fresh hit| F[Return fresh]
    C -->|Stale candidate| P[Check policy + hard/business/permission/version]
    C -->|Miss or cache error| S[Try source with bulkhead/deadline]
    P -->|Invalid| S
    P -->|Valid; needs verification| S
    S -->|Fresh found| U[Validate version + cache put + return fresh]
    S -->|Authoritative not found/revoke| N[Invalidate + handle domain]
    S -->|Transient error| D{Eligible stale candidate exists?}
    D -->|Yes| T[Return stale + mark degraded]
    D -->|No| E[Return bounded error/busy]
```

If **Redis fails**, you may still have a **Caffeine L1 stale candidate** to serve per policy. If both Redis and L1 lack copies, call the source through a bounded fallback. If the source also fails, **never fabricate staleness**.

If Redis itself times out on GET, the entry's real state is unknown; never treat that timeout as evidence of new or old versions. On deserialize or checksum errors, discard the untrusted entry and increment `cache_corrupt_total`.

## 9. Designing Metadata for a Cached Snapshot

A self-contained value should separate data from policy metadata:

```java
public record ProductKey(
    String tenantId,
    String locale,
    long productId
) {}

public record ProductView(
    long id,
    String title,
    String description
) {}

public record ProductSnapshot(
    String tenantId,
    String locale,
    ProductView value,
    long sourceVersion,
    Instant sourceLoadedAt,
    Instant softRefreshAt,
    Instant hardExpiresAt,
    Instant businessValidUntil
) {}

public record ReadPolicy(
    boolean allowSoftStale,
    boolean allowStaleIfError,
    long minimumSourceVersion
) {}
```

Keeping cached values **immutable** prevents one request from mutating an object reference held by Caffeine. When promoting L2 Redis → L1 Caffeine, carry all deadlines and versions with the value rather than resetting `sourceLoadedAt`/`hardExpiresAt` to "Redis GET time."

### Conditions to Read a Snapshot

```java
static boolean usable(
        ProductSnapshot s,
        ProductKey key,
        ReadPolicy policy,
        Instant now) {
    return s != null
        && s.tenantId().equals(key.tenantId())
        && s.locale().equals(key.locale())
        && s.value().id() == key.productId()
        && s.sourceVersion() >= policy.minimumSourceVersion()
        && now.isBefore(s.hardExpiresAt())
        && now.isBefore(s.businessValidUntil());
}
```

`usable` is the **minimum check for a public catalog snapshot**, not an all-purpose authorization check. If values depend on user/role/permissions, add full scope and a permission check **fresh enough per contract** before returning entries. Never place authorization solely inside a `@Cacheable` method body because cache hits skip the body.

Comparison timestamps come from an injectable `Clock` for Spring/testing. When accuracy requires high-trust time, never assume host clocks are always accurate; use source-issued validity and drift strategies.

## 10. Caffeine Expiration and Refresh Are Not Business Validity

Caffeine provides policies like:

- `expireAfterWrite`: entries reaching age are considered expired in the cache and no longer returned via normal lookups.
- `expireAfterAccess`: age by last access; if misused for business freshness, hits keep extending lifetime and retain stale data against policy.
- `refreshAfterWrite` on loading caches: when accessed past age, triggers async refresh while continuing to serve the old copy during loading per implementation semantics.
- `maximumSize` / `maximumWeight`: capacity management, not correctness.

### A Serious Misconception

```java
LoadingCache<ProductKey, ProductSnapshot> near =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofMinutes(1))
        .expireAfterWrite(Duration.ofMinutes(5))
        .build(loader);
```

This snippet illustrates Caffeine's physical policy only: **insufficient** to enforce hard business deadlines from the source. If a refresh loader fails, Caffeine may keep the old copy per refresh semantics, yet the application must still check `ProductSnapshot.businessValidUntil` and `hardExpiresAt` **before serving**.

If `expireAfterWrite=60s` while policy wants stale candidates up to hard=300s, Caffeine can evict entries before fallbacks need them. Conversely, a 10-minute physical retention **never authorizes serving entries past hard=5 minutes**.

### Retention Differs from Eligibility

A cache may keep entries physically longer to support stale fallbacks within permitted windows, while the app runs an independent **logical eligibility check**:

```text
cache physical retention = 7 minutes
softRefreshAt = 1 minute
hardExpiresAt = 5 minutes

1–5 minutes: May serve stale if policy and errors allow.
5–7 minutes: Value may remain in RAM yet MUST NOT serve.
After 7 minutes: Cache may physically evict for capacity/TTL.
```

Never rely on long retention for personal data subject to erasure: data forbidden after revoke/erasure needs proper deletion/auditing, not keeping it "just in case of errors."

## 11. Redis TTL Does Not Understand Soft and Hard Deadlines

Redis `EX/PX` controls how long entries live in Redis:

```redis
SET catalog:{tenant9:product42}:vi "<serialized-snapshot>" PX 420000
```

Redis keeps bytes up to 7 minutes in this example, yet **the application must still enforce** snapshot hard=5 minutes and business validity. Redis does not natively interpret `softRefreshAt` or `sourceVersion` inside JSON/DTOs unless you explicitly script checks/CAS.

### Avoid Resetting TTL on Every Read

Calling `EXPIRE key 420` after every hit or copying a Redis value into Caffeine with a fresh TTL accidentally prolongs old copies. Physical TTL should reflect **retention budget**, while business freshness lives in the envelope and never slides on GET.

### Redis Failover and Replication Lag

Redis usually uses asynchronous replication; a primary ACKing `SET`/invalidation/version floors can fail over before replicas receive everything. When a replica is promoted, some cache state can regress or vanish. If stale serving relies on version floors to reject old copies:

- Define the failure model; never treat Redis as an authoritative ledger.
- Reconcile with trusted `sourceVersion`/generations.
- Fail closed or bypass cache on requests needing strong freshness when metadata is untrustworthy.
- Bound staleness even while Redis is unavailable.

A Redis Lua script is atomic **on the matching node/slot**, yet does not form an atomic transaction with the source database or Caffeine across other JVMs.

## 12. Spring `@Cacheable` Does Not Natively Support Domain-Policy Stale-On-Error

```java
@Cacheable(
    cacheNames = "productDetail",
    key = "#tenantId + ':' + #id"
)
public ProductView read(String tenantId, long id) {
    return repository.load(tenantId, id);
}
```

This simple annotation cuts DB queries. By default, however, it does not express:

- Value-specific `softRefreshAt`, `hardExpiresAt`, and `businessValidUntil`.
- Which upstream errors permit fallback.
- Permission/tenant scope and minimum `sourceVersion` on every hit.
- Whether stale responses need degraded/age signals.
- Single-flight refreshes with source bulkheads and retry budgets.
- Choosing among Caffeine L1, Redis L2, and source under failures.

Therefore, when **conditional business stale-serving** is required, build a **read coordinator or cache decorator** checking eligibility independently of default lookups. `@Cacheable` can still sit at a lower tier if contracts and advice order are controlled, never as the engine deciding all stale eligibility.

### Self-Invocation and Transaction Advice

In standard Spring AOP proxy mode, internal `this.cachedMethod()` calls bypass `@Cacheable`; same for `@Transactional`. Cache advice can return hits before method/transaction advice executes depending on order. Never place mandatory authorization or business side effects **solely inside a method body skipped on hits**.

## 13. Read Coordinator: Choosing Fresh, SWR, SIE, or Reject

To express policies cleanly, separate layers:

```text
HTTP Controller
     |
     v
Authorize + resolve tenant + ReadPolicy
     |
     v
CatalogReadCoordinator
     |           \
     v            \----> Single-flight background refresh
 Caffeine L1                 |
     |                       v
     v                    Source/bulkhead
 Redis L2
     |
     v
 Source Catalog owner
```

The controller determines which requests may use public stale snapshots. The read coordinator must never turn a cached `CustomerPrivateView` into public data just because an exception occurred.

### Illustrative Java/Spring Conditional Sample

```java
public record CatalogReadResult(
    ProductView value,
    long sourceVersion,
    boolean servedStale,
    Instant sourceLoadedAt
) {}

@Service
public class CatalogReadCoordinator {
    private final Cache<ProductKey, ProductSnapshot> near;
    private final CatalogSource source;
    private final CatalogRefreshScheduler refresh;
    private final Clock clock;

    public CatalogReadCoordinator(
            Cache<ProductKey, ProductSnapshot> near,
            CatalogSource source,
            CatalogRefreshScheduler refresh,
            Clock clock) {
        this.near = near;
        this.source = source;
        this.refresh = refresh;
        this.clock = clock;
    }

    public CatalogReadResult read(
            ProductKey key, ReadPolicy policy) {
        Instant now = clock.instant();
        ProductSnapshot cached = near.getIfPresent(key);
        boolean eligible = usable(cached, key, policy, now);

        if (eligible && now.isBefore(cached.softRefreshAt())) {
            return response(cached, false);
        }

        // SWR strictly for read paths with explicit stale policy.
        if (eligible && policy.allowSoftStale()) {
            refresh.requestOnce(key); // bounded, coalesced, non-blocking
            return response(cached, true);
        }

        try {
            // load has timeout/bulkhead; Found/NotFound/Forbidden distinct.
            ProductSnapshot newer = source.loadSnapshot(key);
            if (!usable(newer, key, policy, clock.instant())) {
                throw new UnusableSourceSnapshotException();
            }
            near.put(key, newer); // real code needs version guard on races.
            return response(newer, false);
        } catch (TransientCatalogUnavailableException failure) {
            // Use FRESH clock: deadline may expire while timing out.
            if (policy.allowStaleIfError()
                    && usable(cached, key, policy, clock.instant())) {
                return response(cached, true);
            }
            throw new CatalogTemporarilyUnavailableException(failure);
        }
    }

    private static CatalogReadResult response(
            ProductSnapshot value, boolean stale) {
        return new CatalogReadResult(
            value.value(), value.sourceVersion(),
            stale, value.sourceLoadedAt());
    }
}
```

**Scope and assumed abstractions:** `CatalogSource`, `CatalogRefreshScheduler`, exceptions, imports, and `Cache` are application-implemented. `source.loadSnapshot` must distinguish **NotFound/Forbidden** from **TransientUnavailable** instead of throwing one generic transient error. This illustrates flow design, **not a complete implementation** of concurrent CAS, Redis L2, authentication, or async executors.

Key points:

1. Cached candidates must pass `usable` before returning.
2. Soft stale returns immediately only when `allowSoftStale` is genuinely approved.
3. SIE runs only on **whitelisted** errors.
4. After timeouts, re-read `clock.instant()`; the entry may have crossed hard/business deadlines while waiting.
5. If the source returns an authoritative negative outcome, handle separately without entering `catch Transient...`.
6. Production `near.put` needs a **version/generation guard** to avoid old-loader regressions; detailed later.
7. Example is **public catalog**; entitlement/checkout decisions must not rely on this coordinator to accept commands.

### Never Default to "Refresh Failed = Put Old Copy Back with Fresh TTL"

In the fail branch, **never call `near.put(key, cached)` just to extend TTL**. Extending per failure lets stale copies outlive many hard deadlines. If candidates must stay physically across errors, design retention upfront; **permission to serve still ends at hard/business deadlines**.

## 14. Predicates Must Be Stricter with Scope and Policy

`usable` earlier checked tenant, ID, version, and two deadlines. Multi-tenant/personalized systems need further checks:

```text
eligible(snapshot, request, now):
    snapshot != null
    trustedTenant(request) == snapshot.tenantId
    resourceId/locale/currency/schema match request
    now < min(hardExpiresAt, businessValidUntil)
    sourceVersion >= request.minimumVersion
    no known revocation/tombstone superseding snapshot
    caller authorized under required freshness policy
    snapshot is integrity-checked/decodable
    endpoint permits stale for this field/use case
```

Never put cached `role=ADMIN` inside the same predicate letting it self-certify validity. When revocations must take immediate effect, permission verification needs an **authoritative security source** or trusted revocation/version mechanism matching the contract.

### A Copy Usable for One Caller May Be Forbidden for Another

```text
Catalog admin:
    POST unpublish product
    -> must check current permissions; never use stale cached grant.

Visitor viewing page:
    GET public product description
    -> may receive stale per policy while no revocation signal exists.

Customer paying:
    POST checkout
    -> stock and price quote confirmed at owning sources.
```

One `ProductSnapshot` cannot decide all three. **Use-case policy lives outside the cache value** and is re-evaluated on every request.

## 15. Decision Table by Age and Failure Cause

Suppose a public snapshot with 1-minute soft, 5-minute hard, 10-minute business validity, no revocation, and `minimumVersion` met:

| Entry Age | Source Healthy? | Policy | Action |
| --- | --- | --- | --- |
| 30 seconds | Not called | Fresh cache allowed | Return fresh |
| 90 seconds | Healthy | SWR allowed | Return stale + bounded refresh |
| 90 seconds | Healthy | SWR disallowed | Load source; return fresh if valid |
| 90 seconds | Timeout | SIE allowed | Return stale + degraded marker |
| 90 seconds | Timeout | SIE disallowed | Return error/defer |
| 90 seconds | Authoritative `NOT_FOUND` | Any | Invalidate, never resurrect entry |
| 90 seconds | Authoritative `FORBIDDEN` | Any | Reject, never resurrect entry |
| 6 minutes | Timeout | SIE allowed | **Reject** past hard deadline |
| 90 seconds | Timeout | `minimumVersion` > entry | **Reject** even before hard expiry |
| 90 seconds | Timeout | Business `validUntil` passed | **Reject** |
| 90 seconds | Untrusted cache bytes | SIE allowed | **Reject** entry, may try source |

Crucially, "source failed" is only **one condition**, never sufficient alone. Write a strict predicate and test the decision table with fake clocks and typed errors.

## 16. Do Not Cache Error Outcomes Infinitely

**Negative caching** (caching NOT_FOUND, EMPTY, permission denial) differs semantically from serving stale. A source-confirmed 404 may be cached **for a short time with proper scope** if newly created records need not appear instantly. Once a negative NOT_FOUND expires and the source fails, never infer:

- "Resource still absent" as a new authoritative result.
- Or "Resource once existed in positive cache so return it."

Resources may have been deleted, hidden, recreated, or had permissions shifted. **Both positive and negative states need version/validity policies**; for sensitive data, never use stale positives/negatives to override security decisions.

### Avoid Secretly Turning 5xx into 200

When intentionally serving stale, response status may still be `200 OK` because the body is valid for the use case, yet telemetry must record **degraded/stale serve**. Never scrub outage traces from SLOs:

- `source_timeout_total` still increments.
- `stale_if_error_served_total` increments.
- `stale_age_seconds` is measured.
- `source_recovery_lag` tracks post-error lag.

Operations must never assume the source is healthy just because HTTP 2xx stays 99.99%.

## 17. Multi-Level Caching When Redis Fails

Multi-instance system:

```text
App A: Caffeine L1 A (candidate v17)
App B: Caffeine L1 B (candidate v17)
App C: Caffeine L1 C (candidate v17)
            \      |      /
               Redis L2
                  |
         Catalog source/database
```

### Three Distinct Situations

**Redis L2 fails, L1 keeps candidate:** A can serve v17 if stale policy allows, entry has not passed deadlines, and no higher `requiredVersion` exists. Yet B/C may hold differently aged snapshots; check **independently on each JVM**.

**Redis L2 fails, L1 misses:** A can call source within timeout/bulkhead. If source is healthy, build fresh snapshot and populate L1; Redis put can skip or retry asynchronously. Never use catch-alls turning source `NOT_FOUND` into cache hits.

**Redis L2 healthy while source fails:** Redis may hold v17; if soft-stale yet before hard, coordinator can serve stale from L2 after checking metadata. If source returned authoritative revoke/not-found, invalidate per policy.

### What Happens When L1 Loses Invalidation Connectivity?

Redis DEL on instance A **does not automatically evict** B's Caffeine L1. If B was offline or missed pub/sub, B can keep v17 until TTL. For public descriptions with staleness budgets, this risk may be acceptable; for permissions/stock, never make this L1 the final decision maker.

To strengthen guarantees:

- More durable invalidation fan-out or reconciliation on reconnect.
- Check version/generation floors when required.
- Keep L1 TTL shorter than or capped by snapshot hard deadlines.
- Support **bypassing L1** when requests need fresh versions.
- Track version skew across L1/L2/source.

Never create an illusion of "global consistency" merely because all apps share one Redis cluster.

## 18. Protecting the Source When Thousands of Requests Hit Stale Together

A hot key passing soft TTL can be read by 5,000 concurrent requests. If every request tries calling the source "to check before SIE," an already overloaded source gets **hit 5,000 extra times**.

```text
T0  product:42 crosses softRefreshAt
T1  5,000 readers see stale candidate
T2  If 5,000 concurrent refreshes: source timeouts worsen
T3  With single-flight: 1 refresh leader/key per JVM
T4  Other requests return valid stale or wait boundedly
```

### Protective Layers That Must Coordinate

1. **L1 single-flight:** merges refreshes per key inside one JVM; does not merge cluster-wide.
2. **Bounded refresh executor:** caps running tasks and queues; never spawns unbounded threads per miss.
3. **Source bulkhead/semaphore:** caps connections/queries to source; cache outages must not take down the source.
4. **Timeouts and deadlines:** bounds waiting; expired deadlines are never extended by retries.
5. **Retry budget + exponential backoff + jitter:** transient errors get bounded retries, never infinite.
6. **Circuit breaker:** stops repeating calls to known-failing sources; an open breaker does not make cached data automatically valid.
7. **TTL jitter:** avoids thousands of hot keys expiring the same second.
8. **Admission + maxSize/maxWeight:** stops cache pollution from evicting hot candidates right when needed.
9. **Queues/backpressure/fail fast:** when no valid stale exists and source is throttled, return controlled errors.

### Circuit Breakers Are Not a "Permission to Serve Stale" Switch

An open breaker indicates recent source calls failed past thresholds. If an entry passed its hard deadline or permissions were revoked, **do not serve it** just because the breaker is open. Eligibility predicates still decide whether a cached candidate may be used.

### Distributed Locks Also Have Limits

Redis leases can stop multiple JVMs from refreshing the same hot key together, yet:

- Leases expire during leader GC pauses/network partitions, allowing multiple active loaders.
- Redis failovers can affect lock state depending on replication.
- Waiting on a lock is not enough if the holder dies; need bounded waits and fallbacks.
- Locks do not stop old loaders from writing old versions after a new invalidation.

When correctness requires it, use **version/generation guards at the cache sink**; distributed locks are load reducers, not invariant replacements.

## 19. Distinguishing Unreachable Sources from Stale-Returning Sources

A read replica can succeed with `200`/SQL rows yet lack newly committed writes. This is not a timeout:

```text
T0  Primary source: product v17
T1  Writer COMMITs v18 to primary
T2  Replica still at v17
T3  Refresh reads replica successfully getting v17
T4  If T3 counts as "refresh success", cache can hold v17 longer
```

If a request requires `minimumVersion=18`, **replica v17 fails** even though SQL succeeded. Needed:

- Compare `sourceVersion` or commit position per source contract.
- Wait for replica catch-up within deadline, or route to primary/fresh-enough source.
- Never put v17 into a key already holding floor v18.
- If unable to satisfy version before timeout, error/defer or use an existing valid v18 copy.

**Never use SIE to downgrade `minimumVersion`**: a client that already observed v18 must never silently receive v17 because of database replica lag. Purely eventual APIs may accept staleness under separate policies; contracts must be explicit at interfaces.

## 20. HTTP Cache-Control: stale-if-error Is a Different Layer

HTTP caches may sit **in front of the Spring application**:

```text
Browser HTTP cache
    |
    v
CDN/shared HTTP cache
    |
    v
Spring API → Caffeine → Redis → Catalog source
```

A public response may declare:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, stale-if-error=120
ETag: W/"catalog-42-vi-v17"
Content-Type: application/json

{"id":42,"title":"Desk"}
```

An HTTP cache supporting `stale-if-error` can serve stale stored responses for a specified window when origin hits eligible errors. However:

- **Not all browsers/CDNs** support the same policies or vendor rules identically.
- HTTP cache `stale-if-error` is **browser/proxy/CDN** behavior; it does not call `cache.evict` in Redis.
- `max-age`/`s-maxage`, `Age`, and stored timestamps must be accounted for; never reset HTTP response age across hops.
- Never use this mechanism to share responses carrying Authorization/cookies/PII across scopes; use `private/no-store` appropriately.
- Business hard deadlines/permissions can be stricter than HTTP cache stale seconds; configure responses **not to exceed the contract**.
- Other directives like `must-revalidate`, `no-cache`, `no-store`, and provider overrides must be evaluated against real HTTP semantics rather than assuming this directive always wins.

### Do Not Unconsciously Multiply Two Stale Windows

Suppose Spring returns v17 from 4-minute-stale Redis; the HTTP response carries `max-age=60, stale-if-error=120`. The CDN may hold that representation even longer. **True source age of the response exceeds the HTTP response age at the CDN**.

Attach `sourceLoadedAt`/hard deadlines in domain representations and **cap HTTP freshness** within business validity. When Spring serves a stale fallback, consider `Cache-Control: no-store` on degraded responses so CDNs do not store and extend an entry already nearing its hard deadline.

## 21. How Should Degraded Responses Be Observed?

A public Catalog read path can return 200 with application-defined headers:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
X-Data-Freshness: stale-if-error
X-Data-Age-Seconds: 145
Content-Type: application/json

{"id":42,"title":"Desk","sourceVersion":17}
```

These are **application-defined examples**, not mandatory standard HTTP headers. If PII, tokens, account data, or tenant-specific details exist, avoid accidentally leaking `sourceVersion`/age in public headers. `no-store` on degraded responses lowers the chance intermediate caches **store** new stale copies; it **does not force browsers to purge existing stored responses**.

For business-meaningful dashboards, the UI should show:

> Figures last updated at 10:00. Unable to refresh right now; recent changes may not yet be reflected.

Never display "Live — latest data" while the service intentionally returns stale fallbacks.

### Protecting SLOs and Alerting

If an API returns 200 from stale 99.99% of the time while the DB is down, HTTP success rate looks great yet the system **is in degraded mode**. Track `source_unavailable`, `stale_served`, `stale_age`, `hard_expired_rejected`, and breaker open duration separately; never hide outages from on-call.

## 22. Version Floors, Generations, and Stale Refills Under Errors

A prominent race occurs as the source recovers or invalidation events arrive late:

```mermaid
sequenceDiagram
    participant R as Reader R
    participant DB as Source database
    participant W as Writer W
    participant C as Redis cache
    R->>C: GET product key
    C-->>R: MISS
    R->>DB: SELECT product
    DB-->>R: v17
    Note over R: Loader pauses before PUT
    W->>DB: COMMIT v18
    W->>C: Advance minVersion=18; evict payload
    R->>C: Attempt PUT v17
    C-->>R: REJECT (candidate < version floor)
```

If the writer only runs `DEL payload`, R can PUT v17 into the empty key **after the v18 event was processed**. A version floor/tombstone surviving **independently of the payload** or a generation key lets the cache sink reject stale refills.

### Guarantee Conditions

- Candidates carry trusted `sourceVersion`/generation from the source.
- Invalidation events carry commit-assigned versions/generations, never sequential numbers assigned by arrival order.
- Check-and-put runs **atomically at the sink** (e.g., same-slot Redis Lua) or equivalent protocol.
- Duplicate or out-of-order events are handled idempotently; v17 arriving after v18 must never lower the floor.
- Floors must not expire before old loaders can write; or use a durable generation protocol.
- Redis failover/replica lag can lose floors; reconcile or fail closed when strong guarantees are required.

With Caffeine L1, checking Redis floors on every hit adds latency; you can use event/generation caches with TTL/freshness contracts, yet requests needing current versions must bypass L1 or verify floors at a sufficiently trusted tier.

## 23. Post-Commit and Outbox: Knowing When Old Copies Must Stop Serving

A writer updates Catalog:

```text
T0  Database product version 17.
T1  Writer BEGIN, edits to v18.
T2  Writer COMMIT v18.
T3  Event v18 delivered to cache consumers.
T4  Redis + Caffeine invalidated or generation bumped.
T5  CDN/browser expires or gets purged/revalidated if needed.
```

Between T2–T5, caches may still serve v17 if eventual consistency contracts allow. However, if an **unpublish/revoke** event takes effect immediately, serving v17 may be disallowed right after T2; that use case needs source verification or guards stronger than TTL.

### `@TransactionalEventListener` Helps Yet Does Not Survive Crashes

```java
public record ProductChanged(
    String tenantId,
    long productId,
    long sourceVersion
) {}

@Component
public class ProductCacheInvalidator {
    private final ProductCacheInvalidation cache;

    public ProductCacheInvalidator(ProductCacheInvalidation cache) {
        this.cache = cache;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProductChanged event) {
        cache.advanceVersionAndInvalidate(
            event.tenantId(),
            event.productId(),
            event.sourceVersion());
    }
}
```

Events published inside matching Spring transactions can be processed by the listener **after transaction commit succeeds**. However, in-RAM callbacks are lost if the process crashes post-commit, and a post-commit Redis failure **does not roll back the database**. When durable **invalidation intent** is required, a transactional outbox writes events in the same source transaction and consumers replay idempotently.

### Outboxes Also Do Not Solve All Freshness

- Events can arrive late or repeat; consumers handle by event ID/version.
- Consumer A receiving v19 before v18 must never lower the version floor.
- Not all Caffeine L1s sync automatically if only Redis is invalidated.
- HTTP CDNs and browsers retain separate policies/TTLs.
- Outboxes persist events; they do **not** form an atomic transaction across database–Redis–CDN.
- If a fallback is serving stale when a revocation arrives, it must stop serving immediately per source policy.

Worth remembering: **serve stale** is a **request-time** read decision, whereas **invalidation** is a signal that a copy may be void. Both are needed, not just physical TTL.

## 24. Post-Commit Failures Differ from Read Query Failures

When a command returns a timeout after reaching the source:

```text
POST /checkout
    |
    v
Order owner may have COMMITTED
    |
    v
Response/ACK lost
    |
    v
Client sees timeout while outcome = UNKNOWN
```

The right path uses an **operation ID/idempotency key**, querying status at the authoritative source or via reconciliation. Never:

- Read cached "stock = 1" and conclude the order was never created.
- Retry payment automatically with a brand-new request ID.
- Return `SUCCEEDED` from an earlier cached result not matching the operation ID.
- Serve stale entitlements to re-authorize a sensitive operation.

Stale-if-error is **strictly a fallback strategy for stale-eligible reads**. It never "undoes" committed transactions, never solves exactly-once, and never replaces idempotency.

## 25. Error, Freshness, and Source Load Budgets Must Be Quantified

A useful policy defines at least four budgets:

1. **Freshness budget:** how many seconds/minutes old can copies be?
2. **Latency budget:** how long can requests wait on the source before fallback or failure?
3. **Source capacity budget:** max refreshes/DB reads per second when caches fail?
4. **Error budget:** how many failures/degraded responses are acceptable per SLO?

Illustrative **public Catalog** example, not universal TTLs:

```text
softRefreshAfter = 60 seconds
maxServeStaleAge = 300 seconds
originAttemptTimeout = 150 milliseconds
originRefreshConcurrencyPerInstance = 10
retryBudget = 1 bounded retry for explicitly safe read
allowStaleWhen = transient timeout/503/open breaker
neverStaleWhen = revoked/unpublished/forbidden/hard expired
```

If 150 ms fits within API p99 requirements, the service can try the source and fall back. If the API needs 30 ms p99, SWR may suit public info better, still needing background refresh and hard caps. Never copy 150 ms and 300 seconds as "proper config" for a bank account or flash promotion.

### Calculating Conditional Source Load

Suppose 10,000 read requests/second:

- L1 Caffeine valid hit: 60% of API reads.
- Redis L2 valid hit: 75% **on L1 misses**.
- One source request uses 1 query, excluding refreshes/retries.

When healthy:

\[
\begin{aligned}
R_{\mathrm{L1miss}} &=10{,}000(1-0.60)=4{,}000,\\
R_{\mathrm{source}} &=4{,}000(1-0.75)=1{,}000.
\end{aligned}
\]

If Redis is down while L1 keeps 60% hits, **source attempts can jump to 4,000/second** if every L1 miss bypasses to source. If L1 is cold simultaneously, it can climb to 10,000/second—before retries. That is why source bulkheads, coalescing, backpressure, and fail-fast when no valid stale exists are mandatory.

### Serving Stale Does Not Always Cut Load

If every soft-stale request kicks off an independent background refresh, 10,000 cached hits can spawn 10,000 origin calls! A poorly designed stale-serve both increases staleness and **saves zero source load**. Measure `refresh_started`, `refresh_coalesced`, `refresh_failed`, and `origin_qps`, not just `cache_hit_ratio`.

## 26. Capacity and Copy Lifecycle During Prolonged Outages

Keeping stale candidates physically until hard deadlines has costs:

- Caffeine L1 across 12 JVMs holds 12 copies of the same value, costing heap/GC.
- Longer Redis retention increases memory, evictions, and replication traffic.
- During long outages, many entries hit hard deadlines together, risking a **thundering herd** when the source recovers.
- For revoked/erased data, keeping physical copies longer can breach compliance policies.
- Server restarts wipe L1 stale candidates, making fallback capability **uneven** across instances.

### Retention Budgets Must Not Exceed Storage Policies

Suppose a 50 KiB DTO is cached across 200,000 keys in Redis:

\[
M_{\mathrm{payload}}\approx 50\ \mathrm{KiB}\times200{,}000
  =9.54\ \mathrm{GiB}.
\]

This is **raw payload estimate only**: 50 KiB × 200,000 = 10,000,000 KiB ≈ 9.54 GiB (1 GiB = 1,048,576 KiB). Redis also incurs metadata, allocator overhead, replication, fragmentation, key bytes, and peak headroom. Measure actual value sizes, budget memory beyond payloads, and control admission.

Never extend Redis TTLs solely to boost "fault tolerance" if cost or sensitive-data retention risks disallow it. Some namespaces should **fail closed** or return unavailable rather than investing in long stale retention.

## 27. Testing with Fake Clocks and Inclusive/Exclusive Boundaries

Instead of flaky `Thread.sleep`, inject `Clock` to test exact milestones:

```java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-12-05T10:04:59Z"),
    ZoneOffset.UTC);

ProductSnapshot snapshot = new ProductSnapshot(
    "t9",
    "vi",
    new ProductView(42L, "Desk", "Description"),
    17L,
    Instant.parse("2026-12-05T10:00:00Z"),
    Instant.parse("2026-12-05T10:01:00Z"),
    Instant.parse("2026-12-05T10:05:00Z"),
    Instant.parse("2026-12-05T10:10:00Z"));

ReadPolicy publicPolicy = new ReadPolicy(true, true, 17L);
ProductKey key = new ProductKey("t9", "vi", 42L);

assertTrue(usable(snapshot, key, publicPolicy,
    fixedClock.instant())); // 10:04:59 < 10:05:00

assertFalse(usable(snapshot, key, publicPolicy,
    Instant.parse("2026-12-05T10:05:00Z")));
```

This is an **illustrative test snippet**; imports/test frameworks and invoking `usable` must adapt to real code. Another test must place `businessValidUntil` earlier than hard; another sets `minimumVersion=18` to reject v17 even with 4 minutes left. Timeout tests occurring near `hardExpiresAt` must recheck **after** the timeout so entries that just expired are never served.

### Do Not Count Only Error Counts

A test "source fails → HTTP 200 response" is **insufficient**. Assert:

- The response actually comes from a permitted version.
- Revoked/unpublished data is never returned.
- Hard/business deadlines are not exceeded.
- Other tenants'/roles' data never leaks.
- The source does not suffer retries/stampedes past budget.
- Logs/metrics record degradation, even when status is 200.

## 28. Chaos and Integration Test Matrix

| Test | Scenario | PASS Result |
| --- | --- | --- |
| Fresh hit | Candidate v17 before softAt | Source not called; valid fresh returned |
| Soft stale + SWR | Past softAt, source healthy | Serves stale if allowed, bounded refresh upgrades version |
| SIE transient | Source 503/timeout, entry within hard | Serves stale only per policy, degraded metric increments |
| SIE disabled | Same error on route disallowing stale | Fails/defers, never bypasses policy |
| Hard boundary | Time = hardExpiresAt | Never serves stale, even on source timeout |
| Business deadline | Quote `validUntil` passed before hardAt | Never uses expired quote |
| Version floor | `minVersion=18`, candidate v17 | Never returns v17 |
| Cross-tenant | Request t10, candidate t9 | Rejected; no data leak |
| Source 404 | Resource authoritatively deleted | Never falls back to positive cache |
| Source revoke | Permission or product revoked | Never serves stale; audited per policy |
| Corrupted value | Bad Redis deserialize/checksum | Rejects entry, never uses as fallback |
| Redis GET timeout | L2 unavailable, L1 remains | Valid L1 stale may serve; fails closed if none |
| Redis + L1 miss | No candidate, source unavailable | Bounded error/defer; never fabricates value |
| L1 restart | One JVM loses stale candidate | Other instances still honor contract |
| Replica lag | Source replica v17, primary v18 | Reads needing v18 reject v17 |
| Stale refill | Reader v17 puts after writer invalidates v18 | CAS/generation rejects old copy |
| Out-of-order events | Event v19 then v18 | Floor is not lowered |
| Redis failover | Marker v18 lost under failure model | Reconcile or fail closed when strong guarantee required |
| Cache stampede | 5,000 requests on soft-stale key | Origin calls bounded; refresh coalesced |
| Breaker open | High origin error rate | Only eligible entries served; hard-expired fail |
| Retry burst | Many immediate retries after timeout | Total queries stay within retry budget |
| HTTP CDN stale | HTTP cache adds separate lifetime | Does not exceed business deadline |
| Payment unknown | PSP processed yet ACK lost | Never uses stale to conclude; queries operation id |
| Permission revoke | Cached old role yet authority revoked | Sensitive command rejected |
| Long outage | Source down longer than all hard TTLs | Stale serving ends; API moves to degraded/unavailable |
| Recovery | Source recovers new version | Refreshes to new version, never holds stale indefinitely |

### Fault-Injection Plan

1. Use network proxies/test doubles to inject timeouts, 503s, connection resets, and rising latency into the **read source**.
2. Use fake clocks and controllable executors/latches to hold old loaders before cache puts.
3. Test Redis availability separately from source availability; never lump all failures into one exception.
4. Use real database/transaction semantics when testing commits/outboxes/invalidations.
5. When simulating permissions, revoke at the source and verify zero stale authorization bypass.
6. Run soak outage tests spanning at least one hard deadline and one recovery cycle.
7. Measure API p99, CPU/DB QPS, queue depths, stale age, and wrong-version responses—not just HTTP status.

Do not build fake secondary sources to "simulate accuracy" if tests lack authoritative versioning; define authoritative versions/clocks clearly before asserting.

## 29. Observability: Measuring "Served Stale Due to Errors"

| Metric or Trace Attribute | Meaning |
| --- | --- |
| `cache_fresh_served_total` | Requests served fresh |
| `cache_soft_stale_served_total` | Requests served stale via SWR |
| `cache_stale_if_error_served_total` | Fallbacks served due to source errors |
| `cache_stale_age_seconds` | Age distribution of served snapshots |
| `cache_hard_expired_rejected_total` | Copies past hard deadline rejected |
| `cache_business_expired_rejected_total` | Copies past `validUntil` |
| `cache_version_floor_rejected_total` | Candidates below `requiredVersion` |
| `cache_auth_scope_rejected_total` | Entries mismatching tenant/permission |
| `cache_corrupt_entry_total` | Untrusted values rejected |
| `source_read_timeout_total` / `source_5xx_total` | How upstream is failing |
| `source_read_latency_p95/p99` | Is slow source dragging API latency? |
| `source_bulkhead_rejected_total` | Requests shed to protect source |
| `source_circuit_breaker_open_seconds` | How long breaker stayed open |
| `refresh_started_total` / `refresh_coalesced_total` | Is single-flight curbing duplicate refreshes? |
| `refresh_failure_total` / `refresh_success_total` | Are refreshes succeeding/recovering? |
| `source_sql_qps` / `origin_connection_pool_wait` | Is stale strategy actually protecting DB? |
| `redis_get_timeout_total` / `redis_memory_used` | Are L2 errors/retention costly? |
| `l1_eviction_total` / `jvm_gc_pause_p99` | Does retaining stale L1 pressure memory? |
| `invalidation_lag_ms` / `outbox_oldest_age` | How slowly caches learn new versions post-commit |
| `http_response_p95/p99` / `http_error_rate` | User-visible latency/errors |

### Never Let Stale Fallbacks Mask Outages

Track a **dedicated freshness SLO**:

\[
\mathrm{StaleServeRate}=
\frac{\mathrm{requests\ served\ stale}}
{\mathrm{requests\ eligible\ for\ this\ policy}}.
\]

The denominator is **not total API traffic** when sensitive endpoints forbid staleness entirely. A system with very high 200 OK rates yet p99 stale age scraping hard deadlines still warrants alerts.

### Recommended Charts

- Time series `source error rate` vs `SIE serve rate`.
- Heatmap of `stale_age` by cache namespace, endpoint class, and source error.
- `hard_expired_rejected` vs `source unavailable` to track degradation depth.
- Refresh queue depth/in-flight, coalesced counts, and source QPS.
- L1/L2 valid cache hits and evictions vs heap/Redis memory.
- Commit→invalidation lag, version mismatches, and event backlogs.
- API p95/p99, error rates alongside rate of degraded-marked responses.

Never put raw user IDs, bearer tokens, cache keys, or PII in unbounded-cardinality labels. Use outcome, endpoint class, namespace, tier, instance/shard, and error class; keep detailed logs/traces controlled and event-sampled.

## 30. Practice Exercise: Fault-Tolerant Catalog Yet Accurate Checkout

An e-commerce app has **8 Spring instances**, per-JVM Caffeine L1, Redis L2, and PostgreSQL Catalog/Inventory. A CDN sits in front of the API. Public product catalog descriptions may be stale up to **5 minutes**; promo bulletins have separate `validUntil`. Checkout must never oversell stock or lock expired prices.

Current state:

```text
10:00:00  Catalog source returns product 42 version 17.
           softRefreshAt = 10:01:00
           hardExpiresAt = 10:05:00
           businessValidUntil = 10:04:00

10:01:30  Both Redis and Caffeine hold v17.
           Catalog source times out at 300 ms.

10:02:00  Redis hits network partition.
           Caffeine A still holds v17, Caffeine B just restarted.

10:03:00  Writer unpublishes product 42 and COMMITs version 18.
           Invalidation event waits in outbox.

10:03:30  Replica still at version 17, primary at version 18.

10:04:00  v17's businessValidUntil ends.
10:05:00  v17's hardExpiresAt ends.
```

**Tasks:**

1. Distinguish `GET /catalog/products/42` and `POST /checkout`: which can serve stale, and which must use the source?
2. If the source times out at 10:01:30, can Caffeine A return v17? Which conditions beyond TTL must hold?
3. If B just restarted with no L1 entry during the Redis partition, may B "invent" a stale copy?
4. If the source returns `NOT_FOUND` because the product was unpublished, why not fall back to v17?
5. With the unpublish event delayed in the outbox, does **TTL** alone satisfy immediate removal requirements?
6. Distinguish `softRefreshAt=10:01`, `businessValidUntil=10:04`, `hardExpiresAt=10:05`. At 10:04:00, can v17 be returned?
7. A request needs `minimumVersion=18` while the replica returns v17. Must we read primary/wait or may we downgrade `minimumVersion`?
8. If a v17 loader puts after the version 18 event, describe version floor/generation/CAS in Redis.
9. Once the source recovers, what keeps 8 JVMs from refreshing the same hot key too many times?
10. If Redis being down pushes source call attempts from 1,000 to 4,000 queries/second, propose bulkheads, retry budgets, and fail-fast.
11. Compare `stale-if-error` inside the Spring coordinator vs `Cache-Control: stale-if-error` at the CDN. Why can source ages add up?
12. Design HTTP headers/telemetry when returning stale 200, preventing CDNs from extending copies past deadlines.
13. Build a test table with fake clocks at 10:03:59, 10:04:00, and 10:05:00.
14. If Inventory source times out after a reserve commit, why not infer "not bought" from a stale stock hint? State the role of operation ID/idempotency.
15. List metrics to alert on when the source continually errors while most API calls return HTTP 200 stale.

### Solution Hints

- **10:01:30**: public Catalog may serve v17 if unrevoked, scope matches, value is trusted, hard/business deadlines and `minimumVersion` remain valid; record degraded.
- **B has no entry**: no stale candidate exists; must use bounded source fallback or return appropriate error.
- **Immediate unpublish**: must check source/fences with matching guarantees; never rely on eventual outbox + TTL if the contract is zero stale.
- **10:04:00**: `now` equals `businessValidUntil`; reject v17 even though `hardExpiresAt` has one minute left.
- **Replica v17 under minVersion=18**: unusable; wait/read fresh-enough source or fail/defer.
- **Checkout**: conditional transactions, quotes, and permissions at authoritative owners; never use cache hints to accept.
- **CDN**: max-age/SIE windows must never exceed domain validity; mark degraded and avoid caching fallbacks near hard deadlines.

## 31. Pre-Deployment Checklist

- [ ] Defined which data may go stale and which use cases must **never** be served stale.
- [ ] Identified authoritative sources for stock, prices, balances, quotas, and permissions.
- [ ] Stale caches assist **permitted read paths** only, never confirming commands/side effects.
- [ ] Included `sourceLoadedAt`, `softRefreshAt`, `hardExpiresAt`, `businessValidUntil`, and `minimumVersion` as needed.
- [ ] Eligibility predicates check all hard deadlines after timeouts/refreshes, not only beforehand.
- [ ] Source age is never reset when copying L2 Redis → L1 Caffeine or returning HTTP responses.
- [ ] Distinguished SWR (proactive refresh) from SIE (post-error fallback).
- [ ] Only whitelisted transient/network/overload errors trigger SIE.
- [ ] `NOT_FOUND`, `FORBIDDEN`, revocations, and business states are never turned into stale successes.
- [ ] Cache keys include tenant, locale, permission scope, and schema per use case.
- [ ] For immediate revocations, never treat cached grants as decision authorities.
- [ ] Caffeine physical expiry/refresh has clear policies; logical hard deadlines checked separately.
- [ ] Redis TTL carries retention budget, not proof of business validity.
- [ ] Multi-JVM L1s have events/TTLs/reconciliation; Redis DEL does not auto-invalidate all L1s.
- [ ] Redis replication/failover and source replica lag cannot silently lower version milestones.
- [ ] Version floors/generations/CAS block old loaders putting after invalidation.
- [ ] When revocation events arrive, stale copies are rejected per business policy.
- [ ] Transaction-aware invalidation/outboxes exist when post-commit events must persist.
- [ ] Source retries have deadlines, exponential backoff/jitter, and explicit budgets.
- [ ] Per-key single-flight, bounded executors, circuit breakers, and source bulkheads exist.
- [ ] Without Redis or L1 candidates, stale responses are never "invented."
- [ ] HTTP Cache-Control/stale-if-error/stale-while-revalidate never extend data past hard/business deadlines.
- [ ] Degraded responses carry clear metadata/telemetry without leaking sensitive info.
- [ ] Cache failures do not inflict unbounded 10× QPS on the source.
- [ ] Tested with fake clocks, load tests, fault injection, replica lag, failovers, and recovery.
- [ ] Alerts exist for stale age, SIE serve rate, hard expired rejects, source errors, refresh backlogs, p99, and error budgets.

## Conclusion

**Serving stale data on failure is a bounded fault-tolerance capability, not a license to return any expired data.** In DATA_CACHING with Caffeine, Redis, and Spring Cache, a snapshot may be served when the source is temporarily unavailable **only if** the use case allows it, the copy has not passed hard/business deadlines, tenant/permissions/versions match, and no negating source signal exists. Stale-if-error must be distinguished from stale-while-revalidate; physical TTL, Redis failover, HTTP caches, and async refreshes do not provide consistency guarantees automatically. Keep transactional invariants at authoritative sources, guard read paths with deadlines/version guards, and protect sources with single-flight, bulkheads, and retry budgets. Finally, separately measure **stale serves on error**, their ages, and real correctness impacts instead of letting a high HTTP 200 rate hide a degrading system.
