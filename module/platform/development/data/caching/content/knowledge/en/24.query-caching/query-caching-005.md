# Caching Counts, Aggregates, and Derived Data

Queries like "How many paid orders are there?", "What is today's revenue?", "How many products are in this category?", "How many unique users in 7 days?", or "Top 10 best-selling products" appear across dashboards, listing pages, notifications, and reporting APIs. Many queries return not an individual entity, but a **computed result over a set of records**: counts, sums, averages, groupings, rankings, or a derived read model.

Caching those results can sharply reduce table scans, distinct computations, joins, and aggregation queries on PostgreSQL. However, **an aggregate cache hit does not prove the result is still accurate**: a single INSERT, DELETE, status transition, category move, refund, or permission change can invalidate many derived results simultaneously. Bugs are especially common when systems update counts with Redis `INCRBY`, receive duplicate events, stitch dashboard widgets from mismatched snapshots, or use approximate figures for decisions requiring strict exactness.

This lesson, **"Caching Counts, Aggregates, and Derived Data,"** belongs to the **Query Caching** chapter of the **DATA_CACHING** module. The goal is to design caches that **reduce latency and origin load** while maintaining **correctness, freshness, and capacity**—connecting cache keys, TTLs, eviction, invalidation, cache stampedes, Caffeine, Redis, and Spring Cache to practical aggregations. Topics include result classification, query key design, computation strategies, incremental updates, consistency, testing, and operational measurement.

## 1. How Do Aggregated Results Differ from Single-Record Caching?

When caching a single product:

```text
Key: productById(tenant-A, p-42)
Value: ProductCard for p-42
Related changes: usually p-42 and dependent representations
```

When caching a counter:

```text
Key: paidOrderCount(tenant-A, 2026-12-05, VND)
Value: 12,450

Any matching order that is INSERTed, DELETEd,
changes status, changes timestamp, or changes tenant
can affect the result.
```

An aggregate entry depends on **a set of objects and filter predicates**, not a single ID. Consequently:

- **High dependency fan-out:** one mutation can affect many cache keys.
- **Tiny result size, huge computation cost:** an 8-byte integer can represent millions of rows.
- **Looks plausible even when stale:** `12,450` looks completely reasonable when the origin is already `12,451`.
- **Not every aggregate supports the same delta math:** COUNT/SUM differ from MIN/MAX/DISTINCT/percentile.
- **Multiple definitions of "correct":** snapshot-exact results, bounded-error approximations, or delayed values with an explicit SLA.

**Origin records remain authoritative.** A fast-reading count in Redis does not become a transactional ledger simply because it is quick.

## 2. Classification Table for Derived Data Caching

| Data form | Example | Typical origin cost | Caching challenges |
| --- | --- | --- | --- |
| **COUNT** | Paid order count | May need filtering/indexes or scans | INSERT/DELETE/status transitions |
| **SUM** | Total `amount_minor` | Multi-row aggregation | Refunds, currency changes, amount edits |
| **AVG** | Average order value | SUM and element count | Must track denominator for incremental updates |
| **COUNT DISTINCT** | Unique buyers | Distinct hash/sort, can be expensive | One user has many orders; deleting one order may not cut count |
| **MIN/MAX** | Lowest price in category | Optimizable via indexes | Deleting current min/max requires finding the next candidate |
| **GROUP BY** | Orders by status | Multiple groups, filters | Adding/removing groups and invalidation fan-out |
| **TOP-K/ranking** | Top best-selling products | Sort/group or maintained index | Score ties, tie-breaking, late events |
| **Materialized projection** | Dashboard summary | Multi-source joins | Consistency across origin, view, and cache |
| **Approximate aggregate** | Unique users via HLL | Lower than exact in some workloads | Permitted error margin, lacks general delete support |
| **Time-bucket aggregate** | Hourly/daily revenue | Timestamp aggregation | Timezones, late events, window shifts |

Not every `COUNT(*)` query is slow: databases handle filtered counts well with proper indexes, small tables, or pre-materialized numbers. **Always measure a baseline** before adding a cache, because caches add operational, synchronization, memory, and error-handling complexity.

## 3. Four Concepts to Keep Separate

A dashboard showing "Today's revenue: 25M VND" involves at least four distinct states:

1. **Authoritative source:** the committed transactions/orders per business rules.
2. **Query definition:** which statuses count, which currency, which timezone defines "today," how refunds apply.
3. **Computed result:** `count=...`, `sumMinor=...`, `asOf=...`, `watermark=...`.
4. **Cache state:** hit/miss/expired/unavailable and result freshness deadline.

```mermaid
flowchart TD
    API[Dashboard/API request] --> AUTH[Authorization + determine tenant/scope]
    AUTH --> Q[Normalize metric, filter, and time window]
    Q --> C{Caffeine / Redis Cache}
    C -->|Fresh hit| OUT[Return aggregate with metadata]
    C -->|Miss/stale| L[Bounded origin loader]
    C -->|Unavailable| F[Bounded fallback or degraded/error]
    L --> DB[(PostgreSQL / materialized read model)]
    DB --> A[Compute snapshot aggregate]
    A --> W[Admission + TTL + version-aware put]
    W --> OUT
```

**A cache miss is not COUNT=0.** Nor is a Redis timeout a successful query returning 0. If a `SUM` field is missing due to a serializer bug, never default it to 0 and present it as accurate.

## 4. COUNT=0, SUM=0, and "No Result" Are Different

Consider this SQL:

```sql
SELECT COUNT(*) AS order_count,
       SUM(amount_minor) AS amount_sum
FROM orders
WHERE tenant_id = :tenant
  AND status = 'PAID'
  AND created_at >= :from_utc
  AND created_at < :to_utc;
```

When zero rows match, a global ungrouped SQL aggregate typically returns:

```text
COUNT(*) = 0
SUM(amount_minor) = NULL
```

Because under SQL semantics, `SUM` over an empty set returns **NULL**, while `COUNT` returns **0**. If business logic defines empty paid totals as zero, normalize explicitly:

```sql
SELECT COUNT(*) AS order_count,
       COALESCE(SUM(amount_minor), 0) AS amount_sum
FROM orders
WHERE tenant_id = :tenant
  AND status = 'PAID'
  AND created_at >= :from_utc
  AND created_at < :to_utc;
```

Here `0` is a **defined business value**, not a placeholder for a cache or DB error.

| Situation | Cache | Domain | Correct action |
| --- | --- | --- | --- |
| Redis lacks key | MISS | Count unknown | Query origin within budget |
| Redis holds `{"count":0}` | HIT | Valid count is 0 | Return 0; do not query origin just because it is 0 |
| DB returns COUNT=0 | Not yet cached | No matching rows | May cache 0 per freshness policy |
| SQL SUM returns NULL on empty set | Not yet cached | Needs business mapping | May map to 0 per contract |
| Redis/DB timeout | UNAVAILABLE/ERROR | Count undetermined | Never return 0 labeled as exact |
| `GROUP BY` query with empty groups | May return 0 rows | Group absent | Normalize per API, distinct from cache miss |

### Truthiness anti-pattern

```javascript
const count = await cache.get(key);

if (!count) {
  // Wrong: 0 is a valid value, yet falls through to DB.
  return calculateCount();
}
return count;
```

When a client returns `null` for an absent key, distinguish `count === null` from `count === 0`. Prefer an explicit `HIT/MISS/ERROR` envelope/outcome type.

## 5. `COUNT(*)` Differs from `COUNT(column)` and `COUNT(DISTINCT ...)`

Three similar-looking expressions carry different semantics:

```sql
SELECT
    COUNT(*)               AS all_rows,
    COUNT(discount_minor)  AS rows_with_nonnull_discount,
    COUNT(DISTINCT buyer_id) AS unique_buyers
FROM orders
WHERE tenant_id = :tenant_id;
```

- `COUNT(*)` counts all matching rows.
- `COUNT(discount_minor)` counts only rows where the field is **non-NULL**.
- `COUNT(DISTINCT buyer_id)` counts distinct buyer IDs, typically ignoring NULLs under standard SQL semantics.

Never reuse a single key `orderCount:tenant-A` across all three. Keys must embed **metric identity + predicate + scope + version**.

### Why is DISTINCT hard to update additively?

Suppose buyer U has three orders in the dataset:

```text
ORDER O1 -> buyer U
ORDER O2 -> buyer U
ORDER O3 -> buyer U
COUNT(DISTINCT buyer_id) = 1
```

Adding O4 for U **does not increase** unique buyers. Deleting O1 **does not decrease** the count while O2/O3 remain. Exact incremental distinct counts require **membership/reference counts** or origin recomputation; calling `INCRBY 1` on every INSERT/DELETE is wrong.

## 6. SUM, AVG, and Arithmetic Pitfalls

### SUM requires explicit types and units

```sql
SELECT COALESCE(SUM(amount_minor), 0) AS paid_total_minor
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
  AND currency = 'VND';
```

For monetary values:

- Store/aggregate **integer minor units** or exact decimals per contract.
- **Never sum VND and USD together** under one "revenue" label.
- Avoid `double` for exact financial sums.
- Guard against overflow when origins or Redis `INCRBY` use 64-bit signed integers.
- Specify how refunds, discounts, fees, taxes, and partial payments factor into each metric.

### AVG requires both sum and denominator

\[
\operatorname{AVG}(x) = \frac{\operatorname{SUM}(x)}{\operatorname{COUNT}_{non-null}(x)}
\]

To maintain averages incrementally, store:

```json
{
  "count": 4,
  "sumMinor": 850000
}
```

Then compute:

\[
\operatorname{avgMinor}=850{,}000/4=212{,}500
\]

**Never average two unweighted averages:**

```text
Group A: avg=100, count=1
Group B: avg=300, count=99

Wrong: (100+300)/2 = 200

Right: (100*1 + 300*99)/(1+99) = 298
```

When `COUNT=0`, the average is **undefined** mathematically; the API must define `null`, an explicit status, or a documented default rather than dividing by zero or mistaking it for a cache error.

### Decimals and rounding

When formatting `AVG` as currency, apply `BigDecimal` and policy-defined rounding at presentation time. Never store a rounded average and update it incrementally: rounding drift accumulates on every update.

## 7. MIN, MAX, Percentiles, and Top-K Cannot Simply "Subtract Back"

Some metrics allow simple delta math:

- `COUNT`: matching row added → +1.
- `SUM`: valid value added → +amount.
- `AVG`: adjust numerator and denominator correspondingly.

However:

| Aggregate | On INSERT | On DELETE/UPDATE |
| --- | --- | --- |
| COUNT | +1 if row matches | -1 if leaving set |
| SUM | +value | -value if old value known |
| AVG | +sum and +count | -sum and -count |
| MIN | Compare against current min | If deleting current min, must find next min |
| MAX | Compare against current max | If deleting current max, must find next max |
| COUNT DISTINCT | Check membership before incrementing | Must know if this was the last occurrence |
| PERCENTILE | Needs distribution structure or sketch | Cannot simply subtract from a cached percentile |
| TOP-K | Update score and order | May need candidates outside current top-K |

When exactness is required and delta math falls short, **recompute from origin or maintain an explicit materialized structure with valid update semantics**, instead of forcing every aggregate into a Redis counter.

## 8. Choosing the Right Derived-Data Boundary

A dashboard API might return:

```json
{
  "paidOrderCount": 12450,
  "paidTotalMinor": 3290000000,
  "activeBuyerCount": 2410,
  "asOf": "2026-12-05T03:00:00Z"
}
```

Two caching options:

**A — One key per metric**

```text
paid-count:t:A:2026-12-05
paid-total:t:A:2026-12-05
unique-buyers:t:A:2026-12-05
```

Pro: independent TTLs and updates. Con: screens can mix **count rev20 with sum rev19**, presenting an inconsistent state across snapshots.

**B — One dashboard snapshot**

```text
daily-sales-snapshot:t:A:2026-12-05
    -> {count, sum, unique, sourceRevision, asOf}
```

Pro: response is coherent from **one materialization** if queried/snapshotted properly. Con: any change can force refreshing the entire envelope, payloads grow larger, and dependency invalidation widens.

**Decide by coherence requirement.** When figures must belong to the same snapshot (e.g., `avg = sum / count`), store and read them together; for independent dashboard widgets, differing `asOf` values may be fine if labeled explicitly.

## 9. Aggregate Cache Keys Are Canonical Query Identities

An aggregate cache key must specify **the exact question asked**, not just a method name.

Daily revenue query example:

```text
Environment = prod
Tenant      = tenant-A
Metric      = paidOrderSummary
Version     = v4
Timezone    = Asia/Ho_Chi_Minh
Local date  = 2026-12-05
Currency    = VND
Status      = PAID
Scope       = authorized merchant group G
```

Illustrative key:

```text
sales:prod:paidSummary:v4:t:tenant-A:
    d:2026-12-05:tz:Asia_Ho_Chi_Minh:
    cur:VND:scope:g-7
```

Line breaks are illustrative; **actual Redis keys should be single strings**. Encode/escape components containing delimiters so two distinct queries never collide onto the same key.

### Frequently forgotten dimensions

- Tenant/merchant/authorization scope.
- Query name + **metric formula version**.
- Status set, e.g., `PAID` vs. `PAID,PARTIALLY_REFUNDED`.
- Categories, tags, filters, search terms.
- Timezone, time range, granularity (hour/day/month).
- Currency, tax/refund rules.
- Inclusion or exclusion of soft-deleted records.
- Pagination/sorting when caching grouped lists.
- Origin/read-model version when schema semantics change.

**Never use raw SQL containing literal user input as a cache key** when you can canonicalize structured parameters and hash stably, preventing oversized keys and PII/log leakage.

## 10. Normalizing Filters to Avoid Pointless Cache Fragmentation

Two calls:

```text
status IN ("PAID", "SHIPPED")
status IN ("SHIPPED", "PAID")
```

mean the same thing if the filter is a **set**. Using raw input order creates two cache entries and doubles origin loads.

Normalization rules:

1. Normalize case/Unicode only **when the domain permits**.
2. Sort and deduplicate set filters when order is meaningless.
3. Distinguish absent vs. empty values if business semantics differ.
4. Convert local date + timezone into explicit UTC intervals.
5. Use canonical representations with stable delimiters/escaping.
6. Version both canonicalization and metric algorithms when semantics change.
7. Hash long query params while keeping safe non-sensitive metadata for collision debugging.

```text
canonical = {
  tenant: "tenant-A",
  metric: "paidSummary",
  statuses: ["PAID", "SHIPPED"],
  fromUtc: "...",
  toUtcExclusive: "...",
  currency: "VND",
  metricVersion: 4
}

cacheKey = "sales:prod:v4:" + stableHash(canonical)
```

Hashing keys keeps them compact, without replacing **tenant/authorization isolation** or proper collision resistance. Never use process-unstable hashes like Java's `Object.hashCode()` for cross-JVM Redis keys.

## 11. Time Windows: "Today" in Which Timezone?

"Today" is ambiguous without a timezone. For a user in Vietnam:

```text
Local date: 2026-12-05
Timezone: Asia/Ho_Chi_Minh
From: 2026-12-05T00:00:00+07:00
To:   2026-12-06T00:00:00+07:00
```

In UTC:

```text
fromUtc = 2026-12-04T17:00:00Z
toUtc   = 2026-12-05T17:00:00Z (exclusive)
```

Use a **half-open interval**:

\[
[fromUtc,toUtc)
\]

SQL:

```sql
WHERE created_at >= :from_utc
  AND created_at < :to_utc
```

This avoids double-counting midnight boundaries and fragile `23:59:59.999` hacks that fail across precisions and timezones.

### Timezones with DST

Never assume every local calendar day is 24 hours. In DST timezones, a day can span 23 or 25 hours. Convert **both local midnights** to UTC using the real timezone rather than blindly adding 86,400 seconds.

**Keys must separate timezone or normalized UTC windows.** Two users querying the same local calendar date in different timezones can match different orders.

## 12. Fixed Windows vs. Rolling Windows Differ in Cacheability

### Fixed window

```text
PAID orders on 2026-12-04 in Asia/Ho_Chi_Minh
```

Once the day ends and late events settle, the result becomes **stable**, allowing longer TTLs or immutable snapshots if business permits.

### Rolling window

```text
PAID orders in the past 24 hours
```

The dataset changes **even with zero mutations**, because older orders age out of the window. If the key is just:

```text
paidCount:last24h:tenant-A
```

with a 1-hour TTL, the cached count drifts as rows age past 24h despite zero INSERT/UPDATE/DELETE activity.

### Practical options

- Cache by **buckets** (minute/hour) and aggregate bounded buckets.
- Include an `asOf` or rounded anchor in the key, e.g., `anchor=2026-12-05T03:00Z`.
- Use short TTLs matching how quickly entries enter/exit the window.
- Use read models updated as event-time watermarks advance.
- Handle late events, time corrections, and retractions explicitly.

**TTLs do not fix broken window definitions.** Specify anchors and snapshot policies, especially when events arrive late.

## 13. Event Time, Processing Time, and Late Events

An order placed at 23:59 whose payment event arrives at 00:02 the next day:

```text
order.created_at      = 23:59
payment.completed_at  = 00:01
event.processed_at    = 00:02
```

"Yesterday's revenue" differs depending on whether you group by:

- **Order creation time**.
- **Payment completed time**.
- **Event processing time**.
- **Settlement date** per business rules.

Never pick a timestamp column arbitrarily for daily caching. A late event can mutate an **already-closed bucket**, meaning `pastDaySummary` can still require invalidation.

### Watermarks do not guarantee all sources are complete

In event streaming, a watermark signals **processing progress up to an event-time boundary** per contract. It helps decide when a bucket is stable enough, provided you understand how late events can arrive, whether replays/corrections happen, and how trustworthy the emitted watermark is.

A dashboard should display:

```json
{
  "localDate": "2026-12-05",
  "count": 12450,
  "asOf": "2026-12-05T03:00:00Z",
  "completeness": "PROVISIONAL"
}
```

Once settlement completes, status can transition to `FINAL` via business workflow—not merely because a Redis key's TTL remained intact.

## 14. Defining Correctness: Exact, Bounded-Stale, or Approximate?

| Commitment level | Example use case | What must be disclosed |
| --- | --- | --- |
| **Exact at transaction/snapshot** | Balances, ledger totals, remaining sellable quota | Origin snapshot, transaction isolation, invariants |
| **Exact as-of watermark** | Post-ETL/materialization dashboard | `asOf`/watermark, update latency |
| **Bounded-stale exact value** | Pending-order badge | Max staleness bound and invalidation |
| **Approximate** | Unique visitors, trending tops | Error margin/method, update timestamp |
| **Best-effort** | Non-critical homepage stats | Possible drift and refresh cadence |

**An aggregate can be exact as of time T yet stale at T+10s.** Report "calculation exactness" separately from "origin data freshness."

Never rely on an eventually consistent, lagging Redis counter to decide:

- Last remaining tickets/inventory to sell.
- Account balances or credit limits.
- Auditable payout eligibility.
- Financial settlement figures.
- Strict authorization/rate-limit thresholds.

For those decisions, verify at the **authoritative source/transaction**; caches may support UI display or estimates, never replace transactions.

## 15. Strategy A: Cache-Aside Over Whole Aggregate Results

Often the simplest starting point:

```text
read summary(query):
    authorize(query.scope)
    normalized = normalize(query)
    key = cacheKey(normalized)

    cacheRead = cache.get(key)
    if HIT and withinHardDeadline:
        return value

    if MISS:
        result = repository.aggregate(normalized)
        cache.put(key, result, TTL)
        return result

    if UNAVAILABLE:
        return boundedFallbackOrError()
```

Pros:

- Straightforward with Caffeine/Redis/Spring Cache.
- Clear semantics: each load runs **one valid origin query**.
- No delta logic needed on every mutation.
- Easy to compare against baseline SQL and outputs.

Cons:

- Hot aggregates risk stampedes on expiry.
- Dependency-based invalidation can get complex.
- Recomputing an expensive query for a tiny mutation wastes resources.
- Many query/filter variants lead to high key cardinality and low hit rates.

**Use cache-aside when reuse is high, origin cost is significant, and freshness maps cleanly to TTL/invalidation.** Do not assume it fits every dashboard by default.

## 16. Illustrative SQL: Computing Multiple Metrics in One Snapshot Query

Example aggregate scoped by tenant/time window/currency:

```sql
SELECT
    COUNT(*) AS paid_order_count,
    COALESCE(SUM(total_minor), 0) AS paid_total_minor,
    COUNT(DISTINCT buyer_id) AS unique_buyers
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
  AND currency = :currency
  AND paid_at >= :from_utc
  AND paid_at < :to_utc;
```

Benefit: all three metrics in **a single SQL statement** share one read snapshot under database isolation semantics, avoiding querying COUNT and SUM at different instants.

If the dashboard also joins payments/refunds/categories, verify:

- Does a 1:N join **duplicate rows** and inflate COUNT/SUM?
- Does `SUM(total_minor)` reflect refunded amounts properly?
- Does `COUNT(DISTINCT buyer_id)` exclude NULLs as intended?
- Are soft-deleted or rolled-back rows handled?
- Is `paid_at` compared against the right timezone/window?
- Could an order with multiple payments be double-counted?

**Never mask a broken aggregate SQL query with a cache.** Caching only serves wrong numbers faster and longer.

### Example of double counting via join

```sql
-- ERROR-PRONE if one order has multiple payment rows:
SELECT SUM(o.total_minor)
FROM orders o
JOIN payments p ON p.order_id = o.id
WHERE p.status = 'SUCCESS';
```

If an order has two successful payments (e.g., partial payments), the order row duplicates across the join, doubling `o.total_minor`. Pre-aggregate at the proper granularity or aggregate the payment facts directly.

## 17. Envelopes for Derived Results

A cached payload with metadata:

```json
{
  "schemaVersion": 4,
  "metric": "paidOrderSummary",
  "queryVersion": 3,
  "scope": {
    "tenant": "tenant-A",
    "currency": "VND",
    "fromUtc": "2026-12-04T17:00:00Z",
    "toUtcExclusive": "2026-12-05T17:00:00Z"
  },
  "consistency": {
    "kind": "EXACT_AS_OF",
    "sourceWatermark": "projection-tenant-A-1842",
    "asOf": "2026-12-05T03:00:00Z",
    "hardExpiresAt": "2026-12-05T03:00:30Z"
  },
  "value": {
    "paidOrderCount": 0,
    "paidTotalMinor": 0,
    "uniqueBuyers": 0
  }
}
```

`sourceWatermark` is an **example identifier** from a pipeline/materialized model, not a built-in PostgreSQL marker across schemas. Mark `EXACT_AS_OF` only when the pipeline/origin genuinely guarantees snapshot coherence up to that watermark.

### What never to do

- Stamp `asOf=now()` when the value was actually copied from Redis 20 seconds ago.
- Copy from L2 to L1 and reset `hardExpiresAt` to a fresh 60 seconds.
- Stamp `sourceRevision=order.revision` from one individual order onto a COUNT over **millions of orders** as if it were the aggregate version.
- Serve tenant A's envelope to tenant B.
- Combine metrics from mismatched snapshots under a fake shared `asOf`.

**Aggregate revisions must represent the relevant dataset/read model**, not an arbitrary single record's version.

## 18. Spring Cache: Caching a Snapshot Aggregate

Use `@Cacheable` on a snapshot reader whose parameters **are already normalized and authorized**.

```java
import java.time.Instant;
import java.util.UUID;

record SalesQuery(
    UUID tenantId,
    Instant fromUtc,
    Instant toUtcExclusive,
    String currency,
    int metricVersion
) {}

record SalesSummary(
    long paidOrderCount,
    java.math.BigInteger paidTotalMinor,
    long uniqueBuyers,
    Instant asOf
) {}

@Service
class CachedSalesSummaryReader {
    private final SalesSummaryRepository repository;

    CachedSalesSummaryReader(SalesSummaryRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheManager = "redisCacheManager",
        cacheNames = "salesSummaryV4",
        key = "#p0.tenantId().toString() + ':'"
            + " + #p0.fromUtc().toString() + ':'"
            + " + #p0.toUtcExclusive().toString() + ':'"
            + " + #p0.currency() + ':'"
            + " + #p0.metricVersion()",
        sync = true
    )
    public SalesSummary read(SalesQuery query) {
        return repository.aggregate(query);
    }
}
```

This is an **illustrative skeleton** needing appropriate beans, repository, serializer, and Spring imports. `sync=true` must be **tested against the specific `RedisCache` provider**; it does not provide distributed single-flight. The Java syntax above concatenates string literals into one SpEL expression for `key`.

### Requirements beyond annotations

- Authorization and validation live in a **façade executed prior to the cache interceptor**.
- Cache keys never drop tenant, time window, or currency.
- TTL/serializers belong in `RedisCacheManager`/provider config.
- Empty count `0` is still cached.
- Post-DB-commit invalidation is designed separately.
- `@Cacheable` **skips the method body** on hits, so never hide mandatory security checks inside it.
- `sync=true` cannot be combined with `unless` per Spring Cache operational limits.

**Two Caffeine/Redis `CacheManager`s do not automatically form L1→L2.** Tiered lookup requires explicit adapters/orchestration honoring hard deadlines.

## 19. Caffeine and Redis Providers Have Different Strengths

| Criterion | Caffeine L1 | Redis L2 |
| --- | --- | --- |
| Scope | Within one JVM | Shared across JVMs |
| Hit latency | Usually low, zero network round trip | Network + serialization cost |
| Capacity | Per-JVM heap budget / GC | Redis RAM/network per node/shard |
| Copies of same aggregate | Up to one entry per JVM | One shared logical key |
| TTL/eviction | `expireAfterWrite`/`maximumSize`/`weight` | Redis TTL/`maxmemory` policy |
| Stampede | Per-key single-flight within JVM | Shared hit after put; cross-JVM cold misses still overlap |
| Invalidation | Deleting in one JVM leaves others untouched | Deleting L2 does not clear Caffeine L1 |
| Failover | Restarts/cold caches | Redis/network/Cluster/replication |
| Consistency | Not tied to DB commits | Not tied to DB commits |

A tiny, heavily polled aggregate count may suit Caffeine well. A dashboard snapshot shared across 40 JVMs may benefit from Redis. However, **adding cache tiers multiplies the number of copies needing freshness management**, especially for fast-changing data.

## 20. TTLs: Aggregated Data Has Varying Lifetimes

| Metric | Example volatility | Policy direction |
| --- | --- | --- |
| Closed-day totals | Very low barring corrections | Long TTL or versioned snapshot |
| Current-day totals | Continuously rising/falling | Short TTL, event invalidation, or incremental |
| Pending-order badge | Frequent changes, user-visible | Short bounded-stale |
| Approximate unique visitors | High increment rate | Bucket/sketch with explicit error/freshness |
| Daily top products | Shifts with traffic | Cadenced snapshot refresh |
| Final checkout/settlement totals | Strict exactness required | Read/verify at origin, not cache-only |

**No universal TTL fits all aggregates.** Balance freshness SLOs against query cost, hit ratio, and DB budgets.

### TTL with jitter

If 100,000 aggregate keys populate at 00:00 with an exact 60-second TTL, they expire **together**, triggering a recomputation burst. Add physical TTL jitter within an acceptable window or stagger refreshes, while **never exceeding the hard freshness deadline**.

For example:

```text
hardExpiresAt = observedAt + 30s (business)
physicalExpiry = min(hardExpiresAt, baseTTL +/- jitter)
```

If jitter expires early, misses rise slightly without breaking freshness. If jitter pushes past the hard deadline, readers must **check `hardExpiresAt` before serving**.

## 21. Which Aggregates Does a Single Mutation Affect?

Suppose order `O-42` changes:

```text
tenant=A, category=shoes, currency=VND
old status=PENDING, old amount=250000
new status=PAID, new amount=250000
```

Potentially affected keys:

```text
paidCount:t:A:today
paidSum:t:A:today:VND
paidCount:t:A:category:shoes:today
paidSum:t:A:category:shoes:today:VND
statusBreakdown:t:A:today
buyerUnique:t:A:today
topProduct:t:A:today
merchantOverview:t:A:week
...
```

**One row change can touch many derived keys**, and one derived key can depend on many row changes. Thus, putting `@CacheEvict(key="#orderId")` on an entity cache will never keep dashboard metrics current.

### Dependency graph

```mermaid
flowchart LR
    O[Order status/amount mutation] --> C1[paidCount daily]
    O --> C2[paidSum daily]
    O --> C3[category breakdown]
    O --> C4[buyer distinct]
    O --> C5[merchant weekly]
    O --> C6[dashboard snapshot]
    C1 --> H[HTTP/API response]
    C2 --> H
    C3 --> H
    C4 --> H
    C5 --> H
    C6 --> H
```

Invalidation design must know **which predicates changed**, including both old and new states. If an order moves from category `shoes` to `bags`, invalidate/update **both categories**.

## 22. Strategy B: Invalidate Then Recompute

Often easier to keep semantically accurate than incremental counters:

```text
Writer:
    BEGIN DB transaction
    UPDATE/INSERT/DELETE order
    COMMIT
    publish reliable change event

Consumer:
    Determine affected aggregate scopes
    DEL affected cache keys (or bump generation)

Reader:
    Cache MISS
    Query origin to recompute at snapshot
    Put new value if not superseded
```

Pros:

- Avoids reimplementing add/subtract logic for every metric.
- Anchors strictly to origin SQL for exact recomputation.
- Suits COUNT DISTINCT, MIN/MAX, and complex top-K when query cost is acceptable.

Cons:

- Large mutation fan-out.
- Readers risk cache stampedes right after `DEL`.
- Late/lost events leave caches stale.
- Stale readers can **re-insert old results after invalidation**.
- Dynamic derived query keys may not all be enumerable for `DEL`.

When fan-out grows hard to control, consider **generation-based namespaces** or materialized read models/aggregates rather than wildcard-scanning and deleting keys on production Redis.

## 23. Invalidation Must Inspect Both Before and After States

For example, an order transitions `PAID → REFUNDED`:

| Aggregate | Correct delta when counting PAID only |
| --- | --- |
| `paidOrderCount` | `-1` |
| `paidTotalMinor` | `-oldPaidAmountMinor` |
| `refundedOrderCount` | `+1` |
| `refundedTotalMinor` | `+refundAmountMinor` if contract defines so |
| `merchantStatusBreakdown` | One status decreases, another increases |
| `buyerDistinctPaid` | Decreases **only if the buyer has no other PAID orders** |

An event carrying only:

```json
{"orderId":"O-42","newStatus":"REFUNDED"}
```

may **lack enough information** to update multiple aggregates accurately, especially if the consumer lacks previous state. Include needed old/new fields in change events, or let consumers read the origin/versioned projection to reconstruct transitions safely.

### UPDATE amount and category

If amount changes from 250,000 to 300,000 within the same currency/status:

\[
\Delta\text{SUM}=300{,}000-250{,}000=+50{,}000
\]

If currency changes VND → USD, **never add a cross-currency delta of 50,000**; subtract the old amount from the VND bucket and add the new amount to the USD bucket per matching definitions.

If an order's timestamp shifts from yesterday to today, update **both time buckets**, not just the new one.

## 24. Strategy C: Incremental Counter/Aggregate Updates

For metrics with simple delta rules, you can maintain:

```text
paid_count[t,day]
paid_sum_minor[t,day,currency]
status_count[t,day,status]
```

Instead of scanning tables on cache misses, consumers update on source events:

```text
INSERT PAID order:
    paid_count += 1
    paid_sum   += amount_minor

DELETE PAID order:
    paid_count -= 1
    paid_sum   -= amount_minor

UPDATE PAID order amount old->new:
    paid_sum   += (new-old)
```

Pros: O(1) or tiny per-event cost for simple aggregates, keeping dashboard queries lightweight.

Major risks:

- **At-least-once** events can be processed multiple times.
- Out-of-order events corrupt deltas without version tracking.
- Lost events cause persistent drift.
- Redis counter eviction/expiry strips the baseline from subsequent `INCRBY` calls.
- Replays/backfills double-apply without deduplication.
- Redis failovers can lose un-replicated writes.
- Multi-key/multi-slot aggregates require cross-shard consistency handling.

**Never turn Redis increments into an authoritative ledger.** Exact financial aggregates usually require a DB-maintained summary/materialized table updated transactionally with reconciliation, using Redis to cache snapshots for reads.

## 25. Redis `INCRBY`: Atomic per Key, Yet Not Enough for Correctness

```redis
SET "sales-count:{t-A:2026-12-05}:paid" "1250" EX 60

INCRBY "sales-count:{t-A:2026-12-05}:paid" 1

GET "sales-count:{t-A:2026-12-05}:paid"
```

`INCRBY` is an atomic Redis command on a valid integer String key, yet **atomic increment** does not equal **idempotent business event**.

Suppose event `OrderPaid(O-42)` arrives twice at a consumer:

```text
T0 count = 1250
T1 consumer processes event -> INCRBY 1 -> 1251
T2 consumer crashes before ack
T3 broker redelivers same event -> INCRBY 1 -> 1252

Origin only has one PAID order
Cache count incremented twice
```

A consumer behaving completely properly under at-least-once broker semantics still double-counts if it increments naively.

### Plus the TTL problem

`INCRBY` on a **non-existent** key initializes from 0 before adding the delta—catastrophic if the DB baseline is 1,250. When a key expires or is evicted, never assume counts should restart from 0.

On keys with an existing TTL, `INCRBY` preserves expiry; if the key just disappeared, the recreated key may lack the policy TTL altogether. **Never substitute increments for authoritative snapshot initialization** without verification guards.

## 26. Atomic Event Deduplication and Delta Updates in One Slot

An illustrative Redis Lua pattern: increment only if **the counter is already initialized** and the event has not been marked processed.

```lua
-- KEYS[1] = initialized counter (Redis String integer)
-- KEYS[2] = dedup marker for event id
-- ARGV[1] = signed integer delta
-- ARGV[2] = marker TTL milliseconds, >0
--
-- Both keys must share a hash slot in Redis Cluster.

if redis.call('EXISTS', KEYS[1]) == 0 then
    return { -2, 0 } -- missing baseline: must rebuild / do not increment
end

if redis.call('EXISTS', KEYS[2]) == 1 then
    return { 0, redis.call('GET', KEYS[1]) } -- duplicate
end

local delta = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])

if not delta or not ttl or ttl <= 0 then
    return redis.error_reply('INVALID_DELTA_OR_TTL')
end

local after = redis.call('INCRBY', KEYS[1], ARGV[1])
redis.call('SET', KEYS[2], '1', 'PX', ARGV[2])
return { 1, after }
```

Example co-slotted keys:

```text
sales:{t-A:day-2026-12-05}:paid-count
sales:{t-A:day-2026-12-05}:event:evt-8394
```

This pattern illustrates **dedup check + increment + marker inside one single-slot atomic call**, not a production algorithm guaranteeing exactness.

### Missing prerequisites in the illustration

- **Counter baselines must come from an origin snapshot** pinned to an event-stream position; never replay events already reflected in the baseline.
- Marker TTL must span the **actual replay/duplicate window**; expiry allows double application.
- **Out-of-order** events still corrupt results despite unique IDs; requires per-aggregate/per-entity versioning or ordered streams.
- Putting many event markers under the same hash tag increases slot cardinality/hot-spot pressure and memory.
- If the counter evicts while markers remain, you need a rebuild/reconcile workflow.
- Redis failovers can drop counters/markers out of sync with consumer progress.
- Signed deltas and 64-bit Redis integers have bounds; validate overflow/format.
- Lua returns status codes; clients must handle outcomes, exceptions, and retries properly.

For **exact, auditable** metrics, stronger options include maintaining **DB aggregate tables in-transaction** and caching them in Redis, or formal stream pipelines with recovery, replay, and reconciliation.

## 27. Idempotency Does Not Replace Event Ordering and Correction

Suppose an order goes through versions:

```text
rev5: PENDING
rev6: PAID amount 250000
rev7: REFUNDED amount 250000
```

If the consumer receives rev7 before rev6:

```text
Apply rev7: -1 paid_count
Apply rev6: +1 paid_count
Final count may remain +1, contradicting REFUNDED state.
```

Deduplicating by event ID only guarantees we never process **the same ID twice**, not that **revisions apply in the right order**.

Options:

1. **Per-entity ordered partitions** in the broker with gap detection.
2. **Revision guards:** accept transitions only from the currently materialized revision per contract.
3. **Rebuild from origin** when gaps/out-of-order states cannot be safely resolved.
4. **Switch from deltas to snapshots:** events trigger aggregate invalidation and readers recompute.
5. **Outbox/CDC** for post-commit events and replayability.
6. **Periodic reconciliation** comparing materialized counts against authoritative queries.

**No single solution fits all pipelines.** This complexity explains why short-TTL cache-aside recomputation often beats seemingly simple incremental counters.

## 28. Transactional Outbox and CDC for Aggregate Caches

Instead of writing DB and Redis in one code path and hoping both always succeed together:

```text
BEGIN
UPDATE orders ...
INSERT outbox(event_id, tenant, old/new state, source_revision)
COMMIT

Outbox publisher / CDC
    -> Event consumer
    -> invalidate / update aggregate projection
    -> ACK after processing per contract
```

Pros:

- Events tie reliably to DB commits under the outbox pattern.
- Supports retries/replays when Redis/consumers are temporarily unavailable.
- Easier lag tracking and reconciliation.
- Supports per-aggregate generations or idempotency markers.

However, outbox **does not automatically deliver end-to-end exactly-once**:

- Publishers can emit duplicates.
- Consumers can apply updates then crash before ACK.
- Events can lag or reorder across partitions/keys.
- Redis invalidations/updates can still be lost on failover.
- Aggregate snapshots and CDC offsets must align to prevent gaps or double counts.

**Cache update events are part of the consistency pipeline.** Do not monitor broker liveness alone; measure **DB commit → aggregate result visible** latency.

## 29. Version Floor for Aggregates: Which Revision Is Right?

When caching one product, `product.revision` fits that product's value. For `paidOrderCount(tenant,day)`, dependencies span **millions of orders**. One individual order's revision does not represent the entire count.

Viable revision models:

- **Projection generation per tenant/day/metric**, bumped on affecting mutations.
- **Commit sequence / CDC watermark** matching a materialized source state.
- **Revision on a DB-maintained summary row**, incremented atomically whenever the aggregate changes.
- **Version-addressed immutable snapshots** per accounting period.

Example:

```json
{
  "metric": "paidOrderSummary",
  "queryVersion": 4,
  "sourceWatermark": "tenant-A-sales-1842",
  "count": 1250,
  "sumMinor": 500000000,
  "asOf": "2026-12-05T03:00:00Z"
}
```

When watermarks/generations increase monotonically **for that exact scope**, the cache adapter can reject candidates lower than the known floor.

### Stale fill after DEL

```mermaid
sequenceDiagram
    participant R as Old reader
    participant DB as PostgreSQL
    participant W as Writer
    participant C as Redis cache
    R->>DB: COUNT PAID at generation=17
    DB-->>R: count=1250, gen17
    W->>DB: COMMIT PAID order, gen18
    W->>C: DEL summary key
    R->>C: PUT count=1250, gen17 after DEL
    Note over C: Old entry resurrects without a floor
```

Once a cache key is deleted, comparing solely against the **currently stored** value cannot know gen18 already occurred. When consistency requires it, maintain a version floor/generation that **survives DEL**, or re-check the origin.

Remember that **the cache floor itself can be lost** on Redis eviction/failover. For strict invariants, the authoritative source must hold the revision and requests must verify it.

## 30. Generation-Based Invalidation for High-Variant Aggregate Queries

Suppose a category accumulates tens of thousands of filter/page/sort keys:

```text
categoryCount:t:A:c:shoes:filter=...
categoryCount:t:A:c:shoes:currency=...
categoryStats:t:A:c:shoes:sort=...
...
```

Running `SCAN` + `DEL` across patterns on every category change burns Redis CPU/network and opens races.

An alternative:

```text
generation key:
    agg-gen:t:A:category:shoes -> 1842

result cache key:
    agg:t:A:category:shoes:g:1842:q:<query-hash>
```

On mutation:

```text
COMMIT source change
-> bump generation 1843 via reliable pipeline

Subsequent reads:
    GET generation -> 1843
    -> ignore cache key g:1842
    -> load & cache key g:1843
```

### Trade-offs

- Old-generation entries stop being read yet occupy RAM until TTL/eviction.
- If the generation key is lost/reset to an earlier value, stale entries can resurrect.
- Local L1 caches may hold old generations; verify scope and freshness.
- Bumping generation pre-commit causes stale fills if readers query uncommitted DB state.
- Late post-commit bumps widen the staleness window.
- Every read must look up the generation, adding coordination/lookups.
- Never generate versions from `System.currentTimeMillis()` across unsynchronized JVMs.

**Generation-based keys avoid invalidation fan-out**, without replacing reliable events, authoritative versions, and TTL budgets.

## 31. Time-Bucket Materialization and Late Corrections

A read model can maintain hourly/daily aggregates:

```text
sales_bucket(
    tenant_id,
    bucket_start_utc,
    currency,
    paid_count,
    paid_total_minor,
    projection_revision,
    updated_at
)
```

A 7-day revenue API reads at most 7 daily rows instead of scanning millions of orders. Caffeine/Redis then caches only the **response snapshot** for an appropriate TTL.

Pros:

- Fast origin queries with explicit revisions.
- Easy to recompute just the bucket hit by a late event.
- Materialized rows can be updated inside DB transactions.
- Redis outages fall back to a **cheap read model** instead of full scans.
- Simple to audit and reconcile.

Still, define clearly:

- Which timestamp defines the bucket.
- How late and duplicate events are handled.
- Which bucket a refund modifies.
- Whether post-finalization corrections reopen closed periods.
- Whether hourly→daily rollups avoid double counting.
- Whether dashboards stay coherent if buckets have different revisions.

**Materialized views / aggregate tables are not automatically correct** if their update pipeline has bugs. They require the same testing and auditing as caches, while offering a durable foundation for long-lived exact computations.

## 32. Exact Distinct vs. Approximate HyperLogLog

Some workloads only need estimated unique visitors with a disclosed error tolerance. Redis supports **HyperLogLog** via commands such as:

```redis
PFADD "visitors:{t-A:2026-12-05}:hll" "user-1"
PFADD "visitors:{t-A:2026-12-05}:hll" "user-2"
PFADD "visitors:{t-A:2026-12-05}:hll" "user-1"

PFCOUNT "visitors:{t-A:2026-12-05}:hll"
```

Repeated appearances of the same user do not inflate the estimate as event counting would; HLL by design **estimates cardinality** rather than storing a traversable set like `SMEMBERS`.

### Limitations to disclose

- `PFCOUNT` is **approximate**; never use it for exact billing or audits.
- Standard HLL does not support **exact deletion of one user** after DELETEs/corrections.
- Apply privacy and retention policies; even without listing members like a Set, identifiers fed into the estimator still need protection.
- Merging HLLs across buckets must obey proper union semantics.
- Bucket keys, hard deadlines, and late events still need explicit design.
- Redis HLL differs from exact SQL `COUNT(DISTINCT ...)`; label APIs/metrics with **approximation type**.

If users have "right to erasure," analyze how deletions impact sketches and rebuilds; never pitch HLL as supporting arbitrary decrements.

## 33. Rankings and Top-K with Redis Sorted Sets

Redis Sorted Sets can back a leaderboard cache/read model:

```redis
ZINCRBY "topProducts:{t-A:2026-12-05}:score" 1 "p-42"

ZREVRANGE "topProducts:{t-A:2026-12-05}:score" 0 9 WITHSCORES
```

Idea: update scores from sales events and read top 10 efficiently. However:

- Duplicate events double-increment scores.
- Refunds/DELETEs must decrement accurately.
- Hidden/deleted products must be removed or filtered safely.
- Tie-breaking and sort semantics must be defined.
- Late events alter rankings for already-displayed periods.
- Redis eviction/expiry drops scores without reconstruction.
- Large leaderboards consume substantial memory; top-K caching does not eliminate origin cardinality.
- Multi-category/tenant sales may require updating multiple sorted sets per product sale.

**Never treat a ZSET as the authoritative sales ledger.** Use it as a near-real-time read model rebuildable from authoritative summary tables, with disclosed watermarks and freshness.

## 34. Why Can Tiny Results Still Create Giant Caches?

A `count=42` value is only a few bytes, yet **query variants** can explode.

Suppose:

```text
100 tenants
100 categories
7 time windows
3 status groups
200 bytes/entry assuming minimal payload + key
```

Key count:

\[
100\times100\times7\times3=210{,}000
\]

Estimated payload + key bytes:

\[
210{,}000\times200=42{,}000{,}000\text{ bytes}
\approx40.05\text{ MiB}
\]

This excludes Redis object metadata, allocator fragmentation, expiry metadata, replication, Caffeine references, and JVM overhead. Across **20 JVMs** each holding the full logical working set:

\[
20\times40.05\approx801\text{ MiB}
\]

This is a **theoretical estimate**. In reality each JVM holds its own hot subset, per-entry overhead can far exceed 200 bytes, Redis Cluster shards across nodes, and replicas multiply copies.

### Controlling cardinality

- Allowlist cacheable metric dimensions.
- Bucket time ranges instead of caching arbitrary `from/to` timestamps.
- Avoid caching one-off queries.
- Cap filter combinations and page cardinality.
- Use short TTLs for one-offs; admit based on reuse.
- Enforce `maximumSize`/`maximumWeight` on Caffeine and `maxmemory` policies on Redis.
- Version and cap lengths of query fingerprints.
- Never let users submit arbitrary filters creating unbounded keys.

**Saving origin cost with caching backfires if key explosion evicts hot entries and degrades the entire system.**

## 35. Cache Stampedes on Expensive Aggregates

An aggregate query takes **400 ms** and arrives at 3,000 calls/second. Upon expiry, requests arriving while a single loader executes:

\[
3{,}000\times0.4=1{,}200\text{ requests}
\]

If 12 JVMs miss simultaneously, **local Caffeine single-flight** ideally reduces this to ~12 origin loads per wave, not one load cluster-wide.

Mitigations:

1. **Per-key single-flight** inside each JVM (Caffeine `get(key,loader)` / `LoadingCache`).
2. **Redis L2** shares loaded snapshots; does not automatically coalesce cold misses cluster-wide.
3. **Distributed coordination** when query costs are extreme and concurrency must be tightly capped.
4. **Bounded origin loader permits** to stay within DB pool/CPU limits.
5. **Refresh-ahead** or stale-while-revalidate when a freshness budget exists.
6. **TTL jitter** so keys do not expire en masse.
7. **Precompute/materialize** instead of running expensive scans on every miss.

### Never guard all keys with one global mutex

If a tenant has 1,000 independent aggregate queries, a global lock forces every request to serialize behind 400 ms loads. **Per-key** single-flight paired with global load budgets avoids serializing the entire read path.

### Followers are not free

1,200 followers awaiting one loader still tie up futures, threads, network sockets, and request contexts. Enforce **follower deadlines, bounded queues, and cancellation semantics** so p99 latency does not grow unbounded just to save DB calls.

## 36. Is Negative Caching Different from `COUNT=0`?

For:

```text
GET /tenants/A/orders/count?status=PAID
```

if the DB returns 0, that is a **successful count result of 0**, not a negative cache. Store:

```json
{"kind":"COUNT","value":0,"asOf":"2026-12-05T03:00:00Z"}
```

For:

```text
GET /tenants/A/merchants/m-404/stats
```

if the merchant does not exist, the origin returns **NOT_FOUND**; caching this negative conclusion differs from an existing merchant with zero orders.

Distinguish clearly:

| Situation | True meaning |
| --- | --- |
| Merchant exists, 0 orders | `FOUND(count=0)` |
| Merchant does not exist | `NOT_FOUND` |
| Redis lacks aggregate entry | `CACHE_MISS` |
| Redis times out | `CACHE_UNAVAILABLE` |
| Query unauthorized | `FORBIDDEN` or security policy response |
| DB error | `SOURCE_UNAVAILABLE` |

**Never use `value == 0` to decide "key is uncached."** And never cache DB timeouts as `count=0` just to make dashboards look error-free.

## 37. Security and Access Control for Aggregated Metrics

Aggregates lacking individual rows can still leak sensitive data:

- A `COUNT` over a tiny group can reveal an individual's presence.
- Per-merchant revenue leaks business financials.
- Wrongly scoped user/role filters expose another tenant's numbers.
- Repeated `COUNT` queries over sensitive criteria can infer membership.

### Protection rules

1. **Run authorization before cache lookup**, in an always-executed façade, never solely inside `@Cacheable`.
2. Include tenant/visibility scope and every aggregate-affecting dimension in cache keys.
3. If small-group suppression applies, enforce it consistently on **both hits and misses**; never cache unsuppressed numbers and expose them to unauthorized callers.
4. Never place private summaries into CDNs/shared HTTP caches without proper partitioning and `Cache-Control`.
5. Never embed raw user IDs, emails, tokens, or PII queries into Redis keys or metric labels.
6. Audit access to sensitive aggregates when policy mandates.
7. Separate **privacy noise/approximations** from exact metrics so clients never misuse them.

**A query returning a single integer can still be a sensitive resource.** High hit rates never excuse cross-tenant leaks or bypassing revoked permissions.

## 38. Cache Failures and Fallbacks: Never Dump Every Miss onto the DB at Once

Suppose aggregate read traffic is **40,000 requests/s**:

- Caffeine L1 hit is 92%.
- Redis L2 hit is 90% **of L1 misses**.

Then:

\[
Q_{L2}=40{,}000(1-0.92)=3{,}200\text{ lookups/s}
\]

\[
Q_{origin}\approx3{,}200(1-0.90)=320\text{ loads/s}
\]

If Redis suffers an outage and the app sends every L1 miss to the DB, the origin suddenly receives **3,200 loads/s**, each taking hundreds of milliseconds. If safe DB capacity is 400 loads/s, a cache outage cascades into a DB outage.

### Design bounded fallbacks

- Short cache timeouts and finite retry budgets.
- Per-key single-flight and origin bulkheads.
- Prioritize critical metrics.
- Optionally serve a stale snapshot **strictly within business-allowed bounds** tagged with `asOf`.
- Return degraded responses / 503 when verification fails and budgets are exhausted.
- Trip circuit breakers when Redis/DB genuinely fail.
- Emit explicit `HIT`, `MISS`, `UNAVAILABLE`, `DECODE_ERROR` metrics.
- Never fabricate `COUNT=0` or `NOT_FOUND` to hide infrastructure failures.

**A cache is an optimization layer, not a license to turn a network failure into a plausible-looking business answer.**

## 39. Consistency and Data Test Matrix

| Scenario | Expected outcome |
| --- | --- |
| Origin COUNT is 0 | Cache `FOUND(count=0)`, no repeated misses |
| SQL SUM on empty set returns NULL | Proper business mapping, not confused with cache error |
| COUNT DISTINCT with duplicate users | Unique count does not falsely increment |
| AVG across groups of unequal counts | Properly weighted by count/sum |
| Amounts in two currencies | Never sum VND and USD into one unit |
| PAID → REFUNDED | Decrement paid metrics; increment refunded per contract |
| Amount edit old→new | Apply exact delta only |
| Category shoes→bags | Invalidate/update both old and new buckets |
| Vietnam local day timezone | Exact UTC half-open interval |
| 23/25-hour DST day | Never hardcode 86,400 seconds |
| Rolling 24h with zero mutations | Entries still expire as rows leave window |
| Late event for past day | Affected bucket corrected/recomputed per policy |
| Redelivered INSERT event | No double count |
| Event rev7 arrives before rev6 | Never blindly apply out-of-order delta |
| Lost event on consumer crash | Retry/replay/reconciliation recovers |
| Redis counter evicted before TTL | Never `INCRBY` from 0 pretending baseline |
| Redis failover drops writes | Rebuild cache from origin/appropriate watermark |
| Cache key missing tenant/filter | Test catches cross-scope leakage |
| Query filter order changes | Canonicalization yields identical logical key if equivalent |
| Aggregation formula version changes | Versioned cache key/serializer |
| DB join duplicates rows | SQL/origin tests catch double sums |
| Dashboard mixes mismatched metric revisions | Coherence policy handles or exposes per-widget `asOf` |
| Stale Caffeine L1, fresh Redis L2 | Hard deadline/version policy enforced |
| Old loader puts after invalidate | Stale-fill guard blocks when required |
| Derived COUNT stamped with single-row revision | Rejected as invalid aggregate revision |
| Many derived keys per mutation | Proper dependency invalidation or generation |
| Multi-key Redis Cluster CAS across slots | Rejected/fixed via hash tags, never assumed atomic |
| Exact COUNT used for transaction gate | Verified at authoritative origin |
| Approximate HLL treated as exact | Tests/policy reject where exactness required |
| Cache outage | Never fakes `count=0`; bounded fallback |
| Cold Caffeine/Redis start | DB load stays within budget |
| Actor permissions revoked | Authorization still executes on cache hits |

Write a **reference implementation** in tests that computes directly from authoritative SQL to compare against Redis/aggregate projections across checkpoints. For asynchronous pipelines, allow lag up to the **published SLO**, failing tests if results stay wrong past the deadline.

## 40. Testing Concurrent Reads/Writes and Event Replays

Unit testing `sum += delta` does not prove correctness under concurrency.

### Test 1 — Duplicate events

```text
Origin: exactly 1 committed OrderPaid event (eventId=E1).
Consumer receives E1 twice.
Expected: final count rises by exactly 1 (not 2).
```

### Test 2 — Reordered events

```text
Order rev5 PENDING -> rev6 PAID -> rev7 REFUNDED.
Deliver rev7 before rev6.
Expected: final aggregate matches rev7, or pipeline rejects/rebuilds;
never leave PAID count at +1 indefinitely.
```

### Test 3 — Stale fill

```text
Reader A loads count from gen17 and pauses before cache put.
Writer commits change, invalidation/gen18 occurs.
Reader B loads gen18.
Release Reader A.
Expected: rev17 does not overwrite gen18 when consistency policy forbids it.
```

### Test 4 — Two metrics from one snapshot

```text
Dashboard displays paid_count and paid_sum.
Writer commits amount/status change between two queries.
Expected: both reflect the same snapshot revision, or
API explicitly separates their asOf and consistency metadata.
```

### Test 5 — Multiple JVMs

```text
12 JVMs cold-read an aggregate key simultaneously.
Per-JVM Caffeine sync must not be treated as cluster-wide single-loader.
Count actual cluster-wide DB queries and verify origin bulkheads.
```

Use latches/barriers, fault injection, real Redis, and event brokers in tests where appropriate. **Never use random sleeps** as the primary way to trigger races; control interleavings deterministically.

## 41. Spring Integration Test Example for `COUNT=0`

Testing at the Spring caching proxy boundary:

```java
@SpringBootTest
class SalesSummaryCacheTest {
    @Autowired CachedSalesSummaryReader reader;
    @MockBean SalesSummaryRepository repository;

    @Test
    void cachesZeroCountAsValidResult() {
        UUID tenant = UUID.randomUUID();
        SalesQuery query = new SalesQuery(
            tenant,
            Instant.parse("2026-12-04T17:00:00Z"),
            Instant.parse("2026-12-05T17:00:00Z"),
            "VND",
            4
        );

        SalesSummary zero = new SalesSummary(
            0L, BigInteger.ZERO, 0L,
            Instant.parse("2026-12-05T03:00:00Z")
        );
        when(repository.aggregate(query)).thenReturn(zero);

        assertEquals(zero, reader.read(query));
        assertEquals(zero, reader.read(query));

        verify(repository, times(1)).aggregate(query);
    }
}
```

This is an **illustrative test skeleton**, needing imports/static imports/JUnit, beans, and cache profiles; `@MockBean` is common across many Spring Boot versions with newer replacements in recent releases. Use unique keys and isolated regions, or clear caches before tests to avoid cross-test interference.

**This test only proves `COUNT=0` caching across the proxy**—not post-commit invalidation, TTLs, Redis Cluster, cross-JVM coherence, or access control. Write dedicated tests for each.

### Never test by calling a mocked repository constructor directly

Calling `new CachedSalesSummaryReader(repository).read(query)` directly skips the caching interceptor. Always invoke the **Spring bean** along the real call path. For Redis, run integration tests against a real server/serializer to catch key bytes, TTLs, and null handling.

## 42. Measurement Plan Before and After Enabling Aggregate Caching

### Baselines to capture

- Request QPS per endpoint / tenant group / metric.
- Origin DB QPS specific to COUNT/SUM/DISTINCT/top-K.
- DB p95/p99, scanned rows, CPU, connection pool waits.
- Result payload bytes and query variant counts.
- API p50/p95/p99.
- Expected exactness/freshness SLOs.
- Share of zero results, one-off queries, and hot keys.
- Rate of mutations and late corrections.

### During canary cache rollout

- Caffeine L1 hits and Redis L2 conditional hits.
- Cache misses, expirations, evictions, unavailable responses, decode errors.
- **Actual aggregate query invocations** and query durations.
- Origin concurrency / load budgets.
- Payload/version/schema drift.
- Count/sum reconciliation mismatches.
- Projection/event watermark lag.
- Invalidation / commit-to-visible lag.
- Memory per JVM and Redis per primary/shard.
- Distinct negative/zero-result hit rates.
- User latency and business accuracy.

**Never treat a 99% cache hit rate as a standalone goal.** A cache can serve a wrong count indefinitely while reporting 99% hits. Real success requires meeting **latency, origin load, freshness, and correctness** together.

## 43. Runbook for Aggregate Drift Against the Origin

When dashboard `paid_count` disagrees with PostgreSQL:

1. **Verify matching definitions:** tenant, status, currency, window, timezone, deleted/refund rules.
2. **Inspect DB queries:** join duplication, NULL semantics, indexes, isolation/snapshots.
3. **Verify materialized projections:** watermarks/`asOf`, event backlog, dead letters, replays.
4. **Check duplicate/out-of-order events:** dedup TTLs, per-entity revisions, missing transitions.
5. **Inspect Redis keys:** serializers, metric versions, TTLs, evictions, generations.
6. **Inspect Caffeine L1:** which JVM holds stale entries, hard deadlines, invalidation fan-out.
7. **Check stale fills:** old loaders writing after invalidation/commit.
8. **Check schema/formula rollouts:** mixed metric versions sharing keys during rolling deploys.
9. **Compare authoritative recompute vs. cached snapshot** for identical query identity.
10. **Fix the origin/pipeline first, then invalidate/rebuild cleanly**—never reset counters to 0.
11. **Measure post-recovery:** remaining drift and whether commit-to-visible meets SLO.
12. **Write a regression test** reproducing the exact interleaving/event sequence.

If drift affects settlements, inventory, or transaction limits, **bypass caches / fail closed to the authoritative source** first. Running Redis `FLUSHALL` or mass-deleting query keys triggers cold miss storms without fixing the pipeline producing wrong figures.

## 44. Exercise: Multi-Tenant Order Dashboard with Late Events

An e-commerce platform runs:

```text
12 Spring Boot JVMs
Caffeine L1: 10-second TTL
Redis Cluster L2: 30-second TTL
PostgreSQL: authoritative source
CDC/outbox: updates materialized sales buckets

Traffic:
  Aggregate dashboard reads: 40,000 req/s
  L1 hit = 92%
  L2 conditional hit on L1 misses = 90%
  One full origin aggregate = 400 ms
  DB safe capacity = 400 aggregate loads/s

Data:
  100 tenants, 100 categories, 7 time windows, 3 statuses
  Some queries have paid_count=0
  Includes COUNT DISTINCT buyers and revenue per currency
  Has late events after 00:00

Events:
  O-42 rev5=PENDING
  O-42 rev6=PAID, amount=250000 VND
  O-42 rev7=REFUNDED
  Event rev6 may be delivered twice
  Consumer may see rev7 before rev6
  Caffeine JVM A holds snapshot gen17 while L2 is at gen18
```

### Questions

1. How does `COUNT=0` differ from a Redis MISS?
2. Why can SQL `SUM(amount_minor)` return NULL when no rows match?
3. Can `COUNT DISTINCT` be maintained via `INCRBY 1` on every new order?
4. If group A has `avg=100, count=1` and group B has `avg=300, count=99`, what is the overall average?
5. Beyond tenant, which dimensions belong in an aggregate key?
6. How should "today" convert to a UTC interval?
7. Why does a rolling 24h window differ from a fixed calendar day?
8. When an order moves `PAID→REFUNDED`, which aggregates are affected?
9. If event rev6 is redelivered, how do you prevent double-counting `paid_count`?
10. If rev7 arrives before rev6, is event-ID deduplication alone enough?
11. If a Redis counter key is evicted, what risk does calling `INCRBY 1` create?
12. With many query variants, when is generation-based invalidation better than `SCAN + DEL`?
13. Which revision should an aggregate's version floor be based on?
14. Does local single-flight across 12 JVMs guarantee at most one cluster-wide origin load?
15. During a Redis outage, how many aggregate loads/s hit the DB without protection?
16. When L1 promotes from L2 with 2 seconds of hard freshness left, may it receive a fresh 10-second L1 TTL?
17. For top-K, can deleting the #1 product be handled by an arbitrary `ZINCRBY -1`?
18. When using HLL for unique buyers, what must be disclosed about accuracy and deletions?
19. When must aggregate cache results never be used for payment/inventory decisions?
20. Which metrics prove the cache helps without making aggregates inaccurate or stale?

### Suggested Calculations

Redis L2 traffic:

\[
40{,}000\times(1-0.92)=3{,}200\text{ lookups/s}
\]

Origin traffic when L2 hits 90% **of L1 misses**:

\[
3{,}200\times(1-0.90)=320\text{ loads/s}
\]

If Redis becomes unavailable, up to **3,200 req/s** need fallback; safe origin capacity is 400 loads/s, requiring single-flight/bulkheads and degraded behavior beyond budget.

With a 400 ms aggregate query, if all 3,200 req/s run cold without coalescing:

\[
N_{\text{arrivals during load}}=3{,}200\times0.4=1{,}280
\]

That estimates **arrivals during one load wave**, not guaranteed simultaneous DB queries, given load balancers, thread pools, cache hits, and origin limiters.

Assumed key cardinality:

\[
100\times100\times7\times3=210{,}000
\]

At a minimum 200 bytes per entry:

\[
210{,}000\times200=42{,}000{,}000\text{ bytes}\approx40.05\text{ MiB}
\]

This excludes overhead/replicas, and assumes all theoretical variants are actually created.

### Recommended Approach

- Normalize query identity across tenant/filter/window/currency/metric version.
- Treat `FOUND(count=0)` as a valid hit distinct from `MISS/UNAVAILABLE`.
- Use materialized buckets / clean origin SQL for exact aggregates; use Redis/Caffeine as read caches.
- Build post-commit, idempotent event pipelines with ordering/gap detection and reconciliation.
- Keep negative/empty semantics clear; never cache errors as 0.
- Use invalidation/generations and revision floors where freshness requires.
- Never extend hard deadlines across L2→L1 promotion.
- Add origin bulkheads and track actual aggregate loads rather than hit rates alone.
- Disclose `asOf`/completeness/approximations in dashboards whenever results are not live authoritative snapshots.

## Conclusion

**Caching counts, aggregates, and derived data** yields major gains because results are tiny while computing them across many records is costly. Still, a cached number is valid only when **metric definitions, filter sets, tenant, currency, time windows, snapshots, and freshness** are unambiguous. `COUNT=0` is a valid result, not a cache miss; `AVG` requires both sum and denominator; `COUNT DISTINCT`, MIN/MAX, and top-K cannot be updated across all mutations with simple additions/subtractions.

Three main strategies exist: **cache-aside origin recomputation**, **post-mutation invalidation/generations**, or **maintaining materialized aggregates with idempotent, ordered incremental updates and reconciliation**. Redis `INCRBY`/Lua provide single-slot atomicity without granting exactly-once events or PostgreSQL transactions; Spring Cache/Caffeine/Redis speed up serving without guaranteeing cross-JVM and origin consistency automatically. To meet **DATA_CACHING** goals, design **properly scoped keys and versions, TTLs/hard deadlines, stampede protection, budgeted fallbacks, authorization/auditing, and freshness metrics**, then track **latency, DB QPS, hit rates, aggregate drift, and commit-to-visible lag**. **Never substitute a flattering hit-rate aggregate cache for the authoritative source on decisions requiring strict exactness.**
