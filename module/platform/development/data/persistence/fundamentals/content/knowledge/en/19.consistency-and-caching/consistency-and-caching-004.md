# Stale Data Permitted Within Business Boundaries

## Learning Objectives

After this lesson, learners can:

- Explain **stale data** in caches, read replicas, and read copies; distinguish committed data from most-recently-updated data.
- Translate business requirements into a **freshness budget**, conditions for serving stale data, and actions that must **fail closed** when data cannot be verified.
- Distinguish `TTL`, cache residence age, replica lag, invalidation delay, and actual staleness relative to the authoritative data source.
- Choose among cache-aside, refresh, stale-while-revalidate, stale-if-error, invalidation, and versioning for specific scenarios.
- Write a Java example serving catalog data with bounded cache age and source-error handling, without letting stale data drive critical transactional decisions.
- Test race conditions, dropped events, connection errors, replica lag, and monitor the rate of stale data served.

## 1. Why Is Stale Data Sometimes the Right Choice?

An e-commerce website performs two very different actions:

1. **Displaying the catalog:** a user views product names and reference prices. If the catalog database temporarily errors, showing a price fetched a few seconds ago alongside a note “prices may have changed” can be better than an empty page.
2. **Confirming payment:** the system decides the amount to charge and the inventory to reserve. Using stale price or stock from a cache to finalize an order can undercharge/overcharge or oversell inventory.

The same `price` field has **a stale-data tolerance that depends on the business action**. Permitting staleness on a read-only screen does not mean permitting staleness for writes or consequential decisions.

In the `DATA_PERSISTENCE_FUNDAMENTALS` module, learners need to understand data models, transactions, isolation, connections, indexes, durability, and concurrency control. The **Consistency and Caching** topic connects those mechanisms to data-serving commitments in Java applications: when a fast copy is allowed, when the authoritative source must be consulted, and what happens when the source is unavailable.

**Stale data** is data that no longer reflects the latest version of a data source regarded as authoritative. A stale copy can still be structurally valid and previously committed, yet **it is no longer the latest state**.

### Two Independent Axes: Available vs. Timely

| Situation | Availability | Freshness | What Should the Application Do? |
| --- | --- | --- | --- |
| Cache freshly loaded from trustworthy source, within budget | High | Meets contract | Serve directly |
| Cache slightly stale, source currently slow | High if stale allowed | Not latest | Serve only for permitted use cases and disclose limits |
| Cache stale, user wants to transfer money | Cache may be available | Insufficient to decide | Must verify against authoritative source/transaction |
| Neither source nor valid copy available | Low | Unprovable | Return temporarily unavailable status; never fabricate data |

There is no universal “data under 5 minutes old is always safe” threshold for all applications. For a daily trend report, yesterday's data may still be useful; for credit limits, recently revoked permissions, or the last item in stock, even a few seconds may be too long.

## 2. Distinguishing Source of Truth, Replicas, and Multiple Types of Lag

An architecture often has multiple read points:

```mermaid
flowchart LR
    W[Command / Transaction] --> DB[(Primary Database)]
    DB --> R[(Read Replica)]
    DB --> E[Outbox / CDC events]
    E --> I[Cache invalidation / refresh]
    API[Java Read API] --> C[(Local / Distributed Cache)]
    C -. Miss or refresh .-> R
    API -. Consistent read when needed .-> DB
```

The diagram is only a general model: a specific system may not use replicas or CDC. **Primary** is normally the authoritative source for write decisions in this architecture; if a system uses quorum, leaderless, or multi-primary designs, read/write contracts must be redefined per the actual technology.

### Distinct Timestamps

Let:

- `t_commit`: when the new version's change committed at the authoritative source.
- `t_replica`: when the replica applied that change.
- `t_refresh`: when the cache read and stored a copy.
- `t_serve`: when the API returned data to the client.

A cached record could have been loaded **just now** from a read replica lagging by 30 seconds. Hence `t_serve - t_refresh` is only a few milliseconds, yet the data **still misses a change committed 30 seconds ago**.

| Term | What Does It Measure? | Limitation |
| --- | --- | --- |
| **Cache residence age** | Time from last successful cache load/refresh to read | Excludes time the source/replica was already lagging before the load |
| **TTL** | Policy for how long a cache entry stays before expiring or refreshing | Does not measure replica lag or event propagation time |
| **Replica lag** | Delay applying changes from primary to replica | Only one segment of the data pipeline |
| **Invalidation delay** | Delay from commit until relevant caches receive and apply invalidation | Events can be dropped, duplicated, or reordered |
| **End-to-end staleness** | How far behind a copy is from authoritative state | Hard to guarantee with TTL alone; requires version/offset or system contract |

An `updated_at` column on a record is useful for diagnostics, but is not always the commit timestamp and can suffer from clock skew or application update patterns. If **exact staleness bounds** are required, define how to prove up to which source commit/LSN/version the copy has seen and which clock/ordering is used.

### “Committed” Does Not Mean “Latest”

A cache can hold a previously committed version with no dirty reads, yet still be stale. Conversely, a `REPEATABLE READ` transaction on PostgreSQL intentionally reads a stable snapshot throughout the transaction; that is a transaction consistency mechanism, **not a guarantee** that everything in the snapshot is the latest at the instant a user views the screen.

Thus separate **“is the data transactionally valid?”** from **“is the data fresh enough for this business action?”**.

## 3. Defining a Freshness Budget by Business Decision

A **freshness budget** is the set of constraints governing when a non-latest copy may be used. At minimum it should answer:

1. **What data?** Catalog, images, inventory, access rights, exchange rates, balances, system config?
2. **What action?** Informational display, search, forecasting, approval, posting money, granting access?
3. **How stale can it be?** Maximum duration, or verified version/lag requirement?
4. **What if the source fails?** Show stale with warning, block action, use backup copy, or return an error?
5. **How is it verified?** Load timestamp, version, source watermark, lag metrics, audits, tests?

### Policy Example of a Hypothetical System

The numbers below **only illustrate how to design contracts**; they are not default safe thresholds:

| Data / Action | Example Contract | When Source Is Unavailable |
| --- | --- | --- |
| Product name, description on catalog page | May show cached copy loaded within 10 minutes | May show with update timestamp, without claiming current accuracy |
| Reference price on search page | May use cached copy for 30 seconds | May serve stale-if-error up to 2 minutes, note “price confirmed at checkout” |
| **Final** price when placing order | Verify price/terms transactionally or via valid quote | Do not auto-confirm order using cached price |
| Estimated stock on product page | May use short-lived cache as hint | Show “availability being verified” |
| Reserving one unit of stock | Atomic `UPDATE ... WHERE available >= quantity` on write source | Reject/defer if unconfirmed |
| Recently revoked access permission | Require policy and check mechanism disallowing old permission | **Fail closed** for sensitive actions |
| Daily summary dashboard | Accepts data up to previous aggregation window | Clearly show data timestamp and missing scope |

Do not merely configure a cache TTL and assume the SLA is met. Determine **the actual freshness guaranteed by each layer**. If a policy only says “do not serve cache entries held in memory over 2 minutes,” state accurately that it is **a limit on cache retention time**; do not call it “data is at most 2 minutes behind primary.”

### Read Model vs. Command Model

A design can have two paths:

- **Query/read model:** serves UI via cache or replica, allowing eventual consistency within disclosed bounds.
- **Command model:** executes business decisions via constraints, transactions, versions, and the authoritative write source.

This separation is often helpful in CQRS or multi-service systems, though not every application needs full CQRS. A small CRUD service can still separate cached catalog reads from transactional checkout reads/writes.

## 4. Policies for Serving Stale Data

### 4.1. Cache-Aside and TTL

**Cache-aside:** the application reads cache first; on miss/expiration, loads from source and updates cache. Pros: simple and caches only actively read data. Cons: initial reads wait on the source, and writers need invalidation/refresh mechanisms to reduce staleness.

```text
GET product:42
  -> cache hit still fresh: return immediately
  -> miss/expired: load from repository -> cache -> return
  -> repository error: follow stale-if-error or fail policy
```

TTL is an **expiration rule**, not a transaction lock. If a product's price changes right after a cache fill, the old copy can still be served until refresh/invalidation. If the backing cache reads from a lagging replica, a “freshly created” cache hit can still hold stale data.

### 4.2. Stale-While-Revalidate (SWR)

When prioritizing response time for read-only screens, **SWR** can:

1. Immediately return a snapshot past its fresh deadline yet still inside the allowed staleness window.
2. Trigger a refresh in the background or via a bounded worker.
3. Once refresh succeeds, serve the new version to subsequent requests.
4. Once past the staleness ceiling, stop returning old copies merely to cut latency.

```mermaid
sequenceDiagram
    participant Client
    participant API as Read API
    participant Cache
    participant Source as Authoritative Source
    Client->>API: GET catalog
    API->>Cache: Read snapshot
    Cache-->>API: Past fresh TTL, within stale window
    API-->>Client: Return stale snapshot marked accordingly
    API->>Source: Refresh (bounded concurrency)
    Source-->>API: New snapshot
    API->>Cache: Write if version is newer
```

In real applications, refreshes need single-flight/per-key locks, timeouts, and queue limits to prevent **cache stampede**. If every request sees staleness and opens a DB query, caching can trigger a load spike right when the source is weak.

### 4.3. Stale-If-Error

Unlike SWR, **stale-if-error** serves old copies only when reloading fails due to permitted errors, such as transient connectivity loss. Never apply it unconditionally to:

- `404` / genuinely deleted records;
- Authorization errors or revoked permissions;
- Data found invalid or failing schema/validation;
- Finalizing money, reserving stock, or granting access where the contract requires fresh data.

A cache keeping a reference price up to 2 minutes after last successful load can temporarily serve when the catalog database errors; yet order confirmation must re-read/reconcile under an explicit price-lock protocol. Mixing both actions on one endpoint without separating policies easily leaks stale data beyond allowed bounds.

### 4.4. Hard Expiration and Fail Closed

Set a **hard ceiling** for cache-serving policies: past the threshold, old copies are never returned even if the DB fails. For sensitive actions, that ceiling may be zero or require immediate re-verification at write time.

HTTP provides directives like `Cache-Control: max-age=...`, `stale-while-revalidate=...`, and `stale-if-error=...` in supporting environments. Actual behavior also depends on clients/CDNs/proxies, and public caches must never store personal responses or permission-gated resources just because headers look convenient. For sensitive data, consider `private`, `no-store`, or user/tenant-scoped keys.

## 5. Invalidation, Versioning, and Commonly Missed Races

TTL only ensures an entry is reconsidered for refresh after some period. When business needs changes reflected earlier, systems add **invalidation** (marking cached copies invalid) or proactive post-write updates.

### 5.1. Invalidate After Commit

A common pattern when updating a product:

```text
T1: BEGIN
T1: UPDATE product SET ... version = version + 1
T1: COMMIT
T1: Emit ProductChanged event
Worker: Delete cache product:<id> or update new copy
Next request: Cache miss -> loads current version
```

**Do not emit change-publication signals before transaction commit**: the transaction might roll back, leaving the cache with data that never existed in committed source state. Conversely, if the DB update committed and the process died before sending the event, the cache may stay stale longer than intended. **Transactional outbox** or CDC links events to DB commits more reliably than post-commit API event calls lacking recovery.

Even with reliable event emission, consumers still must handle **at-least-once** delivery, duplicates, failures, and restarts. Keep TTL/periodic reconciliation as a fallback, though never cite them as strong staleness-bound proof if events can be delayed indefinitely.

### 5.2. Older Refresh Completes After Newer Refresh

Consider two tasks loading the same product:

| Time | Task A | Task B | Risk |
| --- | --- | --- | --- |
| 1 | Starts reading version 7, slow network | | |
| 2 | | Reads version 8, finishes | Cache receives version 8 |
| 3 | Finishes late with version 7, writes cache | | Cache **regresses to version 7** |

A policy **accepting only versions greater than or equal to the current version** when updating cache lowers the risk of older copies overwriting newer ones. Yet for versions to be meaningful, they must **increase monotonically for that exact data key** and never reset accidentally on delete/recreate. Comparing `updated_at` across servers with skewed clocks can also yield wrong results.

For deleted records, consider **tombstones** carrying the deletion version, or key generations (generation/epoch), so an in-flight earlier refresh cannot reinsert a deleted record into the cache. Calling `cache.remove(id)` alone is insufficient if an older load task is about to finish.

### 5.3. Version Is Ordering, Not a Wall-Clock Timer

`version = 42` tells you a state is newer than version 41 of the same object; **it does not say how long ago state 42 committed**. Versioning preserves monotonicity on cache updates and supports optimistic locking, but does not prove a replica has caught up to primary.

Conversely, a timestamp “loaded at 10:00” indicates when the cache received the copy, not that it was the latest if the source already lagged before loading.

### 5.4. Cache Keys Are Also Part of Correctness

Suppose product prices depend on tenant, region, currency, and customer tier. A key containing only `productId` could show one region's price to another—that is no longer mere staleness, it is **wrong data and potential data leakage**.

Keys must include every factor changing result semantics: e.g., `tenantId`, `locale`, `currency`, `priceListId`, `productId`, and relevant config version. Avoid caching personally authorized responses under shared keys. When permissions change, invalidation or direct permission checks must ensure stale caches do not keep granting access.

## 6. When Users Require “Read Immediately After Write”

### 6.1. Read-Your-Writes

A user updates their shipping address and sees a success message. If the next `GET` reads from an unupdated replica or cache, the old address reappears. This violates the user session's **read-your-writes** expectation.

Mitigation approaches:

- After a committed command, re-read from the authoritative write source for related queries.
- Update or invalidate that object's cache after commit with race protection.
- Carry the write's `version` or commit position; accept reads only with a version/position **no older than** what the user already saw.
- For replicas, route reads to a replica only after verifying it has applied at least up to the required commit position; otherwise route to primary or wait within a timeout.

Do not use `Thread.sleep(1000)` to “ensure the replica caught up”: lag varies with load, network, and incidents, so fixed sleeps create no guarantee.

### 6.2. Monotonic Reads

Someone views version 12, then their next request lands on another node and receives version 11. Although both versions were once committed, this is a **backward read in time** relative to the prior session experience. If the app commits to monotonic reads, server/client must retain the highest observed version watermark and never serve anything lower.

Note: versions must belong to the same meaningful ordering sequence. Do not compare independent versions from two different aggregates as if they formed a global clock.

### 6.3. Bounded Staleness Is Stronger Than a TTL

If a contract requires “never serve a version more than N seconds behind primary,” the system needs a way to **verify end-to-end lag**, such as applied log/replication progress or version metadata with reliable sourcing and timing. A TTL inside a Java process only measures a copy's age **since it was loaded**, unable to bound lag on a backend read replica.

When the bound cannot be proven, the honest answer is **freshness contract unmet**, not quietly serving data labeled “fresh.”

## 7. Java Example: Display-Only Catalog Cache

The following example uses **two thresholds**:

- `freshFor`: duration after a successful load during which cache is served without calling the repository.
- `maxSinceFetch`: maximum elapsed time since a successful load to **allow fallback when the source suffers technical errors**.

The second limit is **age since cache fill**, not proof of maximum lag relative to primary's latest state. The repository in this example represents a reliable read source for illustration; if it reads a lagging replica, another freshness mechanism is needed as analyzed above.

### 7.1. Model and Repository Interface

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Optional;

record ProductSnapshot(
        long id,
        String name,
        BigDecimal displayPrice,
        long version) {}

interface CatalogRepository {
    // Optional.empty(): product truly no longer exists or cannot
    // be served. CatalogUnavailableException: transient infrastructure error.
    Optional<ProductSnapshot> findForDisplay(long productId)
            throws CatalogUnavailableException;
}

final class CatalogUnavailableException extends RuntimeException {
    CatalogUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

record DisplayProduct(
        ProductSnapshot product,
        Instant loadedAt,
        boolean servedAsFallback) {}
```

**Important:** `servedAsFallback = false` only means this cache's stale-if-error path was not used. It does **not** mean “this price is currently the latest price on primary.” A snapshot freshly fetched from an old replica would also have `servedAsFallback = false`.

### 7.2. Cache and Fallback Bounds

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.NoSuchElementException;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public final class CatalogDisplayCache {
    private record Entry(ProductSnapshot value, Instant loadedAt) {}

    private final CatalogRepository repository;
    private final Clock clock;
    private final Duration freshFor;
    private final Duration maxSinceFetch;
    private final ConcurrentMap<Long, Entry> cache = new ConcurrentHashMap<>();

    public CatalogDisplayCache(
            CatalogRepository repository,
            Clock clock,
            Duration freshFor,
            Duration maxSinceFetch) {
        if (freshFor.isNegative() || maxSinceFetch.isNegative()
                || freshFor.compareTo(maxSinceFetch) > 0) {
            throw new IllegalArgumentException("Invalid freshness policy");
        }
        this.repository = repository;
        this.clock = clock;
        this.freshFor = freshFor;
        this.maxSinceFetch = maxSinceFetch;
    }

    public DisplayProduct findForDisplay(long productId) {
        Entry old = cache.get(productId);
        Instant now = clock.instant();
        if (old != null && ageSinceLoad(old, now).compareTo(freshFor) <= 0) {
            return new DisplayProduct(old.value(), old.loadedAt(), false);
        }

        try {
            ProductSnapshot reloaded = repository.findForDisplay(productId)
                    .orElseThrow(() -> {
                        // Do not use stale data to mask missing products.
                        cache.remove(productId);
                        return new NoSuchElementException("Product not found");
                    });
            Entry next = new Entry(reloaded, clock.instant());

            // Prevent a late-finishing refresh from overwriting a newer
            // version already present in cache.
            Entry chosen = cache.compute(productId, (id, existing) ->
                    existing != null
                    && existing.value().version() > next.value().version()
                    ? existing : next);

            // If source returns an older version, do not refresh the
            // timestamp of the old entry; still enforce cache residence limit.
            if (ageSinceLoad(chosen, clock.instant())
                    .compareTo(maxSinceFetch) > 0) {
                throw new IllegalStateException("Cached snapshot too old");
            }
            return new DisplayProduct(
                    chosen.value(), chosen.loadedAt(), chosen != next);

        } catch (CatalogUnavailableException unavailable) {
            // Only classified infrastructure errors may fall back.
            Entry fallback = cache.get(productId);
            if (fallback != null && ageSinceLoad(fallback, clock.instant())
                    .compareTo(maxSinceFetch) <= 0) {
                return new DisplayProduct(
                        fallback.value(), fallback.loadedAt(), true);
            }
            throw unavailable; // Fail if no valid fallback exists.
        }
    }

    private static Duration ageSinceLoad(Entry entry, Instant now) {
        Duration elapsed = Duration.between(entry.loadedAt(), now);
        return elapsed.isNegative() ? Duration.ZERO : elapsed;
    }
}
```

This example is **only for catalog pages**. It has intentional properties:

- Only falls back on `CatalogUnavailableException`; `Optional.empty()` from the repository is never masked with stale data.
- Reads past `freshFor` attempt a reload; on source failure, stale entries are used only within `maxSinceFetch`.
- Uses `compute` to reduce the risk of a lower-version response overwriting a higher-version cached entry.
- Results include `loadedAt` and `servedAsFallback` so API/UI can expose policy transparently without promising beyond what is proven.

**This is not yet a complete production cache.** Concurrent requests can refresh simultaneously, causing stampedes; `Clock` can shift under system time sync (a monotonic ticker is better for real in-process elapsed time); and `cache.remove()` on not-found does not stop all races with an earlier in-flight refresh. In particular, handling deletes/recreates or out-of-order events requires well-defined tombstones/versions/generations and coordinated atomic updates. Size limits, eviction, metrics, and timeouts are needed before heavy traffic deployment.

**Never plug `CatalogDisplayCache` into payment methods** merely because it has `maxSinceFetch`. Payment transactions have a different contract and must verify price, inventory, and business conditions at decision time via authoritative mechanisms.

## 8. Checkout Example: Display from Cache, Confirm in Transaction

Suppose the catalog shows a user a product at a reference price of 200,000 VND. While they enter shipping details, an admin changes the price to 220,000 VND. An unupdated cache still displays the old price. Two reasonable yet distinct contracts exist:

1. **Reference price:** merely indicative; checkout API must present the updated price for buyer confirmation before finalizing.
2. **Locked quote:** the system issues a quote with ID, amount, terms, and expiration; at confirmation it must **validate the active quote** per business rules, rather than reading an old price from cache and treating it as binding.

Neither option can be decided by `TTL`. It is a **domain rule** that must be explicitly modeled in use cases and persisted data.

### 8.1. Locking Quantity with an Atomic Update

Consider PostgreSQL with table `inventory(product_id, available)` having one row per product's stock. A conditional write:

```sql
UPDATE inventory
SET available = available - 1
WHERE product_id = 42
  AND available >= 1
RETURNING available;
```

If the statement returns **zero rows**, do not proceed to confirm the order as if stock were reserved. The transaction must roll back or return an insufficient-stock status. Two concurrent requests trying to claim the same stock row are coordinated by PostgreSQL row locks and isolation rules, not by cached display quantities.

An **illustrative** transaction flow for finalizing price and stock:

```sql
BEGIN;

-- Read current price on authoritative source within same transaction.
-- FOR SHARE prevents conflicting updates on the read product row
-- while the transaction remains open in PostgreSQL.
SELECT price, price_version
FROM product
WHERE id = 42 AND active = TRUE
FOR SHARE;
-- App checks price/quote conditions and buyer consent.
-- If unmet: ROLLBACK, do not create order.

UPDATE inventory
SET available = available - 1
WHERE product_id = 42 AND available >= 1
RETURNING available;
-- If no row returned: ROLLBACK.

-- Once both steps succeed:
-- INSERT purchase_order(..., agreed_price, price_version, ...)
-- Use the read/confirmed price, never the cached reference price.

COMMIT;
```

This is a **workflow SQL outline**, not a standalone script to execute verbatim: `SELECT`, `UPDATE`, and `INSERT` results must be checked by the application within the **same transaction**. In practice, obtain **user consent before opening the transaction**, or use an explicitly valid quote; never hold `FOR SHARE` and an open transaction while waiting for a user click or calling external payment HTTP APIs.

Pass the accepted quote/price along with a version and verify it inside the transaction. On mismatch, prompt the user to confirm the new price or follow the designed price-lock commitment. External side effects like emailing or charging cards must not be assumed to roll back with PostgreSQL; appropriate idempotency, outbox/saga, or reconciliation flows are needed.

### 8.2. Why `READ COMMITTED` Does Not Automatically Make Cache Trustworthy?

Even when a database uses `READ COMMITTED` transactions, reference data previously read from cache can still be stale. Put **invariant-protecting write conditions inside SQL/transactions**, or verify versions on write. Isolation levels do not validate the contents of an external cache.

Similarly, `REPEATABLE READ` provides a stable snapshot inside the transaction per PostgreSQL's implementation, yet that snapshot will not include commits made after snapshot start. When invariants span multiple writers and multiple related rows, you must still consider write skew, locking, constraints, or `SERIALIZABLE` with full-transaction retries.

## 9. When Systems Fail: Graceful Degradation vs. Stopping Properly

An application can **degrade gracefully**: when the catalog backend fails, keep displaying cached descriptions/images within the staleness window, while switching the “Buy Now” button to “Retry” if price/stock cannot be verified. This is intentional quality degradation **on the read path**, not accepting inconsistent writes.

### Fallback Classification by Consequence

| Scope | Can Fall Back to Stale? | Minimum Condition |
| --- | --- | --- |
| Slowly changing public content | Usually yes | Bounded window, no personal data leak |
| Forecasts, indicative statistics | Yes | Show data cutoff timestamp and missing parts |
| Prices/promotions on preview screens | Yes per policy | Label as indicative, re-verify before finalizing |
| Order management and “just saved” status | Caution required | Read-your-writes or “syncing” notice |
| Revoked permissions, roles, blocklists | Never use stale to **continue granting access** when immediate revocation is required | Authoritative permission check, fail closed |
| Money transfer, balances driving writes | Never rely solely on stale cache | DB transaction and constraint checks |
| Safety switches / emergency kill switches | Depends on safety needs; usually prefer safe defaults | Strong propagation/check mechanism and explicit failure mode |

Never use `catch (Exception e) { return cached; }` as a blanket strategy. That catch block can hide authorization failures, schema bugs, logic errors, deleted products, or expired eligibility. Specifically, **`403` or `404` differs from `503`**: fallback is permissible for certain unavailability errors, not for all adverse responses.

### Cache Stampede During Source Recovery

When many cache keys expire while the source is degraded, thousands of requests can flood the database. Common protections:

- **Single-flight refresh:** one loader per key; other requests wait or receive allowed stale data.
- **TTL jitter:** spread expiration times to avoid synchronized refreshes.
- **Backoff and circuit breaker:** avoid aggressive retries while backend is failing; bound concurrent refreshes.
- **Admission control and concurrency limits:** prioritize critical business traffic and keep the source alive.
- **Controlled warm-up:** pre-populate hot keys without opening massive concurrent queries at startup.

These policies improve **availability**; they do not replace freshness verification for actions needing strong consistency.

## 10. Controlling Consistency Across Multiple Cache Layers

A request can pass through **browser → CDN → API gateway → local JVM cache → Redis → replica → primary**. Each layer can have its own TTL and invalidation mechanism. Deleting a key in Redis does not mean browsers or CDNs dropped the old copy.

### 10.1. Define an End-to-End Contract

If the CDN allows 5 minutes of staleness, local cache 1 minute, and replicas lag 20 seconds, you cannot look only at Redis TTL and promise the whole system lags at most 1 minute. Actual behavior also depends on layer refresh timings, invalidation timing, and error policies. Multiple TTLs **do not necessarily add up linearly** in every architecture, yet every layer is a place that must be measured and controlled.

A pragmatic approach is choosing **one place to enforce business freshness** and configuring other layers never to exceed that contract; use versions/commit positions when strong proof is required. APIs can return metadata like `lastUpdated`, `sourceVersion`, and fallback status if policy allows.

### 10.2. Multi-Tenant, Personalization, and Authorization

Incomplete cache keys can be worse than staleness. For instance, contract pricing differs between tenant A and B, yet the key is only `product:42`. The copy is not merely stale—it goes to **the wrong recipient**.

Ensure cache keys, ACLs, and scopes include all distinguishing attributes. Never cache responses holding bearer tokens, PII, or sensitive content as public objects. If access was just revoked without a sufficiently strong invalidation/check mechanism, restrict or disable caching on that path.

### 10.3. Prevent Deleted Entries from Resurrecting

In systems with tombstones and events, an ordering can happen:

```text
V7: Product exists; refresh A starts.
V8: Product is deleted; DB commits and delete event emits.
Cache applies V8 tombstone.
Refresh A finishes late and tries to write V7 back.
```

If the cache adapter fails to compare version/generation or expires tombstones too early, deleted data **resurrects**. Solutions include retaining deletion markers with versions long enough, rejecting any update with a lower version, or using generation keys so stale refreshes cannot write to the active namespace.

As for eviction, eviction itself does not equal a business deletion event. After eviction, loading from a replica that has not caught up with the deletion can recreate the stale record; combine **proper read sources, versioning, and recovery procedures**, not just `cache.evict(id)`.

## 11. System Observability: Measuring the Right Kinds of Staleness

A high cache hit rate does not prove correctness; a cache can “hit” 99.9% while most data is stale relative to business needs. Monitor both **availability** and **freshness**.

| Metric Group | Examples | Question Answered |
| --- | --- | --- |
| Cache performance | Hit/miss, p50/p95/p99 latency, eviction, memory | Is the cache cutting load and latency? |
| Staleness window | Fallback response count, `loadedAt` age served, hard-limit breaches | How many requests are relying on stale exceptions? |
| Read source | Load errors, timeouts, query latency, retries, circuit breaker | Why are fallbacks happening or refreshes failing? |
| Replication lag | Replay/apply lag, commit position, source watermark | Are replicas keeping up with needed versions? |
| Invalidation | Event backlog, delivery delay, duplicate/reorder, failure/dead letter | Are updates reaching caches within SLA? |
| Monotonicity | Reads rejected due to version below seen watermark | Are backward version reads occurring? |
| Business decisions | Checkout price re-confirmations, version conflicts, stock-hold failures | How does stale cache impact UX and decisions? |

Set **SLOs per business path**, such as “99% of catalog requests use cached entries no older than 30 seconds from successful load” and “checkout never relies on cached prices to charge money.” These two SLOs mean different things. For an SLO like “never more than N seconds behind primary,” add signals capable of verifying source progress; cache load-time metrics alone do not suffice.

### When Returning Stale Copies, Should Clients Be Informed?

For reference data, responses can include `lastRefreshedAt` and `FALLBACK` status; the UI displays “Info updated at ...; price confirmed at order placement.” When showing timestamps, clarify whether it is **cache load time** or **source update time**, avoiding misleading labels like “last updated.” For sensitive access, status logs and metrics must protect personal information.

For monetary operations, using stale cache data and silently returning “success” is far worse than a catalog page briefly failing to load; never trade off those two cases via one aggregate hit rate.

## 12. Testing Freshness Budgets and Incident Scenarios

### 12.1. Testing Right at Time Boundaries

With `CatalogDisplayCache`, suppose `freshFor = 5s` and `maxSinceFetch = 20s`. Tests should use a **controllable clock** instead of `Thread.sleep`:

| Time Since Load | Source | Expected Outcome |
| --- | --- | --- |
| 0 seconds | Returns version 7 | Loads and serves version 7, `servedAsFallback=false` |
| 3 seconds | Must not be called again | Serves cache because still inside fresh window |
| 6 seconds | Throws `CatalogUnavailableException` | Serves version 7 with `servedAsFallback=true` |
| 20 seconds | Source error | May use fallback right at `<= 20s` boundary per illustrative policy |
| 21 seconds | Source error | Must not return stale copy; throws unavailable error |
| 6 seconds | Repository returns `Optional.empty()` | Never uses stale data to mask missing items |
| 6 seconds | Repository returns version 8 | Updates cache to version 8 |
| Task A version 7 finishes after B version 8 | Both succeed | Must not overwrite version 8 with version 7 |

The code uses `Clock` for test reproducibility; real implementations with tight interval requirements should consider a **monotonic clock** for in-process elapsed time. When replicas exist, also test that a freshly fetched yet lower-version snapshot **is not mistaken for the latest state**.

### 12.2. Bugs That Unit Tests Alone Cannot Catch

- **Lost invalidation events:** after DB commit, worker receives event very late or never; test TTL/hard ceiling and backlog alerts.
- **Reordered events:** `ProductChanged(version=8)` arrives before `ProductChanged(version=7)`; cache must not regress in version.
- **Delete and recreate:** a newer-version tombstone must block stale refreshes from resurrecting the object.
- **Tenant/permission switches:** cache keys never expose tenant A data to tenant B requests.
- **Replica lag:** simulate lagging replica while API just loaded cache; never treat load timestamp as proof of primary freshness.
- **Read-your-writes:** after a successful update, the next request in the session does not regress to stale data if required by contract.
- **Cache stampede:** hundreds of requests expiring together do not trigger hundreds of refresh queries for one key.
- **Prolonged source outage:** past the hard ceiling, the service returns an unverifiable status instead of serving stale indefinitely.
- **Checkout transaction:** cache shows one unit in stock yet conditional inventory update returns 0 rows; do not create a reserved order.

When integrating with PostgreSQL, use **two independent transactions/connections** to create concurrent write schedules. Ensure order status, quantity, and price save under the same contract; never treat cached returns as proof of available stock or permission.

### 12.3. Controlled Fault Injection

A test can intentionally slow the repository, disable replica reads, fake a CDC queue, or make cache refresh throw exceptions. Verify both user responses and metrics. Never break production to prove fallbacks work. In multi-node setups, test behavior when each node has a local cache and each layer has its own TTL.

## 13. Scenario Exercises

**Scenario A — Freshly loaded cache still holds stale data.** An API fetched a price from a read replica 2 milliseconds ago and cached it for 30 seconds. The replica lags 40 seconds behind primary. Can it claim the newly loaded price is “at most 2 milliseconds behind”? Why?

**Scenario B — Serving stale on connection loss.** Catalog has `freshFor=30s`, `maxSinceFetch=120s`. After 70 seconds, the backend times out. What can the product showcase page do? Can the checkout page use that cached price to charge money?

**Scenario C — Updated profile then read again.** A user successfully updates their shipping address, yet the next `GET` returns the old copy from cache. Which consistency expectation was violated, and what are two solutions?

**Scenario D — Deleting a product.** A version 20 delete event was processed, yet an earlier request loading version 19 finishes late and writes back to cache. Why is `cache.remove()` alone insufficient? State how to stop the old copy from resurrecting.

**Scenario E — Revoking permissions.** A cache still holds `ADMIN` permission for a recently revoked account. The disbursement-approval API fails when contacting the central auth check. Should it ignore the error and approve using the cached permission?

**Scenario F — Multi-layer TTLs.** CDN has `max-age=300`, Redis has 60s TTL, read replica lags 15s. Can you rely on Redis TTL alone to promise the whole system is at most 60 seconds behind?

**Scenario G — 99.9% cache hit rate.** A service boasts a very high cache hit rate, yet many users see stale inventory. Which metrics and business-decision changes are needed?

**Scenario H — Two requests claiming the last item.** Cache shows 1 unit left and both T1/T2 read it as in stock. How do you prevent both from creating successful orders?

### Suggested Answers

1. **No.** Time since cache load only measures cache residence; it excludes the 40-second lag already present at the replica. Version/commit position and a source progress contract are needed to assess actual staleness.
2. The showcase page can serve the stale copy with timestamp/warning if policy allows. **Checkout must not lock price from that cache**; it must check authoritative terms, prices, or quotes.
3. Violates **read-your-writes**. You can route post-write reads to primary or carry a version/commit watermark so only caught-up replicas/caches are used.
4. An in-flight version 19 refresh can write after the delete event; use a version 20 tombstone or generation and accept only newer-version updates, even after eviction.
5. **No.** Sensitive actions must fail closed per the authorization contract. Caching can help low-sensitivity reads, never replace authoritative checks for granting restricted actions.
6. **No.** CDN and replicas add further delay; Redis TTL does not bound end-to-end staleness. Measure/configure every layer and source progress.
7. Add stale fallback rate, cache age, replica lag/invalidation delay, refresh duration, hard-limit rejections; before reserving stock, use atomic updates/transactions rather than trusting cache.
8. Inside a transaction, run `UPDATE inventory SET available = available - 1 WHERE product_id = ? AND available >= 1 RETURNING ...`; create the order only when stock is reserved, rolling back otherwise. Use cache purely for display.

## 14. Design and Operations Checklist

- [ ] Classify **data and actions** before deciding to allow staleness; never apply one TTL to all use cases.
- [ ] Document `freshFor`, hard ceiling, stale-if-error conditions, and behavior when freshness cannot be met.
- [ ] Distinguish **cache age since load** from **staleness relative to the authoritative source**.
- [ ] Identify read sources that can lag (replicas, CDC, other caches) and how progress/version is verified.
- [ ] Never use stale data to decide price locks, stock holds, money transfers, or permission grants when the contract requires fresh checks.
- [ ] Enforce transactions, constraints, conditional updates, or versions at write time to protect invariants.
- [ ] Invalidate after commit via a reliable mechanism, monitor event queues, and handle duplicate/out-of-order events.
- [ ] Prevent older refreshes from overwriting newer ones; for deletes, use tombstones/generations with clear expiration rules.
- [ ] Ensure cache keys include tenant/user/locale/currency and any parameters affecting semantics.
- [ ] If read-your-writes or monotonic reads are required, carry version/commit watermarks or select the right read source.
- [ ] Prevent stampedes via single-flight, jitter, refresh caps, and timeouts/backoff.
- [ ] Provide meaningful timestamps/fallback statuses; never label data “latest” when only cache load time is known.
- [ ] Monitor cache hits **alongside** stale rate, fallback age, source errors, replica lag, and invalidation delay.
- [ ] Test TTL boundaries, dropped events, out-of-order updates, failover, permission revocation, and checkout races.

**Remember:** Stale data is not always a bug, yet **it is only permissible to serve when an explicit business contract accepts its consequences**. TTL tells you how long a cache has kept a copy; it never proves primary's latest state. Reserve stale caching for classified read paths, disclose its bounds, and rely on authoritative sources with transactions/constraints at critical decision points. When required freshness cannot be verified, stop the action properly rather than masking failure with a stale copy.
