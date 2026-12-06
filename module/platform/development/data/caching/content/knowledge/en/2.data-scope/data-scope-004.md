# Determining Acceptable Data Staleness Based on Business Needs

A cache reduces access latency and load on the data source, but in exchange the application may return **a version that does not yet reflect the latest change**. Tolerance for this phenomenon cannot be decided merely by observing "Redis is faster than PostgreSQL" or setting one blanket TTL for every key. It depends on **who uses the data, what decision they make with it, and what happens if that decision relies on an outdated version**.

Within the **Data Scope** chapter of the **DATA_CACHING** module, this lesson shows how to translate business needs into a concrete **freshness contract**; from that contract, you can choose cache keys, TTL, eviction, invalidation, stampede protection, and local/distributed cache designs with Caffeine, Redis, or Spring Cache. The goal is to lower latency and origin load while keeping **correctness, freshness, and capacity** under control.

## 1. How Stale Is a Business Problem?

Consider an e-commerce system caching three pieces of information:

- **Product description:** If the text was just edited and shoppers see the previous version for a few minutes, the consequence may be minor.
- **Display price on a listing page:** An outdated price can cause frustration or confusion. The system might accept a short lag to speed up the page, provided the commitment to users is clear.
- **Price and inventory used to confirm an order:** Accepting a transaction based on stale cached data can lead to undercharging or overselling. The confirmation step must verify conditions at the authoritative source and enforce the required transactional constraints.

All three pieces of data may originate from the same `product` table, yet **acceptable staleness differs by operation**. A single TTL applied to an entire table or endpoint cannot capture that distinction.

**Principle:** Classify by *data field × consuming action × impact of error*, rather than solely by table name, cache key, or storage technology.

## 2. Distinguishing Entry Age, Actual Staleness, and Sync Lag

The following concepts are easily confused:

| Concept | Meaning | Does It Prove Data Is Correct at Read Time? |
| --- | --- | --- |
| **Cache entry age** | Time since the entry was inserted into or revalidated in the cache | No. The origin may have changed after that validation. |
| **Record update timestamp** (`source_updated_at`) | When a data version was written to the authoritative source | No. A record unchanged for months can still be the latest version. |
| **Visibility/invalidation lag** | Time from when a change is committed until the read path starts returning the appropriate version | Directly measures one aspect of freshness. |
| **Actual staleness** | The read result does not reflect an already-committed origin change; measurable by how long that change has gone unreflected | This is what the business bounds when requiring "stale by no more than Δ". |
| **Replication lag** | A replica has not yet applied changes from the primary | Can contribute to staleness even when the cache was just reloaded. |

Example: a product has not changed since last month, and today a read returns that exact version—it is **not stale at all**. Conversely, if a cache entry was loaded **2 seconds ago** while the origin changed 1 second ago, the result is already stale despite the entry being brand new.

### Timeline of a Price-Change Record

```text
09:00:00  Cache reads price 100,000 VND from primary store, TTL 30s
09:00:01  Primary store commits new price 90,000 VND
09:00:10  User reads cache: 100,000 VND (already ~9 seconds stale)
09:00:29  User may still see 100,000 VND (already ~28 seconds stale)
09:00:30  Cache expires; application must fetch new version from origin
```

Here, a **30-second TTL does not mean the price is guaranteed accurate for 30 seconds**. Under ideal conditions without serving expired entries, TTL bounds how long an old version is retained. However, origin read duration, origin failures, retries, multi-tier caches, reads from a lagging replica, or `stale-if-error` policies can stretch the time an old version is displayed even further.

## 3. Start from Business Impact, Not from TTL

Before configuring a cache, align with product owners, data owners, and operations on **what happens when a user sees an outdated version**.

| Impact Tier | Indicators | Typically Suitable Approach |
| --- | --- | --- |
| **Low** | Descriptive text, sample images, reference stats; stale copy causes no critical wrong decisions | Minutes of lag may be acceptable; display an "updated at" timestamp if helpful. |
| **Medium** | Reference prices, tracking delivery status, UI config; stale copy causes confusion or support tickets | Bound lag to seconds/minutes, prefer event-driven invalidation, and provide a refresh path. |
| **High** | Final price at checkout, reservations, quotas, sellable stock checks | Read/verify on the authoritative write path; never rely on potentially stale cached values for binding decisions. |
| **Security and access control** | Permission revocation, account lock, token invalidation, emergency blocks | Set very tight bounds per threat model; sensitive actions must check sufficiently fresh state with a fail-safe denial policy. |

The tiers in this table represent **risk assessment**, not fixed TTL standards. Two businesses can have different commitments for the same data type: an indicative exchange-rate table differs from the rate used to settle a trade.

### Illustrative Matrix for Business Discussions

The numbers below are **assumptions for a design exercise** and must be verified against actual product, regulatory, and operational realities.

| Data Field and Context | Assumed Tolerance | When Bound Exceeded or Origin Fails |
| --- | --- | --- |
| Product description on detail page | Reflect changes within at most **10 minutes** | Refresh when origin is available; may display stale copy with notice if business permits. |
| Price on search listing | Reflect changes within at most **30 seconds** | Fetch new price or display "Price subject to change"; never use as final checkout price. |
| Final price and quantity at order placement | **Zero tolerance for decisions on unverified cache** | Validate and reserve inventory / record price via authoritative transactions; if unreachable, do not confirm. |
| Aggregated sales report for admins | Data delayed at most **15 minutes** | Display "Data as of…" timestamp; block use for real-time reconciliation if separate rules apply. |
| Revoking access to sensitive operations | Must take effect nearly immediately per security goals | Use sufficiently fresh permission checks, policy versions, or token revocation; never allow action solely from stale cached permissions. |
| Normal UI feature flag state | Can update within **1–5 minutes** | Reload on cache expiry; emergency kill switches require a stricter separate policy. |

A single record can appear in **two rows of the matrix**: price on a listing page is reference data, whereas price in an order transaction is a binding commitment to the customer. That is why you must describe the **read path and action** before choosing a cache.

## 4. Turning Business Needs into a Testable Freshness Contract

Instead of vague requirements like "data must be near real-time," ask questions answerable with metrics:

1. **Which data and context?** Which fields are cached; which users read them; is the result display-only or used to commit a transaction?
2. **Which event changes the truth?** A committed transaction, price publication, status approval, or permission revocation?
3. **What is the staleness limit?** After that event, within how many seconds/minutes must reads reflect the new version? Are there peak-hour exceptions?
4. **When the limit is exceeded, what must the system do?** Read directly from origin, wait for refresh, return an error, reject the action, or serve stale with an indicator?
5. **Who owns the commitment?** Business risk owners, read-path developers, and quality/ops teams must agree on responsibilities and metrics.

Example contract for **listing display price**:

| Attribute | Clarified Example |
| --- | --- |
| Scope | `product.displayPrice`, listing pages only, not used to confirm orders |
| Authoritative source | Pricing service after a price-change transaction has committed |
| Triggering event | `PriceChanged` carrying `productId` and `version` |
| Freshness commitment | Normal read path reflects changes within at most **30 seconds** post-commit under defined operating conditions |
| Mechanism | Post-commit cache delete/update, fallback TTL, version check on event handling |
| Beyond 30 seconds | Refresh from authoritative source; if unavailable, do not present stale price as guaranteed |
| Verification metrics | P95/P99 event-to-visible lag; stale-read ratio; refresh errors and origin load |
| Owners | Product owner confirms threshold, backend team owns read path, ops monitors alerts |

**Specify statistical samples and operating conditions.** "P99 refresh within 30 seconds" means 1% of cases can be slower; it does not equal "never exceeds 30 seconds." If the business requires a **hard bound on every decision**, enforcement must physically check the bound even when networks fail or the origin is unreachable.

Notably, an `updatedAt` timestamp on a cached entry is **not enough** to prove the cache reflects the latest state: it only says when the cached item was last updated. You must compare against the origin version, track change events, or enforce time-bounded revalidation.

## 5. From Staleness Budget to TTL, Invalidation, and Read Path

Suppose the product owner allows **at most 30 seconds** for reference price changes to appear on the read path. Do not immediately set `TTL=30s` and assume compliance. Account for overlapping latency segments:

```mermaid
flowchart LR
    A[Change committed at origin] --> B[Propagate change to cache / wait for TTL]
    B --> C[Cache entry invalidated]
    C --> D[Reload origin, handle miss]
    D --> E[Return new version to user]
```

In a given design, worst-case time from commit to serving the new version can include:

\[
L_{\text{visible}} \approx L_{\text{change detection}} + L_{\text{propagation}} + L_{\text{origin reload}} + L_{\text{serving}}
\]

This is a **budgeting framework**, not an invariant equality; steps can run in parallel, and failures/retries can make latency unbounded if caps are not enforced. For example, if the design ensures revalidation wait is at most 20 seconds, origin read takes at most 5 seconds, and 5 seconds are reserved for propagation/jitter, you have a nominal 30-second budget **provided those assumptions are enforced**.

### What TTL Solves and What It Does Not

- **TTL / expire-after-write** limits how long an entry lives from write time. It does not automatically detect origin mutations.
- **Event-driven invalidation** can make changes visible faster than TTL, yet notifications can be delayed, lost, or arrive out of order. Emit after commit, check versions, and provide recovery for missed events; TTL can serve as a safety net.
- **Cache-aside** reloads on miss. If many requests miss together, a **cache stampede** can spike origin load and update duration. Consider single-flight, per-key locking, query caps, prefetching, or TTL jitter, while verifying effects on freshness commitments.
- **`stale-while-revalidate`** can serve an old copy during background refresh to lower latency on low-risk data. If a **hard freshness deadline** exists, stale copies must not be served past that deadline unless the contract explicitly permits an exception.
- **`stale-if-error`** improves resilience to origin outages but can push staleness past TTL. Any such exception needs an upper bound aligned with business impact.

### Multi-Tier Caches Can Increase Staleness Beyond Expectations

Consider the read path:

```text
Application -> Caffeine L1 (TTL 15s) -> Redis L2 (TTL 20s) -> PostgreSQL
```

If PostgreSQL changes right after Redis and Caffeine cache the old value, Caffeine expiring at second 15 can **reload the same stale value from Redis**, starting another 15-second L1 TTL. Redis expires at second 20, yet some reads through L1 continue seeing the stale value until nearly second 30. Therefore, **you cannot use `min(TTL_L1, TTL_L2)` as the system-wide staleness bound**.

Depending on requirements, solutions include propagating origin validation timestamps to enforce an overall deadline, broadcasting invalidation to both tiers, not extending the hard deadline when refilling from a lower tier, or rechecking the origin when freshness must be guaranteed. If Redis or the app reads from a **lagging read replica**, replication lag must also fit inside the budget.

### Policy Example: Soft for Optimization, Hard for Protection

For low-risk information, you can separate:

- **Soft TTL (e.g., 20s):** After this point, prioritize refreshing, while allowing an old copy to be served if the contract permits.
- **Hard deadline (e.g., 30s from the last authoritative check):** Beyond this point, never serve the stale entry; attempt an origin read, and return unavailable if the origin fails.
- **Clock source:** When passing timestamps across nodes, watch out for clock skew; local caches can use a monotonic clock for entry lifetime. Never substitute the record's `sourceUpdatedAt` for `lastValidatedAt`.

If you committed to a 30-second maximum, serving stale data indefinitely during an origin outage **breaks the contract**. No single Redis or Spring Cache setting guarantees consistency across the entire read path on its own.

## 6. Design by Operation: Reference Reads vs. Authoritative Decisions

A practical pattern for pricing data is separating the display read branch from the transaction commit branch:

```mermaid
flowchart TD
    U[Product price request] --> K{Usage purpose?}
    K -->|Display only| C[Read cache with freshness policy]
    C --> D{Cached copy within limits?}
    D -->|Yes| V[Return reference price]
    D -->|No| R[Reload from authoritative source]
    R --> V
    K -->|Place order / checkout| T[Verify price and conditions on transaction path]
    T --> X{Verification succeeded?}
    X -->|Yes| O[Confirm order with authoritative result]
    X -->|No| F[Do not confirm transaction]
```

Pseudocode illustrating a **local cache policy** for reference pricing:

```python
MAX_CACHE_AGE_SECONDS = 20  # technical budget, must align with contract

def display_price(product_id):
    entry = local_cache.get(product_id)  # value + last_validated_monotonic
    now = monotonic_clock()             # for same-process local cache

    if entry and now - entry.last_validated_monotonic < MAX_CACHE_AGE_SECONDS:
        return {"price": entry.value, "kind": "reference"}

    latest = authoritative_price_service.read(product_id)
    # Record validation time only when the origin read actually succeeds.
    local_cache.put(product_id, CacheEntry(latest, monotonic_clock()))
    return {"price": latest, "kind": "reference"}


def confirm_order(order_request):
    # Transaction/inventory reservation must validate authoritatively.
    return order_service.validate_and_commit(order_request)
```

This is **conceptual code**, not production code: it omits timeouts, retries, stampede protection, origin read skew, exception handling, and transaction logic. If display pricing requires a 30-second bound *from commit*, checking only a 20-second entry age still depends on origin read lag and error handling. Never use `monotonic_clock` to exchange timestamps across machines in Redis.

In Java/Spring, you can use **Caffeine** with `expireAfterWrite` for L1 and **Spring Cache** (`@Cacheable`, `@CacheEvict`) to manage cache-aside. **Redis** is commonly chosen when a shared cache is needed across instances. However, annotations and TTLs are only tools: operation-specific policies (reference vs. checkout), post-commit invalidation, versioning, and fallbacks still require explicit design.

## 7. Failure Rules: Should Stale Results Be Returned?

Answer this question **before an incident actually occurs**. A system without a clear policy easily defaults to "if we have data, return it," accidentally violating business constraints.

| Scenario | Behavior When Refresh Fails | Condition to Be Safe |
| --- | --- | --- |
| Articles, images, reference descriptions | May return bounded stale copy, show warning or timestamp | Content does not affect critical decisions; enforce hard deadline if needed |
| Revenue stats on a dashboard | May return stale snapshot with update timestamp | Do not present snapshot as real-time figures; enforce agreed max age |
| Final price at order checkout | Reject confirmation or ask to retry | Never record a transaction based on unverified information |
| Access permissions for sensitive actions | Fail securely according to authorization model | Do not allow merely because a cached permission looks valid when revocation cannot be verified |
| Stock status on reference pages | May show estimate with notice | Order path still verifies and reserves stock authoritatively |

Common terminology:

- **Fail-open:** Continue allowing operations or using potentially stale data when a check fails; increases availability at the expense of higher inaccuracy or security risk.
- **Fail-closed:** Deny operations until verification succeeds; more suitable for security decisions or transactions needing high correctness, at the cost of lower availability.
- **Degraded mode:** Provide limited functionality, such as viewing labeled stale content while temporarily disabling order placement.

Do not apply a single fail-open/fail-closed rule across an entire service. **For the exact same Redis failure**, description pages may read directly from PostgreSQL or show a snapshot, whereas the order-confirmation API must go through an authoritative transactional check.

## 8. Ensuring Invalidation Matches the Data Scope

To genuinely bound staleness, identify **what must become invalid when a change commits**.

For instance, changing the price of `productId=42` can affect all of these keys:

```text
product:42:detail:v3
product:42:price:v2
category:backpacks:listing:page:1
search:backpacks:sort:price:page:1
```

Deleting `product:42:price:v2` is not enough if the price is embedded in listing caches or search results. You need to know the **dependency graph** between base records and derived cache keys. From there, choose per-key invalidation, key versioning, region refresh, or short TTLs for aggregated results.

Key operational considerations:

1. **After commit:** Emit invalidation events only after changes commit; if missed events are unacceptable, consider a transactional outbox or equivalent mechanism.
2. **Duplicate and out-of-order events:** Use versions/sequences to prevent an old notification from overwriting a newer version; consumers must be idempotent.
3. **Multiple nodes and cache tiers:** Deleting from Redis does not automatically delete Caffeine entries on individual instances. Use propagation or independent bounded lifetimes, and verify them.
4. **Notification failures:** Without a fallback path, caches can stay stale indefinitely. Max TTL, periodic reconciliation, or version checks bound divergence.
5. **Reading from replicas:** An invalidation event may arrive before a read replica catches up. Immediately refilling the cache from a lagging replica re-populates stale data; choose the right read source or wait for the required replication position.

**TTL does not replace mapping relationships between origin data and derived cache results.** Conversely, invalidation does not replace fallback policies when events are delayed or lost.

## 9. Measuring Whether the System Actually Meets the Agreed Staleness Target

A business commitment is meaningful only if it can be verified. Tracking **hit rate** and latency remains necessary for cache tuning, but **a high hit rate does not prove data is fresh enough**.

| What to Measure | Meaning | Feasible Implementation |
| --- | --- | --- |
| **Event-to-visible lag** | Time from origin commit of a new version until the read path sees it | Attach `version` and commit timestamp to events; measure until reads confirm the new version |
| **Stale-read rate** | Percentage of requests returning a version older than origin | Sample and compare cached version against authoritative source; ensure sampling does not overload origin |
| **P95/P99 freshness lag** | Percentiles of change propagation time | Measure distribution over real events; alert when breaching agreed SLO |
| **Cache hit/miss, latency, origin load** | Acceleration gains and cost during misses or failover | Metrics by cache name, endpoint type, data region, and instance |
| **Invalidation lag/failure** | Delayed, lost, or failed notifications | Monitor queue lag, backlog count, and last applied version |
| **Stale fallback count & age** | How often stale data is served on origin failure and how old it is | Separate normal cache hits from stale responses; alert if exceeding hard deadline |

When freshness is a hard requirement, **do not rely solely on P99 telemetry as a substitute for read-time enforcement**. Metrics detect violations, while the processing path must enforce appropriate constraints and fallbacks.

### Four Scenarios to Rehearse Before Production

1. **Price change right after cache fill:** Verify maximum time until all reference read paths return the new price, including related listing/search keys.
2. **Lost invalidation event:** Verify that TTL, reconciliation, or another mechanism still surfaces the new version within the agreed limit.
3. **Redis or primary origin outage:** Test reference paths, checkout paths, and user messaging; verify stale data is never served beyond limits.
4. **Multi-tier cache with a lagging replica:** Prove Caffeine does not keep stale Redis data alive too long, and reloads do not pull old data from a replica into the cache.

If you cannot yet measure staleness on every read, start by **measuring lag from commit to visibility of the new version** on sample keys, paired with sampled version checks on the read path. Document measurement coverage clearly so sample figures are never presented as absolute guarantees.

## 10. Mini Design Exercise: Creating a Service Policy Table

Suppose a service exposes three endpoints:

```text
GET  /products/{id}        -> view description, reference price, estimated stock
POST /orders               -> lock price and reserve inventory
GET  /reports/sales        -> sales report
```

Complete a policy table like this before selecting Redis, Caffeine, or Spring Cache:

| Endpoint / Field | Who Is Authoritative? | Staleness Questions for Business | Read Path and Failure Behavior |
| --- | --- | --- | --- |
| `GET /products/{id}` — description | Product service | Are a few minutes acceptable? | Cache-aside; labeled stale if permitted |
| `GET /products/{id}` — reference price | Pricing service | How many seconds post-commit allowed? | Price-driven invalidation, backup TTL, never used to confirm orders |
| `POST /orders` — price and inventory | Authoritative pricing/inventory transaction | No decisions on unverified cache | Validate price, constraints, and reserve stock; reject/retry on error |
| `GET /reports/sales` | Aggregation system from transactional source | 5, 15, or 60 minutes? | Timestamped snapshot, bounded stale fallback |

Then evaluate three questions: **(1)** Which derived cache keys must be invalidated when data changes? **(2)** If a node misses a notification, how long until it stops serving the old version? **(3)** When an outage lasts longer than the budget, what do users see? Until these are answered, TTL is a technical guess rather than a business commitment.

## 11. Common Mistakes

- **Equating TTL with freshness:** TTL is an entry expiration policy; it does not verify origin versions or end-to-end lag.
- **Using `source_updated_at` as staleness age:** A record unchanged for a long time can still be accurate; you must know whether the origin has a newer version.
- **Applying one TTL across all users and actions:** Display pricing and checkout pricing carry very different consequences when wrong.
- **Assuming invalidations always arrive in order:** Distributed systems must handle delayed, duplicate, and lost events as well as lagging-replica reads.
- **Allowing indefinite stale responses on origin failure:** Acceptable for some reference content, but breaks contracts on critical data.
- **Optimizing hit rate alone:** A high hit rate serving stale data can be a severe business bug.

To design a cache properly, start with **which business decisions may use an outdated version, how outdated at most, and what must happen when that limit cannot be met**. Once the freshness contract is clear, TTL, invalidation, distributed caching, stampede protection, and observability gain concrete criteria for selection and verification.
